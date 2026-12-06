# MIME Multipart, Content-ID, and Linking Data to the Payload

## Learning Objectives

In the **Attachments** chapter of the **SPRING_WEB_SERVICES** module, this lesson explains how a SOAP message can carry **business XML and binary data** inside the same MIME package, along with the mechanism of using **Content-ID** to link data outside the SOAP Body to a reference in the payload. This topic is especially important in **contract-first** enterprise integration with XSD/WSDL, JAXB, Spring Web Services (Spring-WS), SOAP clients, WS-Security, and diverse partner systems.

After this lesson, you will be able to:

1. Distinguish SOAP Envelope, HTTP entity, MIME `multipart/related`, MIME parts, boundaries, `Content-ID`, `Content-Type`, `Content-Transfer-Encoding`, and `cid:` URIs.
2. Read a SOAP message carrying a PDF or image packaged into multiple MIME parts, identifying the **root SOAP part** and **attachment parts**.
3. Understand `type`, `start`, and `start-info` in `Content-Type: multipart/related` per RFC 2387; know when the root part is not the first part.
4. Correctly link `cid:document-42@example.test` to `Content-ID: <document-42@example.test>` per RFC 2392, avoiding mistakes with angle brackets, URL encoding, and filename fields.
5. Distinguish **SOAP with Attachments (SwA)** using contract/application-defined `cid:` references from **MTOM/XOP** optimizing `xs:base64Binary` data while preserving the XML Infoset.
6. Use `org.springframework.ws.mime.MimeMessage` and `Attachment` to add, list, and retrieve attachments in Spring-WS 4.1.x.
7. Write a client using `WebServiceTemplate` and `WebServiceMessageCallback` to send an XML payload with a CID reference plus an attachment; test it with `MockWebServiceServer`.
8. Write an endpoint accepting `MessageContext`, looking up attachments by Content-ID, and enforcing size limits, format checks, and authorization before handing the file to the application service.
9. Enable `Jaxb2Marshaller.setMtomEnabled(true)` when the contract and JAXB model fit, and understand when the runtime can emit `xop:Include`.
10. Design safe multipart handling policies: never dereference arbitrary URLs, never trust MIME types/filenames, defend against oversized files, duplicate CIDs, replays, malware, and XML parser abuse.
11. Test the **XSD/WSDL contract**, **SOAP message + attachment**, **MIME bytes on the wire**, **TLS/WS-Security**, and partner client interoperability.
12. Diagnose missing parts, mismatched Content-IDs, broken MIME boundaries, HTTP framing issues, JAXB/MTOM problems, and XML signature failures.

## 1. The Problem: Sending Binary Documents Over a SOAP Service

Suppose a document management system exposes a `SubmitDocument` SOAP operation. The sender needs to transmit:

- Document ID `DOC-2026-0042`.
- Target enterprise/tenant code.
- Media type `application/pdf`.
- PDF content ranging from a few MB to hundreds of MB.
- Integrity metadata such as `sha256` or `length` if required by the contract.

The SOAP Body is primarily XML. There are at least three common ways to represent binary content:

| Approach | Where is binary data represented? | When appropriate |
| --- | --- | --- |
| **Inline Base64** | An `xs:base64Binary` string inside an XML element. | Small files or when client/server lack MIME attachment support. |
| **SOAP with Attachments (SwA)** | Binary is packaged in a separate MIME part; SOAP XML holds a `cid:...` reference per contract. | Legacy contracts, partners requiring SwA, or files explicitly separated from the payload. |
| **MTOM/XOP** | XML Infoset remains `xs:base64Binary`; on the wire, base64 may be replaced by `xop:Include href="cid:..."` and a binary MIME part. | Contracts supporting MTOM; transferring larger binaries while avoiding inline base64 when optimized. |

**Do not equate SwA with MTOM just because both use `multipart/related`.** They differ in **XML contract semantics** and how the runtime resolves references.

### 1.1. Base64 Increases Size but Is Simple

For `N` bytes of data, the base64 length is approximately `4 * ceil(N/3)` characters before counting extra XML/transport bytes. The expansion is commonly expressed as roughly **33%**, excluding memory and conversion overhead. Still, inline base64 has the advantage of being self-contained XML requiring no separate MIME parser.

MTOM can avoid representing all bytes as a base64 string **on the wire**, whereas SwA places the file in a separate part with a different linking convention. Choose based on WSDL, partner profiles, size limits, signing, and real streaming capabilities.

### 1.2. Contract-First Remains the Source of Truth

Do not decide "I'll send an attachment" merely because Java has `byte[]` or `DataHandler`. Check:

1. How the WSDL/XSD defines `SubmitDocumentRequest`.
2. Whether the WSDL binding/integration spec requires SwA, MTOM, or inline base64.
3. The SOAP version (1.1 or 1.2) and media types.
4. How the partner specifies filenames, MIME types, CID format, hashes, signatures, and size caps.
5. How SOAP Faults are returned for missing/invalid attachments and what HTTP/gateway limits apply.

## 2. Four Layers to Keep Distinct

A SOAP upload call typically spans the following layers:

```mermaid
flowchart TD
    App["Application / document use case"] --> Model["XSD/WSDL + JAXB model"]
    Model --> Soap["SOAP Envelope: Header + Body XML"]
    Soap --> Mime["MIME multipart/related package"]
    File["PDF/PNG binary bytes"] --> Mime
    Mime --> HTTP["HTTP entity: Content-Type / framing"]
    HTTP --> TLS["TLS / gateway / reverse proxy"]
    TLS --> Server["HTTP connector + MIME/SOAP parser"]
    Server --> Mapping["Spring-WS EndpointMapping"]
    Mapping --> Endpoint["@Endpoint + MessageContext"]
    Endpoint --> Auth["Authentication / authorization"]
    Auth --> Storage["Bounded stream + validation + storage"]
```

- **SOAP Body** holds the business request; elements may carry CID URIs or `xs:base64Binary` per contract.
- **MIME package** organizes multiple body parts into one HTTP entity; each part has its own metadata and bytes.
- **HTTP layer** determines `Content-Length` or `Transfer-Encoding` for **the entire entity**, not just the SOAP Body.
- **TLS/WS-Security** provides protection per distinct policies; having a MIME part and Content-ID alone does not authenticate anything.
- **Application service** must enforce tenant/resource authorization and store the document safely.

Sending a file as a MIME part **does not make it an HTTP `multipart/form-data` REST upload**. Those are two distinct multipart formats and contracts.

## 3. `multipart/related` Under RFC 2387

`multipart/related` is a MIME media type for transmitting **a set of interrelated parts**. The input can consist of a SOAP XML part and multiple binary attachment parts.

An example HTTP header:

```http
POST /ws/documents HTTP/1.1
Host: api.example.test
Content-Type: multipart/related; boundary="MIME_B42"; type="text/xml"; start="<root-b42@example.test>"
SOAPAction: "urn:example:documents:v1/SubmitDocument"
```

The `Content-Type` header above illustrates **SOAP 1.1 SwA**. An MTOM package uses a different `type="application/xop+xml"`, shown later.

### 3.1. Key Parameters

| Parameter | Role | Required? |
| --- | --- | --- |
| `boundary` | Delimiter string separating MIME parts. | Required by multipart MIME syntax. |
| `type` | Media type of the **root part**. | Required by RFC 2387 for `multipart/related`. |
| `start` | Content-ID identifying the **root part**. | Optional; if omitted, the first part is the root. |
| `start-info` | Additional application/profile metadata, such as the underlying media type in MTOM. | Optional per RFC 2387; required by some profiles. |

`type` must match the actual media type of the root part per the applicable format. Never set `type="application/pdf"` just because a PDF is attached; the root here is SOAP XML, not PDF.

### 3.2. The Root Part Does Not Have to Come First

If HTTP `Content-Type` contains:

```http
start="<root-b42@example.test>"
```

then the MIME processor locates the part with `Content-ID: <root-b42@example.test>` as the root. Hardcoding "the first part is always SOAP" while ignoring `start` can cause a parser to try reading a PDF as XML if the sender validly reorders parts.

If `start` is absent, RFC 2387 defaults the root to the first part. Even so, a Spring-WS application should let the MIME/SOAP message factory identify the root instead of manually splitting byte streams by position.

### 3.3. Boundaries and Closing Delimiters

`boundary="MIME_B42"` maps to delimiters in the body:

```text
--MIME_B42
[Headers of first MIME part]

[First part bytes]
--MIME_B42
[Headers of second MIME part]

[Second part bytes]
--MIME_B42--
```

Both the leading `--` on each delimiter and the trailing `--` on the final delimiter are significant. Boundaries must be terminated with **CRLF on the wire** per MIME, not arbitrary source-code newlines.

**Never choose a boundary that collides with binary data or hardcode a static boundary across requests.** Let the MIME message factory handle boundary generation and serialization.

## 4. Example of a SOAP with Attachments Multipart Message

The following example illustrates an HTTP entity containing a SOAP XML root and a PDF attachment.

```mime
Content-Type: multipart/related; boundary="MIME_B42"; type="text/xml"; start="<soap-root-b42@example.test>"
MIME-Version: 1.0

--MIME_B42
Content-Type: text/xml; charset=utf-8
Content-Transfer-Encoding: 8bit
Content-ID: <soap-root-b42@example.test>

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:doc="urn:example:documents:v1">
  <soap:Header/>
  <soap:Body>
    <doc:SubmitDocumentRequest>
      <doc:documentId>DOC-2026-0042</doc:documentId>
      <doc:contentRef>cid:pdf-42@example.test</doc:contentRef>
    </doc:SubmitDocumentRequest>
  </soap:Body>
</soap:Envelope>

--MIME_B42
Content-Type: application/pdf
Content-Transfer-Encoding: binary
Content-ID: <pdf-42@example.test>
Content-Disposition: attachment; filename="document.pdf"

[Binary PDF bytes, not this literal string]
--MIME_B42--
```

