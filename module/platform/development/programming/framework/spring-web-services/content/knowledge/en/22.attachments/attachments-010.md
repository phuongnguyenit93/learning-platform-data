# Verifying MTOM Compatibility Between Server and Client

**MTOM (Message Transmission Optimization Mechanism)** enables SOAP services to transmit binary data such as PDFs, images, or attached records without encoding all bytes as Base64 strings inside XML. Yet merely flipping `mtomEnabled=true` on the client **does not prove** the server can read the file, that other clients understand responses, or that binary data is protected per security policies.

Typical scenario: an `UploadDocument` service uses contract-first SOAP. A Java client sends a 15 MiB PDF, the Spring Web Services (Spring-WS) server receives the XML request cleanly, yet the file arrives empty or fails with a missing `cid`. In the reverse direction, the server returns a document via MTOM while a .NET client reads only the SOAP XML without reconstructing the attachment. These scenarios must be verified against **the XSD/WSDL contract, JAXB/SOAP configuration, MIME messages on the wire, and end-to-end data integrity**, never solely via Java method unit tests.

This lesson belongs to the **Attachments** chapter of the **SPRING_WEB_SERVICES** module: **contract-first** SOAP development with XSD/WSDL, JAXB/OXM, endpoints and SOAP clients, plus SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing for resilient enterprise integrations. Its goal is establishing **criteria and procedures for bidirectional MTOM verification**, isolating contract, marshalling, MIME packaging, transport, and security errors.

## 1. What Does "MTOM Compatibility" Mean?

An MTOM integration passes when **both sender and receiver** agree on at least five dimensions:

| Dimension | What must match | How to verify |
| --- | --- | --- |
| **Contract** | Global elements, QNames, `xs:base64Binary`, content types, SOAP bindings | XSD/WSDL, JAXB types, schema validation |
| **SOAP representation** | SOAP 1.1 vs. 1.2; XOP/MTOM support | Envelope namespace, root MIME part, `Content-Type` |
| **MIME packaging** | `multipart/related`, boundary, `Content-ID`, `xop:Include href` | Capture test HTTP traffic and parse MIME |
| **Data integrity** | Received bytes **equal** original bytes with zero drops/duplicates/corruption | Byte count, SHA-256, reconstructed file content |
| **Operations/security** | Size caps, stream lifetimes, TLS/mTLS, WS-Security, error handling | Negative tests, load tests, policy tests |

For file-returning operations, verify **server → client**; for file-receiving operations, verify **client → server**; for bidirectional services, test **both directions**. A test asserting only `UploadDocumentResponse.status=OK` is insufficient: the server could persist corrupted bytes and still report success.

### Minimum Acceptance Criteria

A successful exchange must satisfy:

1. The receiver routes to the SOAP endpoint and accepts the payload root QName per XSD.
2. If the contract **mandates MTOM**, the HTTP message actually uses the agreed XOP/MIME format, not inline Base64.
3. Every `xop:Include href="cid:..."` resolves to **the exact MIME part**, with no missing or ambiguous CIDs.
4. The reconstructed XML Infoset represents the exact `xs:base64Binary` value without altering binary bytes.
5. The received file matches the source file's **exact byte length and SHA-256**.
6. SOAP Faults, TLS/mTLS, signature verification, and resource limits operate properly even on malformed or abusive requests.

Never equate "attachment count equals 1" with "right file": a message can have one MIME part with the wrong `Content-ID`, wrong bytes, or unreferenced by the SOAP Body.

## 2. How Do MTOM, XOP, Inline Base64, and SOAP with Attachments Differ?

When XSD defines:

~~~xml
<xs:element name="content" type="xs:base64Binary"/>
~~~

the logical value of `content` is **a byte sequence**. Standard XML represents it in Base64:

~~~xml
<doc:content xmlns:doc="urn:example:documents:v1">
    JVBERi0xLjQKLi4u
</doc:content>
~~~

Base64 inflates the data segment by roughly **4/3** over raw bytes before XML framing; this is simple yet costly in bandwidth and memory for large files.

With **MTOM**, the SOAP implementation can move bytes into a **binary MIME part** and place an `xop:Include` reference inside the SOAP XML:

~~~xml
<doc:content xmlns:doc="urn:example:documents:v1"
             xmlns:xop="http://www.w3.org/2004/08/xop/include">
    <xop:Include href="cid:file-01@example.org"/>
</doc:content>
~~~

The receiver locates the MIME part with `Content-ID: <file-01@example.org>`, reads its bytes, and reconstructs the logical XML Infoset equivalent to `xs:base64Binary`. **`xop:Include` is an XOP transport packaging detail**, not an arbitrary business element to add to application XSDs.

| Mechanism | Representation | When used | Key note |
| --- | --- | --- | --- |
| **Inline Base64** | Base64 text inside XML | Small payloads; partners lack MTOM | No external MIME parts |
| **MTOM + XOP** | `xop:Include` referencing MIME part when optimized | `xs:base64Binary` data supported by both sides | Preserves XML Infoset semantics; may fall back to inline |
| **SOAP with Attachments (SwA)** | SOAP root MIME part plus attachment parts | Contracts/partners using SwA | Not synonymous with XOP; Body links follow other conventions |
| **`swaRef`** | Reference value to MIME attachment per WS-I profile | Contracts declaring `swaRef` type | Do not equate with MTOM optimization for `base64Binary` |
| **HTTP `multipart/form-data`** | Web form multipart upload | REST/web uploads | **Not** an MTOM SOAP binding |

### MTOM Does Not Always Emit a MIME Part

Calling `Jaxb2Marshaller.setMtomEnabled(true)` allows JAXB to use XOP/MTOM, yet **does not guarantee every binary field of every size gets externalized**. Implementations may keep small bytes inline or skip optimization when attachment context is absent. To confirm **wire optimization occurred**, tests must observe `multipart/related`, `application/xop+xml`, and valid CID references.

### XML Infoset and the Optimization Effect

~~~mermaid
flowchart LR
    A["Java DataHandler / byte[]"] --> B["JAXB XML Infoset<br/>base64Binary"]
    B --> C{"MTOM/XOP applied?"}
    C -->|No| I["SOAP XML<br/>Inline Base64"]
    C -->|Yes| X["MIME multipart/related<br/>SOAP root + binary part"]
    X --> D["Receiver reconstructs Infoset"]
    I --> D
    D --> E["JAXB / application<br/>original bytes"]
~~~

The MTOM/XOP standard requires **preserving logical content** across packaging and unpackaging. Inspecting the raw XML string of an XOP package as if it were standalone business XML causes confusion; inspect **the MIME package plus the reconstructed SOAP envelope**.

## 3. What Does an MTOM Package Look Like on the Wire?

Illustrative **SOAP 1.2** example sending `UploadDocumentRequest` over HTTP (`boundary` and `Content-ID` values are illustrative):

~~~http
POST /soap/documents HTTP/1.1
Host: api.example.org
Content-Type: multipart/related; boundary="batch_42"; type="application/xop+xml"; start="<root-42@example.org>"; start-info="application/soap+xml"
MIME-Version: 1.0

--batch_42
Content-Type: application/xop+xml; charset=UTF-8; type="application/soap+xml"
Content-Transfer-Encoding: 8bit
Content-ID: <root-42@example.org>

