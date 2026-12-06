# MTOM Exchange and Verifying Binary Data Integrity

## 1. The Problem: Sending Large Files over SOAP Without Turning Everything into Base64

A case management system uses SOAP to receive documents from partners. Requests contain metadata such as case ID, file name, document type, and an 18 MB PDF file. The contract-first XSD describes the file using `xs:base64Binary`, JAXB generates the Java model, and Spring-WS receives the request over HTTP.

If all bytes are serialized as Base64 directly inside the SOAP Body, the representation size grows by roughly one-third, and the XML parser/JAXB may have to hold a huge string in memory. MTOM (Message Transmission Optimization Mechanism) together with XOP (XML-binary Optimized Packaging) packages the binary portion as a separate MIME part and replaces the Base64 content in XML with an `xop:Include` referencing it by Content-ID.

However, "seeing a MIME attachment" does not prove the server received the entire file or that the received file matches the sent file. A proper integration test must verify the **SOAP contract, MIME packaging, actual received bytes, and integrity**.

This lesson belongs to the **Integration Testing** chapter of the `SPRING_WEB_SERVICES` module, focusing on contract-first SOAP services with XSD/WSDL, JAXB, Spring-WS endpoints/clients, XML security, and interoperability testing.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish inline Base64, SOAP with Attachments, and MTOM/XOP.
2. Read an XOP package consisting of a SOAP XML root part and binary MIME parts.
3. Design XSD `xs:base64Binary` with `xmime:expectedContentTypes`.
4. Map binary data to `DataHandler`/`byte[]` in JAXB and understand the role of `@XmlMimeType`.
5. Configure Spring-WS clients/servers for MTOM exchange with the right message factory, marshaller, and SOAP version.
6. Write round-trip tests checking length, SHA-256, content type, and metadata.
7. Test missing attachments, wrong Content-ID, duplicate CID, wrong MIME type, truncated content, and oversized payloads.
8. Distinguish byte integrity, XML Signature/WS-Security, TLS, and business checksums.
9. Evaluate streaming, memory/disk caching, optimization thresholds, and interoperability with cross-platform SOAP stacks.

## 2. Distinguishing Inline Base64, SwA, and MTOM/XOP

### 2.1. Inline Base64 in the SOAP Body

With standard transmission, XSD `xs:base64Binary` is marshalled into Base64 text:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="urn:example:documents:v1">
    <doc:documentId>DOC-100</doc:documentId>
    <doc:fileName>contract.pdf</doc:fileName>
    <doc:contentType>application/pdf</doc:contentType>
    <doc:content>JVBERi0xLjQKJc...</doc:content>
</doc:UploadDocumentRequest>
```

The advantage is that the message is pure XML; schema validation and JAXB mapping are simple. Disadvantages:

- Base64 adds roughly one-third more characters than the raw binary data, excluding whitespace/markup.
- DOM, `String`, and JAXB objects may retain multiple copies of the data.
- Payload logging can leak the entire file and consume excessive storage.
- For large files, CPU/memory pressure increases substantially.

### 2.2. SOAP with Attachments (SwA)

SwA packages the SOAP root document and attachments into a MIME `multipart/related` envelope. The Body XML can reference attachments by Content-ID or profile-specific mechanisms. Attachments exist as MIME parts independent of the SOAP Body's XML content.

SwA and MTOM are not identical. MTOM uses the XOP convention to represent an XML Infoset equivalent to Base64 content inside the SOAP payload, allowing SOAP stacks to treat binary data as part of the XML contract.

### 2.3. MTOM/XOP

With MTOM, an XML element with `xs:base64Binary` content is optimized by replacing the Base64 text with `xop:Include`:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="urn:example:documents:v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
    <doc:documentId>DOC-100</doc:documentId>
    <doc:fileName>contract.pdf</doc:fileName>
    <doc:contentType>application/pdf</doc:contentType>
    <doc:content>
        <xop:Include href="cid:part-100@example.org"/>
    </doc:content>
</doc:UploadDocumentRequest>
```

The MIME package has a root part containing the XOP XML and another part containing the bytes:

```text
Content-Type: multipart/related;
  type="application/xop+xml";
  start="<root@example.org>";
  start-info="application/soap+xml";
  boundary="----soap-boundary"

------soap-boundary
Content-Type: application/xop+xml; charset=UTF-8;
  type="application/soap+xml"
Content-Transfer-Encoding: 8bit
Content-ID: <root@example.org>

... SOAP Envelope with xop:Include ...

------soap-boundary
Content-Type: application/pdf
Content-Transfer-Encoding: binary
Content-ID: <part-100@example.org>

[raw octets of contract.pdf]

------soap-boundary--
```

This is an illustrative MIME diagram. Actual boundaries, Content-IDs, part ordering, header parameters, and SOAP versions are generated by the message stack; do not hardcode boundaries or assume the attachment always follows the root part.

In the package example above, `start-info="application/soap+xml"` illustrates SOAP 1.2. For SOAP 1.1, the root XOP part typically declares `type`/`start-info` matching `text/xml`; do not copy SOAP 1.2's `Content-Type` onto SOAP 1.1.

### 2.4. Relationship Between XOP Package and XML Infoset

An XOP package is an optimized serialization of an XML Infoset. Upon reconstruction, `xop:Include` is replaced by the equivalent Base64 content of the MIME part. Therefore, client and server still observe the same XML contract conceptually.

Several implications follow:

- XOP only optimizes element content corresponding to Base64 binary; it does not arbitrarily optimize attributes or plain text.
- Content to be optimized must be in canonical lexical `xs:base64Binary` form per XOP rules.
- `xop:Include/@href` points to the part by URI, typically of the form `cid:...`.
- The Content-ID in `xop:Include` and the MIME `Content-ID` must match according to package URI/Content-ID rules.
- XOP does not change the XSD type of the field from `base64Binary` to a business URL.

### 2.5. Quick Comparison

| Transport Form | Where Is the Binary? | XML Body | When Appropriate |
| --- | --- | --- | --- |
| Inline Base64 | Base64 text inside XML | Contains full Base64 | Small files, simple compatibility |
| SwA | Separate MIME attachment | May reference attachment per profile | Legacy systems using SOAP with Attachments |
| MTOM/XOP | Separate MIME part, referenced by `xop:Include` | XML Infoset equivalent to Base64 | `base64Binary` contracts, large binary payloads |

