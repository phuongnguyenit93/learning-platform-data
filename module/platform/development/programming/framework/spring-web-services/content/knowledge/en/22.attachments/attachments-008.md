# Size Limits, Buffers, Temporary Files, and Data Stream Lifecycles

With **Spring Web Services (Spring-WS)**, sending small XML SOAP requests/responses is straightforward. However, a service integrating PDF documents, images, drawings, receipts, or enterprise records often handles **SOAP attachments** tens of MiB in size, sometimes with multiple files per request. In that setting, JAXB/XSD/WSDL correctness is only half the story: the backend must also protect **heap, buffers, temporary disk, file descriptors, connections, processing time, and sensitive data**.

This lesson belongs to the **Attachments** chapter of the `SPRING_WEB_SERVICES` module, set in a **contract-first** context: XSD/WSDL define request/response structures; JAXB/OXM maps XML; endpoints and `WebServiceTemplate` handle SOAP communication; and `MimeMessage`/`Attachment` provide binary access. SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing make upload/download workflows safe and reliable across enterprise systems.

**Core message:** *HTTP caps do not replace checking real attachment sizes; a 64 KiB buffer in the endpoint does not prove the whole pipeline streams; temporary files do not guarantee cleanup after a crash; and an attachment's `InputStream` must never outlive the SOAP exchange.*

Examples target Java 17+, Spring-WS 4.1.x, and Jakarta JAXB. Quotas are **illustrative**, not Spring Boot or Spring-WS defaults. Application-specific types are explicitly noted. Verify your exact message factory version and provider guarantees before production.

## Learning Objectives

1. Distinguish SOAP Body, SwA, MIME multipart, MTOM/XOP, `xs:base64Binary`, and `DataHandler`.
2. Enforce limits on **HTTP entities, XML payloads, MIME part count, per-part size, total bytes, temp space, and concurrency**.
3. Understand `getSize() == -1`, why `Content-Length` is untrustworthy, and why actual bytes must be counted.
4. Compare `SaajSoapMessageFactory` with `AxiomSoapMessageFactory` and their caching knobs.
5. Manage ownership of `InputStream`, `InputStreamSource`, `DataHandler`, and outbound source files.
6. Implement readers with **bounded buffering, try-with-resources, checksums, staging files, and cleanup**.
7. Handle oversized files, disconnects, timeouts, full temp disks, partial uploads, and file scanning.
8. Distinguish library temp files, application staging files, and durably persisted objects.
9. Test memory/disk/concurrency, SOAP Faults, XML security, WS-Security, transport, and client interoperability.

## 1. The `UploadDocument` Scenario with a PDF File

A partner invokes `UploadDocument` over SOAP. The Body carries metadata, while the PDF sits in a MIME part:

~~~xml
<doc:UploadDocumentRequest xmlns:doc="urn:example:documents:v1">
  <doc:requestId>REQ-2026-001</doc:requestId>
  <doc:documentId>DOC-42</doc:documentId>
  <doc:contentId>invoice-42@example.test</doc:contentId>
  <doc:declaredSize>15728640</doc:declaredSize>
  <doc:sha256>aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa</doc:sha256>
</doc:UploadDocumentRequest>
~~~

This is **metadata Body XML from an illustrative SwA contract**; `contentId` maps to a MIME `Content-ID` per application rules. It is **not** standard XML for every MTOM service. With MTOM/XOP, the Body typically holds an `xs:base64Binary` element with `xop:Include href="cid:..."` and a different JAXB mapping.

Suppose the PDF is exactly **15 MiB**; client-declared `declaredSize` is merely a hint. The backend must still measure the **actual** stream size. A client might send a wrong `Content-Length`, omit `Content-Length` (chunked), or disconnect mid-transfer.

### 1.1. Lifecycle and Cost Hotspots

~~~mermaid
flowchart TD
    A["SOAP client + binary source"] --> B["TLS / gateway / HTTP connector"]
    B --> C["MIME parser + SOAP message factory"]
    C --> D["Endpoint: XSD / metadata / authorization"]
    D --> E["Bounded stream copy"]
    E --> F["Application staging file"]
    F --> G["Hash + type scan + malware policy"]
    G --> H["Durable object/quarantine storage"]
    H --> I["DB status + SOAP response"]
    E -. "Too large / IOException" .-> X["Close + delete app temp"]
    G -. "Rejected" .-> X
~~~

If the parser already loaded the entire attachment onto the heap **before** the endpoint copied with a 64 KiB buffer, the service can still suffer huge heap spikes. Measure every layer, not just `Files.copy`.

### 1.2. Four Non-Equivalent Byte Counts

| Concept | Contents | Boundary |
| --- | --- | --- |
| HTTP wire bytes | Headers, SOAP Envelope, MIME boundaries, file parts | Gateway/transport |
| XML payload bytes | Parsed XML, potentially containing base64 text | XML parser/XSD |
| Decoded attachment bytes | Actual bytes read from `Attachment.getInputStream()` | Application quota |
| Durable object bytes | Bytes stored after processing/transforms/scans | Storage/quota |

Base64 in SOAP XML expands wire size by roughly **4/3** over raw binary (before XML overhead). SwA or MTOM/XOP avoids that expansion on the wire, yet **does not guarantee end-to-end zero-copy**.

## 2. MIME Multipart, SwA, and MTOM/XOP

An SwA message typically uses `multipart/related`: the root MIME part holds the SOAP Envelope, and other parts carry binary payloads:

~~~text
HTTP Content-Type: multipart/related; boundary="b-001"; ...

--b-001
Content-Type: text/xml; charset=UTF-8
Content-ID: <root@example.test>

<soap:Envelope>... metadata ...</soap:Envelope>

--b-001
Content-Type: application/pdf
Content-ID: <invoice-42@example.test>

<binary PDF bytes>
--b-001--
~~~

This is a **conceptual sketch**, not a complete MIME stream: CRLFs, transfer encodings, root `start` parameters, and SOAP-version-specific `Content-Type`s must be generated by libraries. SOAP 1.1 and SOAP 1.2 use different root-part media types.

### 2.1. Manual SwA vs. MTOM

| Criterion | Separate SwA attachment | MTOM/XOP |
| --- | --- | --- |
| Body XML | May contain a `Content-ID` reference per profile | Holds logical `xs:base64Binary` value |
| Binary part | Separate MIME attachment | XOP package MIME part referenced by `xop:Include` |
| WSDL/XSD | Must specify MIME attachment contract/profile | XML Infoset conforms to `base64Binary` schema |
| Java API | `MimeMessage.getAttachments()`, `addAttachment(...)` | `Jaxb2Marshaller`/JAXB `DataHandler` or `byte[]` |
| Memory optimization | Depends on provider and app code | Depends on mapping, serializer, and provider |
| Built-in file limit? | **No** | **No** |

Calling `Jaxb2Marshaller.setMtomEnabled(true)` enables OXM MTOM support. Simply setting the flag **does not prove** binaries travel as MIME parts or that large payloads avoid materializing as `byte[]`. Verify multipart `Content-Type`, `xop:Include`, MIME parts, and peak heap on the real path.

### 2.2. Illustrative Contract-First XSD

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:d="urn:example:documents:v1"
    targetNamespace="urn:example:documents:v1"
    elementFormDefault="qualified">
  <xs:element name="UploadDocumentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="xs:string"/>
        <xs:element name="documentId" type="xs:string"/>
        <xs:element name="contentId" type="xs:string"/>
        <xs:element name="declaredSize" type="xs:nonNegativeInteger"/>
        <xs:element name="sha256" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
  <xs:element name="UploadDocumentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="documentId" type="xs:string"/>
        <xs:element name="state" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

