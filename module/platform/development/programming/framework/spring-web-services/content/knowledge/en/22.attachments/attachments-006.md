# DataHandler, DataSource, and Jakarta Activation Types

## 1. The Problem: SOAP Transmitting PDF Invoices, Images, and Large Documents

Suppose a company builds an `UploadInvoice` service with **Spring Web Services (Spring-WS)**. The client sends an invoice ID, document type, checksum, and **PDF file content**. Another operation returns a signature image or an approved report. Metadata fits cleanly into XML elements in the SOAP Body, whereas binary content is not a regular business string.

If you stuff all bytes directly into a `String`, manually Base64-encode them, and concatenate XML, the application easily runs into:

- Memory spikes from holding multiple copies of `byte[]`, Base64 strings, SOAP DOMs, and JAXB objects.
- Malformed XML from mishandling escaping, charsets, or namespaces.
- Huge messages increasing parse/serialize latency and XML Signature costs.
- Confusion over which file belongs to which request when SOAP Body and MIME attachments coexist.
- Vulnerabilities from trusting client-declared MIME types or filenames without inspecting content.
- Interoperability failures when one side sends inline Base64 while the other expects MTOM/XOP or SOAP with Attachments.

**Jakarta Activation** provides core abstractions enabling Java to work with **data content, MIME types, and byte sources**:

- `jakarta.activation.DataSource`: describes where data can be read/written along with content-type metadata.
- `jakarta.activation.DataHandler`: wraps a data source or object, exposing MIME-aware read/write APIs.
- `FileDataSource`, `URLDataSource`, `FileTypeMap`, `DataContentHandler`, and related types: support file/URL sources, MIME type detection, and content conversion.

In the SOAP ecosystem, `DataHandler` is especially valuable when **JAXB/MTOM** or **SOAP attachments** want to defer reading bytes instead of forcing everything into an eager `byte[]`.

This lesson belongs to the **Attachments** chapter of the **SPRING_WEB_SERVICES** module: contract-first SOAP development with XSD/WSDL, JAXB mapping, building endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise integration testing. **The specific topic is "DataHandler, DataSource, and Jakarta Activation Types".**

**After this lesson, you will be able to:**

1. Explain the differences between `DataSource`, `DataHandler`, and MIME data classes in Jakarta Activation.
2. Know when to use `FileDataSource`, in-memory sources, or custom `DataSource` implementations.
3. Use `DataHandler` in JAXB/MTOM and in Spring-WS MIME attachments.
4. Distinguish inline `xs:base64Binary`, MTOM/XOP, and SOAP with Attachments (SwA).
5. Manage `InputStream` lifecycles, size limits, Content-IDs, checksums, and binary data security.
6. Design tests checking wire bytes, XSD/WSDL, SOAP Faults, TLS/WS-Security, and realistic loads.

## 2. Three Ways to Represent Binary Data in SOAP

Before diving into Java APIs, understand the **wire contract**.

### 2.1. Option 1: Inline Base64 in the SOAP Body

XSD allows an element of type `xs:base64Binary`:

```xml
<xs:element name="content" type="xs:base64Binary"/>
```

The SOAP Body carries Base64 text:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="urn:example:documents:v1">
  <doc:documentId>DOC-1001</doc:documentId>
  <doc:content>JVBERi0xLjQKJ...</doc:content>
</doc:UploadDocumentRequest>
```

**Benefits:** the payload is plain XML; a JAXB stack maps the element to `byte[]`. **Trade-off:** Base64 expands payload size by roughly 4/3 before XML/transport overhead, and many stacks allocate extra in-memory copies.

Do not equate Base64 length with heap footprint: XML parsers, SAAJ, JAXB, and security layers may retain additional representations. As payload size grows, latency and peak memory can far exceed the original file size.

### 2.2. Option 2: MTOM/XOP — Optimizing `xs:base64Binary` Representation

**MTOM (Message Transmission Optimization Mechanism)** optimizes binary data transmission while keeping the **XML Information Set** equivalent to `xs:base64Binary` in the contract. With **XOP (XML-binary Optimized Packaging)**, XML in the MIME root part contains a reference:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="urn:example:documents:v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <doc:documentId>DOC-1001</doc:documentId>
  <doc:content>
    <xop:Include href="cid:document-1001%40example.org"/>
  </doc:content>
</doc:UploadDocumentRequest>
```

Another MIME part holds the PDF bytes under the corresponding `Content-ID`. This is an **illustrative wire representation**—do not write `xop:Include` directly into business XSDs in place of `xs:base64Binary`.

**Key points:**

- The SOAP/XSD contract still declares `content` as binary data of type `xs:base64Binary`.
- When MTOM is enabled and the implementation chooses to optimize, bytes travel in a separate MIME part.
- Not every `xs:base64Binary` payload is guaranteed to be optimized; implementations may apply thresholds, provider capabilities, and policies.
- MTOM does not compress PDFs or images; it mainly avoids inline Base64 expansion and can improve binary transmission.
- The receiver must support MTOM/XOP to decode MIME-optimized content.

### 2.3. Option 3: SOAP with Attachments (SwA) — Separate MIME Attachment

With SwA, the SOAP Envelope can hold an **attachment reference** such as `cid:...`; the attachment is packaged as an independent MIME part. Linking the XML Body and the part must follow an agreed **contract convention**.

Example SOAP Body metadata only:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="urn:example:documents:v1">
  <doc:documentId>DOC-1001</doc:documentId>
  <doc:attachmentContentId>document-1001@example.org</doc:attachmentContentId>
</doc:UploadDocumentRequest>
```

The MIME attachment carries:

```text
Content-ID: <document-1001@example.org>
Content-Type: application/pdf
Content-Transfer-Encoding: binary

...PDF bytes...
```

Here, `attachmentContentId` is a metadata field defined by a **custom contract**, not a property automatically generated from `xs:base64Binary`. Never assume a JAXB-generated `byte[]` automatically points to an SwA attachment.

### 2.4. Quick Decision Table

| Transfer mode | Contract form | Bytes on the wire | Best when | Watch out for |
|---|---|---|---|---|
| Inline Base64 | `xs:base64Binary` | Base64 text inside XML | Small files, highly varied clients | Base64 expansion and memory cost |
| **MTOM/XOP** | `xs:base64Binary`, MIME metadata where helpful | Optimized MIME part, `xop:Include` in XML | Both sides support MTOM, medium/large files | MTOM config, JAXB, XOP parsing, security coverage |
| **SwA** | SOAP Body + CID/attachment convention | Independent MIME part | Legacy partners mandate SwA | CID linking, custom contract, interceptors/security |

Never choose MTOM solely because the app "has PDFs". First verify the **WSDL, XSD, WS-Policy, and actual client/partner capabilities**.

## 3. `DataSource` — The Data Source Contract

Core interface:

```java
package jakarta.activation;

public interface DataSource {
    java.io.InputStream getInputStream() throws java.io.IOException;
    java.io.OutputStream getOutputStream() throws java.io.IOException;
    String getContentType();
    String getName();
}
```

These are **illustrative signatures**—do not copy the interface into your project, as it already exists in the Jakarta Activation API.

### 3.1. The Four Methods and Their Meanings

| Method | Responsibility | Example |
|---|---|---|
| `getInputStream()` | Opens a stream to read data | Reading bytes from a PDF file or another source |
| `getOutputStream()` | Opens a stream to write, if supported | Writing to a mutable source; read-only sources throw `IOException` |
| `getContentType()` | MIME media type of the data | `application/pdf`, `image/png`, `application/octet-stream` |
| `getName()` | Descriptive name for the data source | `invoice-1001.pdf` or a source identifier |

**Never confuse `getName()` with a trustworthy server filename or HTTP `Content-Disposition`.** A `DataSource` has a name for descriptive purposes, which does not automatically become a safe storage path or validated metadata.

### 3.2. `DataSource` Is Not `javax.sql.DataSource`

Same class name, completely different purpose:

```java
jakarta.activation.DataSource // Binary/MIME content.
javax.sql.DataSource          // Database connection factory.
```

In Spring Boot, when importing `DataSource` inside a SOAP attachment adapter, verify the package. If your IDE auto-imports `javax.sql.DataSource`, you will not see `getInputStream` or `getContentType`.

### 3.3. Stream Lifecycles Are the Caller's Responsibility

`DataSource#getInputStream()` opens a readable resource; the code **calling this method** must close the stream when done, or the framework must manage it per contract. `DataSource` does not rely on GC to close file descriptors promptly.

```java
import jakarta.activation.DataSource;
import java.io.IOException;
import java.io.InputStream;

public long countBytes(DataSource source) throws IOException {
    long count = 0;
    byte[] buffer = new byte[8192];
    try (InputStream input = source.getInputStream()) {
        int read;
        while ((read = input.read(buffer)) != -1) {
            count += read;
        }
    }
    return count;
}
```

This is illustrative code; **never count bytes by draining the whole input** and then attempting to serialize again if the source is single-use. Multiple consumers often read the file during marshalling, checksums, or retries. If multiple reads are needed, use a **repeatable** source or controlled temporary staging.

## 4. `DataHandler` — Wrapper for Content and MIME

`jakarta.activation.DataHandler` represents data content paired with a MIME type. It can be constructed from:

1. A `DataSource`.
2. A Java object plus MIME type, when Jakarta Activation has a handler capable of converting that object type.

### 4.1. Using `DataHandler(DataSource)` for Attachments

```java
import jakarta.activation.DataHandler;
import jakarta.activation.DataSource;
import jakarta.activation.FileDataSource;
import java.nio.file.Path;

Path approvedFile = Path.of("/srv/documents/outgoing/invoice-1001.pdf");
DataSource source = new FileDataSource(approvedFile.toFile());
DataHandler handler = new DataHandler(source);

System.out.println(handler.getName());
System.out.println(handler.getContentType());
```

This assumes the file exists and **has passed validation/access checks**. Hardcoding a `Path` in the example does not mean the app may concatenate `../../` or client-supplied filenames into paths.