Do not pick MTOM merely because a file has a `.pdf` extension. The decision depends on size, SOAP stack, contract, and partner support.

## 3. Contract-First XSD for Binary Content

### 3.1. Declaring `xs:base64Binary`

A sample schema for uploading documents:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:doc="urn:example:documents:v1"
    xmlns:xmime="http://www.w3.org/2005/05/xmlmime"
    targetNamespace="urn:example:documents:v1"
    elementFormDefault="qualified">

    <xs:import
        namespace="http://www.w3.org/2005/05/xmlmime"
        schemaLocation="http://www.w3.org/2005/05/xmlmime"/>

    <xs:element name="UploadDocumentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="fileName" type="xs:string"/>
                <xs:element name="content"
                            xmime:expectedContentTypes="application/pdf">
                    <xs:complexType>
                        <xs:simpleContent>
                            <xs:extension base="xs:base64Binary">
                                <xs:attribute
                                    ref="xmime:contentType"
                                    use="optional"/>
                            </xs:extension>
                        </xs:simpleContent>
                    </xs:complexType>
                </xs:element>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

</xs:schema>
```

The sample schema uses `xmime:contentType` to describe the actual media type. In projects, pin the XML MIME XSD in a managed/reviewed source; avoid letting builds or production depend on an uncontrolled external URL.

### 3.2. xmime:expectedContentTypes

To inform JAXB/XJC of the binary field's expected MIME type, the schema can declare the annotation:

```xml
<xs:element name="content"
            type="xs:base64Binary"
            xmime:expectedContentTypes="application/pdf"/>
```

The XML MIME namespace commonly used is `http://www.w3.org/2005/05/xmlmime`.

Distinguish:

- `xmime:expectedContentTypes`: hints the expected media type to binding/tooling.
- `xmime:contentType`: describes the content type of a specific binary value when using the appropriate schema pattern.
- MIME part `Content-Type`: the actual attachment header in the package.

These three places must align per contract. Do not trust the client-sent `Content-Type` as proof that the file is genuinely a PDF; inspect the file content with an appropriate parser/scanner.

### 3.3. Generated Bindings May Depend on the Expected Media Type

JAXB bindings may map `xs:base64Binary` to:

- `byte[]` when handled as raw binary data directly.
- `DataHandler` when using flexible media types or attachment-friendly bindings.
- `Image`/`Source` for certain specific media types and corresponding bindings.

The actual Java type depends on XSD annotations, XJC binding customizations, and the JAXB implementation/toolchain. Do not guess from field names; read the generated source and verify at runtime.

### 3.4. XSD Example with Non-Fixed MIME Types

If a service accepts multiple file types, it can allow a set of expected MIME types or a wildcard per contract:

```xml
<xs:element name="content"
            type="xs:base64Binary"
            xmime:expectedContentTypes="application/pdf, image/jpeg, image/png"/>
```

When the media type is not fixed, JAXB can often bind to `DataHandler`; the application needs to inspect `DataHandler.getContentType()` and the actual content. The contract should clearly specify the accepted media types, maximum size, and handling of unknown types.

### 3.5. Do Not Turn Content-ID into a Business File Identifier

Content-ID is only a part identifier inside the MIME package. It is not a document ID, file name, checksum, access permission, or long-term download URL. Use `documentId` or a business request ID in the payload; use CID solely to link `xop:Include` to its MIME part.

## 4. JAXB Mapping: DataHandler, byte[], and Annotations

### 4.1. Mapping to `DataHandler`

For potentially large files, `DataHandler` is often convenient because it works with a `DataSource`/stream instead of forcing the business API to accept only a materialized byte array.

JAXB model example:

```java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlMimeType;
import jakarta.xml.bind.annotation.XmlType;

@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "DocumentContentType")
public class DocumentContent {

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

This example uses Jakarta JAXB 3/4. If the project uses JAXB 2.x, annotations and activation dependencies belong to the `javax.*` namespace; do not mix `javax.xml.bind` with `jakarta.xml.bind` or `javax.activation` with `jakarta.activation` in the same binding runtime.

### 4.2. Creating a DataHandler from a File

```java
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;
import java.nio.file.Path;

Path file = Path.of("fixtures/contract.pdf");
DataHandler handler =
    new DataHandler(new FileDataSource(file.toFile()));

DocumentContent document = new DocumentContent();
document.setContent(handler);
```

`FileDataSource` provides bytes when the marshaller reads the stream. Do not open the file and read all of it into `byte[]` just to create a `DataHandler`; doing so negates streaming benefits.

### 4.3. Mapping to `byte[]`

```java
import jakarta.xml.bind.annotation.XmlMimeType;

public class SmallImage {

    @XmlMimeType("image/png")
    private byte[] content;

    public byte[] getContent() {
        return content;
    }

    public void setContent(byte[] content) {
        this.content = content;
    }
}
```

`byte[]` is easy to assert in unit tests, but JAXB/the application holds all the data on the heap. For payloads of tens of MBs or high concurrency, account for total heap, copy count, and concurrency.

### 4.4. XmlInlineBinaryData

JAXB provides the `@XmlInlineBinaryData` annotation to force binary data to be inlined rather than optimized as an attachment in MTOM-capable bindings. When applying it, understand that the annotation alters how that field is marshalled; do not attach this annotation to every binary field mechanically.

### 4.5. DataHandler Does Not Automatically Prove Integrity

`DataHandler` is an abstraction for a data source/content handler. It does not compute SHA-256, verify size against metadata, ensure the file was not modified between scanning and storage, scan for malware, or verify the actual file type.

Integrity must be verified at the application boundary using digest/length or signatures per the contract. Security and business validation are separate steps.

## 5. Configuring MTOM in Spring-WS

### 5.1. Enabling MTOM on the JAXB Marshaller

Spring Framework's `Jaxb2Marshaller` class has an `mtomEnabled` property; the default is `false`. An illustrative Java-based configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class SoapBinaryConfiguration {

    @Bean
    public Jaxb2Marshaller documentMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setPackagesToScan(
            "com.example.documents.schema"
        );
        marshaller.setMtomEnabled(true);
        return marshaller;
    }
}
```

This snippet loads generated JAXB models in the package. In a real project, configure package/context path, schema resources, adapters, and validation according to the deployed contract.

