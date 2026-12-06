# Jaxb2Marshaller, mtomEnabled, and Binary Data Mapping

## 1. Why Does SOAP Need Attachments?

In **contract-first Spring Web Services (Spring-WS)**, the SOAP Body typically holds XML for orders, documents, transactions, or partner data. However, a SOAP operation may also need to transfer **PDF files, images, spreadsheets, e-invoices, scans, digitally signed documents, or arbitrary binary blobs**.

XML is text-based and cannot embed raw bytes arbitrarily inside text elements. XML Schema uses **`xs:base64Binary`** to represent bytes as Base64. This works with XML, yet for large files it incurs steep payload size and memory penalties: Base64 increases size by roughly one-third, plus the overhead of creating Strings, byte arrays, and SOAP Envelopes.

**MTOM** (*Message Transmission Optimization Mechanism*) paired with **XOP** (*XML-binary Optimized Packaging*) allows binary content to travel as **separate MIME attachments** inside an HTTP `multipart/related` package. The receiver still sees the **equivalent logical XML value of `xs:base64Binary`**, without changing the business data model in the XSD.

In the Spring ecosystem, **`Jaxb2Marshaller#setMtomEnabled(true)`** enables JAXB/OXM to use MIME-aware attachment marshalling/unmarshalling when **the processing path actually provides a MIME-capable SOAP message**. Common Java property types are `byte[]` and `jakarta.activation.DataHandler`.

### Lesson Objectives

1. Distinguish **inline Base64**, **MTOM/XOP**, and SOAP with Attachments (SwA).
2. Design XSDs with `xs:base64Binary` and `xmime:expectedContentTypes`.
3. Understand JAXB mappings using `byte[]`, `DataHandler`, and `@XmlMimeType`.
4. Configure `Jaxb2Marshaller`, the SOAP message factory, and `WebServiceTemplate`.
5. Understand the difference between **MTOM enabled** and **binary actually packaged as a MIME part**.
6. Send/receive files using bounded streaming with safe memory usage and data source lifecycles.
7. Separate XML Schema validation, business validation, SOAP Faults, and WS-Security.
8. Verify XOP/Content-ID on the wire using a real SOAP client and server.

Running example: SOAP operation `UploadDocument` in namespace `https://example.org/documents/v1`. The namespace is an XML identifier, **not an HTTP endpoint URL**. The client sends metadata along with the document file; the server returns a document ID and actual checksum.

## 2. Inline Base64 vs. MTOM/XOP

Suppose our sample byte sequence is:

```text
25 50 44 46
```

These are the leading four bytes of many PDF files, `%PDF` in ASCII. Their Base64 encoding is:

```text
JVBERg==
```

### 2.1. Inline Content in XML

```xml
<doc:UploadDocumentRequest
    xmlns:doc="https://example.org/documents/v1">
  <doc:clientRequestId>REQ-2026-0001</doc:clientRequestId>
  <doc:fileName>invoice.pdf</doc:fileName>
  <doc:mediaType>application/pdf</doc:mediaType>
  <doc:declaredBytes>4</doc:declaredBytes>
  <doc:content>JVBERg==</doc:content>
</doc:UploadDocumentRequest>
```

This is a regular XML payload; the `content` element holds Base64 text. These sample bytes **do not form a complete PDF**.

The unwrapped Base64 character count for `n` input bytes is:

\[
4 \times \left\lceil \frac{n}{3} \right\rceil
\]

For example, 3 MiB of binary produces roughly 4 MiB of Base64 characters, before counting XML/HTTP framing and temporary copies inside the JVM. That is why a file of several tens of MiB can consume huge amounts of heap if `byte[]` and Base64 Strings are materialized across multiple layers.

### 2.2. Content Optimized with MTOM

With MTOM/XOP, XML **in the MIME root part** replaces the Base64 text with a reference:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="https://example.org/documents/v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <doc:clientRequestId>REQ-2026-0001</doc:clientRequestId>
  <doc:fileName>invoice.pdf</doc:fileName>
  <doc:mediaType>application/pdf</doc:mediaType>
  <doc:declaredBytes>4</doc:declaredBytes>
  <doc:content>
    <xop:Include href="cid:pdf-123@example.org"/>
  </doc:content>
</doc:UploadDocumentRequest>
```

Actual bytes are placed into a binary MIME part with the matching Content-ID. MTOM optimizes **transmission**, without replacing `xs:base64Binary` in the logical XML Infoset.

### 2.3. Do Not Confuse MTOM with SwA

| Characteristic | Inline Base64 | MTOM/XOP | SwA / swaRef |
|---|---|---|---|
| Logical data contract | `xs:base64Binary` | Still `xs:base64Binary` | Often uses an attachment reference type |
| Wire transport | XML text | MIME multipart + XOP Include | MIME multipart + attachment reference |
| Java mapping | Usually `byte[]` | `byte[]` or `DataHandler` | May use `@XmlAttachmentRef` |
| Two-sided support | Basic XML/SOAP | Requires MTOM/XOP support | Requires matching SwA support/profile |
| Purpose | Simple, compatible | Optimize binary transport | Attachments via explicit referencing scheme |

**`@XmlAttachmentRef` is not an MTOM switch for `xs:base64Binary`.** It belongs to separate attachment reference mechanisms that can alter bindings and wire contracts. This lesson focuses on MTOM/XOP for logical binary values.

## 3. MIME Multipart and Content-ID Structure

A SOAP 1.1 HTTP request using MTOM looks like:

```http
POST /ws/documents HTTP/1.1
Host: documents.example.org
MIME-Version: 1.0
Content-Type: multipart/related; boundary="BND42";
  type="application/xop+xml";
  start="<root-42@example.org>";
  start-info="text/xml"

--BND42
Content-Type: application/xop+xml; charset=UTF-8; type="text/xml"
Content-ID: <root-42@example.org>

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:doc="https://example.org/documents/v1"
               xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <soap:Body>
    <doc:UploadDocumentRequest>
      <doc:clientRequestId>REQ-2026-0001</doc:clientRequestId>
      <doc:fileName>invoice.pdf</doc:fileName>
      <doc:mediaType>application/pdf</doc:mediaType>
      <doc:declaredBytes>4</doc:declaredBytes>
      <doc:content>
        <xop:Include href="cid:pdf-42@example.org"/>
      </doc:content>
    </doc:UploadDocumentRequest>
  </soap:Body>
</soap:Envelope>

--BND42
Content-Type: application/pdf
Content-Transfer-Encoding: binary
Content-ID: <pdf-42@example.org>

%PDF
--BND42--
```

**This sample is abbreviated to teach structure**: real MIME requires strict CRLFs/boundaries, binary bytes cannot all be shown as printable text, and `%PDF` represents just the first 4 bytes. Never copy this verbatim as a production fixture.

Components:

1. HTTP `Content-Type: multipart/related` signals a multi-part message.
2. The first part carries the SOAP Envelope encoded as XOP with media type `application/xop+xml`.
3. The `xop:Include` element carries URI `cid:pdf-42@example.org`.
4. The MIME part holding raw bytes has `Content-ID: <pdf-42@example.org>`.
5. The receiver links both parts by Content-ID and restores the logical binary value.

If `href` fails to match a Content-ID, the file cannot be resolved properly. The `xop` prefix may vary, but the namespace URI must be `http://www.w3.org/2004/08/xop/include`.

