# Exchanging Attachments with MTOM and Validating Data Limits

> **Chapter:** Integrated Practice  
> **Technologies:** Spring Web Services (Spring-WS), contract-first SOAP, XSD/WSDL, JAXB, MTOM/XOP  
> **Practice Lab:** Build a SOAP service that receives a binary file, enforcing actual size limits and integrity before persistence.

## 1. Context and Expected Outcomes

An enterprise system needs to receive documents from partners over SOAP: the partner sends a transaction ID, file name, expected byte count, SHA-256 hash, and the PDF/image/binary payload. Embedding the entire file inside an XML element as Base64 expands the payload by roughly 33% from encoding alone, adding extra memory allocation and XML processing overhead. **MTOM (Message Transmission Optimization Mechanism)** preserves the SOAP/XML contract while packaging binary data into a separate MIME part.

After completing this lesson, you will be able to:

1. Design a contract-first XSD for an `UploadDocument` operation and generate MTOM-compatible JAXB types.
2. Distinguish `xs:base64Binary`, `DataHandler`, `xop:Include`, `Content-ID`, and binary MIME parts.
3. Configure Spring-WS so both the endpoint and the SOAP client truly marshal/unmarshal using MTOM.
4. Enforce limits at the **HTTP gateway**, **SOAP decoding layer**, and **actual stream bytes read**; verify total byte count and SHA-256 before acknowledging success.
5. Test transport behavior, limit-exceeding cases, mismatched metadata, SOAP Faults, and resource protection under concurrent requests.

**Lab policy:** maximum **5 MiB = 5,242,880 bytes** per file; maximum **8 MiB** for the entire HTTP request (including SOAP envelope, MIME headers, and binary parts). These figures are example policies only; measure real workloads and adjust consistently across layers when deploying.

## 2. How Does MTOM Package Files?

An `xs:base64Binary` field in XSD describes a **logical value** consisting of a byte sequence. With plain SOAP, that value is placed inline in XML as Base64 text. With MTOM/XOP, the wire representation can be optimized:

```text
                      HTTP POST /ws
                           |
              Content-Type: multipart/related
                           |
              +------------+-------------+
              |                          |
       MIME root part              MIME binary part
       application/xop+xml         application/octet-stream
              |                          |
        SOAP Envelope                Raw bytes
              |                          ^
      <xop:Include                  Content-ID:
       href="cid:file-1"/> --------- file-1
```

Abbreviated **SOAP 1.1 + MTOM** example (unrelated headers omitted; boundary is illustrative):

```http
POST /ws HTTP/1.1
Content-Type: multipart/related; boundary="b1"; type="application/xop+xml"; start-info="text/xml"

--b1
Content-Type: application/xop+xml; charset=UTF-8; type="text/xml"
Content-ID: <soap-root@example.test>

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:d="urn:example:documents:v1"
               xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <soap:Body>
    <d:UploadDocumentRequest>
      <d:documentId>doc-42</d:documentId>
      <d:fileName>report.pdf</d:fileName>
      <d:declaredSize>4</d:declaredSize>
      <d:sha256>...</d:sha256>
      <d:content><xop:Include href="cid:file-1@example.test"/></d:content>
    </d:UploadDocumentRequest>
  </soap:Body>
</soap:Envelope>

--b1
Content-Type: application/octet-stream
Content-ID: <file-1@example.test>
Content-Transfer-Encoding: binary

%PDF
--b1--
```

`xop:Include` points to a MIME part via `cid:`. The receiver reconstructs the logical binary value of the XML element from that part's content. On the wire, MTOM uses `multipart/related` with `application/xop+xml`; in SOAP 1.1, `start-info` is typically `text/xml`, while SOAP 1.2 uses `application/soap+xml`.

**Key distinctions:**

| Transmission Mode | SOAP Body Content | Transmitted File | What to Remember |
|---|---|---|---|
| XML-embedded Base64 | Base64 text | Inside the XML body | Expands to roughly 4/3 of raw byte size before XML overhead |
| MTOM/XOP | `xop:Include` reference | Binary MIME part | Can reduce encoding and data-copying overhead |
| Plain SwA (SOAP with Attachments) | May reference `cid:` via custom convention | MIME part | Not equivalent to MTOM's transparent optimization of `xs:base64Binary` |