### 5.2. Using the Marshaller on the SOAP Client

```java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Bean
public SaajSoapMessageFactory soapMessageFactory() {
    return new SaajSoapMessageFactory();
}

@Bean
public WebServiceTemplate documentWebServiceTemplate(
        SaajSoapMessageFactory soapMessageFactory,
        Jaxb2Marshaller documentMarshaller) {

    WebServiceTemplate template =
        new WebServiceTemplate(soapMessageFactory);
    template.setMarshaller(documentMarshaller);
    template.setUnmarshaller(documentMarshaller);
    template.setDefaultUri(
        "https://partner.example.org/ws/documents"
    );
    return template;
}
```

The endpoint URL is an illustrative example. A real application must configure TLS, timeouts, connection pooling, authentication, WSDL binding, and endpoint per environment.

### 5.3. Server Endpoint Using JAXB Payload

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class DocumentEndpoint {

    private final DocumentService documentService;

    public DocumentEndpoint(DocumentService documentService) {
        this.documentService = documentService;
    }

    @PayloadRoot(
        namespace = "urn:example:documents:v1",
        localPart = "UploadDocumentRequest"
    )
    @ResponsePayload
    public UploadDocumentResponse upload(
            @RequestPayload UploadDocumentRequest request) {
        return documentService.store(request);
    }
}
```

`DocumentService` should handle streams/attachments, enforce size limits, and verify digests before committing. Avoid having the endpoint read all bytes onto the heap before calling the service for large files.

### 5.4. SAAJ and AXIOM Are Message Factories, Not a Single MTOM Toggle

Spring-WS provides two main SOAP message factories:

| Factory | Model | Considerations for Large Files |
| --- | --- | --- |
| `SaajSoapMessageFactory` | SAAJ/DOM; messages may be held in memory | Easy integration with SAAJ attachment APIs, but check memory behavior |
| `AxiomSoapMessageFactory` | AXIOM/StAX; pull-based XML processing | May be better suited for large payloads/streaming if the application path preserves streaming |

You cannot conclude the entire system streams simply by using AXIOM. Endpoints, JAXB mappings, interceptors, validation, logging, and business layers can all materialize bytes or the SOAP Body.

### 5.5. Attachment API on SoapMessage

`SoapMessage` extends the MIME message abstraction. With the SAAJ implementation, `SaajSoapMessage` provides operations like `addAttachment(contentId, DataHandler)`, `getAttachment(contentId)`, `getAttachments()`, and `convertToXopPackage()`.

The SOAP message-level API is appropriate when manual attachment manipulation is needed. When using JAXB/MTOM end-to-end, prefer marshalling integration so models and MIME packages are wired automatically. Avoid manually adding attachments while also enabling JAXB MTOM on the same field without an explicit design; it easily produces duplicate parts or mismatched CIDs.

### 5.6. WSDL/XSD and Partner Capabilities

An XSD may declare `base64Binary`/XML MIME annotations, yet not every SOAP client automatically enables MTOM. Both sides must agree on:

- Is MTOM/XOP accepted?
- SOAP 1.1 or SOAP 1.2?
- Which MIME content types/profiles and attachment media types?
- Maximum size and optimization threshold?
- Is there an inline Base64 fallback?
- Under which profile does WS-Security sign/encrypt binary parts?

A client that does not support MTOM may need inline Base64; some clients may reject `multipart/related` even when the XSD payload is valid. Always test with the partner's real stack.

## 6. Designing Binary Data Integrity Checks

### 6.1. Three Fundamental Checks

At a minimum, verify:

1. **Length:** received byte count equals sent byte count.
2. **Digest:** SHA-256 of received bytes equals the original file's digest.
3. **Content metadata:** document ID, media type, and file name/metadata match the request contract.

Length alone is insufficient: two different files can have the same length. `Content-Type` alone is insufficient: a client can claim `application/pdf` for arbitrary bytes.

### 6.2. Computing SHA-256 While Reading a Stream

You can copy a stream while computing its digest without holding the entire file on the heap:

```java
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public record BinaryDigest(long length, String sha256) {}

public final class BinaryIntegrity {

    private BinaryIntegrity() {}

    public static BinaryDigest digest(InputStream input)
            throws IOException {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "SHA-256 is unavailable", ex
            );
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        int read;

        while ((read = input.read(buffer)) != -1) {
            digest.update(buffer, 0, read);
            total = Math.addExact(total, read);
        }

        return new BinaryDigest(
            total,
            HexFormat.of().formatHex(digest.digest())
        );
    }
}
```

The function consumes the stream from its current position to EOF. Callers must manage stream lifecycle/closing via try-with-resources; if you need to compute the digest and then re-read the file, open a new stream or persist the file to staging storage.

### 6.3. Hashing Before Sending and After Receiving

```text
Fixture file bytes
   |
   +--> SHA-256(source), length(source)
   |
   v
JAXB DataHandler / MTOM marshal
   |
   v
multipart/related over HTTP
   |
   v
SOAP message factory + XOP reconstruction
   |
   v
DataHandler at server endpoint
   |
   +--> SHA-256(received), length(received)
   |
   v
assert source == received
```

When digests mismatch, do not commit the document as official. Record an error state with a correlation ID, close/deallocate attachment resources, and apply the appropriate retention policy to the staging file.

### 6.4. Do Not Derive Checksums from Content-ID

The CID only points to a MIME part. It does not contain a digest and does not guarantee the attachment corresponds to the right document ID. If the contract requires a checksum, declare a dedicated digest field, such as SHA-256 hex or Base64 binary digest, and define precisely:

- Algorithm (e.g., SHA-256).
- Exact octets covered by the digest (raw bytes after decoding MIME transfer encoding, before unzip/decompression).
- Representation (lowercase hex or Base64).
- Whether any canonicalization/transform applies.
- Whether the digest metadata is inside the WS-Security signed SOAP Body.

### 6.5. A Digest Does Not Replace a Digital Signature

If both the digest and the file travel over the same channel where an attacker can modify both, comparing the digest does not prove origin. You must authenticate the sender and protect the integrity of the digest metadata using WS-Security/XML Signature, detached signatures, or an appropriate trusted channel.

TLS protects the channel/hop in transit; it does not replace an application-level digest when files are stored, processed, or forwarded after the connection ends.

## 7. Multi-Layer MTOM Testing

A test using JAXB objects alone does not prove the MIME package is valid; a test seeing `multipart/related` does not prove the bytes reconstruct accurately. Split tests by layer.

### 7.1. Unit Testing the Digest Implementation

Verify the SHA-256 function against a deterministic fixture:

```java
import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;