SOAP 1.2 uses a different SOAP media type (such as `application/soap+xml` inside the XOP root), a different Fault structure, and binding-specific action rules. Never force hardcoded `text/xml` or SOAP 1.1 `SOAPAction` onto every multipart request; let the message factory and wire serializer follow the SOAP version.

### 3.1. Logical XML Differs from Wire XML

```mermaid
flowchart TD
    A["XSD xs:base64Binary"] --> B["JAXB object with binary property"]
    B --> C["Jaxb2Marshaller: MTOM enabled?"]
    C -->|No / not optimized| D["SOAP XML Base64 text"]
    C -->|Optimizable| E["multipart/related"]
    E --> F["Root SOAP part: xop:Include"]
    E --> G["MIME binary part Content-ID"]
    F --> H["Receiver restores logical value"]
    G --> H
    D --> H
    H --> I["byte[] or DataHandler"]
```

**XSD validation targets the logical XML value** after XOP processing—never throw the raw XOP root XML into a schema validator expecting Base64 text and conclude the message is invalid.

## 4. Contract-First XSD Design for `UploadDocument`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/documents/v1"
           xmlns:xmime="http://www.w3.org/2005/05/xmlmime"
           targetNamespace="https://example.org/documents/v1"
           elementFormDefault="qualified">

  <xs:simpleType name="DocumentIdType">
    <xs:restriction base="xs:string">
      <xs:pattern value="DOC-[0-9]{6}"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="Sha256HexType">
    <xs:restriction base="xs:string">
      <xs:pattern value="[0-9a-fA-F]{64}"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="UploadDocumentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientRequestId" type="xs:token"/>
        <xs:element name="fileName" type="xs:token"/>
        <xs:element name="mediaType" type="xs:token"/>
        <xs:element name="declaredBytes" type="xs:long"/>
        <xs:element name="sha256Hex" type="tns:Sha256HexType"/>
        <xs:element name="content"
                    type="xs:base64Binary"
                    xmime:expectedContentTypes="application/octet-stream"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="UploadDocumentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="documentId" type="tns:DocumentIdType"/>
        <xs:element name="acceptedBytes" type="xs:long"/>
        <xs:element name="sha256Hex" type="tns:Sha256HexType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

| Field | XML type | Responsibility |
|---|---|---|
| `clientRequestId` | `xs:token` | Application-validated idempotency/correlation key |
| `fileName` | `xs:token` | Filename, unsafe to use directly as a filesystem path |
| `mediaType` | `xs:token` | Client-declared MIME type; must be verified via file signature |
| `declaredBytes` | `xs:long` | Declared byte count; server must count actual bytes |
| `sha256Hex` | 64-char hex string | Declared checksum; server must recompute |
| `content` | **`xs:base64Binary`** | Logical binary data, eligible for MTOM optimization |
| `xmime:expectedContentTypes` | MIME metadata | Hint for JAXB/XJC regarding expected media type |

**Deliberate limitation:** `xs:long` allows negative integers; to reject negatives at the schema level, define a custom simpleType with `minInclusive=0`, while the business layer still counts actual bytes. `fileName` requires allowlist/path-traversal protection, `mediaType` requires signature checks, and checksums must be verified against real bytes. Never treat XSD validity as proof of file safety.

### 4.1. `xmime:expectedContentTypes` Is a Hint, Not an MTOM Switch

The XML MIME annotation tells binding generators the expected content type; several XJC/JAXB providers generate `DataHandler` instead of `byte[]`. **There is no guarantee every generator emits the same Java type** or always produces a MIME part. Inspect generated classes, the JAXB runtime, and actual SOAP wire traffic.

### 4.2. Never Put `xop:Include` Into the Business XSD

Do not define `content` as an "XOP Include element" instead of `xs:base64Binary`. MTOM is an optimization of the **wire representation**, so the logical data contract remains `xs:base64Binary`. If your enterprise uses SwA/swaRef, that is a distinct contract that must be published explicitly.

### 4.3. WSDL, SOAPAction, and MTOM

In WSDL 1.1, a document/literal `wsdl:part` normally references the global element `UploadDocumentRequest`. The WSDL binding defines the SOAP operation and action; MTOM capability can be advertised/agreed via corresponding policies/profiles.

**Never conclude that because a WSDL contains `xs:base64Binary`, the endpoint necessarily supports `multipart/related`.** Consumer and provider must agree on MTOM and test it in practice. A partner supporting inline Base64 only may reject XOP multipart even when the logical XSD matches.

## 5. Java Mapping: `byte[]` or `DataHandler`?

### 5.1. `byte[]`

```java
@XmlElement(required = true)
@XmlMimeType("application/octet-stream")
private byte[] content;
```

- Convenient when payloads are small and already in heap.
- JAXB encodes/decodes Base64 automatically; providers may still optimize with MTOM when configured appropriately.
- The byte array **already occupies heap for the entire file**; enabling MTOM does not turn an array into a stream.
- Many concurrent requests can trigger GC pressure or OOM on large files.

### 5.2. `DataHandler`

Jakarta Activation provides `jakarta.activation.DataHandler` and `jakarta.activation.DataSource` to represent binary data backed by a data source.

```java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;

@XmlElement(required = true)
@XmlMimeType("application/octet-stream")
private DataHandler content;
```

Benefits:

- Allows acquiring an `InputStream` on demand rather than calling `Files.readAllBytes(...)` upfront.
- Exposes MIME type via `DataSource#getContentType()`.
- JAXB with MTOM can use `AttachmentMarshaller` to write bytes directly to a MIME part.
- Receivers can expose `DataHandler` for bounded stream reading.

**Does not guarantee end-to-end zero-copy or O(1) memory**: the JAXB runtime, SAAJ message factory, HTTP sender, security signing/encryption, and MIME parser may buffer or materialize data. Measure heap and load in practice.

### 5.3. What Does `@XmlMimeType` Do and Not Do?

The `@XmlMimeType("application/octet-stream")` annotation supplies JAXB MIME metadata for a binary property. It does NOT:

- Enable HTTP multipart on its own.
- Produce an attachment when the SOAP message factory lacks MIME support.
- Verify the file is genuinely a PDF/image or malware-free.
- Enforce file size limits, protect memory, prevent replays, or sign data.
- Guarantee every binary field emits `xop:Include` regardless of size.

### 5.4. Illustrative JAXB Class

```java
package org.example.documents.contract;

import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
    name = "UploadDocumentRequest",
    namespace = "https://example.org/documents/v1")
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {
    "clientRequestId", "fileName", "mediaType",
    "declaredBytes", "sha256Hex", "content"
})
public class UploadDocumentRequest {
    @XmlElement(required = true)
    private String clientRequestId;
    @XmlElement(required = true)
    private String fileName;
    @XmlElement(required = true)
    private String mediaType;
    @XmlElement(required = true)
    private long declaredBytes;
    @XmlElement(required = true)
    private String sha256Hex;
    @XmlElement(required = true)
    @XmlMimeType("application/octet-stream")
    private DataHandler content;

    public UploadDocumentRequest() {}

    // Corresponding getters/setters omitted to focus on mapping.
}
```