<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:doc="urn:example:documents:v1"
              xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <env:Body>
    <doc:UploadDocumentRequest>
      <doc:documentId>DOC-123</doc:documentId>
      <doc:filename>contract.pdf</doc:filename>
      <doc:content>
        <xop:Include href="cid:file-42@example.org"/>
      </doc:content>
    </doc:UploadDocumentRequest>
  </env:Body>
</env:Envelope>

--batch_42
Content-Type: application/pdf
Content-Transfer-Encoding: binary
Content-ID: <file-42@example.org>

[ACTUAL PDF BINARY: not this literal character string]
--batch_42--
~~~

**This is a human-readable MIME sketch, not a byte-for-byte valid fixture**: real packages require compliant CRLFs, MIME boundaries, and intact binary bytes. Never paste literal `[ACTUAL PDF...]` into a test file and claim data verification.

### Fields to Observe

| Field | Value / Purpose |
| --- | --- |
| Outer `Content-Type` | `multipart/related`, `type="application/xop+xml"`, `boundary` |
| `start` | Content-ID of the **root SOAP part** when parameter is present |
| `start-info` | SOAP binding info; for W3C SOAP 1.2 MTOM it is `application/soap+xml` |
| Root MIME part | `Content-Type: application/xop+xml` with `type` parameter matching SOAP media type |
| SOAP Envelope | SOAP 1.1 or 1.2 namespace matching binding |
| `xop:Include href` | `cid:...` pointing to the matching MIME part |
| Binary MIME part | `Content-ID`, `Content-Type`, and raw binary bytes |
| Closing boundary | Properly terminated package syntax |

A MIME parser must validate boundaries, `Content-ID`s, `Content-Type`s, and resolve references. Slicing substrings between hyphens with regex is unsafe: binary files can contain arbitrary bytes, not plain text.

### SOAP 1.1 and SOAP 1.2

The W3C MTOM Recommendation specifies SOAP 1.2 mechanics; SOAP 1.1 implementations use compatible MTOM profiles/bindings per bilateral policy. When testing:

- **SOAP 1.1:** Envelope namespace `http://schemas.xmlsoap.org/soap/envelope/`, root SOAP media type typically `text/xml`, plus `SOAPAction` transport headers.
- **SOAP 1.2:** Envelope namespace `http://www.w3.org/2003/05/soap-envelope`, SOAP media type `application/soap+xml`, with binding/media-type actions.
- **XOP:** namespace `http://www.w3.org/2004/08/xop/include` regardless of prefix.

Never change only `start-info` while leaving the Envelope in the wrong SOAP version. A SOAP 1.1 client calling a SOAP 1.2 server triggers `VersionMismatch` even when both support MTOM.

## 4. XSD Contract: Binary Belongs to the Body, Not Arbitrary MIME

A contract-first design declares **binary values inside XSD**. Minimal schema example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:doc="urn:example:documents:v1"
           targetNamespace="urn:example:documents:v1"
           elementFormDefault="qualified">

  <xs:element name="UploadDocumentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="documentId" type="xs:string"/>
        <xs:element name="filename" type="xs:string"/>
        <xs:element name="content" type="xs:base64Binary"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="UploadDocumentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="documentId" type="xs:string"/>
        <xs:element name="sha256" type="xs:string"/>
        <xs:element name="acceptedBytes" type="xs:long"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

With `xs:base64Binary`, **the XSD value remains bytes** even when the SOAP stack transmits via XOP. The XSD must not declare `xop:Include` as a child of `content`. If partners expect `application/pdf`, publish that content type in the contract/policy. One option is the XML MIME annotation supported by JAXB standards:

~~~xml
<!-- Excerpt: requires xmlns:xmime and a valid local schema import/catalog. -->
<xs:element name="content" type="xs:base64Binary"
            xmime:expectedContentTypes="application/pdf"/>
~~~

In annotated schemas, the `xmime` namespace is `http://www.w3.org/2005/05/xmlmime`. If your XSD compiler needs imports, package **trusted local schemas/catalogs** rather than fetching external URLs at SOAP runtime. Different toolchains map this annotation differently—**inspect actual generated Java classes after codegen**.

### What Must Sender and Receiver Agree On?

| Contract item | Example | Verification |
| --- | --- | --- |
| Root request QName | `{urn:example:documents:v1}UploadDocumentRequest` | Spring-WS `@PayloadRoot` and client JAXB |
| Binary element QName | `{urn:example:documents:v1}content` | Matching namespace/local name |
| XSD type | `xs:base64Binary` | Value has byte-array semantics |
| Optional/null | `minOccurs` and `nillable` aligned | Absent, empty, and nil differ |
| Media type | `application/pdf` if published | MIME part and actual payload align |
| Response contract | `UploadDocumentResponse` with checksum/byte count | Client cross-checks results |
| WS-Policy | Optional MTOM assertion | Clearly state required vs. optional |

**Never treat `filename="contract.pdf"` as proof the payload is a PDF.** Both filenames and MIME `Content-Type`s are spoofable metadata. The server must inspect content per policy, enforce size limits, and scan files when required.

## 5. WS-Policy: Is MTOM Required or Optional?

Two systems claiming "MTOM support" may not agree on policy:

- **Optional:** server accepts both inline Base64 and optimized MIME packages.
- **Required:** client must send XOP/MTOM, and responses are optimized per policy.
- **Conditional:** only specific operations, ports, bindings, or payload sizes engage MTOM.

A WS-Policy assertion per MTOM Serialization Policy:

~~~xml
<wsoma:MTOM
    xmlns:wsoma="http://www.w3.org/2007/08/soap12-mtom-policy"/>
~~~

This is an **abbreviated assertion**, not a complete WSDL/WS-Policy document. With `wsp:Optional="true"`, clients must understand standard policy alternatives and inspect the chosen binding/port. Do not see the word `MTOM` in a WSDL and assume every request/response must carry attachments; equally, **an XSD `base64Binary` element alone does not mandate optimization**.

Per policy, a client may send an MTOM MIME request to signal capability for optimized responses; verify exact partner policies and behavior per port and SOAP version.

## 6. JAXB/OXM: `DataHandler`, `byte[]`, and `@XmlMimeType`

In Java, JAXB maps binary fields to `byte[]`, `DataHandler`, or other types depending on bindings and media hints. For large files, `DataHandler` is helpful because it supports stream access, though **it does not automatically guarantee end-to-end streaming**: SAAJ, JAXB providers, HTTP senders, or logging can still buffer data in RAM.

Illustrative Java class matching the conceptual JAXB mapping of `UploadDocumentRequest`:

~~~java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;
import jakarta.xml.bind.annotation.XmlRootElement;

@XmlRootElement(
    name = "UploadDocumentRequest",
    namespace = "urn:example:documents:v1")
@XmlAccessorType(XmlAccessType.FIELD)
public class UploadDocumentRequest {
    private static final String NS = "urn:example:documents:v1";

    @XmlElement(namespace = NS, required = true)
    private String documentId;

    @XmlElement(namespace = NS, required = true)
    private String filename;

    @XmlElement(namespace = NS, required = true)
    @XmlMimeType("application/pdf")
    private DataHandler content;

    public String getDocumentId() { return documentId; }
    public void setDocumentId(String v) { documentId = v; }
    public String getFilename() { return filename; }
    public void setFilename(String v) { filename = v; }
    public DataHandler getContent() { return content; }
    public void setContent(DataHandler v) { content = v; }
}
~~~