This is the **Body XSD** for the SwA example and **does not constrain MIME parts**. `maxLength` on `contentId` or `sha256` does not cap PDF size. You need a WSDL/SOAP MIME binding or partner profile, plus runtime size and security policies. Under MTOM, a distinct contract might declare `<xs:element name="documentBytes" type="xs:base64Binary"/>`; keep the two contracts clearly separated.

`Content-Type: application/pdf` and `.pdf` filenames are **client-declared data** and do not prove a file is genuinely a PDF. Use safe content sniffing, hashes, scanners, and business allowlists; never execute or run untrusted parsers on unverified files.

## 3. Defense via Multi-Layer Limits

No single setter on `@Endpoint` or `WebServiceTemplate` caps every aspect of a SOAP attachment:

| Layer | Example limit | Reason |
| --- | --- | --- |
| Gateway/WAF | Max HTTP request entity, rate limit, timeout | Block early before JVM |
| HTTP connector | Request size, header cap, read timeouts | Prevent slowloris / long-held connections |
| MIME decoder | Part count, MIME headers, nesting depth | Stop thousands of tiny parts |
| XML parser | Payload bytes, depth, entities/DTD | XML DoS / XXE |
| SOAP endpoint | Attachment count, per-part size | Enforce use-case boundaries |
| Per stream | Count actual decoded bytes | Never trust declared size |
| Per request | Total decoded bytes across all parts | Prevent N near-max files |
| Memory | Bounded buffers and max in-flight requests | Prevent OOM |
| Temp disk | Per-request, per-tenant, and global quotas | Prevent disk and inode exhaustion |
| Durable storage | Max object size, lifecycle, retention | Control long-term consumption |
| Outbound response | Max attachments, write timeouts | Prevent download DoS |

**Example policy (not a real Spring Boot configuration):**

~~~yaml
uploadPolicy:
  httpEntityLimitBytes: 29360128       # 28 MiB
  soapXmlLimitBytes: 262144            # 256 KiB
  attachmentCountLimit: 2
  singleAttachmentLimitBytes: 20971520 # 20 MiB
  totalDecodedLimitBytes: 25165824     # 24 MiB
  maxConcurrentRequests: 20
  copyBufferBytes: 65536               # 64 KiB
  tempGlobalQuotaBytes: 536870912      # 512 MiB
~~~

These numbers must be **enforced in practice** across gateway/provider/Java, sized to SLAs with headroom for MIME overhead. An illustrative YAML policy does nothing on its own. Never assume `spring.servlet.multipart.max-file-size` applies to SOAP `multipart/related`: most Servlet multipart handlers target `multipart/form-data`, whereas SOAP uses its own MIME parser path.

### 3.1. Keep Byte Units Clear

- 1 KiB = 1,024 bytes; 1 MiB = 1,048,576 bytes.
- 20 MiB equals `20L * 1024 * 1024`, not 20,000 bytes.
- 20 MiB binary encoded as inline Base64 in the Body needs nearly 26.7 MiB of characters before XML overhead.
- `maxConcurrentRequests × copyBufferBytes` counts only **Java copy buffers**, excluding parsers, JAXB, transport buffers, threads, and caches.
- If 20 concurrent uploads can each spool 20 MiB, staging disk needs at least ~400 MiB **for primary payloads alone**, before provider MIME caches and crash leftovers.

### 3.2. Do Not Rely on `Content-Length` or `declaredSize`

`Content-Length` may be absent with HTTP chunking, altered by proxies/decompression, or reflect the **multipart entity** rather than an individual file. Client-declared `declaredSize` can be wrong. Spring-WS `Attachment.getSize()` returns **`-1` when size is unknown**. All three are useful only for **early rejection**; hard enforcement must count actual bytes from `InputStream`.

If the system unpacks ZIP/gzip files, enforce caps on both **compressed** and **decompressed** bytes, entry counts, nesting depth, and extraction paths to stop zip bombs. Capping HTTP at 28 MiB will not stop a small ZIP from expanding into gigabytes.

## 4. RAM and Buffering in Message Factories

### 4.1. SAAJ/DOM

`SaajSoapMessageFactory` builds on SAAJ/DOM; the SOAP XML tree resides in memory. MIME parts may also pass through memory or temp storage depending on the Jakarta SAAJ implementation. **Do not claim** every SAAJ provider holds every attachment in a single `byte[]`, yet always profile heap because DOM/XML, JAXB, logging, and buffers compound.

~~~text
TCP/TLS → HTTP parser → MIME headers/parts
                    → SOAP DOM or StAX cursor
                    → JAXB / DataHandler / byte arrays
                    → application buffer / temp staging
~~~

A pipeline can allocate multiple copies across these stages, though **not every step copies**. Measure real memory with a profiler and integration tests using your exact provider and message factory.

### 4.2. Avoid `readAllBytes()` on Unbounded Data

~~~java
// WRONG: no limit, stream unclosed, risks OOM.
byte[] whole = attachment.getInputStream().readAllBytes();
saveToDatabase(whole);
~~~

Even wrapped in `try-with-resources` to close the stream, `readAllBytes()` can allocate an unbounded `byte[]`. Use byte arrays only for **tiny, strictly bounded** payloads; use bounded stream copying and staging for large files.

### 4.3. Shared Data Sources

| Resource | Characteristics | When to use |
| --- | --- | --- |
| `ByteArrayResource` | Keeps bytes on heap, opens fresh stream each time | Small files |
| `FileSystemResource` | Opens fresh stream from file each time | Source file survives until send completes |
| `InputStreamResource` | Usually single-use stream | **Unsuitable** when serializer may reopen |
| Custom `InputStreamSource` | Must return a fresh stream on each `getInputStream()` | Replayable sources with clear ownership |
| `jakarta.activation.DataHandler` | `DataSource` abstraction for MIME/JAXB | SwA/MTOM; implementation-dependent |

Per `MimeMessage.addAttachment(contentId, InputStreamSource, contentType)`, the underlying MIME provider **may invoke `getInputStream()` multiple times**. Passing an `InputStreamResource` wrapping a single-use stream risks truncated data on a second serialization pass.

## 5. Axiom Caching and Streaming Trade-Offs

`AxiomSoapMessageFactory` builds on AXIOM/StAX and exposes four primary setters:

| Setter | Default in Spring-WS 4.1.x | Meaning |
| --- | --- | --- |
| `setPayloadCaching(boolean)` | `true` | Allows SOAP Body to be re-read |
| `setAttachmentCaching(boolean)` | `false` | Caches large attachments to disk |
| `setAttachmentCacheThreshold(int)` | 4096 bytes | Threshold for spooling attachments to disk |
| `setAttachmentCacheDir(File)` | `java.io.tmpdir` | Directory for MIME attachment cache |

**The two caches are independent.** Spooling attachments to disk lowers memory usage without capping payload size. `attachmentCacheThreshold=65536` means **spool above 64 KiB** (when `attachmentCaching` is on)—it **does not reject files >64 KiB**.

### 5.1. Example Creating `AxiomSoapMessageFactory`

~~~java
import java.io.File;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.axiom.AxiomSoapMessageFactory;

@Configuration(proxyBeanMethods = false)
class SoapMessageFactoryConfig {
    @Bean
    AxiomSoapMessageFactory messageFactory() {
        AxiomSoapMessageFactory factory =
            new AxiomSoapMessageFactory();
        factory.setPayloadCaching(true);
        factory.setAttachmentCaching(true);
        factory.setAttachmentCacheThreshold(64 * 1024);
        factory.setAttachmentCacheDir(
            new File("/var/lib/soap/attachment-cache"));
        return factory;
    }
}
~~~

The example directory must **exist, be writable, have restricted permissions, and be monitored**. AXIOM dependencies must match your Spring-WS/runtime versions. In Spring Boot, avoid registering duplicate `messageFactory` beans without understanding auto-configuration. Providers and serializers optimize differently, so measure throughput, memory, and disk in real tests.