MTOM **does not guarantee** end-to-end streaming, minimal RAM usage, or automatic rejection of oversized messages. MIME/SOAP parsers and libraries may buffer data before the endpoint receives `DataHandler`; enforcing request limits remains mandatory.

## 3. Contract-First Design: XSD and WSDL

The contract defines data types first, followed by JAXB generation from XSD and WSDL publication. Example `src/main/resources/xsd/documents.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:documents:v1"
           xmlns:xmime="http://www.w3.org/2005/05/xmlmime"
           targetNamespace="urn:example:documents:v1"
           elementFormDefault="qualified">

  <xs:element name="UploadDocumentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="documentId" type="xs:string"/>
        <xs:element name="fileName" type="xs:string"/>
        <xs:element name="declaredSize" type="xs:long"/>
        <xs:element name="sha256" type="xs:string"/>
        <xs:element name="content" type="xs:base64Binary"
                    xmime:expectedContentTypes="application/octet-stream"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="UploadDocumentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="documentId" type="xs:string"/>
        <xs:element name="receiptId" type="xs:string"/>
        <xs:element name="actualSize" type="xs:long"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

`xmime:expectedContentTypes` hints to JAXB/XJC tooling to map the binary element to `jakarta.activation.DataHandler` instead of forcing the application to hold a `byte[]` of the entire file. Inspect the generated code: the `content` field must be accessible via `DataHandler` or an equivalent MTOM-capable binding. If XJC emits `byte[]`, check the plugin version, XJC binding customization, and `xmime` declaration before implementing; never assume every tool generates the same type.

Illustrative JAXB field representing the content (normally **generated from XSD**, not maintained as a hand-written duplicate):

```java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlMimeType;

