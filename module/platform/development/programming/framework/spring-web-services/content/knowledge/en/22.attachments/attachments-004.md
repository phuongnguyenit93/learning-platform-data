# MimeMessage, Attachment, and Accessing Attachments

In many enterprise SOAP services, exchanged data goes beyond plain text fields in XML. Systems often need to transmit **PDF invoices**, supporting document images, scanned files, digital signature blobs, or large binary documents alongside a request. Converting every byte to Base64 and embedding it directly in the SOAP Body bloats the XML, hurts readability, and can consume extra memory and encoding/decoding CPU time. An alternative is packaging the **SOAP message with MIME attachments**, keeping XML for the request metadata while carrying binary data in separate parts of the same message.

Spring Web Services (Spring-WS) models a message capable of carrying attachments via **`org.springframework.ws.mime.MimeMessage`** and each individual part via **`org.springframework.ws.mime.Attachment`**. Understanding these two APIs allows SOAP clients and endpoints to add, list, find, and read attachments without manually parsing `multipart/related` boundaries.

This lesson belongs to the **Attachments** chapter of the **SPRING_WEB_SERVICES** module, within the context of **contract-first** SOAP development using XSD/WSDL, JAXB/Spring OXM, endpoints, SOAP clients, interceptors, SOAP Faults, XML security, WS-Security, certificates, and enterprise interoperability testing. The focus is **`MimeMessage`, `Attachment`, and accessing attachment content**, while distinguishing them from MTOM/XOP, managing stream lifecycles, and securing binary data.

Examples use Java 17+, Jakarta-based Spring-WS, and SOAP 1.1 over HTTP. URIs, document IDs, and file policies are illustrative; always align with your partner's XSD/WSDL and integration contract.

## 1. Why Does SOAP Need an Attachment Mechanism?

Consider an `UploadDocument` operation:

```text
Application A                                   Service B
─────────────                                   ─────────
UploadDocumentRequest
  documentId = DOC-1001
  contentType = application/pdf
  attachmentRef = cid:doc-...@files.example.org
       │
       └─ MIME attachment: actual PDF bytes ──► Store document
                                                 │
UploadDocumentResponse  ◄────────────────────────┘
  accepted = true
```

The SOAP Body describes **which document**, its content type, and how it links to the file; the attachment holds the **actual bytes**. This keeps metadata XSD-compliant without turning the file into a gigantic XML text node.

Three common approaches:

| Approach | Where is binary data located? | Strengths | Notes |
| --- | --- | --- | --- |
| Inline Base64 | `xs:base64Binary` text inside the SOAP Body | Easy to package as a single XML document | Base64 expands size by ~1/3, requires encoding/decoding, and may increase memory usage |
| **SOAP with Attachments (SwA)** | Independent MIME parts; Body can reference them via `cid:` | Separates metadata and file; supports multi-part transfers | Requires agreement on Content-ID linking, MIME types, and error handling |
| **MTOM/XOP** | Binary optimized into MIME parts; XOP uses `xop:Include` | Preserves the `base64Binary` XML Infoset while transmitting binary more efficiently | Requires marshaller/message factory and proper MTOM support on both sides |

**SwA and MTOM are not synonymous.** Both can use MIME multipart, but their XML relationship, packaging rules, and JAXB support differ. A service supporting SwA does not automatically support MTOM.

## 2. What Does an Actual MIME Message Look Like?

Over HTTP, a SOAP message carrying attachments typically uses `multipart/related`. One part is the SOAP Envelope (root part), and subsequent parts carry binary documents.

```text
HTTP POST /soap/documents
Content-Type: multipart/related;
  type="text/xml";
  boundary="MIME_BOUNDARY_42";
  start="<root-envelope@example.org>"

--MIME_BOUNDARY_42
Content-Type: text/xml; charset=utf-8
Content-ID: <root-envelope@example.org>

<soap:Envelope ...>
  <soap:Body>
    <d:UploadDocumentRequest>
      <d:documentId>DOC-1001</d:documentId>
      <d:attachmentRef>cid:doc-1001@files.example.org</d:attachmentRef>
    </d:UploadDocumentRequest>
  </soap:Body>
</soap:Envelope>

--MIME_BOUNDARY_42
Content-Type: application/pdf
Content-ID: <doc-1001@files.example.org>
Content-Transfer-Encoding: binary

%PDF-... [actual binary bytes]
--MIME_BOUNDARY_42--
```

**This is a text illustration, not a byte-for-byte HTTP wire dump:** in a real message, MIME boundaries use CRLF and the PDF section holds raw binary bytes. A compliant MIME parser must handle encodings, MIME headers, boundaries, and part ordering; never split bodies manually by searching for `--MIME_BOUNDARY_42`.

Components:

| Concept | Role |
| --- | --- |
| `multipart/related` | Packages multiple MIME parts into one related unit |
| Root MIME part | Carries the SOAP Envelope and XML message metadata |
| Attachment MIME part | Carries binary documents or other media |
| `Content-ID` | Identifies a MIME part inside the package |
| `cid:...` | URI referencing a MIME part by its Content-ID |
| Part `Content-Type` | Declares the content type, e.g., `application/pdf` |
| MIME boundary | Separates parts at the MIME/transport layer |

Notice that **`Content-ID: <doc-1001@files.example.org>`** in the MIME header usually has angle brackets `<...>`, whereas the URI `cid:doc-1001@files.example.org` omits them. When matching IDs, know how your library normalizes brackets, URL escaping, and contract syntax; never compare via brittle string concatenation.

### 2.1. SOAP Headers Are Not MIME Headers

```mermaid
flowchart TB
  H["HTTP headers: Content-Type, SOAPAction..."] --> M["MIME multipart/related"]
  M --> R["Root part: SOAP Envelope"]
  M --> P["Attachment part: PDF bytes"]
  R --> SH["SOAP Header: WS-Security, metadata..."]
  R --> SB["SOAP Body: UploadDocumentRequest + cid reference"]
  P --> CI["Content-ID + Content-Type of the MIME part"]
```

A MIME part's `Content-ID` is **not** a `<Content-ID>` element inside the SOAP Header. Conversely, `wsse:Security` lives in the Envelope's SOAP Header, not as a file attachment. Keeping the three layers **HTTP → MIME → SOAP** distinct is vital when debugging wire formats.

## 3. What Is Spring-WS's `MimeMessage`?

In Spring-WS, `org.springframework.ws.mime.MimeMessage` is the interface for a **web-service message supporting MIME attachments**. It extends `org.springframework.ws.WebServiceMessage`, and `org.springframework.ws.soap.SoapMessage` also inherits MIME message capabilities. Concrete implementations can be SAAJ or another message factory configured by the application.

Key APIs in modern Spring-WS:

```java
import java.io.File;
import java.util.Iterator;
import jakarta.activation.DataHandler;
import org.springframework.core.io.InputStreamSource;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;

// Representative signatures for learning the API; do not redeclare the interface:
Attachment addAttachment(String contentId, File file);
Attachment addAttachment(
        String contentId,
        InputStreamSource inputStreamSource,
        String contentType);
Attachment addAttachment(
        String contentId,
        DataHandler dataHandler);

Attachment getAttachment(String contentId);
Iterator<Attachment> getAttachments();
boolean isXopPackage();
boolean convertToXopPackage();
```

**Important note:** the second overload accepts **`InputStreamSource`**, **not a raw `InputStream`**. With `InputStreamSource`, implementations may call `getInputStream()` multiple times. A single-use source violates that contract and leads to EOF errors when the framework serializes the message.

### 3.1. Two `MimeMessage` Types Easily Confused by Name

| Class/Interface | Package | Meaning |
| --- | --- | --- |
| **`MimeMessage`** | `org.springframework.ws.mime` | Spring-WS web-service message with attachments |
| `MimeMessage` | `jakarta.mail.internet` | MIME email message from Jakarta Mail |
| `Attachment` | `org.springframework.ws.mime` | An attachment on a Spring-WS MIME message |
| `DataHandler` | `jakarta.activation` | Data/media abstraction usable as an attachment source |

Do not import `jakarta.mail.internet.MimeMessage` inside a `WebServiceTemplate` callback and cast the SOAP message to an email message. Both share the MIME term but serve different roles.

### 3.2. `WebServiceMessage` and `MimeMessage`

In a client callback or endpoint you may receive a `WebServiceMessage`:

```java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.mime.MimeMessage;

void inspect(WebServiceMessage message) {
    if (!(message instanceof MimeMessage mime)) {
        throw new IllegalStateException(
                "Configured message does not support MIME attachments");
    }
    // Can now call mime.getAttachments()...
}
```

Avoid coupling to a concrete class like `SaajSoapMessage` when you only need attachment APIs; checking the interface makes swapping message factories easier. However, **support for a given attachment format** still depends on the actual message factory, SOAP version, MTOM/SwA setup, and transport.

## 4. What Does `Attachment` Represent?

A MIME part is exposed by Spring-WS as `org.springframework.ws.mime.Attachment`, with these methods:

```java
import java.io.InputStream;
import jakarta.activation.DataHandler;
import org.springframework.ws.mime.Attachment;

// Representative methods; do not redeclare the interface:
String getContentId();
String getContentType();
InputStream getInputStream();    // IOException if reading fails
DataHandler getDataHandler();
long getSize();
```

| Method | Meaning | Caveat |
| --- | --- | --- |
| `getContentId()` | ID of the MIME part | May be `null`; formatting/brackets depend on provider |
| `getContentType()` | MIME media type | Sender-declared value can be spoofed |
| `getSize()` | Size if known | May return **`-1`**; never use as the sole size gate |
| `getInputStream()` | Opens stream to read bytes | **Caller is responsible for closing the stream** when done |
| `getDataHandler()` | Data source via Jakarta Activation | Manage source data lifecycle; do not retain indefinitely |

**`Attachment#getSize()` does not prove the attachment is safe or matches its declared size.** Always cap the **actual bytes read**. For large files, never call `readAllBytes()` and hold everything in RAM.

### 4.1. What Is `DataHandler` Used For?

`jakarta.activation.DataHandler` wraps a `DataSource` exposing name, MIME type, and input/output streams. It integrates with activation/JAXB models and MTOM. However, **`DataHandler` does not automatically encrypt, validate content, scan for viruses, or enforce size limits**.

In Spring Boot 3+/Jakarta applications, avoid mixing legacy `javax.activation.DataHandler` with `jakarta.activation.DataHandler` in the same pipeline. Check JAXB runtime, SAAJ/activation providers, and versions via dependency management.

## 5. SOAP Contract for the `UploadDocument` Example

In a **manual `cid:` SwA model**, the Body can carry the document ID, MIME type, and attachment URI:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="https://example.org/documents/v1"
    xmlns:d="https://example.org/documents/v1"
    elementFormDefault="qualified">

    <xs:element name="UploadDocumentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="attachmentRef" type="xs:anyURI"/>
                <xs:element name="declaredContentType" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="UploadDocumentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

SOAP Body:

```xml
<d:UploadDocumentRequest
    xmlns:d="https://example.org/documents/v1">
    <d:documentId>DOC-1001</d:documentId>
    <d:attachmentRef>cid:doc-1001@files.example.org</d:attachmentRef>
    <d:declaredContentType>application/pdf</d:declaredContentType>
</d:UploadDocumentRequest>
```

In this XSD, `xs:anyURI` checks **XML syntactic validity**, not whether the URI points to an existing MIME part, whether Content-IDs are unique, or whether the file is a real PDF. Those are **cross-part and business validations**.

**WSDL 1.1** must still declare operation input/output, `wsdl:message`, `soap:binding`, and endpoints; if attaching files is part of the contract, specify **SwA/MTOM mode, CID conventions, part counts, media types, size limits, and error handling** in WSDL extensions/profiles/policies or integration docs. A WSDL describing only the Body XSD is insufficient for consumers to know how attachments work.

### 5.1. Contract-First Processing Flow

```mermaid
flowchart LR
  C["SOAP client"] --> M["WebServiceTemplate / MimeMessage"]
  M --> S["MIME multipart/related"]
  S --> R["Spring-WS SOAP endpoint"]
  R --> V["XSD Body + CID/media checks"]
  V --> D["Stream attachment with limits"]
  D --> B["Store file/malware scan + business rules"]
  B --> O["UploadDocumentResponse or SOAP Fault"]
```

Outcomes must stay consistent: never return `accepted=true` if the Body parsed cleanly while file persistence failed under policy. For file-storing services, design rollbacks, staging states, or compensating actions when database metadata and blob storage cannot share an atomic transaction.

## 6. Adding Attachments to a Client SOAP Request

`WebServiceTemplate` sends requests using its configured message factory and marshaller. With `marshalSendAndReceive`, JAXB writes the **SOAP Body** and a `WebServiceMessageCallback` adds the MIME attachment.

### 6.1. Example Sending a Small PDF with `ByteArrayResource`

This example targets a file **already in memory with a strictly bounded size**. `ByteArrayResource` opens a fresh `InputStream` on each read, making it safer than a pre-consumed stream.