**This is a structural illustration for readability**, not a byte stream you can paste verbatim into an HTTP client: displayed lines do not show raw CRLF/binary bytes, and the PDF section is a placeholder. The real `Content-Type` header lives on the HTTP request; it is shown at the top of the MIME block here to depict the full package.

### 4.1. How the Pieces Connect

1. `start="<soap-root-b42@example.test>"` identifies the **root SOAP MIME part**.
2. The SOAP Body has `contentRef=cid:pdf-42@example.test`.
3. The PDF part carries `Content-ID: <pdf-42@example.test>`.
4. Client and server follow the `cid:` convention to look up the part matching the Body value.
5. `Content-Type: application/pdf` hints at the data type—it **does not prove** the bytes are a genuine PDF.
6. `Content-Disposition: attachment; filename="document.pdf"` is optional filename metadata, **not the Content-ID and not a linking key**.

In SwA, linking `contentRef` to the PDF part is an **application/contract convention**; WSDL/XSD must declare and document this field. A SOAP parser does not magically understand an arbitrary element named `contentRef`.

### 4.2. Distinguishing the Two Content-IDs

Each part can have its own Content-ID:

- Root SOAP part: `soap-root-b42@example.test`.
- PDF part: `pdf-42@example.test`.

When the Body references `cid:pdf-42@example.test`, it **does not point to the root SOAP part**. Code reviews should catch any confusion between the root ID and an attachment ID.

## 5. `Content-ID` and `cid:` URIs Under RFC 2392

A MIME part can carry:

```mime
Content-ID: <document-42@example.test>
```

In SOAP/XML, the corresponding reference is:

```xml
<doc:contentRef xmlns:doc="urn:example:documents:v1">
    cid:document-42@example.test
</doc:contentRef>
```

### 5.1. Angle Brackets Belong to the Header Form

| Representation | Example |
| --- | --- |
| MIME `Content-ID` header | `Content-ID: <document-42@example.test>` |
| Reference URI in XML | `cid:document-42@example.test` |
| Spring-WS API key used to add/retrieve an attachment | Typically the inner ID: `document-42@example.test`; verify against your specific implementation/test case. |

Do not put `< >` inside an `xs:anyURI` XML field or pass `cid:` into `getAttachment(String contentId)` expecting every library to normalize it automatically.

### 5.2. When Percent-Encoding Is Needed

RFC 2392 defines the `cid:` URI scheme and how characters invalid in URIs are encoded. For example, if a header ID contains special characters:

```mime
Content-ID: <foo%bar@example.test>
```

The URI must percent-encode `%`:

```text
cid:foo%25bar@example.test
```

When matching, decode the URI segment properly to recover the real ID; do not perform sloppy raw string comparisons and do not use an HTML form URL decoder that turns `+` into a space.

**Manageable approach:** in new projects, specify application-generated IDs using a conservative ASCII subset, such as `document-42@service.example`. When interoperating with partner CIDs, use an RFC 2392-compliant URI/MIME parser and test percent-encoding.

### 5.3. Content-ID Is Not a Network URL

`cid:document-42@example.test` is a **reference to a part inside the MIME message**, not:

```text
https://example.test/document-42
file:///var/lib/documents/document-42
classpath:documents/document-42
```

If an attachment is missing, **never fall back to fetching an HTTP URL, filesystem path, or classpath resource** from the request value. Doing so opens SSRF, path traversal, or unauthorized file read vulnerabilities.

### 5.4. Unique IDs and Duplicate IDs

By MIME Content-ID principles, IDs must uniquely identify parts. Within a single SOAP package, multiple parts sharing the same ID cause ambiguity, and different implementations may select different parts.

Applications should:

- Generate fresh/unique IDs per attachment when sending.
- Never use a filename as a CID.
- Never treat client-declared tenant/user strings inside a CID as proof of authorization.
- Reject or handle **duplicate Content-IDs** strictly per profile.
- Never assume the first matching part is the one the application intended to sign or process.
- Validate part counts and the set of referenced elements.

### 5.5. Identifier Formatting Can Vary Across Libraries

One MIME implementation may return `Attachment.getContentId()` in a normalized form, while another preserves angle brackets or escapes characters differently. With Spring-WS, **test with the real message factory and sender** before writing custom string comparators.

## 6. SwA vs. MTOM/XOP: Similar Container, Different Semantics

| Criterion | SOAP with Attachments | MTOM/XOP |
| --- | --- | --- |
| Typical XML contract | Body has a reference URI, e.g., `contentRef` of type `xs:anyURI`. | Body has a logical binary element of type `xs:base64Binary`. |
| Link on the wire | `cid:...` defined by contract/app. | `xop:Include href="cid:..."` emitted by the XOP serializer. |
| MIME parts | SOAP XML root + attachment parts. | XOP XML root + binary parts extracted from base64; other parts possible. |
| Benefit | Separates files from XML; supports legacy profiles. | Optimizes base64 wire representation while preserving XML Infoset. |
| JAXB model | Typically holds a URI String plus separate attachments. | Typically holds `byte[]` or `DataHandler` per binding/JAXB setup. |
| XSD validation | Validates the URI field against schema, not the part bytes. | Logical XML Infoset conforms to `xs:base64Binary`; MIME integrity requires extra checks. |
| Not automatic | Linking CIDs and processing files in application code. | Selecting optimized fields, signed parts, thresholds, and interoperability. |

### 6.1. Why Not Put `xop:Include` Directly in XSD?

In MTOM, **XOP is a serialization/packaging format** for an XML Infoset containing base64 binary data. A sound XML contract declares `xs:base64Binary` and does not ask clients to manually populate an `xop:Include` element in the business model.

If application code manually injects `xop:Include` as an independent business tag into XML before XOP runtime processing, it can break round-tripping or produce schema-invalid XML, because XOP enforces strict preconditions on the source Infoset.

### 6.2. Why SwA Uses MIME Yet Is Not MTOM

An SwA message with `contentRef=cid:...` uses an application-level reference to a MIME part. Because the XML schema defines `contentRef` as a URI, the file bytes are **not the logical XML value of an `xs:base64Binary` field**.

In MTOM, external bytes are logically reconstructed into the base64 value of the XML Infoset. An MTOM-aware client can unmarshal back into `byte[]`/`DataHandler` even when the wire carries `xop:Include`.

## 7. From XSD to SwA Payload: Explicit CID References

A basic SwA contract can declare metadata and a reference URI.

**`documents-swa-v1.xsd`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:documents:v1"
    targetNamespace="urn:example:documents:v1"
    elementFormDefault="qualified">

    <xs:element name="SubmitDocumentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="contentRef" type="xs:anyURI"/>
                <xs:element name="declaredMediaType" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitDocumentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="accepted" type="xs:boolean"/>
                <xs:element name="trackingId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Example payload:

```xml
<doc:SubmitDocumentRequest
    xmlns:doc="urn:example:documents:v1">
    <doc:documentId>DOC-2026-0042</doc:documentId>
    <doc:contentRef>cid:pdf-42@example.test</doc:contentRef>
    <doc:declaredMediaType>application/pdf</doc:declaredMediaType>
</doc:SubmitDocumentRequest>
```

### 7.1. `xs:anyURI` Does Not Prove the Part Exists

XSD validation can check that the field is syntactically a valid URI per schema constraints, but it:

- Does not ensure the scheme is **strictly `cid:`** without additional rules.
- Does not ensure a matching Content-ID part is present.
- Does not ensure there is only one matching MIME part, untampered, and of the expected file format.
- Does not ensure the sender is authorized to upload the document.
- Does not prove the binary payload is free of malware.

The application/adapter must still enforce **link integrity**, policy, and attachment byte verification.

### 7.2. Define a CID Profile in the Contract

Example requirements:

```text
contentRef:
  scheme = "cid"
  one MIME attachment with matching Content-ID
  must not point to the SOAP root part
  no duplicate Content-IDs
  declaredMediaType = application/pdf
  max 20 MiB per file, max 3 files per message
  files undergo format, hash, malware, and upload authorization checks
```

This is an **illustrative profile for this lesson**, not a Spring-WS default limit. In real systems, choose sizes and file types based on business needs and infrastructure capacity.

### 7.3. WSDL Describes the Operation; Attachment Conventions Must Be Published

WSDL 1.1 provides MIME extensions such as `mime:multipartRelated`, `mime:part`, and `mime:content` to describe part bindings when following a matching profile. A **conceptual** excerpt:

```xml
<wsdl:message name="SubmitDocumentInput">
    <wsdl:part name="payload" element="doc:SubmitDocumentRequest"/>
    <wsdl:part name="document" type="xs:base64Binary"/>
</wsdl:message>

<wsdl:binding name="DocumentsSoapBinding"
              type="tns:DocumentsPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>

    <wsdl:operation name="SubmitDocument">
        <soap:operation
            soapAction="urn:example:documents:v1/SubmitDocument"/>
        <wsdl:input>
            <mime:multipartRelated>
                <mime:part>
                    <soap:body use="literal" parts="payload"/>
                </mime:part>
                <mime:part>
                    <mime:content part="document"
                                  type="application/pdf"/>
                </mime:part>
            </mime:multipartRelated>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

**This is only a WSDL binding excerpt**: it requires declarations for `wsdl`/`soap`/`mime`/`tns`/`doc`/`xs` namespaces, `portType`, output messages, `service`/`port`, and a valid `definitions` wrapper; tooling support for WSDL MIME extensions varies across SOAP stacks. Specifically, a `mime:content` pointing to a WSDL message part **does not automatically generate `contentRef=cid:...` inside a JAXB payload** unless supported by the profile and serializer. Test with your partner's codegen and document CID rules explicitly.

## 8. MTOM/XOP: Logical XML Is Base64, Wire Is Binary Part

In MTOM, the logical payload contains a binary field:

```xml
<doc:SubmitBinaryRequest
    xmlns:doc="urn:example:documents:v1">
    <doc:documentId>DOC-2026-0042</doc:documentId>
    <doc:content>JVBERi0xLjcK...</doc:content>
