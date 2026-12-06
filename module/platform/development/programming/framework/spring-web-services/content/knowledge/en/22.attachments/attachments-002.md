# SOAP with Attachments, MTOM, XOP, and Their Distinct Purposes

A SOAP service does not always exchange only small text fields. In enterprise integrations, messages may also carry **contract PDFs**, **receipt images**, **reconciliation XML files**, **scanned document photos**, or documents tens of megabytes in size. Putting all binary bytes directly into XML usually requires encoding the data as **Base64**. This is valid under XML Schema, but it increases payload size, adds encoding/decoding work, and can consume significant memory.

Three related concepts are often grouped together under the umbrella term "SOAP attachment":

- **SOAP with Attachments (SwA)**: a model that packages a SOAP Envelope alongside other MIME parts in a `multipart/related` message. The parts are attached next to the Envelope, but they do **not automatically** become the content of an `xs:base64Binary` element inside the SOAP Body.
- **XML-binary Optimized Packaging (XOP)**: a serialization mechanism that optimizes **binary data that logically exists as Base64 content in the XML Infoset** by replacing its text representation with `xop:Include` referencing a binary part in the MIME package.
- **Message Transmission Optimization Mechanism (MTOM)**: a SOAP transmission optimization mechanism built on XOP that preserves the semantics of the SOAP message while allowing binary data to travel as a binary part instead of a long Base64 string.

In the **SPRING_WEB_SERVICES** module, we learn **contract-first** SOAP development with XSD/WSDL, JAXB/OXM mapping, `@Endpoint` and `WebServiceTemplate`, and safe operation with SOAP Faults, interceptors, XML security, WS-Security, TLS/certificates, and interoperability testing. This lesson helps you choose **the right attachment mechanism** rather than merely setting `multipart/related` on an HTTP request and assuming every SOAP client understands it.

> **Key takeaway:** SwA is an **attachment packaging** model; XOP is an **optimized serialization of XML containing Base64**; MTOM is a **SOAP message optimization mechanism** built on XOP. A file inside a MIME package does not automatically mean JAXB will map it into a `byte[]` or `DataHandler` field, and enabling MTOM does not mean every file is always sent as a separate MIME part.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish SwA, XOP, and MTOM by **purpose**, **wire format**, **relationship to the SOAP Infoset**, and **contract description**.
2. Read the structure of `multipart/related`, MIME boundaries, the root SOAP part, `Content-ID`, and `cid:...` references.
3. Explain how `xs:base64Binary` remains in the XML contract even though MTOM can transmit binary data outside Base64 strings.
4. Identify the roles of `xop:Include`, `application/xop+xml`, MIME `Content-Type`, and `Content-Transfer-Encoding` on an optimized wire message.
5. Design XSD/WSDL for an operation that submits a document and returns a receipt, without confusing `wsdl:part` with an arbitrary MIME attachment.
6. Use JAXB `byte[]`, `jakarta.activation.DataHandler`, `@XmlMimeType`, and `Jaxb2Marshaller.setMtomEnabled(true)` in the right context.
7. Distinguish automatic MTOM handling via OXM from manually adding/reading MIME attachments with Spring-WS APIs.
8. Design lifecycles for handling large files, streams, attachments, and connections to prevent "stream closed" errors or heap exhaustion.
9. Recognize the security boundaries of TLS, WS-Security, XML Signature, and attachment signing; validate size, content type, malware, and access control.
10. Test sending/receiving **on the real wire**, including SOAP 1.1/1.2, multipart boundaries, Faults, and interoperability across SOAP stacks.

## 2. Why Does SOAP Need Ways to Transmit Binary Data?

XML is a character-based format. Arbitrary binary bytes such as `0x00`, compressed image bytes, or PDFs cannot be placed verbatim as XML text content in a universal way. XML Schema supports the `xs:base64Binary` type to represent bytes as character strings.

Example with four bytes:

```text
Original bytes:         41 42 43 44  (hex)
Illustrative chars:     A B C D
Base64:                 QUJDRA==
```

Base64 represents three bytes as four characters (before padding), so the theoretical size overhead is roughly **33%** for sufficiently large data. Beyond network bandwidth, the system must also:

- Encode on the sender side and decode on the receiver side.
- Hold Strings, byte arrays, or buffers in memory depending on the implementation.
- Serialize XML and parse/unmarshal elements with huge Base64 content.
- Log or process XML that is much larger than the business metadata requires.

For example, placing a 12 MiB PDF into `xs:base64Binary` can produce a Base64 string of roughly **16 MiB**, excluding the SOAP Envelope, transport encoding, or temporary copies on the heap. This is a **mathematical estimate**, not a specific Spring-WS benchmark measurement.

### When Is Direct XML Base64 Still Reasonable?

- Very small payloads, such as thumbnails or hash bytes of a few dozen bytes.
- Partners that only support plain SOAP XML without multipart/MTOM support.
- Operational complexity of MIME outweighs the size reduction benefit.
- The contract specifies `xs:base64Binary`, data is small, and the provider chooses not to optimize.

MTOM **does not change the business meaning** of the byte value in the XML Infoset. That is why it is often the right choice when an existing XSD contract needs to carry large binary payloads.

## 3. Quick Comparison: SwA, XOP, MTOM, and Inline Base64

| Criterion | Base64 in SOAP Body | SwA | XOP | MTOM |
|---|---|---|---|---|
| Purpose | Represent bytes validly in XML | Attach extra MIME parts alongside the SOAP Envelope | Optimize serialization of an XML Infoset containing Base64 | Optimize SOAP message transmission using XOP |
| XML Body contains | Base64 text | SOAP content; may contain `cid:` references per contract/profile | `xop:Include` at optimized locations | SOAP payload serialized as XOP when optimized |
| File resides in separate MIME part | No | Yes | Yes when XOP-packaged | Yes when MTOM actually optimizes |
| XML Infoset has `xs:base64Binary` | Yes | Not automatically | Yes, via logical reconstruction | Yes, identical semantics before/after optimization |
| Suitable contract | XSD `xs:base64Binary` | WSDL MIME binding/profile or `cid` convention | Used inside XML serialization mechanics | XSD `base64Binary` + MTOM capability/policy |
| JAXB relevance | `byte[]`/binary mapping | May require separate MIME part handling | `DataHandler`/JAXB optimization | `Jaxb2Marshaller` with MTOM enabled |
| Interoperability considerations | Standard XML clients generally handle it | Requires matching SwA/profile support | Requires understanding XOP packaging | Both ends must support MTOM with matching binding |
| Risks | Large XML/high heap usage | Detached parts/URI references, signing attachments | Misresolved Content-ID, stream lifecycle | Assuming MIME parts are automatically signed/verified |

SwA → XOP → MTOM are **not** three "sequential upgrade versions" that you can switch between simply by changing the MIME `Content-Type`. They address different needs and carry different interoperability contracts.

## 4. Three Layers to Distinguish: HTTP, MIME, and SOAP Infoset

An MTOM SOAP request typically spans three layers:

```mermaid
flowchart TD
    A["HTTP POST + Content-Type: multipart/related"] --> B["MIME package"]
    B --> C["Root part: SOAP/XOP XML"]
    B --> D["Binary part: PDF, JPEG, ..."]
    C --> E["xop:Include href=cid:..."]
    E --> D
    C --> F["SOAP Envelope/Body logical infoset"]
    D --> F
    F --> G["XSD base64Binary and JAXB"]
```

Explanation:

1. **HTTP transport** carries a MIME package, not just a single XML string.
2. **MIME multipart/related** splits the body into parts separated by a `boundary`.
3. **Root part** holds the SOAP Envelope or appropriate XML serialization.
4. **Non-root parts** hold the actual bytes, typically identified by `Content-ID`.
5. **XOP processor** resolves `xop:Include` to reconstruct the Base64 semantics in the XML Infoset.
6. **Spring-WS/JAXB** reads the logical payload per XSD rather than requiring application code to manually replace `xop:Include` with a Base64 string.

### Do Not Confuse the Different "Bodies"

- **HTTP message body**: all bytes after the HTTP headers; with MTOM this is the entire MIME package.
- **MIME part body**: the bytes of a single MIME part.
- **SOAP Body**: the `soap:Body` element inside the SOAP Envelope.
- **Business payload**: the business element inside the SOAP Body, e.g., `doc:SubmitDocumentRequest`.

This distinction matters during troubleshooting. Feeding the entire HTTP multipart body into an XML parser expecting a SOAP Body fails immediately on the MIME boundary line, rather than raising an XSD or SOAP error.

## 5. Sample Contract: Submitting a PDF and Returning a Receipt ID

Suppose an enterprise system has a `SubmitDocument` operation. The client sends a PDF along with metadata, and the server returns an ID and confirmation digest. Contract namespace:

```text
urn:example:documents:v1
```