`DataHandler` does not necessarily load all bytes onto the heap inside its constructor. With `FileDataSource`, the backing source is a file and streams open when consumers read. However, **this is not a promise of end-to-end streaming**: JAXB, SAAJ, XOP processors, or transports may still buffer data.

### 4.2. Key `DataHandler` APIs

| API | Role |
|---|---|
| `getDataSource()` | Accesses the underlying `DataSource` wrapped by this handler |
| `getInputStream()` | Opens a stream to read data via handler/content conversion |
| `getContentType()` | Returns the MIME type |
| `getName()` | Returns the suggested name from the `DataSource` if available |
| `writeTo(OutputStream)` | Writes content to an output stream |
| `getContent()` | Returns content as an object via a matching `DataContentHandler`; not guaranteed to be `byte[]` |
| `getTransferData(...)` | Returns representation for an Activation data flavor when supported |

Example copying content:

```java
import jakarta.activation.DataHandler;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public void copyToFile(DataHandler handler, Path destination)
        throws IOException {
    try (OutputStream out = Files.newOutputStream(destination)) {
        handler.writeTo(out);
    }
}
```

This is purely a **write operation**. In production, validate the destination path, cap byte counts, verify filesystem permissions, inspect content type, check checksums, and clean up temp files; never let senders choose `destination`.

### 4.3. `DataHandler` Does Not Mean "Everything Is a File"

A `DataHandler` can wrap data originating from:

- A file on disk.
- In-memory content.
- A controlled URL/resource.
- A custom stream source.
- A MIME attachment received from a SOAP message.

It is not a complete "file upload" API, nor does it authenticate senders, verify MIME types, scan for viruses, or guard against path traversal.

### 4.4. Object Constructor vs. `DataSource` Constructor

```java
import jakarta.activation.DataHandler;

DataHandler text = new DataHandler(
        "sample text",
        "text/plain; charset=UTF-8");
```

This form relies on a matching **`DataContentHandler`** to convert the object into its MIME representation. Do not assume passing an arbitrary POJO with `"application/pdf"` automatically renders the POJO into a PDF. For **existing file bytes**, `DataHandler(DataSource)` is clearer and easier to control.

## 5. `FileDataSource` — The Most Common Attachment Source

`jakarta.activation.FileDataSource` wraps a file on disk:

```java
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;
import java.nio.file.Files;
import java.nio.file.Path;

public DataHandler createPdfHandler(Path trustedPath)
        throws java.io.IOException {
    if (!Files.isRegularFile(trustedPath) ||
            !Files.isReadable(trustedPath)) {
        throw new java.io.IOException("Approved file is unavailable");
    }
    return new DataHandler(new FileDataSource(trustedPath.toFile()));
}
```

**Two important limitations:**

1. `FileDataSource` uses `FileTypeMap` to determine content type, often inferring from filename/extension. If a `.pdf` is renamed `.bin`, the content type changes even with identical bytes. **Never treat filename as the sole proof of format.**
2. `Files.isRegularFile`/`isReadable` is a pre-check, subject to modification afterward (*time-of-check/time-of-use*). For high-security data, control directory permissions, ownership, symlink policies, file access, and source lifecycles rather than assuming this check prevents races.

### 5.1. Do Not Let the InputStream Die Before Serialization Finishes

Broken example:

```java
public DataHandler unsafeHandler(Path file) throws Exception {
    try (var stream = Files.newInputStream(file)) {
        // If DataSource retains this stream for later use,
        // the stream closes before the SOAP message marshals.
        return new DataHandler(new OneShotDataSource(stream));
    }
}
```

`OneShotDataSource` is a hypothetical class name illustrating an anti-pattern: a source holding an already-closed stream. Having a live `DataHandler` object does not guarantee the underlying stream is still readable.

For files, use `FileDataSource` or a source that **opens a fresh stream per call**, and keep the file alive until Spring-WS/transport finishes sending. Never delete a temp file right after creating `DataHandler` before marshalling finishes.

### 5.2. Content Types Should Be Defined by Contract

If the contract permits only PDFs:

```text
expected media type: application/pdf
maximum size:      per policy, e.g., 10 MiB
allowed contents:  valid PDF, not an arbitrary file renamed .pdf
```

`application/pdf` from `DataSource#getContentType()` helps transmit proper MIME headers, yet remains **metadata only**. The receiver must validate actual content, size, and handling policies before publishing or feeding into a PDF parser.

## 6. In-Memory `DataSource` and Avoiding Package Confusion

Learners sometimes search for `ByteArrayDataSource` assuming it always resides in `jakarta.activation`. In reality, the common class **`jakarta.mail.util.ByteArrayDataSource`** belongs to **Jakarta Mail**, **not** a core class guaranteed to exist with only the Jakarta Activation dependency.

To avoid depending on Jakarta Mail, you can write a small read-only `DataSource` for small payloads:

```java
package com.example.documents.soap.activation;

import jakarta.activation.DataSource;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.Objects;

public final class InMemoryDataSource implements DataSource {
    private final byte[] data;
    private final String contentType;
    private final String name;

    public InMemoryDataSource(
            byte[] content, String contentType, String name) {
        this.data = Objects.requireNonNull(content).clone();
        this.contentType = Objects.requireNonNull(contentType);
        this.name = Objects.requireNonNull(name);
    }

    @Override
    public InputStream getInputStream() {
        return new ByteArrayInputStream(data);
    }

    @Override
    public OutputStream getOutputStream() throws IOException {
        throw new IOException("This DataSource is read-only");
    }

    @Override
    public String getContentType() {
        return contentType;
    }

    @Override
    public String getName() {
        return name;
    }
}
```

Usage:

```java
import jakarta.activation.DataHandler;

byte[] smallPng = loadApprovedSmallPng(); // application-provided method
DataHandler image = new DataHandler(
        new InMemoryDataSource(
                smallPng, "image/png", "thumbnail.png"));
```

Notes:

- The constructor calls `clone()` so external callers cannot mutate the buffer after creating the source.
- `getInputStream()` returns a **fresh** stream on every call, avoiding single-use stream failures.
- Because the payload stays in memory and the constructor copies the buffer, this approach is **unsuitable for large files**.
- `loadApprovedSmallPng()` is application pseudocode; only load size-bounded, authorized files.
- `getOutputStream()` throws `IOException` because the source is read-only rather than returning `null` and causing confusing NPEs.

### 6.1. When Jakarta Mail Is Available

In projects already including Jakarta Mail, you can consider:

```java
import jakarta.activation.DataHandler;
import jakarta.mail.util.ByteArrayDataSource;

byte[] bytes = obtainSmallApprovedDocument();
DataHandler handler = new DataHandler(
        new ByteArrayDataSource(bytes, "application/pdf"));
```

This example **depends on the Jakarta Mail library**. It is not guaranteed to compile if the project only declares `jakarta.activation-api`. Never mistake `jakarta.mail.util.ByteArrayDataSource` for a non-existent `jakarta.activation.ByteArrayDataSource` in the core Activation API.

## 7. Other Jakarta Activation Types Worth Knowing

`DataHandler` and `DataSource` are the primary types for SOAP attachments, though Jakarta Activation defines additional abstractions.

| Type | Package | What is it for? | Notes |
|---|---|---|---|
| `DataHandler` | `jakarta.activation` | Accessing/writing content and MIME representations | Does not automatically verify file safety |
| `DataSource` | `jakarta.activation` | Abstraction for data source and content type | Can be read-only or mutable |
| `FileDataSource` | `jakarta.activation` | `DataSource` wrapping a file on disk | MIME type typically guessed via `FileTypeMap` |
| `URLDataSource` | `jakarta.activation` | Reads data from a URL | Strictly validate URLs; SSRF risk |
| `FileTypeMap` | `jakarta.activation` | Abstraction mapping filenames to content types | MIME inference only, not content inspection |
| `MimetypesFileTypeMap` | `jakarta.activation` | Implementation resolving media types by filename/extension | Never use as antivirus or format validation |
| `MimeType` | `jakarta.activation` | Parses and models media types and parameters | Handle parse errors properly |
| `MimeTypeParseException` | `jakarta.activation` | Signals an invalid MIME type string | Never swallow it to accept arbitrary content |
| `DataContentHandler` | `jakarta.activation` | Converts objects/data to/from MIME representations | Depends on provider/handlers |
| `CommandMap` | `jakarta.activation` | Looks up handlers/commands for a MIME type | Not a replacement for business dispatchers |
| `MailcapCommandMap` | `jakarta.activation` | `CommandMap` backed by mailcap entries | Mostly activation/content infrastructure |
| `ActivationDataFlavor` | `jakarta.activation` | Describes data representation flavors | Not an XML Schema type |

### 7.1. `URLDataSource` Does Not Mean Safe URLs

```java
import jakarta.activation.DataHandler;
import jakarta.activation.URLDataSource;
import java.net.URL;

// Use URLs only from approved configuration/sources.
URL approvedUrl = new URL(
        "https://files.partner.example.test/contracts/sample.pdf");
DataHandler handler = new DataHandler(
        new URLDataSource(approvedUrl));
```

With `URLDataSource`, calling `getInputStream()` can **open a network connection to that URL**. If a URL comes from a SOAP request, a client might probe `file:`, loopback, cloud metadata services, intranets, or admin consoles via the server.

**Never pass unvalidated client-supplied URIs to `URLDataSource`.** When business logic genuinely requires fetching external URLs, build a dedicated fetch service with:

1. Allowlisted schemes, hosts, and ports only.
2. Blocking private/link-local/loopback IPs and re-checking DNS/redirects per threat model.
3. Strict caps on size, timeouts, MIME types, and redirect counts.
4. Network egress/proxy policies and auditing.
5. Separating file download from SOAP marshalling so files can be scanned and staged safely.

Never treat `new URL(...)` as a trust check; it merely constructs a URL object.

### 7.2. `FileTypeMap` Is Not a PDF Validator