</doc:SubmitBinaryRequest>
```

In the XML Infoset, `content` holds base64 data typed as `xs:base64Binary`. When XOP optimizes it, the serializer replaces the base64 text **on the wire** with `xop:Include`:

```xml
<doc:SubmitBinaryRequest
    xmlns:doc="urn:example:documents:v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
    <doc:documentId>DOC-2026-0042</doc:documentId>
    <doc:content>
        <xop:Include href="cid:binary-42@example.test"/>
    </doc:content>
</doc:SubmitBinaryRequest>
```

The corresponding binary lives in a MIME part:

```mime
Content-ID: <binary-42@example.test>
Content-Type: application/pdf
Content-Transfer-Encoding: binary

[PDF bytes]
```

**Do not treat `xop:Include` as a new domain field.** Once the XOP deserializer reconstructs the Infoset, `content` carries the semantic binary bytes of the original XML.

### 8.1. XSD for the Binary Field

```xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:xmime="http://www.w3.org/2005/05/xmlmime"
    targetNamespace="urn:example:documents:v1"
    elementFormDefault="qualified">

    <xs:element name="SubmitBinaryRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="content" type="xs:base64Binary"
                    xmime:expectedContentTypes="application/pdf"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

`xmime:expectedContentTypes` provides a media-type hint for the binary element. Depending on JAXB/XJC bindings and versions, the generated Java field may be `byte[]` or `jakarta.activation.DataHandler`; **inspect actual XJC output** instead of assuming every schema maps to the same Java type.

### 8.2. Semantically Valid MTOM MIME Package

Under **SOAP 1.2 MTOM** per the W3C MTOM Recommendation, the outer HTTP media type is `multipart/related`, `type="application/xop+xml"`, and `start-info` specifies `application/soap+xml`:

```mime
Content-Type: multipart/related;
    boundary="MIME_MTOM_42";
    type="application/xop+xml";
    start="<soap-mtom-42@example.test>";
    start-info="application/soap+xml"

--MIME_MTOM_42
Content-Type: application/xop+xml;
    charset=UTF-8; type="application/soap+xml"
Content-Transfer-Encoding: 8bit
Content-ID: <soap-mtom-42@example.test>

[SOAP 1.2 Envelope with xop:Include href="cid:binary-42@example.test"]

--MIME_MTOM_42
Content-Type: application/pdf
Content-Transfer-Encoding: binary
Content-ID: <binary-42@example.test>

[PDF bytes]

--MIME_MTOM_42--
```

This sample is line-wrapped for readability and omits raw binary/CRLF bytes. For SOAP 1.1 + MTOM, the inner media type is typically `text/xml` per binding—you cannot copy SOAP 1.2 parameters and expect every SOAP 1.1 client to accept them.

### 8.3. XOP Preconditions

Per W3C XOP:

- The optimized content must have valid base64 data semantics.
- `xop:Include` uses `cid:` to point to the corresponding MIME part.
- In optimized XML, `xop:Include` sits in place of the base64 text.
- Do not manually insert `xop:Include` into the original XML Infoset as an independent business element.
- Not every `xs:base64Binary` element must be extracted; optimization depends on runtime, payload size, and configuration.
- Reconstructing the XML Infoset must preserve equivalent logical values.

Thus, **enabling MTOM does not mean every request becomes multipart**. For small payloads or when optimization conditions are unmet, the runtime may keep base64 inline if permitted by the profile.

## 9. Reading Multipart Across Three Header Groups

In a request with attachments, clearly distinguish:

| Group | Examples | Responsibility |
| --- | --- | --- |
| **HTTP headers** | `Content-Type: multipart/related`, `Content-Length`, `Transfer-Encoding`, `SOAPAction` | HTTP transport/binding, entity framing. |
| **MIME part headers** | `Content-ID`, `Content-Type: application/pdf`, `Content-Transfer-Encoding`, `Content-Disposition` | MIME package and individual parts. |
| **SOAP Headers in XML** | `wsse:Security`, `wsa:Action`, `soap:mustUnderstand` | SOAP protocol and message security. |
| **SOAP Body** | `SubmitDocumentRequest`, `contentRef`, `content` | XSD/WSDL business payload. |

### 9.1. Do Not Confuse MIME Content-Transfer-Encoding with HTTP Transfer-Encoding

`Content-Transfer-Encoding: binary` is a **MIME part header** describing how a part's data is encoded. It is not equivalent to:

```http
Transfer-Encoding: chunked
```

in HTTP/1.1. HTTP `chunked` frames **the entire HTTP entity**; MIME boundaries divide the body into **parts inside that entity**. Both mechanisms legitimately coexist at different layers.

### 9.2. Never Use Only the XML Part's Length as HTTP Content-Length

HTTP `Content-Length` must represent the byte count of the **entire HTTP message content** when `Transfer-Encoding` is absent. For multipart, total bytes include all parts, MIME headers, boundaries, and binary payloads.

If you compute `soapEnvelope.length()` and set `Content-Length` to that, the receiver will read a truncated MIME package, "losing" attachments or hanging. Let the HTTP sender/Servlet container handle framing.

### 9.3. Content-Disposition Is Not Security Metadata

An attachment carrying:

```mime
Content-Disposition: attachment; filename="../../orders.pdf"
```

must never cause the server to write a file to that path. Any filename is **caller-supplied** metadata; generate an internal storage key, enforce extension/media-type allowlists, and prevent path traversal.

## 10. Spring-WS 4.1.x: `MimeMessage` and `Attachment`

Spring-WS defines:

```java
org.springframework.ws.mime.MimeMessage
org.springframework.ws.mime.Attachment
```

`SoapMessage` extends `MimeMessage`, so a SOAP message exposes attachment APIs.

### 10.1. Core `MimeMessage` API

Abbreviated signatures:

```java
Attachment addAttachment(
        String contentId, jakarta.activation.DataHandler handler);

Attachment addAttachment(
        String contentId, java.io.File file);

Attachment addAttachment(
        String contentId,
        org.springframework.core.io.InputStreamSource source,
        String contentType);

Attachment getAttachment(String contentId);

Iterator<Attachment> getAttachments();

boolean isXopPackage();
boolean convertToXopPackage();
```

These signatures are **API reference**, not an interface you declare yourself. Several methods throw `AttachmentException` when a part cannot be accessed; check the Javadoc for your exact Spring-WS version.

### 10.2. Core `Attachment` API

```java
String getContentId();
String getContentType();
jakarta.activation.DataHandler getDataHandler();
InputStream getInputStream() throws IOException;
long getSize();
```

Points to remember:

- `getSize()` may return `-1` if size cannot be determined.
- `getContentType()` and `getContentId()` may be absent depending on the message/implementation.
- The caller is **responsible for closing the `InputStream`** returned by `getInputStream()`.
- Using `DataHandler` does not automatically make the whole pipeline streaming: message factories may cache or materialize data.
- Adding an attachment can switch the outer HTTP content type to multipart upon serialization; let the message factory manage outer MIME metadata.

### 10.3. Three Ways to Add Attachments

| API | Strengths | Risks to watch |
| --- | --- | --- |
| `addAttachment(id, File)` | Easy to use with an existing file. | Media type is guessed from the filename; `.tmp` files often misidentify; file lifetime must span sending. |
| `addAttachment(id, InputStreamSource, contentType)` | Explicit content type; works with `Resource` like `FileSystemResource`. | Source must open a **fresh stream each time** because the runtime may call it multiple times. |
| `addAttachment(id, DataHandler)` | Integrates cleanly with Jakarta Activation and `DataSource`. | Requires managing `DataSource`, media type, read permissions, and lifecycle. |

In Spring-WS 4.x, make sure to use `jakarta.activation.DataHandler`, not legacy `javax.activation.DataHandler`.

## 11. SwA Client: Adding a PDF Attachment with `WebServiceMessageCallback`

Let's build a client calling `SubmitDocument`. This example **does not enable MTOM**; it uses **SwA with an explicit `cid:` reference** matching the `contentRef` XSD in section 7.

### 11.1. Illustrative Java 17+ Client Code

**`SubmitDocumentSoapClient.java`**