```java
import java.util.UUID;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class DocumentSoapClient {
    private static final String SOAP_ACTION =
            "urn:example:documents:UploadDocument";
    private static final int MAX_INLINE_BYTES = 2 * 1024 * 1024;

    private final WebServiceTemplate template;
    private final String endpointUri;

    public DocumentSoapClient(
            WebServiceTemplate template, String endpointUri) {
        this.template = template;
        this.endpointUri = endpointUri;
    }

    public UploadDocumentResponse uploadPdf(
            String documentId, byte[] pdfBytes) {
        if (pdfBytes == null || pdfBytes.length == 0
                || pdfBytes.length > MAX_INLINE_BYTES) {
            throw new IllegalArgumentException("Invalid PDF size");
        }

        String contentId =
                "doc-" + UUID.randomUUID() + "@files.example.org";

        UploadDocumentRequest request = new UploadDocumentRequest();
        request.setDocumentId(documentId);
        request.setAttachmentRef("cid:" + contentId);
        request.setDeclaredContentType("application/pdf");

        Object result = template.marshalSendAndReceive(
                endpointUri,
                request,
                message -> {
                    if (!(message instanceof MimeMessage mime)) {
                        throw new IllegalStateException(
                                "MIME message support required");
                    }

                    mime.addAttachment(
                            contentId,
                            new ByteArrayResource(pdfBytes),
                            "application/pdf");

                    if (message instanceof SoapMessage soap) {
                        soap.setSoapAction(SOAP_ACTION);
                    }
                });

        if (!(result instanceof UploadDocumentResponse response)) {
            throw new IllegalStateException(
                    "Unexpected SOAP response root");
        }
        return response;
    }
}
```

`UploadDocumentRequest` and `UploadDocumentResponse` are assumed to be generated from XSD with matching JAXB roots. If JAXB emits `JAXBElement<?>`, wrap/unwrap via `ObjectFactory` per binding. `WebServiceTemplate`'s marshaller/unmarshaller and SOAP message factory must be preconfigured; `SOAPAction` must match the **actual WSDL SOAP 1.1 binding**.

**Calling `addAttachment` inside the callback does not by itself prove the partner accepts the resulting SwA message.** Verify `multipart/related`, Content-ID, media type, SOAPAction, WSDL profile, and security on the wire.

### 6.2. Mistake: Passing a Pre-Opened `InputStream`

The following **is not a supported `MimeMessage` API**:

```java
InputStream input = fileResource.getInputStream();
// mime.addAttachment(contentId, input, "application/pdf"); // Wrong overload.
```

Use an `InputStreamSource` capable of opening a fresh stream:

```java
import org.springframework.core.io.FileSystemResource;

mime.addAttachment(
        contentId,
        new FileSystemResource(trustedPdfFile),
        "application/pdf");
```

`trustedPdfFile` is an application-controlled file; this snippet sits inside a callback where `mime` and `contentId` are in scope. **The file must remain present and readable until the framework finishes serializing and sending.** Never create a temp file, register the attachment, and delete the file before the request hits the wire.

### 6.3. `addAttachment(File)` and MIME Type Detection

Spring-WS also provides this overload:

```java
mime.addAttachment(contentId, trustedPdfFile);
```

This overload may infer `Content-Type` from the filename. When temp files are named `blob-123.tmp` or carry unreliable extensions, the inferred media type may violate the contract. When a contract mandates `application/pdf`, prefer the overload taking an **explicit `contentType`**, and verify actual content separately.

### 6.4. Sending with `DataHandler`

If data is supplied via Jakarta Activation:

```java
import jakarta.activation.DataHandler;
import jakarta.activation.DataSource;

DataSource source = /* Application-controlled DataSource */;
DataHandler handler = new DataHandler(source);
mime.addAttachment(contentId, handler);
```

The `DataSource` must have an appropriate lifecycle and stream-opening behavior. Do not treat `DataHandler` as a way to bypass size limits; the serializer still reads the actual bytes.

## 7. Accessing Attachments in a Spring-WS Endpoint

An `@Endpoint` method can receive both the JAXB Body and `MessageContext`. From there, retrieve `WebServiceMessage` and require `MimeMessage` support:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.mime.MimeMessage;

MimeMessage requireMimeMessage(MessageContext context) {
    WebServiceMessage webMessage = context.getRequest();
    if (!(webMessage instanceof MimeMessage mime)) {
        throw new InvalidAttachmentException(
                "SOAP message has no MIME attachment support");
    }
    return mime;
}
```

This snippet is an illustrative helper; `InvalidAttachmentException` is a domain exception defined later. **Do not confuse `MessageContext#getRequest()` with `@RequestPayload`**: the former retrieves the whole message, while the latter maps the SOAP Body element via JAXB/XSD.

### 7.1. Iterating Over Attachments

`MimeMessage#getAttachments()` returns an `Iterator<Attachment>`:

```java
import java.util.Iterator;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;

void inspectAttachments(MimeMessage mime) {
    Iterator<Attachment> attachments = mime.getAttachments();
    while (attachments.hasNext()) {
        Attachment item = attachments.next();
        String contentId = item.getContentId();
        String contentType = item.getContentType();
        long size = item.getSize();

        // Log normalized, bounded metadata only; never log file bytes.
        // size may be -1 if unknown.
    }
}
```

There is no reason to read the whole file just to inspect attachment presence. If you only need the part referenced by a specific CID, call `getAttachment(contentId)` or iterate to verify **duplicate Content-IDs, media types, and part counts** per contract.

### 7.2. Looking Up by `Content-ID`

Direct API:

```java
Attachment item = mime.getAttachment("doc-1001@files.example.org");
if (item == null) {
    throw new InvalidAttachmentException(
            "Referenced attachment is missing");
}
```

Pass the **appropriate Content-ID**, not the raw `cid:...` URI from the Body unless the provider explicitly accepts it. Implementations can differ on angle brackets around Content-ID; test serialization and readback behavior.

If the contract requires **each CID to appear at most once**, check for duplicates while iterating attachments, because a successful `getAttachment` call does not prove there aren't extra conflicting parts.

### 7.3. Never Process Attachments After the Request Ends

Do not do this:

```java
// Anti-pattern: passing attachment/stream into a background task.
queue.submit(() -> processLater(item.getInputStream()));
```

`MimeMessage` and `Attachment` are tied to the request/message factory lifecycle. Streams may be closed, deleted, or readable only while the message is active. For async processing, **read and copy data into application-owned storage** under size limits and security policies before returning the response, then enqueue an **immutable object or storage key**. Never enqueue the raw `MessageContext` or SOAP message.

## 8. Reading Attachment Bytes with Bounded Limits

A safe technique for small documents: cap byte count before buffering in memory and **count actual bytes in the read loop**, rather than trusting `getSize()` alone.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class AttachmentBytes {
    private AttachmentBytes() { }

    public static byte[] readAtMost(
            InputStream input, long maxBytes) throws IOException {
        if (maxBytes <= 0) {
            throw new IllegalArgumentException(
                    "maxBytes must be positive");
        }

        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        long count = 0;

        int n;
        while ((n = input.read(buffer)) != -1) {
            if (n == 0) {
                continue;
            }
            if (n > maxBytes - count) {
                throw new IOException("Attachment exceeds size limit");
            }
            output.write(buffer, 0, n);
            count += n;
        }
        return output.toByteArray();
    }
}
```

`maxBytes` must be small enough for heap and concurrent workload limits, since `ByteArrayOutputStream` still **holds the entire file in memory**. This works for small files (like this lesson's 2 MiB limit). For PDFs of hundreds of MiB, **stream into a temp file or object storage using bounded chunk copies**, then run malware scans and transition storage states upon success.

Usage:

```java
final long MAX_PDF_BYTES = 2L * 1024 * 1024;