class BinaryIntegrityTest {

    @Test
    void calculatesExpectedLengthAndSha256() throws Exception {
        byte[] bytes = "MTOM-integrity-fixture"
            .getBytes(StandardCharsets.UTF_8);

        BinaryDigest result = BinaryIntegrity.digest(
            new ByteArrayInputStream(bytes)
        );

        assertEquals(bytes.length, result.length());
        assertEquals(
            "e5ede7dea72468478a5fb0b09e289ccba8cfd9ecb1f668be4413bedb1490f617",
            result.sha256()
        );
    }
}
```

The expected digest above is computed from the exact UTF-8 string `MTOM-integrity-fixture`. Do not generate the expected digest by calling the very function under test; doing so repeats the same implementation bugs.

### 7.2. Testing JAXB Marshal/Unmarshal with DataHandler

Create a binary fixture and `DataHandler`, then marshal/unmarshal using a `Jaxb2Marshaller` with MTOM enabled. Tests must confirm:

- The JAXB context recognizes the right classes/properties.
- Content type retains the expected value.
- `DataHandler` can open a stream after unmarshalling.
- Bytes read match the fixture's length and SHA-256.
- Do not automatically assume a JAXB object round-trip means the package is sent over HTTP.

Example verifying `DataHandler` after unmarshalling:

```java
try (InputStream received =
        unmarshalled.getContent().getInputStream()) {
    BinaryDigest actual = BinaryIntegrity.digest(received);
    assertEquals(expectedLength, actual.length());
    assertEquals(expectedSha256, actual.sha256());
}
```

### 7.3. Inspecting the Actual SOAP MIME Package

Using a real sender/receiver or transport capture, verify:

1. Top-level `Content-Type` is `multipart/related` when the message is MTOM-optimized.
2. `type`/`start-info` parameters match SOAP 1.1/1.2 and the MTOM profile.
3. Root part has the matching XOP/XML media type.
4. SOAP XML has `xop:Include` in the right namespace.
5. `href="cid:..."` references an existing MIME `Content-ID`.
6. Attachment `Content-Type` matches file metadata/contract.
7. Attachment body bytes have the exact length/digest.

Do not assert literal boundaries or Content-IDs generated by the runtime. Assert reference relationships and structure with a MIME parser rather than regexing the raw HTTP body.

### 7.4. Checking Server Responses

The server side should record the outcome of the processing pipeline:

```text
received documentId
received media type
received byte length
computed SHA-256
virus/content scan result
persisted object identifier
response status
```

The endpoint should return success only after reading the entire stream, verifying digest/length, checking content, and completing durable storage per the transaction policy.

### 7.5. Round-Trip Testing with a Running HTTP Server

`MockWebServiceServer` is suitable for testing client marshalling/request matchers, but it does not prove multipart bytes across a real socket/container. For integration tests:

- Start the Spring-WS server on a test HTTP port (or dedicated container environment).
- Load the exact SOAP message factory, JAXB marshaller, and endpoint configuration used in deployment.
- Use a real `WebServiceTemplate` to send binary fixtures over HTTP.
- Have the server read the attachment and record digest/length results in a test probe or test persistence.
- Client asserts the SOAP response payload and server asserts digest/length.
- Shut down server/transport resources after the test.

If the system uses a proxy, API gateway, or TLS termination, add deployment-like tests to verify intermediaries do not alter the MIME package.

### 7.6. Example Endpoint/Service Verifying Integrity

A service can read the stream once, compute the digest, and write the content to staging storage:

```java
import jakarta.activation.DataHandler;
import java.io.InputStream;