Example content-type lookup:

```java
import jakarta.activation.FileTypeMap;

FileTypeMap types = FileTypeMap.getDefaultFileTypeMap();
String mime = types.getContentType("invoice-1001.pdf");
```

This may return `application/pdf` if the map recognizes the extension. Yet a malicious HTML file named `invoice.pdf` would pass as PDF **at the metadata layer**. The receiver must verify:

- Actual data format via reliable parsers/format validators where appropriate.
- File signatures/magic bytes as one signal, without assuming they prove whole-file integrity.
- File-type policies, antivirus/malware scanning, or sandboxing as needed.
- Never opening untrusted content directly in vulnerable processors.

### 7.3. `MimeType` and MIME Parameters

`application/pdf`, `image/png`, and `application/octet-stream` are MIME media types. Headers often carry parameters, such as:

```text
text/plain; charset=UTF-8
multipart/related; boundary="----example"; type="application/xop+xml"
```

Do not use exact string equality `contentType.equals("text/plain")` when parameters may be present. For strict policies, parse/normalize with a proper API and validate type/subtype plus relevant parameters. Never use `String.startsWith("application/pdf")` as your sole security check.

## 8. Jakarta Activation and Migrating from `javax.activation` to `jakarta.activation`

This is a frequent snag when upgrading Spring Boot or Spring-WS.

| Legacy stack | Modern Jakarta stack |
|---|---|
| `javax.activation.DataHandler` | `jakarta.activation.DataHandler` |
| `javax.activation.DataSource` | `jakarta.activation.DataSource` |
| `javax.activation.FileDataSource` | `jakarta.activation.FileDataSource` |
| `javax.xml.bind.annotation.*` | `jakarta.xml.bind.annotation.*` |
| `javax.xml.soap.*` | `jakarta.xml.soap.*` |

**Types with identical simple names in different packages are incompatible classes.** If modern Spring-WS expects `jakarta.activation.DataHandler` while generated JAXB classes import `javax.activation.DataHandler`, casting cannot fix it.

Align:

- Spring Framework, Spring-WS, and Spring Boot versions.
- Jakarta XML Binding API/runtime and the XJC tool used for codegen.
- Jakarta Activation API plus the runtime implementation/provider needed.
- Jakarta SAAJ API/implementation when using SAAJ message factories.
- Jakarta Mail if the project genuinely uses Mail utilities.

### 8.1. Distinguishing APIs from Runtime Implementations

Declaring the API provides public interfaces/classes, yet is **not always sufficient** for all runtime content conversions. Depending on classpath and Jakarta version, `DataHandler`/`DataContentHandler` may require a runtime Activation provider.

Guidance Maven dependencies:

```xml
<dependencies>
  <!-- Align versions via your project's BOM / dependency management. -->
  <dependency>
    <groupId>jakarta.activation</groupId>
    <artifactId>jakarta.activation-api</artifactId>
  </dependency>

  <!-- Runtime provider if not already supplied by the dependency graph. -->
  <dependency>
    <groupId>org.eclipse.angus</groupId>
    <artifactId>angus-activation</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
```

These are **guidance dependencies**, not a mandate to add duplicates if `spring-boot-starter-web-services`/JAXB/Mail already pulls a compatible provider. Inspect your **actual build's** dependency tree during development and avoid mixing `javax.activation` and `jakarta.activation` along any integration path.

### 8.2. JDK Classes Keeping the `javax` Prefix Do Not Mean Legacy Activation

Several standard Java APIs stayed under `javax`, such as:

```java
javax.xml.transform.Source
javax.xml.namespace.QName
javax.xml.datatype.XMLGregorianCalendar
```

Seeing those JAXP/JDK types is completely normal. What must stay aligned in this lesson are **Activation/JAXB/SAAJ** across legacy Java EE vs. modern Jakarta EE versions.

## 9. XSD, JAXB, and `@XmlMimeType` in MTOM Contracts

For contract-first binary handling between client and server, XSD can declare files as `xs:base64Binary` with MIME type hints.

### 9.1. Illustrative XSD for UploadDocument

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:doc="urn:example:documents:v1"
    xmlns:xmime="http://www.w3.org/2005/05/xmlmime"
    targetNamespace="urn:example:documents:v1"
    elementFormDefault="qualified">

  <xs:element name="UploadDocumentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="documentId" type="xs:string"/>
        <xs:element name="mediaType" type="xs:string"/>
        <xs:element name="content"
                    type="xs:base64Binary"
                    xmime:expectedContentTypes="application/pdf"/>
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

`xmime:expectedContentTypes` is XML MIME metadata expressing expected media types. It can guide JAXB/XJC tools toward `DataHandler` mappings, **though it does not guarantee every generator emits the same Java type or enables MTOM automatically**.

Both `mediaType` and `content` are included here to teach cross-checking metadata against payload bytes; in real contracts, decide whether a separate `mediaType` element is needed alongside MIME metadata. Never treat an XML field claiming `application/pdf` as proof of a safe PDF.

### 9.2. Illustrative JAXB Class with `DataHandler`

To depict an application-side JAXB DTO:

```java
package com.example.documents.soap.dto;

import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
    name = "UploadDocumentRequest",
    namespace = "urn:example:documents:v1")
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {"documentId", "mediaType", "content"})
public class UploadDocumentRequest {

    @XmlElement(required = true)
    private String documentId;

    @XmlElement(required = true)
    private String mediaType;

    @XmlElement(required = true)
    @XmlMimeType("application/pdf")
    private DataHandler content;

    public String getDocumentId() {
        return documentId;
    }

    public void setDocumentId(String documentId) {
        this.documentId = documentId;
    }

    public String getMediaType() {
        return mediaType;
    }

    public void setMediaType(String mediaType) {
        this.mediaType = mediaType;
    }

    public DataHandler getContent() {
        return content;
    }

    public void setContent(DataHandler content) {
        this.content = content;
    }
}
```

**Watch child element QNames:** this Java code is illustrative; in a real package using JAXB, add `@XmlSchema(elementFormDefault = QUALIFIED)` or explicit namespaces on `@XmlElement` so child elements carry the expected XSD namespace. In contract-first projects, **prefer generated DTOs** and verify XML output with schema tests. Never hand-edit generated code to add `@XmlMimeType`: use external bindings, generator settings, or boundary adapters.

`@XmlMimeType` tells JAXB the property's media type for binding. It **does not force the receiver to enable MTOM**, verify bytes are truly a PDF, or sign MIME attachments.

### 9.3. How Do `byte[]` and `DataHandler` Differ in JAXB?

| JAXB Property | Pros | Trade-offs |
|---|---|---|
| `byte[] content` | Simple, easy to test/parse for small files | All bytes occupy heap; easily copied multiple times |
| `DataHandler content` | Can back with file/stream; fits MIME/MTOM integration | Source must stay alive; repeatability/cleanup required |
| `JAXBElement<DataHandler>` | Supports element wrappers when generated | Must check QNames and unwrap properly |

Even `byte[]` can be MTOM-optimized by JAXB/providers in some setups, while `DataHandler` does not guarantee MTOM will activate. **Always verify final behavior with MIME wire tests.**

## 10. Configuring `Jaxb2Marshaller` and MTOM for Spring-WS

For a JAXB-based SOAP client, enable MTOM on the marshaller and pair it with a MIME-capable message factory.

### 10.1. Bean Configuration

```java
package com.example.documents.soap.client;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class DocumentsMtomClientConfiguration {

    @Bean
    public Jaxb2Marshaller documentsMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
                "com.example.documents.soap.generated.v1");
        marshaller.setMtomEnabled(true);
        return marshaller;
    }

    @Bean
    public SaajSoapMessageFactory documentsSoap11Factory() {
        SaajSoapMessageFactory factory =
                new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }

    @Bean
    public WebServiceTemplate documentsTemplate(
            Jaxb2Marshaller documentsMarshaller,
            SaajSoapMessageFactory documentsSoap11Factory) {
        WebServiceTemplate template =
                new WebServiceTemplate(documentsSoap11Factory);
        template.setMarshaller(documentsMarshaller);
        template.setUnmarshaller(documentsMarshaller);
        template.setDefaultUri(
                "https://partner.example.org/soap/documents");
        return template;
    }
}
```

This assumes XJC generated `com.example.documents.soap.generated.v1` from your contract and your Spring-WS/Spring OXM version supports `setMtomEnabled`. Verify SAAJ provider, sender, partner MTOM policy, and JAXB generated classes against your exact dependency versions.

Never interpret `setMtomEnabled(true)` as "every `byte[]` turns into a MIME part". When optimizers apply thresholds or provider limits, small payloads may remain inline. **Verify via on-wire MIME captures and receiver tests.**

### 10.2. Calling `marshalSendAndReceive` with `DataHandler`

Assuming the generated request type exposes `setContent(DataHandler)`:

```java
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;
import java.nio.file.Path;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public Object uploadDocument(Path approvedPdf, String documentId) {
    UploadDocumentRequest request = new UploadDocumentRequest();
    request.setDocumentId(documentId);
    request.setMediaType("application/pdf");
    request.setContent(new DataHandler(
            new FileDataSource(approvedPdf.toFile())));

    return documentsTemplate.marshalSendAndReceive(
            request,
            new SoapActionCallback(
                    "urn:example:documents:v1:UploadDocument"));
}
```

This is a **method inside a SOAP gateway** already holding `documentsTemplate` and generated classes. Never invent action URIs from Java method names—take them from the **WSDL binding**. `approvedPdf` is a server-controlled path, never a raw caller-supplied filepath.

**Lifecycle:** the file must survive until the synchronous `marshalSendAndReceive` call finishes completely. If the caller deletes a temp file before the MTOM marshaller/transport finishes reading it, the request fails despite the DTO being built.

If the SOAP client sends asynchronously on another task/executor, do not rely on the calling thread's method scope; transfer file ownership and cleanup to the sending task.

### 10.3. XSD Does Not Dictate the Wire Optimizer