### 5.2. Disabling `payloadCaching` Can Break Validation

~~~java
factory.setPayloadCaching(false);
~~~

Per official docs, `payloadCaching=false` makes the SOAP Body **readable only once**. Components reading the Body before the endpoint—such as `PayloadRootAnnotationMethodEndpointMapping`, `PayloadValidatingInterceptor`, and `PayloadLoggingInterceptor`—break in that flow because they consume the stream. If you truly require single-pass processing, choose a non-Body endpoint mapping (such as `SOAPAction`-based) and redesign validation/logging accordingly. **Never lower RAM by accidentally disabling schema validation.**

### 5.3. Library Temp Cache Differs from Application Staging

| File kind | Owner | Cleanup |
| --- | --- | --- |
| AXIOM attachment cache | MIME/message factory/provider | Provider lifecycle; monitor orphans |
| HTTP/container temp | Transport/Servlet | Container contract/config |
| Application staging temp | **Application** | `try/finally`, delete unless promoted |
| Persisted business object | Storage/application | Retention, quotas, GC |
| Outbound client source file | Client application | Keep alive until transport finishes |

**Never wipe all of `java.io.tmpdir`** at the end of a SOAP request: it holds files from concurrent requests and other libraries. Equally, do not assume provider temp caches survive crashes cleanly—implement monitoring, ownership, retention, and orphan sweeping per policy.

## 6. `InputStream`: Who Opens It, Who Closes It, and When?

Spring-WS APIs:

~~~text
org.springframework.ws.mime.MimeMessage
  getAttachments()                                      Iterator<Attachment>
  getAttachment(String contentId)                        Attachment or null
  addAttachment(String contentId, File file)
  addAttachment(String contentId, InputStreamSource src, String type)
  addAttachment(String contentId, DataHandler handler)

org.springframework.ws.mime.Attachment
  getContentId()                                         String
  getContentType()                                       String
  getSize()                                              long (may be -1)
  getInputStream()                                       InputStream
  getDataHandler()                                       jakarta.activation.DataHandler
~~~

Per the Spring-WS Javadoc, **the caller of `Attachment.getInputStream()` is responsible for closing the stream**. Always use `try-with-resources` where you read:

~~~java
try (InputStream in = attachment.getInputStream()) {
    // Bounded read/copy while the SOAP message is still active.
}
~~~

Never return an `InputStream` from an endpoint into an `@Async` worker; once the response is sent, the message factory, HTTP connection, or temp cache may release the data. For asynchronous processing, **before returning an acknowledgement**, save the payload into durable storage with explicit policies and pass an **immutable reference**—never an open stream—to the worker.

### 6.1. Ownership Matrix

| Resource | Owner | When to close or keep alive |
| --- | --- | --- |
| `InputStream` from `Attachment.getInputStream()` | **Calling code** | Close immediately in the same scope via `try-with-resources` |
| `MimeMessage` / `SoapMessage` / `MessageContext` | Spring-WS/message factory | Single SOAP exchange; do not retain past request end |
| HTTP connection managed by `WebServiceTemplate` | Transport/template | Framework closes or returns to pool per lifecycle |
| Local Java `byte[]` / 64 KiB buffer | Application | Do not cache per request; eligible for GC afterward |
| Application `Files.createTempFile` | **Application** | Delete on failure, promote, or retain intentionally |
| Axiom temp MIME cache | Provider | Provider lifecycle; monitor orphan files |
| Outbound source file in `addAttachment(...)` | Client application | **Must exist until serialization/send completes** |
| Object store / quarantine file | Storage/application | Per retention, ACLs, and workflow state |

An `InputStreamSource` must open a **fresh stream every time `getInputStream()` is called**; never wrap an already-consumed `InputStream` and return it repeatedly. Conversely, when you **receive** a stream from `Attachment.getInputStream()`, close it yourself instead of assuming the HTTP container will do it.

### 6.2. Single-Pass Read or Multi-Pass Read?

A provider may cache to support re-reads, yet business logic should never require reading an unguaranteed source three times. A clean pipeline:

~~~text
MIME attachment stream
   ↓ single pass, bounded
Application staging file + SHA-256
   ↓ reopened from staged file (application-owned resource)
Scanner / file signature validation
   ↓ if valid
Promote to durable store / quarantine
~~~

This concentrates I/O risk in one layer, enforces exact byte limits, and produces a checksum for every file without holding it on the heap.

### 6.3. Danger of Single-Use Streams

Never pass an `InputStreamResource` backed by an open stream into `MimeMessage.addAttachment(String, InputStreamSource, String)` expecting multi-pass serialization to succeed. Spring-WS Javadoc explicitly warns the provider **may call `getInputStream()` multiple times**.

- `FileSystemResource` is preferred when a file exists on disk and stays alive through send completion.
- `ByteArrayResource` opens fresh streams while holding all bytes in RAM; use only for small, bounded payloads.
- Custom `InputStreamSource`s must actively supply replayable streams with clear lifecycles.
- `DataHandler` is just an abstraction; a poorly written custom `DataSource` can still be single-use.

## 7. Bounded Copy Without Relying on `getSize`

The Java utility below fits inside an ingestion service. It avoids loading the file into an array, uses a fixed buffer, and aborts as soon as actual bytes exceed the limit.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;

public final class BoundedAttachmentCopy {
    private BoundedAttachmentCopy() {}

    public static long copy(
            InputStream source,
            OutputStream target,
            long maxBytes,
            MessageDigest digest) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be nonnegative");
        }

        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        int read;

        while ((read = source.read(buffer)) != -1) {
            if (read == 0) {
                // With buffer length > 0, reject providers returning
                // zero bytes repeatedly to prevent infinite CPU spin.
                throw new IOException("Input stream made no progress");
            }
            // Avoid overflow in total + read.
            if (read > maxBytes - total) {
                throw new AttachmentTooLargeException(
                    "Attachment exceeds allowed size");
            }

            target.write(buffer, 0, read);
            digest.update(buffer, 0, read);
            total += read;
        }

        return total;
    }

    public static final class AttachmentTooLargeException
            extends IOException {
        public AttachmentTooLargeException(String message) {
            super(message);
        }
    }
}
~~~

This method **does not close** `source` or `target`, leaving stream ownership with the caller. An `IOException` mid-loop does not auto-delete the temp file; the caller wrapping `copy` must use `try-with-resources` and `finally`.

Checking `read > maxBytes - total` prevents integer overflow. Since `total` is always non-negative and never exceeds `maxBytes`, subtraction is safe. Stopping **immediately upon exceeding the cap** prevents writing extra bytes to staging; even on the final 64 KiB read, total written bytes never exceed the limit.

### 7.1. Why Not Just `InputStream.transferTo`?

~~~java
// No built-in maxBytes: if source is huge or unbounded,
// this copy can fill the disk before the endpoint notices.
try (InputStream in = attachment.getInputStream();
     OutputStream out = Files.newOutputStream(staging)) {
    in.transferTo(out);
}
~~~

`transferTo` is fine for trusted sources or when wrapped by a genuinely bounded stream. For external SOAP attachments, enforce quotas on the **actual byte stream**—never check `getSize()` once and then call unbounded `transferTo`.

### 7.2. Capping Total Size Across Multiple Attachments

If an operation accepts two files, check both **each file `<= 20 MiB`** and **total `<= 24 MiB`**. Track `long remainingTotal`, and for each part apply:

~~~java
long limitForThisPart = Math.min(
    maxSingleAttachmentBytes, remainingTotalBytes);

long copied = BoundedAttachmentCopy.copy(
    input, output, limitForThisPart, sha256);

remainingTotalBytes -= copied;
~~~

Subtract from `remainingTotalBytes` **only after a file is read cleanly and accepted**, deleting staged parts on failure. With multiple files, commit/response semantics may be **all-or-nothing** or partial acceptance per WSDL; make the policy explicit and never let one completed file leak into durable storage when the batch must roll back.