```java
package com.example.documents.soapclient;

import java.io.File;

import javax.xml.transform.stream.StreamResult;

import org.springframework.core.io.FileSystemResource;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.xml.transform.StringSource;

public final class SubmitDocumentSoapClient {

    private static final String ACTION =
            "urn:example:documents:v1/SubmitDocument";

    private final WebServiceTemplate template;

    public SubmitDocumentSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public String submit(
            String endpointUri, String documentId, File authorizedFile) {

        // The file must be selected/controlled by the application,
        // never taken directly as a path from SOAP client or user input.
        String contentId = "document-" + java.util.UUID.randomUUID()
                + "@service.example";

        String payload = """
            <doc:SubmitDocumentRequest
                xmlns:doc="urn:example:documents:v1">
                <doc:documentId>DOCUMENT_ID</doc:documentId>
                <doc:contentRef>CONTENT_REF</doc:contentRef>
                <doc:declaredMediaType>application/pdf</doc:declaredMediaType>
            </doc:SubmitDocumentRequest>
            """;

        // Demo XML template only: production code needs JAXB/DOM builders
        // or proper escaping/validation for dynamic data.
        payload = payload
                .replace("DOCUMENT_ID", documentId)
                .replace("CONTENT_REF", "cid:" + contentId);

        java.io.StringWriter response = new java.io.StringWriter();

        boolean received = template.sendSourceAndReceiveToResult(
                endpointUri,
                new StringSource(payload),
                message -> {
                    if (!(message instanceof MimeMessage mime)) {
                        throw new IllegalStateException(
                                "SOAP MIME-capable message is required");
                    }

                    mime.addAttachment(
                            contentId,
                            new FileSystemResource(authorizedFile),
                            "application/pdf");

                    if (message instanceof org.springframework.ws.soap.SoapMessage soap) {
                        soap.setSoapAction(ACTION);
                    }
                },
                new StreamResult(response));

        if (!received) {
            throw new IllegalStateException("No SOAP response");
        }

        return response.toString();
    }
}
```

**Scope note:** this example demonstrates calling `MimeMessage.addAttachment(...)` and embedding the matching content ID in the payload. It is **not safe to copy verbatim into production** because string substitution in XML risks XML injection if `documentId` comes from untrusted input. In real projects, use **JAXB-generated classes** or an XSD-compliant XML builder/marshaller. Also enforce file size checks, MIME type checks, authn/authz, retries, and response handling.

### 11.2. Critical Rule About Streams

`FileSystemResource` can open a new stream on each call, satisfying this API's `InputStreamSource` requirement. Never wrap a single-use `InputStream` in a custom source that cannot reopen unless you have verified the exact message factory and sender.

For large files, **do not assume "using `FileSystemResource`" guarantees zero-copy**. SAAJ or interceptors may buffer the entire SOAP message; measure heap, throughput, and memory on your real stack.

### 11.3. SOAPAction Is Not Content-ID

`SoapMessage.setSoapAction(ACTION)` sets the binding's operation indicator, whereas `mime.addAttachment(contentId, ...)` sets a MIME part identifier. They are unrelated strings—never swap one for the other.

### 11.4. Using JAXB Instead of String Concatenation

Assuming XJC generated:

```java
SubmitDocumentRequest request = new SubmitDocumentRequest();
request.setDocumentId(documentId);
request.setContentRef("cid:" + contentId);
request.setDeclaredMediaType("application/pdf");
```

Once `Jaxb2Marshaller` is configured with the generated package, call:

```java
Object response = template.marshalSendAndReceive(
        endpointUri, request, message -> {
            ((MimeMessage) message).addAttachment(
                    contentId,
                    new FileSystemResource(authorizedFile),
                    "application/pdf");
            ((org.springframework.ws.soap.SoapMessage) message)
                    .setSoapAction(ACTION);
        });
```

This replaces the `StringSource` construction in the demo; typed requests require existing generated classes and JAXB mappings. If XJC emits `JAXBElement<T>`, marshal the root element via `ObjectFactory`.

**Safety benefit:** the CID reference and the attachment are created **in the same request callback** from a single application-controlled content ID.

## 12. Reading Attachments in a Spring-WS Endpoint

On the server, an `@Endpoint` method can accept `MessageContext` via `MessageContextMethodArgumentResolver` and access `context.getRequest()`.

**`DocumentEndpoint.java`**

```java
package com.example.documents.soapserver;

import java.io.IOException;
import java.io.InputStream;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class DocumentEndpoint {

    private static final String NS =
            "urn:example:documents:v1";

    private final DocumentIngestionService ingestion;
    private final VerifiedCallerProvider callers;

    public DocumentEndpoint(
            DocumentIngestionService ingestion,
            VerifiedCallerProvider callers) {
        this.ingestion = ingestion;
        this.callers = callers;
    }

    @PayloadRoot(
        namespace = NS,
        localPart = "SubmitDocumentRequest")
    @ResponsePayload
    public SubmitDocumentResponse submit(
            @RequestPayload SubmitDocumentRequest request,
            MessageContext context) throws IOException {

        VerifiedCaller caller = callers.requireAuthenticatedCaller();
        ingestion.requireUploadPermission(
                caller, request.getDocumentId());

        if (!(context.getRequest() instanceof MimeMessage mime)) {
            throw new InvalidAttachmentException(
                    "MIME message required");
        }

        String contentId =
                CanonicalContentId.fromCidUri(request.getContentRef());

        Attachment attachment = mime.getAttachment(contentId);

        if (attachment == null) {
            throw new InvalidAttachmentException(
                    "Referenced attachment missing");
        }

        // Content-Type and Content-ID are not trustworthy evidence.
        ingestion.requireAllowedMediaType(attachment.getContentType());

        try (InputStream input = attachment.getInputStream()) {
            ingestion.ingestWithLimits(
                    caller, request.getDocumentId(), input);
        }

        SubmitDocumentResponse response =
                new SubmitDocumentResponse();
        response.setAccepted(true);
        response.setTrackingId("tracking-generated-by-service");
        return response;
    }
}
```

**`DocumentIngestionService`, `VerifiedCallerProvider`, `CanonicalContentId`, `InvalidAttachmentException`, and JAXB classes are application abstractions not fully defined in this snippet.** The goal is to illustrate layered responsibilities alongside real Spring-WS APIs.

Key takeaways:

1. `@PayloadRoot` selects the operation solely by QName.
2. `MessageContext` exposes the request `WebServiceMessage`; check `MimeMessage` when attachments are expected.
3. `getAttachment(contentId)` retrieves an attachment by **ID**, not filename.
4. Authentication and upload authorization are verified **before processing or persisting bytes**.
5. Use streaming/bounded copying instead of `readAllBytes()` for large files.
6. The response follows JAXB/WSDL; exceptions are mapped by a resolver into safe SOAP Faults.
7. Never infer authenticity solely from `Content-ID` or `Content-Type`.

### 12.1. Intentionally Restricted Sample CID Parser

To avoid incomplete RFC 2392 decoding, a system can enforce a **conservative CID profile**. The example below **is not a parser for all RFC-valid CIDs**; it only accepts the format permitted by our sample contract.

**`CanonicalContentId.java`**:

```java
package com.example.documents.soapserver;

import java.util.regex.Pattern;

public final class CanonicalContentId {

    private static final Pattern ALLOWED =
            Pattern.compile(
                "[A-Za-z0-9._-]{1,80}@[A-Za-z0-9.-]{1,100}");

    private CanonicalContentId() {
    }

    public static String fromCidUri(String raw) {
        if (raw == null || !raw.startsWith("cid:")) {
            throw new IllegalArgumentException(
                    "A cid: URI is required");
        }

        String contentId = raw.substring("cid:".length());

        if (!ALLOWED.matcher(contentId).matches()) {
            throw new IllegalArgumentException(
                    "Unsupported Content-ID syntax");
        }

        return contentId;
    }
}
```

This profile avoids percent-encoded special characters, brackets, spaces, and newlines; use it only when **both sides agree**. When partners send complex RFC 2392 IDs, use a full parser/canonicalizer and test percent-encoding rather than silently mutating valid IDs.

### 12.2. When You Must Check for Duplicate CIDs

`getAttachment(String)` returns a single part for an ID. Where security requirements are strict, iterate `mime.getAttachments()` and verify uniqueness and part-count limits using canonicalized Content-IDs, especially across heterogeneous MIME stacks.

Never assume "because `getAttachment` returned one object, the package contains no duplicate IDs."

## 13. Reading Bytes Safely: Size Limits and Closing Streams

`Attachment.getSize()` can return `-1`. Therefore, **size metadata alone is insufficient to enforce limits**. Enforce caps while reading actual bytes.

### 13.1. Bounded Copy Helper

**`BoundedAttachmentCopy.java`**:

```java
package com.example.documents.soapserver;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public final class BoundedAttachmentCopy {

    private BoundedAttachmentCopy() {
    }

    public static long copy(
            InputStream input,
            OutputStream output,
            long maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException(
                    "maxBytes must not be negative");
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;

        int read;
        while ((read = input.read(buffer)) != -1) {
            if (read == 0) {
                continue;
            }

            if (total > maxBytes - read) {
                throw new AttachmentTooLargeException();
            }

            output.write(buffer, 0, read);
            total += read;
        }

        return total;
    }
}
```

`AttachmentTooLargeException` is an application runtime exception that should map to an appropriate Fault/transport error. To protect long-lived connections in production, also enforce timeouts, request body caps, and guard against stalled streams.

### 13.2. Pattern with Temporary/Quarantine Storage

A safer workflow:

```text
1. Authentication/authorization: is caller permitted to upload this document?
2. Verify CID → part, Content-Type, and part count limits.
3. Open Attachment InputStream.
4. Copy up to max limit into a temp file inside a restricted directory.
5. Compute hash during copy; verify checksum if supplied.
6. Inspect magic bytes/file structure, run antivirus/content scanner.
7. If valid: move/commit to final storage under a server-generated name.
8. On failure: delete temp file, return a safe Fault.
```

Never place a filename from `Content-Disposition` into a storage path; use server-generated IDs and configured staging/quarantine directories protected against symlinks and path traversal. Ensure cleanup runs on exceptions or timeouts before commit.

### 13.3. Do Not Read Entire Attachments into RAM Unnecessarily

Anti-pattern:

```java
byte[] all = attachment.getInputStream().readAllBytes();
repository.save(all);
```