if (attachment.getSize() > MAX_PDF_BYTES) {
    throw new InvalidAttachmentException("Attachment too large");
}

byte[] pdf;
try (InputStream input = attachment.getInputStream()) {
    pdf = AttachmentBytes.readAtMost(input, MAX_PDF_BYTES);
}

if (pdf.length == 0) {
    throw new InvalidAttachmentException("Attachment is empty");
}
```

Here `attachment` is the selected `org.springframework.ws.mime.Attachment`. Spring-WS requires the caller to close the `InputStream` obtained from `getInputStream()`. When `getSize() == -1`, the size is unknown; the `readAtMost` loop still caps actual bytes read.

**Do not validate a PDF solely by checking the leading `%PDF` bytes and assume it is safe.** Content-Type, magic bytes, PDF parsing, active content inspection, antivirus/CDR, and storage isolation are distinct defense layers. Only grant view/download access after satisfying product and security policies.

## 9. Endpoint Receiving a File Referenced by CID

Example `UploadDocument` business handler:

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Iterator;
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
            "https://example.org/documents/v1";
    private static final long MAX_BYTES = 2L * 1024 * 1024;

    private final DocumentStore store;

    public DocumentEndpoint(DocumentStore store) {
        this.store = store;
    }

    @PayloadRoot(namespace = NS, localPart = "UploadDocumentRequest")
    @ResponsePayload
    public UploadDocumentResponse upload(
            @RequestPayload UploadDocumentRequest request,
            MessageContext context) throws IOException {

        if (!(context.getRequest() instanceof MimeMessage mime)) {
            throw new InvalidAttachmentException("MIME is required");
        }

        String contentId = parseSupportedCid(
                request.getAttachmentRef());
        Attachment selected = findExactlyOne(mime, contentId);

        String mediaType = selected.getContentType();
        if (mediaType == null ||
                !mediaType.split(";", 2)[0].trim()
                    .equalsIgnoreCase("application/pdf") ||
                !"application/pdf".equalsIgnoreCase(
                    request.getDeclaredContentType())) {
            throw new InvalidAttachmentException(
                    "Unsupported attachment media type");
        }

        if (selected.getSize() > MAX_BYTES) {
            throw new InvalidAttachmentException(
                    "Attachment exceeds size limit");
        }

        byte[] bytes;
        try (InputStream stream = selected.getInputStream()) {
            bytes = AttachmentBytes.readAtMost(stream, MAX_BYTES);
        }
        if (bytes.length == 0) {
            throw new InvalidAttachmentException("Empty attachment");
        }

        // Store must check authorization, scan content, and persist safely.
        store.save(request.getDocumentId(), bytes);

        UploadDocumentResponse response = new UploadDocumentResponse();
        response.setDocumentId(request.getDocumentId());
        response.setAccepted(true);
        return response;
    }

    private static String parseSupportedCid(String ref) {
        if (ref == null || !ref.startsWith("cid:")) {
            throw new InvalidAttachmentException(
                    "Expected cid: attachment reference");
        }
        String id = ref.substring(4);
        if (!id.matches(
                "doc-[0-9a-fA-F-]{36}@files[.]example[.]org")) {
            throw new InvalidAttachmentException(
                    "Unsupported attachment Content-ID");
        }
        return id;
    }

    private static Attachment findExactlyOne(
            MimeMessage mime, String wantedId) {
        Attachment selected = null;
        int matches = 0;

        Iterator<Attachment> it = mime.getAttachments();
        while (it.hasNext()) {
            Attachment part = it.next();
            String candidate = part.getContentId();
            if (candidate != null) {
                candidate = candidate.trim();
                if (candidate.startsWith("<")
                        && candidate.endsWith(">")) {
                    candidate = candidate.substring(
                            1, candidate.length() - 1);
                }
            }
            if (wantedId.equals(candidate)) {
                selected = part;
                matches++;
            }
        }

        if (matches != 1) {
            throw new InvalidAttachmentException(
                    "Exactly one referenced attachment required");
        }
        return selected;
    }
}
```

This example **restricts the CID convention to a simple application-controlled format**, matching the sample client in section 6. Do not treat that regex as a general-purpose `cid:` parser: RFC 2392 allows URI escaping and richer forms; when integrating external partners, use a compliant library/canonicalization rule without double-decoding or miscomparing IDs.

Additional project types needed:

```java
public interface DocumentStore {
    void save(String documentId, byte[] content);
}

public final class InvalidAttachmentException
        extends RuntimeException {
    public InvalidAttachmentException(String message) {
        super(message);
    }
}
```

These two `public` types belong in **two separate Java files**. `DocumentStore` is a business port requiring a real implementation; the endpoint example is not a complete storage service. In production, verify the caller is authorized for `documentId`, scan the file, prevent path traversal, coordinate metadata–blob transactions, and define rejection responses.

### 9.1. Why Check Both Body and MIME?

A sender might:

- Declare `declaredContentType=application/pdf` while the MIME part is `text/html`.
- Declare `cid:doc-A` while the attachment carries Content-ID `doc-B`.
- Send **two** MIME parts with the same Content-ID, creating ambiguity.
- Include extra unreferenced parts or exceed part quotas.
- Send a valid `Content-Type` with malicious executable bytes.

The Body's XSD **does not catch these cross-part discrepancies**. Dedicated **MIME validation + content validation + authorization** are mandatory. Policy may require exactly one attachment with zero extra parts; the snippet above verifies "exactly one referenced match", not rejecting unrelated extra parts. For strict policies, count all attachments and reject unexpected ones.

### 9.2. Never Use `getContentId()` as a Filename

`Content-ID` is a MIME identifier, not a storage path and not an approved `filename`. Never do:

```java
// Dangerous if Content-ID is client-controlled.
Path destination = uploadDirectory.resolve(
        attachment.getContentId());
```

Generate random server-side storage names, store metadata separately, and enforce canonical path and authorization checks. Never let client-supplied CIDs, MIME filenames, document IDs, or SOAP Headers directly dictate filesystem paths.

## 10. Reading Attachments from a SOAP Response on the Client

When a server returns a file attachment in the response, `marshalSendAndReceive` typically returns only the **SOAP Body** JAXB object; whether an `Attachment` is mapped automatically into that object depends on JAXB/MTOM design. If the application needs **direct access to MIME parts**, use `WebServiceTemplate#sendAndReceive` with:

1. A `WebServiceMessageCallback` building the outbound SOAP Body.
2. A `WebServiceMessageExtractor<T>` reading the **inbound SOAP message** before its lifecycle ends.

Example client receiving `DownloadDocumentResponse` and a PDF attachment:

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Iterator;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;

public final class DocumentDownloadClient {
    private static final long MAX_BYTES = 2L * 1024 * 1024;

    private final WebServiceTemplate template;
    private final Jaxb2Marshaller oxm;
    private final String endpointUri;

    public DocumentDownloadClient(
            WebServiceTemplate template,
            Jaxb2Marshaller oxm,
            String endpointUri) {
        this.template = template;
        this.oxm = oxm;
        this.endpointUri = endpointUri;
    }