### 7.3. Counting Attachments Before Opening Streams

In an operation allowing **strictly one** MIME attachment:

~~~java
import java.util.Iterator;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.soap.SoapMessage;

public static Attachment requireSingleAttachment(SoapMessage soap) {
    Iterator<Attachment> parts = soap.getAttachments();

    if (!parts.hasNext()) {
        throw new IllegalArgumentException("Missing attachment");
    }

    Attachment attachment = parts.next();
    if (parts.hasNext()) {
        throw new IllegalArgumentException("Too many attachments");
    }

    return attachment;
}
~~~

Counting attachments here happens **only after the parser builds the MIME part list**. You still need MIME parser/gateway limits to stop a request with thousands of parts from exhausting resources before the endpoint reaches this line.

`Attachment.getContentId()` may or may not include angle brackets depending on the provider. When the Body references `cid:...`, handle **RFC 2392** URL-encoding, check for duplicate IDs, namespaces, and types—never compare unnormalized strings or let clients derive file paths from Content-IDs.

## 8. Building Safe File Staging in an Endpoint

A resilient design places copying/scanning inside an **application ingestion service**, while `@Endpoint` receives JAXB metadata and extracts streams from `SoapMessage`. Below is an illustrative lifecycle-managed skeleton:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import org.springframework.ws.mime.Attachment;

public final class AttachmentStager {

    private final Path privateStagingDirectory;
    private final long maxBytes;

    public AttachmentStager(
            Path privateStagingDirectory, long maxBytes) {
        this.privateStagingDirectory = privateStagingDirectory;
        this.maxBytes = maxBytes;
    }

    public StagedFile stage(Attachment part)
            throws IOException, NoSuchAlgorithmException {

        long sizeHint = part.getSize();
        if (sizeHint >= 0 && sizeHint > maxBytes) {
            throw new BoundedAttachmentCopy.AttachmentTooLargeException(
                "Attachment exceeds allowed size");
        }

        // Directory must be provisioned with proper permissions upfront.
        Path temp = Files.createTempFile(
            privateStagingDirectory, "soap-", ".partial");
        boolean retained = false;

        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            long size;

            try (InputStream in = part.getInputStream();
                 OutputStream out = Files.newOutputStream(temp)) {
                size = BoundedAttachmentCopy.copy(
                    in, out, maxBytes, digest);
            }

            String sha256 = java.util.HexFormat.of()
                .formatHex(digest.digest());

            StagedFile result = new StagedFile(
                temp, size, sha256);

            // Transfer file ownership to caller; caller must
            // clean up or promote on completion or failure.
            retained = true;
            return result;
        }
        finally {
            if (!retained) {
                Files.deleteIfExists(temp);
            }
        }
    }

    public record StagedFile(
        Path path, long sizeBytes, String sha256) {}
}
~~~

`stage` only performs **temporary** storage—it does not guarantee valid file contents, run AV scans, or commit business state. The caller receiving `StagedFile` becomes **the new file owner** and must clean it up in `finally` on rejection or move it to durable storage.

This snippet does not configure OS permissions on `privateStagingDirectory`. In production, provision a dedicated directory owned by the service account with restrictive umask/ACLs, quotas, no caller-derived paths, and no execute permissions. Never trust client filenames; `Files.createTempFile` generates random names to prevent collisions, path traversal, and overwrites.

### 8.1. Endpoint Facade Calling the Staging Service

~~~java
import java.nio.file.Files;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapMessage;

@Endpoint
public final class UploadDocumentEndpoint {

    private final AttachmentStager stager;
    private final DocumentIngestionUseCase useCase;

    public UploadDocumentEndpoint(
            AttachmentStager stager,
            DocumentIngestionUseCase useCase) {
        this.stager = stager;
        this.useCase = useCase;
    }

    @PayloadRoot(
        namespace = "urn:example:documents:v1",
        localPart = "UploadDocumentRequest")
    @ResponsePayload
    public UploadDocumentResponse upload(
            @RequestPayload UploadDocumentRequest request,
            MessageContext context) throws Exception {

        // WS-Security/authorization must already pass per policy.
        SoapMessage soap = (SoapMessage) context.getRequest();
        Attachment part = requireSingleAttachment(soap);

        // Also check Content-ID, type, declaredSize, policy,
        // and duplicate detection per actual contract.
        AttachmentStager.StagedFile staged =
            stager.stage(part);

        try {
            return useCase.acceptStagedDocument(
                request, staged);
        }
        finally {
            // Contract: useCase has copied data to durable storage
            // or rejected it; NEVER keep the staging path after return.
            Files.deleteIfExists(staged.path());
        }
    }
}
~~~

This is a **Java sketch with hypothetical application types**: `UploadDocumentRequest`/`Response` are generated by JAXB/XJC, `DocumentIngestionUseCase` is project-defined, and `requireSingleAttachment` comes from section 7.3 (import statically or qualify it). Here the contract specifies that **`useCase` processes synchronously without retaining staging ownership**, so the endpoint deletes the file in `finally` even on success. If `useCase` only enqueues a job, switch to **durable quarantine / ownership transfer** and adjust the response milestone—never retain a deleted path.

If you want to `move` staging into durable storage on the same filesystem, track a clear `promoted` flag and only delete the source if it still exists. Never design loose ownership where `useCase` "might keep the file". Failing to delete a temp file after the use case committed should not turn a committed response into a failure—use idempotency, status queries, and cleanup failure logging instead of pretending rollback happened.

### 8.2. Proper Timing for Scanning and Publishing Status

For sensitive or potentially malicious files:

1. Verify WS-Security/TLS/authz + Body XSD/metadata per policy.
2. Bounded-copy into a private staging/quarantine area.
3. Validate checksum, format, and declared size; run malware scans per policy.
4. For synchronous scans: promote to storage **only after scanning passes**, then update DB metadata.
5. For asynchronous scans: persist durable quarantine/job state **before** returning `PENDING_SCAN`; never return `AVAILABLE` before scanning finishes.
6. Serve downloads solely from storage subject to status and authorization checks.

`sha256` verifies integrity when compared against a trusted hash, yet **does not authenticate client identity** and **does not prove a file is malware-free**. If the client supplies its own hash, an attacker can compute the hash of a malicious file; pair with WS-Security/authentication and independent scanning.

## 9. Temporary File Lifecycles: Failures, Crashes, and Durable Commits

### 9.1. Milestones That Must Not Be Collapsed Into One

~~~text
M1 HTTP receiver begins receiving multipart
  ↓
M2 MIME parser constructs Attachment
  ↓
M3 Application finishes copying into staging file
  ↓
M4 Checksum/type/AV policies complete
  ↓
M5 Durable object/quarantine storage confirms write
  ↓
M6 Database commits business state + idempotency
  ↓
M7 SOAP response written/sent
  ↓
M8 Client receives response
~~~

- **M3** does not mean the file is durably stored, since staging may sit on ephemeral disk.
- **M5** does not automatically commit the database transaction.
- **M6** does not prove the SOAP response reached the client.
- **M7** does not prove the partner received it across network resets.
- **M8** generally lacks server-side confirmation without a dedicated acknowledgement protocol.

If a response drops after storage and DB commit, the client retries `UploadDocument` with the **same business `requestId`** per contract, and the server handles it idempotently. Never create a second document or version just because the prior call timed out.

### 9.2. Cleanup on Completion or Error

Pattern where **the application owns staging**:

~~~java
AttachmentStager.StagedFile staged = stager.stage(part);
try {
    validateDeclaredSizeAndHash(request, staged);
    scanOrQuarantineAccordingToPolicy(staged);
    durableStorage.storeFromPath(staged.path());
    return saveMetadataAndBuildReceipt(request, staged);
}
finally {
    Files.deleteIfExists(staged.path());
}
~~~