This class **illustrates binding structure**, not a promise that every XJC version emits this exact class. In contract-first projects, prefer **XSD-generated classes**, inspect `ObjectFactory`/`@XmlRootElement`/`@XmlMimeType`, and configure binding files for codegen if needed. **Never hand-edit generated classes** only to have the next build overwrite them.

### `DataHandler` Does Not Replace Validation

`DataHandler` wraps a data source and MIME type; when created from a file:

~~~java
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;
import java.io.File;

File pdf = new File("/secure-test-fixtures/contract.pdf");
DataHandler binary = new DataHandler(new FileDataSource(pdf));

UploadDocumentRequest request = new UploadDocumentRequest();
request.setDocumentId("DOC-123");
request.setFilename("contract.pdf");
request.setContent(binary);
~~~

The path above is a **symbolic fixture**, not an existing workspace file. In real deployments, file sources must be application-controlled—never use raw paths from SOAP requests without canonicalization and checks. `DataHandler` may read data **during marshalling**, so never close, delete, or alter the source file before sending finishes.

### `javax` or `jakarta`?

On modern Jakarta Spring-WS / Spring Framework 6, use `jakarta.xml.bind.*` and `jakarta.activation.DataHandler`. Legacy Spring-WS / Java EE code uses `javax.xml.bind.*` and `javax.activation.*`. **Never mix JAXB runtimes and generated annotations across generations**; type mismatches fail even before MTOM serialization runs.

## 7. Spring-WS Client Configuration

A SOAP client using `WebServiceTemplate` coordinates three distinct components:

~~~mermaid
flowchart LR
    A["UploadDocumentRequest<br/>DataHandler"] --> B["Jaxb2Marshaller<br/>setMtomEnabled(true)"]
    B --> C["SaajSoapMessageFactory<br/>SOAP 1.1/1.2"]
    C --> D["WebServiceTemplate"]
    D --> E["HTTP MessageSender<br/>HTTPS, timeouts, mTLS"]
    E --> F["Spring-WS server"]
~~~

Illustrative **SOAP 1.2** setup with a sample JAXB package:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class DocumentsSoapClientConfig {

    @Bean
    public Jaxb2Marshaller documentsMtomOxm() {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        oxm.setContextPath("org.example.documents.v1");
        oxm.setMtomEnabled(true);
        return oxm;
    }

    @Bean
    public SaajSoapMessageFactory documentsSoapFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_12);
        return factory;
    }

    @Bean
    public WebServiceTemplate documentsTemplate(
            SaajSoapMessageFactory documentsSoapFactory,
            Jaxb2Marshaller documentsMtomOxm) {

        WebServiceTemplate template =
                new WebServiceTemplate(documentsSoapFactory);
        template.setMarshaller(documentsMtomOxm);
        template.setUnmarshaller(documentsMtomOxm);
        template.setMessageSender(new HttpUrlConnectionMessageSender());
        template.setDefaultUri("https://partner.example.org/soap/documents");
        return template;
    }
}
~~~

**Prerequisites:** the JAXB context path matches the generated package, compatible SAAJ/Jakarta Activation runtimes are present, and the SOAP endpoint supports SOAP 1.2. `HttpUrlConnectionMessageSender` illustrates a basic sender; production requires configured TLS trust, mTLS if needed, timeouts, connection management, and proxies. Never hardcode credentials, keys, or real files in source.

### 7.1. Sending the Request

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;

public class DocumentsClient {
    private final WebServiceTemplate template;

    public DocumentsClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object upload(UploadDocumentRequest request) {
        return template.marshalSendAndReceive(request);
    }
}
~~~

If the JAXB-generated model uses `JAXBElement<T>` without `@XmlRootElement`, pass the root element from `ObjectFactory`. Responses may unmarshal to the direct class or `JAXBElement<?>`; inspect the runtime type before casting. Add `SOAPAction` or WS-Addressing headers if required by the WSDL—they **do not replace** MTOM configuration.

**Enabling MTOM on the client does not ensure the server uses it:** inspect the actual HTTP request. If the client sends inline Base64 only, inspect JAXB bindings, MTOM context, and payload size—never randomly edit XSDs to inject `xop:Include`.

## 8. Spring-WS Server Configuration

The server must align **SOAP message factory**, **endpoint/JAXB bindings**, **XSD schema**, **transport**, and **security policy**. Modern setup:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@EnableWs
@Configuration
public class DocumentsServerConfig {

    @Bean
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_12);
        return factory;
    }

    @Bean
    public Jaxb2Marshaller documentMarshaller() {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        oxm.setContextPath("org.example.documents.v1");
        oxm.setMtomEnabled(true);
        return oxm;
    }
}
~~~

**Critical configuration warning:** declaring a `Jaxb2Marshaller` bean on the server **does not guarantee** every `@Endpoint` method uses that bean. Spring-WS has default JAXB **argument resolvers / return value handlers** alongside `MarshallingPayloadMethodProcessor`; if the endpoint adapter picks another default JAXB processor, `mtomEnabled=true` on your custom bean may never engage during marshalling/unmarshalling.

In an `@EnableWs` app, register a `MarshallingPayloadMethodProcessor` backed by your OXM bean via `WsConfigurer`:

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.endpoint.adapter.method.MarshallingPayloadMethodProcessor;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class DocumentEndpointOxmConfig implements WsConfigurer {
    private final MarshallingPayloadMethodProcessor processor;

    public DocumentEndpointOxmConfig(Jaxb2Marshaller documentMarshaller) {
        processor = new MarshallingPayloadMethodProcessor(documentMarshaller);
    }

    @Override
    public void addArgumentResolvers(List<MethodArgumentResolver> resolvers) {
        resolvers.add(processor);
    }

    @Override
    public void addReturnValueHandlers(
            List<MethodReturnValueHandler> handlers) {
        handlers.add(processor);
    }
}
~~~

This is an **illustrative integration config**, not a guarantee that the custom processor runs ahead of all **built-in JAXB resolvers**: resolver/handler ordering in `DefaultMethodEndpointAdapter` must be **verified at runtime** and customized via Spring-WS configuration if necessary. This is a vital compatibility check: **does the server genuinely emit MIME/XOP responses and unmarshal XOP requests using the MTOM-enabled OXM?**

### 8.1. Endpoint Receiving Binary Content

~~~java
import java.io.InputStream;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class DocumentEndpoint {
    private static final String NS = "urn:example:documents:v1";
    private final DocumentStorageService storage;

    public DocumentEndpoint(DocumentStorageService storage) {
        this.storage = storage;
    }

    @PayloadRoot(namespace = NS, localPart = "UploadDocumentRequest")
    @ResponsePayload
    public UploadDocumentResponse upload(
            @RequestPayload UploadDocumentRequest request) throws Exception {

        if (request.getContent() == null) {
            throw new InvalidDocumentException("Missing content");
        }
        // Service enforces byte caps, file types, checksums,
        // access authorization, and stream lifecycle.
        try (InputStream input = request.getContent().getInputStream()) {
            StoredDocument stored = storage.putValidated(
                    request.getDocumentId(),
                    request.getFilename(), input);

            UploadDocumentResponse reply = new UploadDocumentResponse();
            reply.setDocumentId(stored.id());
            reply.setSha256(stored.sha256());
            reply.setAcceptedBytes(stored.bytes());
            return reply;
        }
    }
}
~~~