public StoredDocument store(UploadDocumentRequest request)
        throws Exception {

    DataHandler handler = request.getContent();
    if (handler == null) {
        throw new InvalidDocumentException("Missing attachment");
    }

    String contentType = handler.getContentType();
    validateAllowedMediaType(contentType);

    try (InputStream input = handler.getInputStream()) {
        StagedBlob staged = stagingStore.copyAndDigest(input);

        if (staged.length() > MAX_DOCUMENT_BYTES) {
            stagingStore.delete(staged.id());
            throw new DocumentTooLargeException();
        }

        verifyExpectedLength(request, staged.length());
        verifyExpectedDigest(request, staged.sha256());
        contentScanner.scan(staged.id(), contentType);

        return documentRepository.commit(
            request.getDocumentId(),
            staged,
            contentType
        );
    }
}
```

These service/exception/storage methods are illustrative application abstractions. In practice, define rollback/cleanup when checksum mismatch, scanner failure, or database commit failure occurs. Never mark a document as "uploaded" before bytes are verified and durably stored.

### 7.7. Do Not Read the Stream Twice Without Rewinding

`DataHandler.getInputStream()` often returns a fresh stream from the `DataSource`, but you should not rely on that across all custom `DataSource` implementations. If the scanner, digest, and storage all need to read the bytes:

- Copy the stream into a staging object once while computing the digest.
- Have the scanner read the written staging object.
- Commit/reference the object only after the scan passes.
- Delete the staging object if any step fails.

For files too large to stage on disk, design a streaming pipeline with explicit backpressure and byte limits.

## 8. Negative Tests and Interoperability

### 8.1. Missing Attachment

Create an XOP root part with `xop:Include href="cid:missing@example.org"` but no matching MIME part. Expect the message/package to be rejected at the MIME/XOP processing or attachment resolution layer. Do not invoke the business service and do not create a document record.

### 8.2. Wrong or Mismatched Content-ID

The root part points to `cid:part-a@example.org`, while the MIME part has Content-ID `part-b@example.org`. Expect the resolver not to return the wrong attachment; log the error with the correlation ID, without logging raw binary data.

### 8.3. Duplicate Content-ID

A package has multiple MIME parts with the same Content-ID. The outcome must be rejection per parser/package rules; do not allow the implementation to pick one part arbitrarily. Test with the exact MIME parser/provider used in production because duplicate identifier behavior can vary.

### 8.4. Truncated Attachment or Stream Failure

Send a MIME part shorter than declared/expected or cause the input stream to throw an `IOException` mid-transfer. Expect:

- No document committed.
- Digest/length never treated as passing.
- Temporary files/streams closed and cleaned up.
- SOAP Fault/transport error classified properly.
- Client does not blindly retry a side-effect command if the outcome is undetermined.

### 8.5. Wrong MIME Type

The client declares `application/pdf` yet sends PNG bytes, ZIP bytes, or arbitrary content. The server must not rely solely on the `Content-Type` header for identification. Check actual file signatures/parsers, type allowlists, and scanner policies.

### 8.6. Empty Binary Data

Whether a 0-byte attachment is valid must be defined by the business contract. Test separately:

- Absent element.
- `xsi:nil`.
- Empty Base64/0-byte binary part.
- Attachment part present but empty.

Do not automatically treat these four states as equivalent.

### 8.7. Payload Exceeding Quota

Test sizes:

- Just below the limit.
- At the exact limit.
- One byte over the limit.
- Multiple attachments in one request whose total package exceeds the limit.
- Excessive MIME headers/parts even when each attachment is small.

Limits across the reverse proxy, servlet/container, SOAP parser, attachment cache, application stream, and storage must align. If the proxy limit is lower than the app's, the server might never get to return a SOAP Fault.

### 8.8. Unreferenced MIME Part

The package contains an extra attachment not referenced in any `xop:Include`. Per policy/profile, reject or ignore in a controlled manner; do not automatically save every part to business storage just because it appears in the multipart body. Cap total part count and total bytes to prevent resource exhaustion.

### 8.9. Content-ID Injection and URI Handling

Never use CID as a filesystem path or for arbitrary URL access. CID is strictly an identifier within the package. Do not open network connections or access files based on arbitrary `href` values; the XOP resolver must restrict scope to MIME parts inside the package.

### 8.10. Interoperability with Cross-Platform SOAP Stacks

Test in at least both directions:

| Sender | Receiver | What to Verify |
| --- | --- | --- |
| Spring-WS/JAXB | .NET/WCF or partner stack | XOP package, media type, CID, SOAP version, content bytes |
| .NET/WCF or partner stack | Spring-WS/JAXB | JAXB `DataHandler`, CID resolution, content type, digest |
| Spring-WS/SAAJ | Spring-WS/AXIOM | MIME serialization, attachment streaming/cache |
| MTOM enabled | Client supporting only inline Base64 | Negotiated/fallback behavior; do not assume automatic compatibility |

Do not only test a Spring client calling a Spring server running the same runtime; identical implementations can share a wrong assumption and still pass.

## 9. WS-Security, Signatures, and Attachment Integrity

MTOM optimizes how binary content is serialized. It does not authenticate the sender, encrypt files, or protect content from tampering after storage.

### 9.1. Distinguishing Protection Layers

| Mechanism | Protects | Does Not Automatically Guarantee |
| --- | --- | --- |
| TLS | Network hop confidentiality/integrity and server authentication (mTLS can authenticate client) | File remains intact after storage/forwarding; business sender identity across intermediaries |
| WS-Security XML Signature | Integrity/authenticity of SOAP parts/attachments signed under the matching profile/transform | Every MIME part or metadata is signed unless included in signed references |
| WS-Security Encryption | Confidentiality of SOAP parts/attachments encrypted under the matching profile | File type authorization, malware scanning, retention |
| SHA-256 field | Byte digest comparison per contract | Trusted origin if the digest can also be modified |
| Antivirus/content inspection | Detects malicious content per scanner | Binary transport was untampered |
| MTOM/XOP | Efficient binary packaging preserving XML Infoset equivalence | Checksum, signature, authentication |

### 9.2. XML Signature with XOP Requires a Compatible Profile

An XOP package has a root XML part and MIME parts. An XML Signature over the SOAP Infoset does not implicitly protect every packaging detail, such as reordering unreferenced MIME parts or altering metadata outside the signed infoset. When signing attachment content, both parties must agree on a WS-Security Attachment Profile/transform and test interoperability.

Do not assume enabling `Wss4jSecurityInterceptor` signs every attachment using the exact profile required by the partner. Verify configured signed parts, attachment transforms, digest/signature algorithms, and runtime behavior with the real client stack.

### 9.3. The Digest Must Be Protected

If the SOAP Body contains:

```xml
<doc:sha256>...</doc:sha256>
```

then the digest field must lie within the SOAP portion protected by the security profile. If an attacker can alter both the attachment and the digest, comparison still passes. You can use XML Signature over the Body containing the digest, a detached signature, or an agreed digital signature binding the digest to sender identity.

### 9.4. Do Not Trust Client-Declared MIME Metadata

The following details can be spoofed:

- `Content-Type`.
- File name.
- Extensions like `.pdf`, `.png`, `.docx`.
- Claimed file size.
- Digest if unprotected.
- Content-ID if the request package is unverified.

The server must:

1. Enforce max bytes while streaming, not merely trusting `Content-Length`.
2. Validate MIME type against an allowlist and inspect magic bytes/actual parser results.
3. Scan for malware per policy and quarantine suspicious files.
4. Normalize/sanitize file names on storage; never use them as filesystem paths.
5. Store measured digest/length and link them to the document ID.
6. Publish the file only after scan/validation succeed.

### 9.5. XXE, ZIP Bombs, and File Parsers

MTOM does not automatically make XML or binary data safe:

- XML parsers must block external entities/DTDs per application security policy.
- ZIP/DOCX/JAR or compressed files must limit expansion ratio, entry count, and total expanded bytes.
- PDF/image parsers need timeouts and sandboxing/quarantine if required by the threat model.
- Never open attachments using client-supplied URLs/paths.
- Enforce quotas on MIME part count and attachment count per request.

## 10. Streaming, Caching, and Resource Management

### 10.1. SAAJ Can Hold the Entire SOAP Message in Memory

SAAJ is DOM-based. When using `SaajSoapMessageFactory`, messages may be stored in memory; large files and high concurrency can create significant heap pressure.

If large payloads are needed, consider `AxiomSoapMessageFactory`/AXIOM StAX and attachment caching. AXIOM provides options such as `payloadCaching` and `attachmentCaching`; exact configuration depends on the use case and Spring-WS version.

### 10.2. payloadCaching=false Has Side Effects

`AxiomSoapMessageFactory` can read the SOAP Body directly from the input stream when `payloadCaching=false`. This can make the payload single-read. If endpoint mapping, `PayloadValidatingInterceptor`, logging interceptors, or custom preprocessing consume the stream before the endpoint, downstream steps may no longer be able to read the payload.

Before enabling:

- Identify whether endpoint mappings read the payload.
- Check which interceptors read/log/validate the payload.
- Do not run multiple consumers over the same one-shot stream.
- Test actual requests/responses through all interceptors.

### 10.3. Caching Attachments to Disk

AXIOM can cache large attachments to disk via `attachmentCaching`; `attachmentCacheDir` can specify the cache directory. If enabled:

- Choose a dedicated directory with tight filesystem permissions and disk quota.
- Never use a public/webroot directory.
- Delete temporary files when message processing finishes or fails.
- Run a cleanup job for crashed/orphan files.
- Monitor disk pressure and I/O latency.
- Protect sensitive data at rest (filesystem permissions/encryption per policy).

`attachmentCacheThreshold` controls the attachment size threshold cached to disk; Spring-WS 4.1.4 defaults to 4 KB when attachment caching is enabled. Optimal values depend on disk throughput, heap budget, and file size distribution.

### 10.4. Calculating Memory Budgets

Example with 20 concurrent requests, 25 MB per file:

| Processing Approach | Risk |
| --- | --- |
| Inline Base64 String + DOM + `byte[]` + service copy | Multiple copies; heap can far exceed 500 MB |
| `DataHandler` + streaming + disk staging | Reduces heap, increases disk I/O and lifecycle complexity |
| Axiom streaming while an interceptor caches payload | Can accidentally re-materialize data |
| Async queue storing staging files | Improves durability/decoupling but requires retry, cleanup, and duplicate management |

These are qualitative examples, not fixed memory multipliers. Measure heap, allocations, GC pauses, and throughput with file sizes and concurrency close to production.

### 10.5. Backpressure and Cancellation

If a client disconnects mid-upload, the server should not keep reading/storing indefinitely when the transport signals cancellation. The system needs:

- Stream read timeouts and request deadlines.
- Cancellation of staging operations on request cancel where possible.
- Concurrency limits scaled by file size.
- Avoid opening all file streams simultaneously.
- Close streams/attachments/resources in every exception branch.
- Return clear business status if the file was saved but the response was lost.

### 10.6. Upload Retries and Idempotency

A client timeout does not prove the server did not save the file. Retrying can create duplicate records/files. Use a stable `documentId`/upload idempotency key and server-side deduplication:

```text
Upload request key: tenant-42/DOC-100/version-3
Expected digest: 8d...
Received digest: 8d...