    public DownloadedDocument download(DownloadDocumentRequest request) {
        return template.sendAndReceive(
                endpointUri,
                outbound -> oxm.marshal(
                        request, outbound.getPayloadResult()),
                inbound -> {
                    Object decoded = oxm.unmarshal(
                            inbound.getPayloadSource());
                    if (!(decoded instanceof DownloadDocumentResponse body)) {
                        throw new InvalidAttachmentException(
                                "Unexpected download response");
                    }
                    if (!(inbound instanceof MimeMessage mime)) {
                        throw new InvalidAttachmentException(
                                "Response does not support MIME");
                    }

                    Iterator<Attachment> it = mime.getAttachments();
                    if (!it.hasNext()) {
                        throw new InvalidAttachmentException(
                                "Missing response attachment");
                    }
                    Attachment file = it.next();
                    if (it.hasNext()) {
                        throw new InvalidAttachmentException(
                                "Unexpected extra attachment");
                    }

                    String partId = file.getContentId();
                    if (partId != null && partId.startsWith("<")
                            && partId.endsWith(">")) {
                        partId = partId.substring(1, partId.length() - 1);
                    }
                    if (partId == null || body.getAttachmentRef() == null
                            || !body.getAttachmentRef()
                                    .equals("cid:" + partId)) {
                        throw new InvalidAttachmentException(
                                "Response CID does not match MIME part");
                    }

                    if (file.getSize() > MAX_BYTES) {
                        throw new InvalidAttachmentException(
                                "Attachment too large");
                    }

                    byte[] bytes;
                    try (InputStream stream = file.getInputStream()) {
                        bytes = AttachmentBytes.readAtMost(
                                stream, MAX_BYTES);
                    }
                    return new DownloadedDocument(
                            body.getDocumentId(),
                            file.getContentType(),
                            bytes);
                });
    }
}
```

The result is an application record. Since `byte[]` is mutable once returned, apply **defensive copying** in the compact constructor and accessor if callers must not mutate internal bytes:

```java
public record DownloadedDocument(
        String documentId,
        String contentType,
        byte[] content) {

    public DownloadedDocument {
        if (content == null) {
            throw new IllegalArgumentException("content is required");
        }
        content = content.clone();
    }

    @Override
    public byte[] content() {
        return content.clone();
    }
}
```

This snippet illustrates **reading the inbound message inside the extractor** while its stream is alive. `DownloadDocumentRequest` and `DownloadDocumentResponse` are hypothetical JAXB models from a corresponding download XSD, not types present in the upload XSD in section 5; the response needs `documentId` and `attachmentRef`. When generated JAXB types lack `@XmlRootElement`, handle `JAXBElement<?>`. This pattern suits small files and assumes **a single attachment**; production code should also verify MIME type, actual file content, filename policy, and checksums/signatures.

**Never return `Attachment` or `InputStream` directly from the extractor to business layers for deferred reading.** Once `sendAndReceive` finishes, the message and transport may release resources. For large files, stream into client-owned storage **inside the extractor** and return a controlled storage key/path instead of a byte array.

### 10.1. When the Response Is a SOAP Fault

A standard SOAP Fault is handled by `WebServiceTemplate`'s **fault resolver** before the extractor runs on a successful response. Do not assume Fault responses always carry MIME attachments or a valid `DownloadDocumentResponse`. Clients must distinguish:

- **SOAP Fault:** contract/business/protocol error; inspect Fault code and detail per WSDL.
- **HTTP/transport error:** may lack a SOAP body altogether (timeouts, mTLS failures, gateway 502).
- **MIME decode error:** missing part, wrong Content-ID, size limit exceeded, parser error.
- **Security error:** failed signature, token, certificate, or signed attachment policy.

Never convert every failure into "file not found", as that hides security incidents and integration bugs.

### 10.2. Server Adding Attachments to a SOAP Response

The reverse direction also uses `MimeMessage`. An `@Endpoint` can call `MessageContext#getResponse()`—Spring-WS creates the response lazily if absent, depending on implementation—and add a MIME part before returning the JAXB response Body:

```java
import java.util.UUID;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class DocumentDownloadEndpoint {
    private static final String NS =
            "https://example.org/documents/v1";
    private static final int MAX_BYTES = 2 * 1024 * 1024;

    private final DocumentLookup lookup;

    public DocumentDownloadEndpoint(DocumentLookup lookup) {
        this.lookup = lookup;
    }

    @PayloadRoot(namespace = NS, localPart = "DownloadDocumentRequest")
    @ResponsePayload
    public DownloadDocumentResponse download(
            @RequestPayload DownloadDocumentRequest request,
            MessageContext context) {

        // DocumentLookup must authorize file access before returning bytes.
        byte[] data = lookup.readAuthorized(request.getDocumentId());
        if (data == null || data.length == 0
                || data.length > MAX_BYTES) {
            throw new InvalidAttachmentException(
                    "Document cannot be returned");
        }

        if (!(context.getResponse() instanceof MimeMessage mime)) {
            throw new IllegalStateException(
                    "Response does not support MIME attachments");
        }

        String cid = "doc-" + UUID.randomUUID()
                + "@files.example.org";
        mime.addAttachment(
                cid, new ByteArrayResource(data), "application/pdf");

        DownloadDocumentResponse response =
                new DownloadDocumentResponse();
        response.setDocumentId(request.getDocumentId());
        response.setAttachmentRef("cid:" + cid);
        return response;
    }
}

public interface DocumentLookup {
    byte[] readAuthorized(String documentId);
}
```

These two `public` types must live in **two separate Java files**. `DownloadDocumentRequest`/`DownloadDocumentResponse` must be generated from a download contract containing `attachmentRef`; do not assume they exist from the upload XSD in section 5. `DocumentLookup` illustrates delegating to an authorization-enforcing service. For large files, replace `byte[]` with a repeatable resource with explicit lifecycle management instead of loading everything onto the heap.

**Lifecycle note:** `getResponse()` may initialize the response lazily, and the adapter marshals `@ResponsePayload` after the method returns. Test against your actual endpoint adapter and message factory to confirm the JAXB Body writes into **the same response message** holding the attachment. Do not call `setResponse(...)` with a new message and accidentally discard added MIME parts.

## 11. MTOM/XOP and JAXB: Related, Not Manual `Attachment` Calls

**MTOM (Message Transmission Optimization Mechanism)** optimizes transmitting binary content viewed in the XML Infoset as `xs:base64Binary`. An XOP package uses `xop:Include` to point to the MIME part holding raw bytes.

Example XML view of a MIME/XOP message:

```xml
<d:UploadDocumentRequest
    xmlns:d="https://example.org/documents/v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
    <d:documentId>DOC-1001</d:documentId>
    <d:content>
        <xop:Include href="cid:doc-1001@files.example.org"/>
    </d:content>
</d:UploadDocumentRequest>
```