This is an **endpoint template**: `DocumentStorageService`, `StoredDocument`, `InvalidDocumentException`, and generated responses must be implemented in the project. File validation, security, and Fault resolvers are omitted. If the JAXB field is `byte[]` instead of `DataHandler`, adjust stream handling per binding.

**Never read an entire input stream into an unbounded `byte[]`**; enforce byte read caps, timeouts, content-type policies, and checksums inside the service. Receiving multipart never excuses skipping security checks on attached payloads.

## 9. Verifying Payload and MIME on the Server via `MimeMessage`

Spring-WS provides `org.springframework.ws.mime.MimeMessage` and `org.springframework.ws.mime.Attachment`. `SoapMessage` extends MIME support, so with `MessageContext` you can:

~~~java
import java.util.Iterator;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;

public void inspectRequestAttachments(MessageContext context) {
    if (!(context.getRequest() instanceof MimeMessage mime)) {
        throw new IllegalStateException("MIME-capable message required");
    }

    boolean xop = mime.isXopPackage();
    Iterator<Attachment> parts = mime.getAttachments();
    while (parts.hasNext()) {
        Attachment part = parts.next();
        String contentId = part.getContentId();
        String contentType = part.getContentType();
        long size = part.getSize(); // May be -1 if unknown.
        // Use for sanitized checks/metrics; never log bytes or tokens.
    }

    // Observe xop and parts per contract;
    // never rely on this boolean alone to validate the payload.
}
~~~

`getAttachment(contentId)` retrieves an attachment by CID and returns `null` if absent; `Attachment#getInputStream()` must be **closed after use**. Remember:

- `MimeMessage.isXopPackage()` reports whether the implementation treats the message as XOP.
- `getAttachments()` enumerates MIME parts exposed by the SOAP stack—**not necessarily matching the count of binary fields in XSD**.
- The root SOAP part CID and a binary attachment CID are **two distinct parts**.
- `getSize()` can return `-1` when unknown; never skip quota checks just because size is unknown.
- Reading an attachment stream to compute checksums may consume single-use data; check streaming/caching semantics before reading multiple times.

### Manually Added MIME Attachments Differ from Automatic MTOM Optimization

Spring-WS `MimeMessage.addAttachment(...)` attaches a MIME part:

~~~java
import org.springframework.core.io.ByteArrayResource;
import org.springframework.ws.mime.MimeMessage;

MimeMessage mime = (MimeMessage) soapMessage;
mime.addAttachment(
        "manual-attachment@example.org",
        new ByteArrayResource(new byte[] {1, 2, 3}),
        "application/octet-stream");
~~~

**Calling `addAttachment` alone does not prove a compliant MTOM package was created.** For XOP optimization of an `xs:base64Binary` element, the SOAP root must carry `xop:Include` with the matching CID inside a compliant XOP MIME package. An unreferenced attachment is an **SwA/manual attachment**, not an optimized `content` field.

## 10. Three-Layer Test Design

To prove two sides are compatible, maintain at least three test layers:

| Layer | Suggested tools | What it proves | What it does NOT prove |
| --- | --- | --- | --- |
| **JAXB/OXM test** | JAXB marshaller/unmarshaller, Spring OXM tests | Java ↔ XML per XSD, annotations, byte round-trips | MIME HTTP wire format, TLS, proxies |
| **SOAP message test** | `MockWebServiceClient` (server), `MockWebServiceServer` (client), SAAJ/`MimeMessage` assertions | SOAP Body/Header, attachment model, responses/Faults | Actual HTTP multipart after senders/proxies |
| **Wire-level integration** | Embedded HTTP(S) endpoint, test server, partner staging, MIME parser | `Content-Type`, boundaries/CIDs, wire bytes, SOAP versions, TLS/mTLS | Other partner runtimes if tested against one provider only |

**Never equate mock transports with real transport.** `MockWebServiceServer` inspects the request message built by `WebServiceTemplate`, yet typically **never opens an HTTP socket** to test headers, chunked encoding, multipart boundaries, or proxy behavior. Proving MTOM compatibility on the wire requires at least one real HTTP(S) message-level test.

### Test Priority Order

~~~mermaid
flowchart TD
    A["XSD/WSDL and JAXB bindings"] --> B["Local OXM roundtrip"]
    B --> C["Spring-WS message-level test"]
    C --> D["HTTP multipart/XOP test"]
    D --> E["Bilateral integration test<br/>Java ↔ real server"]
    E --> F["Cross-platform test<br/>.NET / ESB / other"]
    F --> G["Load + security + negative tests"]
~~~

Never skip earlier layers when debugging later ones: if the XSD root QName is wrong or generated JAXB classes don't bind `DataHandler`, tweaking MIME boundaries on the HTTP server will not fix the root cause.

## 11. Test Fixtures and Byte-Level Comparison

For meaningful MTOM verification, pick **at least two payload sizes** and diverse data shapes:

| Fixture | Examples | Goal |
| --- | --- | --- |
| **Empty** | `0 B`, if XSD permits | Distinguish empty from absent/nil |
| **Tiny** | `1 B`, `16 B`, `1 KiB` | Test Base64 fallback / threshold behavior |
| **Above optimization threshold** | `256 KiB`, `1 MiB` | Triggers XOP on typical providers; observe empirically |
| **Large** | `20 MiB`, `100 MiB` per environment quota | Memory, timeouts, streaming, backpressure |
| **Arbitrary binary bytes** | `0x00`, `0xFF`, CR/LF, boundary-like byte patterns | Not mangled as text or truncated |
| **Valid PDF/PNG** | Known format fixtures | Verify content type and business content checks |
| **Spoofed type** | Random bytes claiming `application/pdf` | Server rejects untrusted MIME header |
| **Repeated submission** | Same `documentId`, differing bytes | Overwrite/idempotency/authorization rules |

**Seeded deterministic random binary** beats all-`0x00` files: it easily catches byte truncation, swapping, and encode/decode bugs. Keep fixtures **free of secrets**, reproducible, and stored in CI per policy.

### 11.1. Compare SHA-256 Instead of Base64 Strings

On the client before sending:

~~~java
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.HexFormat;

static String sha256(InputStream in) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];
    for (int count; (count = in.read(buffer)) != -1; ) {
        if (count > 0) {
            digest.update(buffer, 0, count);
        }
    }
    return HexFormat.of().formatHex(digest.digest());
}
~~~

`HexFormat` requires Java 17+. This helper **does not close `in`**; callers must use `try-with-resources`. In tests, hash the source from one stream, upload from an **independent** stream, and hash the server-persisted bytes. Never drain a single-use stream to hash before sending and hope the sender still has bytes left.

A passing test asserts:

~~~text
sourceBytes == serverStoredBytes
SHA256(source) == SHA256(serverStoredFile)
response.acceptedBytes == sourceBytes
response.sha256 == SHA256(source)
~~~

This proves **end-to-end data integrity**. However, it still **does not prove MTOM ran on the wire**; pair with the MIME assertions in sections 12–14.

### 11.2. For Large Files, Never Buffer Whole Blobs in Test Assertions

For 100 MiB files, avoid calling `readAllBytes()` on both sides or retaining two full copies in RAM just for `Arrays.equals(...)`. Use streaming SHA-256 and bounded byte counters. When benchmarking **peak memory**, measure realistically across client, server, servlet container, message factory, and HTTP sender.

## 12. Client-Side Testing with `MockWebServiceServer`

`MockWebServiceServer` tests client-side `WebServiceTemplate` calls using custom `RequestMatcher`s. You can verify the marshalled SOAP message supports MIME/XOP and carries the attachment:

~~~java
import java.net.URI;
import java.util.Iterator;
import org.junit.jupiter.api.Assertions;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.test.client.MockWebServiceServer;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import org.springframework.xml.transform.StringSource;

MockWebServiceServer mock =
        MockWebServiceServer.createServer(webServiceTemplate);

mock.expect((URI uri, org.springframework.ws.WebServiceMessage request) -> {
    Assertions.assertInstanceOf(MimeMessage.class, request);
    MimeMessage mime = (MimeMessage) request;

    // Expect true only for fixtures large enough when MTOM
    // is actually enabled and engaged by the provider.
    Assertions.assertTrue(mime.isXopPackage());

    Iterator<Attachment> attachments = mime.getAttachments();
    Assertions.assertTrue(attachments.hasNext());
    Attachment first = attachments.next();
    Assertions.assertNotNull(first.getContentId());
    Assertions.assertEquals("application/pdf", first.getContentType());

    // Read InputStream to hash fixture bytes if allowed by provider
    // without exhausting the source before request completion.
}).andRespond(withPayload(new StringSource(
        "<d:UploadDocumentResponse xmlns:d='urn:example:documents:v1'>" +
        "<d:documentId>DOC-123</d:documentId>" +
        "<d:sha256>fixture-sha256</d:sha256>" +
        "<d:acceptedBytes>262144</d:acceptedBytes>" +
        "</d:UploadDocumentResponse>")));

// Call webServiceTemplate.marshalSendAndReceive(...) with a valid
// UploadDocumentRequest fixture containing content.
// Then assert the response and call mock.verify().
~~~

This is a **JUnit 5 skeleton**, not a standalone test file: declare `webServiceTemplate` and the JAXB request fixture, execute the client call, assert the response, and handle XML root/JAXB bindings per project. A MIME part's `Content-Type` may include parameters; if a partner/provider adds charsets or normalizes media types differently, parse the media type rather than brittle literal string equality.

**Key limitation:** `MockWebServiceServer` verifies **SOAP/MIME objects** in the client pipeline yet **does not prove the HTTP sender emitted compliant multipart bytes**. Always pair with wire-level tests from section 14.

### 12.1. Testing Clients Receiving MTOM Responses

A complete client must also read server responses carrying XOP attachments:

1. Prepare a response fixture for `UploadDocumentResponse` or `DownloadDocumentResponse` containing `xs:base64Binary`.
2. Have an HTTP(S) test server emit a real **XOP `multipart/related`** payload with root SOAP part and binary part.
3. Have client `WebServiceTemplate` read and unmarshal into JAXB `DataHandler`/`byte[]`.
4. Have the client compute checksums, inspect metadata, and close streams.
5. Repeat with a SOAP Fault to verify the client does not try unmarshalling a Fault into a binary success DTO.

A `withPayload(...)` mock response injects XML Body only and **is insufficient** to prove the client decodes real MIME parts. If your test harness supports building MIME responses, ensure full XOP packaging; otherwise use an HTTP test server.

## 13. Server-Side Testing with `MockWebServiceClient`

`MockWebServiceClient` runs requests through Spring-WS endpoints and components registered in the test `ApplicationContext`. For MTOM, tests should verify:

- The `@Endpoint` bean is dispatched properly by payload QName.
- `@RequestPayload`/custom marshallers receive the exact binary bytes.
- `MessageContext.getRequest()` exposes valid MIME/XOP when a packaged request is supplied.
- The service persists the file with matching checksum/size only after XSD/authorization/security pass.
- The server returns accurate JAXB responses and SOAP Faults on errors.

One technique uses a custom `RequestCreator` building a SOAP request with MIME attachments matching the server's provider. **Watch out:** calling `MimeMessage.addAttachment(...)` manually without creating the matching `xop:Include` reference tests **SwA/manual attachments**, not MTOM.

### 13.1. For True Verification, Send HTTP Multipart Through the Servlet

To avoid crafting a "fake MTOM request", run the Spring-WS server inside an **embedded servlet container** and send an XOP MIME package generated by another SOAP client or compliant fixture. Verify:

~~~text
HTTP multipart/related request
    ↓
MessageDispatcherServlet + SaajSoapMessageFactory
    ↓
SOAP root Envelope + xop:Include
    ↓
Attachment CID resolved
    ↓
JAXB @RequestPayload / MessageContext
    ↓
DocumentStorageService
    ↓
Server-stored SHA-256 == source SHA-256
~~~

This exercises **MIME parsing → JAXB conversion → endpoint behavior** together, catching issues hidden by payload-only `MockWebServiceClient` tests such as bad Content-ID syntax, broken boundaries, or SOAP version/`Content-Type` mismatches.

### 13.2. Testing the Download Direction

If the server returns binary data:

~~~xml
<doc:DownloadDocumentResponse
    xmlns:doc="urn:example:documents:v1">
    <doc:documentId>DOC-123</doc:documentId>
    <doc:content>
        <!-- Logical xs:base64Binary value; may travel via XOP. -->
    </doc:content>
</doc:DownloadDocumentResponse>
~~~

Have the endpoint return a JAXB object holding `DataHandler`/`byte[]`, wire the **return value processor using the MTOM-enabled OXM**, and **capture the raw HTTP response** to confirm the server actually emitted `multipart/related`. Checking only the Java object inside the controller or the XML Body after Infoset reconstruction is not enough.

## 14. Wire-Level Testing: Capturing and Inspecting Real MIME/HTTP

This is the **decisive** step when verifying MTOM compatibility between server and client.

### 14.1. Setup Procedure

1. **Start an HTTP(S) test server** hosting the real SOAP endpoint and message factory; include a reverse proxy if production uses one.
2. Use the **real client**: `WebServiceTemplate` + SAAJ + MTOM-enabled OXM + HTTP sender.
3. Send adequately sized fixtures (e.g., 256 KiB and 20 MiB) with known SHA-256 hashes.
4. Capture the request **at the test HTTP boundary** without consuming/corrupting the stream, or via a safe test proxy/network trace. Never disable TLS in production to capture traffic.
5. Parse the HTTP envelope `Content-Type`, `boundary`, `start`, `start-info`, and every MIME part.
6. Locate the root SOAP part, parse XML namespace-aware, and find `xop:Include` inside `doc:content`.
7. Resolve `href="cid:..."` to the binary part by `Content-ID` and compare bytes/hash and content type.
8. Confirm the server stored exact bytes, returned the SOAP response, and repeat in reverse for download operations.

### 14.2. Specific Assertions

| Assertion | Meaning |
| --- | --- |
| Valid HTTP method/URI | Not POSTing to a `.wsdl` URL or wrong port |
| Outer `Content-Type` is `multipart/related` | MIME packaging occurred |
| `type="application/xop+xml"` | Package declares XOP |
| `start` (if present) targets root MIME part | Selects the right SOAP Envelope |
| Root `application/xop+xml` matches SOAP media type | XOP root follows contract binding |
| Correct SOAP Envelope namespace | No SOAP 1.1/1.2 mixing |
| Valid `xop:Include` QName | Never rely on literal prefix strings |
| Valid CID format in `href` | References a MIME attachment |
| CID resolves to **exactly one** binary part | Neither missing nor ambiguous |
| Contract binary `Content-Type` | Reports `application/pdf` when required |
| Exact binary SHA-256 and byte count | Zero data loss, truncation, or mutation |
| Valid closing boundary | MIME parser reads the complete package |
| Version-compliant response/Fault | Error handling stays intact |