XSD `documents-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:doc="urn:example:documents:v1"
    xmlns:xmime="http://www.w3.org/2005/05/xmlmime"
    targetNamespace="urn:example:documents:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="DocumentIdType">
        <xs:restriction base="xs:token">
            <xs:minLength value="1"/>
            <xs:maxLength value="64"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="SubmitDocumentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="doc:DocumentIdType"/>
                <xs:element name="fileName" type="xs:string"/>
                <xs:element name="contentType" type="xs:string"/>
                <xs:element name="fileContent"
                            type="xs:base64Binary"
                            xmime:expectedContentTypes="application/pdf"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitDocumentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="doc:DocumentIdType"/>
                <xs:element name="documentId" type="doc:DocumentIdType"/>
                <xs:element name="digestSha256" type="xs:hexBinary"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

**Meaning of the fields:**

- `fileContent` has XSD type `xs:base64Binary`. This is what enables MTOM/XOP optimization; the logical value of the element is bytes.
- `xmime:expectedContentTypes="application/pdf"` is an **XSD media-type hint** that can influence code generation/binding. It does not verify that the file is actually a PDF, does not replace MIME verification, and does not force MTOM to always activate.
- `contentType` is business metadata declared by the client; **never trust it blindly**. The server must check MIME headers and inspect actual file content per policy.
- `fileName` is a client-supplied name, **not a filesystem path** safe to use verbatim.
- `digestSha256` is the hash computed after the server receives the content; it supports business integrity checks when returned in an authenticated response, but **does not replace XML Signature/WS-Security**.

You can omit `xmime:expectedContentTypes` if you do not need code-generator hints. Conversely, never declare PDF content as `type="xs:string"`, flip on MTOM, and expect the framework to treat the string as binary.

### Example SOAP Body When NOT MTOM-Optimized

```xml
<doc:SubmitDocumentRequest
    xmlns:doc="urn:example:documents:v1">
    <doc:requestId>REQ-1001</doc:requestId>
    <doc:fileName>contract.pdf</doc:fileName>
    <doc:contentType>application/pdf</doc:contentType>
    <doc:fileContent>JVBERi0xLjQK...</doc:fileContent>
</doc:SubmitDocumentRequest>
```

`JVBERi0xLjQK...` is an **abbreviated Base64 sample**, not a complete PDF file and not valid verbatim for `xs:base64Binary` validation. On the real wire when unoptimized, `fileContent` must contain a valid Base64 lexical string covering all bytes.

### WSDL 1.1: Operations Do Not Change Because of MTOM

In a document/literal binding, the input message typically references:

```xml
<wsdl:message
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:doc="urn:example:documents:v1"
    name="SubmitDocumentInput">
    <wsdl:part name="parameters"
               element="doc:SubmitDocumentRequest"/>
</wsdl:message>
```

The output message references `doc:SubmitDocumentResponse`. `wsdl:operation` and `soap:body use="literal"` define the SOAP contract. When MTOM is applied to the same logical Infoset, **you do not create a separate operation just because the bytes move into a separate MIME part**.

If the contract mandates MTOM via policy, publish and test the appropriate **MTOM policy assertion** compatible with your partner's stack; having `xs:base64Binary` alone does not guarantee the server always accepts or sends MTOM.

## 6. SwA: What Does SOAP with Attachments Do?

SwA packages the SOAP Envelope as the root MIME part along with one or more attachment parts inside a `multipart/related` entity. An illustrative wire-like example (abbreviated, synthetic boundary and payload):

```http
POST /ws/documents HTTP/1.1
Host: partner.example.org
Content-Type: multipart/related;
  boundary="MIME_BOUNDARY_123";
  type="text/xml";
  start="<soap-root@example.org>"
SOAPAction: "urn:example:documents:SubmitDocument"

--MIME_BOUNDARY_123
Content-Type: text/xml; charset=UTF-8
Content-ID: <soap-root@example.org>

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <doc:SubmitDocumentRequest
        xmlns:doc="urn:example:documents:v1">
      <doc:requestId>REQ-1001</doc:requestId>
      <doc:attachmentRef>cid:pdf-1@example.org</doc:attachmentRef>
    </doc:SubmitDocumentRequest>
  </soap:Body>
</soap:Envelope>

--MIME_BOUNDARY_123
Content-Type: application/pdf
Content-ID: <pdf-1@example.org>
Content-Transfer-Encoding: binary

[PDF binary bytes omitted]
--MIME_BOUNDARY_123--
```

**Important:** the snippet above is an **SwA example with its own SOAP Body contract** using `doc:attachmentRef`; it **does not conform to the XSD in section 5** because that sample XSD defines `fileContent` as `base64Binary` rather than declaring `attachmentRef`. A real SwA contract must add a `cid` reference element or apply the WS-I Attachments Profile/`swaRef` with matching bindings. Do not compare this SwA example for XSD validity against the MTOM example without updating the contract.

### Identifying Characteristics of SwA

- HTTP `Content-Type` typically uses `multipart/related` with the root part containing SOAP XML, such as `text/xml` for SOAP 1.1.
- Attachment parts carry their own `Content-ID`, `Content-Type`, and raw bytes.
- The SOAP Body may reference attachments via `cid:...` URIs or rules described by the WSDL/profile.
- **There is no mandatory XOP logical reconstruction step** turning `cid:...` into an `xs:base64Binary` value just because SOAP uses MIME attachments.
- How the client retrieves the attachment depends on the **contract/profile**, MIME reader, and application mapping; JAXB does not automatically infer that any `attachmentRef` represents PDF bytes.

### When Is SwA Appropriate?

SwA is suitable for **legacy integration contracts** that already publish MIME attachments via WSDL MIME bindings or the WS-I Attachments Profile. It is also useful when documents travel as MIME parts independent of the SOAP business payload and partners agree on referencing and identification rules.

Do not adopt SwA for new designs simply because you want to "send multiple files" without checking client codegen support, signature requirements, `cid` management, and interoperability testing. For XSD contracts using `xs:base64Binary`, MTOM usually offers a cleaner data model when both sides support it.

## 7. MTOM and XOP: SOAP Retains the Same Logical Content

MTOM optimizes **binary values that logically appear in the XML Infoset as Base64 text**. When optimization is applied, XOP serialization replaces the Base64 text with an `xop:Include` element pointing to the binary MIME part.

Logical SOAP element:

```xml
<doc:fileContent xmlns:doc="urn:example:documents:v1">
    JVBERi0xLjQK...
</doc:fileContent>
```

The optimized wire form looks like:

```xml
<doc:fileContent
    xmlns:doc="urn:example:documents:v1">
    <xop:Include
        xmlns:xop="http://www.w3.org/2004/08/xop/include"
        href="cid:pdf-1@example.org"/>
</doc:fileContent>
```

**Do not misunderstand this as the XSD changing `fileContent` from `xs:base64Binary` to a "complexType containing Include".** In the XOP model, `xop:Include` is a **serialization** construct used to reconstruct the element's logical bytes. An MTOM-aware JAXB/SOAP stack resolves the `cid` and returns the corresponding binary value.

### Why Is This Distinction Important?

- A schema validator fed only the **raw XOP XML fragment** may reject `xop:Include` inside an `xs:base64Binary` element.
- In a proper MTOM pipeline, XOP/MIME processing must reconstruct the **logical SOAP Infoset** before XSD/JAXB semantics are checked on that data.
- JAXB API consumers receive `byte[]` or `DataHandler`, not a business-meaningful `xop:Include` DOM node.
- WS-Security and XML Signature must follow MTOM/XOP-aware rules—do not simply sign the string `cid:...` and assume the binary content is protected.

**Interoperability implication:** if one side sends inline Base64 for `fileContent`, the other side can still process it under the `xs:base64Binary` contract unless policy mandates optimization. If the sender uses MTOM/XOP, the receiver must be able to decode the package rather than pointing a plain XML DOM parser at raw multipart bytes.

## 8. What Does an HTTP multipart/related MTOM/XOP Message Look Like?

A SOAP 1.1 MTOM wire example (simplified; real MIME headers and line endings must comply with the relevant RFCs):

```http
POST /ws/documents HTTP/1.1
Host: partner.example.org
SOAPAction: "urn:example:documents:SubmitDocument"
Content-Type: multipart/related;
  type="application/xop+xml";
  start="<rootpart@example.org>";
  boundary="MIME_BOUNDARY_456";
  start-info="text/xml"

--MIME_BOUNDARY_456
Content-Type: application/xop+xml;
  charset=UTF-8; type="text/xml"
Content-Transfer-Encoding: 8bit
Content-ID: <rootpart@example.org>

<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:doc="urn:example:documents:v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <soap:Body>
    <doc:SubmitDocumentRequest>
      <doc:requestId>REQ-1001</doc:requestId>
      <doc:fileName>contract.pdf</doc:fileName>
      <doc:contentType>application/pdf</doc:contentType>
      <doc:fileContent>
        <xop:Include href="cid:pdf-1@example.org"/>
      </doc:fileContent>
    </doc:SubmitDocumentRequest>
  </soap:Body>
</soap:Envelope>

--MIME_BOUNDARY_456
Content-Type: application/pdf
Content-Transfer-Encoding: binary
Content-ID: <pdf-1@example.org>

