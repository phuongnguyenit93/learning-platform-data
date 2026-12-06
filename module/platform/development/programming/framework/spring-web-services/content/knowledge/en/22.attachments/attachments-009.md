# Content Type, Filenames, and Inspecting Received Data

## 1. The Problem: The Name `invoice.pdf` Does Not Prove It Is a PDF

An enterprise SOAP service ingests documents from partners. A client sends an `UploadDocumentRequest` with an attachment and declares:

~~~text
Content-ID: <invoice-1001@example.test>
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
~~~

Looking at these three pieces of metadata, the server might assume the file is a PDF named `invoice.pdf`. Yet both **content type (`Content-Type`)** and **sender-supplied filenames** are spoofable metadata. Another client can send the exact same headers while the actual bytes are an executable, a ZIP carrying malicious payloads, a corrupted PDF, or a massive blob.

On the **Spring Web Services (Spring-WS)** side, an XSD-valid SOAP request also **does not automatically verify** that MIME attachment bytes match their declared format, are safe, or obey size limits.

In the **Attachments** chapter of the `SPRING_WEB_SERVICES` module, this lesson focuses on reading and validating **`Content-Type`, filenames, and actual received data** in SOAP attachments, tying into contract-first XSD/WSDL, JAXB, SOAP endpoints/clients, SOAP Faults, XML security, WS-Security, and compatibility testing.

Learning outcomes:

1. Distinguish SOAP Body, MIME parts, MTOM/XOP, and HTTP multipart forms.
2. Understand what `Content-ID` identifies, what `Content-Type` signals, and why **filename** is rarely a mandatory attachment property.
3. Access attachments in Spring-WS using `MimeMessage` and `Attachment`.
4. Build a pipeline validating metadata, capping bytes, sniffing actual formats, verifying XSD, and enforcing business rules.
5. Prevent path traversal, SSRF, malware, zip bombs, data leaks, and storage abuse.
6. Map errors into contract-compliant SOAP Faults or transport failures, testable with both Java and external clients.

**Guiding principle:** file metadata is strictly a **client claim**; security requires validating **received bytes**, intake policies, and caller authorization.

## 2. What Parts Make Up a SOAP Request with Attachments?

For SOAP with attachments, the HTTP request often travels as **MIME `multipart/related`**. One MIME part holds the SOAP Envelope, and remaining parts hold binary data or other content.

~~~mermaid
flowchart TD
    H["HTTP POST multipart/related"] --> R["Root MIME part: SOAP Envelope"]
    H --> A["Attachment MIME part A"]
    H --> B["Attachment MIME part B"]
    R --> X["SOAP Header + SOAP Body"]
    X --> C["cid: reference to attachment"]
    C -.-> A
    A --> M["Content-ID, Content-Type, headers"]
    M --> D["Actual received bytes"]
~~~

**Structural illustration** (not output from a specific library):

~~~http
POST /ws/documents HTTP/1.1
Host: api.example.test
MIME-Version: 1.0
Content-Type: multipart/related; boundary="b-123"; type="text/xml"; start="<root@example.test>"
~~~

~~~text
--b-123
Content-Type: text/xml; charset=UTF-8
Content-ID: <root@example.test>

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>...</soap:Body>
</soap:Envelope>
--b-123
Content-Type: application/pdf
Content-ID: <invoice-1001@example.test>
Content-Disposition: attachment; filename="invoice.pdf"
Content-Transfer-Encoding: binary

[PDF file bytes]
--b-123--
~~~

Note: this illustrates SOAP 1.1 with MIME packaging. With **MTOM/XOP** under SOAP 1.2 or SOAP 1.1, outer/inner `Content-Type`, `type`, `start-info`, and `application/xop+xml` values vary per binding. **Do not treat this example as a rigid HTTP header template for every MTOM client.**

### 2.1. Distinguishing Three `Content-Type`s

| Location | Example | What does it describe? |
| --- | --- | --- |
| Overall HTTP request header | `multipart/related; boundary=...` | Packaging of multiple MIME parts |
| MIME root part | `text/xml` or `application/xop+xml` with parameters | Main SOAP message part |
| MIME attachment part | `application/pdf`, `image/png`, `application/octet-stream` | **Declared** content type of the file |

If a developer reads only the HTTP request `Content-Type` and sees `multipart/related`, that tells them **nothing** about whether the attachment is a PDF, image, or something else. You must inspect the metadata **on that specific MIME part**.

### 2.2. SOAP Attachments Are Not `multipart/form-data`

`multipart/form-data` is used by HTTP/REST form uploads and Spring MVC `MultipartFile`. SOAP attachments/MTOM normally use `multipart/related` alongside a SOAP Envelope.

Therefore:

- Never expect Spring MVC's `@RequestParam MultipartFile` to receive a SOAP attachment.
- Never split raw MIME bodies manually with `split("--boundary")`: boundaries, binary bytes, and encodings follow strict MIME rules.
- Never assume `@RequestPayload` receiving a JAXB DTO alone suffices to handle attachments safely.
- Let the **SOAP message factory/MIME API** handle packaging and part access while enforcing resource limits at ingress.

## 3. How Do MTOM/XOP, SwA, and Inline Base64 Differ?

The same binary data can enter SOAP in several ways:

| Transfer mode | Where does the data sit? | Processing impact |
| --- | --- | --- |
| Inline `xs:base64Binary` | Base64 text inside the SOAP Body | Larger XML; JAXB can map to `byte[]` |
| SOAP with Attachments (SwA) | Separate MIME part; SOAP XML holds a reference if specified by contract | Must read and correlate attachment and reference |
| MTOM/XOP | Separate MIME part with `xop:Include href="cid:..."` in the XOP root | Binary is wire-optimized while XML logic stays bound to schema elements |

MTOM is an XML-binary **transport optimization mechanism**; it does not validate files or alter authorization rules. An XSD `xs:base64Binary` field can be data-compatible with both inline base64 and MTOM depending on bindings and frameworks.

### 3.1. Example XOP Byte Reference

~~~xml
<doc:DocumentContent
    xmlns:doc="urn:example:documents:v1">
    <doc:data>
        <xop:Include
            xmlns:xop="http://www.w3.org/2004/08/xop/include"
            href="cid:invoice-1001@example.test"/>
    </doc:data>
</doc:DocumentContent>
~~~

This is an **illustrative fragment**, not application XML meant to bypass XML schemas: in a standard MTOM/XOP message, the wire-optimized form is restored by the processor back into `base64Binary` content in the XML Infoset. Both client and server need **MTOM-aware processing**.

`href="cid:invoice-1001@example.test"` points to the MIME part with the matching `Content-ID`; it is **not** an HTTP URL for the server to download over the network.

### 3.2. What Cannot Be Inferred from MTOM?

- Using MTOM does not mean the attachment is virus-free.
- Receiving a JAXB-populated `DataHandler` or `byte[]` does not prove the file matches its `Content-Type`.
- Successful SOAP transmission does not mean business validation succeeded.
- XSD validation of the SOAP payload does not scan attachment bytes or cap individual part sizes.
- WS-Security signing the SOAP Body does not guarantee every attachment part is signed; check attachment signature policies explicitly.

## 4. Three Distinct Pieces of Metadata: `Content-ID`, `Content-Type`, and Filename

### 4.1. `Content-ID`: Identifier of a MIME Part

~~~text
Content-ID: <invoice-1001@example.test>
~~~

This is the MIME content identifier used to reference the part, e.g., from `cid:invoice-1001@example.test` in XOP.

Never treat `Content-ID` as:

- A filename to write on disk.
- An absolute path or public URL.
- An integrity checksum.
- Sender identity.
- A verified idempotency key.

Frameworks may format content IDs with or without angle brackets `<...>` depending on the API. When matching, apply **normalization rules matching your stack's MIME/`cid` conventions**, never slicing strings haphazardly and risking wrong-part selection.

### 4.2. `Content-Type`: A Claim About Media Type