In the MTOM model, `d:content` is declared as `xs:base64Binary` in the XSD; `xop:Include` is the **wire optimization representation**, not something you arbitrarily insert into an `xs:anyURI` element and treat as the same contract.

### 11.1. Configuring JAXB MTOM

Spring OXM enables MTOM support via:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class DocumentMtomConfiguration {
    @Bean
    public Jaxb2Marshaller documentMtomMarshaller() {
        Jaxb2Marshaller mapping = new Jaxb2Marshaller();
        mapping.setClassesToBeBound(
                MtomUploadRequest.class,
                MtomUploadResponse.class);
        mapping.setMtomEnabled(true);
        mapping.setSupportDtd(false);
        mapping.setProcessExternalEntities(false);
        return mapping;
    }
}
```

`MtomUploadRequest`/`MtomUploadResponse` are illustrative JAXB types for **a separate MTOM XSD contract** (carrying a binary element), not classes generated from the SwA XSD in section 5.

Example JAXB field:

```java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;

// Inside a JAXB request class:
@XmlElement(
    name = "content",
    namespace = "https://example.org/documents/v1")
@XmlMimeType("application/pdf")
private DataHandler content;
```

Binary content can be mapped by JAXB/MTOM providers as `DataHandler` instead of `byte[]`, depending on generated bindings and schema annotations. You may add `xmime:expectedContentTypes` in the XSD per profile to influence JAXB bindings; verify with actual codegen and runtime providers.

**Enabling `setMtomEnabled(true)` does not prove every binary element will travel in a separate part.** Optimization depends on payload value, provider thresholds, message factory, JAXB support, and contract. Inspect the root part's MIME `Content-Type`, `xop:Include`, actual parts, and partner round-trip behavior.

### 11.2. SwA vs. MTOM: Choosing Between Them

| Concern | SwA / `MimeMessage.addAttachment` | MTOM / JAXB `DataHandler` |
| --- | --- | --- |
| How file links to Body | Typically contract-defined CID/reference | Binary inside XML Infoset; XOP optimizes wire transfer |
| Where it is handled | Explicitly via `MimeMessage`/`Attachment` | JAXB/OXM and MTOM-aware message factory |
| Typical XSD field | `xs:anyURI` or dedicated reference element | `xs:base64Binary`, optionally with `xmime` annotations |
| Best suited when | Partner publishes explicit MIME parts and CID profile | Partner requires MTOM/XOP and binary-field mapping |
| Common pitfalls | CID mismatches, missing/duplicate parts | XOP not engaged, inline Base64 fallback, provider mismatch |
| Validation | Contract + MIME/header/content rules | XML Infoset contract + MTOM package/security policy |

**Never add the same file via `addAttachment` while simultaneously marshalling it via JAXB MTOM without an explicit design.** You may send the file twice, generate conflicting CIDs, or cause consumers to read the wrong part.

## 12. Memory Management, Streams, and Resource Closing Responsibilities

Attachments may be backed by RAM, temp files, or streams depending on the message factory/provider. Never assume the entire pipeline is unbuffered just because an API includes the word "stream".

### 12.1. Three Lifecycles to Understand

| Lifecycle | Object | Rule |
| --- | --- | --- |
| Building outbound request | `InputStreamSource`, `DataHandler`, file source | Source must remain readable until the serializer finishes sending |
| Reading inbound attachment | `Attachment#getInputStream()` | Read inside callback/endpoint/extractor and **close the stream** |
| Saving files or async processing | Application-managed storage | Copy/spool during request with quotas, then pass storage key to worker |

A common mistake:

```java
// WRONG: resource is closed before the SOAP serializer reads it.
try (InputStream stream = Files.newInputStream(file)) {
    // Wrapping a custom InputStreamSource returning this same stream...
}
// Subsequent callback attempts to serialize from a closed stream.
```

Instead, use `FileSystemResource` or an `InputStreamSource` that opens a **fresh** stream whenever the framework asks, and keep the backing resource valid.

### 12.2. Enforce Size Limits at Multiple Layers

Do not rely solely on `getSize()` inside the endpoint:

1. **Reverse proxy/gateway:** cap total request body size and timeouts.
2. **Transport/HTTP message sender:** control streaming/buffering, connection, and read timeouts.
3. **MIME parser/message factory:** cap part count, header size, and memory/temp-file thresholds if configurable.
4. **Application endpoint:** inspect each part, count **actual bytes**, check MIME type, and cap part counts.
5. **Storage/processing:** quotas, antivirus, decompression caps, and retention.

`getSize() == -1` is completely valid; you cannot enforce policy using `getSize() > MAX` alone. Counting bytes during streaming reads is always mandatory.

### 12.3. Attachments and Transactions

A document upload often persists DB metadata and object storage:

```text
1. Parse SOAP Body + MIME
2. Validate size/type/security and authorization
3. Stream file to isolated staging area
4. Scan + verify checksum/signature
5. Write metadata and promote file to final storage
6. Return SOAP Response
```

If step 5 fails, delete the staging file or record failure state. **Database transactions do not roll back object storage automatically.** Use storage keys, cleanup jobs, idempotency, and reconciliation per business design to prevent orphaned blobs.

## 13. XML Security, WS-Security, and MIME Attachments

Adding files to SOAP messages expands the **attack surface beyond XML**:

| Risk | Mitigation |
| --- | --- |
| Malware or files mismatching MIME type | Content sniffing, antivirus/CDR, sandboxed parsers; never trust `Content-Type` |
| Oversized files or excessive parts | Cap total bytes/parts, bounded streaming, quotas, and timeouts |
| ZIP/PDF bombs or parser exploits | Decompression/depth limits, sandboxing, resource policies |
| Malicious MIME headers / Content-IDs | Syntax/length/uniqueness checks; prevent log/HTTP header injection |
| Path traversal via filename | Server-generated storage names; never use CID/filename as path |
| Cross-tenant data access | Authentication and per-document/tenant authorization |
| Valid SOAP Body with tampered attachment | Protect **attachment content** under signed/encrypted attachment policies when needed |
| WS-Security signs XML but skips files | Never assume files are signed; verify signed parts and attachment signature support |
| XXE via Body or XML attachments | Harden JAXP/JAXB/SAAJ parsers; disable DTDs and external entities |
| Data leakage in logs or Faults | Never log raw attachments, tokens, internal paths, or stack traces |

### 13.1. What Does WS-Security Sign?

An XML Signature over the SOAP Body **does not automatically protect every MIME part**. If files carry legal weight or require tamper resistance across intermediaries, the contract must mandate **attachment integrity/signatures** using profiles supported by both client and server. WS-Security defines attachment profiles; actual WSS4J/security interceptor settings determine which parts are signed, encrypted, and verified.

With MTOM, understand how XML Infosets, XOP optimization, and canonicalization interact; **never split or reassemble MIME parts after signing** without verifying signature impact. Tests must flip a byte in the attachment and confirm rejection—testing only a tampered SOAP Body is insufficient.

### 13.2. TLS and Certificates