[PDF binary bytes omitted]
--MIME_BOUNDARY_456--
```

In this example:

1. `multipart/related` indicates the HTTP body is a package of multiple related MIME parts.
2. `type="application/xop+xml"` on the outer media type specifies that the root part uses XOP format.
3. `start="<rootpart@example.org>"` identifies the MIME root part via `Content-ID`.
4. `start-info="text/xml"` corresponds to the SOAP 1.1 XML context. For SOAP 1.2, the associated SOAP media type is `application/soap+xml`, with different action/content-type details.
5. The root part holds the SOAP Envelope and `xop:Include`.
6. `href="cid:pdf-1@example.org"` points to the MIME part with `Content-ID: <pdf-1@example.org>`.
7. The binary part holds the **actual PDF bytes**, not the Base64 string `JVBER...`.
8. The XSD still defines `fileContent` as `xs:base64Binary`.

**This is a wire sketch**, not a complete raw HTTP sample ready to paste into a client without proper CRLFs, `Content-Length`/chunked framing, and valid binary bytes. A message factory or SOAP library should generate MIME boundaries and Content-IDs instead of manual string concatenation.

### What If There Are Multiple Binary Fields?

Each optimized binary field can have its own `xop:Include` pointing to its corresponding MIME part; **small or unoptimized** binary fields may still appear inline as Base64. Never assume "having 3 `xs:base64Binary` fields guarantees exactly 3 binary MIME parts".

### Content-ID Is Not a Filename

`Content-ID` is a MIME part identifier, commonly referenced via the `cid:` URI scheme. It must never be treated as a filesystem path, an Internet download URL, or an unchecked client-supplied name. Any `cid` resolution logic must look up within **the current MIME package only** and reject duplicate, missing, or foreign references.

## 9. XOP Acts as a Serialization Optimization, Not a Business API

XOP does not define an `UploadFile` operation, does not require a separate REST endpoint, and does not handle file storage. It solely describes how to transmit an **XML Infoset containing binary text** as an optimized MIME package.

Data flow:

```text
Java bytes / DataHandler
    ↓ JAXB marshal / SOAP MTOM
Logical XML Infoset: xs:base64Binary value
    ↓ XOP serialization
XML root part: <xop:Include href="cid:..."/>
Binary MIME part: raw bytes
    ↓ HTTP transport
Receiver MIME/XOP decoding
    ↓ logical XML Infoset restored
JAXB unmarshal / schema validation
    ↓ Java bytes / DataHandler
```

XML constraints remain intact:

- The root QName `{urn:example:documents:v1}SubmitDocumentRequest` stays unchanged.
- `xs:sequence` still enforces the declared child element order.
- `fileContent` still has type `xs:base64Binary`.
- `fileName`/`contentType` remain business fields and do not automatically turn into MIME-only metadata.
- `xop:Include` does not grant authorization rules for the file.
- SOAP Headers and Faults follow the active SOAP version, not MIME part names.

### Conditions for XOP Optimization

XOP optimization does not mean arbitrary content in XML gets extracted. It targets binary content cleanly representable in **Base64 lexical form** under the XOP model. Regular XML strings, XML element structures, SOAP Fault reasons, or business IDs should not be "optimized" into arbitrary MIME parts.

## 10. Contract-First WSDL: SwA Bindings and MTOM Policies Differ

Two contract modeling approaches:

**A. MTOM Contract**

- Request/response XSD continues using `xs:base64Binary`.
- Document/literal WSDL defines SOAP Body message parts as usual.
- Policy/configuration indicates MTOM is supported or required; when using policy assertions, verify assertion namespaces and versions match the partner stack.
- Client codegen/JAXB may map binary content to `DataHandler` or `byte[]`.
- On the wire, the sender may choose inline Base64 or MTOM optimization depending on policy and configuration.

**B. SwA Contract**

- WSDL MIME bindings may use `mime:multipartRelated`, `mime:part`, `mime:content`, or related profile mechanisms to describe the SOAP part and file parts.
- If the SOAP Body contains a reference, the schema must declare that reference as part of the contract—for example, a URI with `cid:` rules or the `swaRef` profile type.
- Client and server must agree on attachment naming, Content-IDs, multiplicity, and how missing or duplicate parts are detected.
- You cannot simply call `setMtomEnabled(true)` and expect the client to understand a SwA WSDL MIME binding.

A conceptual SwA WSDL MIME binding excerpt:

```xml
<wsdl:input
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
    <mime:multipartRelated>
        <mime:part>
            <soap:body parts="parameters" use="literal"/>
        </mime:part>
        <mime:part>
            <mime:content part="attachment"
                          type="application/pdf"/>
        </mime:part>
    </mime:multipartRelated>
</wsdl:input>
```

This is a **fragment**, meaningful only inside a `wsdl:binding` with matching declared messages and `wsdl:part` elements. It is not a standalone WSDL. Depending on the SwA/profile model, part referencing and bindings vary; verify how well the partner's client code generator supports that model.

### Using MIME Bindings Does Not Apply XSD Validation to Attachments

An independent PDF part in SwA is typically **not byte-level validated by the SOAP Body's XSD validator**. MIME types, file signatures, sizes, virus scanning, checksums, and authorization are responsibilities outside XSD schema validation. Even with MTOM, XSD only checks the `xs:base64Binary` value; it does not prove the bytes are a benign PDF.

## 11. JAXB/OXM: `byte[]`, `DataHandler`, and `@XmlMimeType`

When generating JAXB classes from XSD, `fileContent` may map to `byte[]` or `DataHandler` depending on bindings and tooling. With `xmime:expectedContentTypes="application/pdf"`, many toolchains recognize the media type to pick an optimized representation; however, **there is no guarantee every XJC/JAXB version produces the exact same Java type**.

Illustrative Java mapping for MTOM:

```java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
    name = "SubmitDocumentRequest",
    namespace = "urn:example:documents:v1"
)
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {
    "requestId", "fileName", "contentType", "fileContent"
})
public class SubmitDocumentRequest {

    @XmlElement(
        name = "requestId",
        namespace = "urn:example:documents:v1",
        required = true
    )
    private String requestId;

    @XmlElement(
        name = "fileName",
        namespace = "urn:example:documents:v1",
        required = true
    )
    private String fileName;

    @XmlElement(
        name = "contentType",
        namespace = "urn:example:documents:v1",
        required = true
    )
    private String contentType;

    @XmlElement(
        name = "fileContent",
        namespace = "urn:example:documents:v1",
        required = true
    )
    @XmlMimeType("application/pdf")
    private DataHandler fileContent;

    // Getters/setters or constructors provided by the application.
}
```

This is an **illustrative JAXB class**, not raw XJC-generated source. In a contract-first project, regenerate models from the XSD (with binding customizations if needed), rather than manually editing generated JAXB classes and forgetting to update the contract.

**Mapping limitations:**

- `@XmlMimeType` is MIME type metadata for JAXB binding, **not** a PDF content validator.
- `DataHandler` can represent a lazy/streaming data source; do not assume every `DataHandler` is backed by an in-heap `byte[]`.
- `byte[]` is convenient to use, but forces large files to reside completely in memory.
- Individual JAXB `Marshaller`/`Unmarshaller` instances are mutable and not thread-safe; Spring's `Jaxb2Marshaller` can be shared as a bean when configured with safe adapters.
- If a request omits a field required by XSD or leaves a Java DTO field null, JAXB metadata alone does not ensure all validation facets have been checked.

### `javax.activation` vs. `jakarta.activation`

With Spring Boot 3 / Spring-WS 4 and Jakarta JAXB, use `jakarta.activation.DataHandler` and `jakarta.xml.bind.*`. Older stacks based on `javax.xml.bind`/`javax.activation` use different packages. Do not mix classes generated on an old stack with a Jakarta runtime merely by tweaking imports manually.

In both stacks, `javax.xml.namespace.QName` remains the standard JDK QName API.

## 12. Enabling MTOM in Spring's `Jaxb2Marshaller`

Spring OXM's `Jaxb2Marshaller` provides MTOM configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class DocumentOxmConfiguration {

    @Bean
    public Jaxb2Marshaller documentMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();

        marshaller.setContextPath(
            "org.example.documents.contract"
        );

        marshaller.setMtomEnabled(true);
        return marshaller;
    }
}
```

This configuration instructs OXM to use MTOM when marshalling/unmarshalling conditions, data source types, and SOAP message/attachment infrastructure allow. **It is not magic that converts any XML String into a file attachment**, nor does it guarantee a tiny file is always placed in a separate binary MIME part.

To actually send MTOM:

1. XSD/WSDL declares binary content with a valid binding.
2. The JAXB model recognizes the binary field (`byte[]` or `DataHandler`/`@XmlMimeType`).
3. The SOAP message factory supports MIME attachments/MTOM.
4. Both marshaller and unmarshaller have MTOM enabled as needed.
5. Client and server both support MTOM/XOP packaging for the configured SOAP version/binding.
6. Security interceptors sign/verify the required parts per policy.
7. Test the **actual HTTP `Content-Type` and MIME package**; do not merely assert that Java object unmarshalling succeeded.