~~~text
Content-Type: application/pdf
~~~

`Content-Type` helps select initial processing policies, yet **provides zero guarantee that actual bytes match that format**. Values often carry parameters:

~~~text
Content-Type: text/plain; charset=UTF-8
Content-Type: application/pdf; name="statement.pdf"
Content-Type: image/png
~~~

Therefore:

1. Extract the primary media type structurally, normalizing ASCII/case with a proper parser.
2. Allow only an **allowlist** of formats your business domain genuinely supports.
3. Distinguish declared media type from the format **detected from actual bytes**.
4. Use hardened decoders/parsers or scanning services per policy.
5. Never treat `application/octet-stream` as a wildcard permitting arbitrary unknown uploads.

### 4.3. Filename: Optional Metadata, Not Equivalent to `Content-ID`

A MIME part **may** carry:

~~~text
Content-Disposition: attachment; filename="invoice-1001.pdf"
~~~

or a `name` parameter inside `Content-Type` depending on the integration. However, **there is no guarantee every SwA/MTOM attachment carries a filename**, or that high-level attachment APIs expose it.

In Spring-WS, `org.springframework.ws.mime.Attachment` primarily exposes **Content-ID, media type, size, and data stream**; **never assume `attachment.getOriginalFilename()` or `attachment.getFileName()` exists like on Spring MVC's `MultipartFile`**.

Two viable designs:

- **Filename inside the SOAP contract payload**: an explicit XSD field like `originalFileName` populated by the client and validated by policy.
- **Filename inside MIME headers**: if partners genuinely send `Content-Disposition` and your SOAP stack exposes headers, extract it via version-specific MIME/SAAJ APIs after proper header parsing.

If both the SOAP payload and MIME headers carry filenames, define **which source is canonical** and how conflicts are handled. **Never trust either solely because it arrived inside SOAP.**

### 4.4. Metadata Verification Matrix

| Metadata | Spoofable? | Can be missing? | What is it used for? |
| --- | --- | --- | --- |
| `Content-ID` | Yes | Depends on packaging/contract | Links payload to MIME part |
| `Content-Type` | Yes | Can be absent or overly generic | Initial policy routing |
| `Content-Disposition: filename` | Yes | **Yes** | Display name after sanitization; never a filesystem path |
| SOAP `originalFileName` | Yes | Depends on XSD | Declared business metadata |
| SOAP `expectedSize` | Yes | Depends on XSD | Cross-check; **never replaces read-loop limits** |
| SOAP `sha256` | Yes | Depends on XSD | Post-read integrity check if authenticated from a trusted source |
| Actual bytes read | Independent of claims | No | Enforces quotas/limits |
| Magic bytes / real decoder | Determined by bytes | No | Format check; does not replace malware scanning |

## 5. XSD Contract: Naming, Expected Types, and Part References

Suppose a document management service accepts a PDF. To avoid relying on optional MIME filenames, the XML contract can carry explicit metadata:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:documents:v1"
    targetNamespace="urn:example:documents:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="DocumentNameType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="120"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="UploadDocumentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="originalFileName"
                            type="tns:DocumentNameType"/>
                <xs:element name="declaredContentType"
                            type="xs:string"/>
                <xs:element name="attachmentRef" type="xs:anyURI"/>
                <xs:element name="declaredSize"
                            type="xs:nonNegativeInteger"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="UploadDocumentResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="receiptId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

A schema-valid SOAP payload:

~~~xml
<d:UploadDocumentRequest
    xmlns:d="urn:example:documents:v1">
    <d:documentId>DOC-1001</d:documentId>
    <d:originalFileName>invoice-1001.pdf</d:originalFileName>
    <d:declaredContentType>application/pdf</d:declaredContentType>
    <d:attachmentRef>cid:invoice-1001@example.test</d:attachmentRef>
    <d:declaredSize>32456</d:declaredSize>
</d:UploadDocumentRequest>
~~~

**This is an SwA contract using an application-defined MIME reference**, not a standard MTOM XSD for an `xs:base64Binary` field. For MTOM/XOP, pick the appropriate schema/binding design and let the marshaller/MTOM stack handle binary fields.

Constraints to enforce outside XSD:

- `attachmentRef` must be a contract-valid `cid:` URI, never an arbitrary URL.
- The referenced MIME part must **exist unambiguously**.
- Media types on the MIME part and in SOAP metadata must align per policy.
- Actual bytes read must stay within caps, match allowed formats, and satisfy business rules.
- `originalFileName` must contain no path separators, control chars, or dangerous names.
- `declaredSize` is purely informational for cross-checking, never replacing stream byte counters.

### 5.1. What Does XSD Validation Check?

`PayloadValidatingInterceptor` verifies:

- `UploadDocumentRequest` QName and namespace.
- Element ordering inside `xs:sequence`.
- `xs:anyURI` and `xs:nonNegativeInteger` datatypes.
- Length constraints on `originalFileName`.

However, XSD never resolves `cid:` MIME parts, checks PDF format, detects malware, enforces user quotas, or spots OS-dangerous filenames. **Dedicated attachment validation is mandatory.**

### 5.2. Contract-Based Validation Flow

~~~mermaid
flowchart TD
    A["SOAP request + MIME attachments"] --> B["Check transport, size, and XML parser"]
    B --> C["Validate SOAP payload against XSD"]
    C --> D["Extract cid, filename, type from contract"]
    D --> E["Locate referenced MIME part"]
    E --> F["Check metadata, part count, and quotas"]
    F --> G["Stream-read with byte limits"]
    G --> H["Inspect format/scan/business rules"]
    H --> I["Save under server-generated storage key"]
    I --> J["Build receipt SOAP response"]
    B --> K["Reject on error"]
    C --> K
    E --> K
    F --> K
    G --> K
    H --> K
~~~

Exact ordering depends on architecture: some size caps must run **at the servlet/message factory before parsing**, while correlation/authorization can run before permitting staging writes.

## 6. Spring-WS APIs for Inspecting Attachments

Common abstractions:

| API | Role |
| --- | --- |
| `WebServiceMessage` | Base request/response message |
| `org.springframework.ws.mime.MimeMessage` | Capability to add/read MIME attachments |
| `org.springframework.ws.mime.Attachment` | Single MIME attachment with Content-ID, Content-Type, data |
| `org.springframework.ws.soap.SoapMessage` | SOAP Envelope/Body/Header and Fault |
| `MessageContext` | Request/response and context for a server invocation |
| `WebServiceTemplate` | Client SOAP send/receive with optional attachment callbacks |
| `DataHandler` | Content source reference used with Activation/JAXB/MTOM |

**A message object can implement both SOAP and MIME**, depending on the message factory. Before casting, check `instanceof MimeMessage` and configure an appropriate message factory. Never assume every `WebServiceMessage` supports attachments.

### 6.1. Inspecting Attachments in an Interceptor

Server-side example using `EndpointInterceptor` to inspect the request after endpoint mapping:

~~~java
import java.io.InputStream;
import java.util.Iterator;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.server.EndpointInterceptor;

public final class AttachmentAuditInterceptor
        implements EndpointInterceptor {

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint)
            throws Exception {

        if (!(context.getRequest() instanceof MimeMessage mime)) {
            throw new IllegalArgumentException(
                    "Message does not expose MIME attachments");
        }

        Iterator<Attachment> items = mime.getAttachments();
        int count = 0;
        while (items.hasNext()) {
            Attachment item = items.next();
            count++;

            String contentId = item.getContentId();
            String declaredType = item.getContentType();

            // Metadata audit step only. Content is NOT accepted yet!
            // Stream reading and byte caps occur inside the
            // dedicated intake service.
        }

        if (count > 3) {
            throw new IllegalArgumentException(
                    "Too many attachments");
        }
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        // Clean up interceptor-owned resources per policy.
    }
}
~~~