This is an **illustrative class**; in contract-first development, prefer generating code from the approved XSD. If XJC emits `JAXBElement`/`ObjectFactory`, the client must marshal the proper root object. Never hand-edit generated classes because regeneration overwrites changes.

**Namespace note for child elements:** the XSD in section 4 sets `elementFormDefault="qualified"`. If you write JAXB classes manually as above, add a package-level annotation so local elements belong to the target namespace:

```java
// package-info.java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "https://example.org/documents/v1",
    elementFormDefault = jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED)
package org.example.documents.contract;
```

Without it, JAXB may emit **unqualified** child elements, causing XSD validation errors even with the right root QName. In contract-first projects, XJC normally generates `package-info.java`; check and preserve it alongside the generated classes.

### 5.5. Never Mix `jakarta` and `javax`

Spring Boot 3+/Spring Framework 6 uses Jakarta APIs such as `jakarta.activation.DataHandler` and `jakarta.xml.bind.*`; older stacks used `javax.activation` and `javax.xml.bind`. Pick a JAXB runtime, XJC, and versions consistent with your Spring-WS release. Never fix `ClassNotFoundException` by haphazardly mixing the two generations.

## 6. What Does `Jaxb2Marshaller#setMtomEnabled(true)` Actually Enable?

Spring OXM's `Jaxb2Marshaller` supports JAXB marshalling and MIME-aware paths via `MimeMarshaller`/`MimeUnmarshaller`. When you call:

```java
marshaller.setMtomEnabled(true);
```

the marshaller is permitted to use JAXB's attachment marshaller/unmarshaller **whenever the XML source/destination resides in an appropriate MIME-capable SOAP container**.

Achieving real MTOM requires **all of the following together**:

1. The JAXB object has an appropriately mapped binary property.
2. Spring's `Jaxb2Marshaller` has MTOM enabled.
3. Requests actually use **that exact marshaller bean**.
4. The SOAP message factory builds and serializes attachments.
5. The message sender preserves multipart headers and MIME parts.
6. The partner SOAP endpoint supports MTOM/XOP per SOAP binding.
7. The provider decides to optimize the payload, which may depend on size/field type.

**Enabling MTOM capability does not guarantee every file becomes a MIME attachment.** For tiny payloads or certain mappings, JAXB/stacks may still emit inline Base64.

### 6.1. Illustrative Spring OXM Bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class DocumentsOxmConfiguration {

    @Bean
    public Jaxb2Marshaller documentsMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
            "org.example.documents.contract");
        marshaller.setMtomEnabled(true);
        return marshaller;
    }
}
```

The package must contain XJC-generated JAXB metadata (such as `ObjectFactory` or `jaxb.index`). Some projects use `setClassesToBeBound(...)` instead. Defining a marshaller bean **does not automatically ensure** all endpoint/server paths use that bean.

### 6.2. The `StreamResult` and `StringWriter` Trap

If you marshal directly:

```java
marshaller.marshal(request, new StreamResult(writer));
```

`StreamResult` provides no **SOAP MIME container** to hold binary attachments. The output will be inline Base64 even with MTOM enabled. That is not evidence of broken MTOM transport: the test simply bypassed SOAP message/HTTP packaging.

### 6.3. Right Bean Defined, Different Bean Wired

For instance, `documentsMarshaller` has MTOM enabled, yet `WebServiceTemplate` is wired with a different `Jaxb2Marshaller` or an auto-created JAXB processor, so the flag never applies. Verify actual Spring context wiring:

```java
template.setMarshaller(documentsMarshaller);
template.setUnmarshaller(documentsMarshaller);
```

## 7. Configuring the SOAP Message Factory and `WebServiceTemplate`

### 7.1. SAAJ SOAP Message Factory

```java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Bean
public SaajSoapMessageFactory documentsSoapFactory() {
    SaajSoapMessageFactory factory =
        new SaajSoapMessageFactory();

    // SOAP version must match the WSDL binding.
    factory.setSoapVersion(SoapVersion.SOAP_11);
    return factory;
}
```

SAAJ supports SOAP messages with attachments. For SOAP 1.2, configure `SoapVersion.SOAP_12` when supported by the contract and message factory/runtime. Root `Content-Type` and SOAP Fault structure must match the SOAP version.

### 7.2. `WebServiceTemplate` Using the Right Marshaller and Factory

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Bean
public WebServiceTemplate documentsWebServiceTemplate(
        SaajSoapMessageFactory documentsSoapFactory,
        Jaxb2Marshaller documentsMarshaller) {

    WebServiceTemplate template =
        new WebServiceTemplate(documentsSoapFactory);

    template.setMarshaller(documentsMarshaller);
    template.setUnmarshaller(documentsMarshaller);
    template.setDefaultUri(
        "https://documents.example.org/ws/documents");

    return template;
}
```

Externalize the SOAP service URI per environment and contract. In production, wire a message sender configured with TLS/mTLS, timeouts, connection pooling, and proxy policies. The snippet above focuses on **wiring the MTOM-enabled JAXB marshaller**.

### 7.3. The Sender Must Preserve MIME Multipart

When sending MTOM, the HTTP sender must preserve `Content-Type`/boundary, the root SOAP part, binary parts, and Content-IDs. Never blindly overwrite requests with `Content-Type: text/xml` or strip `SOAPAction`.

With custom Apache HttpClient senders, check SOAP framing headers `Content-Length`/`Transfer-Encoding` managed by the message factory/HttpClient; that is an HTTP transport concern separate from `mtomEnabled`. Enabling connection pooling does not enable MTOM, and vice versa.

### 7.4. Never Infer Server MTOM from Client Beans

A `WebServiceTemplate` configured with an MTOM-enabled `documentsMarshaller` **only proves the client path**. A server `@Endpoint` may use separate `MethodArgumentResolver`/JAXB processors instead of that bean. On the server side, verify attachment-aware unmarshalling, response marshalling, SOAP factory, and interceptor chains in the **server `ApplicationContext`**.

## 8. Safely Creating `DataHandler` from a `DataSource`

### 8.1. Why `Files.readAllBytes(...)` Is Unsuitable for Large Files

```java
byte[] bytes = Files.readAllBytes(filePath);
```

This statement holds **the entire file** in a single heap array. With 50 MiB files and 20 concurrent requests, raw bytes alone approach 1 GiB, excluding JAXB, SAAJ, Base64, response buffers, and HTTP transport copies.

When reading from disk or object storage, `DataHandler` paired with `DataSource` models binary content without forcing everything onto the heap upfront. Still, test carefully because **SOAP/MIME libraries may buffer** even when given a streaming source API.

### 8.2. Example On-Demand File-Reading `DataSource`

```java
package org.example.documents.soap.binary;

import jakarta.activation.DataSource;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class PathDataSource implements DataSource {
    private final Path path;
    private final String contentType;

    public PathDataSource(Path path, String contentType) {
        this.path = path;
        this.contentType = contentType;
    }

    @Override
    public InputStream getInputStream() throws IOException {
        return Files.newInputStream(path);
    }

    @Override
    public OutputStream getOutputStream() throws IOException {
        throw new IOException("Read-only data source");
    }

    @Override
    public String getContentType() {
        return contentType;
    }

    @Override
    public String getName() {
        return path.getFileName().toString();
    }
}
```

The application constructs the handler:

```java
import jakarta.activation.DataHandler;
import java.nio.file.Path;

Path trustedPath = Path.of("/trusted/staging/document.pdf");
DataHandler content = new DataHandler(
    new PathDataSource(trustedPath, "application/pdf"));
```

**This source comes from an application-controlled path, never a path supplied by a SOAP client.** Directly passing `fileName` from a request into a filesystem path risks path traversal and unauthorized file access.

### 8.3. Keep the Data Source Alive Until Sending Completes

When a `DataHandler` references a file-backed `DataSource`:

1. The file must exist **until SOAP marshalling and HTTP transport complete**.
2. If the implementation reads attachments lazily, deleting a temp file right after creating `DataHandler` will fail.
3. If the source cannot reopen streams, libraries that read multiple times to compute sizes/signatures or retry will hit exhausted streams.
4. Ideally, the data source can reopen streams safely, or else explicitly document it as one-shot and disable automatic retries.
5. Temp files and streams must be cleaned up within the unit of work, even when SOAP calls fail.

Never hold an open `InputStream` in a singleton or mutable global field shared across SOAP calls. When backing a `DataSource` with object storage, manage credentials, read timeouts, and proper stream closing.

## 9. SOAP Client: Building and Sending Requests with `WebServiceTemplate`

Assuming XJC generated `UploadDocumentRequest` from XSD with a `DataHandler` setter for `content`, a compact SOAP client looks like:

```java
package org.example.documents.soap.client;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class DocumentsSoapClient {
    private final WebServiceTemplate webServiceTemplate;

    public DocumentsSoapClient(WebServiceTemplate webServiceTemplate) {
        this.webServiceTemplate = webServiceTemplate;
    }

    public Object upload(UploadDocumentRequest request) {
        return webServiceTemplate.marshalSendAndReceive(
            request,
            new SoapActionCallback(
                "urn:example:documents:UploadDocument"));
    }
}
```

Illustrative caller:

```java
UploadDocumentRequest request = new UploadDocumentRequest();

request.setClientRequestId("REQ-2026-0001");
request.setFileName("invoice.pdf");
request.setMediaType("application/pdf");
request.setDeclaredBytes(actualFileSize);
request.setSha256Hex(actualSha256);
request.setContent(new DataHandler(
    new PathDataSource(trustedStagingPath, "application/pdf")));

Object response = documentsSoapClient.upload(request);
```

This assumes `actualFileSize`, `actualSha256`, and `trustedStagingPath` are computed from the real file, with project imports for JAXB classes, `DataHandler`, and `PathDataSource`. Replace the sample `SOAPAction` with the value published in your **WSDL binding**, never guessing from the `upload` method name.

**Contract-first note:** XJC may generate `ObjectFactory.createUploadDocumentRequest(...)` returning `JAXBElement<T>` rather than a class annotated with `@XmlRootElement`. In that case, marshal the exact root object required by the contract. Never modify the XSD merely for Java convenience.

### 9.1. `setMtomEnabled(true)` Does Not Magically Transform `WebServiceTemplate`

You need both settings:

```java
marshaller.setMtomEnabled(true);

template.setMarshaller(marshaller);
template.setUnmarshaller(marshaller);
```

along with creating SOAP messages from a MIME-capable factory. If `WebServiceTemplate` actually uses a different marshaller instance, the wire output may stay inline Base64.

### 9.2. SOAP Faults Differ from MIME/Transport Errors

- **SOAP Fault:** a valid SOAP Envelope carrying a Fault from the provider, e.g., due to quotas, invalid files, or business rejections.
- **HTTP transport error:** connection refused, timeout, TLS/mTLS failure.
- **MIME parsing error:** corrupt multipart boundary, missing Content-ID, or unresolved XOP URI.
- **JAXB/XML mapping error:** unbound root QName, incompatible `DataHandler` type, or mismatched generated classes.

Do not lump all of these into "JAXB failed to upload file". Diagnose layer by layer and retry only when the operation's idempotency policy permits.

## 10. SOAP Server: Receiving Binaries via `@RequestPayload`

A Spring-WS endpoint can receive the unmarshalled JAXB request class:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class DocumentsEndpoint {
    private static final String NS =
        "https://example.org/documents/v1";

    private final DocumentIngestionService ingestion;

    public DocumentsEndpoint(DocumentIngestionService ingestion) {
        this.ingestion = ingestion;
    }

    @PayloadRoot(namespace = NS, localPart = "UploadDocumentRequest")
    @ResponsePayload
    public UploadDocumentResponse upload(
            @RequestPayload UploadDocumentRequest request) {

        DocumentRecord record = ingestion.accept(
            request.getClientRequestId(),
            request.getFileName(),
            request.getMediaType(),
            request.getDeclaredBytes(),
            request.getSha256Hex(),
            request.getContent());

        UploadDocumentResponse response = new UploadDocumentResponse();
        response.setDocumentId(record.documentId());
        response.setAcceptedBytes(record.actualBytes());
        response.setSha256Hex(record.sha256Hex());
        return response;
    }
}
```

**The code above is a structural template**, not a standalone runnable file: `DocumentIngestionService`, `DocumentRecord`, and the JAXB classes are domain/generated types to implement. When XJC produces `JAXBElement` or resolvers do not match direct types, adjust the method signature to fit your Spring-WS version and JAXB processor.

### 10.1. Distinguish Endpoint JAXB Processors from Client OXM Beans

A common misconception: configuring an MTOM-enabled `Jaxb2Marshaller` on the client and assuming server `@Endpoint` methods automatically use it. In reality, Spring-WS endpoint adapters may use separate JAXB method argument/return value handlers.

Verify the **server runtime**:

- Can the SOAP message factory read `multipart/related` and attachments?
- Which resolver handles `@RequestPayload`, and does it support XOP/MTOM for `DataHandler`?
- Are Content-IDs resolved to the exact binary bytes?
- Does the server cap HTTP body size and MIME part count/size before buffering?
- If responses carry binaries, do they pass through an MTOM-capable marshalling path?
- Do XML/XSD validation interceptors and WS-Security work cleanly on these messages?

If low-level MIME access is needed, use attachment-aware APIs on `SoapMessage`/`MimeMessage` or Spring-WS marshalling supporting `MimeContainer`. Never grab the text of `xop:Include` with XPath assuming it holds the file's Base64.

### 10.2. Can You Read the Raw XML Payload to Extract the File?

Inspecting the **XOP root part on the wire**, the `content` element contains:

```xml
<xop:Include href="cid:file-42@example.org"
             xmlns:xop="http://www.w3.org/2004/08/xop/include"/>
```

An XPath expression querying `content/text()` returns an empty string, not binary content. Use an attachment-aware parser/unmarshaller to reconstruct the logical binary value, or resolve `cid:` via MIME APIs with full validation.

**Never write a DIY MIME parser by splitting strings on boundaries**: binary payloads can contain arbitrary bytes; `Content-Type`, encodings, nested parts, and escaping require a dedicated MIME library.

## 11. Streaming File Reads, Size Caps, and Checksum Verification

Client-supplied `declaredBytes` and `sha256Hex` **must never be trusted directly**. The server must count actual bytes, enforce size limits, compute hashes, and validate content before committing.

### 11.1. Java Bounded Copy and SHA-256

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import jakarta.activation.DataHandler;

public final class BinaryReader {

    private static final long MAX_BYTES = 25L * 1024L * 1024L;

    public static Result copyAndHash(
            DataHandler data, OutputStream destination)
            throws IOException {

        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        byte[] buffer = new byte[16 * 1024];
        long total = 0;

        try (InputStream source = data.getInputStream()) {
            int count;
            while ((count = source.read(buffer)) != -1) {
                if (count == 0) {
                    continue;
                }
                if (count > MAX_BYTES - total) {
                    throw new IllegalArgumentException(
                        "Document size exceeds configured limit");
                }

                digest.update(buffer, 0, count);
                destination.write(buffer, 0, count);
                total += count;
            }
        }

        return new Result(
            total,
            HexFormat.of().formatHex(digest.digest()));
    }

    public record Result(long actualBytes, String sha256Hex) {}
}
```