**Never assert hardcoded provider-generated boundaries, Content-IDs, or XML prefixes.** Each run may generate fresh UUIDs/CIDs. Assert **internal consistency** of references, media types, and bytes instead.

### 14.3. `Content-ID` and `cid:` URIs Are Not Identical Character Strings

Example:

~~~http
Content-ID: <file-42@example.org>
~~~

SOAP root:

~~~xml
<xop:Include
    xmlns:xop="http://www.w3.org/2004/08/xop/include"
    href="cid:file-42@example.org"/>
~~~

In MIME headers, `Content-ID` typically carries angle brackets `<...>`. Inside `cid:` URIs, those brackets are omitted. When comparing, use a **compliant MIME/CID URI parser** handling RFC escaping and normalization—never call `replace("<", "")` across the whole HTTP payload pretending it is a parser.

### 14.4. Why Must Responses Be Tested Independently?

A server might **read** an MTOM request properly yet return an **inline Base64** response because the outbound JAXB processor lacks MIME context. Conversely, a client might **send** MTOM properly yet fail to decode a server-optimized response. Therefore, test:

~~~text
Client → Server: UploadDocumentRequest (MTOM request)
Server → Client: UploadDocumentResponse (SOAP success/fault)

Client → Server: DownloadDocumentRequest (SOAP request)
Server → Client: DownloadDocumentResponse (MTOM response)
~~~

Only after testing both directions can you claim client and server support MTOM across a full upload/download contract.

## 15. Compatibility Matrix by Provider and SOAP Binding

| Client | Server | Binding / config | What to prove |
| --- | --- | --- | --- |
| Spring-WS + JAXB | Spring-WS + JAXB | SOAP 1.1, MTOM optional | Reads both inline and optimized identically |
| Spring-WS + JAXB | Spring-WS + JAXB | SOAP 1.2, MTOM required | Requests and responses are XOP-packaged per policy |
| Spring-WS + JAXB | .NET/WCF or equivalent .NET stack | Published MTOM port | Selects right port/binding; reads `DataHandler`/bytes |
| .NET/WCF | Spring-WS server | Agreed SOAP 1.1/1.2 | Server resolves CID and persists exact bytes |
| ESB / other Java stack | Spring-WS server | XOP/MIME through proxy | Gateway neither strips nor alters `Content-Type`/boundary |
| Spring-WS client | ESB / other server | MTOM optional + custom threshold | Test both inline Base64 and multipart |
| Spring-WS client | Non-MTOM server | Incompatible policy | Controlled Fault/HTTP error; never "fix" by altering XSD |

**Never assume .NET/WCF or ESBs implement every MTOM profile identically to Spring-WS.** Config option names, optimization thresholds, SOAP versions, and WS-Policy handling vary across stacks and releases. Exchange a **standard wire-level fixture** and have each side test reading and writing it.

### Artifacts to Hand Over to Partners

- Published WSDL/XSD, imports, and namespaces/versions.
- SOAP 1.1/1.2 bindings, endpoint URLs, and `SOAPAction`/WS-Addressing rules if used.
- MTOM **required/optional** policy, max file size, and allowed MIME types.
- **Redacted** HTTP multipart request/response examples.
- `Content-ID`/CID rules, attachment mappings, and expected root elements.
- SHA-256 and byte counts of a few non-sensitive fixtures.
- TLS/mTLS, certificate/WS-Security policies, and signed parts/attachments.
- SOAP Fault codes and invalid-request handling.

## 16. Negative Tests: Broken MIME Packages Must Be Rejected

| Failure scenario | Request mutation | Expected outcome |
| --- | --- | --- |
| **Missing MIME part** | `xop:Include href` points to nonexistent CID | Rejected / parse error; no file saved |
| **Duplicate CID** | Two parts share the referenced Content-ID | Never pick randomly; reject per parser/security policy |
| **CID casing/escaping mismatch** | Alter URI / Content-ID formatting | Follow CID URI semantics; test real parser |
| **Missing root part** | `start` points to nonexistent CID | Rejected as invalid SOAP request |
| **Broken boundary** | Missing or mismatched closing boundary | Parser errors; no partial data written |
| **Wrong `Content-Type`** | Multipart without XOP `type` | Rejected per policy or explicit fallback |
| **Wrong SOAP version** | SOAP 1.2 root on SOAP 1.1 binding | Proper `VersionMismatch` / transport error |
| **Wrong XOP namespace** | Alter `http://www.w3.org/2004/08/xop/include` | Not treated as valid XOP |
| **Non-`cid:` `href`** | `href="https://attacker.example/file"` | Never fetch arbitrary URLs; reject |
| **Truncated binary** | Trim MIME part bytes | Checksum/size mismatch; never report success |
| **Spoofed media type** | `application/pdf` with non-PDF bytes | Rejected by content validation |
| **Oversized payload** | Attachment exceeds cap | Bounded failure; no OOM or unbounded write |
| **Too many parts** | Thousands of unreferenced attachments | Quota/part-count limits prevent exhaustion |
| **Compression/zip bomb** | Compressed payload expands hugely | Enforce post-decompression limits if unpacked |
| **XML DTD/XXE** | DTD inside SOAP/XOP root | Hardened XML parser rejects external entities |
| **Invalid signature** | Tamper protected XML or binary attachment | Rejected by WS-Security/attachment policy |
| **Unsigned attachment** | Body signed while binary unsigned per policy | Rejected when policy mandates attachment protection |
| **Re-read single-use stream** | `DataSource` opens only once | Explicit failure; no silent byte loss |
| **Null/absent/nil** | Omit `content` or send `xsi:nil` | Enforced per XSD schema and business rules |

A **SOAP Fault is not the only possible outcome**. When malformed MIME fails at the HTTP/parser layer before SOAP processing, the server may return HTTP 4xx/5xx without a SOAP Fault. Tests must confirm **zero side effects and enforced resource caps**, then verify the error format per contract/stack.

### Do Not Test Failures by Editing Only a Base64 String

Under MTOM, bytes travel outside the SOAP XML. Editing `doc:content` text does not touch the MIME binary part. To test errors properly:

1. Start with a real **multipart byte-stream** fixture.
2. Mutate **`Content-ID`** or `xop:Include href` specifically.
3. Mutate **binary MIME bytes** while keeping the envelope intact.
4. Send through the servlet and inspect parser/security responses.
5. Assert zero persisted bytes, or matching transaction rollback/outbox behavior.

## 17. Memory Limits, Streaming, and File Lifecycles

MTOM eliminates Base64 wire overhead, yet **does not automatically keep memory low**:

- SAAJ typically constructs/holds the SOAP tree in DOM memory; MIME providers may buffer parts.
- JAXB-generated `byte[]` forces the whole binary array onto the Java heap.
- `DataHandler` allows stream sources, yet HTTP senders, logging interceptors, retries, or checksums may read multiple times.
- WS-Security signing/encryption pipelines may buffer messages or signed/encrypted parts.
- Reverse proxies and servlet containers may spool request bodies to disk depending on configuration rather than streaming end-to-end.