This example deliberately **avoids** processing filenames or calling `getInputStream()` during auditing, to separate metadata inspection from byte validation. Stopping malicious files requires an **acceptance policy** and controlled streaming/storage (section 9).

**Note:** throwing `IllegalArgumentException` inside an interceptor **does not automatically guarantee** the server builds a detailed business SOAP Fault like an endpoint exception. In production, configure fault/error mapping aligned with your interceptor chain and published contract, avoiding stack traces.

### 6.2. Retrieving by `Content-ID`

When the payload specifies `attachmentRef=cid:invoice-1001@example.test`, use:

~~~java
Attachment document =
        mimeMessage.getAttachment("invoice-1001@example.test");
~~~

This shows the **lookup form**. Exact rules for content IDs—including `<...>` brackets, `cid:` URI escaping, and case/normalization—must align with your active API/parser/stack. Before accepting:

1. Parse and verify the `cid:` scheme.
2. Match against the MIME part's `Content-ID` per contract rules.
3. Confirm the part exists.
4. Confirm no duplicate parts share the ID ambiguously.
5. Reject references to missing or disallowed parts.

Never accept `http:` or `file:` in `attachmentRef` and fetch from network or disk. `cid:` exists strictly for **intra-MIME-message references**, never remote fetches.

### 6.3. `Content-ID` Does Not Represent a Filename

~~~text
Content-ID: <invoice-1001@example.test>
Content-Disposition: attachment; filename="../../invoice.pdf"
~~~

The two values serve **different purposes**. Using `Content-ID` directly as a storage key still requires format and scope control; using filename as a path invites path traversal. The safest approach is generating an independent server **storage key** and keeping both pieces of metadata solely for display or audit after validation.

## 7. Validating Received Filenames

Filenames are externally controlled input, whether found in `Content-Disposition`, a `name` parameter, or a SOAP `originalFileName` element.

### 7.1. Risky Filename Patterns

| Client-supplied value | Threat | Appropriate response |
| --- | --- | --- |
| `../../config.yml` | Path traversal | Reject; never build paths from input |
| `C:\\Windows\\system.ini` | Windows path | Reject path separators and special chars |
| `invoice.pdf.exe` | Extension masquerading | Never infer MIME from the first extension |
| `.env` or `.ssh` | Hidden/config file collision | Reject per business policy |
| `CON.pdf`, `NUL.txt` | OS-reserved device names | Block when interacting with Windows filesystems |
| Names with NUL bytes / control chars | Processing/logging errors | Reject |
| Names with Unicode bidi overrides | Visual extension spoofing | Strip/reject dangerous formatting characters |
| `report.pdf   ` | Display vs. filesystem mismatch | Normalize or explicitly reject |
| Multi-hundred-KB strings | Resource/log/UI exhaustion | Cap length early |
| Missing filename | Valid for some attachments | Apply policy: optionally generate a display name |

Never try to sanitize by taking the input and stripping `../` before reusing it. Alternate encodings, URL escaping, Unicode normalization, and OS quirks can turn "sanitized" strings back into dangerous paths.

### 7.2. Example Policy for Display-Only Filenames

~~~java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

public final class DisplayFileNamePolicy {
    private static final Set<String> RESERVED =
            Set.of("CON", "PRN", "AUX", "NUL",
                   "COM1", "COM2", "LPT1", "LPT2");

    public static String validate(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing filename");
        }
        String name = Normalizer.normalize(
                raw, Normalizer.Form.NFC);

        if (name.isBlank() || name.length() > 120
                || !name.equals(name.strip())
                || name.equals(".") || name.equals("..")
                || name.startsWith(".") || name.endsWith(".")) {
            throw new IllegalArgumentException("Invalid filename");
        }

        for (int i = 0; i < name.length();) {
            int cp = name.codePointAt(i);
            if (cp == '/' || cp == '\\' || cp == ':'
                    || Character.isISOControl(cp)
                    || Character.getType(cp) == Character.FORMAT) {
                throw new IllegalArgumentException("Invalid filename");
            }
            i += Character.charCount(cp);
        }

        String stem = name.split("\\.", 2)[0]
                .toUpperCase(Locale.ROOT);
        if (RESERVED.contains(stem)) {
            throw new IllegalArgumentException("Reserved filename");
        }
        return name;
    }
}
~~~

This is an **illustrative policy**, not an exhaustive security algorithm for every OS and locale. Production policies should also consider additional reserved names, Unicode confusables, alternate separators, extension allowlists, and UI HTML escaping.

This method returns a **display name**, not a string for constructing a server `Path`. Storage keys must be independently server-generated; when rendering names in web UIs, always apply UI-layer HTML escaping.

### 7.3. Saving Files Under Server-Generated Names

Never do:

~~~java
// WRONG: client controls the filesystem path.
Path target = uploadRoot.resolve(originalFileName);
Files.copy(attachment.getInputStream(), target);
~~~

Proper approach:

~~~text
originalFileName (validated) = "invoice-1001.pdf"
storageKey (server-generated) = "6e93e9c3-...-4c72"
quarantinePath = /private/quarantine/<server-generated-id>.part
businessDocumentId = DOC-1001
~~~

Both quarantine and storage paths must be constructed solely from **server-controlled components**, never `Content-Disposition` or `cid:`. Beyond path traversal, defend against overwrites, symlink attacks, executable web directories, and cross-tenant access.

### 7.4. Reading Filenames from MIME Headers

`Content-Disposition` follows its own MIME grammar supporting quoting, escaping, and RFC-encoded variants. Never parse headers via:

~~~java
String filename = contentDisposition.split("filename=")[1];
~~~

because parameters may appear in any order, contain semicolons inside quotes, use charset encodings, or be absent altogether. If you must extract it, use a framework-compliant MIME parser and define metadata precedence clearly.

In Spring-WS/SAAJ, raw MIME header access is **implementation-specific**. Never treat Spring-WS's `Attachment` interface as if it provided `MultipartFile.getOriginalFilename()`.

## 8. Validating `Content-Type` and Actual File Format

### 8.1. Checking Extensions Alone Is Not Enough

Consider this request:

~~~text
originalFileName = customer-id.pdf
Content-Type     = application/pdf
bytes            = 4D 5A 90 00 ...  (PE executable header signature)
~~~

This **must not be accepted** as a PDF merely because both metadata fields agree. Inspect format signatures (magic bytes), run real parsers/decoders, and enforce content policies.

Similarly:

~~~text
originalFileName = photo.png
Content-Type     = image/png
bytes            = 25 50 44 46 2D ...  (starts with %PDF-)
~~~

exhibits a **mismatch** between declared type and actual bytes.

### 8.2. Verification Layers to Combine

| Step | What it catches | Limitation |
| --- | --- | --- |
| MIME allowlist | Disallowed declared types | Client can falsely declare an allowed type |
| File extension check | Filename/type mismatches | Extensions are trivial to spoof |
| Magic bytes | Initial format signature | Polyglots and malformed files can pass |
| Real parser/decoder | Structural/syntactic validity | Parsers must be hardened; can consume CPU/RAM |
| Malware/content scan | Known threats per scanner rules | Cannot guarantee 100% detection |
| Byte limits / quotas | Size-based DoS | Does not stop zip bombs on decompression |
| XML/XSD check for XML docs | Schema compliance | Does not replace parser hardening / XXE prevention |
| Hash verification (if provided) | Byte mismatch vs. expected digest | Attacker-supplied digests provide no authenticity |

**No single magic-byte check proves a file is safe.** PDFs can hold active content and ZIPs can have extreme compression ratios; match verification depth to each allowed format's risk profile.

### 8.3. MIME Allowlist Instead of Denylist

For a system accepting only PDF/PNG documents:

~~~text
Allowed:
  application/pdf
  image/png

Rejected:
  application/x-msdownload
  application/javascript
  text/html
  application/octet-stream (unless governed by explicit handling rules)
  any undeclared type
~~~

A `Content-Type` like `application/pdf; name="invoice.pdf"` must be parsed into **base media type** and parameters. In production, use a compliant MIME parser rather than `string.contains("pdf")`.