This code requires Java 17+ for `HexFormat`. `OutputStream destination` is opened by the caller, and **the caller is responsible for closing it**; this method intentionally closes only the `InputStream` opened from `DataHandler`. This code alone does not prove the file is truly a PDF, free of malware, or transactionally committed.

### 11.2. Never Write Unverified Files Directly to Primary Storage

A safe pipeline:

1. Cap HTTP body, MIME parts, and total request size **before** SAAJ/JAXB buffers the whole request.
2. Enforce authentication, authorization, quotas, and WS-Security policies.
3. Read `DataHandler` under a byte cap into **quarantine/temp staging storage**.
4. Compute the checksum and compare with declared values and actual length.
5. Verify the MIME type via file signature/format parser; never trust `mediaType` or file extensions.
6. Run antivirus/malware/content checks if required by business policy.
7. Sanitize filename/path checks and assign a server-generated storage key.
8. Commit only verified files and metadata.
9. Clean up temp files across happy paths, SOAP Faults, timeouts, and cancellations.
10. Return a safe SOAP response; never log raw bytes or WS-Security Headers.

If a limit is exceeded **after part of the file has been written**, delete/roll back the staging file. Reading a stream does not provide transactional rollback.

### 11.3. SHA-256 Verifies Integrity, Not Identity

An untrusted client can craft a malicious file and compute its matching checksum. Therefore, a matching checksum only proves **received bytes match declared bytes**; it does not prove the document is benign or the sender is authorized.

To verify origin, enforce TLS/mTLS, identity, authorization, WS-Security signatures, and contract-defined business rules.

### 11.4. Never Treat `DataHandler#getContentType()` as Proof of File Safety

`getContentType()` returns metadata provided by the `DataSource`/producer, not a content inspection result. A file named `invoice.pdf` can carry a non-PDF payload. Use reliable content sniffing/signature parsers and a media-type allowlist. Never concatenate client-supplied `fileName` directly into filesystem paths.

## 12. Logical XML/XSD Validation vs. Real File Inspection

An MTOM message can be **completely XSD-valid** because `content` carries a logical `xs:base64Binary` value. Yet the binary file can still:

- Mismatch declared size.
- Have a wrong checksum.
- Be a disallowed format.
- Contain malicious content or malware.
- Exceed tenant/user quotas.
- Carry path-traversal or injection filenames/metadata.
- Lack authorization for the upload operation.

### 12.1. Do Not Confuse Raw XOP Root with Logical XML

If you pass the root MIME part containing `<xop:Include>` into an XSD 1.0 validator expecting `xs:base64Binary`, it may flag a structural error. MTOM/XOP requires **reconstructing the XML Infoset** per spec before validating the logical binary value. On the server, verify that your validation pipeline is MTOM-aware rather than feeding raw XOP root XML directly.

### 12.2. `PayloadValidatingInterceptor` Is Not a File Scanner

Spring-WS's `PayloadValidatingInterceptor` validates the SOAP Body against XSD, but it does not verify checksums, real file types, antivirus status, or upload authorization. Parts of a validation path may materialize payloads; benchmark memory under large MIME data.

### 12.3. Inline Base64 and MTOM Should Share the Same Business Rules

A partner may transmit the same logical `xs:base64Binary` in either wire format. When the contract allows both, the business service must enforce identical byte limits, checksums, file-type checks, authorization, and quotas—never skip checks just because one format is "optimized".

## 13. MTOM Thresholds, Lazy Streaming, and Memory

### 13.1. No Universal MTOM Threshold Applies to Every Provider

When `mtomEnabled=true`, implementations may evaluate binary field size before emitting a separate MIME part. Small files can remain inline Base64 because MIME headers/boundaries add overhead.

Do not assume every Spring-WS/JAXB runtime exposes a uniform property named `mtomThreshold`. Check your exact JAXB implementation and SOAP message factory if threshold tuning is needed, and pin versions in tests to avoid unexpected wire changes.

### 13.2. Streaming `DataHandler` Does Not Guarantee End-to-End Zero-Copy

Several stages can allocate memory:

- JAXB marshaller/`AttachmentMarshaller`.
- SAAJ message construction and MIME serialization.
- HTTP sender buffering or retry policies.
- SOAP WS-Security signing/encrypting attachments.
- Validation or audit interceptors parsing/copying payloads.
- Application code reading a file into `byte[]` before building `DataHandler`.

Therefore, measure peak heap, allocation rate, GC, and throughput under **many concurrent large attachments**, not just single-request size.

### 13.3. Backpressure and Concurrency Caps on Uploads

A service permitting 25 MiB files and 100 concurrent uploads places massive pressure on memory if the SOAP stack materializes multiparts. Cap total HTTP request size, attachment count/bytes, concurrent ingestions, timeouts, and temp storage capacity. Apply bulkheads/semaphores and rate limiting as needed.

Do not rely solely on raising JVM heap to cure OOMs: fix buffering, cap uploads, and improve streaming/staging architecture.

## 14. Data Source Lifecycles and Failure Modes

| Symptom | Common cause | Remediation |
|---|---|---|
| `IOException: stream closed` | Stream/file closed before SOAP send finished | Keep datasource alive through end of send |
| Empty attachment | `DataHandler` points to deleted file or exhausted stream | Use safely repeatable sources |
| Server reads once, second pass fails | Non-repeatable data source | Avoid implicit re-reads; design one-pass or spool |
| OOM on large files | SAAJ/JAXB/HTTP materializing bytes | Profile heap, cap sizes, consider streaming stacks |
| Upload truncated mid-transfer | Client timeout / connection reset | Clean up staging, enforce idempotency and retries |
| File persisted despite SOAP Fault | Written to storage before validation/rollback | Transactional staging + cleanup |
| HTTP retry creates duplicate document | Non-idempotent POST retried without key | Unique `clientRequestId` and status lookup |
| Wrong MIME type | Client declares `application/pdf` with different bytes | File signature and content policy |

For document-creating operations, **`clientRequestId`** aids idempotency only when enforced: the server must persist and check request IDs atomically under transaction/uniqueness rules and define what to return on duplicate submissions.

## 15. WS-Security, Digital Signatures, and Binary Attachments

SOAP MTOM does not provide **authentication, integrity, authorization, or replay protection**.

### 15.1. Independent Mechanisms