| Issue | Control |
| --- | --- |
| Memory spikes / OOM | Test large files, watch heap, avoid unbounded `readAllBytes()` |
| Disk spool exhaustion | Dedicated secure temp dir, quotas, cleanup, monitoring |
| Source file deleted early | Keep `DataHandler`/`FileDataSource` alive through marshal/send |
| Temporary file leaks | Close streams, release messages/attachments, clean up after Faults |
| HTTP timeouts | Connect/response/lease timeouts per SLA plus overall deadline |
| Retries after timeout | Idempotency keys and reconciliation; never retry unboundedly |
| High concurrent uploads | Bulkheads, pool limits, rate limits, bounded queues |
| Large attachment counts | Cap MIME part counts and accept only contract-referenced parts |

### How Much Faster Is MTOM?

MTOM typically avoids Base64 overhead, yet **there is no fixed speedup multiplier**. For tiny files, multipart/boundary overhead can make messages larger; for huge files, gains depend on providers, compression, TLS, storage I/O, and proxies. Measure:

~~~text
payloadBytes
httpEntityBytes
uploadElapsedMs p50 / p95 / p99
serverHeapPeakMiB
clientHeapPeakMiB
diskSpoolMiB
bytesPersisted / checksumStatus
~~~

Never compare only `Content-Length` of MTOM vs. inline XML while ignoring throughput, streaming, server memory, and stability under concurrent uploads.

## 18. MTOM and WS-Security: Protecting XML Does Not Protect Every Byte

MTOM/XOP is a **representation optimization**, not encryption or signing. A SOAP message carrying `wsse:Security` does not automatically guarantee binary attachments are signed:

| Mechanism | What it protects | What to verify |
| --- | --- | --- |
| TLS/mTLS | Transport channel and peer identity per config | Certificates, hostnames, trust, client auth |
| WS-Security XML Signature | XML parts targeted by signature references | Covers the **exact** Body/Headers consumed by the app |
| WS-Security attachment protection/profile | MIME attachment parts protected per policy | Binary actually signed/encrypted with valid refs/digests |
| MTOM/XOP | Binary transmission format | Zero built-in security semantics |
| Business authorization | Which caller may upload/download which document | Verified principal, per-document/tenant permissions |

### 18.1. Does Signing the SOAP Body Cover Attachments?

It **depends on the security policy, signing method, and XOP/XML transforms**. Never infer "Body signed" ⇒ "MIME attachment bytes protected" without verifying the actual bytes enter signature verification per standard/profile with **no signature wrapping**. Many policies require **attachment-specific transforms/references** and explicit binary verification.

Verify:

1. All required **Body and attachment parts** appear in signed/encrypted scopes.
2. References/CIDs bind strictly to the exact data being read.
3. Flipping **one byte** in the attachment fixture causes rejection per policy.
4. Sending an unsigned attachment with a valid Body fails when policy forbids it.
5. Signatures survive proxies, transformers, and partner SOAP stacks.
6. Timestamps and replay protection still work on large-file requests.

### 18.2. Security and Document Inspection Order

~~~mermaid
flowchart TD
    A["MTOM HTTP multipart request"] --> B["Transport/TLS + limits"]
    B --> C["Safe MIME + XML parsing"]
    C --> D["WS-Security verify/decrypt<br/>exact parts per policy"]
    D --> E["JAXB/XSD + MIME validation"]
    E --> F["Principal / authorization"]
    F --> G["File type/size/checksum/AV scan"]
    G --> H["Transaction/store + audit"]
    H --> I["SOAP response / Fault<br/>outbound security"]
~~~

This represents **security responsibility order**, not an immutable callback order across every Spring-WS/WSS4J release. Minimal MIME/XML parsing must precede verification, so parser hardening and quotas **must apply upfront**. Never promote files to public storage or trigger side effects before required checks pass.

### 18.3. Frequently Overlooked Security Bugs

- **Path traversal:** using `filename` directly to construct server file paths.
- **Content-type spoofing:** trusting `application/pdf` without inspecting bytes.
- **XML External Entities:** XML parser resolving external entities in the SOAP root.
- **Unbounded memory/disk usage:** accepting tens of GB or thousands of MIME parts.
- **Zip/decompression bombs:** archives expanding without quotas.
- **Logging secrets:** logging raw binaries, full WS-Security SOAP Headers, or PII-bearing PDFs.
- **SSRF/RFI:** fetching `href` as an external URL instead of resolving CIDs per MIME/XOP policy.

Handling attachments is not merely editing a JAXB model; it is an **untrusted external data boundary** requiring full file-upload security controls.

## 19. Diagnosing MTOM Failures by Symptom

| Symptom | Suspect | First thing to check |
| --- | --- | --- |
| `415 Unsupported Media Type` | Server rejects `multipart/related` or wrong SOAP version | HTTP `Content-Type`, SOAP binding |
| `VersionMismatch` | Wrong SOAP 1.1/1.2 Envelope | Message factory / namespace |
| XML has `xop:Include` yet JAXB content is null | Missing CID, or MIME container didn't reach unmarshaller | `href`, `Content-ID`, OXM processor |
| Client enables MTOM yet sends inline | Small payload, or binding/MIME context skipped | Fixture size, `setMtomEnabled`, wire capture |
| MIME has part yet no XOP optimization | Manual `addAttachment` without Body reference | `MimeMessage.addAttachment` vs. `xop:Include` |
| Client reads 0 bytes | `DataHandler` stream closed or source consumed | Source lifecycle, logging/interceptors |
| Server writes wrong byte count | Truncated binary, byte cap hit, or wrong encoding | Compare SHA-256 at each hop |
| Server reads request, client fails on response | Outbound OXM skips MTOM-enabled processor | Response `Content-Type`/root MIME and JAXB |
| `ClassCastException` among JAXB classes | `JAXBElement`/root mismatch, or `javax` vs. Jakarta | `ObjectFactory`/generated types |
| `SAAJ provider not found` | Missing SAAJ implementation/API | Dependency graph / runtime classpath |
| `PKIX/SSLHandshakeException` | Truststore, hostname, or mTLS failure | TLS logs/cert chains; never disable verification |
| HTML HTTP 502 | Proxy/gateway blocked MIME size or type | Gateway logs / body-size policies |
| Invalid signature | Binary tampered or wrong signed-parts scope | WS-Security scope, attachment policy |
| Valid Body signature accepts altered attachment | Attachment not covered per requirements | Signature refs / attachment validation |
| `OutOfMemoryError` on large files | Buffering, `byte[]`, or full-payload logging | Heap profile, streaming/spool config |
| XML schema validator fails on `xop:Include` | Validating **serialized XOP XML** as business XML | Validate reconstructed Infoset via right pipeline |
| `application/pdf` file is corrupt | Spoofed MIME metadata or broken bytes | File magic/validation and SHA-256 |
| `MockWebServiceServer` passes, production fails | Mock skips HTTP wire and proxies | Embedded HTTPS MIME test |

### Troubleshooting Flowchart

~~~mermaid
flowchart TD
    A["SOAP upload/download fails"] --> B{"HTTP(S) transport succeeded?"}
    B -->|No| C["TLS/mTLS, proxy, timeout, request size"]
    B -->|Yes| D{"SOAP version and multipart Content-Type valid?"}
    D -->|No| E["WSDL binding, SAAJ factory, MIME headers"]
    D -->|Yes| F{"XOP root and CID references valid?"}
    F -->|No| G["Boundary/start/Content-ID/xop:Include"]
    F -->|Yes| H{"JAXB/Server MIME context receives binary?"}
    H -->|No| I["Jaxb2Marshaller, processor, DataHandler"]
    H -->|Yes| J{"SHA-256/bytes match?"}
    J -->|No| K["Stream source, truncation, charset, storage"]
    J -->|Yes| L{"Security and authorization pass?"}
    L -->|No| M["Signature/attachment policy, trust, access"]
    L -->|Yes| N["Check response/Fault and reverse direction"]