## 9. Bounded Stream Reading and Byte Inspection in Spring-WS

**The single most important resource control:** the server must count **actual bytes read**, never trusting `Content-Length`, `Attachment.getSize()`, or `declaredSize` in the SOAP payload.

The example below accepts a Spring-WS `Attachment`, caps it at **10 MiB**, allows only PDF/PNG matching declared MIME and leading file signatures, and writes to a **server-owned quarantine directory**. Content must still undergo scanning and business checks before official acceptance.

~~~java
package example.documents.security;

import java.io.BufferedInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.Locale;
import org.springframework.ws.mime.Attachment;

public final class IncomingAttachmentPolicy {
    private static final long MAX_BYTES = 10L * 1024 * 1024;

    private static final byte[] PNG_SIGNATURE = {
        (byte) 0x89, 0x50, 0x4E, 0x47,
        0x0D, 0x0A, 0x1A, 0x0A
    };
    private static final byte[] PDF_PREFIX = {
        0x25, 0x50, 0x44, 0x46, 0x2D
    };

    public record CheckedPart(
            Path quarantinePath,
            String mediaType,
            long actualBytes) {}

    public static CheckedPart copyToQuarantine(
            Attachment attachment, Path trustedQuarantineDir)
            throws IOException {

        String mime = baseMediaType(
                attachment.getContentType());
        if (!mime.equals("application/pdf")
                && !mime.equals("image/png")) {
            throw new IllegalArgumentException(
                    "Attachment media type not allowed");
        }

        // Directory must exist, be server-owned, and prevent
        // clients from substituting files or symlinks.
        Path temp = Files.createTempFile(
                trustedQuarantineDir, "incoming-", ".part");
        long total = 0L;

        try (InputStream raw = attachment.getInputStream();
             BufferedInputStream input =
                     new BufferedInputStream(raw);
             OutputStream output = Files.newOutputStream(
                     temp,
                     StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {

            input.mark(8);
            byte[] prefix = input.readNBytes(8);
            input.reset();

            if (!matchesSignature(mime, prefix)) {
                throw new IllegalArgumentException(
                        "Attachment content does not match type");
            }

            byte[] buffer = new byte[8192];
            int n;
            while ((n = input.read(buffer)) != -1) {
                if (n > MAX_BYTES - total) {
                    throw new IllegalArgumentException(
                            "Attachment too large");
                }
                output.write(buffer, 0, n);
                total += n;
            }

            if (total == 0) {
                throw new IllegalArgumentException(
                        "Empty attachment");
            }
        } catch (IOException | RuntimeException e) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanup) {
                e.addSuppressed(cleanup);
            }
            throw e;
        }

        // Returns quarantine path only; NOT yet promoted
        // to primary storage or considered safe.
        return new CheckedPart(temp, mime, total);
    }

    private static String baseMediaType(String raw) {
        if (raw == null) {
            return "";
        }
        // Simple demo: production should use a MIME parser
        // handling full grammar and parameters.
        return raw.split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);
    }

    private static boolean matchesSignature(
            String mime, byte[] prefix) {
        byte[] magic = mime.equals("application/pdf")
                ? PDF_PREFIX : PNG_SIGNATURE;
        if (prefix.length < magic.length) {
            return false;
        }
        return Arrays.equals(
                Arrays.copyOf(prefix, magic.length), magic);
    }
}
~~~

### 9.1. What Makes This Safer Than Reading Everything Into Memory?

- **The 10 MiB cap** is enforced inside the read loop without trusting declared sizes.
- Keeps only an 8 KiB buffer rather than allocating a `byte[]` matching file size.
- Checks leading magic bytes before writing the whole file.
- Generates temp files via **server APIs** rather than client filenames.
- Deletes temp files on read errors, size violations, or signature mismatches.
- Closes input/output streams via `try-with-resources`.
- Never writes directly into web roots or executable directories.

### 9.2. Additional Protections Required for Production

This code performs **preliminary checks only**, not full production ingestion:

1. **PDF:** validate via a sandboxed parser enforcing policies on active content, embedded objects, JavaScript, page counts, encryption, and passwords.
2. **PNG:** validate via a decoder capping dimensions, pixel counts, and decompression memory; magic bytes alone do not guarantee valid images.
3. **Multiple attachments:** total request size and MIME part count must be capped **before** buffering into memory.
4. **Quarantine permissions:** private directory, non-executable files, disk quotas, and stale-file cleanup.
5. **Scanner/approval:** promote atomically to primary storage with ACLs only after scanning/inspection succeeds.
6. **Hashes:** compute SHA-256 **while streaming**, store the actual digest, and compare against sender digests if required by contract.
7. **Responses:** never return business `ACCEPTED` receipts before committed intake milestones finish.

If scanning runs asynchronously, return `QUARANTINED` or `PENDING_VALIDATION` instead of `READY`. Clients must read status from the response or a lookup operation rather than treating HTTP 200 as proof a file is safe.

### 9.3. Enforcing Limits at Multiple Layers

~~~text
API gateway:         total HTTP body size
Servlet/transport:   timeouts and request limits
SOAP/MIME parser:    part counts, header sizes, resource limits
Application:         allowed part count and upload permissions
Attachment stream:   actual bytes read per part
Format decoder:      pixel/page/entry/decompressed limits
Storage:             tenant quotas, quarantine, retention
~~~

A 10 MiB cap on the application stream **is insufficient** if the SOAP parser already buffered 2 GiB in memory before constructing `Attachment`. Verify your message factory's buffering/streaming behavior and enforce limits at the gateway and Servlet container.

## 10. Checking Consistency Between SOAP Payload and MIME Parts

Suppose the contract requires every `UploadDocumentRequest` to reference **strictly one** document via `attachmentRef`. A request may look like:

~~~text
SOAP attachmentRef = cid:invoice-1001@example.test

MIME parts:
  A: Content-ID invoice-1001@example.test, application/pdf
  B: Content-ID extra-0001@example.test, application/octet-stream
~~~

Part A matches the reference while part B is **extra**. If policy permits strictly one file, reject the request or apply explicit unreferenced-part rules—never silently store every attached part.

### 10.1. Minimum Reconciliation Rules

1. **Count parts** and enforce limits before running business logic.
2. Verify **Content-ID** uniqueness per MIME parser rules.
3. For each contract `cid:` reference, confirm **exactly one** matching part exists.
4. Reject missing, syntactically invalid, or cross-message `cid:` references.
5. Cross-check `declaredContentType` in XML against the MIME part's `Content-Type` per published policy.
6. Cross-check `declaredSize` against **actual bytes read**, without using `declaredSize` to grant quota.
7. When digests are present, verify against the hash computed from **actual bytes**, treating it as source authentication only if the digest metadata itself is strongly protected per policy.
8. After validation and authorization pass, bind the attachment to the verified **`documentId`/tenant**.

### 10.2. Why Must You Check for Extra Parts?

A request can carry an XSD-valid SOAP Body referencing one valid PDF while smuggling giant unreferenced MIME parts. If the message factory reads/buffers every part, the server remains vulnerable to **memory/disk exhaustion** despite a valid business payload.

Therefore, publish and test limits on MIME part counts, total size, and **unreferenced attachments**, rather than assuming extra parts are ignored for free.

### 10.3. Hashes and Source Authentication

Suppose the SOAP payload declares:

~~~xml
<d:sha256>03a8...c4f0</d:sha256>
~~~

The server hashes bytes from the MIME part and compares. That catches **discrepancies between the two fields**; however, if an attacker controls both the file and `sha256`, they can supply a matching hash for a malicious file.

To prove **integrity and origin**, use an authenticated security mechanism—such as a WS-Security signature covering the right data/headers or a contract-signed digest—combined with caller identity checks. Never equate "SHA-256 matches" with "safe" or "signed".

## 11. Creating SOAP Attachments from a Spring-WS Client