| Mechanism | What it protects | What it does NOT solve |
|---|---|---|
| HTTPS/TLS | Connection channel between two endpoints or protected hops | Caller upload authorization; at-rest storage safety |
| mTLS/X.509 client auth | Mutual transport authentication per trust policy | End-to-end integrity across intermediaries |
| WS-Security signature/encryption | SOAP message/parts per security policy, timestamps/tokens | XML schema, quotas, malware, actual file type |
| MTOM/XOP | Efficient byte transmission | Identity authentication, signing, or encryption |
| XSD/JAXB | Wire contract and Java/XML mapping | File signatures, checksums, authorization, malicious payloads |

When SOAP messages are signed, clarify **what is covered**: only the SOAP Body root or also MIME attachments, and which references/transforms both security stacks support.

### 15.2. Risk of Signing the SOAP Body Without Protecting Attachments

On the MTOM wire, the SOAP Body holds `xop:Include href="cid:..."` pointing to the MIME part. If security policy signs an XML representation excluding the binary part or omits compatible transforms/profiles, attachment bytes may not be protected as intended.

To prevent this:

1. Agree on an explicit **WS-Security attachment protection** policy between both parties.
2. Verify signatures/references genuinely cover the content bytes, not just the `Content-ID` string.
3. Test XOP/MTOM transforms and SOAP message security providers on both sides.
4. Test mutating one byte of the MIME attachment after signing: the receiver must **reject** it when integrity is required.
5. Test altering `Content-ID`/href, injecting unexpected MIME parts, or duplicating Content-IDs.
6. Verify timestamps, certificate chains/truststores, token authorization, and replay protection.

Never assume `Jaxb2Marshaller#setMtomEnabled(true)` signs attachments. It is an **OXM/optimization** setting, not a WSS4J security configuration.

### 15.3. Never Log Sensitive Data

In enterprise integrations, documents carry customer records, contracts, payment details, and signatures. Never log raw `DataHandler` streams, Base64 text, MIME bytes, SOAP Security Headers, or key material.

Log only approved metadata such as document ID, byte count, SHA-256 (if permitted by policy), normalized correlation ID, latency, and error codes. If originals must be retained for auditing, use dedicated storage with strict access controls.

## 16. Classifying MTOM Failures and SOAP Faults

Failures can arise at multiple layers:

| Layer | Examples | Handling |
|---|---|---|
| HTTP transport | Connect timeout, TLS trust failure | Transport/client exception; may have no SOAP Fault |
| MIME parser | Broken boundary or Content-ID | Reject malformed multipart; distrust payload |
| XOP reconstruction | Unresolved `cid:`, duplicate Content-ID | Reject invalid attachment reference |
| JAXB/OXM | Binary field fails to bind `DataHandler` | Check XJC/runtime/beans and bindings |
| XSD validation | Missing `content`, wrong QName or metadata | Contract-defined SOAP request fault |
| Business validation | Quota exceeded, checksum mismatch, banned file type | Published business Fault with error code |
| Security | Bad signature/WS-Security, expired certificate | Security Fault or transport rejection per policy |
| Storage | Disk full, object store timeout | Safe server fault; clean up staging |

### 16.1. Illustrative Typed Business Fault (Fragment)

When the contract **already declares** a corresponding global Fault Detail element in XSD and `wsdl:fault`:

```xml
<doc:UploadDocumentFault
    xmlns:doc="https://example.org/documents/v1">
  <doc:code>SIZE_LIMIT_EXCEEDED</doc:code>
  <doc:message>Document exceeds allowed size</doc:message>
</doc:UploadDocumentFault>
```

This is only an **XML fragment**: the sample XSD in section 4 does not declare `UploadDocumentFault`. Production usage requires designing and approving the fault schema, WSDL fault binding, exception resolver, and client interoperability. Never inject ad-hoc Fault Details into live contracts.

### 16.2. How to Report Invalid Files

- Size/quota exceeded: published request/business error without letting the server OOM.
- Unresolved MIME part: malformed wire/attachment error—never silently treat as an empty valid file.
- Checksum mismatch: matching business/validation code and staging cleanup.
- Dangerous file content: reject per security policy while minimizing information disclosure.
- Storage timeout: server/receiver error; do not blame the client's file if storage failed.
- Partner SOAP Fault: client distinguishes it from local parsing or HTTP exceptions.

SOAP 1.1 and 1.2 have different Fault structures. Resolvers/frameworks must emit the matching version. Never hand-build Fault XML via string concatenation when Spring-WS APIs exist.

### 16.3. Idempotency When Uploads Time Out

A client may finish sending an attachment, the server commits the file, and the HTTP response drops. Blind retries risk duplicate documents or double charges.

You need:

1. A `clientRequestId` unique within the defined tenant/operation scope.
2. Atomic persistence of request status and resulting artifact (or compensating workflows).
3. Retries keeping the exact same request identifier, file hash, and metadata.
4. On duplicate ID with a different hash, return a contract conflict rather than silently overwriting.
5. A status-lookup endpoint or business workflow when outcomes are uncertain.

MTOM only optimizes binary transport; it **does not make SOAP POST idempotent**.

## 17. In-Memory JAXB/OXM Testing

### 17.1. When Are Unit Tests Useful?

A unit test calling `Jaxb2Marshaller.marshal(...)` to a `StreamResult` verifies XML element names, JAXB roots, namespaces, and logical Base64 mapping. However, it **does not test the HTTP MIME package** and does not prove MTOM on the wire.

Illustrative JUnit 5 skeleton:

```java
@Test
void jaxbCanMarshalBinaryLogicalValue() throws Exception {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setClassesToBeBound(UploadDocumentRequest.class);
    marshaller.setMtomEnabled(true);
    marshaller.afterPropertiesSet();

    UploadDocumentRequest request = makeSmallRequest();

    StringWriter writer = new StringWriter();
    marshaller.marshal(request, new StreamResult(writer));

    String xml = writer.toString();
    assertTrue(xml.contains("UploadDocumentRequest"));

    // Cannot yet confirm HTTP multipart/XOP occurred.
}
```

Add imports for `StringWriter`, `StreamResult`, JUnit assertions, and the `makeSmallRequest()` helper. This is a **unit test skeleton**; adapt if your JAXB classes require `ObjectFactory`/`JAXBElement`. Here, marshalling to a `StringWriter` has no MIME container, so inline Base64 output is expected.

### 17.2. Round-Trip Tests Are Not Interoperability

If a JAXB provider marshals and unmarshals its own output, you only know **both directions of the same implementation** agree. Testing with an independent SOAP toolkit is required to verify wire MTOM/XOP, MIME Content-IDs, and XSD/WSDL metadata externally.

### 17.3. Testing Nil/Empty Edge Cases

- `content` omitted when XSD requires it → schema error.
- `content` present with 0 bytes → `xs:base64Binary` permits empty values; business rules must decide acceptance.
- `content xsi:nil="true"` when XSD is not `nillable` → schema error.
- MIME `xop:Include` pointing to missing Content-ID → reconstruction error.
- File content larger than quota → rejected before commit.
- `declaredBytes` differs from actual bytes → business validation failure.

## 18. Testing MTOM Over Real HTTP to Prove Wire Optimization

`MockWebServiceServer` (client-side) and `MockWebServiceClient` (server-side) help test SOAP payloads, JAXB, routing, and responses/faults. However, mocks do not always exercise full HTTP transport and MIME serialization.

To prove `multipart/related`, use a **real HTTP stub/embedded server** capturing raw request bytes or a MIME-aware SOAP toolkit that inspects attachments.