`validateDeclaredSizeAndHash`, `scanOrQuarantineAccordingToPolicy`, `durableStorage.storeFromPath`, and `saveMetadataAndBuildReceipt` are **application pseudocode**, not Spring-WS APIs. Handle errors if `deleteIfExists` fails without masking the primary exception. Log/emit metrics on cleanup failures and let an orphan-sweeping job clean leftovers.

### 9.3. Atomic Move Does Not Create a Transaction Across DB and Object Store

If staging and durable directories share a filesystem, `Files.move(..., ATOMIC_MOVE)` can move atomically at the filesystem level when supported. However:

- `ATOMIC_MOVE` may be unsupported, throwing `AtomicMoveNotSupportedException`.
- Atomic move is not equivalent to `fsync`/durability across power loss.
- Atomic move does not enlist the database metadata transaction.
- Object store `PUT` and database commits belong to two separate systems.

Coordinate them with a state machine like `STAGED → SCANNING → AVAILABLE / REJECTED`, durable jobs/outboxes, and reconciliation/compensation. Never report `AVAILABLE` before durability and checks complete. When staging exists only for synchronous processing, temp files are deleted on request exit; async jobs need **dedicated durable storage**, never using a temp directory as a queue.

### 9.4. Process Crashes Skip `finally`

`finally` runs on normal control flow and Java exceptions, **not on `kill -9`, power loss, or forced container eviction**. Therefore, whenever the app creates temp files, also implement:

- Quotas and permissions on the staging directory.
- An orphan reaper scanning by **age + ownership + recorded state**—never deleting files belonging to active in-flight requests.
- TTLs for `STAGED`/`PENDING_SCAN` reconciled against DB/object storage.
- Disk/inode limits and alerts on orphan file growth.
- Avoiding plaintext secrets on disk; encrypt sensitive temp data at rest where required.

Never sweep solely by timestamp if legitimate uploads can run long or stall; coordinate via heartbeats, state records, or leases.

## 10. SOAP Client: Sending Attachments Without Holding Whole Files in RAM

On `WebServiceTemplate`, build the SOAP Body inside the callback and add the MIME part via `MimeMessage.addAttachment`.

### 10.1. `FileSystemResource` and Explicit `Content-Type`

~~~java
import java.nio.file.Path;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;

import org.springframework.core.io.FileSystemResource;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapMessage;

public final class DocumentSoapClient {
    private final WebServiceTemplate template;
    private final String uri;

    public DocumentSoapClient(WebServiceTemplate template, String uri) {
        this.template = template;
        this.uri = uri;
    }

    public Boolean send(
            Path sourcePath, String bodyXml, String contentId) {

        return template.sendAndReceive(
            uri,
            request -> {
                if (!(request instanceof SoapMessage soap)) {
                    throw new IllegalStateException("SOAP required");
                }

                Transformer tr = TransformerFactory
                    .newInstance().newTransformer();

                tr.transform(
                    new StringSource(bodyXml),
                    soap.getPayloadResult());

                soap.addAttachment(
                    contentId,
                    new FileSystemResource(sourcePath),
                    "application/pdf");
            },
            response -> {
                // For real responses: parse QName, XSD, SOAP Fault,
                // and business payload per contract.
                return Boolean.TRUE;
            });
    }
}
~~~

This uses `WebServiceTemplate.sendAndReceive(String uri, WebServiceMessageCallback, WebServiceMessageExtractor<T>)`. `bodyXml` is assumed to be **application-constructed XSD-compliant XML**, never concatenated from unescaped/unvalidated user strings. Production clients should marshal JAXB objects or use safe XML writers to prevent XML injection.

**Advantage of `FileSystemResource`:** it opens a fresh stream whenever the MIME serializer asks, so the app **does not** call `Files.readAllBytes(sourcePath)` to wrap in a `ByteArrayResource`. Still, never promise zero-copy: serializers, SAAJ/Axiom, and HTTP clients may cache or buffer downstream.

### 10.2. Keep the Source File Alive Until Sending Completes

~~~java
Path tempSource = Files.createTempFile(
    privateOutboundDir, "soap-out-", ".pdf");

try {
    prepareValidatedPdf(tempSource);
    client.send(tempSource, safeBodyXml, contentId);
}
finally {
    Files.deleteIfExists(tempSource);
}
~~~

`prepareValidatedPdf` is hypothetical application code. This pattern fits **synchronous `sendAndReceive`**: wait until the method returns or throws before deleting the application-created source file. If the client performs an **async send/queue** or returns before serialization/transport finishes, the source file must **remain alive and owned** until real completion—never delete immediately upon enqueueing.

As with inbound cleanup, log/alert on `deleteIfExists` failures with an orphan reaper, and preserve the primary exception if cleanup also throws.

### 10.3. Why Not Just Call `addAttachment(File)`?

`MimeMessage.addAttachment(String, File)` exists, yet Spring-WS Javadoc notes **content type is inferred from the filename**. When temp files are named `upload-123.tmp`, the provider guesses the wrong type. For staging files or non-descriptive names, use `addAttachment(String, InputStreamSource, String)` and **pass `Content-Type` explicitly**. Even then, the server must still inspect actual binary bytes rather than trusting sender headers.

### 10.4. HTTP Streaming Also Depends on the Sender

The same `WebServiceTemplate` can run over different HTTP senders. Some senders compute `Content-Length` upfront, buffer bodies, or use chunked transfer. Pooling, compression, and transfer behavior depend on the HTTP client. **Measure actual wire bytes and memory allocation** under load; never conclude "`FileSystemResource` ⇒ full HTTP streaming" without verifying.

When multiple threads share a SOAP client, isolate file sources and callbacks per invocation—never store mutable `currentAttachment` or `currentInputStream` fields on singletons.

## 11. JAXB/MTOM and `DataHandler`

If the contract uses MTOM/XOP instead of manual SwA, a payload carries:

~~~xml
<doc:UploadMtomRequest
    xmlns:doc="urn:example:documents:v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <doc:documentId>DOC-42</doc:documentId>
  <doc:documentBytes>
    <xop:Include href="cid:doc42@example.test"/>
  </doc:documentBytes>
</doc:UploadMtomRequest>
~~~

This is the **XOP-serialized representation** of a contract-defined binary XML value—not XML that can be validated as a standalone XSD document outside XOP processing. `cid:doc42@example.test` points to a MIME part in the same message; handle RFC 2392 URL-encoding and Content-IDs per provider. Never construct XOP packages via string concatenation; use Jakarta JAXB/Spring-WS.

### 11.1. MTOM Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Bean
Jaxb2Marshaller documentMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.documents.contract.v1");
    marshaller.setMtomEnabled(true);
    return marshaller;
}
~~~

`Jaxb2Marshaller.setMtomEnabled(true)` is a Spring Framework OXM API defaulting to **`false`**. Engaging MTOM also requires a MIME/XOP-capable SOAP message factory, matching JAXB classes, WS-I interoperability profiles, and real tests. Never assume every `byte[]` automatically splits into a MIME part.

### 11.2. `DataHandler`, `byte[]`, and Memory

An illustrative JAXB mapping when XSD `xs:base64Binary` binds accordingly:

~~~java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlMimeType;

// Field inside an XSD-configured JAXB request type:
@XmlMimeType("application/pdf")
private DataHandler documentBytes;
~~~

This is a **class fragment**, not a complete class; XJC may emit `byte[]` or `DataHandler` depending on XSD annotations/bindings. `@XmlMimeType` indicates the expected MIME type—it does not enforce byte limits or access control.

Mapping to `byte[]` materializes the file on the heap during unmarshalling. `DataHandler` abstracts the data source, yet a naive custom `DataSource` can still read the whole file into memory; **using `DataHandler` does not guarantee streaming**. Inspect providers, bindings, lifecycles, and memory profiles.