If same key + same digest:
  return existing result

If same key + different digest:
  reject conflict; do not silently overwrite
```

This rule is a business contract. Never use `Content-ID` as an idempotency key.

## 11. Observability and Operations

### 11.1. Recommended Metrics

```text
soap_mtom_requests_total{operation,outcome}
soap_mtom_attachments_total{operation}
soap_mtom_bytes_received_total{operation}
soap_mtom_digest_mismatch_total{operation}
soap_mtom_attachment_rejected_total{reason}
soap_mtom_processing_seconds{operation}
soap_mtom_staging_bytes{storage}
soap_mtom_cleanup_failures_total
```

Do not use `Content-ID`, file name, document ID, tenant ID, or raw digest as metric labels due to cardinality and sensitivity. Use bounded aggregate labels.

### 11.2. Structured Logs Without Bytes

```text
event=SOAP_MTM_UPLOAD
operation=UploadDocument
requestId=req-100
documentId=DOC-100
soapVersion=1.2
receivedBytes=18874368
receivedSha256=8d... (redacted/truncated by policy)
declaredContentType=application/pdf
detectedContentType=application/pdf
validation=PASS
scan=PASS
outcome=STORED
durationMs=...
```

Raw digests may be treated as file-related metadata; log strictly per policy—typically full digests can reside in access-controlled audit records while application logs display only a prefix or correlation reference.

Never log full MIME multipart bodies, raw Base64, attachment bytes, SOAP Security headers, or full file names containing PII.

### 11.3. Operational Alerts

Monitor:

- Increasing digest mismatch rates.
- Attachment resolution failures.
- Unusual spikes in over-quota/negative triggers.
- Disk cache/staging storage nearing capacity.
- Cleanup job failures/growing orphan attachments.
- P95/P99 upload latency and SOAP timeouts.
- GC pauses/heap pressure under large uploads.
- Virus scanner timeouts/failures.
- Partner interoperability failures after SOAP stack upgrades.

## 12. Troubleshooting MTOM

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| JAXB marshals inline Base64 instead of MTOM | `mtomEnabled` not enabled or field binding not optimizable | `Jaxb2Marshaller`, `@XmlMimeType`, generated model |
| `DataHandler` bound as unsupported type | Activation/JAXB namespace mismatch or missing model in context | `jakarta.activation` vs `javax.activation`, runtime dependencies |
| `xop:Include` appears but part is missing | Attachment marshalling/package writer error or truncated message | Capture raw multipart, CID mapping, SAAJ/Axiom |
| Server fails to resolve CID | `href` and `Content-ID` mismatch | MIME parser, normalized CID, package capture |
| SAAJ message consumes excessive heap | DOM holds message/attachment in memory | Heap dump, file size, concurrency, staging |
| AXIOM payload empty when later interceptor runs | `payloadCaching=false`, stream already consumed | Endpoint mapping/interceptor ordering |
| Attachment cache fills disk | Cleanup error, crash/orphan files, missing quota | Cache directory, temp file lifecycle, cleanup metrics |
| Digest mismatch | Truncation, wrong CID, transform/encoding mismatch, or different file | Compare raw bytes, length, MIME decode, SHA-256 |
| `Content-Type` mismatch | Client declared wrong metadata or provider mapping dropped media type | XSD XML MIME annotation, `DataHandler.getContentType()`, MIME headers |
| .NET partner cannot read file | MTOM policy/version/binding mismatch | Interop capture, SOAP version, WSDL/profile, attachment part |
| Small tests pass, large files fail | Size limits, threshold, memory/disk, timeouts | Proxy/container limits, heap, cache, stream timeouts |
| SOAP body valid but file invalid | XSD checks only structure/Base64 type, not file semantics | Magic bytes, file parser, antivirus/content scan |
| Signature verification fails with MTOM enabled | Attachment transform/signed parts misaligned | WS-Security attachment profile, canonicalization, WSS4J config |
| Retries create duplicate files | Client timeout after server commit, missing idempotency | Upload key, digest persistence, status lookup |
| HTTP 413/connection reset with no SOAP Fault | Proxy/container rejected before SOAP message factory | Reverse proxy, servlet limits, request size config |

### 12.1. Investigation Order

```text
1. Does the client marshaller have MTOM enabled and the right model binding?
2. Is the request actually multipart/related?
3. Is the root part XOP XML with the right SOAP version/type?
4. Does every xop:Include CID have a matching MIME part?
5. Can the SOAP message factory reconstruct the attachment?
6. Can the DataHandler/stream be opened and read completely?
7. Do received length and SHA-256 match the source?
8. Do content type/file scan/schema/security pass?
9. Is the server commit idempotent with proper cleanup?
```

Do not rush to disable validation/security before identifying the first failing layer.

## 13. Practice Exercises with Answers

### Exercise 1. Does MTOM change the XSD type?

The XSD field `content` is `xs:base64Binary`. When sent with MTOM, the wire XML contains `xop:Include`.

**Answer:** No. XOP is an optimized serialization of the XML Infoset. Conceptually, the element still represents the equivalent Base64 content per the contract; the MIME part carries the corresponding octets.

### Exercise 2. Are MTOM and SOAP with Attachments the same?

**Answer:** No. Both may use MIME multipart, but MTOM uses XOP to replace Base64 content in the XML Infoset with `xop:Include`, preserving the XML semantics of `base64Binary`. SwA uses attachments under different profiles/mechanisms.

### Exercise 3. Why does inline Base64 enlarge messages?

**Answer:** Base64 encodes 3 bytes into 4 characters, expanding size by roughly 33% before XML overhead. Parsers/JAXB/`String`/DOM can also create additional in-memory copies.

### Exercise 4. How does xop:Include reference an attachment?

**Answer:** Via the `href` attribute, typically a `cid:...` URI pointing to the `Content-ID` of the matching MIME part. CID is not a document ID or checksum.

### Exercise 5. Is xmime:expectedContentTypes the actual Content-Type?

**Answer:** No. It is a schema annotation indicating expected MIME types for binding/tooling. The MIME part still carries an actual `Content-Type` header; the application must verify the type against the contract and actual content.

### Exercise 6. Which Java type does JAXB use for binary?

**Answer:** It depends on the binding/schema/runtime. It may be `byte[]`, `DataHandler`, `Image`, `Source`, or another type depending on MIME annotations/customizations. Inspect generated sources and test at runtime.

### Exercise 7. Does DataHandler automatically enable MTOM?

**Answer:** No. `DataHandler` is a data abstraction; `Jaxb2Marshaller.setMtomEnabled(true)` is what enables MTOM processing in Spring's OXM marshaller. Message factory/transport support is also required.

### Exercise 8. What is the default for mtomEnabled?

**Answer:** Spring Framework's `Jaxb2Marshaller` defaults to `false`. Enable it explicitly in configuration and verify the MIME package.

### Exercise 9. Why choose DataHandler for large files?

**Answer:** It operates via `DataSource`/`InputStream`, allowing stream-based processing depending on the implementation. `byte[]` forces the entire file into memory and can increase heap pressure.

### Exercise 10. Does Content-Type application/pdf prove a file is a PDF?

**Answer:** No. That is sender-declared metadata. The server must inspect magic bytes/run a real parser and scan per policy.

### Exercise 11. Can an attachment Content-ID serve as a storage key?

**Answer:** It should not. CID only identifies a MIME part inside a package and can change on every transmission. Use a stable business document ID/idempotency key.

### Exercise 12. Is checking length enough to verify integrity?

**Answer:** No. Two different files can have the same byte length. Compare SHA-256 of the source bytes against the received bytes, and verify metadata.

### Exercise 13. Does a digest field need to be signed?

**Answer:** If the digest is used as proof of integrity/origin, protect the digest with WS-Security/XML Signature or a trusted signature mechanism. If an attacker can alter both the file and the digest, comparison still passes.

### Exercise 14. Does TLS replace application-level SHA-256?

**Answer:** No. TLS protects data on the channel/hop in transit; an application digest verifies the file after parsing, storage, or forwarding per the contract.

### Exercise 15. Why does testing MTOM require a real HTTP server?

**Answer:** JAXB unit tests only check binding. Mock clients can test marshallers/request expectations, but do not prove MIME multipart over sockets, servlets/containers, proxies, TLS, or partner stacks. Real integration tests are needed.

### Exercise 16. Should you assert literal MIME boundaries and CIDs?

**Answer:** No. The runtime usually generates them. Assert `multipart/related`, root part, `xop:Include` `href` matching an existing part, bytes, and metadata. Do not depend on random generated values.

### Exercise 17. Attachment missing while xop:Include is present

**Answer:** Reject during MIME/XOP attachment resolution, do not invoke the business service, and do not commit any record. Log the correlation ID, not the bytes.

### Exercise 18. Why might AXIOM payloadCaching=false break tests?

**Answer:** The payload may be readable only once. Endpoint mapping/interceptors/logging/validation might consume the stream before the endpoint. Check ordering and avoid multiple consumers reading the same one-shot stream.

### Exercise 19. How do SAAJ and AXIOM differ for large payloads?

**Answer:** SAAJ is DOM-based and can hold messages in memory. AXIOM uses StAX/pull processing and can be better suited for streaming/caching, though the pipeline as a whole can still materialize bytes.

### Exercise 20. Does a client upload timeout mean the server did not save the file?

**Answer:** No. The server may have received and committed the file while the response was lost. Use an idempotency key, digest, and status lookup; do not blindly retry and create duplicate records.

### Exercise 21. Why not use the file name as a filesystem path?

**Answer:** Client-supplied file names can contain path traversal, control characters, or collisions. Sanitize them and generate a separate server-side storage key.

### Exercise 22. Can a MIME attachment be a ZIP bomb?

**Answer:** Yes. Bound transmitted bytes, expanded bytes/ratio, entry count, and parser duration; scan/sandbox according to the threat model.

### Exercise 23. If WS-Security signs the SOAP Body, are attachments guaranteed to be signed?

**Answer:** No. You must configure/verify attachment transforms and signed references under a profile supported by both SOAP stacks. Never assume every MIME part is protected by default.

### Exercise 24. When can inline Base64 be used instead of MTOM?

**Answer:** Small files, clients/partners that do not support MTOM, or contracts/profiles requiring inline data. Base the decision on size, memory budget, interoperability, and SLA; no single threshold fits every stack.

## 14. Production Acceptance Checklist

| Category | Verification Question |
| --- | --- |
| Contract | Does the XSD have `xs:base64Binary` and appropriate XML MIME annotations? |
| SOAP version | Are SOAP 1.1/1.2 and WSDL bindings aligned? |
| MTOM enablement | Does the JAXB marshaller have `mtomEnabled` turned on where needed on client/server? |
| JAXB mapping | Is the generated model `DataHandler`/`byte[]` or custom binding; have generated sources been inspected? |
| Message factory | Do SAAJ/AXIOM/providers support attachments; are dependency versions aligned? |
| MIME package | Do multipart root part, `type`/`start-info`, `Content-ID`, and attachment parts match the profile? |
| XOP | Are `xop:Include` QName/`href` and MIME part mappings verified? |
| Partner compatibility | Has bidirectional sending/receiving been tested with the partner SOAP stack, not just same-vendor stacks? |
| Binary integrity | Do received length and SHA-256 match the source bytes? |
| Digest contract | Are algorithm, representation, and byte scope defined? |
| Signature | If needed, are digest/headers/body/attachments signed per the WS-Security profile? |
| Encryption | Do attachments require encryption at rest/in transit or XML Encryption? |
| Content-Type | Allowlist + file signature/parser validation; not trusting headers alone? |
| Size quotas | Are max attachment bytes, total package bytes, part count, and concurrency enforced? |
| Parser security | Are XXE/DTD and XML parser limits configured? |
| File security | Malware scan, archive expansion limits, parser timeouts/sandboxing? |
| Streaming | No accidental multi-copy materialization; backpressure/timeouts in place? |
| Temp storage | Disk cache/staging quota, permissions, cleanup, and encryption? |
| Retry | Are document ID/idempotency key and duplicate handling clear? |
| Transaction | Is the document never published/committed before digest/scan/validation pass? |
| Logging | No raw multipart, Base64, file bytes, secrets, or PII logged? |
| Metrics | Bytes, digest mismatches, failed attachments, staging usage, and latency? |
| Negative tests | Missing CID, duplicate CID, truncation, wrong type, and over-quota tested? |
| Fault handling | Are Fault/transport outcomes and client retry semantics defined? |
| Operations | Runbook, cleanup, disk alerts, scanner failures, rollback, and reprocessing? |

### 14.1. Minimal Test Matrix Template

```text
Happy path:
  small binary / large binary
  PDF / PNG / supported media types
  MTOM request / MTOM response
  DataHandler / byte[] binding where applicable