Spring-WS `WebServiceTemplate` prepares SOAP messages via `WebServiceMessageCallback`. When the message factory supports MIME, the callback attaches parts using `MimeMessage.addAttachment(...)`.

Example sending an application-approved PDF file:

~~~java
package example.documents.client;

import java.io.File;
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;
import javax.xml.transform.TransformerFactory;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.xml.transform.StringSource;

public final class DocumentSoapClient {
    private final WebServiceTemplate template;

    public DocumentSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object upload(File file) {
        String cid = "invoice-1001@example.test";

        String payload =
                "<d:UploadDocumentRequest " +
                "xmlns:d=\"urn:example:documents:v1\">" +
                "<d:documentId>DOC-1001</d:documentId>" +
                "<d:originalFileName>invoice-1001.pdf</d:originalFileName>" +
                "<d:declaredContentType>application/pdf</d:declaredContentType>" +
                "<d:attachmentRef>cid:" + cid + "</d:attachmentRef>" +
                "</d:UploadDocumentRequest>";

        return template.sendAndReceive(
                "https://partner.example.test/ws/documents",
                message -> {
                    TransformerFactory.newInstance()
                            .newTransformer()
                            .transform(
                                new StringSource(payload),
                                message.getPayloadResult());

                    if (!(message instanceof MimeMessage mime)) {
                        throw new IllegalStateException(
                                "MIME attachments unsupported");
                    }

                    FileDataSource source = new FileDataSource(file) {
                        @Override
                        public String getContentType() {
                            return "application/pdf";
                        }
                    };
                    mime.addAttachment(cid, new DataHandler(source));
                },
                response -> {
                    // Example: response handled per SOAP contract.
                    // In production, parse and validate receipt payload.
                    return response.getPayloadSource() != null;
                });
    }
}
~~~

**Example scope:** `DataHandler`/`FileDataSource` use the **Jakarta Activation** namespace on modern stacks; legacy Spring-WS/Java EE projects may use `javax.activation`. Keep SOAP/JAXB/Activation dependencies aligned to your target version without mixing generations.

Points to note:

- `cid` in the SOAP payload and the attachment's `Content-ID` stay consistent per contract.
- `FileDataSource` may infer MIME type from filename/system mappings; overriding `getContentType()` makes the declared value explicit here, **not a PDF verification**.
- The `File` object must point to an **application-authorized data source**—never accept an arbitrary path from another request and send it out.
- `DataHandler` may read from the file during SOAP serialization; keep the file readable until sending completes rather than deleting too early.
- If `SOAPAction` or WS-Security is required, wire the matching callbacks/interceptors; this snippet does not configure them.
- The response extractor returns a boolean indicating payload presence, **not confirmation that the document was safely persisted**.

### 11.1. Are Filenames Sent Automatically with `DataHandler`?

**Do not assume so.** `DataHandler` exposes `DataSource.getName()`, yet whether the SOAP stack emits `Content-Disposition: filename` depends on the serializer/provider and configuration. When the receiver needs a reliable filename, **place it inside the XSD SOAP payload** (like `originalFileName`) and verify wire metadata.

Never assume `mime.addAttachment(cid, dataHandler)` guarantees the received part carries a filename; **`Content-ID`**, **`Content-Type`**, and **filename** are separate properties.

### 11.2. Streaming Behavior Depends on the Message Factory

Attaching a `DataHandler` **does not guarantee** end-to-end streaming. The SOAP message factory, SAAJ, transport sender, and security interceptors may buffer content to build, sign, or serialize. For large files, measure memory/latency on your actual stack and enforce matching client/server limits.

## 12. MTOM/JAXB Case: `DataHandler` Instead of Manual MIME Part Management

When the contract models document content as `xs:base64Binary`, MTOM/JAXB is often cleaner than manual `attachmentRef` designs:

~~~xml
<xs:element name="UploadDocumentRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="documentId" type="xs:string"/>
            <xs:element name="content" type="xs:base64Binary"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
~~~

JAXB bindings can map `content` to `byte[]` or `DataHandler`, depending on schema/bindings/generated code and MIME hints:

~~~java
// Illustrative JAXB property shape.
@jakarta.xml.bind.annotation.XmlMimeType("application/pdf")
protected jakarta.activation.DataHandler content;
~~~

Example OXM configuration:

~~~java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("example.documents.generated");
marshaller.setMtomEnabled(true);
~~~

`setMtomEnabled(true)` enables MTOM support on `Jaxb2Marshaller`. Still:

- It **does not guarantee every binary field splits into a MIME part**; that depends on JAXB bindings, payload size/type, and provider rules.
- It **does not guarantee filenames** are transmitted alongside `DataHandler`.
- It **does not prove data is safe**; the receiver must still validate bytes, quotas, format, and authorization.
- XSD `xs:base64Binary` defines a **logical binary value**, not PDF format constraints.
- When clients generate JAXB from WSDL, preserve schema/binding compatibility—never replace `xs:base64Binary` with `cid:` strings in the contract silently.

### 12.1. Manual SwA References vs. XOP Include

| Aspect | Manual SwA reference | MTOM/XOP |
| --- | --- | --- |
| Contract payload | Uses `cid:` in a custom element per convention | Uses an `xs:base64Binary` field |
| Attachment correlation | Application matches `cid:` to `Content-ID` | MTOM framework resolves `xop:Include` and MIME parts |
| Java API | Explicit `MimeMessage` / `Attachment` | JAXB/MTOM and `DataHandler` where appropriate |
| Filename | Not guaranteed present | Also **not** guaranteed present |
| Byte validation | Mandatory extra step | **Still** mandatory extra step |
| Interoperability | Per WSDL/binding and partner profile | Per MTOM/XOP support on both sides |

Never mix both strategies in the same operation without an explicit XML contract and packaging spec. Seeing `multipart/related` alone does not prove a SOAP client used compliant MTOM.

## 13. Organizing Intake: Separating Metadata, Content, and Processing State

A production pipeline should separate:

~~~mermaid
flowchart TD
    A["MIME SOAP request"] --> B["Transport + SOAP/XML hardening"]
    B --> C["Authentication / authorization"]
    C --> D["Validate XSD payload + CID references"]
    D --> E["Check allowed MIME/filename/count"]
    E --> F["Bounded copy to quarantine"]
    F --> G["Deep inspection / malware scan"]
    G --> H{"Passes policy?"}
    H -->|"Yes"| I["Promote with server-generated key"]
    H -->|"No"| J["Delete/isolate, return contract error"]
    I --> K["Receipt + status"]
~~~

Not every step belongs inside `@Endpoint`. A clean architecture distributes them across:

- Gateway/Servlet filters for HTTP size and timeouts.
- SOAP message factory for MIME/SOAP parsing.
- `PayloadValidatingInterceptor` for XSD validation of the **XML payload**.
- WS-Security interceptors and authorization policies.
- **Attachment acceptance service** dedicated to reading/evaluating bytes.
- Quarantine, antivirus/content scanners, and object storage.
- Business service issuing receipts/statuses, transactions, and audit logs.

### 13.1. Be Careful Putting Byte Logic Inside `EndpointInterceptor`

If an interceptor reads `Attachment.getInputStream()` before the endpoint runs, the stream may be consumed. A downstream endpoint reading the same part could get an empty stream or depend on provider-specific replay/buffering.

Two clear strategies:

1. **Single-pass ownership:** the interceptor reads, validates, stages to quarantine, and passes a **validated handle/receipt** through context/service to the endpoint; the endpoint never re-reads the raw stream.
2. **Business service ownership:** the interceptor checks headers/permissions only, while the endpoint delegates to a single acceptance service that owns reading the stream once.

Never assume `Attachment.getInputStream()` always returns a replayable stream or can be called repeatedly without memory cost. Verify provider contracts and test with real payloads.

### 13.2. Quarantine Is Not Public Storage

Newly uploaded files should land in an area with:

- Dedicated directories, never served over public HTTP/static handlers.
- Restricted filesystem permissions, non-executable.
- Storage quotas, TTLs, and cleanup tasks.
- Metadata recording request ID, tenant, scan status, SHA-256, and actual bytes read.
- Promotion to primary storage **only after passing policy**.

When an upload fails mid-way, delete temp files and record status to prevent orphans. When an upload succeeds yet scanning runs asynchronously, return the accurate milestone (such as `PENDING_SCAN`) instead of claiming readiness for download.

## 14. Threat Model for Receiving Attachments

Threats arise from **binary payloads**, **metadata**, **SOAP/XML parsers**, and **storage/delivery workflows**.

### 14.1. Byte-Level Attacks

**Polyglot files:** a single file crafted to parse validly as multiple formats. Leading magic bytes are insufficient; use real decoders and format policies.

**Malformed PDFs/images:** parsers crash or hang on corrupt structures, deep nesting, or huge metadata tables. Use maintained libraries, sandboxing, and resource caps.

**Archive bombs:** small compressed ZIPs expanding into huge data volumes or thousands of files. If archives are allowed, cap **total decompressed bytes**, entry count, nesting depth, entry paths, and processing time. Checking wire ZIP size is not enough.

**ZIP Slip:** entries named `../../outside/file` escape extraction roots when paths are concatenated naively. Extract strictly with canonical path checks and policies, or disallow archives if unnecessary.

**SVG/HTML/scripts:** formats appearing "image-like" can execute scripts or active content. Never permit `image/svg+xml` simply because users upload images unless strict sanitization and safe serving are in place.

**Office/PDF active content:** macros, external links, and embedded objects require scanning and sanitization/conversion profiles.

### 14.2. Metadata-Based Attacks

- **Header/log injection** via long filenames, Content-IDs, or Content-Types carrying control characters.
- **Path traversal** when saving files under client `filename`s.
- **Extension spoofing**: `invoice.pdf.exe`, Unicode bidi overrides, or double extensions.
- **Content-Type spoofing**: claiming `image/png` with different bytes.
- **Duplicate Content-IDs** causing reference ambiguity.
- **Quota bypasses** using many tiny MIME parts, huge multipart headers, or chunked streams lacking reliable `Content-Length`.
- **SSRF** if `cid:` resolves as a network URL or SOAP payloads carry `file:`/`http:` paths fetched blindly.

### 14.3. Attacks Against the XML and SOAP Stack

XML parsers face:

- **XXE** or external DTD/schema resolution.
- Huge SOAP Envelopes or deeply nested XML.
- Malformed, duplicate, or unresolved `xop:Include`/MIME references.
- Invalid MIME boundaries/headers exhausting parser resources.
- Attachment content violating contract XML Infoset expectations.

Defend these with **XML parser hardening, request limits, and updated SOAP/MIME libraries**—not an extension check function.

### 14.4. Security Headers and Attachment Integrity

A WS-Security signed SOAP Body **does not automatically prove every MIME attachment's bytes were signed**. Clarify:

1. Does policy require signing **SOAP Body**, **SOAP Headers**, **attachment bytes**, or all of them?
2. Does your deployed WSS4J/Spring-WS version support the partner's attachment signing profile?
3. Does the signature bind the attachment reference to the MIME part?
4. Do client and server agree on encoding/canonicalization and MIME header handling?
5. Do SOAP Faults and response attachments require signature verification?

Never replace attachment signatures by hashing bytes and placing the hash inside an **unprotected SOAP field**. Origin authentication and integrity rely on mutually agreed security controls.

## 15. Mapping Failures to SOAP Faults and Intake Statuses

In contract-first services, **file errors** should never surface as Java stack traces in SOAP responses. Define a fault contract such as:

~~~xml
<err:AttachmentError
    xmlns:err="urn:example:documents:errors:v1">
    <err:code>ATTACHMENT_TYPE_NOT_ALLOWED</err:code>
    <err:correlationId>REQ-2005</err:correlationId>
</err:AttachmentError>
~~~

This is an **illustrative business error XML**, not Spring-WS default output. To deliver typed Faults to clients, publish the XSD/WSDL definitions and configure writers/resolvers producing schema-valid Fault details.

### 15.1. Suggested Error Mapping Table

| Detected failure | Illustrative public code | Classification |
| --- | --- | --- |
| Missing `attachmentRef` or invalid XSD | `INVALID_DOCUMENT_REQUEST` | Request/schema error |
| No matching `Content-ID` found | `ATTACHMENT_REFERENCE_NOT_FOUND` | Request error |
| Duplicate parts share the same ID | `DUPLICATE_ATTACHMENT_ID` | Request error |
| `Content-Type` outside allowlist | `ATTACHMENT_TYPE_NOT_ALLOWED` | Request error |
| Declared type mismatches magic/decoder | `ATTACHMENT_CONTENT_MISMATCH` | Request error |
| Filename violates policy | `INVALID_ATTACHMENT_FILENAME` | Request error |
| Quota or byte limit exceeded | `ATTACHMENT_TOO_LARGE` | Request/quota error |
| Scanner flags malicious file | `ATTACHMENT_REJECTED` | Content security error |
| Scanner running asynchronously | `PENDING_SCAN` (status/response, not necessarily Fault) | Business status |
| Storage service unavailable | `STORAGE_TEMPORARILY_UNAVAILABLE` | Server-side error |
| MIME parser overloaded | Controlled error code | May occur before endpoint |
| TLS handshake error | No application SOAP Fault | Transport |

### 15.2. SOAP 1.1 and SOAP 1.2 Faults

In SOAP 1.1, invalid client requests typically map to `soap:Client` and server failures to `soap:Server`. SOAP 1.2 uses `Sender` and `Receiver` respectively. Exact fault codes, HTTP statuses, and detail structures depend on bindings and framework settings.

**Never assume** an exception thrown inside an `EndpointInterceptor` flows through the same `SoapFaultMappingExceptionResolver` as exceptions thrown from `@Endpoint`. Design interceptor/service/resolver paths deliberately and inspect actual wire SOAP Envelopes.

### 15.3. Keep Public Fault Content Minimal

Clients need the **error code**, **correlation ID**, and actionable remediation—never:

- Absolute paths to quarantine or storage roots.
- SAAJ/MIME parser stack traces.
- Actual file bytes or detailed antivirus signatures.
- Internal object-storage buckets, credentials, or key identifiers.
- Unsanitized `Content-Disposition` values injected by attackers.

Internal logs should record error category, authenticated tenant, sanitized/hashed content ID, received byte count, and correlation ID with proper masking and size limits.

### 15.4. Never Acknowledge Success Prematurely

After the SOAP service accepts a request:

~~~text
RECEIVED -> QUARANTINED -> SCANNING -> ACCEPTED -> AVAILABLE
                              \-> REJECTED
~~~

If `UploadDocumentResponse` only confirms **quarantine intake**, never report `AVAILABLE`. If processing synchronously and scanning passed, the response can report `ACCEPTED` per contract. Define status milestones clearly so clients never treat HTTP 200 as permission to download immediately.

## 16. Testing Strategy

Never write just a unit test for `DisplayFileNamePolicy.validate(...)` and declare SOAP attachment uploads secure. Test across layers using real data:

~~~mermaid
flowchart LR
    U["Unit: name/MIME/byte policies"] --> M["Spring-WS mock: SOAP + MIME"]
    M --> H["HTTP wire: multipart/related and MTOM"]
    H --> S["Security: scan/XXE/signatures/quotas"]
    S --> I["Interop: Java/.NET/real partners"]
~~~

### 16.1. Unit Testing Filename Policies