Specifically, when WSS4J WS-Security protects attachments, verify handlers, crypto settings, and profiles; a raw `DataHandler` is not authenticated merely by appearing in the payload.

### 11.3. Formalizing Size Limits and Types in the Contract

With contract-first design:

- XSD defines metadata fields such as `documentId`, `mediaType`, `sha256`, `declaredSize`, and the binary field when using MTOM.
- WSDL bindings/profiles specify attachment/MTOM mechanics, SOAP 1.1/1.2, and mandatory policies.
- **Byte limits** must be documented in interface specs and enforced **at runtime**, since XSD `maxLength` on strings cannot protect MIME streams.
- Client and server should test small files, exact limits, limit+1, and invalid Content-IDs to catch serialization mismatches.

## 12. SOAP Faults and Resource Errors Must Be Handled Differently

### 12.1. Not Every Failure Produces a SOAP Fault

| Failure | Where it occurs | What the client may see |
| --- | --- | --- |
| HTTP request exceeds gateway cap | Before Spring-WS | HTTP 413 or transport error; **possibly no SOAP Fault** |
| TLS handshake / client cert error | Before SOAP Envelope | TLS/connection error |
| Invalid MIME boundary or Content-ID | MIME parser/message factory | Parse error, SOAP Fault, or HTTP error depending on stack |
| XML Body fails XSD | Endpoint interceptor | SOAP Client/Sender Fault if routable |
| File stream exceeds endpoint byte cap | Ingestion service | Custom validation fault if resolver runs and response can still be sent |
| Temp disk full / global quota hit | I/O/staging | Server/Receiver Fault or transport failure |
| Malicious content / virus | Scanner/application policy | Rejection/async status per contract |
| Outbound source file vanishes | SOAP client I/O | Client-side exception; request may be incomplete |
| DB commits yet response drops | Post-processing | Timeout; **business outcome indeterminate** |
| Process killed mid-copy | Operating system | Broken connection; orphan temp files may remain |

Never expose `IOException.getMessage()`, staging file paths, or hostnames in public SOAP Faults. For categorized business errors, return application codes like `ATTACHMENT_TOO_LARGE`, `UNSUPPORTED_MEDIA_TYPE`, `CHECKSUM_MISMATCH`, or `MALWARE_REJECTED`; these names are **examples** that belong in your WSDL/XSD/error catalog.

### 12.2. Distinguishing Sender-Side vs. Receiver-Side Errors

- **SOAP 1.1 Client / SOAP 1.2 Sender:** payload/attachment violates published policy, bad Content-ID, checksum mismatch, unsupported file type.
- **SOAP 1.1 Server / SOAP 1.2 Receiver:** storage unavailable, temp file write failure, scanner service down, misconfiguration.
- **Transport failure:** request blocked **before message parsing**, often with no Envelope Fault.
- **Unknown after commit:** client timeout does not mean the file wasn't saved. Require an idempotent `requestId` + status-lookup operation.

### 12.3. Never Echo Sensitive Data

A public Fault may carry:

~~~xml
<doc:UploadFault xmlns:doc="urn:example:documents:v1">
  <doc:code>ATTACHMENT_TOO_LARGE</doc:code>
  <doc:message>File exceeds allowed size limit</doc:message>
  <doc:correlationId>corr-001</doc:correlationId>
</doc:UploadFault>
~~~

This is an **illustrative application fault detail**, requiring schema and WSDL fault bindings for typed client handling. Never embed full filenames/paths, stack traces, secret file hashes, PDF contents, SQL, or raw parser diagnostics. Never return `ACCEPTED` before durable staging/metadata milestones complete.

## 13. Security: MIME, XML, WS-Security, and Storage

### 13.1. Authenticate Before Expensive Processing Whenever Possible

TLS/mTLS protects the channel and verifies peers; WS-Security/WSS4J verifies signatures, tokens, timestamps, and encryption. Still, a valid signature **does not prove a file is malware-free**, and valid XSD **does not** prove the caller is authorized for `documentId`.

Never let unauthenticated clients upload gigabytes to disk before checking permissions. Pre-authenticate at the gateway and enforce HTTP body caps before parsing, then verify WS-Security/authorization in appropriate order. When security must read attachments to verify signatures, never treat files as **trusted** until all verification succeeds.

### 13.2. Attack Surfaces

| Surface | Threat | Defense |
| --- | --- | --- |
| XML parser | XXE, entity expansion, deep nesting | Disable external entities/DTDs per provider; cap depth and size |
| MIME parser | Flooding parts, long headers, nested multiparts | Cap part count, header size, and total package size |
| Content-ID | Duplicate/bad `cid:`, header confusion | Enforce uniqueness; normalize per RFC 2392 |
| Filename | `../` traversal, absolute paths, odd Unicode | Never use caller filenames in filesystem paths |
| Content-Type | Spoofed file formats | Magic bytes, sandboxed parsers, allowlists |
| ZIP/archives | Zip bombs, zip slip, symlinks | Cap decoded size, depth, entry count, and extraction paths |
| Temp directory | Symlink races, plaintext PII, disk full | Private directory, random names, quotas, encryption |
| WS-Security signature | Unsigned attachment / mismatched node | Profile-compliant coverage, signed parts, canonicalization |
| Client certificates | Expired/untrusted certs | Truststores, rotation, hostname validation |
| Antivirus/scanner | Overload, timeouts, false negatives | Quarantine, bounded concurrency, scan status tracking |
| Download response | Data exfiltration, huge outbound streams | Authz, bounded sends/timeouts, audit logging |

### 13.3. WS-Security and Attachment Coverage

With message-level security, verify specifically:

- Signatures cover the **SOAP Body**, addressing/security headers, and **attachments** per published profile.
- The MIME part processed by application code is the exact one verified, preventing **duplicate Content-ID** or node-mismatch confusion.
- Timestamps and replay protection are enabled as needed—do not merely check that `wsse:Security` exists.
- Never log raw MIME parts, `UsernameToken`s, private keys, or sensitive documents.
- Java/.NET partners may differ in MTOM + WS-Security attachment support; run wire interoperability tests.

Spring-WS `Wss4jSecurityInterceptor` offers `setAttachmentCallbackHandler(...)` for attachment security in supporting versions; exact configuration depends on WS-Security profiles and WSS4J—never treat one setter as turning on all signing/encryption. Prove coverage via tamper tests and rejected attachments.

### 13.4. Securing Staging Files

- Place the directory **outside web roots** and non-executable.
- Use random names via `Files.createTempFile`; never concatenate client `getFilename()`.
- Restrict read/write ACLs to the service account; never share volumes broadly with unrelated apps.
- Track file state and ownership if workflows span time.
- Isolate unscanned files from downloadable documents.
- Enforce retention/cleanup and encryption at rest where required by your threat model.
- Never allow downstream layers to read temp paths they do not own.

## 14. Testing Limits, Lifecycles, and Fault Injection

### 14.1. Test Matrix