~~~

This flowchart is a **diagnostic order**, not the service's runtime security enforcement order. When a request is untrusted, never return internal details about attachment parsers or certificate trust to clients.

## 20. Self-Assessment Practice Exercises

### Exercise 1 — Prove On-Wire Optimization

Create an `UploadDocumentRequest` carrying a 1 MiB binary file with MTOM enabled on client and server. Capture the request with an HTTP test server and verify `multipart/related`, `application/xop+xml` root, `xop:Include href="cid:..."`, and the binary MIME part. Compute SHA-256 before sending and after server persistence.

### Exercise 2 — Inline Base64 vs. MTOM

Send the same 16 B and 1 MiB files with MTOM enabled and disabled. Compare `HTTP entity bytes`, `Content-Type`, latency, and heap; explain why enabling MTOM does not force a MIME part for tiny files.

### Exercise 3 — Testing MTOM Responses

Build a `DownloadDocumentResponse` containing `xs:base64Binary`. Verify the endpoint uses an **MTOM-enabled output marshaller / return-value handler**, capture the raw HTTP response, read it with another JAXB client, and compare checksums. Explain why asserting only the returned DTO is insufficient.

### Exercise 4 — JAXB `DataHandler` and Stream Sources

Use a `DataHandler` backed by `FileDataSource`, send a file, and try closing/deleting the source file before marshalling runs. Observe the failure and design a proper lifecycle without holding all bytes in RAM.

### Exercise 5 — Missing/Duplicate CIDs

Build a MIME fixture whose `xop:Include` points to a nonexistent CID, then one with duplicate Content-IDs. Use an HTTP integration test to verify the server writes no file and returns an error at the right layer.

### Exercise 6 — SOAP 1.1/1.2

Configure two separate bindings. Check Envelope namespaces, root media types, and `SOAPAction`/action; send a SOAP 1.1 MTOM request to a SOAP 1.2-only endpoint and classify the error.

### Exercise 7 — WS-Security Attachment Protection

Sign message and attachments per a controlled policy. Flip one byte in the binary MIME part while leaving the SOAP Body unchanged. Confirm the receiver rejects when attachment protection is required; explain why "valid Body XML signature" is insufficient.

### Exercise 8 — Cross-Platform Interoperability

Have a Spring-WS client send a file to a .NET/WCF or ESB test endpoint, then reverse roles so the external client calls the Spring-WS server. Assert identical bytes, QNames, and MIME packaging. Compare optional/required MTOM settings across both stacks.

### Exercise 9 — Concurrent Load

Send 50 parallel 20 MiB uploads per lab quota. Monitor peak heap, disk spool, connection pools, p95 latency, and checksum success rates. If an OOM occurs, inspect buffers/`byte[]`/logging before blaming MTOM.

### Exercise 10 — File Upload Threat Modeling

A partner sends `filename="../../config.yml"`, `Content-Type=application/pdf` with executable bytes, an oversized attachment, and `xop:Include` pointing to an HTTP URI. Design controls for filenames, content validation, CID-only resolution, quotas, authorization, and safe SOAP Faults.

## 21. MTOM Compatibility Verification Checklist

| Area | Acceptance criterion |
| --- | --- |
| **Contract-first** | Complete WSDL/XSD, accurate root QNames; binary declared as `xs:base64Binary` with policy media types |
| **MTOM policy** | Required/optional mode, max sizes, and fallback behavior explicitly published |
| **SOAP version** | SOAP 1.1/1.2, `Content-Type`, Envelope namespaces, and bindings match |
| **JAXB/OXM** | `Jaxb2Marshaller#setMtomEnabled(true)`; matching `DataHandler`/`byte[]` bindings; consistent `javax`/Jakarta |
| **Server adapter** | Endpoint uses the MTOM resolver/return handler, not an unused declared bean |
| **Client** | `WebServiceTemplate`, SAAJ factory, sender, `SOAPAction`/WS-A, and TLS configured accurately |
| **MIME wire** | Valid `multipart/related`, `application/xop+xml`, root CID, and boundaries |
| **CID linkage** | Every `xop:Include` resolves to one binary part with zero missing/ambiguous parts |
| **Data integrity** | Source, server, and client byte counts and SHA-256 match |
| **Bidirectional** | Tested both upload and download (if supported), covering success and SOAP Faults |
| **Cross-platform** | Tested against at least one non-Spring-WS stack when integrating .NET/ESB partners |
| **Streaming/resources** | Quotas, peak memory/disk, cleanup, stream lifetimes, timeouts, and concurrency verified |
| **Security** | TLS/mTLS, WS-Security signed parts/attachments, authorization, and file validation active |
| **Negative tests** | Missing CID, broken boundaries, oversized attachments, wrong types, invalid signatures, wrong SOAP versions |
| **Observability** | Filtered logs/metrics with zero raw binary/token/PII dumps and working correlation IDs |

## 22. References and Official Standards

- [Spring Web Services Reference 4.1.4 — MTOM](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): section `5.2.7 MTOM` and SOAP/message factory APIs.
- [Spring Web Services — MimeMessage API](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/mime/MimeMessage.html): `addAttachment`, `getAttachment(s)`, `isXopPackage`, `convertToXopPackage`.
- [Spring Framework — Jaxb2Marshaller](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html): `setMtomEnabled` and MIME container overloads.
- [Spring Framework — MimeMarshaller and MimeUnmarshaller](https://docs.spring.io/spring-framework/docs/6.2.10/javadoc-api/org/springframework/oxm/mime/MimeMarshaller.html): role of MIME containers during marshalling/unmarshalling.
- [Jakarta XML Binding — XmlMimeType](https://jakarta.ee/specifications/xml-binding/4.0/apidocs/jakarta.xml.bind/jakarta/xml/bind/annotation/xmlmimetype): MIME type metadata on JAXB properties.
- [W3C — SOAP Message Transmission Optimization Mechanism](https://www.w3.org/TR/soap12-mtom/): optimization mechanics and HTTP MIME packaging.
- [W3C — XML-binary Optimized Packaging](https://www.w3.org/TR/xop10/): `xop:Include` and XOP package rules.
- [W3C — MTOM Serialization Policy Assertion 1.1](https://www.w3.org/TR/soap12-mtom-policy/): advertising MTOM required/optional.

**Conclusion:** **Verifying MTOM compatibility** means proving **contract-compliant XML Infosets, valid MIME/XOP packaging, and intact binary data on both sides**. In **SPRING_WEB_SERVICES**, you must coordinate `Jaxb2Marshaller`, SAAJ/`MimeMessage`, endpoint/client adapters, and HTTP senders—**enabling `mtomEnabled` alone never proves wire-level optimization**. A trustworthy test suite spans OXM/JAXB, SOAP messages, real HTTP multiparts, end-to-end checksums/byte counts, bidirectional requests/responses, negative cases, and WS-Security/TLS/resource-cap checks. Only when these checks pass against your partner's exact WSDL binding and SOAP version does MTOM become a reliable, interoperable, and secure file-transfer mechanism rather than a mere configuration flag.