A Spring test running through an in-memory message factory can prove JAXB values are right, yet fail to prove the HTTP sender emitted `multipart/related`.

## 13. `WebServiceTemplate` Sending an MTOM Request

Assuming XJC generated `SubmitDocumentRequest` and `SubmitDocumentResponse` with `fileContent` as `DataHandler` or an equivalent type, a Spring SOAP client looks like:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class DocumentClientConfiguration {

    @Bean
    public WebServiceTemplate documentTemplate(
            Jaxb2Marshaller documentMarshaller) {

        WebServiceTemplate template =
            new WebServiceTemplate();

        template.setMarshaller(documentMarshaller);
        template.setUnmarshaller(documentMarshaller);
        template.setDefaultUri(
            "https://partner.example.org/ws/documents"
        );

        return template;
    }
}
```

Invocation:

```java
public SubmitDocumentResponse submit(
        SubmitDocumentRequest request) {

    Object result = documentTemplate.marshalSendAndReceive(
        request,
        message -> {
            if (message instanceof
                    org.springframework.ws.soap.SoapMessage soap) {
                soap.setSoapAction(
                    "urn:example:documents:SubmitDocument"
                );
            }
        }
    );

    if (result instanceof jakarta.xml.bind.JAXBElement<?> e) {
        result = e.getValue();
    }

    if (!(result instanceof SubmitDocumentResponse response)) {
        throw new IllegalStateException(
            "Unexpected SOAP response contract"
        );
    }

    return response;
}
```

This snippet is a **method inside a client class injected with `documentTemplate`** and importing generated classes; it is not a standalone Java file. If XJC wraps global elements via `ObjectFactory`/`JAXBElement<SubmitDocumentRequest>`, the caller must pass a **JAXB root with the proper QName**, not just a complex-type object lacking `@XmlRootElement`.

### Creating a `DataHandler` from a Data Source

```java
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;
import java.nio.file.Path;

// Place helper in an application class; caller has validated and provided Path.
public static DataHandler forApprovedFile(Path approvedPath) {
    return new DataHandler(
        new FileDataSource(approvedPath.toFile())
    );
}

// Caller uses request.setFileContent(
//     forApprovedFile(approvedPath)
// ) per the JAXB model.
```

If `DataHandler` points to a local file, **the file must remain present and readable throughout the entire marshalling and sending phase**. Do not delete the file immediately after constructing the `DataHandler` assuming the SOAP library already copied it. Likewise, never trust an external client-supplied `fileName` to build `approvedPath` without path-traversal protection.

For large files, depending on the JAXB provider and message factory, `DataHandler` can reduce copies compared to `byte[]`; benchmark against a real network stack rather than assuming every setup is zero-copy.

## 14. Spring-WS Endpoint Receiving Binary Content

A typical Spring-WS endpoint receives the unmarshalled JAXB request object:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class DocumentEndpoint {

    private static final String NAMESPACE =
        "urn:example:documents:v1";

    private final DocumentService documentService;

    public DocumentEndpoint(DocumentService documentService) {
        this.documentService = documentService;
    }

    @PayloadRoot(
        namespace = NAMESPACE,
        localPart = "SubmitDocumentRequest"
    )
    @ResponsePayload
    public SubmitDocumentResponse submit(
            @RequestPayload SubmitDocumentRequest request) {

        return documentService.acceptDocument(request);
    }
}
```

**Separation of responsibilities:**

- `@PayloadRoot` routes to the endpoint by the QName of the business element **inside the SOAP Body**. MIME boundaries/Content-IDs do not alter the operation name.
- JAXB/Spring OXM turns the logical binary content into a Java field when configured appropriately.
- `DocumentService` must check authorization, metadata, actual content type, size, checksum, and store safely.
- If the JAXB model carries a lazy `DataHandler`, **consume/copy the data within the active request scope** rather than pushing the `DataHandler` or attachment stream onto a queue or DB record for deferred reading.
- Avoid holding business transactions open while streaming hundreds of MB; use temporary staging storage and finalize business state with explicit status transitions.
- MIME/XOP parsing errors can happen **before** the endpoint method is invoked; `@SoapFault` on business exceptions does not guarantee handling those protocol-level failures.

### Receiving a "Declared" PDF Does Not Mean the PDF Is Safe

The server must validate content type/magic bytes against policy, enforce size limits, prevent archive bombs if compressed files are accepted, strip malicious paths, run malware scanning, and assign a **server-generated storage name** instead of using the client filename as an actual filesystem path.

If asynchronous scanning is required, place the file in an unpublished **quarantine** area and allow downloads only after verification passes. Implement cleanup for corrupted/expired files and bind every file to an authenticated tenant.

## 15. Adding Manual Attachments: Different from Enabling MTOM

Sometimes a legacy contract requires **SwA** or an independent MIME part not mapped through `xs:base64Binary`. Spring-WS offers MIME attachment APIs to interact with messages when the message factory supports them.

**Callback sketch** example:

```java
import jakarta.activation.DataHandler;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.mime.MimeMessage;

// Used for a confirmed SwA/profile contract.
// handler must still have a valid readable source during sending.
WebServiceMessageCallback callback = message -> {
    if (!(message instanceof MimeMessage mime)) {
        throw new IllegalStateException(
            "SOAP message factory does not support MIME attachments"
        );
    }

    // Marshal SOAP Body with attachment reference/cid per
    // published SwA XSD/WSDL; do not use the MTOM schema
    // in section 5 if it still requires base64Binary fileContent.
    writeSwaSoapBody(message);

    mime.addAttachment(
        "pdf-1@example.org",
        handler
    );
};
```

`WebServiceMessageCallback`, `writeSwaSoapBody`, and `handler` are illustrative dependencies/extension points; this is not a standalone client. When using real MIME APIs, verify:

- The `MimeMessage` API for your Spring-WS version (and the stack's `DataHandler` package).
- Whether `Content-ID` matches the SOAP reference `cid:pdf-1@example.org`.
- Which WSDL MIME/`swaRef` model the partner expects.
- Ordering/identification of the root part and the attachment's `Content-Type`.
- Streaming/attachment size limits and closing underlying source resources.
- WS-Security rules for **attachment parts**, not just the SOAP Body.

**Do not** mix "manually adding MIME files" with `Jaxb2Marshaller` MTOM haphazardly: if both produce a binary part for the same field, you risk duplicate attachments or mismatched references.

### Receiving Manual Attachments

If the message implements `MimeMessage`, you can look up an attachment by Content-ID or iterate parts via the API. Attachment objects expose metadata and an `InputStream`. Only read the stream **while the message is still valid**, and only copy bounded, verified bytes.

```java
// Pseudocode aligned with MimeMessage/Attachment APIs:
// MimeMessage mime = (MimeMessage) responseMessage;
// Attachment file = mime.getAttachment("pdf-1@example.org");
// if (file == null) throw new MissingAttachmentException();
// try (InputStream in = file.getInputStream()) {
//     copyLimitedAndVerified(in, destination);
// }
// return immutable metadata; do not return InputStream.
```

This is **deliberately pseudocode** because exceptions, storage interfaces, and MIME ID resolution depend on the application. Never assume a `Content-ID` in a SOAP `href` can be fetched from an external network URL; `cid:` must be resolved inside the **current MIME message**.

## 16. Proper Processing Chain: Contract, MIME, XOP, JAXB, Business

```mermaid
flowchart TD
    A["HTTP/TLS request"] --> B{"Valid MIME multipart?"}
    B -- "No" --> F["Protocol/transport failure"]
    B -- "Yes" --> C["Root SOAP part matches version"]
    C --> D{"MTOM/XOP or SwA per contract?"}
    D -- "MTOM" --> E["Resolve xop:Include into logical binary"]
    D -- "SwA" --> R["Resolve cid/reference per SwA/profile"]
    E --> G["JAXB/OXM + XSD validation"]
    R --> G
    G --> H["Authn/Authz and file policy"]
    H --> I["Copy/scan/store data within request scope"]
    I --> J["Business response + SOAP output/Fault"]
```

The diagram is a **functional separation**, not a guarantee of security interceptor ordering in every Spring-WS version. WS-Security verification may need to run before data is used or at a specific message processing phase; the key is **no business side effects on unauthenticated/unverified content**.

### Do Not Try to Use XSD Validation for the Entire MIME Envelope

`PayloadValidatingInterceptor` or JAXB schema validation operates on the XML logical payload; it does not limit MIME part counts, MIME headers, real file types, or viruses. The system needs **two complementary validation layers**:

1. XML/SOAP contract: XSD/WSDL/QName/types/sequences.
2. Attachment policy: MIME structure, content IDs, part counts, sizes, media types, integrity, malware, authorization.

XSD `xs:base64Binary` accepts bytes of an actual executable even when the field is named `fileContent` and `expectedContentTypes` says PDF. Always inspect actual content, not just declared values.

## 17. MTOM Does Not Guarantee Attachment Creation: Size and Thresholds

A common mistake is: "I called `setMtomEnabled(true)` and sent a tiny file, yet it's still inline Base64—my config must be broken." That conclusion is **premature**. Some JAXB/attachment marshalling implementations check binary payload size, data type, byte accessibility, policies, or provider optimization heuristics to decide when to emit a MIME attachment.

For each contract, verify:

- Is the field a logical `xs:base64Binary` or a provider-supported binary type?
- Is the JAXB value actually `byte[]` or `DataHandler`, with appropriate `@XmlMimeType`/metadata?
- Does the SOAP message factory support MIME attachments?
- Is MTOM enabled on both **marshaller** and **unmarshaller** as needed?
- Does the provider apply its own threshold/strategy or always optimize certain types?
- Is any adapter or gateway downstream re-serializing the message back into plain SOAP XML?
- Does the partner's WSDL/WS-Policy require MTOM, or allow inline fallback?

### Optimization Decisions Must Be Data-Driven

| Payload | Observation |
|---|---|
| 32 bytes | Inline Base64 is usually simpler; MIME header overhead may exceed savings |
| 1 KiB | Benchmark first; optimization is not automatically worthwhile |
| 1 MiB | MTOM can significantly cut wire size and encode/decode overhead |
| 100 MiB | Requires MTOM **plus** proper streaming/storage/timeout handling; flipping MTOM on is not enough |
| Source already in memory as `byte[]` | MTOM does not reclaim heap already allocated for `byte[]` |
| Source `DataHandler` from stream | Potentially friendlier to streaming, depending on actual JAXB/message factory |

These levels are **qualitative examples**, not mandatory technical thresholds in MTOM. Never cite a "Spring-WS default threshold" without checking your exact version, provider, and runtime parameters.

### Measure Three Distinct Costs

1. **Wire size**: HTTP multipart bytes vs. inline Base64 SOAP.
2. **CPU and allocation**: encoding/decoding, XML parser, serializer, buffering.
3. **Latency and resources**: HTTP connection hold time, heap, disk I/O, and storage.

An MTOM message still carries a SOAP Envelope, MIME headers, attachment metadata, and lookup overhead; MTOM is **not** synonymous with zero-copy and does not automatically speed up tiny responses.

## 18. Reading Files Within the Valid Message Lifecycle

For a Spring-WS client using `WebServiceTemplate`, SOAP response/attachment data belongs to a lifecycle managed by the template. A `WebServiceMessageExtractor<T>` executes during response processing. Always **read and convert into a stream-independent result** inside the extractor.

### Anti-Pattern: Retaining an Attachment Stream After Send/Receive

```java
java.io.InputStream stream =
    template.sendAndReceive(
        endpointUri,
        requestCallback,
        message -> obtainAttachmentInputStream(message)
    );

// Risk: Template may have already closed the response/connection.
// "Stream closed" or truncated reads in production.
processLater(stream);
```

`obtainAttachmentInputStream` and `processLater` are hypothetical helpers illustrating a design flaw. A mock message holding all bytes in memory might appear to work by accident, whereas a real streaming/MTOM SOAP message over HTTP may not keep resources alive until a later consumer reads them.

### Approach 1: Small Binary, Bounded Copy Inside the Extractor

```java
public record DocumentBytes(
    String contentType,
    byte[] bytes
) {}

WebServiceMessageExtractor<DocumentBytes> extractor =
    message -> {
        Attachment attachment =
            findExpectedAttachment(message);

        try (InputStream in = attachment.getInputStream()) {
            byte[] value = readUpToLimit(in, MAX_BYTES);
            return new DocumentBytes(
                attachment.getContentType(),
                value
            );
        }
    };
```

This uses application-defined helpers `findExpectedAttachment` and `readUpToLimit`, along with `InputStream`/`Attachment` imports and a `MAX_BYTES` cap. The key point is to **read everything needed inside the callback** rather than keeping the stream. The returned `byte[]` is self-contained yet **bounded**.

If the data may contain secrets or personal information, the record must still be handled under security policies; `byte[]` does not make sensitive data non-sensitive.

### Approach 2: Large Files, Stream to Storage and Return an ID

```text
extractData(responseMessage):
    identify attachment by Content-ID/QName contract
    open stream from attachment
    create application-owned temp/quarantine file or storage writer
    copy in chunks, count bytes, enforce max size
    verify SHA-256/magic bytes/virus scan per policy
    finalize storage when copy completes
    close application-opened streams/writers in finally
    return DetachedDocument(storageId, contentType, size, digest)
```

If an `IOException` occurs mid-copy, **never publish the partial temp file** as accepted. Use states such as `UPLOADING` → `STORED_UNVERIFIED` → `VERIFIED` or a separate transaction record; grant download access only after all policy checks succeed.

### Do Not Push a Lazy `DataHandler` Directly onto a Queue

```java
// Avoid:
queue.publish(request.getFileContent());
// Once request/message ends, DataHandler source may become invalid.
```

Instead, copy content safely to storage and pass `storageId` and verified metadata to the worker. Manage file/queue lifecycles to prevent orphaned files when one step succeeds and a later step fails.

## 19. MIME Validation: Failures That XSD Does Not Catch

A MIME package can contain completely valid SOAP XML while its binary parts are broken or malicious. Check these scenarios separately:

| Failure | Example | Risk |
|---|---|---|
| Missing Content-ID | `xop:Include href="cid:part-1"` with no matching part | Cannot resolve bytes; SOAP cannot build logical payload |
| Duplicate Content-ID | Two MIME parts share the same ID | Ambiguity, wrong file picked, signature/reference confusion |
| Content-ID mismatches `cid` | SOAP references part A, MIME only has B | Validation/processing failure |
| Truncated boundary | Missing closing delimiter, incomplete body | Parse error, partial attachment |
| Spoofed Content-Type | Header says PDF while bytes are executable | Risk of processing malicious content |
| Too many parts | Thousands of tiny attachments | Memory/CPU/FD exhaustion |
| Single oversized part | Multi-GB file | Heap/disk exhaustion, long-lived connection |
| Total multipart exceeds limit | Many small parts exceed aggregate quota | Resource exhaustion |
| Malicious filename | `../../...` or control characters | Path traversal/log injection |
| Oversized MIME header | Abnormally long Content-ID or metadata | Parser/resource exhaustion |
| Transfer encoding anomaly | Binary bytes altered by a gateway | Digest mismatch, data corruption |
| Cross-message `cid:` resolution | Fetching an attachment from a prior message | Cross-request data leakage |

XSD `maxLength` on `fileName` does not protect `Content-Disposition filename` or MIME `Content-ID` headers. Enforce **limits on both metadata and binary payloads**.

### Input File Validation Rules

1. Verify caller authentication and authorization to upload to the tenant/document type.
2. Cap total HTTP request bytes before or during parsing—never trust `Content-Length` alone.
3. Limit MIME part count, individual part size, total bytes, XML depth, and processing time.
4. Check consistency between XML contract references and MIME parts.
5. Validate content types via an allowlist and verify file signatures/actual formats where appropriate.
6. Never use client-supplied filenames as disk paths; generate server-assigned IDs.
7. Compute a suitable digest such as SHA-256 during copying; compare against a **protected** checksum if required by the contract.
8. Scan for malware or enforce quarantine policies before letting users download content.
9. Log safe metadata and validation outcomes; never log raw PDFs or full SOAP Envelopes.
10. Clean up temporary data on rejection or request cancellation.

**Passing a malware scan does not prove a file is completely safe**, though it adds a defense layer. Never alter a file (such as "sanitizing a PDF") without evaluating the impact on checksums, XML Signatures, and partner contracts.

## 20. TLS, WS-Security, and Attachment Signing

MTOM **transmits bytes efficiently**; it is not an authentication or encryption standard. A SOAP message carrying `xop:Include` carries no built-in confidentiality or integrity guarantees.

Security layers serve distinct responsibilities:

| Layer | What it protects | What it does NOT automatically guarantee |
|---|---|---|
| HTTPS/TLS | Channel between two TLS peers in transit | File cannot be read by logs/storage after decryption |
| mTLS | Client certificate authentication at transport when configured | Business user/tenant authorization |
| WS-Security UsernameToken/Token | Identity per policy | Caller is authorized for every tenant's files |
| WS-Security XML Signature | Integrity/authenticity for **signed parts** | Every MIME attachment is signed |
| WS-Security Encryption | Confidentiality for data/parts per policy | All data in storage is encrypted at rest |
| Application checksum | Detects byte corruption against a trusted digest | Sender authenticity if the digest itself is unprotected |
| Storage encryption/authorization | Protects data after receipt | XSD/MIME contract validation |

### Does a SOAP Body Signature Cover Binary Attachments?

**You cannot assume so just by seeing `ds:Signature` inside `wsse:Security`.** Verify:

- Does policy require signing the **logical binary content** or signing **MIME attachment bytes** as a separate part?
- How is the XOP/MTOM form canonicalized and transformed during signing and verification?
- Do XML Signature reference URIs and transforms cover every required part?
- Is the **WS-Security SOAP Messages with Attachments Profile** or a partner-compatible attachment signing mechanism required?
- If a gateway converts between inline Base64 and MTOM, are signatures preserved/verified compatibly?
- If the attachment is an independent SwA part, does the receiver actually verify that part's signature per policy?

A system can validate an XML Signature over the SOAP Body while **leaving detached MIME file parts unprotected** if policy or configuration omits signing them. That is especially dangerous when SOAP XML holds a `cid` pointing to a document used for financial or legal decisions.

### Designing a Sound Policy

For a sensitive document submission operation, require:

- TLS/mTLS bound to issued partner identities.
- WS-Security Signature and Timestamp per identity policy.
- Protection of **attachment/binary contents** using a WS-Security profile/implementation supported by both sides.
- Binding `requestId`/`documentId`/tenant to the authenticated caller identity.
- SHA-256 digests that are signed or verified through a trusted channel; never trust an unprotected client-supplied checksum field alone.
- Replay/idempotency checks on `requestId` in transactional storage.
- Restricted logging/no raw dumps, encryption at rest, and access auditing.

**Apache WSS4J/Spring-WS Security** configuration varies by version and policy; never hand-craft XML Signatures or assume enabling a default interceptor protects every MIME part. Test on **the real wire with actual attachments**.

## 21. SOAP Faults and Multipart Errors Are Not the Same

In a contract-first SOAP service, failures occur at multiple layers:

```mermaid
flowchart TD
    A["HTTP request (possibly multipart)"] --> B{"HTTP/TLS accepted?"}
    B -- "No" --> X["Transport/authentication failure"]
    B -- "Yes" --> C{"MIME/XOP decodable?"}
    C -- "No" --> Y["MIME / protocol error"]
    C -- "Yes" --> D{"SOAP version + XSD valid?"}
    D -- "No" --> Z["SOAP protocol / validation Fault"]
    D -- "Yes" --> E{"WS-Security and authz pass?"}
    E -- "No" --> S["Security rejection/Fault"]
    E -- "Yes" --> F{"File type, size, scan, digest valid?"}
    F -- "No" --> G["Business/attachment-policy error"]
    F -- "Yes" --> H["Accept and build response"]
```

Depending on how far the parser, message factory, interceptors, gateway, and HTTP transport progressed, **not every error produces a SOAP Fault XML**. For example:

| Scenario | Error layer | Possible outcome |
|---|---|---|
| TLS handshake failure | Transport | No HTTP response / SOAP Fault |
| HTTP 413 Request Entity Too Large | Gateway/HTTP | No SOAP Envelope if blocked early |
| Malformed MIME boundary | MIME parser/message factory | Parser/transport error, may not reach endpoint |
| `xop:Include` points to missing `cid` | XOP decoder | MTOM parse / attachment reference error |
| XML Body wrong namespace | SOAP mapping/XSD | Endpoint mismatch or SOAP Fault |
| Disallowed file media type | Application validation | Contract-defined SOAP Client/Sender Fault or business response |
| Invalid WS-Security signature | Security layer | Security Fault or rejection per policy |
| File validated but DB/storage down | Server processing | SOAP Server/Receiver Fault or transport failure |
| Duplicate business `requestId` | Business deduplication | Return prior response, conflict, or contract Fault |
| SOAP Fault response carrying an attachment | SOAP application contract | Must test interoperability; do not assume all clients handle it |

### Do Not Return Raw Binary Data in Fault Details

A SOAP Fault should carry **stable error codes and minimal metadata**. Never embed the rejected file, sensitive signed content, raw stack traces, or credentials inside Fault details to "aid debugging". Example business error code:

```xml
<soap:Fault
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="urn:example:documents:fault:v1">
    <faultcode>soap:Client</faultcode>
    <faultstring>Invalid attachment</faultstring>
    <detail>
        <err:AttachmentFault>
            <err:code>ATTACHMENT_TOO_LARGE</err:code>
        </err:AttachmentFault>
    </detail>
</soap:Fault>
```

`err:AttachmentFault` is a **custom contract example** not included in the sample XSD in section 5. Before shipping to production, publish the XSD global element, WSDL `wsdl:fault`, and test its mapping. This structure is SOAP 1.1; SOAP 1.2 uses `env:Code`/`Reason`/`Detail`.

## 22. HTTP Responses When Sending/Receiving Multipart Attachments

HTTP status codes and SOAP Faults are not identical. A client may receive:

```text
HTTP 200 + normal SOAP response:                 handle per WSDL
HTTP 500 + SOAP 1.1 Fault:                       fault resolver
HTTP 413 + gateway error page:                   transport/size error, no SOAP Fault
HTTP 401/403 + no SOAP message:                  authentication/authorization error
HTTP 200 + truncated multipart:                  MIME/stream error, no valid result
HTTP 200 + SOAP response with wrong QName:       contract mismatch
Timeout after server saved the document:         business outcome may be indeterminate
```

For uploads with side effects, a timeout does not prove the server **failed to save the file**. A retry strategy needs:

1. A stable **idempotency key** scoped to the same logical operation.
2. Atomic unique key/transaction enforcement in server storage/DB.
3. Preventing duplicate document creation when retrying after a timeout.
4. A status query or reconciliation mechanism if a response is lost.
5. Retry caps, backoff/jitter, and an overall deadline.
6. Avoiding infinite re-uploads of huge files when the server is overloaded.

**Note:** `wsa:MessageID` and `requestId`/idempotency key may serve different roles. Never swap one ID for another without contract agreement and safe server-side deduplication.

## 23. MTOM Interoperability: When Two SOAP Stacks Disagree

Partners running Java/Spring-WS, .NET/WCF, or commercial SOAP gateways may implement MTOM subtly differently. A call that succeeds with inline Base64 SOAP XML but fails under MTOM requires checking both **the SOAP/MIME wire** and **the contract**.

### Interoperability Checklist

| Item | Question |
|---|---|
| SOAP version | Do both sides use SOAP 1.1 or SOAP 1.2? |
| Binding | Do WSDL document/literal and SOAPAction/Action match? |
| Capability | Does the receiver genuinely support MTOM/XOP and MIME packages? |
| Policy | Is MTOM optional or required; how are policy assertions interpreted? |
| XML schema | Do root QNames and `xs:base64Binary` fields match namespaces? |
| JAXB/provider | Do `byte[]`/`DataHandler` mappings align? |
| Outer Content-Type | Are `multipart/related`, `type`, `start`, and `start-info` correct? |
| Root part | Do `application/xop+xml` and inner `type` match the SOAP version? |
| MIME boundary | Are boundaries closed properly with uncorrupted `Content-Length`/chunked framing? |
| `Content-ID` | Do `cid` references resolve cleanly with no missing/duplicate IDs? |
| Part Content-Type | Are PDF/image/binary types declared consistently with policy? |
| HTTP proxy | Does any gateway strip/rewrite multipart payloads or cap body size? |
| WS-Security | Are signed parts and XOP/attachment transforms compatible? |
| Schema validation | Does the validator see XOP-resolved logical XML or raw `Include`? |
| Resource limits | What are both sides' max body, part count, part size, and timeout limits? |
| Faults | On failure, does the server emit a SOAP Fault or an HTTP/gateway error? |

### Two Very Common Misdiagnoses

**Error A:** The client sends valid MTOM, and a gateway feeds the raw body directly into an XML parser without decoding `multipart/related`. It hits `--MIME_BOUNDARY` and throws "XML document expected". This is a **gateway/MIME handling error**, not an XSD business payload error.

**Error B:** The client sends a SOAP root part containing `xop:Include` to an endpoint supporting plain XML only. The endpoint sees `xop:Include` as an unexpected child element inside `xs:base64Binary` and fails validation. This is a **missing XOP/MTOM decoder or policy mismatch**, not a wrong JAXB field name.

### MTOM Fallback

A partner may allow binary content to fall back to inline Base64 when MTOM is not engaged. If contract/policy requires optimization, inline fallback may be rejected. Clarify support and fallback rules via WSDL/policy and test against a real client; never assume "MTOM optional" applies everywhere.

## 24. Testing Spring-WS: Mock and Wire Tests Serve Different Roles

### 24.1. JAXB/XSD Contract Tests

A focused unit/integration test should build a request containing **synthetic bytes** in `fileContent`, marshal/unmarshal it, and assert:

- Root QName matches `{urn:example:documents:v1}SubmitDocumentRequest`.
- `fileContent` preserves the exact logical binary value after round-trip.
- `fileName`, `contentType`, and `requestId` match XSD order and semantics.
- Data is not altered by charsets or MIME transfer encoding.
- Toggling MTOM on/off **never corrupts logical bytes**.

A core check:

```java
byte[] original = new byte[] {
    0x00, 0x01, 0x02, 0x03,
    (byte) 0x80, (byte) 0xFF
};

// Marshal request via JAXB/MTOM-aware SOAP message.
// Unmarshal response or copy document bytes into a detached byte[].
// Assert Arrays.equals(original, restoredBytes).
```

This is **conceptual code** requiring JAXB models, test setup, and assertions. Including non-ASCII byte values catches bugs where binary data is accidentally handled as character text.

### 24.2. `MockWebServiceClient` for Server-Side Testing

`MockWebServiceClient` invokes the Spring-WS application context and verifies endpoint responses/Faults. It proves:

- `@PayloadRoot` routes properly by QName.
- JAXB/OXM unmarshals the request into Java objects.
- The business service runs after validation/security policies pass.
- SOAP Faults use expected codes and leak no sensitive data.

However, **do not** treat in-memory mock message tests as sufficient proof of MIME boundaries, raw HTTP `Content-Type`, or connection-level streaming. Mocks often inspect logical messages after attachments are already built without ever traversing HTTP.

### 24.3. `MockWebServiceServer` for Client-Side Testing

`MockWebServiceServer` stubs SOAP responses for `WebServiceTemplate`. It is useful for testing JAXB/Body requests, response mapping, and client Fault handling.

Conceptual test example:

```java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

MockWebServiceServer mock =
    MockWebServiceServer.createServer(documentTemplate);

mock.expect(payload(expectedRequestXml))
    .andRespond(withPayload(responseXml));

SubmitDocumentResponse result =
    documentClient.submit(requestWithSyntheticFile);

mock.verify();
```

`expectedRequestXml`, `responseXml`, `documentTemplate`, `documentClient`, and `requestWithSyntheticFile` belong to the test fixture; this is not standalone code. If a matcher only compares **logical Body payloads**, it **does not prove** the file was placed into a binary MIME part; separate raw-wire assertions are still required.

### 24.4. HTTP/MIME Integration Tests Are Required to Confirm Real MTOM

Test the SOAP endpoint over HTTP/TLS in an isolated environment and capture **synthetic** request/response bytes. Assert:

1. Actual HTTP `Content-Type` is `multipart/related` when MTOM is expected.
2. `type="application/xop+xml"` and the root part match SOAP 1.1/1.2.
3. MIME boundaries close properly with valid part counts.
4. `xop:Include` references a `Content-ID` present in the package.
5. Decoded binary attachment bytes **match source bytes exactly**.
6. Receiver JAXB reconstructs the exact `xs:base64Binary` value.
7. SOAP responses/Faults parse cleanly with an independent SOAP client.
8. TLS, WS-Security signatures, and gateways/proxies do not alter data or coverage outside policy.
9. HTTP connection leases/streams are released after the request finishes.
10. Missing parts, truncated bodies, and oversized payloads are rejected at the appropriate layer.

These tests remain necessary even when unit tests asserting `setMtomEnabled(true)` pass.

## 25. Positive/Negative Test Matrix for SwA, MTOM, and XOP

| ID | Condition | Expected outcome |
|---|---|---|
| P01 | Valid inline Base64, MTOM not required | XSD-capable receiver reads exact binary value |
| P02 | MTOM request with `xop:Include` and matching `Content-ID` | Receiver restores exact bytes |
| P03 | MTOM response containing PDF field | Client reads exact bytes; DTO/storage detached from stream |
| P04 | SOAP/XSD prefixes change, QName unchanged | Payload processed identically |
| P05 | SwA matching published WSDL MIME/profile | Attachment resolved by exact reference/part |
| P06 | Small MTOM field stays inline Base64 | Not treated as an error when policy permits |
| P07 | SOAP 1.2 + MTOM per binding | Media type and Action match version, exact bytes |
| P08 | Two parallel uploads across different tenants | Attachments, data, and Content-IDs never cross |
| N01 | `xop:Include` points to nonexistent part | Rejected during MIME/XOP processing |
| N02 | Two parts share the same Content-ID | Rejected for ambiguity; never pick arbitrarily |
| N03 | Multipart boundary truncated mid-binary | Rejected as incomplete; temp files cleaned up |
| N04 | Total bytes exceed limit | Rejected early without unbounded memory/lease hold |
| N05 | MIME claims PDF while bytes differ | Rejected by attachment policy |
| N06 | Attachment filename contains `../` | Never used as path; sanitized/replaced |
| N07 | XML root QName v2 sent to v1-only endpoint | Schema/endpoint mismatch |
| N08 | MTOM sent to plain-XML-only receiver | Clear interoperability/protocol failure |
| N09 | SwA MIME part sent while SOAP Body uses MTOM Base64 | Not silently accepted as a valid binding |
| N10 | XML signature omits required binary part | Rejected per signed-parts policy |
| N11 | Expired WS-Security timestamp | Security rejection; file not stored |
| N12 | Client timeout after server saved file | Retry keeps idempotency key / reconciles |
| N13 | `DataHandler` stream read after template returns | Test exposes lifecycle bug; design rejected |
| N14 | XSD-valid request payload carrying malware | Rejected by business/attachment security |
| N15 | HTTP 413 HTML from proxy | Never parsed as a business SOAP Fault |
| N16 | SOAP Fault detail leaks raw PDF/credential | Privacy/security test fails |
| N17 | Multi-GB file buffered wholly into `byte[]` | Memory policy fails; streaming required |
| N18 | Connection dropped mid-binary part | Upload not marked successful; cleaned up |
| N19 | Client sends undeclared extra attachments | Rejected/logged per policy; unknown parts untrusted |
| N20 | Gateway converts MTOM ↔ inline and breaks signature | Signature fails; align policy rather than disabling verify |

**Takeaway from the matrix:** **SOAP XML can be valid while MIME is broken**, or **MIME can be valid while XSD is broken**. Pinpointing failures to the right layer avoids misguidedly tweaking JAXB mappings or turning off WS-Security.

## 26. Production Observability and Resource Limits

A system ingesting large attachments needs observability **without logging raw bytes**:

```text
event=soap_document_receive_completed
operation=SubmitDocument
contractVersion=documents-v1
transport=MIME_MTOM
declaredMediaType=application/pdf
validatedMediaType=application/pdf
attachmentCount=1
binaryBytes=10485760
result=ACCEPTED
storageRef=doc-9f2a
durationMs=412
correlationId=corr-1001
```

This is a **recommended log format**, not Spring-WS default output. Never log secrets, raw files, access tokens, XML signatures, Body contents, or filenames containing sensitive info. If `storageRef` itself is sensitive in your domain, restrict or hash/redact it per policy.

### Metrics to Monitor

| Metric | What to watch |
|---|---|
| Total attachment bytes per operation | Actual I/O and network load |
| MTOM vs. inline Base64 ratio | Optimization effectiveness and client behavior shifts |
| Marshal/unmarshal duration | XML/JAXB CPU overhead |
| Attachment copy time to storage | Disk/object storage throughput |
| Heap/GC during uploads | Whether excessive `byte[]` allocations occur |
| Leased/pending connections | Large files holding HTTP leases and impacting pools |
| Multipart decode failures | Boundary, Content-ID, or part count anomalies |
| Security rejections | Timestamp, signature, or policy failures |
| File policy rejections | Oversized payloads, invalid media types, scan failures |
| SOAP Fault categories | Contract vs. transport vs. business errors |
| Orphaned storage rate | Temp files not finalized or cleaned up |
| Retries and duplicate `requestId`s | Risk of duplicate files/documents |

**Never rely on raw SOAP logging** as your sole tool for debugging binary attachments. It causes logging pipelines to duplicate huge payloads and retain sensitive data beyond compliance boundaries.

## 27. Diagnostic Workflow When "MTOM Isn't Working"

Follow this order to avoid guesswork:

1. **Verify WSDL/XSD**: is the binary field truly `xs:base64Binary`? Do the SOAP operation and input part have the right QName?
2. **Verify SOAP version**: do client and server share SOAP 1.1 or SOAP 1.2 with matching `Content-Type` and `Action`?
3. **Verify contract policy**: is MTOM optional or required? Is the partner using an SwA MIME binding/profile instead of MTOM?
4. **Inspect Java mapping**: are `byte[]`, `DataHandler`, `@XmlMimeType`, and JAXB context/bindings accurate?
5. **Inspect OXM**: is `setMtomEnabled(true)` applied on the actual marshaller/unmarshaller used by the template/endpoint?
6. **Inspect message factory**: does it support MIME/attachments, and is anything overriding it at runtime?
7. **Inspect HTTP headers**: are outer `multipart/related`, `type`, `start`, `start-info`, and `boundary` right?
8. **Inspect root MIME part**: do `application/xop+xml` and the SOAP Envelope match the expected SOAP version?
9. **Inspect `xop:Include`**: does `href=cid` match a `Content-ID` in the package?
10. **Verify binary bytes**: decode/resolve and compare checksums against synthetic source bytes, not raw XML string prefixes.
11. **Inspect intermediate proxies**: is a gateway altering MIME parts, rewriting `Content-Type`, or blocking large bodies?
12. **Inspect security**: are attachments signed/verified per policy, and are certificates/truststores correct?
13. **Inspect stream lifetime**: is a caller holding an attachment `InputStream` after the request/template returns?
14. **Classify the Fault/error**: MIME parse, XSD, SOAP Fault, WS-Security, HTTP 413, or timeout?
15. **Reproduce via integration test** across two independent stacks if one side fails to decode.

### Quick Diagnostic Table

| Symptom | Likely cause | What to check |
|---|---|---|
| `Content-Type` stays `text/xml` | Inline Base64 or MTOM not triggered | Size, JAXB binding, message factory, MTOM policy |
| Multipart present without `xop:Include` | Likely SwA or another multipart format | Root part content type, WSDL MIME/profile |
| JAXB sees `xop:Include` instead of bytes | Missing or bypassed XOP decoder | MTOM-capable SOAP stack |
| XML validator flags `xop:Include` invalid | Validating raw XOP fragment instead of logical Infoset | Order of MIME/XOP decode vs. validation |
| Received PDF has size 0 | Missing/truncated content or stream already consumed | Content-ID, `InputStream`, boundary |
| "Unexpected MIME part" | Binding/profile mismatch | SwA vs. MTOM policy |
| Works in mock, fails behind proxy | MIME transfer encoding or transformation | Raw wire test with synthetic bytes |
| Signature fails when MTOM enabled | Reference/transform/attachment coverage mismatch | WS-Security signed-parts policy |
| Large file causes OOM | `byte[]`/DOM/copies/raw logging | Streaming, size limits, storage |
| Response is a SOAP Fault with no PDF | Business/protocol error, not an attachment parse bug | Fault resolver and SOAP Body |
| HTTP 413 HTML | Gateway limit, not SOAP business logic | Proxy/server request size caps |
| Retries create duplicate documents | Missing atomic deduplication | Idempotency key and transaction |

## 28. Practice Exercise: Choosing the Right Technology for Three Partners

**Scenario:** A document management platform integrates with three providers:

**Partner A:** Existing WSDL uses MIME bindings, and the SOAP Body only holds a `cid` reference to a scanned file. The partner does not support MTOM.

**Partner B:** Document/literal WSDL with `fileContent xs:base64Binary`; documents average 20 MiB; server supports MTOM/XOP.

**Partner C:** Plain SOAP; `thumbnail xs:base64Binary` field is only ~200 bytes; no multipart support.

### Questions

1. Should you choose SwA, MTOM, or inline Base64 for each partner?
2. Why can't you replace Partner A's SwA with `setMtomEnabled(true)` while keeping the same WSDL?
3. For Partner B, must XSD `fileContent` change from `base64Binary` to `xop:Include`?
4. For Partner B, what can the MIME root part `Content-Type` be under SOAP 1.1 MTOM?
5. Should you send Partner C an MTOM package just to "standardize config" with Partner B?
6. If Partner B sends a 20 MiB file using a `byte[]` Java DTO, does MTOM keep heap usage nearly unchanged?
7. Is `xmime:expectedContentTypes="application/pdf"` enough to block an executable disguised as a PDF?
8. If `xop:Include` matches two parts with the same `Content-ID`, should you pick the first or reject?
9. If an XML Signature signs only a header, can you conclude the PDF attachment is authenticated?
10. If Partner B times out after uploading the whole file, should you generate a new `requestId` and retry immediately?
11. How do you prove Partner B **actually** sends `multipart/related` over HTTP?
12. After `WebServiceTemplate` returns, should you pass the attachment stream to a background worker?
13. When a SOAP response is a Fault, must it always include a binary attachment?
14. If you want to verify file contents weren't altered by a gateway, what additional check is needed?
15. If an upload truncates mid-MIME part, can you mark it saved because the initial HTTP status was 200?

### Reference Answers

1. **A: SwA per existing binding/profile; B: MTOM/XOP with XSD `base64Binary`; C: Inline Base64** since neither side needs/supports multipart.
2. SwA has its own contract, binding, and referencing semantics; MTOM only optimizes logical Base64 content via XOP and does not rewrite the contract.
3. **No.** The logical field remains `xs:base64Binary`; `xop:Include` only appears in the optimized serialization.
4. Outer `multipart/related; type="application/xop+xml"`, root `application/xop+xml; type="text/xml"` for SOAP 1.1.
5. No; Partner C lacks multipart support and the payload is tiny.
6. No; `byte[]` already materializes the file in memory, and MTOM does not promise zero-copy.
7. No; you need content type/magic-byte inspection, size limits, and malware policies.
8. Reject the ambiguity; never pick arbitrarily.
9. No; signed parts must cover the binary/attachment per policy.
10. Do not retry blindly; preserve the idempotency key, query status, and use atomic deduplication.
11. An HTTP integration test capturing raw headers and the synthetic MIME package, verifying Content-IDs and bytes.
12. No; copy to storage inside the message lifecycle and pass `storageId`.
13. No; Faults can be plain SOAP XML and attachments are optional.
14. A trusted SHA-256 digest paired with WS-Security/transport verification and policy checks.
15. No; the message is incomplete—fail the operation and clean up.

### Extended Challenge

Design two test suites:

**MTOM Suite:** generate a synthetic fake PDF containing `0x00` and `0xFF` bytes, send via Spring-WS `WebServiceTemplate` to a test server, verify logical JAXB bytes, raw MIME boundaries/Content-IDs, and also test missing parts, duplicate parts, and truncated responses.

**SwA Suite:** use Partner A's WSDL MIME binding as the contract source, send a SOAP Body with a contract-compliant `cid` reference, receive the attachment via MIME APIs, verify part count and checksum. Confirm code does not mistakenly treat `cid` as XOP Base64 binary.

For both suites, add TLS/WS-Security tests if the contract requires signing file content; never use production keys in test fixtures.

## 29. Pre-Production Deployment Checklist

- [ ] Confirmed whether the partner uses **SwA**, **MTOM/XOP**, or **inline Base64**; never conflated them.
- [ ] WSDL/XSD, namespaces/QNames, SOAPAction, and SOAP version verified.
- [ ] MTOM policy published and tested if mandated by the contract.
- [ ] XSD uses `xs:base64Binary` for logical MTOM binaries; `xop:Include` is not modeled as a business schema element.
- [ ] Generated JAXB classes and `Jaxb2Marshaller` match the Jakarta/Javax stack.
- [ ] Real message factory, client, and server support the required MIME attachments.
- [ ] Large files are not held unbounded on the heap; bounded streaming/storage is used.
- [ ] Never return a response-scoped `InputStream`, lazy `DataHandler`, or `Source` to a background worker.
- [ ] Content-ID/`cid` resolution checks missing/duplicate parts and stays scoped to the current message.
- [ ] Resource limits cap MIME part count, per-part size, and total bytes.
- [ ] Declared media type and actual file contents are verified; client filenames never become filesystem paths.
- [ ] Quarantine/malware scanning, checksums, storage encryption, and deletion lifecycles are active.
- [ ] TLS/mTLS, authentication, authorization, and truststore/hostname validation follow policy.
- [ ] WS-Security signatures/encryption cover **the required binary/attachments** per policy.
- [ ] Raw SOAP Envelopes, PDFs, credentials, and tokens are never logged.
- [ ] SOAP Faults, HTTP errors, MIME/XOP parse failures, and application validation errors are categorized separately.
- [ ] Retries carry idempotency keys and status reconciliation for upload operations with side effects.
- [ ] Unit tests verify JAXB logical bytes; HTTP/MIME tests verify actual wire formatting.
- [ ] Negative tests cover missing Content-IDs, duplicate parts, oversized bodies, malformed boundaries, truncated responses, and signature failures.
- [ ] Concurrency, connection pool release, graceful shutdown, and storage cleanup are tested.
- [ ] Interoperability tests run using an independent client generated from the partner's WSDL.
- [ ] Contract versioning/migration plans exist when switching between SwA and MTOM—never change in production without coordination.

## 30. Summary

**SOAP with Attachments (SwA)**, **XML-binary Optimized Packaging (XOP)**, and **Message Transmission Optimization Mechanism (MTOM)** are three related concepts that **do not substitute for one another**. SwA packages SOAP alongside independent MIME parts under MIME/reference contract rules; XOP provides an optimized serialization for binary values represented as Base64 in the XML Infoset; MTOM applies XOP optimization to SOAP exchanges so binary content travels efficiently while preserving **logical XSD `xs:base64Binary`**.

In **contract-first Spring Web Services**, start from the XSD/WSDL and partner capabilities: use JAXB `byte[]`/`DataHandler`/`@XmlMimeType` matching your bindings, enable `Jaxb2Marshaller.setMtomEnabled(true)` when using MTOM, and use manual MIME attachment APIs **only when the contract truly requires SwA or independent parts**. Never conclude "MTOM works" just because a Java object holds a file: verify MIME/XOP **on the HTTP wire**, resolve `cid` properly, and confirm intact binary bytes.

Finally, bandwidth optimization does not replace security. Large attachments require **size limits, lifecycle-safe streaming, secure storage, TLS/mTLS, WS-Security signed-parts policies, malware inspection, cleanly categorized SOAP Faults, and cross-system interoperability tests**. When each mechanism is used in its proper role, a SOAP service exchanges documents efficiently, avoids hard-to-diagnose MIME/JAXB bugs, and runs reliably across enterprise systems.