Even with a nominal 20 MiB cap, concurrent uploads or multiple parts can trigger heavy heap pressure. In Spring-WS with SAAJ, the message factory may also buffer payloads before the endpoint ever reads the stream; measure **actual peak memory** rather than looking only at the copy loop.

## 14. MTOM with JAXB: Configuring the Marshaller Per Contract

With an `xs:base64Binary` field and a compatible message factory, Spring OXM's `Jaxb2Marshaller` supports:

```java
marshaller.setMtomEnabled(true);
```

This property defaults to `false`.

**`DocumentMtomConfiguration.java`**:

```java
package com.example.documents.soap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class DocumentMtomConfiguration {

    @Bean
    public Jaxb2Marshaller documentMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
                "com.example.documents.contract");
        marshaller.setMtomEnabled(true);
        return marshaller;
    }

    @Bean
    public WebServiceTemplate documentTemplate(
            Jaxb2Marshaller documentMarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(documentMarshaller);
        template.setUnmarshaller(documentMarshaller);
        template.setDefaultUri(
                "https://partner.example.test/ws/documents");
        return template;
    }
}
```

**Prerequisites beyond this bean:** accurate JAXB-generated classes, Jakarta Activation/runtime, an attachment-capable SOAP/SAAJ or Axiom implementation, matching SOAP version bindings, a proper sender/transport, and matching security profiles. **Enabling MTOM does not replace any of those.**

### 14.1. JAXB `DataHandler` and `@XmlMimeType`

An abbreviated illustrative JAXB model:

```java
package com.example.documents.contract;

import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;

public class BinaryDocument {

    @XmlElement(name = "content", required = true)
    @XmlMimeType("application/pdf")
    private DataHandler content;

    public DataHandler getContent() {
        return content;
    }

    public void setContent(DataHandler content) {
        this.content = content;
    }
}
```

This is a **snippet showing the field/getter/setter**, not a complete root JAXB class ready for standalone marshalling. In contract-first projects, prefer generating models via XSD/XJC; depending on bindings, `content` may be `DataHandler` or `byte[]`. Never hand-write a class and alter the XSD just to fit a Java snippet.

### 14.2. Supplying Binary Data to DataHandler

For real files, construct `jakarta.activation.DataHandler` using `jakarta.activation.FileDataSource` or a custom `DataSource`. However:

- The file path must come from an application-authorized source.
- The MIME type must be verified—do not rely solely on file extensions.
- The underlying stream/file must survive until SOAP serialization finishes.
- The JAXB/MTOM runtime may read multiple times or buffer depending on implementation.
- Never manually inject an `xop:Include` string into a JAXB property.

### 14.3. Do Not Expect `xop:Include` to Appear Every Time

MTOM is an **optimization mechanism**; the message factory or binding may keep base64 inline depending on thresholds or configuration. Good tests assert **identical reconstructed binary values**, alongside dedicated wire tests when a partner **mandates** multipart optimized transmission.

### 14.4. Checking `isXopPackage()`

`MimeMessage` exposes `isXopPackage()` to reflect whether the implementation treats the message as an XOP package, and `convertToXopPackage()` to convert when appropriate. Do not call `convertToXopPackage()` arbitrarily on every message to "force" MTOM; understand message factory and XOP constraints first. **Configuring JAXB/SOAP message factories and running interop tests** is the proper path.

## 15. Common Content-ID Pitfalls

| Error | Symptom | Remediation |
| --- | --- | --- |
| XML `cid:pdf-42@example.test` vs. MIME ID `<pdf-43@example.test>` | Attachment not found. | Generate reference and part ID from a single shared value; add matching tests. |
| Embedding `<...>` in the URI | `cid:<pdf-42@example.test>` violates expected profile. | Distinguish MIME header syntax from CID URI syntax. |
| Calling `getAttachment("cid:pdf-42@example.test")` | Not found if the API expects the bare ID. | Strip/canonicalize ID and test the implementation. |
| Incorrect `%` encoding | Decoded URI differs from header ID. | Apply RFC 2392 rules and test special character encoding. |
| Duplicate Content-ID across parts | Parser picks wrong part or behaves inconsistently. | Reject duplicate IDs per profile to avoid ambiguity. |
| `start` points to PDF instead of SOAP | Root XML parsing fails. | Match `start` against the root `Content-ID`. |
| Missing `start` while root is second part | Parser assumes the first part is the root. | Set `start` explicitly or place SOAP first per contract. |
| XML has `contentRef` but no MIME part | Payload looks valid while file is absent. | Test both payload and attachment presence. |
| MIME part sent without payload reference | Orphaned attachment wastes resources or widens attack surface. | Inspect and cap unreferenced parts. |
| Using filename as Content-ID | Wrong linking key. | Keep MIME `Content-ID` independent of `Content-Disposition filename`. |
| Body contains `https://...` instead of `cid:` | Application may fetch external URLs unintentionally. | Allowlist `cid` scheme; never fetch external URLs when a part is missing. |

### 15.1. Matching Content-ID Alone Is Not Enough

Even when `getAttachment(contentId)` returns an object, verify:

- Is the part in an allowed format?
- Does its actual size stay within limits?
- Is it free of malware or malformed structures?
- Is the caller authorized to access/upload this file?
- Do hashes/metadata match if required by the contract?
- Does the WS-Security policy protect both payload and attachment and bind them together?

## 16. WS-Security, Signatures, and Attachment Integrity

This is an especially common source of confusion: **HTTP/TLS secures a transport channel**, whereas **WS-Security protects SOAP messages** across the signed/encrypted scopes.

### 16.1. A Signed SOAP Body Does Not Automatically Cover MIME Parts

If a WS-Security signature only signs a SOAP Body containing:

```xml
<doc:contentRef>cid:pdf-42@example.test</doc:contentRef>
```

then the signature protects **the reference string**, but **not necessarily the bytes of the PDF attachment**. An intermediary gateway or attacker across a weak trust boundary could swap the bytes while keeping the CID intact if the security profile omits signing the attachment part.

For MTOM/XOP, signing must respect the **SOAP Infoset** and interactions between canonicalization, XOP, and attachment bytes. Never assume "because `xop:Include` is inside the Body, the PDF is definitely signed".

### 16.2. Policy Options

- Use the **WS-Security attachment signature/encryption profile** if both partner systems and security stacks support it, and verify which parts are actually signed.
- If the contract places a file hash inside the SOAP Body, protect the integrity and authenticity of **that hash** per security policy, then compare **received attachment bytes** against it. This is a complementary check, not equivalent to all properties of WS-Security attachment transforms.
- Use mTLS/TLS for transport while understanding exactly where TLS terminates at gateways.
- Defend against XML Signature Wrapping, duplicate IDs/part ambiguity, and verify the exact XML **processed by the endpoint**.
- Keep authorization anchored to the **authenticated principal + operation + tenant + resource**, never filename or CID.

### 16.3. Hashes and Signed Metadata

If a payload contains:

```xml
<doc:sha256>6f5902ac237024bdd0c176cb93063dc4...</doc:sha256>
```

that is only an **illustrative truncated value, not a complete SHA-256**. In production, store the full hash (64 hex characters for SHA-256) and verify against actual bytes. If the hash is not signed or authenticated via a trusted channel, an attacker can replace both the file and the hash.

### 16.4. SOAP Faults and Authentication

If an attachment is missing, fails hash checks, exceeds limits, or lacks authorization, return a contract-appropriate SOAP Fault once inside the SOAP pipeline. Failures occurring **before SOAP parsing** (HTTP 413, gateway rejection, mTLS handshake) may have no SOAP Fault. Do not expect `EndpointExceptionResolver` to catch transport-level attachment errors.

## 17. MIME Types and Filenames Are Untrusted Input

### 17.1. `Content-Type` Is Just a Label

A MIME part may declare:

```mime
Content-Type: application/pdf
```

while its bytes belong to another format. Inspect magic bytes/signatures, PDF structure if required, active content policies, and run antivirus checks. Never treat `Content-Type` as proof of safety.

### 17.2. `Content-Disposition filename` Is Not a Storage Path

`filename="report.pdf"` can help with display, but:

- It may contain `../`, special characters, or reserved names.
- It may collide with other files or trigger Unicode normalization issues.
- MIME headers have multiple encoding variants.
- It may leak client machine paths or private metadata.
- It is not the MIME `Content-ID`.

Generate an internal **storage key**, keep the original filename strictly as sanitized metadata, and never base authorization on it.

### 17.3. ZIP, XML, Office, and Polyglot Files

A ZIP file of a few MB can decompress into gigabytes. XML attachments can carry DTDs/entities; Office documents can carry macros; PDFs can contain active content. Enforce limits on **decompressed size**, entry counts, MIME allowlists, and application scanning—never rely solely on `Attachment.getSize()`.

## 18. Size Limits, Memory, and Backpressure

A MIME package consumes resources across multiple layers:

```text
HTTP connector buffering
 → SOAP/SAAJ message parsing
 → MIME parsing and attachment object
 → JAXB unmarshal
 → application reading attachment stream
 → scanning and storage
```

A cap inside the application service **does not prevent** the server from exhausting memory before the endpoint runs. Therefore:

1. Enforce **request-body size limits at the gateway and Servlet container**.
2. Cap **MIME part count**, individual part size, and total package size.
3. Harden XML parsers and limit depth/complexity.
4. Use streaming or disk-backed buffering if supported and tested on your stack.
5. Bound concurrent uploads and enforce read timeouts.
6. Protect against **zip bombs**, malware, and active content.
7. Monitor heap, temp disk, file descriptors, and network throughput.
8. Define retries and idempotency when uploads mutate state.