Integrity:
  exact length
  exact SHA-256
  wrong digest
  truncated stream

Package:
  valid XOP href/CID
  missing CID
  duplicate Content-ID
  extra unreferenced part
  malformed multipart boundary

Security/limits:
  wrong MIME type
  over-size attachment
  too many parts
  malicious archive
  invalid signature / unsigned required part

Interoperability:
  Spring -> partner stack
  partner stack -> Spring
  SOAP 1.1/1.2 as contracted
```

## 15. Summary

MTOM/XOP is an optimization mechanism for transferring binary content in SOAP:

- The XSD contract still uses `xs:base64Binary`; XOP replaces lexical Base64 in XML with `xop:Include` and separate MIME parts.
- `xmime:expectedContentTypes` and `xmime:contentType` assist in describing MIME data; they do not validate file contents on their own.
- JAXB can bind binary data to `DataHandler` or `byte[]`; `DataHandler`/streams help avoid materializing large files, whereas `byte[]` is simple to use but consumes heap.
- Spring Framework's `Jaxb2Marshaller` disables MTOM by default; configure `setMtomEnabled(true)` and verify message factory/transport on both ends.
- SAAJ/DOM and AXIOM/StAX have memory/streaming trade-offs; interceptors, validation, logging, and business code can still read entire payloads into memory.
- MIME packages must be checked for root part, `Content-ID`, XOP `href`, and attachment bytes; do not depend on random boundaries/CIDs.
- Integrity requires length + SHA-256 on actual bytes, and the digest itself must be protected if used as proof of origin.
- TLS, WS-Security signature/encryption, digests, malware scanning, and MTOM solve different problems.
- Production requires quotas, parser security, staging cleanup, idempotency, metrics, interop tests, and retry policies.

### Mental Model

```text
XSD / WSDL contract
  xs:base64Binary + XML MIME metadata
            |
            v