A few JUnit 5 tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class DisplayFileNamePolicyTest {
    @Test
    void acceptsOrdinaryName() {
        assertEquals(
                "invoice-1001.pdf",
                DisplayFileNamePolicy.validate(
                        "invoice-1001.pdf"));
    }

    @Test
    void rejectsPathTraversal() {
        assertThrows(IllegalArgumentException.class, () ->
                DisplayFileNamePolicy.validate(
                        "../../config.yml"));
    }

    @Test
    void rejectsWindowsPath() {
        assertThrows(IllegalArgumentException.class, () ->
                DisplayFileNamePolicy.validate(
                        "C:\\\\private\\\\secret.pdf"));
    }
}
~~~

These are **policy-layer tests**, covering neither MIME parsing nor SOAP requests. When filenames arrive in encoded headers, parse headers before invoking the policy and test quotes, charsets, and malformed strings.

### 16.2. Unit Testing Stream Policies

For `IncomingAttachmentPolicy`, construct controlled byte fixtures:

~~~text
valid-pdf.bin:      25 50 44 46 2D ...
valid-png.bin:      89 50 4E 47 0D 0A 1A 0A ...
spoofed-png.bin:    25 50 44 46 2D ... (declared image/png)
invalid-random.bin: 00 FF 11 22 ...
large-file.bin:     > 10 MiB
empty.bin:          0 bytes
~~~

Verify:

1. Only payloads matching both declared MIME **and leading signature** pass.
2. Oversized files fail based on **actual bytes read**, even if metadata claims small sizes.
3. Zero orphaned temp files remain after errors.
4. Files shorter than 8 bytes fail cleanly without out-of-bounds exceptions.
5. Input and output streams close even when exceptions occur.
6. Success returns **only a quarantine handle**, never automatically publishing the file.

Constructing mock `Attachment`s depends on your Spring-WS version and interfaces. In real test suites, use mocks or construct full SOAP/MIME messages via your message factory to exercise the parser, rather than hand-coding broken stub implementations.

### 16.3. Spring-WS Tests and Wire Tests

`MockWebServiceClient` works well for server `@Endpoint` and interceptors; `MockWebServiceServer` works well for client `WebServiceTemplate`. Still, **attachment/MTOM mocking capabilities and MIME response creation** vary by test library and message factory.

Add **HTTP integration tests sending real MIME** to verify:

- Outer `multipart/related` and root SOAP part.
- `Content-ID`/`cid:` reference resolution.
- Attachment part `Content-Type` matching client input.
- Presence or absence of `Content-Disposition` filenames.
- MTOM/XOP unmarshalling into JAXB `DataHandler`/`byte[]`.
- Server blocking bad payloads/parts before primary storage.
- Actual HTTP statuses and SOAP Faults parsed cleanly by clients.

Never merely assert `getAttachments().hasNext()` and assume content was validated.

### 16.4. Detailed Test Matrix

| Scenario | Expected result |
| --- | --- |
| Valid PDF, MIME `application/pdf`, matching CID | Passes preliminary validation; scanned and stored per policy |
| PDF declaring `image/png` | Rejected as mismatch |
| Executable declaring `application/pdf` | Rejected by byte/decoder inspection |
| `application/octet-stream` with no policy | Rejected or handled via explicit contract exception |
| Filename `../../etc/passwd` | Rejected; no path created from client input |
| Filename with NUL/control/Unicode bidi | Rejected or sanitized per explicit policy |
| MIME part lacks filename when XSD permits | Generates safe display name or handles per contract |
| MIME filename differs from `originalFileName` | Detects discrepancy; applies published canonical source |
| SOAP `attachmentRef` has no MIME part | Reference error |
| Two MIME parts share Content-ID | Duplicate ID error |
| Extra unreferenced MIME part | Rejected when contract permits only one file |
| `declaredSize=100` while bytes are 10,000 | Detected and capped by actual read counter |
| Stream exceeds 10 MiB | Read aborts, temp deleted, error returned |
| Empty attachment | Rejected if business rules require non-empty |
| Valid PDF magic yet corrupt file | Caught by deep parser/scan |
| PNG with extreme dimensions | Blocked by pixel/dimension/decoder memory caps |
| High-ratio compressed ZIP | Never decompressed unboundedly |
| Valid MTOM request with `xop:Include` | Exact bytes received per contract |
| `xop:Include` pointing to missing CID | Rejected / unmarshal fails |
| XSD-valid SOAP Body with malicious attachment | **File rejected** |
| WS-Security signs Body only, attachment altered | Missing coverage caught by security tests/policy |
| Unauthorized user uploading | Rejected by authorization despite valid metadata |
| HTTP body exceeds gateway limit | Rejected early without relying on app stream quota |
| Upload succeeds while scanner is offline | Clear `PENDING` status or contract server error |
| Storage error after quarantine copy | Cleaned up/reconciled; never reports `AVAILABLE` |
| HTML HTTP 502 from gateway | Client handles transport error, not SOAP Fault |

### 16.5. Cross-Platform Interoperability Testing

Partners using Java, .NET, or legacy SOAP stacks may serialize MTOM/SwA differently regarding:

- `<...>` angle brackets on `Content-ID` and escaped `cid:` URIs.
- Presence/absence of `Content-Disposition` and filename encodings.
- MIME boundaries, root parts, and transfer encodings.
- `application/xop+xml`, `start-info`, and SOAP 1.1/1.2.
- JAXB `byte[]` vs. `DataHandler` representations.
- WS-Security attachment signature profiles.

Focus tests on **XML/MIME contract semantics**, without requiring two libraries to emit byte-for-byte identical multipart bodies. Confirm decoded attachment bytes suffer **zero unintended mutations**.

## 17. Troubleshooting Common Failures

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| SOAP payload arrives without attachment | Multipart not sent, factory lacks MIME support, wrong packaging | HTTP `Content-Type`, SOAP factory, root part |
| `getAttachment(contentId)` returns `null` | Wrong CID, escaping/bracket mismatch, missing part | Actual `Content-ID`, `cid:` href, parser |
| JAXB gets inline `byte[]` instead of MIME | MTOM disabled or provider chose inline | `setMtomEnabled`, WSDL/XSD, wire bytes |
| Filename is always null | MIME header omitted or API doesn't expose it | SOAP metadata and controlled raw MIME headers |
| `.pdf` file fails decoder | Bytes are not PDF or data corrupted | Magic bytes, stream, content encoding |
| Small file exhausts RAM | SOAP parser buffering, decoder expansion, many parts | Gateway caps, factory behavior, memory profiling |
| Large file slips past small `Content-Length` | Trusting metadata instead of actual bytes | Read-loop byte counter and total quota |
| Orphaned temp files after Fault | Missing cleanup on exceptions or timeouts | Quarantine lifecycle/`finally` and reaper jobs |
| Attachment saved at unexpected path | Filename or Content-ID used as path | Server-generated storage keys |
| Client sees non-XSD-compliant SOAP Fault | Fault detail violates contract | XSD/WSDL fault, resolver, wire response |
| HTTP 413 with no SOAP Fault | Gateway/Servlet blocked before SOAP dispatcher | HTTP error contract, client transport handling |
| Security signature valid yet file altered | Attachment part/metadata unsigned | WS-Security signed parts / attachment policy |
| PDF passes scan yet client downloads wrong file | Promotion race, missing hash/authz | Immutable object keys, atomic promotion, digests |

### 17.1. Outside-In Debugging Sequence

1. **HTTP:** is `Content-Type` `multipart/related` per binding? Was it blocked at the gateway?
2. **SOAP:** do Envelope/version, root part, and Content-ID parse cleanly?
3. **Schema:** does the SOAP Body pass XSD?
4. **References:** do `cid:` references in payload/XOP resolve to the right MIME parts?
5. **Metadata:** do `Content-Type`, filenames, and part counts pass policy?
6. **Bytes:** how many actual bytes arrived, and do magic bytes/decoders match?
7. **Security:** do authentication, signed parts, WS-Security policies, and quotas pass?
8. **Storage:** did the file reach quarantine, finish scanning, and promote atomically?
9. **Faults:** did the client receive a contract SOAP Fault or an HTTP transport error?
10. **Observability:** does the correlation ID tie together request, scan status, and storage object?