### 18.1. SAAJ and Streaming

Spring-WS `SaajSoapMessageFactory` builds on SAAJ/DOM. Do not assume an attachment `InputStream` streams end-to-end straight from the socket. Some MIME implementations buffer content, especially for logging, signing, or resending.

`AxiomSoapMessageFactory` has different streaming characteristics in supported versions. Never swap message factories just because "Axiom is faster" without checking Jakarta dependencies, MTOM, WSS4J, interoperability, and lifecycle behavior on your exact Spring-WS version.

### 18.2. Repeatable InputStreamSource

`MimeMessage.addAttachment(String, InputStreamSource, String)` warns that the source must open a **fresh stream on every call**. Implementations may call `getInputStream()` multiple times during serialization, signing, retries, or metadata calculation.

Options:

- `ByteArrayResource`: repeatable but heap-backed; fine for small files and tests.
- `FileSystemResource`: opens fresh streams, provided the file survives until serialization finishes.
- Custom one-shot streams: **not safe by default**; consider spooling to disk or using a contract-supported streaming API.

## 19. HTTP Framing of Multipart: CL, Chunked, and MIME Boundaries

A multipart SOAP request is **a single HTTP entity**. HTTP/1.1 can use either:

```http
Content-Length: 2097152
```

or:

```http
Transfer-Encoding: chunked
```

depending on the sender and whether length is known upfront.

**Never send both `Content-Length` and `Transfer-Encoding` in HTTP/1.1.** Having MIME `Content-Transfer-Encoding: binary` inside a part does not alter this HTTP rule.

### 19.1. Do Not Compute Length From Just the PDF or SOAP XML

For multipart, HTTP content length covers:

- MIME root part headers and SOAP bytes.
- All binary part headers and bytes.
- All MIME boundaries, CRLFs, and terminators.
- HTTP representation transformations such as compression if applied.

Manually setting `Content-Length` to the file size or Java String length causes truncated or extra reads, dropped attachments, or gateway rejections.

### 19.2. HTTP 411/413/502 Do Not Become SOAP Faults Automatically

- **411 Length Required**: an HTTP component requires a request content length by policy.
- **413 Content Too Large**: payload exceeds limit.
- **502 Bad Gateway**: gateway error communicating upstream; may stem from transport issues.
- **SOAP Fault**: inside a SOAP Envelope once the request enters the SOAP pipeline.

Do not catch every HTTP failure and turn it into `DocumentNotFound`. Distinguish transport, protocol, MIME validation, security, and domain errors.

### 19.3. Avoid Blind Retries

If `SubmitDocument` persists a file but the HTTP response is lost on the wire, the client may assume failure. Retrying without an idempotency key risks duplicate records or unintended overwrites. Design document IDs, request IDs, hashes, transactions, and idempotency per business requirements.

## 20. Testing Spring-WS Clients with `MockWebServiceServer`

`MockWebServiceServer` intercepts SOAP requests from `WebServiceTemplate` in tests without opening real HTTP sockets. You can write a custom `RequestMatcher` to inspect **attachment objects** on the message.

### 20.1. Testing Sending a Small MIME Attachment

**`SubmitDocumentAttachmentTest.java`** (demonstrating the full callback/test flow):

```java
package com.example.documents.soapclient;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import java.nio.charset.StandardCharsets;
import java.io.StringWriter;

import javax.xml.transform.stream.StreamResult;

import org.junit.jupiter.api.Test;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class SubmitDocumentAttachmentTest {

    @Test
    void sendsPayloadAndMatchingContentId() throws Exception {
        byte[] pdf = "%PDF-1.7\nfake-test-file"
                .getBytes(StandardCharsets.UTF_8);

        String id = "pdf-test-42@example.test";
        String xml = """
            <doc:SubmitDocumentRequest
                xmlns:doc="urn:example:documents:v1">
                <doc:documentId>DOC-2026-0042</doc:documentId>
                <doc:contentRef>cid:pdf-test-42@example.test</doc:contentRef>
                <doc:declaredMediaType>application/pdf</doc:declaredMediaType>
            </doc:SubmitDocumentRequest>
            """;

        WebServiceTemplate template = new WebServiceTemplate();
        MockWebServiceServer server =
                MockWebServiceServer.createServer(template);

        server.expect((uri, message) -> {
            assertEquals(
                    "https://partner.example.test/ws/documents",
                    uri.toString());
            assertTrue(message instanceof MimeMessage);
            MimeMessage mime = (MimeMessage) message;

            Attachment attachment = mime.getAttachment(id);
            assertNotNull(attachment);
            assertEquals("application/pdf",
                    attachment.getContentType());

            try (var in = attachment.getInputStream()) {
                assertArrayEquals(pdf, in.readAllBytes());
            }
        }).andRespond(withPayload(new StringSource("""
            <doc:SubmitDocumentResponse
                xmlns:doc="urn:example:documents:v1">
                <doc:accepted>true</doc:accepted>
                <doc:trackingId>server-42</doc:trackingId>
            </doc:SubmitDocumentResponse>
            """)));

        StringWriter response = new StringWriter();

        boolean received = template.sendSourceAndReceiveToResult(
                "https://partner.example.test/ws/documents",
                new StringSource(xml),
                message -> {
                    ((MimeMessage) message).addAttachment(
                            id,
                            new ByteArrayResource(pdf),
                            "application/pdf");
                },
                new StreamResult(response));

        assertTrue(received);
        assertTrue(response.toString().contains("server-42"));
        server.verify();
    }
}
```

**To compile:** dependencies must include Spring-WS Test, JUnit Jupiter, a SAAJ runtime, and Jakarta Activation per dependency management. `ByteArrayResource` is for small tests only; do not use it for large production files.

This test proves **matching attachment ID, content type, and bytes inside the SOAP message**, but **does not prove multipart wire headers** or HTTP framing. Use a real HTTP test server for that.

### 20.2. Testing SOAPAction as Well

You can chain `RequestMatchers.soapAction("urn:example:documents:v1/SubmitDocument")` in the expectations when the callback sets the action. When asserting multiple conditions **on the same request**, chain `.andExpect(...)` on one expectation rather than expecting multiple separate HTTP requests.

### 20.3. What MockWebServiceServer Does Not Test

- Actual HTTP `Content-Type: multipart/related` and serialized MIME boundaries.
- Proper `Content-Length`/`Transfer-Encoding` on the wire.
- TLS/mTLS, reverse proxies, and certificate trust.
- MTOM/XOP content types and attachment streaming through a real HTTP sender.
- A partner SOAP stack's ability to deserialize or verify signatures.
- Servlet body size limits or gateway rejections.

## 21. Server Testing: MIME Parts, CID References, and Negative Cases

A Spring-WS dispatcher test using `MockWebServiceClient` verifies JAXB routing and SOAP Faults, but to test **attachments arriving at an endpoint**, you need request creators capable of building multipart SOAP messages or integration tests over real HTTP.

### 21.1. Required Test Cases

| Case | XML Payload | MIME parts | Expected outcome |
| --- | --- | --- | --- |
| A | `cid:pdf-42@example.test` | Matching PDF part ID | Processed if caller is authorized and bytes are valid. |
| B | `cid:pdf-42@example.test` | No part | Contract SOAP Fault/validation error; no file written. |
| C | `cid:pdf-42@example.test` | Only `pdf-43` present | Rejected; never falls back to URL/file. |
| D | `cid:pdf-42@example.test` | Two parts with same ID | Rejected or handled strictly per policy to prevent ambiguity. |
| E | `https://evil.example/file` | No part needed | Scheme rejected; external URL never fetched. |
| F | `cid:<pdf-42@example.test>` | Matching part ID | Rejected under conservative CID profile. |
| G | CID with valid RFC `%25` | Part ID containing literal `%` | Full RFC parser matches; conservative profile responds clearly. |
| H | `cid:pdf-42@example.test` | MIME claims PDF while bytes differ | File-type validation rejects. |
| I | Valid CID | 50 MiB on a 20 MiB-capped service | Blocked at gateway/stream limit and cleaned up. |
| J | Valid CID | Malware-infected PDF | Rejected by quarantine/scanner. |
| K | Valid CID | Part named `../../admin.pdf` | Filename never used as storage path. |
| L | Valid CID | File hash differs from signed metadata | Integrity check fails. |
| M | MTOM `xs:base64Binary` | `xop:Include` points to missing part | MTOM/XOP decode safely rejected. |
| N | Large MTOM binary | Valid MIME parts | JAXB reconstructs exact data with real optimization. |
| O | Authenticated caller lacking tenant rights | Valid MIME part | Authorization rejects before storing data. |
| P | Signed SOAP Body, unprotected attachment | Tampered part | Rejected if security profile requires attachment integrity. |
| Q | MIME root in second part with valid `start` | PDF first, SOAP second | MIME parser picks proper root per RFC 2387/profile. |
| R | MIME root part has wrong `Content-Type` | Valid XML bytes | Rejected/mapped as error per policy; never guessed. |
| S | SOAP 1.2 MTOM | Proper `application/xop+xml` + `start-info` | Client/server reconstruct Infoset cleanly. |
| T | Chunked HTTP multipart | Single entity with complete boundaries/parts | HTTP client/server frame properly without truncation. |

### 21.2. Wire-Level Tests

A real HTTP test can run a loopback stub server to:

1. Capture HTTP `Content-Type` and MIME boundary.
2. Read the unframed HTTP body bytes **after HTTP framing has been decoded by the HTTP parser**.
3. Use a compliant MIME parser to enumerate parts by boundary.
4. Verify `start` points to the SOAP root.
5. Verify `cid:` and Content-ID match, and part bytes match expectations.
6. Confirm no simultaneous CL+TE headers appear in HTTP/1.1.
7. Return SOAP responses/Faults per binding and verify client handling.
8. Run additional tests through HTTPS/mTLS and gateways as required.

Never hand-roll a MIME parser with `String.split("--boundary")` over binary bytes; boundaries, CRLFs, encodings, nesting, headers, and binary parts require a standards-compliant parser.

## 22. Optimizing Streaming and Memory: Do Not Rush to Claim "Zero-Copy"

A small benchmark matrix should compare:

| Size | Inline base64 | SwA | MTOM |
| --- | --- | --- | --- |
| 1 KiB | Cheap, simple. | MIME overhead may outweigh benefit. | May not optimize into a separate part. |
| 1 MiB | Base64 adds bytes and CPU cost. | Saves base64 overhead. | Optimizes binary on the wire. |
| 100 MiB | Prone to heap bloat if JAXB/SAAJ materializes. | Beneficial when real streaming is configured. | Beneficial when runtime supports real MTOM/streaming. |

These are **qualitative expectations**, not measured benchmarks. Actual results depend on message factory, SOAP security signing, gzip/MTOM, HTTP sender, gateways, and storage.

### 22.1. Streaming Here Does Not Mean Zero Buffering Elsewhere

Even when application code uses `InputStream`, these layers may buffer:

- MIME parser or SAAJ implementation.
- WS-Security signed/encrypted parts.
- Client logging interceptors.
- Retryable/repeatable HTTP entities.
- Gateway/WAF malware inspection.
- Servlet container or reverse proxy.

Production engineering means measuring **peak memory, temp disk, throughput, and latency** under concurrency and large payloads, not just the bytes returned by `BoundedAttachmentCopy.copy`.

### 22.2. Content-ID and Retries

When retrying the same business request, a client may generate a new Content-ID for each SOAP message. Content-ID identifies a **MIME part/message**, not a durable idempotency key. Use a verified business request ID/transaction ID and unique constraints at the application layer to prevent duplicate uploads.

## 23. Layer-by-Layer Troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| SOAP XML parse fails on multipart request | Wrong root part or `start` points to wrong CID. | Outer `type/start/boundary`, root Content-ID. |
| "Attachment not found" | `cid:` differs from `Content-ID`, missing part, bad percent-encoding. | Compare raw + canonicalized IDs, duplicate detection. |
| Client receives XML with missing file | Serialized SOAP Body only without adding MIME part. | `addAttachment` callback and wire test. |
| Media type says PDF, parser says not PDF | Spoofed `Content-Type`. | Magic bytes, file structure, scanner. |
| Large inputs trigger OOM | SAAJ/caching/logging or `readAllBytes()`. | Memory profile, size limits, streaming/caching. |
| Truncated attachment | HTTP CL/TE framing, proxy, malformed MIME boundary. | Capture raw wire bytes and `Content-Type`. |
| SOAP 1.2 client reports Unsupported Media Type | Wrong `start-info`, `application/xop+xml`, or SOAP version. | WSDL binding, MTOM package media types. |
| JAXB does not decode `xop:Include` | MTOM disabled or incompatible schema/model/marshaller. | `setMtomEnabled(true)`, generated classes, message factory. |
| Incompatible `DataHandler` API | `javax.activation` mixed with `jakarta.activation`. | Spring-WS/Jakarta versions, BOM, imports. |
| MTOM "enabled" yet wire sends base64 | Runtime skipped optimization or threshold/config differed. | XOP constraints, media types, tests. |
| Valid SOAP signature yet tampered file | Signed parts do not protect attachment bytes. | WS-Security attachment policy/hash checks. |
| Attachment stream drained by interceptor | Logging/AV consumed stream before endpoint without reset. | Repeatability, interceptor order, quarantine design. |
| Proxy returns HTTP 413/502 | Size/framing/gateway limit. | Gateway logs, transport metrics, wire framing. |
| `FileNotFound` during send | Source file deleted before sender serialized. | `FileSystemResource` lifecycle. |
| Upload succeeds yet retry creates duplicate | Missing idempotency/transaction boundary. | Business request ID, unique constraint, reconcile. |
| Mock tests pass, production fails | Untested MIME serialization, HTTP sender, or TLS. | Integration tests with real server/proxy. |

### 23.1. Concrete Investigation Procedure

```text
1. Did the HTTP request reach the server?
   → If not: sender/connection/TLS.

2. Is HTTP Content-Type multipart/related?
   → If wrong: message factory/binding.

3. Are boundary/start/type consistent?
   → If wrong: MIME package.

4. Does the root part carry a SOAP Envelope of the right SOAP version?
   → If wrong: SOAP parser/protocol.

5. Do payload QName and contract cid URI match?
   → If wrong: JAXB/XSD/WSDL.

6. Do attachment Content-ID and bytes match?
   → If wrong: linking / MIME parsing.

7. Do WS-Security/TLS/authorization pass?
   → If wrong: security boundary.

8. Does the app enforce limits, scan, and store safely?
   → If wrong: storage/validation.

9. Do SOAP responses/Faults and retries follow the contract?
   → If wrong: resolver/client/interoperability.
```

## 24. Common Anti-Patterns

### 24.1. Treating Multipart as `multipart/form-data`

SOAP with Attachments/MTOM normally uses `multipart/related`. Never convert it to REST-style `multipart/form-data` just because both have multiple parts; headers, contracts, and parsers differ.

### 24.2. Using Filename as Content-ID

Filename is display metadata; Content-ID is the MIME part identifier for referencing. The two can differ completely.

### 24.3. Allowing `cid` Fallback to HTTP Downloads

This opens SSRF or local file access whenever an attachment is missing. Look up only inside **the message currently being processed**.

### 24.4. Verifying Only the Signed SOAP Body Root

If security policy requires protecting binary bytes, sign/verify the attachment itself or a protected hash explicitly bound to it; a Body signature does not automatically cover MIME parts.

### 24.5. Calling `readAllBytes()` on Arbitrary Files

Creates OOM and resource exhaustion risks. Enforce streaming byte limits and configure limits upstream at the gateway before SOAP parsing.

### 24.6. Treating `getSize()` as a Hard Limit

The API can return `-1`, and declared sizes can disagree with actual bytes. Enforce limits while copying/streaming.

### 24.7. Manually Overriding `Content-Length` or `Transfer-Encoding`

That is HTTP framing for **the whole multipart entity**, not just the attachment. Let the HTTP sender generate it accurately and verify on the wire.

### 24.8. Manually Putting `xop:Include` in Business Fields

MTOM/XOP is an optimization of a base64 Infoset, not an arbitrary business XML tag. Let the serializer apply it per contract and message factory.

### 24.9. Trusting MIME `Content-Type` as Proof of Safety

MIME headers are sender-declared; validate actual file bytes/scans and authorization.

### 24.10. Storing Attachments in a Static Field on `@Endpoint`

Spring endpoints are typically singletons, so concurrent requests risk data leaks and race conditions. Process attachments strictly within request scope or controlled application services.

### 24.11. Using Content-ID as an Idempotency Key

CIDs can change across retries; use a separately protected business request ID.

### 24.12. Writing Only JAXB Unit Tests

JAXB tests do not verify MIME boundaries, CID normalization, HTTP senders, or partner security interoperability. Test all layers.

## 25. Practice Exercises with Answers

### Exercise 1 — Identifying the Root Part

Outer `Content-Type` has `start="<root-1@example.test>"`; inside the package, the PDF comes first and the SOAP XML comes second with Content-ID `root-1@example.test`. Which part is the root?

**Answer:** The second SOAP XML part, because `start` identifies the root by Content-ID. Never assume the first part is the root when `start` is specified.

### Exercise 2 — Matching CID

The SOAP Body has `cid:invoice-42@example.test`. Which part matches?

**Answer:** The part with `Content-ID: <invoice-42@example.test>`. Angle brackets belong to the MIME header; the URI omits them.

### Exercise 3 — Percent-Escaped Content-ID

The header is `Content-ID: <file%42@example.test>`. Which ID does `cid:file%2542@example.test` point to?

**Answer:** After proper RFC 2392 decoding, `%25` represents `%`, so the target CID is `file%42@example.test`. Do not use a form URL decoder that turns `+` into spaces.

### Exercise 4 — How Does SwA Differ from MTOM?

Two systems both send `multipart/related`. System A has `contentRef=cid:...` typed as `xs:anyURI`; System B has `xs:base64Binary` replaced by `xop:Include` on the wire. Are they the same XML contract?

**Answer:** No. System A uses an application-level link to a MIME part; System B uses XOP optimization of a base64 value in the XML Infoset. They require matching clients and WSDL/binding/profile definitions.

### Exercise 5 — Can MIME Type Be Trusted?

An attachment declares `application/pdf`, yet its bytes do not begin with a valid PDF structure. What should happen?

**Answer:** Reject/quarantine per file validation policy; never trust the `Content-Type` header. Check magic bytes, structure, malware, and size limits.

### Exercise 6 — Missing Part

The SOAP Body contains `cid:doc-42@example.test`, but the MIME message lacks that ID. Should the server fetch `https://.../doc-42`?

**Answer:** No. A CID URI looks up local MIME parts only; falling back to network or filesystem fetches creates SSRF/path traversal risks. Return a safe contract error.

### Exercise 7 — Unknown Size Upfront

`attachment.getSize() == -1`, and the application limit is 20 MiB. May you read everything first and check length afterward?

**Answer:** No. Read in chunks, count bytes, and abort as soon as the limit is exceeded. Also enforce gateway/transport caps upstream of the endpoint.