`xs:base64Binary` is an **XSD value type**. MTOM is a wire-representation optimization. Some stacks send inline Base64 even when the service accepts MTOM. Clarify explicitly:

- Does the sender enable MTOM or send inline XML only?
- Does the receiver accept both or mandate one?
- Is there an optimization threshold?
- What are the SOAP 1.1 or 1.2 bindings, WS-Security policies, `Content-Type`s, and attachment limits?
- Does the contract declare typed Faults for invalid data or missing attachments?

For contracts without MTOM support, never emit `multipart/related` hoping the server guesses how to decode it.

## 11. SwA: Using `DataHandler` with Spring-WS MIME Attachments

For SOAP with Attachments contracts, clients can attach MIME parts explicitly alongside the JAXB payload.

### 11.1. SwA Diagram

```mermaid
flowchart TD
    C["Application sends DocumentCommand"] --> J["Marshal JAXB metadata into SOAP Body"]
    J --> M["Spring-WS MimeMessage"]
    H["DataHandler(DataSource)"] --> M
    M --> P["multipart/related MIME package"]
    P --> R["SOAP Envelope root part"]
    P --> B["PDF binary MIME part"]
    R --> S["Partner SOAP endpoint"]
    B --> S
```

Key distinction between MTOM and SwA: **an SwA attachment can exist independently of any `xs:base64Binary` JAXB property**. The contract must specify how the XML Body links to the attachment via CID; JAXB does not infer that relationship from `addAttachment(...)` alone.

### 11.2. Client Callback Adding an Attachment

```java
package com.example.documents.soap.client;

import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;
import java.nio.file.Path;
import org.springframework.oxm.Marshaller;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.WebServiceMessageCallback;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.soap.SoapMessage;

public final class DocumentAttachmentCallback
        implements WebServiceMessageCallback {

    private final Marshaller marshaller;
    private final Object soapMetadata;
    private final Path approvedPdf;
    private final String contentId;

    public DocumentAttachmentCallback(
            Marshaller marshaller,
            Object soapMetadata,
            Path approvedPdf,
            String contentId) {
        this.marshaller = marshaller;
        this.soapMetadata = soapMetadata;
        this.approvedPdf = approvedPdf;
        this.contentId = contentId;
    }

    @Override
    public void doWithMessage(WebServiceMessage message)
            throws java.io.IOException, javax.xml.transform.TransformerException {
        if (!(message instanceof SoapMessage soap) ||
                !(message instanceof MimeMessage mime)) {
            throw new IllegalStateException(
                    "SOAP MIME-capable message factory required");
        }

        marshaller.marshal(
                soapMetadata, soap.getPayloadResult());

        mime.addAttachment(
                contentId,
                new DataHandler(
                        new FileDataSource(approvedPdf.toFile())));
    }
}
```

**Design idea:** the SOAP Body holds the metadata represented by `soapMetadata`, and `MimeMessage` adds a part under `contentId`. Check exact exception signatures and MIME APIs against your Spring-WS version using compiler/tests. This is a **custom SwA callback**; do not simultaneously ask `WebServiceTemplate` to marshal the same metadata separately.

Client invocation at the message level:

```java
Object response = template.sendAndReceive(
        "https://partner.example.org/soap/documents",
        new DocumentAttachmentCallback(
                marshaller,
                metadata,
                approvedPdf,
                "document-1001@example.org"),
        message -> unmarshaller.unmarshal(
                message.getPayloadSource()));
```

This snippet lives inside a gateway with preconfigured `template`, `marshaller`, `unmarshaller`, and `metadata`. `sendAndReceive` returns the value produced by `WebServiceMessageExtractor<T>`; **the response extractor does not automatically fetch attachments** if you only unmarshal the XML payload.

### 11.3. Why Not Use `marshalSendAndReceive` as in the MTOM Example?

`marshalSendAndReceive` automatically marshals the object using the configured marshaller. In SwA where the SOAP Body holds metadata and MIME attachments are added in the callback, either:

- Use `sendAndReceive` with a callback that marshals metadata **once**, as shown above.
- Or use `marshalSendAndReceive(metadata, callback)` where the callback **only adds the attachment** without marshalling metadata again.

If a callback marshals while `marshalSendAndReceive` also marshals, the SOAP Body risks duplicate or corrupted payloads. Pick **one component responsible for writing the payload**.

### 11.4. Never Turn a Singleton Callback Into Request State

`DocumentAttachmentCallback` above carries `approvedPdf` and `contentId` for a single request. **Instantiate a new one per invocation.** Never make it a singleton Spring bean with `setCurrentFile`, `setCurrentPartner`, or `setContentId` setters: concurrent requests will cross-contaminate documents.

By contrast, properly configured `Marshaller` and `WebServiceTemplate` beans are safely reusable after initialization, while per-send metadata and `DataHandler` instances remain scoped per call.

## 12. Content-ID, `cid:` URIs, and Linking SOAP Body ↔ MIME Part

A MIME package can look like:

```text
MIME-Version: 1.0
Content-Type: multipart/related; boundary="boundary-42"; type="text/xml"

--boundary-42
Content-Type: text/xml; charset=utf-8
Content-ID: <root-part@example.org>

<soap:Envelope>...<doc:attachmentContentId>document-1001@example.org
  </doc:attachmentContentId>...</soap:Envelope>

--boundary-42
Content-Type: application/pdf
Content-ID: <document-1001@example.org>
Content-Transfer-Encoding: binary

...PDF bytes...
--boundary-42--
```

This is a **MIME structure illustration**, not the exact byte output of any specific SAAJ provider. Root part `Content-Type` and outer `type` depend on SOAP 1.1/1.2/MTOM policies, and real boundaries are generated by the MIME serializer.

### 12.1. Four Easily Confused Representations

| Representation | Example | Meaning |
|---|---|---|
| MIME `Content-ID` | `<document-1001@example.org>` | Header identifying a MIME part |
| `cid:` URI | `cid:document-1001%40example.org` | URI referencing a content ID; may percent-encode characters |
| `DataSource#getName()` | `invoice-1001.pdf` | Data source name; not automatically a Content-ID |
| SOAP XML field | `<doc:attachmentContentId>document-1001@example.org</...>` | SwA business contract convention |

With MTOM/XOP, `xop:Include/@href` carries a `cid:` URI. With SwA, a contract may specify an element holding a content ID in a custom format. **Do not blindly add or strip `<...>` or `cid:` when crossing APIs**; understand whether each API expects a normalized ID or raw header syntax.

### 12.2. Content-IDs Must Be Unique Within a Message

If two attachments share a `Content-ID`, the receiver may pick the wrong bytes. A sound practice is generating unique per-message IDs using server-generated UUIDs/identifiers:

```java
import java.util.UUID;

String contentId = UUID.randomUUID() + "@attachments.example.org";
```

This is an illustrative format. `Content-ID` follows MIME syntax rules; providers may wrap it in angle brackets during serialization. Tests should confirm **XML references resolve to the exact MIME part** in a real serialized message, not just compare Java strings.

### 12.3. Never Treat Content-ID as an Access Control Token

`document-1001@example.org` does not prove the sender owns that document. Authentication and authorization must rest on verified channel/message-level identities and business policies. Without other protections, an attacker can easily forge a plausible-looking Content-ID.

## 13. Spring-WS Endpoint Receiving MIME Attachments

An endpoint can inspect `MessageContext` for the **current request**, access the SOAP message, and iterate attachments. This pattern applies to **SwA** contracts carrying separate XML metadata, rather than being mandatory when using JAXB `DataHandler`/MTOM.

### 13.1. Looking Up an Attachment by Content-ID

```java
package com.example.documents.soap.server;

import jakarta.activation.DataHandler;
import java.util.Iterator;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;

public final class IncomingAttachments {

    public DataHandler requireByContentId(
            MessageContext context, String expectedContentId) {

        if (!(context.getRequest() instanceof MimeMessage message)) {
            throw new IllegalArgumentException(
                    "Request has no MIME attachment capability");
        }

        Iterator<Attachment> attachments = message.getAttachments();
        DataHandler found = null;
        while (attachments.hasNext()) {
            Attachment part = attachments.next();
            String actualId = normalizeContentId(part.getContentId());
            if (actualId.equals(normalizeContentId(expectedContentId))) {
                if (found != null) {
                    throw new IllegalArgumentException(
                            "Duplicate attachment Content-ID");
                }
                found = part.getDataHandler();
            }
        }

        if (found == null) {
            throw new IllegalArgumentException(
                    "Required attachment is missing");
        }
        return found;
    }

    private static String normalizeContentId(String value) {
        if (value == null) {
            return "";
        }
        String id = value.trim();
        if (id.startsWith("<") && id.endsWith(">")) {
            return id.substring(1, id.length() - 1);
        }
        return id;
    }
}
```

This code shows how to iterate `org.springframework.ws.mime.Attachment` and obtain the matching part's `DataHandler`. It distinguishes **multiple attachments in the same SOAP request**, using simple `<id>` vs. `id` normalization for clarity.

**In production:** `cid:` URI parsing, percent-encoding, canonicalization, and Content-ID syntax must follow a complete specification—do not try decoding arbitrary characters with ad-hoc `replace(...)` calls. Align expectations between Body metadata and the MIME API, cap lengths, allow valid characters only, and reject ambiguous IDs. Slightly differing CIDs in a single message must never cause the receiver to pick the wrong file.

### 13.2. Illustrative SwA Endpoint