### 18.1. Building a Wire-Level MTOM Test

1. Prepare a multi-MiB binary fixture with random bytes or known magic bytes; never use real customer data.
2. Compute the fixture's SHA-256 hash.
3. Wrap a repeatable `DataSource` in a `DataHandler`.
4. Send the request via a **real `WebServiceTemplate`** configured with `Jaxb2Marshaller#setMtomEnabled(true)` and an HTTP message sender.
5. Have the HTTP stub capture the request and parse `multipart/related` with a compliant MIME library—never split strings manually.
6. Verify the `application/xop+xml` root part and SOAP Body QName.
7. Locate `xop:Include href="cid:..."` and confirm a binary part with the matching Content-ID exists.
8. Read the binary part and compare **byte-for-byte / SHA-256** with the fixture.
9. Return a valid SOAP response and verify client deserialization.
10. Test inline Base64 fallback when unoptimized or when a partner supports inline only, if permitted by contract.

**Never** treat HTTP request success alone as proof of MTOM: if JAXB inlined all Base64, the server can still succeed with zero MIME attachments.

### 18.2. Assertions to Include

| Assertion | What it proves |
|---|---|
| HTTP `Content-Type` is `multipart/related` | Request uses MIME packaging |
| Root MIME part is `application/xop+xml` | Envelope uses XOP |
| Body contains `xop:Include` in right namespace | Binary element is referenced |
| `href="cid:..."` matches part `Content-ID` | Attachment reference resolves cleanly |
| Binary part checksum matches fixture | No lost or corrupted bytes |
| SOAP Body root QName matches XSD | Request contract holds |
| `SOAPAction` or SOAP 1.2 action matches | Operation binding is accurate |
| Response/JAXB unmarshalling succeeds | Client receives expected result |
| SOAP Faults handled cleanly | Business rejections aren't confused with MIME parse errors |
| No unrestricted raw content logging | Sensitive documents aren't leaked |

### 18.3. Server-Side Test Suite

For the server:

1. Send a valid HTTP `multipart/related` MTOM request from a real client.
2. Verify the server receives `DataHandler` or exact logical bytes.
3. Verify the domain reader counts bytes, checks the checksum, and stages the file.
4. Test a wrong Content-ID: server must reject rather than treating it as an empty file.
5. Test a wrong checksum: clean up staging and return a contract business fault.
6. Test an oversized file: request rejected before full persistence.
7. Test invalid WS-Security: domain service must not execute.
8. Test sending the same request ID twice: idempotency returns consistent results.
9. Run concurrent large uploads to measure heap, temp storage, and worker threads.
10. Verify SOAP Faults expose no stack traces, raw binaries, or storage paths.

### 18.4. Interoperability Testing

Test with at least one different-stack consumer/provider, such as .NET WCF or Apache CXF, if your integration landscape includes them. Verify SOAP versions, MTOM policies, XML MIME types, WSDL/XSD imports, MIME Content-IDs, chunking/proxies, and WS-Security signatures. One stack may support inline Base64 yet **lack** MTOM support; catch this before release.

## 19. Performance: Is MTOM Worth Enabling for Every File?

### 19.1. Network Cost

Base64 inflates wire bytes over raw binary; MTOM eliminates that overhead for large payloads, while multipart headers, boundaries, and attachment handling carry fixed overhead. For a few bytes or a few hundred bytes, a MIME package can be larger than inline Base64.

### 19.2. CPU and Memory Cost

MTOM can cut Base64 encoding/decoding CPU, yet **does not automatically eliminate all copies**. Measure:

- Average and p95 wire bytes by attachment size.
- Encode/decode and SOAP marshalling CPU.
- Heap allocation/GC and peak heap during concurrent uploads.
- Temp file count and disk occupancy.
- End-to-end SOAP upload request→response latency.
- HTTP connection reuse, request queues, and network timeouts.
- Rate of MIME parsing errors / unresolved XOP references.
- SOAP signature verification time when protecting attachments.

### 19.3. Gateway Buffering Constraints

Gateways, proxies, and WAFs may buffer entire HTTP bodies before forwarding to the SOAP server or enforce body-size caps differing from your app. When rolling out MTOM, verify:

- Does the proxy allow `multipart/related`?
- Does it rewrite/normalize `Content-Type`, `Content-ID`, or transfer encodings?
- Are request/response body-size limits and timeouts adequate for large files?
- Is virus scanning offloaded at the gateway, and how are results passed to the app?
- What bandwidth, disk spool, and connection-pool limits apply at every hop?

Code-complete SOAP services can still fail before reaching the endpoint if a gateway blocks `multipart/related` or oversized bodies.

## 20. Common Failure Reference Table

| Symptom | Likely root cause | How to investigate |
|---|---|---|
| `mtomEnabled` on, Body still Base64 | No MIME container; field/provider skipped optimization; tiny payload | Inspect `WebServiceTemplate` wiring, message factory, wire bytes |
| `Content-Type=text/xml` instead of multipart | Sender/message factory didn't emit MIME or header overwritten | Capture raw HTTP and sender configuration |
| `xop:Include` present, file unreadable | MIME Content-ID/`href` mismatch | Check boundary, CID, MIME parts |
| Server `DataHandler=null` | Wrong JAXB binding, missing schema field, unsupported resolver | Verify XSD root QName, generated classes, adapter |
| `ClassCastException` between Activation types | Mixing `javax.activation` and `jakarta.activation` | Align Spring/JAXB/XJC versions |
| JAXB `NoSuchMethodException` / binding error | XJC-generated types mismatch runtime | Check `JAXBContext`, `ObjectFactory`, module dependencies |
| Large file causes OOM | `byte[]` or SOAP stack buffers whole payload | Profile heap, cap inputs, use streaming/staging |
| Empty file after upload | Source closed/deleted or stream pre-consumed | Keep repeatable datasource alive until send completes |
| SOAP Fault validating MTOM | Validator ran on raw XOP root instead of logical XML | Test MIME-aware schema validation |
| XPath on SOAP Body yields empty text | Raw XML holds XOP Include; bytes are in MIME part | Use attachment-aware marshalling |
| Server rejects MIME type | Spoofed MIME metadata or disallowed format | Check file signature, mapping, allowlist |
| SOAP Fault misread as transport timeout | Client conflates HTTP/SOAP/MTOM errors | Separate exception taxonomy |
| HTTPS/mTLS handshake fails | CA/client cert/hostname/TLS mismatch | Check truststore, cert rotation, TLS tests |
| WS-Security signature fails with MTOM | Attachment unsigned or transform mismatch | Verify security policy and attachment profile |
| Non-Java client cannot read message | Lacks MTOM/SwA support or SOAP version mismatch | Interop tests with real WSDL/XSD |
| File overwritten or path traversal | Client `fileName` used as storage path | Server-generated storage keys and path validation |
| Duplicate uploads after retries | Missing idempotency | Unique request ID, status lookup |
| MIME parsing consumes high disk | Gateway/SAAJ spooling temp files | Limits, cleanup, and capacity metrics |

### Systematic Investigation Steps