**TLS/mTLS** protects the transport connection, peer identity, and hostname/trust chain. When SOAP traverses gateways or intermediaries, **end-to-end message/attachment integrity** may still require WS-Security or separate document signatures. A valid TLS connection does not prove a file wasn't modified at an intermediate node holding decryption keys.

Never disable certificate verification, send files to arbitrary client-supplied endpoint URLs, or leak private keys/truststore passwords in SOAP Faults or logs.

### 13.3. Safe SOAP Faults When Attachments Fail

| Failure | Typical classification | What NOT to disclose |
| --- | --- | --- |
| Missing Body-referenced part | Request/contract fault | MIME parser stack trace |
| Duplicate or invalid CID | Request/contract fault | Raw MIME headers or long byte dumps |
| Unsupported media type | Request/policy fault | Storage paths, parser internals |
| Quota/size exceeded | Request/policy fault or pre-SOAP HTTP 413 | Sensitive internal thresholds if unpublished |
| Malware scan failure | Security/business policy fault | Internal scanner/engine diagnostics |
| Object storage write failure | Server-side fault | Access keys, internal buckets, connection strings |
| WS-Security verification failure | Security fault | Key aliases, certificate secrets, signature bytes |

An error at an HTTP proxy prior to SOAP parsing may return an **HTTP error without a SOAP Fault**. Clients must separate SOAP Faults from transport errors and apply retries/idempotency per policy.

## 14. Testing MIME Messages and Attachments

Good tests cover **the XML Body**, **actual MIME parts**, and **file security**, rather than calling `addAttachment` without inspecting the outcome.

### 14.1. Unit Testing `MimeMessage` and `Attachment` with SAAJ

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Iterator;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

import static org.junit.jupiter.api.Assertions.*;

class AttachmentApiTest {
    @Test
    void canAddAndReadMimeAttachment() throws Exception {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.afterPropertiesSet();

        MimeMessage message =
                (MimeMessage) factory.createWebServiceMessage();
        byte[] bytes = "test-pdf-bytes".getBytes(
                StandardCharsets.UTF_8);

        message.addAttachment(
                "doc-unit-test@files.example.org",
                new ByteArrayResource(bytes),
                "application/pdf");

        Iterator<Attachment> parts = message.getAttachments();
        assertTrue(parts.hasNext());
        Attachment part = parts.next();
        assertEquals("application/pdf", part.getContentType());
        try (InputStream input = part.getInputStream()) {
            assertArrayEquals(bytes, input.readAllBytes());
        }
        assertFalse(parts.hasNext());
    }
}
```

This test exercises the internal APIs on the configured message factory; `test-pdf-bytes` is intentionally **not a real PDF**, since the test verifies MIME mechanics rather than file-type detection. When testing upload endpoints, use valid PDF fixtures alongside size caps and scanning policies.

### 14.2. Testing Client SOAP Requests with `MockWebServiceServer`

With `MockWebServiceServer`, create a `WebServiceTemplate` wired with a JAXB marshaller and message factory. Your gateway invokes `marshalSendAndReceive`; tests can:

- Assert `UploadDocumentRequest` payload has schema-valid `documentId` and `attachmentRef`.
- Inspect `MimeMessage#getAttachments()` on the outbound message inside a request matcher/callback compatible with your Spring-WS Test version.
- Assert **Content-ID** matches the `cid:` URI, along with media type and sent bytes.
- Assert `SOAPAction` and WS-Security SOAP Headers (if applicable).
- Mock a valid JAXB response and assert the gateway returns the expected result.

A matcher checking only `payload(...)` does not prove an attachment was sent. Inspect the `MimeMessage` or run transport integration tests to verify multipart serialization.

### 14.3. Testing Inbound Endpoints with `MockWebServiceClient`

With `MockWebServiceClient`:

1. Send a valid Body **without the attachment** → must reject.
2. Send a Body referencing CID A while MIME carries CID B → fault.
3. Send two attachments with the same CID → fault if the contract permits only one.
4. Send an invalid media type or oversized payload → fault.
5. Send a valid file → persists exact bytes, returns `accepted=true`.
6. Send an invalid WS-Security SOAP Header → security layer rejects before storing the file.

Not every mock test helper exposes a convenient builder for multipart attachments; if a request creator cannot construct attachments cleanly, use a test message factory/callback or a controlled HTTP integration test rather than skipping these test cases.

### 14.4. Negative and Security Test Matrix

| Scenario | What to prove |
| --- | --- |
| Malformed XML Body | SOAP parser rejects properly |
| Well-formed XML with wrong namespace/XSD | XSD validation rejects |
| Body references nonexistent `cid:` | File not stored; stable Fault returned |
| Duplicate Content-ID | Ambiguous file rejected |
| `getSize() == -1` | **Byte-count limit** still enforced |
| Wrong MIME `Content-Type` | Rejected per contract |
| Header claims PDF, actual bytes are not PDF | Content validation/inspection rejects |
| Empty file | Not treated as successful upload if policy forbids |
| Multi-MiB file exceeding quota | Aborted without buffering wholly in RAM first |
| Multiple unreferenced attachments | Part-count limits and unused-part policies enforced |
| `cid:` with special chars / percent-encoding | Properly parsed/canonicalized or rejected per profile |
| MIME header containing CRLF injection | Does not corrupt responses, logs, or headers |
| Early-closed `InputStream` | Client fails clearly; avoids lifecycle bugs |
| `InputStreamSource` returning same exhausted stream | Test catches data corruption / missing bytes |
| Concurrent requests | CIDs/files never cross between requests |
| File containing malware / EICAR test signature | Quarantine/scanner policy triggers |
| Signed XML Body with altered MIME part | Attachment integrity policy catches when required |
| MTOM/XOP with JAXB `DataHandler` | Binary round-trips accurately without duplication |
| Proxy HTTP 413 | Client handles transport error without forcing SOAP Fault parsing |
| Invalid TLS/mTLS certificate | Verification is never bypassed |
| Server Fault on storage failure | Never leaks bucket, path, token, or stack trace |

### 14.5. Testing Real Wire Format

Mock unit tests prove only part of the system. End-to-end tests should capture **redacted MIME structures** in a test environment:

```text
HTTP Content-Type: multipart/related; boundary=...
  root part Content-ID: ...
  SOAP Envelope: matching version
  SOAP Body QName: XSD-valid
  cid reference: matches attachment Content-ID
  attachment part Content-Type: application/pdf
  attachment bytes: matching checksum/size
  WS-Security: signed parts/policy valid (if required)
```

Never store private keys, tokens, real customer PDFs, or sensitive raw SOAP messages in CI artifacts. Tests should use synthetic data, format-checked Content-IDs, and small files with deterministic checksums.

## 15. Troubleshooting Common Failures