```java
package com.example.documents.soap.server;

import com.example.documents.soap.generated.v1.UploadDocumentRequest;
import com.example.documents.soap.generated.v1.UploadDocumentResponse;
import java.io.IOException;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class DocumentSwAEndpoint {
    private static final String NS = "urn:example:documents:v1";

    private final IncomingAttachments attachmentReader;
    private final DocumentIntakeService documentService;

    public DocumentSwAEndpoint(
            IncomingAttachments attachmentReader,
            DocumentIntakeService documentService) {
        this.attachmentReader = attachmentReader;
        this.documentService = documentService;
    }

    @PayloadRoot(namespace = NS, localPart = "UploadDocumentRequest")
    @ResponsePayload
    public UploadDocumentResponse upload(
            @RequestPayload UploadDocumentRequest request,
            MessageContext messageContext) throws IOException {

        // SwA example: XSD declares attachmentContentId.
        var binary = attachmentReader.requireByContentId(
                messageContext, request.getAttachmentContentId());

        var result = documentService.accept(
                request.getDocumentId(),
                binary);

        UploadDocumentResponse response =
                new UploadDocumentResponse();
        response.setDocumentId(result.documentId());
        response.setAccepted(result.accepted());
        return response;
    }
}
```

This is an **architectural skeleton for an SwA contract**, **distinct from** the MTOM XSD in section 9. It assumes the SwA XSD generated `getAttachmentContentId()` and a project-defined `DocumentIntakeService` exists. Pick **one real contract** rather than mixing MTOM and SwA properties into the same generated class.

In a complete implementation, `documentService.accept(...)` must:

1. Verify caller identity and authorization to upload for `documentId`.
2. Enforce size and format limits.
3. Save safely to temp/quarantine storage, verify checksums, and scan as needed.
4. Promote the file to managed persistent storage under an appropriate transaction/lifecycle.
5. Return the result, or raise errors for an exception resolver to produce a contract-compliant SOAP Fault.

Never treat `MessageContext` as a long-lived object to push onto a queue or background job; for async workflows, **read/stage the file** within the request, then pass a safe storage reference plus immutable metadata to the worker.

### 13.3. MTOM Endpoints Usually Do Not Look Up Attachments by CID Manually

With a JAXB `DataHandler` property backed by MTOM bindings, the endpoint simply receives:

```java
@PayloadRoot(
    namespace = "urn:example:documents:v1",
    localPart = "UploadDocumentRequest")
@ResponsePayload
public UploadDocumentResponse uploadMtom(
        @RequestPayload UploadDocumentRequest request) {

    DataHandler content = request.getContent();
    // Check content != null, enforce limits/validation, and pass to service.
    return documentService.acceptMtom(request.getDocumentId(), content);
}
```

This is a **method sketch**, assuming the generated MTOM DTO has `getContent(): DataHandler` and the service returns the matching JAXB response type. You cannot register both an SwA `@PayloadRoot` method and an MTOM method with the exact same QName in the same endpoint mapping without an explicit discriminator. If a service supports multiple encodings, define and test contracts and behavior per client.

Key insight: MIME-level MTOM/XOP can be **resolved by JAXB/SAAJ directly into the `DataHandler` property**, so the endpoint does not parse `xop:Include` manually.

## 14. Safely Saving Large Files Using Streams and Temp Files

Reading an untrusted attachment via `handler.getInputStream().readAllBytes()` loads the entire payload onto the heap without bounds. A large SOAP request can consume several times the raw byte size across XML, SAAJ, MIME, and JAXB.

### 14.1. Example Bounded Save and Single-Pass SHA-256

```java
package com.example.documents.soap.storage;

import jakarta.activation.DataHandler;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class AttachmentStager {
    private static final long MAX_BYTES = 10L * 1024 * 1024;

    public record StagedFile(Path path, long size, String sha256) {
    }

    public StagedFile stage(
            DataHandler handler, Path privateQuarantineDir)
            throws IOException {

        // Server-managed directory; never derived from client-supplied filenames.
        Path temp = Files.createTempFile(
                privateQuarantineDir, "soap-upload-", ".bin");

        boolean completed = false;
        try {
            MessageDigest digest = sha256();
            long total = 0;

            try (InputStream input = handler.getInputStream();
                 OutputStream output = Files.newOutputStream(
                         temp, StandardOpenOption.TRUNCATE_EXISTING)) {

                byte[] buffer = new byte[8192];
                int read;
                while ((read = input.read(buffer)) != -1) {
                    total += read;
                    if (total > MAX_BYTES) {
                        throw new IOException(
                                "SOAP attachment exceeds maximum size");
                    }
                    digest.update(buffer, 0, read);
                    output.write(buffer, 0, read);
                }
            }

            completed = true;
            return new StagedFile(
                    temp, total,
                    HexFormat.of().formatHex(digest.digest()));
        } finally {
            if (!completed) {
                Files.deleteIfExists(temp);
            }
        }
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

**Design rationale:**

- `Files.createTempFile` creates a unique file inside a **private server-permissioned directory**.
- Never uses `attachment.getName()` or `DataSource#getName()` as a filesystem path.
- Reads 8,192 bytes at a time, enforcing the cap **before writing** any chunk that exceeds the limit.
- Computes SHA-256 inline while streaming, avoiding reopening the file just to hash it.
- `try-with-resources` closes input and output streams on both success and failure paths.
- On error, deletes the temp file; on success, hands `StagedFile` to the layer owning scan/commit/cleanup.

**Limitation of this example:** it caps bytes only **while the stream is read**. If the SOAP message factory already buffered the entire MIME part before invoking the endpoint, this code **cannot protect ingress peak memory**. Real systems must enforce limits on HTTP request size, MIME part count/size, SAAJ provider settings, proxies, thread concurrency, and storage quotas **before** constructing the `DataHandler`.

This snippet also does not perform PDF validation, AV scanning, content-type inspection, quarantine workflows, storage encryption, or transactional commits; compose those steps into the pipeline before promoting the file to trusted storage.

### 14.2. Never Use Checksums as Proof of Identity

SHA-256 over bytes verifies **data integrity between steps** and catches corruption/mismatches. Yet if a client sends both the file and checksum over an unauthenticated channel, an attacker can swap **both**.

Proving origin requires TLS/mTLS or proper signatures/authorization. With WS-Security, check policies signing **MIME attachments**, not just the XML metadata element holding the checksum.

### 14.3. Temp Files Require Explicit Ownership and Cleanup

Once staging succeeds, cleanup responsibility transfers to the storage workflow:

```mermaid
flowchart TD
    A["Receive MIME attachment"] --> B["Cap part count / HTTP size"]
    B --> C["Stream into private quarantine temp"]
    C --> D["Check size, checksum, media type"]
    D --> E["Scan/validate per file type"]
    E --> F{"Data accepted?"}
    F -->|No| G["Delete temp and return proper SOAP Fault"]
    F -->|Yes| H["Store object under server-generated ID"]
    H --> I["Persist metadata/transaction, clean up temp"]
```

A background scanner should receive only a **server-generated storage reference**, never keeping a SOAP request's `DataHandler` alive past the HTTP exchange. When using queues or object stores, enforce permissions, TTLs, encryption, and immutability between scanning and release.

## 15. Issues That Only Surface Under Concurrency or Retries

### 15.1. DataSources Capable of Reopening Streams

A `DataHandler` may be read multiple times by consumers across stages:

- JAXB marshalling / MTOM optimization.
- Computing checksums or validating content.
- Re-serialization on errors or application retries.
- Logging/diagnostics if someone accidentally dumps bytes.

**Never assume Java/Activation reads strictly once.** With `FileDataSource` and the in-memory source from section 6, `getInputStream()` opens a fresh stream per call. With a single-stream source, a second read returns EOF or throws an error.

If repeatability cannot be guaranteed, design explicitly for **single-pass consumption** with automatic retries disabled; for critical integrations, controlled file staging/quarantine is usually simpler.

### 15.2. Never Share a `DataHandler` Across Calls or Delete Files Mid-Flight

Anti-pattern:

```java
// Unsafe: shared mutable state in a singleton SOAP client.
private DataHandler currentAttachment;

public void setCurrentAttachment(DataHandler handler) {
    this.currentAttachment = handler;
}
```

When requests A and B execute concurrently, one handler overwrites the other, sending the wrong document. Keep `DataHandler` inside local variables, per-request DTOs, or immutable **per-invocation** contexts.

Likewise, never hardcode a static MIME Content-ID across multiple attachments in one message, and never store filenames or partner IDs in mutable fields on singleton interceptors.

### 15.3. Timeouts Do Not Mean the Server Never Received the Document

A SOAP client sends `UploadDocumentRequest`; the server saves the file, but the HTTP response drops. If the client blindly resends with a brand-new document ID, the data gets stored twice.

For operations with side effects, provide:

- A contract-defined `clientRequestId`/idempotency key **stable across retries**.
- SHA-256 and server-side content identifiers for reconciliation, without replacing business idempotency.
- Clear metadata/storage transaction coordination to avoid "file saved, DB failed" states without reconciliation.
- Bounded retries, timeouts/deadlines, backoff/jitter, and explicit handling for uncertain states.
- Status query APIs or confirmation workflows to verify receipt.

`wsa:MessageID` or correlation IDs exist for tracing/message correlation and are **not automatically business idempotency keys**.

## 16. What Do XML Security, MIME Security, and WS-Security Protect?

Merely checking `<wsse:Security>` or a TLS handshake is not enough to guarantee binary attachments weren't altered or swapped.

### 16.1. Four Surfaces to Defend

| Surface | Threats | Primary controls |
|---|---|---|
| SOAP Envelope/XML parser | XXE, entity expansion, XML bombs, wrong namespaces | Parser hardening, XSD validation, payload size limits |
| MIME multipart packaging | Too many/oversized parts, forged CIDs, spoofed Content-Types, malformed boundaries | Size/count limits, safe MIME parsers, CID/schema binding |
| Binary file content | Malware, parser exploits, zip bombs, disguised file formats | Quarantine, content validation, scanning, size/type allowlists |
| Transport/security | MITM, replays, tampered attachments/metadata, invalid certs | HTTPS/mTLS, WS-SecurityPolicy, signatures/encryption, authorization |

### 16.2. Signing the SOAP Body Does Not Automatically Sign MIME Attachments

Suppose the SOAP Body holds only metadata:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="urn:example:documents:v1">
  <doc:documentId>DOC-1001</doc:documentId>
  <doc:attachmentContentId>document-1001@example.org</doc:attachmentContentId>