// Inside the generated UploadDocumentRequest JAXB class:
@XmlMimeType("application/octet-stream")
protected DataHandler content;
```

In Spring Boot/Spring-WS with the SOAP servlet mapped at `/ws/*`, example WSDL publication from XSD:

```java
@Bean(name = "documents")
DefaultWsdl11Definition documentsWsdl(XsdSchema documentsSchema) {
    DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
    wsdl.setPortTypeName("DocumentsPort");
    wsdl.setLocationUri("/ws");
    wsdl.setTargetNamespace("urn:example:documents:v1");
    wsdl.setSchema(documentsSchema);
    return wsdl;
}

@Bean
XsdSchema documentsSchema() {
    return new SimpleXsdSchema(
        new ClassPathResource("xsd/documents.xsd"));
}
```

These classes come from `org.springframework.ws.wsdl.wsdl11`, `org.springframework.xml.xsd`, and `org.springframework.core.io` respectively. Once `MessageDispatcherServlet` is registered, the example WSDL endpoint is `/ws/documents.wsdl`. This application builds on Spring-WS supporting **Jakarta JAXB/Activation** (typically Spring-WS 4+/5+); legacy `javax.*` projects must use the compatible library set without mixing namespaces.

**Contract vs. policy boundaries:** XSD specifies element names, order, types, and the logical binary value; it does not cap the byte length of a MIME part. The `5 MiB` rule, permitted file types, processing timeouts, and concurrent request limits must be enforced at the application/infrastructure layers. Nor does WSDL force every client to send MTOM: confirm MTOM support between both sides, or publish an appropriate WS-Policy if required by the integration protocol.

## 4. Configuring Spring-WS Properly for MTOM

The core building blocks are `spring-ws-core`, a JAXB runtime, Jakarta Activation, and a compatible SAAJ implementation. In a Spring Boot app, start from `spring-boot-starter-web-services` and configure JAXB/XJC in the build; let the project's BOM manage versions.

**Easy-to-miss detail:** `@EnableWs` registers default JAXB handling, but the default processor **is not guaranteed to read MTOM attachments**. Spring-WS documentation warns that `DataHandler` can yield an empty stream when an endpoint uses the default JAXB setup. You must register `MarshallingPayloadMethodProcessor` backed by `Jaxb2Marshaller(mtomEnabled=true)` ahead of the default processors.

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.endpoint.adapter.method.MarshallingPayloadMethodProcessor;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;

@Configuration
@EnableWs
public class MtomWsConfig implements WsConfigurer {

    @Bean
    public Jaxb2Marshaller mtomMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.documents.jaxb");
        marshaller.setMtomEnabled(true);
        return marshaller;
    }

    @Override
    public void addArgumentResolvers(
            List<MethodArgumentResolver> argumentResolvers) {
        argumentResolvers.add(0,
            new MarshallingPayloadMethodProcessor(mtomMarshaller()));
    }

    @Override
    public void addReturnValueHandlers(
            List<MethodReturnValueHandler> returnValueHandlers) {
        returnValueHandlers.add(0,
            new MarshallingPayloadMethodProcessor(mtomMarshaller()));
    }
}
```

`com.example.documents.jaxb` is the JAXB package generated from the XSD, including `ObjectFactory`. If XJC creates a global element backed by a **named complex type**, the generated class may carry `@XmlType` without `@XmlRootElement`. In that case, declare the endpoint parameter as `JAXBElement<UploadDocumentRequest>` (and call `.getValue()`) so the MTOM processor resolves the type properly. The XSD contract in section 3 uses **anonymous complex types** for root elements to keep the endpoint example concise.

Configure the same `marshaller` behavior on both sender and receiver; enabling MTOM on the client does not substitute for configuring the server's processor. This lab handles one request with **one binary element**; if a contract permits multiple attachments, enforce limits on each part as well as total size.

## 5. Building the File-Receiving Endpoint

The endpoint receives the JAXB object from the SOAP Body and hands `DataHandler` to a bounded storage service. The `UploadDocumentRequest` and `UploadDocumentResponse` classes in the example are generated from the XSD.

```java
import java.io.IOException;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class DocumentEndpoint {
    private static final String NS = "urn:example:documents:v1";
    private final BoundedDocumentStore store;

    public DocumentEndpoint(BoundedDocumentStore store) {
        this.store = store;
    }

    @PayloadRoot(namespace = NS, localPart = "UploadDocumentRequest")
    @ResponsePayload
    public UploadDocumentResponse upload(
            @RequestPayload UploadDocumentRequest request)
            throws IOException {

        BoundedDocumentStore.Receipt saved = store.save(
            request.getDocumentId(),
            request.getFileName(),
            request.getDeclaredSize(),
            request.getSha256(),
            request.getContent()
        );

        UploadDocumentResponse response = new UploadDocumentResponse();
        response.setDocumentId(request.getDocumentId());
        response.setReceiptId(saved.receiptId());
        response.setActualSize(saved.actualSize());
        return response;
    }
}
```

Things to keep in mind:

- Return `UploadDocumentResponse` only after the file has been fully read, verified, and moved into permanent storage.
- Never call `getInputStream().readAllBytes()`, convert the file into `byte[]`, or log binary contents. Those operations scale memory consumption directly with file size.
- Never use the client-supplied `fileName` as the storage path. It is metadata only; the server generates the actual storage path.
- XSD validates **structure**; the endpoint/service validates **business rules** and actual content.

## 6. Measuring Actual Bytes, Verifying SHA-256, and Storing Safely

In the following example, `BoundedDocumentStore` is a Spring `@Service` using Java 17+. The storage directory is configured via `app.upload-dir`; it must already exist or be writable by the process. Temporary and final files reside on the same filesystem so `ATOMIC_MOVE` is preferred.

```java
import jakarta.activation.DataHandler;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class BoundedDocumentStore {
    public static final long MAX_FILE_BYTES = 5L * 1024 * 1024;
    private final Path uploadDir;

    public BoundedDocumentStore(
            @Value("${app.upload-dir}") String configuredDir)
            throws IOException {
        uploadDir = Path.of(configuredDir).toAbsolutePath().normalize();
        Files.createDirectories(uploadDir);
    }

    public record Receipt(String receiptId, long actualSize) {}

    public Receipt save(
            String documentId,
            String fileName,
            long declaredSize,
            String expectedSha256,
            DataHandler content) throws IOException {

        if (documentId == null ||
            !documentId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new UploadRejectedException("Invalid documentId");
        }
        // Example accepts only safe ASCII file names to keep policy simple.
        if (fileName == null ||
            !fileName.matches("[A-Za-z0-9._-]{1,128}") ||
            fileName.equals(".") || fileName.equals("..")) {
            throw new UploadRejectedException("Invalid fileName");
        }
        if (declaredSize < 0 || declaredSize > MAX_FILE_BYTES) {
            throw new UploadRejectedException("declaredSize exceeds limit");
        }
        if (expectedSha256 == null ||
            !expectedSha256.matches("[0-9a-fA-F]{64}")) {
            throw new UploadRejectedException("Invalid sha256");
        }
        if (content == null) {
            throw new UploadRejectedException("Missing file content");
        }

        Path partial = Files.createTempFile(uploadDir, "upload-", ".part");
        boolean committed = false;

        try {
            MessageDigest digest;
            try {
                digest = MessageDigest.getInstance("SHA-256");
            } catch (NoSuchAlgorithmException e) {
                throw new IllegalStateException("SHA-256 unavailable", e);
            }

            long actualSize = 0;
            try (InputStream in = content.getInputStream();
                 OutputStream out = Files.newOutputStream(partial)) {
                byte[] chunk = new byte[8192];
                int read;
                while ((read = in.read(chunk)) != -1) {
                    if (read == 0) {
                        continue;
                    }
                    // Subtract instead of adding to avoid overflow on large reads.
                    if (read > MAX_FILE_BYTES - actualSize) {
                        throw new UploadRejectedException(
                            "Actual content exceeds 5 MiB");
                    }
                    out.write(chunk, 0, read);
                    digest.update(chunk, 0, read);
                    actualSize += read;
                }
            }

            if (actualSize != declaredSize) {
                throw new UploadRejectedException(
                    "Actual size differs from declaredSize");
            }
            String actualSha256 = HexFormat.of()
                .formatHex(digest.digest());
            if (!actualSha256.equalsIgnoreCase(expectedSha256)) {
                throw new UploadRejectedException(
                    "File SHA-256 mismatch");
            }

            String receiptId = UUID.randomUUID().toString();
            Path destination = uploadDir.resolve(receiptId + ".bin");
            try {
                Files.move(partial, destination,
                    StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException e) {
                Files.move(partial, destination);
            }

            committed = true;
            return new Receipt(receiptId, actualSize);
        } finally {
            // Delete incomplete temporary content if an error or rejection occurred.
            if (!committed) {
                Files.deleteIfExists(partial);
            }
        }
    }
}
```

This example protects against oversized files **even when `declaredSize` and `Content-Length` are falsified**. For any invalid request, the `.part` file is deleted and no `receiptId` is issued. If the hash check fails, the upload must not be treated as successful even if the byte count matches.

**Limitations of this example:** the store does not address idempotency by `documentId`, digital signature verification, malware scanning, file type detection via magic bytes, per-user quotas, retention periods, or transactional coordination between a metadata DB and file storage. Production systems must add these requirements and never trust an uploaded file extension to assume the content is actually a PDF or image.

### Returning a SOAP Fault Instead of Exposing Internal Details

Sender-caused errors (oversized file, hash mismatch, invalid file name) fit SOAP 1.1 `Client` / SOAP 1.2 `Sender` faults. You can map the exception in Spring-WS:

```java
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid attachment")
public class UploadRejectedException extends RuntimeException {
    public UploadRejectedException(String detail) {
        super(detail);
    }
}
```

Register `SoapFaultAnnotationExceptionResolver` as a bean so the annotation is processed:

```java
@Bean
SoapFaultAnnotationExceptionResolver soapFaultResolver() {
    return new SoapFaultAnnotationExceptionResolver();
}
```

Import the resolver from `org.springframework.ws.soap.server.endpoint`. When detailed error codes are needed, add a contract-defined `fault detail`, while taking care not to leak filesystem paths, stack traces, or sensitive data. I/O failures while saving files are server-side errors and must be handled and logged safely on their own path.

## 7. Writing an MTOM-Enabled SOAP Client

The client also uses `Jaxb2Marshaller` with MTOM enabled, wraps the disk file in a `DataHandler`, and calls `WebServiceTemplate`. Use the exact JAXB package generated from the **same XSD contract** to guarantee matching element names and namespaces.

```java
@Bean
WebServiceTemplate documentTemplate(Jaxb2Marshaller mtomMarshaller) {
    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(mtomMarshaller);
    template.setUnmarshaller(mtomMarshaller);
    return template;
}
```

Example file-sending method (key imports: `jakarta.activation.DataHandler`, `jakarta.activation.FileDataSource`, `java.nio.file.*`, `java.security.*`, `java.util.*`, `org.springframework.ws.client.core.WebServiceTemplate`):

```java
public UploadDocumentResponse upload(
        WebServiceTemplate template, String serviceUrl, Path file)
        throws IOException {

    if (!Files.isRegularFile(file)) {
        throw new IllegalArgumentException("File does not exist");
    }
    long length = Files.size(file);
    if (length > BoundedDocumentStore.MAX_FILE_BYTES) {
        throw new IllegalArgumentException("File exceeds 5 MiB");
    }

    UploadDocumentRequest request = new UploadDocumentRequest();
    request.setDocumentId(UUID.randomUUID().toString());
    request.setFileName(file.getFileName().toString());
    request.setDeclaredSize(length);
    request.setSha256(sha256(file));

    // Keep Content-Type consistent with the xmime contract.
    DataHandler handler = new DataHandler(
        new FileDataSource(file.toFile()) {
            @Override
            public String getContentType() {
                return "application/octet-stream";
            }
        });
    request.setContent(handler);

    Object result = template.marshalSendAndReceive(serviceUrl, request);
    return (UploadDocumentResponse) result;
}

private String sha256(Path path) throws IOException {
    MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new IllegalStateException(e);
    }
    try (InputStream in =
             new DigestInputStream(Files.newInputStream(path), digest)) {
        in.transferTo(OutputStream.nullOutputStream());
    }
    return HexFormat.of().formatHex(digest.digest());
}
```

This illustrates a method inside a Java 17+ client class with the matching standard imports (`InputStream`, `OutputStream`, `DigestInputStream`, `HexFormat`, `UUID`, `Files`, `Path`). If JAXB generates root elements as `JAXBElement<T>`, wrap the request via `ObjectFactory` and call `getValue()` on the response returned by `marshalSendAndReceive`. With large files, ensure the file is not modified between computing the SHA-256 and sending; one option is taking an immutable temporary snapshot prior to both steps.

`DataHandler` does not mean the entire pipeline is always streaming. The SOAP stack may buffer MIME parts in RAM or on disk; measure real memory usage and enforce thresholds at HTTP ingress before processing.

## 8. Enforcing Data Limits at Three Distinct Layers

An endpoint-only limit is **too late** to prevent a parser from buffering an enormous request. Use defense in depth:

| Layer | Example Policy | Purpose |
|---|---|---|
| Reverse proxy / API gateway | `client_max_body_size 8m` or equivalent request-body limit | Reject **total HTTP bytes** before the SOAP servlet; also blocks requests lacking a trustworthy `Content-Length` |
| Spring-WS message factory | `maxMessageSize` if supported by your version; keep aligned with valid requests | Cap how much data the message factory accepts during SOAP decoding |
| Endpoint / store | `MAX_FILE_BYTES = 5 * 1024 * 1024`, count actual bytes, verify SHA-256 | Reject oversized **binary content**; stop forged metadata and incomplete files |

NGINX example on the service route:

```nginx
location /ws/ {
    client_max_body_size 8m;
    proxy_pass http://127.0.0.1:8080;
}
```

HTTP limits apply to the **entire request**: if a file can reach 5 MiB, leave headroom for MIME headers and the SOAP envelope. Conversely, never assume a file is valid simply because the total request is under 8 MiB. Do not rely on `spring.servlet.multipart.max-file-size` as your sole protection: that property targets Spring MVC's `multipart/form-data` uploads, whereas SOAP MTOM uses `multipart/related` handled by Spring-WS's message factory.

**Version and memory-safety note:** Spring Security Advisory dated **2026-11-19** (`CVE-2026-59349`) noted that certain older Spring-WS versions did not cap message size before parsing, risking memory exhaustion. Patched releases apply a default **10 MB** limit in the message factory and expose `maxMessageSize` configuration; this default limit differs from the lab's business file cap. Apply patches matching your deployment branch and configure parameters per your exact version's documentation. Never remove proxy limits even after patching.

Additional considerations:

- **Concurrency, timeouts, upload rate, and disk quota:** 100 concurrent requests writing 5 MiB files can temporarily consume around 500 MiB of disk, excluding SOAP stack buffers. Apply rate limits, connection timeouts, bounded worker pools, and temporary directory monitoring.
- **Total MIME parts, MIME headers, and unreferenced parts:** if the contract allows multiple binary elements, cap each part, total size, and attachment count. Configure gateways/parsers not to accept unbounded unreferenced MIME parts.
- **XML and input hygiene:** cap XML depth/entity expansion, disable external entities/DTDs when unneeded, validate XSD, and never trust `Content-Type`, `fileName`, `Content-ID`, or `declaredSize` as verified facts.
- **Integration channel security:** enforce TLS, authentication/mTLS, or WS-Security per contract; verify signatures and certificates at the appropriate layer. The SHA-256 in the body verifies integrity only against a value **supplied by the same sender**; by itself it neither authenticates identity nor replaces digital signatures.
- **Do not auto-extract on upload:** compressed archives can look small on the wire yet expand massively. If processing archives, enforce separate quotas for decompressed size and entry count.

### When Must You Explicitly Verify MTOM on the Wire?

`mtomEnabled=true` allows the marshaller to optimize eligible binary values; it does not prove every incoming request used `multipart/related`. If the contract **mandates MTOM**, inspect `Content-Type` at the HTTP layer, check XOP packaging in a compatible message factory/interceptor, and verify `cid:` references resolve to actual MIME parts. Do not test this merely by reading `DataHandler`, since inline Base64 binary data is decoded by JAXB into the exact same logical type.

## 9. Integration Test Scenarios

Prepare an MTOM-enabled SOAP client (Spring-WS `WebServiceTemplate`, SoapUI, or equivalent tooling). For success cases, verify not only the SOAP response but also the **stored bytes**, **file size**, **digest**, and **wire format**.

| Scenario | Input Sent | Expected Outcome |
|---|---|---|
| Empty file | 0 bytes, SHA-256 of empty, `declaredSize=0` | Accepted if policy allows empty files; stored file is 0 bytes |
| Small file | 4 bytes, matching metadata and SHA | SOAP response carries `receiptId`; stored file matches byte-for-byte |
| At the limit | 5,242,880 bytes | Succeeds as long as total request remains under HTTP limit |
| Exceeds by 1 byte | 5,242,881 bytes, honestly declared | Business-layer SOAP `Client` fault; no completed file left |
| Under-declared size | 5 MiB + 1 byte with `declaredSize=1` | Caught while reading stream, rejected, `.part` cleaned up |
| Over-declared size | 1 KiB actual, declared 2 KiB | Rejected after reading; no receipt created |
| Wrong SHA-256 | 1 KiB, valid hex string but wrong digest | Rejected; temporary data deleted |
| Invalid file name | `../a.pdf`, `..\a.pdf`, or absolute path | SOAP `Client` fault; nothing written outside upload-dir |
| Missing file | XML omits `content` or MIME CID missing | Schema/MIME/SOAP error; no receipt created |
| MTOM enabled on client only | Client sends XOP, server uses default JAXB processor | Test catches empty attachment bug; fix server configuration |
| Inline Base64 sent | Same byte values without MIME part | Handled per integration policy; reject if MTOM is mandatory |
| HTTP request over 8 MiB | Large MIME or total XML | Gateway rejects request (typically HTTP 413) before endpoint |
| Two concurrent requests | Two valid files, distinct `documentId`s | Contents never mixed; two separate receipts, no leftover temp files |
| Connection dropped mid-upload | Stream aborted abruptly | Success not acknowledged; no partial file promoted |

How to verify **true MTOM** on the wire:

1. Use the client to send a file with known content and capture the HTTP request in a test environment using dummy data.
2. Confirm `Content-Type: multipart/related` with `type="application/xop+xml"`.
3. In the root XML, check for `xop:Include href="cid:..."`; among MIME parts, locate the matching `Content-ID` and `Content-Type: application/octet-stream`.
4. Read the file saved by the server and compute SHA-256 independently. Compare against the digest sent in the request and the client's original bytes.
5. Toggle `setMtomEnabled(true)` off to observe the wire difference; never treat a passing round-trip alone as sufficient proof that MTOM is active.

In automated test suites, separate **service tests** (bytes, hashing, validation) from **real transport tests** (HTTP multipart MIME/XOP), because some Spring-WS mocks bypass actual wire serialization.

## 10. Troubleshooting Common Failures

| Symptom | Likely Cause to Inspect | Resolution |
|---|---|---|
| `DataHandler` present but `InputStream` is empty | `@EnableWs` default JAXB processor ran ahead of the MTOM processor | Register MTOM-enabled `MarshallingPayloadMethodProcessor` at index 0 |
| `content` field generated as `byte[]` | JAXB/XJC ignored `xmime:expectedContentTypes` or binding is wrong | Check XSD, codegen plugin, and `DataHandler` mapping |
| WSDL is correct yet client still sends Base64 | Client MTOM disabled, or library did not optimize the supplied data | Inspect client marshaller and capture the wire request |
| HTTP 413 even though file is under 5 MiB | Total SOAP/MIME exceeded `8m`, or another gateway has a lower cap | Measure total request bytes and align thresholds deliberately |
| `Content-ID` mismatch | Broken/mismatched `cid:` reference from MIME tooling | Inspect raw MIME parts and serializer behavior |
| Unclear SOAP Fault | Failure in parser, schema, business validation, or disk I/O | Trace logs with request ID, error class, and byte count; never log binary payloads |
| Disk full or leftover `.part` files | Temporary data not cleaned up, wrong filesystem for temp files, weak quotas/timeouts | Clean up in `finally`, run orphan-file sweep jobs, monitor quotas |

## 11. Practice Completion Criteria

This lab is complete when you have a contract-first SOAP service with a stable XSD/WSDL; JAXB generates proper binary types; server and client use MTOM correctly; wire captures show MIME/XOP packaging; stored files match the originals byte-for-byte and are acknowledged only after verifying byte count + SHA-256. Over-limit requests must be blocked at the right layer with no finalized files left behind; aborted uploads must leave no partial files. Finally, thresholds across the gateway, message factory, service, disk quota, and concurrency controls must remain aligned in deployment.

### Reference Documentation

- [Spring Web Services Reference — MTOM](https://docs.spring.io/spring-ws/docs/current/reference/html/#_mtom): configuring `Jaxb2Marshaller`, `MarshallingPayloadMethodProcessor`, and the default JAXB processor caveat.
- [Spring Framework — `Jaxb2Marshaller`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html): `setMtomEnabled` and JAXB mapping.
- [W3C — SOAP Message Transmission Optimization Mechanism](https://www.w3.org/TR/soap12-mtom/): MTOM/XOP specification; [SOAP 1.1 Binding for MTOM](https://www.w3.org/submissions/soap11mtom10/).
- [W3C — XML-binary Optimized Packaging](https://www.w3.org/TR/xop10/): `xop:Include`, MIME parts, and CID references.
- [Spring Security Advisory — CVE-2026-59349 (2026-11-19)](https://spring.io/security/cve-2026-59349/): message size limits prior to SOAP parsing and patched branches.