| Scenario | Expected outcome | Resources to inspect |
| --- | --- | --- |
| Small 1 KiB attachment | Accepted cleanly | Hash, size, exact content |
| Attachment at exact `maxBytes` | Accepted if policy uses `<=` | Never exceeds limit |
| Attachment at `maxBytes + 1` | Rejected | Temp cleaned up |
| `getSize() == -1`, small stream | Accepted with exact bytes | Cap still enforced |
| `getSize() == -1`, oversized stream | Aborts upon exceeding cap | Disk writes stop within cap |
| `declaredSize` < actual bytes | Rejected for mismatch | Not committed to durable store |
| `declaredSize` > actual bytes | Rejected for mismatch | Truncation detected |
| Missing attachment | Validation fault | No business entity created |
| 3 parts when max is 2 | Rejected | MIME parser / part count |
| Duplicate Content-ID | Rejected per contract | Never picks wrong part |
| Spoofed MIME `Content-Type` | Rejected/flagged by scan | Never trusts extension |
| Small ZIP expanding huge | Rejected | Decoded size/depth |
| Deep XML / XXE | Rejected before business logic | XML parser safety |
| Temp quota full / disk full | Fails safely | Leaves no partial files |
| `InputStream.read()` throws `IOException` | Clean teardown | Stream closed, temp deleted |
| Client disconnects mid-upload | Fails/detects truncation | Never returns `AVAILABLE` |
| Scanner timeout | `PENDING_SCAN` or reject per policy | Bounded concurrency |
| Process crash mid-copy | Orphan reaper cleans up | Disk state after restart |
| 20 concurrent uploads | No OOM, no file cross-talk | Heap, FDs, disk, queues |
| Request exceeds gateway limit | HTTP rejection | No SOAP Fault required |
| MTOM/XOP from Java/.NET | Unmarshals exact content | Wire MIME, XML Infoset |
| Tampered WS-Security attachment | Signature verification fails | No durable object created |
| SOAP response dropped after commit | Idempotent retry | No duplicate objects |
| Outbound source file deleted early | Test detects I/O failure | File source lifecycle |

### 14.2. Unit Testing Unknown-Size Streams

Mock an `Attachment` returning `getSize() = -1` and an `InputStream` yielding bytes past the limit. Invoke `AttachmentStager.stage` and verify:

~~~java
// JUnit/Mockito pseudocode:
when(part.getSize()).thenReturn(-1L);
when(part.getInputStream())
    .thenReturn(new ByteArrayInputStream(
        new byte[1024 * 1024 + 1]));

// Stager maxBytes is 1 MiB.
assertThrows(
    BoundedAttachmentCopy.AttachmentTooLargeException.class,
    () -> stager.stage(part));

// Assert staging directory has zero leftover application files.
assertEquals(0L, countApplicationStagingFiles());
~~~

The harness needs real `part`, `stager`, and `countApplicationStagingFiles` fixtures; use a modest byte array for tests rather than allocating gigabytes in RAM. Add a spy/`FilterInputStream` to assert `close()` is called even on failure.

### 14.3. Integration Testing with Real Providers

`MockWebServiceClient` works well to test endpoints/Body/Faults through the Spring-WS dispatcher when request creators attach MIME parts, and `MockWebServiceServer` works on the SOAP client side. However, mocking `Attachment.getInputStream()` **does not measure** MIME parser heap or disk usage.

A production-grade test suite should:

1. Send multipart SOAP **over real HTTP** using your SAAJ/Axiom provider.
2. Measure peak heap/GC, temp directories, file descriptors, and latency.
3. Vary `Content-Length`, chunked transfer, MIME boundaries, header sizes, and part counts.
4. Send exact limit, limit+1, unknown size, multiple parts, and truncated streams.
5. Kill the process mid-upload, restart, and verify orphan cleanup/reconciliation.
6. Simulate disk full, read `IOException`, scanner unavailability, and timeouts.
7. Test SOAP 1.1 and 1.2 per WSDL, plus Java/.NET MTOM partners.
8. Verify **no file reaches `AVAILABLE`** without passing scanning and commit.
9. Test WS-Security tampering on MIME attachments, not just the SOAP Body.
10. Run concurrent uploads and observe real queues, backpressure, and resource consumption.

### 14.4. Verify the Message Factory Before Drawing Conclusions

The exact same test can yield very different memory and disk profiles under `SaajSoapMessageFactory` vs. `AxiomSoapMessageFactory`. With `payloadCaching=false`, verify endpoint mapping and validation still work instead of just noting faster timings. With attachment caching enabled, verify the directory is writable, sized adequately, and cleaned up by the provider.

Never write a test merely asserting `setAttachmentCacheThreshold(65536)` was called and claim a 64 KiB upload limit exists: **that is a caching threshold, not a hard size cap**.

## 15. Resource Monitoring and Operations

In production, **SOAP attachment health cannot be judged solely by HTTP 200 rates**. A service can return 200 OK while temp disk fills steadily, GC pauses grow, and file descriptors leak.

### 15.1. Key Metrics

| Metric | Purpose | Note |
| --- | --- | --- |
| `upload_attempts_total` by operation/result | Track successes, validation rejects, transport errors | Never put raw filenames or user IDs in labels |
| `attachment_decoded_bytes` histogram | Understand real file size distributions | Count actual bytes, not just declared size |
| `http_wire_bytes` histogram | Measure MIME/transfer overhead | Differs from decoded bytes |
| `inflight_uploads` / queue depth | Guard concurrency | Cap concurrent copy streams |
| `heap_used`, GC pause, allocation rate | Spot buffer/DOM/JAXB pressure | Watch under peak load |
| `temp_bytes_used` / `temp_file_count` | Catch orphans and disk exhaustion | Separate app staging from provider cache |
| `temp_inode_usage` | Prevent exhaustion from many small files | Free bytes alone aren't enough |
| `open_file_descriptors` | Detect stream leaks | Watch for `Too many open files` |
| `stream_copy_duration` | Track upload/storage cost | Avoid logging every 64 KiB chunk |
| `scan_queue_depth` / scan failures | Prevent unbounded scan backlogs | `PENDING_SCAN` vs. `AVAILABLE` |
| `attachment_rejection_reason` | Track oversize/type/hash failures | Use strictly allowlisted reason codes |
| `post_commit_timeout` / idempotency retries | Separate client timeouts from duplicates | Never infer commit from HTTP response |

**Never log file bytes**, raw XML carrying tokens, or sensitive filenames at global debug level. Use benign correlation IDs and access-controlled tracing/structured logs with redaction and bounded retention.

### 15.2. Quick Capacity Planning

A rough sizing method:

~~~text
C = max concurrent uploads
L = max staging bytes per upload
B = Java buffer per stream
P = number of independent MIME/provider copies or caches (measure empirically)

Application buffer budget ~ C * B
Worst-case staging footprint ~ C * L + retained files + overhead
Actual heap                 = app buffers + SOAP/JAXB/XML/transport/GC ...
Actual temp disk            = app staging + provider cache + orphan files ...
~~~

Do not guess `P` as a constant. Measure peak concurrent requests per message factory, attachment mode, TLS/WS-Security, and response pattern. If system capacity is below the sum of worst-case per-request limits, enforce semaphores/bulkheads/backpressure to cap in-flight bytes, not merely request counts.

### 15.3. Recovery Under Resource Exhaustion

- **Temp disk nearly full:** stop accepting new uploads before hitting 100%; reject gracefully.
- **Disk fills mid-copy:** close streams, delete partial files if possible, emit incident metrics, never return success.
- **Process restart:** reconcile staging via owner/state/TTL; never delete files of active valid workflows.
- **Slow scanner:** bound queue depth; publish `PENDING_SCAN` only after durably persisting the job.
- **Outbound backpressure:** cap concurrency and enforce sender timeouts/chunking; never accumulate unbounded outbound source files.
- **Heap spikes:** revisit SAAJ vs. Axiom, payload caching, base64 arrays, logging, MTOM providers, and concurrency.
- **Lost SOAP response:** query status by business `requestId`; retry idempotently.

## 16. Common Design Mistakes