</doc:UploadDocumentRequest>
```

If WS-Security XML Signature references only the SOAP Body, the PDF bytes in the separate MIME part **may sit outside the signed digest scope**. An attacker lacking other controls, or a compromised intermediate hop, could swap the part bytes intact.

Use a profile/policy supporting **Attachment Signature/Encryption** and proper attachment transforms whenever binary content needs message-level protection. Verify your exact WSS4J/Spring-WS setup with tests: flipping one byte inside the MIME part must fail verification when attachment signing is required.

**Never claim that enabling `Wss4jSecurityInterceptor` automatically signs attachments.** Verify signature references, transforms, Content-ID resolution, algorithms, trusted certificates, and partner-compatible attachment security policies.

### 16.3. MTOM/XOP and WS-Security

MTOM optimizes the wire representation of an XML Infoset. XML Signature has specific canonicalization/optimization rules and WS-Security interoperability profiles. Never:

- Manually alter `xop:Include` or MIME parts after signing.
- Assume signing literal `xop:Include href="cid:..."` protects all referenced bytes.
- Assume a Java library picks the right attachment transforms if policy leaves them unspecified.
- Inspect only SOAP XML with an XPath validator and assume PDF bytes are authenticated.

When attachment signing is required, test with **independent client and server stacks**, transmit valid MTOM bytes, then flip one byte, change Content-ID, or alter `Content-Type` to verify rejection behavior.

### 16.4. TLS/mTLS Secures the Channel, Not File Validation

HTTPS/mTLS authenticates peers and protects data **across a single transport connection**. You still need:

- Authorization checking which `documentId`s the sender may upload to.
- Per-tenant file size limits and quotas.
- Content-type and actual payload validation.
- Storage isolation, encryption at rest, and retention policies.
- Malware detection before downstream systems open files.
- Policies covering internal hops after a proxy/gateway terminates TLS.

A valid client certificate does not guarantee the peer's PDF is safe to parse.

### 16.5. XML/XSLT Payload Transformers Are Not MIME Filters

`PayloadTransformingInterceptor` or XSLT transforms XML in the SOAP Body, but **does not transform MIME attachments** or update `Content-ID`s. If a new version changes attachment mappings, build a compatibility adapter handling **both SOAP Body and MIME parts**, and re-verify integrity/signatures.

Specifically, if XSLT rewrites `attachmentContentId` without updating the matching MIME `Content-ID`, the client receives "valid" XML that fails to locate the part.

## 17. Errors and SOAP Faults for Invalid Attachments

Not every file error is a plain HTTP error. Distinguish:

| Scenario | Where detected | Suggested handling |
|---|---|---|
| XML metadata missing `documentId` | XSD validation | Contract-defined SOAP Sender/Client Fault |
| Body references CID with missing part | MIME/endpoint adapter | Safe "attachment missing" SOAP Fault |
| Two parts share the same Content-ID | MIME validation | Reject due to ambiguous message |
| Disallowed MIME type | Application validation | Clear business/contract Fault |
| File exceeds quota | HTTP ingress or streaming stager | Reject; possibly HTTP 413 if rejected before SOAP |
| Invalid file format | File validation/scanner | Typed fault or rejected status |
| Unauthorized upload | Authentication/authorization | Security Fault or business fault per policy |
| WS-Security verification failure | Security layer | Reject before persisting or mutating state |
| `InputStream` breaks mid-read | MIME/transport/storage | Server fault or connection error |
| Storage out of space | Infrastructure | Appropriate Server Fault/503 without leaking internal paths |
| Client times out after sending | Network | Server state indeterminate; reconcile/use idempotency |

If a failure occurs **before the SOAP Envelope is parsed**, the server may be unable to emit a valid SOAP Fault. HTTP 413, TLS handshake failures, and connection resets behave this way. Never write client code that catches only `SoapFaultClientException` assuming all upload errors are covered.

### 17.1. Server-Side Exception Resolvers

Spring-WS provides `SoapFaultMappingExceptionResolver` and customizable exception-to-Fault mappings. A contract-first service should publish explicit error codes:

```text
INVALID_DOCUMENT_FORMAT
ATTACHMENT_MISSING
ATTACHMENT_TOO_LARGE
CHECKSUM_MISMATCH
DOCUMENT_ACCESS_DENIED
UPLOAD_ALREADY_PROCESSED
```

These are **illustrative codes** that belong in XSD/WSDL typed fault details if clients process them via generated code. Never put raw stack traces, temp paths, tokens, certificates, or file bytes into `faultstring`.

### 17.2. When Stream Reading Breaks After Response Headers Begin

An I/O failure occurring after HTTP response headers/body start streaming can prevent the server from **rewriting the response into a clean SOAP Fault**. Likewise, outbound clients can lose connections mid-upload. Therefore:

- For heavily validated payloads, stage and scan before acknowledging success.
- Never stream a success response before mandatory business checks finish, unless the contract defines async acceptance.
- For slow uploads, consider splitting acceptance and status-polling operations where suitable.
- Test partial sends, connection resets, and temp file cleanup.

## 18. Performance: `DataHandler` Reduces Copies in Some Steps, Not a Zero-Copy Promise

A 20 MiB attachment request can consume far more than 20 MiB of RAM because:

```mermaid
flowchart LR
    A["File/MIME bytes"] --> B["HTTP input buffers"]
    B --> C["SAAJ/MIME parser"]
    C --> D["JAXB DataHandler / byte[]"]
    D --> E["Application validation"]
    E --> F["Temp storage / object store"]
```

In one setup a message factory buffers MIME parts; in another it supports streaming. `DataHandler` **defers and abstracts reading**, yet end-to-end streaming still depends on parsers, SAAJ, JAXB providers, MTOM optimizers, transport senders, and application code.

### 18.1. Costs Worth Measuring

| Cost | Why it occurs | How to evaluate |
|---|---|---|
| Base64 overhead | Inline binary becomes text | Compare SOAP XML vs. MTOM package sizes |
| Heap/GC | `byte[]`, SAAJ DOM/MIME, JAXB objects | Heap profiles across payload sizes |
| Stream open count | Checksum + validation + serialization | Instrument `DataSource#getInputStream()` |
| Temp disk I/O | Staging, AV scans, metadata commits | Disk quotas and throughput |
| TLS/WS-Security | Encryption/signatures/canonicalization | CPU/latency per security policy |
| Concurrency | Concurrent uploads holding threads/resources | In-flight ops, bounded executors/semaphores |
| MIME multipart overhead | Boundaries, headers, multiple parts | Wire captures and parser timing |
| Retries | Resending files after timeouts | Idempotency, bandwidth, reconciliation |

### 18.2. Designing a Meaningful Benchmark

Measure across 100 KiB, 1 MiB, 10 MiB, and 50 MiB (within contract limits). Compare:

1. Inline `byte[]` Base64.
2. File-backed MTOM/JAXB `DataHandler`.
3. SwA `addAttachment(...)` from `FileDataSource`.

Record on-wire bytes, peak heap, GC pause time, CPU, p50/p95 latency, open file descriptors, disk usage, and concurrency behavior at 1, 10, and 50 parallel requests. **Never conclude MTOM is always fastest** if payloads are tiny, MIME parsing adds cost, or your provider buffers anyway.

Never raise HTTP max request sizes indefinitely just to "make uploads pass". Very large documents may need chunked upload APIs, direct object storage, batching, or another protocol depending on enterprise requirements.

## 19. Unit Testing Jakarta Activation

Before running a SOAP server, test `DataSource`/`DataHandler` in isolation: do they preserve bytes, content types, and repeatability?

### 19.1. `InMemoryDataSource` Must Preserve Bytes and Open Fresh Streams

```java
import static org.junit.jupiter.api.Assertions.*;

import jakarta.activation.DataHandler;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class ActivationDataSourceTest {

    @Test
    void handlerPreservesContentAndCanBeReadAgain() throws Exception {
        byte[] original =
                "file-content-test".getBytes(StandardCharsets.UTF_8);

        InMemoryDataSource source = new InMemoryDataSource(
                original, "application/octet-stream", "test.bin");
        DataHandler handler = new DataHandler(source);

        // Mutating caller's buffer does not alter the cloned source.
        original[0] = (byte) 'X';

        byte[] first;
        byte[] second;
        try (var in = handler.getInputStream()) {
            first = in.readAllBytes();
        }
        try (var in = handler.getInputStream()) {
            second = in.readAllBytes();
        }

        assertArrayEquals(
                "file-content-test".getBytes(StandardCharsets.UTF_8),
                first);
        assertArrayEquals(first, second);
        assertEquals("application/octet-stream",
                handler.getContentType());
        assertEquals("test.bin", handler.getName());

        ByteArrayOutputStream output = new ByteArrayOutputStream();
        handler.writeTo(output);
        assertArrayEquals(first, output.toByteArray());
    }
}
```

`readAllBytes()` is used here strictly on a **tiny test-owned fixture**. Never copy this pattern into an endpoint accepting unbounded client files.

This test catches single-use `DataSource`s, mutable buffer leaks, or `writeTo` data corruption. However, it does not prove a SOAP partner receives a properly formatted MIME message; integration tests are still required.

### 19.2. Testing Read-Only Sources and Null Inputs

Include tests verifying:

- `getOutputStream()` on a read-only source throws a clear `IOException`.
- Constructors reject `null` content, type, or name.
- Repeated `getInputStream()` calls never drop bytes.
- When a backing file is deleted before reading, an error is raised instead of succeeding with empty bytes.
- `Content-Type` stays constant across reads.
- Oversized files are rejected by `AttachmentStager` and temp files are cleaned up.

A thorough test can wrap a `DataSource` that counts `getInputStream()` invocations or injects an `IOException` at byte N, then verify cleanup. This is invaluable when testing across different SAAJ/JAXB providers.

## 20. Testing Spring-WS with Attachments: Inspect the MIME Package, Not Just the XML Body