JAXB model (DataHandler / byte[])
            |
            v
Jaxb2Marshaller (MTOM enabled)
            |
            v
SOAP message factory + MIME package writer
            |
            v
multipart/related
  root SOAP/XOP XML + binary MIME parts
            |
            v
HTTP/TLS + WS-Security profile
            |
            v
SOAP message factory + XOP reconstruction
            |
            v
DataHandler/InputStream at endpoint
            |
            +--> length + SHA-256 + content validation
            |
            +--> malware scan + staging + commit
```

**Practical Principle:** MTOM makes transferring binary content more efficient; only testing the reconstructed bytes, digest, metadata, and business/storage outcome proves the data arrived accurately and safely.

### References

- [Spring Web Services 4.1.4 — Reference Documentation, MTOM](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/).
- [Spring-WS 4.1.4 — SaajSoapMessage API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/saaj/SaajSoapMessage.html).
- [Spring-WS 4.1.4 — AxiomSoapMessageFactory API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/axiom/AxiomSoapMessageFactory.html).
- [Spring Framework 6.2 — Jaxb2Marshaller API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html).
- [Jakarta XML Binding 4.0 Specification, Appendix G — Enhanced Binary Data Handling](https://jakarta.ee/specifications/xml-binding/4.0/jakarta-xml-binding-spec-4.0).
- [W3C — XML-binary Optimized Packaging (XOP)](https://www.w3.org/TR/xop10/).
- [W3C — SOAP Message Transmission Optimization Mechanism (MTOM)](https://www.w3.org/TR/soap12-mtom/).
- [W3C — SOAP 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).