| Symptom | Common root cause | What to inspect |
| --- | --- | --- |
| `ClassCastException` to `jakarta.mail.internet.MimeMessage` | Imported email MIME class by mistake | Use `org.springframework.ws.mime.MimeMessage` |
| `addAttachment` rejects `InputStream` | API expects `InputStreamSource`/`DataHandler`/`File` | Use `ByteArrayResource`/`FileSystemResource` |
| Outbound attachment has 0 bytes | Stream closed/EOF or read twice | Use repeatable source; check lifecycle |
| SOAP Body valid yet server reports missing file | CID mismatches Content-ID or multipart not sent | Capture MIME headers and actual `cid:` |
| `getAttachment` returns `null` | Passed `cid:` prefix, bracket/case mismatch, or missing part | Check ID normalization and provider behavior |
| Server reads wrong file | Duplicate CID or blindly picking first attachment | Match Body → CID; reject duplicates |
| MIME type becomes `application/octet-stream` | `addAttachment(File)` misguessed type | Use overload with explicit `Content-Type` |
| `getSize() == -1` | Provider does not know length upfront | Count actual bytes while reading stream |
| `OutOfMemoryError` on large upload | `readAllBytes()`/full buffering or provider materialization | Enforce quotas, bounded spool/streaming, profile factory |
| MTOM sends inline Base64 | MTOM disabled, provider skipped optimization, or threshold | Check `setMtomEnabled`, XOP package, JAXB mapping |
| Same data sent as two MIME parts | Manual `addAttachment` combined with MTOM on same field | Pick one transmission model |
| Invalid WS-Security signature | Attachment unsigned or message altered after signing | Check signature/attachment transform policy |
| SOAP Fault on valid JAXB Body | MIME/WS-Security/size policy differs from XSD | Separate SOAP, MIME, security, and business layers |
| HTTP 415/VersionMismatch | Wrong multipart root content-type or SOAP version | Align WSDL binding and message factory |
| HTTP 413 before endpoint | Gateway/HTTP container rejected size | Check transport limits and client error handling |
| Temp files remain after requests | Cleanup misses Faults/crashes | Use try/finally, janitor jobs, quotas |
| Client misses response attachment | Only unmarshalled JAXB Body without extracting MIME parts | Use response extractor or MTOM-aware OXM |

**Diagnostic sequence:** check transport `Content-Type` → MIME root/parts → SOAP Envelope version → Body QName/XSD → CID and media type → byte count → WS-Security → business logic. Do not edit JAXB models before confirming the issue actually lies in XML; attachments form a distinct layer.

## 16. Self-Check Exercises

**Question 1.** Is Spring-WS's `MimeMessage` the same as `jakarta.mail.internet.MimeMessage`?

**Answer:** No. Spring-WS uses `org.springframework.ws.mime.MimeMessage` for SOAP messages and MIME attachments; Jakarta Mail's `MimeMessage` is for email.

**Question 2.** Why is `mime.addAttachment(contentId, inputStream, "application/pdf")` not a valid API call in modern Spring-WS?

**Answer:** The overload requires `InputStreamSource` (or `File`/`DataHandler` in sibling overloads), not raw `InputStream`. `InputStreamSource` must supply a readable stream across multiple serializer passes if needed.

**Question 3.** The Body contains `cid:doc-1@files.example.org`, while the MIME part has `Content-ID: <doc-2@files.example.org>`. Can the server pick the first part and save it?

**Answer:** No. Always match the CID reference to the MIME part identifier per contract and reject missing, mismatched, or duplicate IDs—never pick by MIME position.

**Question 4.** `Attachment#getSize()` returns `-1`. Does that mean the file is empty?

**Answer:** No. `-1` means the size is **unknown**. Read the stream under a byte-count cap and check for empty files per policy.

**Question 5.** Why should `Attachment#getInputStream()` be wrapped in `try-with-resources`?

**Answer:** The caller is responsible for closing the stream after reading. Failing to close leaks resources; likewise, never hold the stream past the end of the SOAP request/response.

**Question 6.** Does receiving an attachment with `Content-Type: application/pdf` prove the data is a safe PDF?

**Answer:** No. MIME types can be spoofed; use content sniffing, hardened parsers, format/virus checks, and safe storage policies.

**Question 7.** Do SwA and MTOM require the exact same XSD model?

**Answer:** No. SwA can reference CIDs via `xs:anyURI` under a custom contract, whereas MTOM optimizes `base64Binary`/XOP content and commonly pairs with JAXB `DataHandler`. Both sides must agree on the profile.

**Question 8.** Does `setMtomEnabled(true)` guarantee every binary field becomes a separate MIME part?

**Answer:** No. Behavior depends on JAXB bindings, providers, thresholds, message factories, and actual values. Inspect messages on the wire and run round-trip tests.

**Question 9.** A SOAP Body is signed with WS-Security, and one byte of the PDF in the MIME part is modified. Does the Body signature automatically catch it?

**Answer:** Not by default. You must require and verify attachment integrity/signatures under an appropriate profile whenever attachments need end-to-end protection.

**Question 10.** Why shouldn't a client response extractor return an `Attachment` and read it minutes later on another thread?

**Answer:** `Attachment` is bound to the SOAP message/transport lifecycle and may already be disposed. Copy/spool safely inside the extractor and return a storage key or immutable application-owned result.

**Question 11.** A request is rejected by a gateway with HTTP 413. Will there always be a SOAP Fault?

**Answer:** No. The gateway may reject before Spring-WS ever parses the SOAP message; clients must handle HTTP/transport errors separately.

**Question 12.** Can `attachment.getContentId()` be used directly as a server filename?

**Answer:** No. Content-ID can be partner-controlled and is not a safe filesystem path. Generate server-side storage names, enforce permissions, and track metadata separately.

## Key Takeaways

- **`org.springframework.ws.mime.MimeMessage`** is Spring-WS's attachment-capable message, and **`org.springframework.ws.mime.Attachment`** represents each part. Never confuse SOAP `MimeMessage` with Jakarta Mail's email class.
- **`addAttachment` takes `InputStreamSource`, `DataHandler`, or `File`**, never a raw `InputStream`. Outbound sources must stay valid long enough and open fresh streams as required by the serializer.
- **`getAttachments()`/`getAttachment()` access parts; `getInputStream()` must be closed.** `getSize() == -1` means unknown—always enforce size limits by counting actual bytes read.
- **Linking `cid:` in the SOAP Body to MIME `Content-ID`** goes beyond plain XSD validation; check for duplicate/missing parts, media types, and actual content.
- **SwA differs from MTOM/XOP** even though both use MIME packaging. MTOM ties to `xs:base64Binary`/JAXB `DataHandler` and requires support on both sides.
- **Never assume attachments are safe because the SOAP Body is valid.** Enforce quotas, scanning, storage policies, authorization, TLS, and WS-Security attachment integrity where needed.
- **Test both the SOAP Body and real MIME wire format plus Fault/transport errors**, especially CIDs, `Content-Type`, byte counts, file lifecycles, and large-file behavior.

## Official API References

- Spring-WS `MimeMessage`: https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/mime/MimeMessage.html
- Spring-WS `Attachment`: https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/mime/Attachment.html
- Spring Framework `Jaxb2Marshaller` (with MTOM config): https://docs.spring.io/spring-framework/docs/6.0.23/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html