**`MockWebServiceClient`** tests inbound `@Endpoint`s; **`MockWebServiceServer`** tests outbound `WebServiceTemplate` calls. Both verify SOAP payloads and business behavior without an external HTTP server.

However, when attachments are involved:

- Valid XML Body does not guarantee a MIME part exists.
- Correct `DataHandler#getContentType()` does not guarantee the right HTTP `Content-Type`.
- Valid SOAP response does not guarantee binary bytes survived intact.
- Mocks may skip **network-level multipart MIME serialization and parsing**.

Therefore, maintain at least two test tiers: **application/endpoint tests** and **real HTTP wire-format integration tests**.

### 20.1. Contract and Security Test Matrix

| Test | Input shape | Expected outcome |
|---|---|---|
| Small inline Base64 | Inline `xs:base64Binary` | JAXB reads exact bytes; XSD-valid |
| MTOM with PDF | `xop:Include` + MIME part | `DataHandler` yields exact bytes |
| SwA with CID metadata | Body + MIME part | Endpoint resolves exact part by Content-ID |
| Multiple SwA parts | Two files with distinct CIDs | Neither swapped nor dropped |
| Missing attachment | XML has CID without MIME part | Contract SOAP Fault / invalid request |
| Duplicate Content-ID | Two parts share an ID | Rejected rather than picking arbitrarily |
| Wrong namespace | Wrong request or `xop:Include` QName | Rejected / validation error |
| Spoofed Content-Type | `application/pdf` with non-PDF bytes | Rejected by format validation |
| Colliding filenames | Two files share `getName()` | No storage overwrite; server IDs used |
| Oversized file | Bytes exceed quota | Rejected as early as possible; temp cleaned up |
| Excessive MIME parts | Multipart with thousands of parts | Rejected at ingress limits |
| Mid-stream EOF | Connection drops mid-transfer | Never marked as successful upload |
| One-shot `DataSource` | Single-read stream | Test exposes retry/serializer incompatibility |
| WS-Security Body-only signature | Attachment altered after signing | Never blindly trusted as safe |
| WS-Security signed attachment | One byte flipped in MIME part | Signature verification fails per policy |
| HTTPS/mTLS | Valid vs. invalid certs | Accepted/rejected per trust policy |
| .NET / other Java client | Same WSDL/MTOM policy | Identical bytes, compatible QNames/Faults |
| Retry after timeout | Same idempotency key | No duplicate business documents created |

### 20.2. XML Payload Tests Do Not Verify Attachments

A basic `MockWebServiceServer` test:

```java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

// Inside a test method with configured template and client.
MockWebServiceServer server =
        MockWebServiceServer.createServer(template);

String expectedMetadata = """
    <d:UploadDocumentRequest xmlns:d="urn:example:documents:v1">
      <d:documentId>DOC-1001</d:documentId>
      <d:attachmentContentId>document-1001@example.org</d:attachmentContentId>
    </d:UploadDocumentRequest>
    """;
String responseXml = """
    <d:UploadDocumentResponse xmlns:d="urn:example:documents:v1">
      <d:documentId>DOC-1001</d:documentId>
      <d:accepted>true</d:accepted>
    </d:UploadDocumentResponse>
    """;

server.expect(payload(new StringSource(expectedMetadata)))
      .andRespond(withPayload(new StringSource(responseXml)));

client.upload(approvedPdf, "DOC-1001");
server.verify();
```

This is a **conceptual SwA snippet** using test-fixture `client`/`approvedPdf` and metadata DTOs. The `payload(...)` assertion checks only the **SOAP Body**, not the MIME attachment. Passing only proves XML metadata matched.

To verify parts, add a message-level matcher/inspector suited to your `spring-ws-test` version or run an HTTP integration test. Never claim "SwA works" from XML assertions alone.

### 20.3. Real HTTP MIME Testing

A local HTTP/HTTPS test server can capture **HTTP request bytes**, safely parse MIME multipart, and assert:

1. HTTP request uses `Content-Type: multipart/related` when MTOM/SwA is active.
2. Root MIME part is a SOAP Envelope matching SOAP 1.1/1.2.
3. For MTOM: root XML uses `xop:Include` with `href=cid:...` matching a binary MIME part.
4. For SwA: metadata field `attachmentContentId` matches the MIME `Content-ID`.
5. Binary part has the contract MIME `Content-Type` and bytes matching the source file's SHA-256.
6. Part count does not exceed expectations, with no duplicate CIDs or stray bytes.
7. Partners receive responses/Faults with accurate XSD/WSDL namespaces.

**Do not split MIME manually on boundary strings even in tests.** Use a compliant MIME parser configured with part/size caps and test binary payloads containing special bytes. Tests splitting with `String.split("--boundary")` easily break on binary bytes or complex MIME headers.

### 20.4. MTOM Tests Must Cover Both Directions

A client might **send** MTOM properly yet **fail to read** an MTOM response because the unmarshaller or MIME provider isn't wired correctly. Verify:

- Request JAXB object carries `DataHandler`/`byte[]` per generated binding.
- Response JAXB object returns exact bytes when the partner sends an attachment.
- MIME part streams are not closed before application code finishes reading.
- Receiver resolves Content-IDs and XOP namespaces accurately.
- When a provider falls back to inline Base64 instead of XOP, the contract still works if policy allows.
- Test against an independent stack (such as .NET WCF or another SOAP toolkit) to catch MIME packaging interop bugs.

### 20.5. Standalone Attachment Security Tests

Build fixtures **free of production data** and test:

- Flipping one byte of a part after signing.
- Changing `Content-ID` in MIME without updating `href` in SOAP.
- Changing `application/pdf` to another MIME type.
- Replacing bytes with a compressed archive having an extreme expansion ratio.
- Sending oversized attachments and excessive part counts.
- Sending XML with DTDs/external entities and malformed MIME.

Expected behavior depends on security policy, yet must never be "parser errored and application still returned `accepted=true`". Verify **zero side effects**, temp cleanup, and no secret leakage in errors.

## 21. Operating and Governing Attachments

### 21.1. Multi-Layer Limits

A production policy typically needs:

| Layer | Typical limits to define |
|---|---|
| Reverse proxy/load balancer | Total HTTP request body size, request timeout |
| SOAP message factory | Envelope depth, SAAJ/MIME part handling |
| MIME parser | Part count, per-part size, header length, boundary caps |
| Application | Allowed file types, bytes per document, per-partner quotas |
| Storage | Disk quotas, temp files, retention, lifecycle cleanup |
| Security | WS-Security token/signature/decryption constraints |
| Concurrency | Concurrent uploads, memory/CPU bandwidth |
| Network | Per-operation deadlines and retry policies |

A 10 MiB check inside `AttachmentStager` **does not compensate** if a reverse proxy lets a 2 GiB payload stream into SAAJ beforehand.

### 21.2. Logging and Metrics Without Sensitive Payloads

Log:

- Operation alias and contract version.
- Sanitized `documentId` or non-sensitive alias.
- Normalized/bounded Content-ID if permitted by policy.
- MIME type, byte count, part count, latency.
- Status/fault category, retry count, trace/correlation ID.
- SHA-256 when security policy allows logging fingerprints without disclosure risks.

Never log raw:

- Customer PDFs, images, or documents.
- SOAP `wsse:Security` Headers containing tokens/passwords.
- TLS private keys or keystore passwords.
- `Authorization` headers.
- Malicious file contents dumped as text for debugging.

If raw payload inspection is needed during incidents, use isolated environments, least privilege, and strict retention—never ship attachments to centralized logs by default.

### 21.3. Idempotency and Partially Received Uploads

An upload workflow should distinguish:

```text
RECEIVING  -> bytes arriving, untrusted
STAGED     -> saved to temp and checked for size/checksum
SCANNING   -> checking format/malware
ACCEPTED   -> durably stored and metadata committed
REJECTED   -> discarded, temp cleaned up
```

This is an **illustrative state model**. Production systems need transactions/outbox/reconciliation suited to their storage and DB. A SOAP response `accepted=true` must carry explicit semantics—"temporarily staged" vs. "fully verified"—and never conflate two distinct states if downstream systems care.

If long processing runs via a queue, the SOAP operation can return a tracking ID for polling. In that case, the request's `DataHandler`/stream must be **staged before returning the ACK**, never passing an HTTP-request-scoped resource to a background worker.

## 22. Common Troubleshooting Matrix

| Symptom | Possible cause | How to investigate |
|---|---|---|
| `ClassNotFoundException: jakarta.activation.DataHandler` | Missing Jakarta Activation API/runtime | Check Jakarta stack dependencies |
| `javax.activation.DataHandler cannot be converted` | Mixing Java EE and Jakarta APIs | Align JAXB/Activation codegen and runtime |
| Cannot import `ByteArrayDataSource` | Assumed it lives in `jakarta.activation` | Use `jakarta.mail.util.ByteArrayDataSource` or write a custom `DataSource` |
| Second read on `DataHandler` hits EOF | One-shot `InputStreamDataSource` | Use a repeatable source or stage first |
| `IOException: Stream closed` during SOAP serialize | `InputStream` closed before marshaller read it | Extend source lifetime past end of send |
| Outbound PDF gets generic Content-Type | `FileTypeMap` defaulted to `application/octet-stream` | Set explicit MIME per contract; inspect real file |
| JAXB property is `byte[]` instead of `DataHandler` | XJC binding/schema metadata mismatch | Check generated code and external JAXB bindings |
| `@XmlMimeType` present yet no XOP | MTOM disabled, optimizer inlined, provider/policy | Inspect wire, marshaller, and message factory |
| Valid SOAP Body yet missing MIME part | Missing `addAttachment` or mock only checked XML | Run on-wire multipart test |
| Endpoint sees no attachment | Message factory or Content-ID mismatch | Inspect `MimeMessage`, CIDs, and references |
| Duplicate Content-ID | Client reused static ID across files | Generate unique IDs per message; reject duplicates |
| Valid MIME yet server returns HTTP 415 | Root part binding/Content-Type mismatch | Check SOAP 1.1/1.2 and MTOM/SwA policy |
| SOAP Fault due to invalid attachment | MIME type/size/schema/security error | Verify fault codes/details against contract |
| OOM during file upload | Large SAAJ/JAXB/input buffers with no ingress cap | Enforce hard ingress limits and profile peak heap |
| Tampered file passes SOAP Body signature | Attachment omitted from signature coverage | Enforce WS-Security attachment policy and tamper tests |
| Duplicate file saved after timeout | Retries lack idempotency | Use stable keys and upload status/reconciliation |
| Filename overwrites another file | Trusting client `getName()` | Use server-generated storage IDs and path validation |
| `URLDataSource` probes internal network | Unvalidated URL lacking egress control | Block SSRF with allowlists and network policies |
| Mock tests pass, .NET client fails | Differing MIME/XOP/MTOM serialization | Run cross-platform HTTP integration tests |
| Temp files left behind | Unclear exception/async ownership | Enforce staging/cleanup lifecycles and alerts |
| HTTPS passes yet malware saved | Trusting peer instead of inspecting file | Add scanner, format validation, authorization, quarantine |