| Anti-pattern | Why it is dangerous | Better approach |
| --- | --- | --- |
| Relying on `Content-Length` alone | May be absent/chunked; differs from decoded size | Count actual bytes in stream |
| Treating `Attachment.getSize() == -1` as empty | Size is unknown | Still perform bounded copy |
| Setting only multipart form `max-file-size` | May not apply to SOAP `multipart/related` | Enforce on the actual HTTP/MIME path |
| Calling `readAllBytes()` on user files | Memory spikes / OOM | Bounded buffer + staging |
| Treating Axiom `attachmentCacheThreshold` as an upload cap | Threshold only spills RAM → disk | Separate hard limit |
| Disabling `payloadCaching` with `@PayloadRoot` | Payload consumed on first read | Align mapping/validators with mode |
| Leaving `Attachment.getInputStream()` unclosed | File descriptor / stream leak | `try-with-resources` |
| Passing `InputStreamResource` for repeatable attachments | Single-use stream runs dry | `FileSystemResource` / replayable source |
| Deleting source file right after async enqueue | Serializer has nothing left to read | Keep file alive until send completes |
| Staging files inside web roots | Unscanned files may be served or executed | Private/quarantine directory |
| Using caller filenames as paths | Path traversal / collisions | Random temp names + safe metadata |
| Scanning files without timeouts | Upload threads stall indefinitely | Bounded scanner / durable async job |
| Returning `AVAILABLE` immediately after staging copy | Unscanned / not durable yet | Explicit state machine |
| Treating temp file move as a DB transaction | Two systems are non-atomic | Durable workflow / reconciliation |
| Trusting SHA-256 as proof of safety | Hash is not a malware scan | Content/type scan + provenance |
| Skipping cleanup on error/timeout | Disk full, inode exhaustion | `finally` + orphan reaper |
| Wiping shared temp dir after each request | Deletes concurrent requests' files | Ownership-scoped cleanup |
| Assuming `finally` runs on power loss | Orphans accumulate on disk | Startup reconciliation / TTL |
| Trusting MIME `Content-Type`/extension | Easily spoofed | Magic bytes + scanner |
| Accepting attachments without WS-Security coverage checks | Contents may be altered in transit | Verify exact signed parts/Body |
| Testing endpoints only with mocked attachments | Misses parser/HTTP memory behavior | Wire integration + load tests |
| Assuming oversized uploads always return SOAP Faults | Gateways may emit HTTP 413 before SOAP | Handle transport errors |
| Retrying uploads with a new `requestId` after timeout | Creates duplicate objects | Idempotent retry + status lookup |

## 17. Design Workflow and Checklist

~~~mermaid
flowchart TD
    A["Determine SwA vs. MTOM/XOP payload"] --> B["XSD/WSDL and max sizes"]
    B --> C["Limits: gateway / HTTP / MIME / XML"]
    C --> D["MessageFactory + cache policy"]
    D --> E["Endpoint authz + attachment count/type"]
    E --> F["Bounded stream → private staging"]
    F --> G["Hash, declared size, content/AV checks"]
    G --> H{"Valid and durable?"}
    H -- "No" --> I["Cleanup + Fault or durable PENDING_SCAN"]
    H -- "Yes" --> J["Persist state / idempotency"]
    J --> K["SOAP response, metrics, and reconciliation"]
~~~

### Pre-Production Checklist

1. **Contract:** using SwA or MTOM? Are Body QNames, Content-IDs, MIME types, and WSDL bindings aligned with Java/.NET clients?
2. **Gateway:** are HTTP entity size, header size, timeouts, rate limits, and chunking configured?
3. **Parsers:** are XML size/depth/DTDs, MIME part counts/headers, and external entities locked down?
4. **Attachments:** are per-part and total decoded byte limits enforced while reading streams, even when `getSize() == -1`?
5. **Memory:** have SAAJ/Axiom message factories, JAXB `byte[]`/`DataHandler`, and logging been profiled under load?
6. **Axiom:** do `attachmentCaching`, `attachmentCacheDir`, thresholds, and `payloadCaching` match endpoint mappings and validators?
7. **Ownership:** is it clear who closes `InputStream`s, who deletes staging, and who keeps outbound source files alive until send completes?
8. **Temp security:** private staging directory, quotas, permissions, TTLs, disk/inode monitoring, zero caller filenames?
9. **Validation:** are `declaredSize`, checksums, magic bytes, malware scans, and authorization sequenced before `AVAILABLE`?
10. **Durability:** do object storage and DB metadata handle partial failures via workflow/recovery?
11. **Responses:** are SOAP Faults vs. HTTP transport errors, business `requestId` retries, and status queries defined?
12. **Security:** are TLS/mTLS, WS-Security attachment signature coverage, encryption, XXE, zip bombs, and log redaction tested?
13. **Clients:** are `FileSystemResource`/replayable streams, source lifetimes, timeouts, and SOAP versions verified?
14. **Testing:** exact limit/limit+1, unknown sizes, disk full, scanner outages, process kills, concurrent loads, and Java/.NET interop?

### Self-Check Exercises

1. Why doesn't a `Content-Length = 25 MiB` cap replace `maxSingleAttachmentBytes = 20 MiB`?
2. Distinguish `setAttachmentCacheThreshold(65536)` from a 64 KiB maximum file size check.
3. With `AxiomSoapMessageFactory.setPayloadCaching(false)`, what can happen to `PayloadValidatingInterceptor`?
4. An attachment reports `getSize() = -1` while its stream carries 30 MiB; how must the design handle it if the limit is 20 MiB?
5. Must `Attachment.getInputStream()` be closed? If copying throws mid-read, who owns closing and temp cleanup?
6. Why is `FileSystemResource` preferable to `InputStreamResource` when a MIME serializer may open streams multiple times?
7. A PDF lands in `/tmp` and the endpoint returns `AVAILABLE` before scanning runs. What are the risks?
8. Why are `Files.createTempFile` and `finally` still insufficient to reclaim every file after crashes?
9. A SOAP Fault/response drops after the file and metadata committed. How should the client avoid duplicate uploads?
10. Why doesn't `Content-Type: application/pdf` prove the byte stream is a safe PDF?
11. Design a test catching stream leaks and temp directory growth across 100 aborted requests.
12. With an MTOM `DataHandler`, why can't you assume the serializer always streams without measuring memory?
13. State the distinct security roles of XSD validation, WS-Security, and malware scanning.
14. When a batch upload carries two files and the second fails checksum verification, what must the service enforce for all-or-nothing vs. partial acceptance?

## References

- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — SAAJ/AXIOM message factories, payload streaming, attachments, and SOAP clients/servers.
- [Spring-WS API — MimeMessage](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/mime/MimeMessage.html) — `addAttachment`, `getAttachments`, `InputStreamSource`, and XOP.
- [Spring-WS API — Attachment](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/mime/Attachment.html) — `getSize()`, `getInputStream()`, `DataHandler`, and stream closing ownership.
- [Spring-WS API — AxiomSoapMessageFactory](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/axiom/AxiomSoapMessageFactory.html) — `payloadCaching`, `attachmentCaching`, thresholds, and cache directories.
- [Spring-WS API — WebServiceTemplate](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/client/core/WebServiceTemplate.html) — sending/receiving via callbacks and extractors.
- [Spring Framework OXM — Jaxb2Marshaller](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html) — `setMtomEnabled(boolean)` and JAXB bindings.
- [Spring Framework — InputStreamResource](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/core/io/InputStreamResource.html) — single-use stream semantics and alternative resources.
- [W3C — SOAP Message Transmission Optimization Mechanism](https://www.w3.org/TR/soap12-mtom/) — MTOM/XOP relationship.
- [RFC 2392 — Content-ID and Message-ID URLs](https://www.rfc-editor.org/rfc/rfc2392) — `cid:` URLs and MIME `Content-ID`s.

**Remember:** **SOAP attachments are a resource and lifecycle engineering problem, not just an XML element or MIME part.** Cap HTTP/MIME/XML at the door, **count actual bytes** even when `getSize() == -1`, use small buffers and isolated staging, track ownership of `InputStream`s and source files, distinguish Axiom cache thresholds from hard upload limits, supplement `finally` cleanup with crash recovery, and return success only at contract-defined durability/scan milestones. Test SOAP Faults, transport timeouts, MTOM/SwA, WS-Security, and concurrent loads before partner integration.