Avoid logging entire MIME bodies during debugging: files can contain PII, confidential contracts, or parser/log-injection payloads. Log sanitized metadata plus hashes/sizes instead.

## 18. Case Study: Document Saved Under Wrong Name and Format

An accounting system uses Spring-WS to receive `UploadDocumentRequest`. A partner sends:

~~~xml
<d:UploadDocumentRequest
    xmlns:d="urn:example:documents:v1">
    <d:documentId>DOC-8821</d:documentId>
    <d:originalFileName>../../exports/invoice.pdf</d:originalFileName>
    <d:declaredContentType>application/pdf</d:declaredContentType>
    <d:attachmentRef>cid:doc-8821@example.test</d:attachmentRef>
    <d:declaredSize>1024</d:declaredSize>
</d:UploadDocumentRequest>
~~~

MIME part:

~~~text
Content-ID: <doc-8821@example.test>
Content-Type: application/pdf
Content-Disposition: attachment; filename="../../exports/invoice.pdf"
Content-Transfer-Encoding: binary

[bytes starting with 50 4B 03 04 ... and totaling 15 MiB]
~~~

The development team currently runs:

~~~java
String name = uploadRequest.getOriginalFileName();
Path target = storageRoot.resolve(name);
Files.copy(attachment.getInputStream(), target);
return "ACCEPTED";
~~~

**Questions:**

1. Which values in this request can be spoofed?
2. Does `attachmentRef` match the MIME part, and is a matching CID enough to accept it?
3. Why is `../../exports/invoice.pdf` dangerous?
4. Why shouldn't this file be treated as a PDF despite both name and `Content-Type` indicating PDF?
5. Does `declaredSize=1024` reduce the actual bytes read?
6. When should `ACCEPTED` or `AVAILABLE` be returned to the client?
7. If the SOAP Body is signed with WS-Security, is the MIME attachment's integrity guaranteed?
8. If an oversized file is blocked by a gateway with HTTP 413, will the client always receive a SOAP Fault?

**Suggested Answers:**

1. `originalFileName`, `declaredContentType`, `declaredSize`, `attachmentRef`, and MIME headers are all client-controlled and must be verified.
2. The CID matches after proper parsing, yet the server must still verify media type, byte count, quotas, authorization, and scanning.
3. `../` sequences can escape the target directory. Never use client names as storage paths; generate server-side keys.
4. Bytes `50 4B 03 04` are typically a ZIP signature, **not** the PDF prefix `25 50 44 46 2D`. Deep parsing/scanning is still required even when magic bytes match.
5. **No.** It is merely a declared number. The server must enforce limits on the 15 MiB of actual bytes, plus enforce gateway/MIME parser caps upstream.
6. Per contract milestones: if only quarantined, return pending-scan status; report ready only after validation/scanning and storage promotion finish.
7. **Not necessarily.** You need an attachment-signing policy or an authenticated digest/metadata profile per WS-Security setup.
8. **No.** HTTP errors before the SOAP dispatcher may return plain HTTP responses without a SOAP Envelope; clients must handle transport errors separately.

### 18.1. Hands-On Task

Build a `DocumentUploadService` satisfying:

- XSD defining `UploadDocumentRequest` with filename, declared type, CID reference, and `documentId`.
- Spring-WS SOAP server reading one MIME attachment via `MimeMessage`.
- Verifying strictly one part, valid CID, and MIME allowlist permitting only `application/pdf` and `image/png`.
- Rejecting filenames with path separators, control/bidi characters, or excessive length.
- Streaming into quarantine using an 8 KiB buffer and a 10 MiB actual-byte cap.
- Format scanning/parsing inside a resource-bounded environment.
- Server-generated storage keys without touching client filenames.
- Lifecycle-accurate receipts/statuses and stable Fault details on rejection.
- Safe logging and tests covering the matrix in section 16.

**Completion criteria:** an XSD-valid SOAP request carrying a mismatched or malicious MIME attachment is rejected, zero path traversal occurs, zero quota bypasses occur, zero orphan files remain, and clients cleanly separate SOAP errors from HTTP errors.

## 19. Pre-Deployment Checklist for SOAP Attachment Intake

1. **Contract:** confirmed SwA references vs. MTOM/XOP; XSD/WSDL model payloads accurately.
2. **Versions:** SOAP 1.1/1.2, MIME root `Content-Type`, and MTOM bindings align.
3. **`Content-ID`:** valid, unique `cid:` references mapped to exact MIME parts.
4. **Filenames:** clear whether metadata comes from SOAP fields or `Content-Disposition`; never assume `Attachment` has `getOriginalFilename()`.
5. **Filename validation:** length caps, control chars, path separators, Unicode, and reserved names enforced per policy.
6. **Storage keys:** always server-generated; isolated quarantine, non-public/non-executable.
7. **MIME allowlist:** permit only business-required media types; never trust names/extensions.
8. **Binary inspection:** magic bytes, format decoders/parsers, and malware scanning scaled to risk.
9. **Quotas:** cap **actual bytes read**, part counts, total request size, and decompressed size for archives.
10. **Streaming:** measure SOAP/MIME factory, SAAJ/JAXB/MTOM, security sender buffering, and real memory.
11. **Input stream ownership:** close streams; never re-read a single-use source unless guaranteed by the provider.
12. **Integrity:** compute hashes over actual bytes; use verified signatures/policies for source authentication.
13. **Security:** XML parser hardening, XSD, WS-Security, certificates/TLS, and independent authorization.
14. **Faults:** return stable errors for MIME/file violations without exposing stack traces or sensitive data.
15. **Async scanning:** responses distinguish `QUARANTINED`, `PENDING_SCAN`, `ACCEPTED`, and `AVAILABLE`.
16. **Cleanup:** delete temp files on errors, timeouts, or aborts; run an orphan-recovery job.
17. **Observability:** log correlation IDs, tenants, error codes, byte counts, hashes, and scan outcomes safely.
18. **Tests:** send real MIME bodies with valid/invalid CIDs, spoofed types, malicious filenames, oversized files, MTOM, and SOAP Faults.
19. **Compatibility:** test against partners' actual SOAP/JAXB stacks, not just Spring-WS mocks.
20. **Governance:** review retention, privacy, download permissions, and deletion policies after storage.

## 20. Key Takeaways

- **SOAP attachments** normally travel as MIME `multipart/related`, distinct from HTTP `multipart/form-data` used by Spring MVC uploads.
- **`Content-Type` is a declared claim, not proof of actual bytes.** Accept only allowlisted types and verify magic bytes, decoders, and scanners.
- **Filename is not a mandatory property of MIME attachments**; Spring-WS `Attachment` lacks `MultipartFile.getOriginalFilename()` semantics. For reliable filenames, declare them in SOAP XSD or parse provider headers with compliant MIME parsers.
- **`Content-ID` references a MIME part**—it is not a filename, storage path, checksum, or client identity.
- **MTOM/XOP** optimizes `xs:base64Binary` transmission and links MIME bytes without checking file safety, size limits, or filenames.
- **An XSD-valid SOAP payload does not prove the attachment is safe**; validate part counts, CIDs, MIME types, filenames, byte counts, quotas, formats, and business rules.
- **Size enforcement must count actual bytes read**, paired with early caps at gateways, Servlet containers, and SOAP/MIME parsers.
- **Never build storage paths from client filenames or CIDs.** Use server-generated keys and quarantine, promoting to primary storage only after passing policy.
- **WS-Security signing the SOAP Body does not automatically cover MIME attachment bytes**; configure and test signed parts and attachment integrity policies explicitly.
- **SOAP Faults differ from HTTP/TLS failures**; responses must accurately reflect intake, scanning, storage, and reconciliation milestones.
- Comprehensive testing must verify **wire MIME, `Content-Type`, filenames, actual bytes, SOAP 1.1/1.2, SwA/MTOM, XSD/JAXB, WS-Security, and partner interoperability**.