## 23. Contract-First Attachment Design Workflow

```mermaid
flowchart TD
    A["Requirement to send binary document"] --> B{"Payload size and client compatibility?"}
    B -->|Small file, inline XML okay| C["Inline xs:base64Binary"]
    B -->|Both sides support MTOM| D["xs:base64Binary + MTOM/XOP"]
    B -->|Legacy SwA partner| E["SOAP Body + MIME Content-ID contract"]
    C --> F["XSD/WSDL + SOAP binding + security policy"]
    D --> F
    E --> F
    F --> G["Jakarta Activation: DataSource + DataHandler where appropriate"]
    G --> H["JAXB/SoapMessage + WebServiceTemplate/Endpoint"]
    H --> I["Ingress limits, identity, file format, checksum"]
    I --> J["WS-Security signature coverage + TLS/mTLS"]
    J --> K["Temp/quarantine + atomic workflow + cleanup"]
    K --> L["Mock + HTTP MIME wire + interop/security/load tests"]
    L --> M["Deploy with quotas, metrics, retention, and retry policies"]
```

Implementation steps:

1. **Confirm the use case:** upload/download, file types, max sizes, attachment counts, sync vs. async processing.
2. **Finalize XSD/WSDL:** request metadata, `xs:base64Binary` for MTOM/inline or reference fields for SwA; define typed faults.
3. **Align wire format with partners:** SOAP 1.1/1.2, MTOM/XOP or SwA, media types, Content-IDs, response attachments, and independent client support.
4. **Pick Activation sources:** `FileDataSource` for authorized files on disk, in-memory sources only for small payloads/fixtures, custom sources with explicit repeatability contracts.
5. **Configure Spring-WS:** `Jaxb2Marshaller`/MTOM or `MimeMessage.addAttachment`, SAAJ factory, and transport sender.
6. **Enforce security policies:** TLS/mTLS, WS-Security, attachment signature coverage, authorization, and anti-replay where needed.
7. **Add limits and cleanup:** ingress payloads, MIME parts, quotas, private temp storage, scanning/format validation, and ownership.
8. **Handle errors cleanly:** missing parts, invalid types, checksum mismatches, storage failures, SOAP Faults/HTTP errors.
9. **Test thoroughly:** Activation unit tests, JAXB/XSD, Spring-WS mocks, real HTTP MIME captures, cross-stack clients, tamper tests, and performance benchmarks.
10. **Operate safely:** monitor latency/byte metrics, storage quotas, certificate rotation, retries/idempotency, retention, and cleanup failure alerts.

### Pre-Production Checklist

- [ ] XSD/WSDL and policies explicitly state inline Base64, MTOM/XOP, or SwA.
- [ ] JAXB bindings (`byte[]` vs. `DataHandler`) match the contract and Jakarta version.
- [ ] No mixing of `javax.activation`/`jakarta.activation` or confusing Jakarta Mail with Activation.
- [ ] `DataSource` specifies proper MIME types, stream lifecycles, and repeatability.
- [ ] `Content-ID`s are unique and XML references resolve to the exact MIME part.
- [ ] Client-supplied filenames/URLs are never used to open arbitrary files or URLs.
- [ ] Ingress caps total request and per-part sizes before SAAJ buffering.
- [ ] Files stream into private quarantine, checked for size/type/checksum and scanned per policy.
- [ ] HTTP(S)/mTLS and WS-Security protect all required nodes and attachments.
- [ ] SOAP Faults, HTTP errors, and I/O errors are distinguished without leaking secrets.
- [ ] Retries carry idempotency keys and handle indeterminate states.
- [ ] Mock and HTTP MIME integration tests verify actual bytes.
- [ ] Heap/GC benchmarks, quotas, cleanup, and retention are verified.

## 24. Practice Exercises

### Exercise A — Distinguishing `DataHandler` and `DataSource`

Write a read-only `InMemoryDataSource` returning `application/octet-stream`. Using `DataHandler`:

1. Read bytes twice and assert equality with `assertArrayEquals`.
2. Call `writeTo` into a `ByteArrayOutputStream` and compare checksums.
3. Call `getOutputStream()` and explain why a read-only source throws `IOException`.
4. Mutate the caller's buffer after constructing the source to verify defensive copying.
5. Explain why `getName()` must never be used directly as a storage path.

### Exercise B — `FileDataSource` and Lifecycle

Prepare a 1 MiB test PDF, build `DataHandler(new FileDataSource(...))`, and send it through a test SOAP gateway. Try:

- Keeping the file alive until the request finishes.
- Deleting the file before the transport reads it.
- Replacing the file mid-request (in an isolated test environment).
- Passing a path containing `../` from input and proving application code rejects it.
- Using a mismatched extension/MIME type and testing format validation.

Explain why the `DataHandler` constructor neither loads the file into memory nor "locks" it against modification.

### Exercise C — MTOM/JAXB

Author an XSD with `xs:base64Binary` and `xmime:expectedContentTypes="application/pdf"`. Generate JAXB using the Jakarta toolchain. If the generated field is `DataHandler`, configure `Jaxb2Marshaller` with MTOM enabled and a compatible SOAP message factory.

Verify:

1. Do small vs. large requests optimize into XOP differently?
2. Does the wire package contain `multipart/related`, `xop:Include`, and a binary MIME part?
3. Does the MIME `Content-ID` match `href`?
4. Does the server read the exact file and SHA-256?
5. Can a different tech stack's client consume the same WSDL?

If the generated field is `byte[]`, inspect your generator/binding rules before adjusting the schema or adding external bindings; **never edit generated classes directly**.

### Exercise D — SwA with Multiple Attachments

Design a SOAP Body:

```xml
<doc:UploadBundleRequest xmlns:doc="urn:example:documents:v1">
  <doc:bundleId>BUNDLE-01</doc:bundleId>
  <doc:documents>
    <doc:document>
      <doc:documentId>DOC-A</doc:documentId>
      <doc:attachmentContentId>a@example.org</doc:attachmentContentId>
    </doc:document>
    <doc:document>
      <doc:documentId>DOC-B</doc:documentId>
      <doc:attachmentContentId>b@example.org</doc:attachmentContentId>
    </doc:document>
  </doc:documents>
</doc:UploadBundleRequest>
```

Attach two MIME parts via `MimeMessage.addAttachment(...)`. The endpoint must select the matching part by CID, reject missing or duplicate CIDs, and never mix up files A and B under concurrent requests.

### Exercise E — Security and Checksums

Create a PDF fixture and compute its SHA-256 during staging. Design negative tests:

- One byte of the file altered while traversing a gateway.
- `Content-ID` changed in XML while the MIME part remains unchanged.
- MIME type `application/pdf` while bytes are plain text.
- Attachment exceeding size limits or abnormally many parts.
- WS-Security signing only the SOAP Body without signing the attachment.

Explain the differences between **checksums to detect corruption**, **signatures to authenticate integrity/origin**, **TLS to protect connections**, and **authorization to grant upload permissions**.

### Exercise F — Load and Resilience

Benchmark 100 KiB, 1 MiB, 10 MiB, and 50 MiB files using inline Base64, MTOM, and SwA:

1. Measure actual HTTP request sizes.
2. Measure peak heap/GC, disk I/O, and marshal/transport durations.
3. Test 1, 10, and 50 concurrent uploads.
4. Inject mid-transfer timeouts and network resets.
5. Check whether temp files are orphaned and whether idempotency prevents duplicates.
6. Recommend limits aligned with SLOs; never claim "`DataHandler` = zero-copy".

## 25. Summary

**`DataSource` defines how to access data and MIME metadata; `DataHandler` wraps that source so Java APIs, JAXB, and MIME attachments can process content smoothly.** `FileDataSource` fits managed files on disk, in-memory sources fit small payloads, and custom `DataSource`s are safe only when stream lifecycles, repeatability, cleanup, and size limits are explicitly designed.

In Spring Web Services, **inline `xs:base64Binary`**, **MTOM/XOP**, and **SOAP with Attachments** address related needs yet **differ in contract and wire representation**. MTOM preserves binary data semantics inside the XML Infoset; SwA requires explicit linking between the SOAP Body and MIME parts. Never assume `@XmlMimeType` or `DataHandler` means every client or serializer has MTOM turned on.

For reliable enterprise integrations, keep **XSD/WSDL as the contract source**, **JAXB/Activation** for data handling, **Spring-WS endpoints/clients/message factories** for SOAP/MIME, **SOAP Faults** for contract error reporting, and **TLS/mTLS/WS-Security** for transport/message protection per policy. Prove safety and interoperability by testing **actual bytes, MIME Content-IDs, streaming/lifetimes, resource caps, attachment signatures, and retry/idempotency**—not merely that XML payloads look right or JAXB marshalling didn't throw an exception.