1. Determine whether the wire request used **inline Base64 or MTOM multipart**.
2. Inspect SOAP version, `Content-Type`, XOP namespace, CID, and MIME parts.
3. Check XSD/QName, JAXB-generated field type, and wired marshaller bean.
4. Check runtime `javax`/`jakarta` alignment.
5. Confirm SOAP client/server message factories are genuinely MIME-aware.
6. Diagnose file byte/checksum failures before business processing.
7. Review temp storage, heap, memory copies, body-size limits, and timeouts.
8. Verify WS-Security/authorization separately—never substitute JAXB validation.
9. Add HTTP/interop regression tests for the reproduced issue.

## 21. Integrated Practice Exercise

Build a contract-first `UploadDocument` service:

1. Create the XSD from section 4 with `xs:base64Binary` and `xmime:expectedContentTypes`.
2. Author or use an approved WSDL 1.1 declaring request/response and SOAP binding.
3. Generate JAXB classes with XJC; check `byte[]` vs. `DataHandler` and root object creation.
4. Configure `Jaxb2Marshaller#setMtomEnabled(true)`.
5. Wire `SaajSoapMessageFactory` and `WebServiceTemplate` with matching marshaller/unmarshaller.
6. Create a safe PDF test fixture and `DataHandler` backed by a file datasource.
7. Send a SOAP request via the JAXB client; capture raw HTTP and verify `multipart/related`.
8. Verify `xop:Include href` matches the attachment `Content-ID`.
9. Compare the MIME binary part's SHA-256 against the source file.
10. Implement a server receiving logical bytes through a compatible JAXB/MTOM path.
11. Stream-read with a max byte cap, compute checksum, and write to staging.
12. Test oversized files, checksum mismatches, spoofed file types, empty files, and missing content.
13. Test mismatched `cid:` or missing MIME parts; never allow the server to treat them as empty files.
14. Test timeouts and retries with `clientRequestId`.
15. Test an inline Base64 request if permitted by the partner, ensuring business rules match MTOM.
16. Enable WS-Security per an agreed profile; test tampering one attachment byte after signing.
17. Test SOAP Faults and HTTP transport errors as distinct categories.
18. Invoke from another tech stack's client and commit fixtures/contract regression tests to CI.
19. Load-test concurrent large uploads while monitoring heap/temp storage, backpressure, and throughput.

### Self-Check Questions

1. Why is `xs:base64Binary` still used when MTOM is enabled?
2. Is `xop:Include` a business XML element or a wire optimization representation?
3. Is MTOM identical to SwA/swaRef?
4. How does `DataHandler` differ from `byte[]` in its data-reading model?
5. Does `@XmlMimeType` enable HTTP multipart on its own?
6. Why does setting `setMtomEnabled(true)` on an unused bean have no effect?
7. Why can a unit test marshalling into `StringWriter` still emit inline Base64?
8. Can you conclude MTOM is working purely from a JAXB round-trip test?
9. Why must `Content-ID` match `cid:` in `xop:Include`?
10. Does using `DataHandler` guarantee zero file buffering inside SAAJ or JAXB?
11. Can XSD catch malware inside a PDF or a mismatched checksum?
12. Why must HTTP body limits be enforced at the gateway before JAXB unmarshalling?
13. Does WS-Security signing the SOAP Body always protect MIME attachment bytes?
14. Does a response timeout after upload prove the server didn't save the file?
15. Which test proves XOP MIME is on the wire and real bytes arrived intact?

## 22. Definition of Done

An MTOM/Spring-WS integration should only be marked ready when:

- [ ] XSD/WSDL declares `xs:base64Binary` and partner-aligned MTOM/attachment policies.
- [ ] Generated JAXB models are inspected; `byte[]` vs. `DataHandler` is chosen deliberately.
- [ ] `Jaxb2Marshaller#setMtomEnabled(true)` is enabled **on the exact instance used by `WebServiceTemplate`**.
- [ ] SOAP message factory and HTTP sender support MIME without breaking `Content-Type`, CIDs, or `SOAPAction`.
- [ ] Server endpoint/unmarshalling path is verified to support attachment-aware processing.
- [ ] Wire-level MTOM tests prove `multipart/related`, `application/xop+xml`, `xop:Include`, and matching binary parts.
- [ ] JAXB unit/round-trip tests are never cited as proof of HTTP MTOM.
- [ ] Large files are never buffered unboundedly; body/attachment count/size caps, temp cleanup, and backpressure are enforced.
- [ ] Streams/sources survive until send completion with explicit ownership/closing rules.
- [ ] Server counts actual bytes, computes SHA-256, and verifies real file types—never trusting client-declared metadata.
- [ ] Antivirus/content policies, authorization, quotas, and storage isolation are active as required.
- [ ] WS-Security attachment integrity and TLS/mTLS are tested per contract.
- [ ] SOAP Faults, MIME parsing errors, JAXB binding errors, and transport timeouts are categorized separately.
- [ ] Upload operations support idempotency and retry policies without creating duplicates on dropped responses.
- [ ] Inline Base64 compatibility is tested if the partner accepts both modes.
- [ ] SOAP 1.1/1.2 and cross-stack client interoperability are tested where supported.
- [ ] Memory, temp disk, latency, MIME errors, and upload rates are observed under concurrent load.

**Remember:** `mtomEnabled=true` enables binary optimization inside a **MIME-backed JAXB/OXM pipeline**, but does not alter XSDs, guarantee every field becomes an attachment, prove end-to-end streaming, or provide WS-Security. For reliable SOAP integrations, **verify both the logical XML contract and MIME bytes on the wire**, and protect real files with resource limits, checksums, authorization, signatures, and interoperability testing.

## 23. References

- [Spring Framework — Jaxb2Marshaller API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html): `setMtomEnabled`, JAXB context, marshalling, and MIME support.
- [Spring Framework — MimeMarshaller](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/oxm/mime/MimeMarshaller.html): MIME attachment marshalling model.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): SOAP client/server, attachments, MTOM, endpoints, and SOAP Faults.
- [Spring Web Services — WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/client/core/WebServiceTemplate.html): marshalling, message senders, and SOAP client operations.
- [Spring Web Services — SaajSoapMessageFactory API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/saaj/SaajSoapMessageFactory.html): SOAP message factory and SOAP versions.
- [W3C — SOAP Message Transmission Optimization Mechanism](https://www.w3.org/TR/soap12-mtom/): SOAP MTOM optimization model.
- [W3C — XML-binary Optimized Packaging](https://www.w3.org/TR/xop10/): XOP packages and `xop:Include`.
- [W3C — Describing Media Content of Binary Data in XML](https://www.w3.org/TR/xml-media-types/): `xmime:expectedContentTypes` and media type metadata.
- [W3C — XML Schema Part 2: Datatypes](https://www.w3.org/TR/xmlschema-2/): `xs:base64Binary` and validation.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html): SOAP operations, message parts, and bindings.
- [Jakarta Activation Specification](https://jakarta.ee/specifications/activation/): `DataHandler` and `DataSource`.
- [Jakarta XML Binding Specification](https://jakarta.ee/specifications/xml-binding/): `@XmlMimeType`, JAXB data binding, and attachments.
- [OASIS — WS-Security SOAP Message Security](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): signing and authenticating SOAP messages.
- [OASIS — WS-Security SOAP Message with Attachments (SwA) Profile](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SwAProfile-v1.1.1-os.html): protecting attachments in SOAP messages.
- [OWASP — Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html): input limits, XML/SOAP security, and safe file handling.