### Exercise 8 — Single-Use InputStreamSource

A client calls `addAttachment(id, source, "application/pdf")` where `source.getInputStream()` returns a one-shot stream. What is the risk?

**Answer:** The Spring-WS MIME implementation may invoke `getInputStream()` multiple times; requests can fail or lose bytes during serialization/retries. Use a repeatable `Resource` or controlled disk spooling.

### Exercise 9 — MTOM and JAXB

The XSD uses `xs:base64Binary`, yet the client always emits inline base64. What should you inspect?

**Answer:** `Jaxb2Marshaller.setMtomEnabled(true)`, JAXB-generated model/`DataHandler`, SOAP message factory, optimization conditions, SOAP version, and wire captures. Setting one flag does not force every binary value into a MIME part.

### Exercise 10 — XML Signature

WS-Security signs only `contentRef` inside the SOAP Body. An attachment's bytes are altered while keeping the same CID. Does the Body signature detect this?

**Answer:** Not necessarily. Signing the reference string does not automatically sign the attachment bytes; you need an attachment signature policy or a signed hash verified against actual bytes, along with principal/tenant authorization.

### Exercise 11 — HTTP Headers

A multipart SOAP request has MIME part header `Content-Transfer-Encoding: binary` and HTTP header `Transfer-Encoding: chunked`. Do these contradict each other?

**Answer:** No. The two headers operate at **different layers**. However, HTTP/1.1 must never send `Content-Length` alongside HTTP `Transfer-Encoding` per RFC 9112.

### Exercise 12 — Filename and Security

A part has `filename="../../private.pdf"`. Can you append this filename to the upload path?

**Answer:** No. Caller-supplied filenames must be sanitized and kept only as metadata if appropriate; storage paths/keys must be server-generated and controlled.

### Exercise 13 — Mock Tests vs. Wire Tests

`MockWebServiceServer` confirms `mime.getAttachment(id)` and bytes match. Can you conclude that outer HTTP `Content-Type`, boundaries, and chunked framing are valid?

**Answer:** Not yet. Mocks only inspect the SOAP message; integration tests through a real HTTP sender/server are needed to verify MIME package serialization and framing.

### Exercise 14 — Duplicate Content-ID

Two MIME parts both carry `doc-42@example.test` with different contents. One API returns the first part. Is this safe?

**Answer:** No. Part selection can differ between the signature validator and the application parser. Reject ambiguity and align canonicalization/profiles.

### Exercise 15 — Choosing Limits

A system allows 20 MiB files yet receives 30 attachments per SOAP message across concurrent requests. Is a per-file cap sufficient?

**Answer:** No. Cap **total package size, part count, per-part size, concurrent uploads, memory/temp disk, timeouts**, and enforce limits at the gateway before the parser.

### Exercise 16 — SOAP Fault and HTTP 413

A gateway blocks a 500 MiB multipart request with HTTP 413 while the client expects a typed SOAP Fault. What happened?

**Answer:** The request was blocked **before reaching the SOAP dispatcher**, so there may be no SOAP Fault. Clients must distinguish transport/HTTP errors from server-generated SOAP Faults.

## 26. Pre-Release Checklist for MIME Attachment Integrations

- [ ] Contract explicitly specifies inline base64, SwA, or MTOM/XOP—never inferred merely from `multipart/related`.
- [ ] XSD/WSDL and profile define binary fields or CID references with accurate semantics.
- [ ] SOAP version, binding, and HTTP `Content-Type` match partner requirements.
- [ ] `multipart/related` includes `boundary`, `type`, and `start`/`start-info` per profile.
- [ ] SOAP root part is resolved accurately by Content-ID, independent of part order when `start` is present.
- [ ] Every `cid:` resolves to exactly one part with the matching `Content-ID`.
- [ ] Percent-encoding/canonicalization follows RFC 2392 or an agreed conservative CID profile.
- [ ] Neither filenames nor HTTP URLs are used as CIDs, and external URLs are never fetched as fallback.
- [ ] Duplicate Content-IDs and disallowed orphan parts are rejected per policy.
- [ ] Attachment `Content-Type`/`Content-Disposition` are treated as untrusted metadata.
- [ ] Caps exist for HTTP body, total MIME package, part count, per-part size, and decoded/decompressed bytes.
- [ ] `InputStream`s are closed and real streaming is measured; large files are not loaded wholly into heap.
- [ ] Any `InputStreamSource` can open fresh streams if the implementation re-reads.
- [ ] If using MTOM, `Jaxb2Marshaller` and the message factory support it, and generated JAXB classes match the schema.
- [ ] `xop:Include` is not manually placed into business models.
- [ ] WS-Security/TLS signatures and attachment/hash integrity per policy are verified in real runs.
- [ ] Authentication and tenant/resource authorization are enforced before persisting data.
- [ ] Malware scanning/quarantine, magic-byte validation, and server-generated storage keys are active.
- [ ] SOAP Faults never expose file paths, tokens, private keys, tenant data, or internal host details.
- [ ] HTTP CL/TE framing is managed by the sender/container and tested on the wire with large multiparts.
- [ ] Unit tests cover CID parsing, missing/duplicate IDs, size caps, MIME mismatches, and cleanup.
- [ ] `MockWebServiceServer` tests payload/attachments alongside HTTP integration tests verifying MIME boundaries/bytes.
- [ ] Interoperability tests run across SOAP 1.1/1.2, SwA/MTOM, WSDL client codegen, and TLS/mTLS/WS-Security with partners.
- [ ] Write-operation retries use idempotency/reconciliation, never relying on CID as an idempotency key.
- [ ] Logging/tracing never retains raw binaries or WS-Security tokens by default.
- [ ] When upgrading Spring-WS, Jakarta, or HTTP senders, re-verify MIME/MTOM serialization and interoperability.

## 27. Official References

The Java APIs illustrated are cross-checked against **Spring Web Services 4.1.4**, while MIME/CID/XOP rules follow the specifications below. When using Spring-WS 5.x or legacy releases, check packages, message factories, Jakarta Activation, JAXB runtimes, and dependency management for your **exact branch**.

1. [Spring-WS 4.1.4 — Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — message factories/SAAJ/Axiom, MTOM, and SOAP client/server.
2. [Spring-WS — MimeMessage API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/mime/MimeMessage.html) — `addAttachment`, `getAttachment`, `getAttachments`, `isXopPackage`, and `convertToXopPackage`.
3. [Spring-WS — Attachment API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/mime/Attachment.html) — `getContentId`, `getContentType`, `getSize`, and `getInputStream`.
4. [Spring-WS — SoapMessage API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/SoapMessage.html) — SOAP message extending MIME message, SOAP Header/Body.
5. [Spring-WS — MessageContextMethodArgumentResolver](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/adapter/method/MessageContextMethodArgumentResolver.html) — receiving `MessageContext` in `@Endpoint`.
6. [Spring Framework — Jaxb2Marshaller API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html) — `setMtomEnabled(boolean)` and JAXB marshalling.
7. [Spring-WS — MockWebServiceServer](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/MockWebServiceServer.html) and [RequestMatcher](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatcher.html) — SOAP client tests with custom matchers.
8. [RFC 2387 — The MIME Multipart/Related Content-type](https://www.rfc-editor.org/rfc/rfc2387.html) — `type`, `start`, `start-info`, and root part.
9. [RFC 2392 — Content-ID and Message-ID URLs](https://www.rfc-editor.org/rfc/rfc2392.html) — `cid:`, `< >` header brackets, and percent-encoding.
10. [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html) — Content-Length/Transfer-Encoding framing and risks of conflicting headers.
11. [W3C — XML-binary Optimized Packaging (XOP)](https://www.w3.org/TR/xop10/) — `xop:Include`, XML Infoset reconstruction, and MIME packaging.
12. [W3C — SOAP Message Transmission Optimization Mechanism (MTOM)](https://www.w3.org/TR/soap12-mtom/) — optimized `multipart/related` serialization and SOAP 1.2 HTTP binding.
13. [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl11/) — operations/messages/bindings and MIME extensions.
14. [Jakarta XML SOAP with Attachments](https://jakarta.ee/specifications/soap-attachments/) — foundation for SAAJ and SOAP attachments.

**Example scope:** client/endpoint/test code targets Java 17+, Spring-WS 4.1.x, and includes domain interfaces and JAXB-generated classes not fully implemented in this article. Snippets distinguish real APIs, architectural skeletons, and simulated fixtures; Maven/Gradle/JUnit were not executed in this workspace. Before production use, verify against real partner bindings, generated models, security profiles, and HTTP/gateway infrastructure.

## Summary

**`multipart/related` packages multiple MIME parts; `Content-ID` identifies each part; `cid:` URIs connect SOAP content to the corresponding binary part.** `start` identifies the SOAP root part, `boundary` separates parts, and `type` must match the root's media type. Angle brackets `<...>` belong to MIME `Content-ID` headers, while `cid:...` appears in XML/URIs per RFC 2392.

The most critical rule in contract-first SOAP services is **never confusing SwA with MTOM/XOP**: SwA uses a contract/application-defined attachment link, whereas MTOM optimizes transmitting `xs:base64Binary` while preserving the XML Infoset. With Spring-WS, use `MimeMessage.addAttachment/getAttachment` or JAXB MTOM configuration appropriately, validate CIDs and bytes consistently, cap resources, protect attachments under WS-Security/integrity policies, test both SOAP messages and real MIME/HTTP wire output, and enforce clear authorization and idempotency. Only then are attachments **accurately bound to the payload, transmitted safely, and reliably interoperable across enterprise systems**.
