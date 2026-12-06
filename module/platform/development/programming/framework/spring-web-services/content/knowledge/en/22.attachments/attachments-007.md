# Configuring Attachment-Capable Message Factories by Version

## 1. Why Is Choosing a Message Factory Critical When SOAP Carries Attachments?

In the **SPRING_WEB_SERVICES** module, a **contract-first** SOAP service uses **XSD/WSDL** to define messages, **JAXB/OXM** to map XML to Java objects, `@Endpoint` and `WebServiceTemplate` to handle and invoke services, and interceptors for **SOAP Faults, XML security, WS-Security, certificates, and interoperability testing**. When messages carry a PDF file, image, scanned document, or large binary artifact, knowing only how to marshal XML is no longer enough.

Spring Web Services uses **`WebServiceMessageFactory`** to create and read SOAP messages. The factory determines the `SoapMessage` implementation, how the Envelope is parsed/serialized, and how **MIME attachments** are handled. Two common options are:

- **`SaajSoapMessageFactory`**: built on the **SOAP with Attachments API for Java (SAAJ)**, well suited for standard SOAP integrations; SAAJ relies heavily on a DOM model, so memory usage must be evaluated for large messages.
- **`AxiomSoapMessageFactory`**: built on **AXIOM/StAX**, offering **payload caching**, **attachment caching**, and disk-spooling thresholds for large files. It can fit large payloads well, though certain streaming modes are **incompatible** with mappings/interceptors that read the payload multiple times.

Key takeaway: **both can support attachments** when dependencies, SOAP version, and configuration align. Never equate "has attachments" with "must use AXIOM" or "swapping the factory automatically enables MTOM".

### Learning Objectives

After this lesson in the **Attachments** chapter, you will be able to:

1. Distinguish **SwA/MIME attachments**, **MTOM/XOP**, and inline `xs:base64Binary`.
2. Understand `WebServiceMessageFactory`, `SoapMessageFactory`, `MimeMessage`, `Attachment`, and the role of JAXB `Jaxb2Marshaller`.
3. Select and configure **SAAJ** or **AXIOM** according to **Spring-WS generation**, **SOAP 1.1/1.2**, and memory requirements.
4. Explain accurately what `setAttachmentCaching`, `setAttachmentCacheThreshold`, and `setPayloadCaching` do, and where they conflict with `@PayloadRoot`.
5. Build Spring-WS clients and servers that send, receive, and validate attachments via `MimeMessage`/`MessageContext`.
6. Design JAXB MTOM mappings from XSD without accidentally letting binary data inflate into giant base64 strings.
7. Test MIME headers, `Content-ID`s, missing-file errors, large attachments, WS-Security, certificates, SOAP Faults, and partner interoperability.

> **Principle:** Message factory and JAXB marshaller are **two separate decisions**. The factory creates/reads the SOAP Envelope and MIME parts; JAXB maps XML payloads and coordinates MTOM per contract. You must configure and test **both**.

## 2. Where Do Attachments Live Inside a SOAP Message?

A typical SOAP request contains **HTTP headers** and a **SOAP Envelope**. With binary files, the HTTP entity becomes a **MIME multipart package**, where the root part holds SOAP/XML and one or more additional parts hold binary data.

```mermaid
flowchart TD
    A["HTTPS POST /ws"] --> B["HTTP Content-Type: multipart/related"]
    B --> C["MIME root part: SOAP Envelope"]
    B --> D["MIME attachment: PDF/image"]
    B --> E["MIME attachment: optional metadata"]
    C --> F["SOAP Header: WS-Security / Addressing"]
    C --> G["SOAP Body: XML per XSD"]
    G --> H["Reference / XOP include / business metadata"]
    H -. "Linked via Content-ID/policy" .-> D
    G --> I["Spring-WS endpoint + application service"]
    D --> I
```

The diagram above is **conceptual**, not a claim that every attachment has an `xop:Include` in the SOAP Body. How attachments are referenced depends on **SwA vs. MTOM/XOP** and the published contract.

### 2.1. Roles of Spring-WS APIs

| API | Primary role |
| --- | --- |
| `WebServiceMessageFactory` | Creates new messages or reads messages from an `InputStream`; not a business service. |
| `SoapMessageFactory` | SOAP factory with `soapVersion` property; implementations include SAAJ and AXIOM. |
| `SoapMessage` | Represents SOAP Envelope, Header, Body, Fault, and SOAPAction; also implements `MimeMessage`. |
| `MimeMessage` | Accesses/adds attachments via `addAttachment(...)`, `getAttachment(...)`, `getAttachments()`; exposes XOP package helpers. |
| `Attachment` | Accesses `contentId`, `contentType`, `size`, `InputStream`, or `DataHandler` of a MIME part. |
| `Jaxb2Marshaller` | Marshals/unmarshals XML payloads; `mtomEnabled` enables optimizing binary fields when binding conditions permit. |
| `WebServiceTemplate` | Creates requests via the factory, invokes the HTTP sender, and processes SOAP responses/Faults. |
| `MessageContext` | Exposes the in-flight SOAP request and response to endpoints and interceptors. |

API names follow the **Spring Web Services 4.1.x / Spring Framework 6+** generation with corresponding Jakarta types; on older branches, verify compatible dependencies and packages.

### 2.2. Package `Content-Type` Differs from Individual Part `Content-Type`

A SOAP 1.1 HTTP request **without attachments** typically uses:

```http
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.com/documents/UploadDocument"
```

When MIME parts are present, the top-level `Content-Type` looks like:

```http
Content-Type: multipart/related; boundary="----soap-boundary-01"; type="text/xml"; start="<soap-root@example.org>"
```

Each MIME part carries its own `Content-Type` (for example `text/xml` or `application/pdf`) along with a `Content-ID`. Never set HTTP `Content-Type: application/pdf` on the **entire** SOAP request just because it carries a PDF attachment.

Similarly, with **MTOM/XOP**, the top-level media type is `multipart/related` with `type="application/xop+xml"`, while the actual SOAP binding appears in `start-info` and root part parameters.

## 3. Distinguishing Inline Base64, SOAP with Attachments, and MTOM/XOP

Before selecting a factory, identify the **payload format required by the XSD/WSDL and partners**.

### 3.1. Inline base64Binary: Easy to Use, Bloats XML

Example XSD:

```xml
<xs:element name="documentData" type="xs:base64Binary"/>
```

Marshalled XML contains:

```xml
<doc:documentData>JVBERi0xLjQKJcfs...</doc:documentData>
```

Base64 inflates binary data size by **roughly one-third** before XML tags, headers, compression, and intermediate buffers. A large JAXB `byte[]` also puts pressure on the heap because the app holds the whole payload while the marshaller allocates another representation.

**Suitable when:** binaries are small, the contract/stack only supports inline base64, and resource costs have been measured. **Unsuitable by default:** multi-hundred-MB PDFs under concurrent load.

### 3.2. SwA: MIME Parts as Attachments on the SOAP Message

**SOAP with Attachments (SwA)** places the SOAP Envelope in one MIME part and sends other parts as attachments. Spring-WS exposes these via `MimeMessage`.

With SwA, an application may declare Body metadata such as:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="https://example.com/documents/v1">
    <doc:documentId>DOC-2026-001</doc:documentId>
    <doc:attachmentCid>cid:report-001@example.org</doc:attachmentCid>
</doc:UploadDocumentRequest>
```

**Linking is enforced by the application contract:** merely placing `cid:...` text in XML **does not automatically wire** `MimeMessage.getAttachment(...)`; the server must match it against actual `Content-ID`s, check existence, and verify permissions. WSDL/XSD must document this convention if multi-stack clients are expected to interoperate reliably.

Some systems use **WS-I Attachments Profile/swaRef** to describe attachment references; exact behavior depends on the WSDL binding and toolchain. Do not assume every client generated from an arbitrary WSDL understands SwA automatically.

### 3.3. MTOM/XOP: Optimizing Binary Elements in the XML Infoset

**MTOM (Message Transmission Optimization Mechanism)** combined with **XOP (XML-binary Optimized Packaging)** transmits `xs:base64Binary` data as a MIME part while preserving the element's XML Infoset semantics per schema.

Example XML inside the root MIME part in XOP form:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="https://example.com/documents/v1"
    xmlns:xop="http://www.w3.org/2004/08/xop/include">
    <doc:documentId>DOC-2026-001</doc:documentId>
    <doc:content>
        <xop:Include href="cid:binary-001@example.org"/>
    </doc:content>
</doc:UploadDocumentRequest>
```

During MTOM transmission, `xop:Include` references the binary MIME part; **the business XSD still describes `doc:content` as binary data**, rather than declaring `xop:Include` as an ordinary element in the XSD contract. An MTOM-aware receiver reconstructs the logical value per Infoset/stack rules.

**MTOM is not arbitrary SwA:** SwA carries MIME parts independent of any `base64Binary` element, whereas MTOM optimizes the binary content of an XML element. Two systems that "both support attachments" using different models are still **incompatible**.

### 3.4. Quick Decision Table

| Criterion | Inline base64 | SwA / MIME attachments | MTOM/XOP |
| --- | --- | --- | --- |
| XML Body carries binary | Base64 text. | Usually holds metadata/references per contract; file in separate part. | Logical binary per XSD; wire XML may use `xop:Include`. |
| Top-level HTTP MIME | Standard SOAP media type. | `multipart/related`. | `multipart/related` with XOP media type/parameters. |
| JAXB integration | Easy `byte[]` binding, high heap cost. | Typically manual `MimeMessage`, or tooling/bindings supporting SwA. | `Jaxb2Marshaller.setMtomEnabled(true)` with valid binary binding. |
| Client prerequisites | Understands XML/XSD and base64. | Understands MIME attachments and Body references. | Understands MTOM/XOP and aligned policies. |
| Suitable sizes | Small/medium; benchmark first. | Supports large files depending on factory/storage. | Optimizes large binaries, depending on stack and buffering. |
| Risks | Base64 bloat, large `byte[]` retention. | MIME CID mismatches, orphan attachments, file lifecycles. | MTOM mismatches, XOP namespaces/MIME parameters, signatures. |

**Start from the contract.** Never enable MTOM on the server without aligning WSDL/XSD, generated clients, SOAP version, and security policies with partners.

## 4. Choosing a Message Factory by Version: Three "Versions" to Separate

In the lesson title, **"by version"** covers **three independent axes**:

1. **Spring Web Services / Spring / Jakarta API version**, dictating dependencies, package names, and available implementations.
2. **SOAP 1.1 vs. SOAP 1.2**, dictating Envelope namespaces, `Content-Type`/action bindings, and Fault formats.
3. **Partner XSD/WSDL contract version**, dictating binary elements/MTOM/SwA, namespaces, and existing generated clients.

Never infer "Spring-WS 4.x means SOAP 1.2" or "using Jakarta means MTOM is on automatically". Each axis must be configured, verified, and versioned independently.

### 4.1. By Spring-WS Generation and Java API

| Deployment context | SOAP factories to evaluate | Package ecosystem to align |
| --- | --- | --- |
| Legacy Spring-WS (typically 2.x/3.x) | `SaajSoapMessageFactory` or `AxiomSoapMessageFactory` per actual dependencies. | Usually `javax.xml.soap`, `javax.activation`, `javax.xml.bind`; verify exact versions. |
| Spring-WS 4.x (Spring Framework 6+, Jakarta) | `SaajSoapMessageFactory`; `AxiomSoapMessageFactory` when AXIOM artifacts/dependencies are available. | `jakarta.xml.soap`, `jakarta.activation`, `jakarta.xml.bind`, and matching implementations. |
| Spring Boot auto-configured apps | Inspect the exact factory bean wired into the container/`WebServiceTemplate`. | Avoid accidentally registering a second factory or relying blindly on auto-config. |

**Important:** `AxiomSoapMessageFactory` still has Javadoc and support in the Spring-WS 4.1.x branch; do not memorize a false rule that it was "removed in 4.x". Conversely, **a class existing in a release does not mean your project pulls all AXIOM dependencies** or supports every streaming mode alongside WS-Security interceptors.

**Never mix** JAXB classes generated for `javax.xml.bind` with a runtime supporting only `jakarta.xml.bind`. Upgrading Boot/Spring-WS often requires regenerating JAXB classes and auditing SAAJ/Activation providers—not just changing one import.

### 4.2. By SOAP Version

| Property | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Factory `soapVersion` | `SoapVersion.SOAP_11` | `SoapVersion.SOAP_12` |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Non-multipart HTTP media type | `text/xml` | `application/soap+xml` |
| Standard HTTP binding action | `SOAPAction` header | `action` parameter on `application/soap+xml` when present. |
| SOAP Fault | `faultcode`/`faultstring`/`detail` | `Code`/`Reason`/`Detail` |
| Attachments | SwA or MTOM per contract. | SwA/MTOM per contract with matching MIME bindings. |

**Switching SOAP 1.1 to SOAP 1.2 is not just changing a factory setter**: WSDL bindings, `Content-Type`/MIME root parts, Faults, HTTP senders, WS-Security policies, and clients must all align with the new version.

### 4.3. By Contract Version

For example, XSD v1 declares:

```xml
<xs:element name="content" type="xs:base64Binary"/>
```

Moving from inline base64 to MTOM **can preserve the logical XML Infoset** if clients support MTOM and WSDL/policies agree. However, legacy partners expecting inline base64 will fail to decode MIME/XOP packages. With SwA, changing a Body reference from a plain string to `cid:...` can also be a **breaking contract change**.

Always test **new producer ↔ un-regenerated old consumer**, not just both sides upgraded together.

## 5. SaajSoapMessageFactory: Baseline Choice with MIME Attachments

### 5.1. SAAJ Uses DOM, Which Does Not Mean "No File Support"

`SaajSoapMessageFactory` uses Jakarta/Javax **SOAP with Attachments API for Java**, producing `SaajSoapMessage` which implements `MimeMessage`. It supports `addAttachment`, `getAttachment`, and multipart SOAP messages. For small/medium SOAP services or stacks already using SAAJ, it is usually the easiest option to integrate.

**Performance limitation:** SAAJ builds on DOM for the SOAP message, incurring memory cost on large Envelopes/Bodies. Attachments may also be retained or materialized depending on provider and usage—never assume large files stream straight to disk simply because the factory is named SAAJ.

### 5.2. Configuring a SOAP 1.1 Server with the `messageFactory` Bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SaajMessageFactoryConfig {

    @Bean("messageFactory")
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory =
            new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
```

This illustrates a **server configuration with Spring-WS infrastructure**, assuming `@EnableWs`, `MessageDispatcherServlet`, endpoint mappings, and XSD/WSDL are configured separately. The bean name `messageFactory` matters for how `MessageDispatcherServlet` discovers the factory in traditional setups; in Spring Boot auto-configured apps or custom servlet contexts, verify which bean is **actually wired**.

**Register only one factory per dispatcher unless you implement an explicit routing strategy.** Never register both SAAJ and AXIOM beans with the same name expecting Spring to pick dynamically based on incoming file size.

### 5.3. SOAP 1.2 with SAAJ

```java
@Bean("messageFactory")
public SaajSoapMessageFactory soap12MessageFactory() {
    SaajSoapMessageFactory factory =
        new SaajSoapMessageFactory();
    factory.setSoapVersion(SoapVersion.SOAP_12);
    return factory;
}
```

**This is an alternative** to the SOAP 1.1 config above, not a second bean with the same name in the same context. It works only when the SAAJ provider supports SOAP 1.2 alongside matching WSDL, transport, and security settings.

If you pass a pre-created `jakarta.xml.soap.MessageFactory` into `SaajSoapMessageFactory`'s constructor, the SOAP version may **depend on the injected `MessageFactory`**, and `setSoapVersion(...)` might no longer take effect. Check the Javadoc for your exact version and test the emitted Envelope/MIME output.

### 5.4. Dependencies and Runtime Generation

In the Jakarta generation (Spring-WS 4.x), you need compatible dependencies for **Jakarta XML SOAP API + SAAJ implementation**, **Jakarta Activation API + provider** when using attachments/`DataHandler`, and JAXB API/runtime when using OXM. Exact coordinates are governed by your project's **Spring Boot dependency management / BOM / build tool**.

Do not guess version numbers from package names; in a real project, verify:

- Does the classpath include `SaajSoapMessageFactory` and a compatible `jakarta.xml.soap.MessageFactory` implementation?
- Does `Jaxb2Marshaller` have a Jakarta JAXB runtime provider?
- Does `jakarta.activation.DataHandler` have a MIME data handler provider?
- Can the SOAP message factory create SOAP 1.1/1.2 messages and send/receive attachments?
- When upgrading from `javax` to Jakarta, were XJC-generated classes and SAAJ `AttachmentPart` code migrated consistently?

**`ClassNotFoundException`/`NoClassDefFoundError` on the SOAP factory is a dependency-generation issue**, never something to "fix" by altering the XSD.

## 6. AxiomSoapMessageFactory: Attachment Caching and Streaming Must Be Configured Separately

AXIOM stands for **AXis Object Model**, built on **StAX**. Spring-WS provides `AxiomSoapMessageFactory` to create SOAP messages. When handling large binary documents, AXIOM offers helpful memory-saving options, notably **caching large attachments to disk**.

### 6.1. Four Properties That Must Not Be Confused

| Property | Default per 4.1.x Javadoc | Effect |
| --- | --- | --- |
| `payloadCaching` | `true` | Allows the SOAP Body payload to be re-read by mappings/interceptors; `false` enables single-pass streaming but breaks many Spring-WS components. |
| `attachmentCaching` | `false` | When `true`, AXIOM can cache **large attachments** to disk instead of keeping them in memory, above the threshold. |
| `attachmentCacheThreshold` | `4096` bytes | Size threshold above which an attachment is cached to disk when attachment caching is enabled. |
| `attachmentCacheDir` | OS temp directory | Directory for cached files; must exist, be writable, and be protected for permissions/space. |

**Two independent mechanisms:**

- `payloadCaching`: governs **SOAP Body XML**, affecting mappings, interceptors, and validators.
- `attachmentCaching`: governs **MIME attachment content** and where binary data is buffered.

Setting `attachmentCaching=true` **does not require** `payloadCaching=false`. For services relying on `@PayloadRoot`, keep **`payloadCaching=true`** unless you have redesigned all endpoint mappings and interceptors.

### 6.2. Java Configuration for AXIOM and the Cache Directory

```java
import java.io.File;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.axiom.AxiomSoapMessageFactory;

@Configuration
public class AxiomMessageFactoryConfig {

    @Bean("messageFactory")
    public AxiomSoapMessageFactory messageFactory(Environment environment) {
        String cachePath = environment.getRequiredProperty(
            "soap.attachments.cache-dir");
        File directory = new File(cachePath);
        if (!directory.isDirectory() || !directory.canWrite()) {
            throw new IllegalStateException(
                "Attachment cache directory is not ready");
        }

        AxiomSoapMessageFactory factory =
            new AxiomSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);

        // Files larger than the threshold can be cached to disk.
        factory.setAttachmentCaching(true);
        factory.setAttachmentCacheDir(directory);
        factory.setAttachmentCacheThreshold(256 * 1024);

        // Essential when using @PayloadRoot, validators, or logging interceptors.
        factory.setPayloadCaching(true);

        // Disallow reading external entities from untrusted XML.
        factory.setSupportingExternalEntities(false);
        return factory;
    }
}
```

This **replaces the SAAJ config** in section 5—never register two beans with the same name. `256 * 1024` (256 KiB) is illustrative, **not a universal optimum**. Tune based on heap, disk throughput, concurrency, average/max file sizes, security overhead, and real load.

On Windows or containers, configure `soap.attachments.cache-dir` to a real writable path with sufficient disk quota; this example intentionally **avoids hardcoding** `/tmp` or a fixed drive letter.

### 6.3. Common Mistake: Disabling `payloadCaching` to "Stream Everything"

```java
// DO NOT use this setting by default with @PayloadRoot or validators.
factory.setPayloadCaching(false);
```

Per Spring-WS documentation for `AxiomSoapMessageFactory`, when `payloadCaching=false`, the SOAP Body is read directly as a stream and **can be consumed only once**. Components such as:

- `PayloadRootAnnotationMethodEndpointMapping`;
- `PayloadValidatingInterceptor`;
- `PayloadLoggingInterceptor`;
- Custom interceptors/mappings calling `getPayloadSource()` upfront;

all read the XML payload. **They are incompatible with single-pass streaming under normal usage.** If the QName is consumed during mapping, the endpoint may find nothing left to unmarshal.

In this mode, Spring-WS recommends mappings **that do not consume the Body**, such as `SoapActionAnnotationMethodEndpointMapping`, provided that:

1. The contract/WSDL SOAPAction is verified and routes to the right endpoint.
2. `SOAPAction` is never treated as proof of authentication or authorization.
3. If XSD validation is needed, you design an alternative pipeline rather than silently skipping validation just to stream.
4. Security/XML Signature and logging may still force materializing the payload.
5. Tests prove data is read **strictly once** while still enforcing all business rules.

**Bottom line:** to cut heap bloat from large files, **enable attachment caching first**; do not blindly disable `payloadCaching`. They solve different problems.

### 6.4. Disk Cache Management Is an Operational Responsibility

When attachments spool/cache to disk:

- The directory must be **non-public**, with read/write permissions restricted to the process account.
- Never place sensitive payloads on unmonitored shared volumes; apply encryption at rest per policy.
- Enforce **disk quotas, inode limits, total bytes, concurrent requests**, and per-file size caps.
- Manage cleanup lifecycles on request completion, parser/WS-Security errors, timeouts, client disconnects, and restarts.
- Test disk-full conditions, missing write permissions, exhausted quotas, and lost temp volumes.
- Never use client-supplied filenames in cache paths; use server-controlled IDs/paths only.
- Monitor disk I/O, parse times, heap, GC, latency, orphaned temp files, and container/node impact.

**Attachment caching is not business file storage.** Accepted documents must be persisted via a storage service with its own validation, retention, and idempotency policies. Intermediate cache files can be deleted once the SOAP message finishes—never store cache paths as business records.

### 6.5. Understanding the Limits of "End-to-End Streaming"

Even AXIOM/StAX cannot guarantee flat memory if:

- SOAP security runs **XML Signature/canonicalization** over DOM;
- An XSD validator/interceptor reads the Body multiple times;
- The application service reads attachments into `byte[]` or `ByteArrayOutputStream`;
- A logging API converts the entire SOAP/MIME package into a `String`;
- JAXB binds huge XML lists into a `List`;
- A reverse proxy buffers requests/responses before forwarding;
- An HTTP client retries and buffers non-repeatable messages;
- Response generation emits a huge document and fails after the HTTP stream has committed.

Thus "Axiom + `payloadCaching=false`" is not a magic silver bullet. **Benchmark with your exact SOAP stack, WS-Security policy, proxies, message factory, marshaller, and concurrency.**

## 7. Placing the Message Factory in the Right Context: Server vs. Client

### 7.1. Server Flow

On the server, `MessageDispatcherServlet` retrieves the message factory from its Spring context to:

1. Read SOAP requests from HTTP transport.
2. Decode MIME packages/attachments into a `MimeMessage`-capable `SoapMessage`.
3. Run SOAP security/interceptors and endpoint mappings.
4. Invoke the endpoint handling Body and attachments.
5. Build SOAP responses/Faults along with MIME parts if any.

Example server infrastructure:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class DocumentSoapServerConfig {
    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            documentSoapServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

Pair this with **one** SAAJ or AXIOM `@Bean("messageFactory")`, `@Endpoint`, XSD/WSDL, and security interceptors. These are two pieces of a Spring Boot servlet-transport app, not a complete WSDL/endpoint setup.

In applications with multiple servlets or Spring contexts, check **which factory lives in which context**. Defining a `messageFactory` bean in a different context does not guarantee the servlet picks it up. Inspect the active runtime bean and send a MIME attachment request over HTTP to confirm.

### 7.2. Client Flow

On the client, `WebServiceTemplate` accepts the chosen factory:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class DocumentSoapClientConfig {

    @Bean
    public Jaxb2Marshaller documentMarshaller() {
        Jaxb2Marshaller binding = new Jaxb2Marshaller();
        binding.setContextPath("com.example.documents.contract.v1");
        return binding;
    }

    @Bean
    public WebServiceTemplate documentTemplate(
            @Qualifier("soap11ClientFactory")
            SaajSoapMessageFactory clientFactory,
            Jaxb2Marshaller documentMarshaller) {
        WebServiceTemplate template =
            new WebServiceTemplate(clientFactory);
        template.setMarshaller(documentMarshaller);
        template.setUnmarshaller(documentMarshaller);
        return template;
    }
}
```

This snippet **assumes** a `soap11ClientFactory` bean is registered. If the server also defines `messageFactory`, `@Qualifier` prevents accidentally injecting the server bean into the client template.

**Client and server do not need the same factory implementation.** An SAAJ client can call an AXIOM server cleanly over a shared SOAP/MIME contract; Spring-WS and Java implementations on each side are internal details. What must match are **SOAP version, WSDL/XSD, MIME/MTOM, WS-Security, and transport**.

### 7.3. Can SOAP 1.1 and SOAP 1.2 Be Configured Simultaneously?

On the client, you can define **two separate `WebServiceTemplate`s**, each wired to its matching factory:

```text
WebServiceTemplate SOAP 1.1
  → SaajSoapMessageFactory(SOAP_11)
  → WSDL/HTTP SOAP 1.1 binding

WebServiceTemplate SOAP 1.2
  → SaajSoapMessageFactory(SOAP_12)
  → WSDL/HTTP SOAP 1.2 binding
```

On the server, a single `SaajSoapMessageFactory` configured with `setSoapVersion(SOAP_11)` **does not automatically accept all SOAP versions**. To expose both, design distinct factory/servlet paths or stack configurations and test every binding, Header, Fault, and MTOM case. Never set `setSoapVersion(SOAP_12)` and expect SOAP 1.1 clients to keep working unchanged.

### 7.4. Never Hardcode Multipart `Content-Type` Outside the Factory

The factory coordinates with the serializer and HTTP sender to emit matching MIME boundaries, root part `Content-ID`, `Content-Type`/`Content-Transfer-Encoding`, and body bytes. Application code must never manually set:

```http
Content-Type: multipart/related; boundary="hard-coded"
```

when the SOAP message factory serializes with a different boundary. Use **Spring-WS `MimeMessage`/MTOM APIs**, let the stack serialize MIME, and verify actual headers in wire-level tests.

## 8. Sending SwA Attachments with `WebServiceTemplate`

Suppose the `UploadDocument` service has a JAXB request holding metadata only:

```xml
<doc:UploadDocumentRequest
    xmlns:doc="https://example.com/documents/v1">
    <doc:documentId>DOC-2026-001</doc:documentId>
    <doc:attachmentCid>cid:report-001@example.org</doc:attachmentCid>
</doc:UploadDocumentRequest>
```

In the XSD, `attachmentCid` can use `xs:anyURI` or a policy-constrained string, explicitly documented as **a MIME attachment CID reference** checked by the server for existence and uniqueness. If both partners support WS-I `swaRef`, consider that standardized profile binding instead of a custom convention.

### 8.1. Client Using `WebServiceMessageCallback` to Attach a MIME Part

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapMessage;

public final class DocumentSoapClient {
    private final WebServiceTemplate template;

    public DocumentSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public UploadDocumentResponse upload(
            Path filePath,
            String documentId) {

        String cid = "report-001@example.org";
        UploadDocumentRequest request = new UploadDocumentRequest();
        request.setDocumentId(documentId);
        request.setAttachmentCid("cid:" + cid);

        Object received = template.marshalSendAndReceive(
            "https://api.example.com/ws",
            request,
            message -> {
                SoapMessage soap = (SoapMessage) message;
                soap.setSoapAction(
                    "https://example.com/documents/UploadDocument");
                soap.addAttachment(
                    cid,
                    new FileSystemResource(filePath),
                    "application/pdf"
                );
            }
        );
        return (UploadDocumentResponse) received;
    }
}
```

This example demonstrates **SwA/manual MIME attachments**, not JAXB MTOM. Key preconditions:

- `UploadDocumentRequest`/`UploadDocumentResponse` are assumed generated from XSD, and `WebServiceTemplate` has a matching SOAP factory and marshaller/unmarshaller.
- `SoapMessage` is a `MimeMessage`, exposing `addAttachment(contentId, InputStreamSource, contentType)`.
- `FileSystemResource` opens a fresh `InputStream` on demand; Spring-WS docs note **`InputStreamSource.getInputStream()` may be called multiple times**. Never pass a single-use stream source if the factory/sender might re-read.
- `filePath` must point to an **application-authorized file** that stays alive throughout marshalling and sending—never accept arbitrary user paths and open them directly.
- Actual `cid` values must be **unique and match the reference** in the SOAP Body; a fixed ID is used here only for readability, not production.
- Under SOAP 1.2, actions/bindings follow SOAP 1.2; `soap.setSoapAction(...)` is conceptual and should be tested against the actual MIME/HTTP action emitted by the factory.

**Never build multipart bodies via string concatenation.** Spring-WS and the HTTP sender handle MIME boundaries, content transfer encodings, `Content-ID`s, and HTTP entity headers.

### 8.2. Why Not Use `ByteArrayResource` for Every File?

`ByteArrayResource` is convenient for small tests with a few bytes:

```java
byte[] testPdfHeader = "%PDF-1.7\n".getBytes(
    java.nio.charset.StandardCharsets.US_ASCII);
soap.addAttachment(
    "test-001@example.org",
    new org.springframework.core.io.ByteArrayResource(testPdfHeader),
    "application/pdf");
```

However, `ByteArrayResource` holds **all bytes on the heap**. With large files and concurrent requests, that negates the memory savings of AXIOM disk caching. In production, prefer repeatable file/resource streams with explicit lifecycles, byte limits, I/O caps, and strict permissions.

`"%PDF-1.7\n"` is only a **synthetic test header**, not a complete PDF. Never treat it as proof of real PDF processing.

### 8.3. Choosing `Content-ID`: References Must Resolve Cleanly

In a MIME message, `Content-ID` identifies a MIME part. When referencing it by URI, the app writes `cid:report-001@example.org`. Keep these three representations clear:

```text
MIME header:  Content-ID: <report-001@example.org>
SOAP Body:    cid:report-001@example.org
Java API:     getAttachment("report-001@example.org")
```

APIs may normalize/strip angle brackets or prefixes depending on the provider; **test on your exact SAAJ/AXIOM runtime**. Never copy `<...>` from raw MIME headers blindly into `getAttachment(...)`. Every request must verify **unique references, valid syntax, and accurate part matching**.

With multiple attachments, iterate `getAttachments()`, check for duplicate CIDs, and cross-check against Body references instead of blindly taking the first part. Never treat an XSD-valid `attachmentCid` XML element as proof the MIME part exists.

## 9. Reading Attachments in `@Endpoint` via `MessageContext`

Spring-WS injects `MessageContext` into endpoint methods via `MessageContextMethodArgumentResolver`. This provides access to the **full SOAP request**, beyond the JAXB Body object.

### 9.1. Endpoint Verifying Body Reference and MIME Part

```java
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
public final class DocumentUploadEndpoint {
    private static final String NS =
        "https://example.com/documents/v1";
    private static final long MAX_BYTES = 25L * 1024 * 1024;

    private final DocumentStoreService documentStore;

    public DocumentUploadEndpoint(DocumentStoreService documentStore) {
        this.documentStore = documentStore;
    }

    @PayloadRoot(namespace = NS, localPart = "UploadDocumentRequest")
    @ResponsePayload
    public UploadDocumentResponse upload(
            @RequestPayload UploadDocumentRequest request,
            MessageContext context) throws IOException {

        String uri = request.getAttachmentCid();
        if (uri == null || !uri.startsWith("cid:")) {
            throw new InvalidDocumentFault("Missing attachment CID");
        }
        String contentId = uri.substring(4);
        if (!contentId.matches(
                "[A-Za-z0-9._-]{1,80}@[A-Za-z0-9.-]{1,100}")) {
            throw new InvalidDocumentFault("Invalid CID");
        }

        if (!(context.getRequest() instanceof MimeMessage requestMime)) {
            throw new InvalidDocumentFault(
                "SOAP message does not support MIME");
        }

        Attachment attachment = requestMime.getAttachment(contentId);
        if (attachment == null) {
            throw new InvalidDocumentFault(
                "Referenced attachment not found");
        }

        long declaredSize = attachment.getSize(); // May be -1.
        if (declaredSize > MAX_BYTES) {
            throw new InvalidDocumentFault("File exceeds limit");
        }

        try (InputStream input = attachment.getInputStream()) {
            // Application service checks principal/permissions, MIME,
            // actual byte count, signature/malware policies, and idempotency.
            String receiptId = documentStore.savePdfBounded(
                request.getDocumentId(), input, MAX_BYTES);

            UploadDocumentResponse response =
                new UploadDocumentResponse();
            response.setReceiptId(receiptId);
            return response;
        }
    }
}
```

This **illustrates endpoint structure**, not a standalone compilable project:

- `UploadDocumentRequest`/`UploadDocumentResponse` are generated XSD/JAXB types, and `DocumentStoreService`/`InvalidDocumentFault` are application-defined types.
- `DocumentStoreService.savePdfBounded` **must count and cap actual received bytes**, never trusting `getSize()` alone since it can return `-1` (unknown) or spoofed metadata.
- `Attachment.getInputStream()` must be closed afterward; the API specifies the caller owns closing the stream.
- Checking attachment `Content-Type` is necessary yet **insufficient** to prove a file is a genuine PDF. Check magic bytes/safe parsing, virus scanning, and file-type policies.
- Authentication and authorization must rely on the **verified caller identity**, not client-supplied `documentId` or metadata.
- Never drain the entire stream into `byte[]` just to inspect it; use bounded streaming/staging and atomic state transitions.

**Crucial note:** this code only checks **one** referenced CID. If the contract mandates **strictly one attachment**, iterate `getAttachments()` to reject extra MIME parts. For multi-file requests, confirm every reference matches a part with no orphaned or duplicate attachments per policy.

### 9.2. Why Doesn't `@RequestPayload` Contain the MIME File Automatically?

`@RequestPayload UploadDocumentRequest` instructs Spring-WS to unmarshal the **SOAP Body payload** via an adapter. A MIME attachment does not automatically populate a Java field on an SwA JAXB request merely by arriving in the same HTTP entity. In SwA/manual attachments, the endpoint uses `MessageContext` or an attachment-layer helper to read non-Body parts.

With **MTOM**, the boundary differs: binary fields on JAXB objects can map automatically via XSD/MTOM bindings without calling `getAttachment` manually, provided marshaller, adapter, and provider support it. Never conflate the two styles.

### 9.3. Creating a Response with a MIME Attachment

An endpoint returning an XML receipt **plus a file** can also access the response message:

```java
// Inside an endpoint with MessageContext context:
MimeMessage responseMime = (MimeMessage) context.getResponse();
responseMime.addAttachment(
    "receipt-001@example.org",
    new org.springframework.core.io.FileSystemResource(receiptFile),
    "application/pdf"
);
// Return the JAXB response holding the matching CID reference
// (the adapter subsequently marshals @ResponsePayload).
```

This is a **fragment**, relying on `receiptFile`, response JAXB types, and endpoint adapter support—not a full method. Attaching to the response must happen **before the HTTP response commits**, with the source staying open/repeatable through serialization. If signing or encrypting the SOAP response under WS-Security, verify that MIME attachments are protected per the attachment profile.

### 9.4. Testing Attachment Lifecycles

After handling the file:

- Close input streams and temp outputs safely even when parsers or storage throw exceptions.
- Never write files to paths built from client filenames; generate server-side IDs.
- Manage transactions and idempotency: if the file saved before a response timeout, retries must not create unwanted duplicates.
- Never delete outbound source files before the HTTP sender finishes reading them.
- Ensure staging files are cleaned up on XML/schema errors, Faults, or WS-Security failures.
- Keep **message factory temp caches** separate from **business storage** with distinct retention/ACL policies.

## 10. JAXB/MTOM: Enabling on the Marshaller vs. on the Factory

A common mistake: configuring `SaajSoapMessageFactory` or `AxiomSoapMessageFactory` and assuming MTOM engages automatically. **A MIME-capable factory is only one prerequisite.** For `xs:base64Binary` fields to travel as XOP/MIME attachments, JAXB bindings, marshaller, SOAP message/provider, and partner support must all align.

### 10.1. Sample XSD for a Binary Field

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:doc="https://example.com/documents/v1"
           xmlns:xmime="http://www.w3.org/2005/05/xmlmime"
           targetNamespace="https://example.com/documents/v1"
           elementFormDefault="qualified">

    <xs:element name="UploadDocumentRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="documentId" type="xs:string"/>
                <xs:element name="content"
                            type="xs:base64Binary"
                            xmime:expectedContentTypes="application/pdf"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

`xmime:expectedContentTypes` documents expected media types in XML Schema/MTOM bindings; XJC may generate `DataHandler` or another binary type **depending on generator, binding customizations, and runtime**. The XSD does not configure factories, HTTP senders, or antivirus scanning.

This is an **alternative contract** replacing the SwA `attachmentCid` field from sections 8–9; never mix both styles expecting the same payload shape.

### 10.2. Configuring `Jaxb2Marshaller` with MTOM Enabled

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class DocumentMtomBindingConfig {

    @Bean
    public Jaxb2Marshaller mtomDocumentMarshaller() {
        Jaxb2Marshaller binding = new Jaxb2Marshaller();
        binding.setContextPath("com.example.documents.mtom.v1");
        binding.setMtomEnabled(true);
        return binding;
    }
}
```

Here:

- `com.example.documents.mtom.v1` is the assumed JAXB/XJC package generated from the MTOM XSD.
- `setMtomEnabled(true)` enables MTOM on **that marshaller bean**; it does not set the SOAP version.
- The SOAP factory must still support `MimeMessage`/XOP, and the HTTP sender must serialize MIME accurately.
- **Verify** both client and server actually use this MTOM marshaller bean—annotation-based JAXB endpoint adapters do not always pick up a newly declared `Jaxb2Marshaller` bean automatically.
- Small values may still be sent as inline base64 or handled differently by providers; **never test MTOM solely by asserting "no base64 text"** unless thresholds and serialization policies are locked down.

### 10.3. JAXB `DataHandler` Field

With Jakarta JAXB on modern Java, an illustrative JAXB model looks like:

```java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;
import jakarta.xml.bind.annotation.XmlRootElement;

@XmlRootElement(
    name = "UploadDocumentRequest",
    namespace = "https://example.com/documents/v1")
@XmlAccessorType(XmlAccessType.FIELD)
public class UploadDocumentRequest {
    @XmlElement(
        namespace = "https://example.com/documents/v1",
        required = true)
    private String documentId;

    @XmlElement(
        namespace = "https://example.com/documents/v1",
        required = true)
    @XmlMimeType("application/pdf")
    private DataHandler content;

    // Illustrative getters/setters omitted.
}
```

This **illustrates binding structure**, not advice to hand-edit generated files. In **contract-first** projects, use XJC/binding customizations to generate types and annotations from XSD and manage generated sources via your build. On legacy Spring-WS/JAXB 2.x, `DataHandler`/`XmlMimeType` live in `javax.activation`/`javax.xml.bind.annotation` instead of Jakarta.

### 10.4. Setting `DataHandler` from a File Source

```java
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;

// Inside a client after building the contract object:
UploadDocumentRequest request = new UploadDocumentRequest();
request.setDocumentId("DOC-2026-001");
request.setContent(new DataHandler(
    new FileDataSource(pdfFile)));

// WebServiceTemplate uses the configured mtomDocumentMarshaller
// and MIME/XOP-capable message factory.
Object response = webServiceTemplate.marshalSendAndReceive(
    "https://api.example.com/ws", request);
```

This assumes `pdfFile` is an application-controlled `java.io.File` and the JAXB class exposes matching getters/setters. The file must exist until marshalling and sending finish. For WSDL SOAP 1.1 actions, pass an appropriate `SoapActionCallback`; never set MIME boundaries manually.

If JAXB holds a huge `byte[]` and the runtime copies it multiple times, enabling MTOM **does not automatically turn it into low-memory streaming**. Consider properly backed `DataHandler`/`DataSource` instances and measure total heap/CPU for your implementation.

### 10.5. MTOM and SOAP Message Factory Must Align

The proper pipeline requires every link:

```mermaid
flowchart LR
    A["XSD xs:base64Binary + xmime policy"] --> B["XJC/JAXB binding"]
    B --> C["Jaxb2Marshaller mtomEnabled"]
    C --> D["Saaj/Axiom SoapMessageFactory"]
    D --> E["MIME/XOP package over HTTP"]
    E --> F["MTOM-aware SOAP consumer"]
    F --> G["Accurate binary value, validate/authorize"]
```

If any link is misconfigured, the payload may revert to inline base64, produce MIME unreadable to partners, drop attachments, or fail JAXB binding. In particular, **WS-Security signatures over MTOM/XOP** require agreeing on XML Infoset/attachment protection—never assume every MIME part is signed simply because the SOAP Body carries a `Signature`.

## 11. MIME Wire Format: What to Inspect on HTTP?

A SOAP client may pass an object-level mock test yet emit **broken MIME headers** on the network. With attachments, inspect **top-level `Content-Type`**, individual MIME parts, `Content-ID`, `Content-Transfer-Encoding`, boundaries, and consistency between Body references and external parts.

### 11.1. MIME Package Layout for SOAP 1.2 MTOM

The example below is an **illustrative wire-format sketch** (not a byte-accurate HTTP request, and never a template for a DIY production multipart parser):

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: multipart/related; boundary="mime-boundary-01"; type="application/xop+xml"; start="<root-001@example.org>"; start-info="application/soap+xml"

--mime-boundary-01
Content-Type: application/xop+xml; charset=utf-8; type="application/soap+xml"
Content-Transfer-Encoding: 8bit
Content-ID: <root-001@example.org>

<env:Envelope
  xmlns:env="http://www.w3.org/2003/05/soap-envelope"
  xmlns:doc="https://example.com/documents/v1"
  xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <env:Body>
    <doc:UploadDocumentRequest>
      <doc:documentId>DOC-2026-001</doc:documentId>
      <doc:content>
        <xop:Include href="cid:binary-001@example.org"/>
      </doc:content>
    </doc:UploadDocumentRequest>
  </env:Body>
</env:Envelope>

--mime-boundary-01
Content-Type: application/pdf
Content-Transfer-Encoding: binary
Content-ID: <binary-001@example.org>

...PDF binary bytes...
--mime-boundary-01--
```

**Checks to perform:**

1. Top-level media type is **`multipart/related`**, with boundary and root part parameters.
2. The root part represents **SOAP/XOP** matching the SOAP version binding.
3. `xop:Include/@href` points to the exact `Content-ID` of the binary MIME part.
4. The binary part has the contract `Content-Type`, exact bytes, and was not converted to text.
5. Closing boundaries, CRLF/framing, and MIME headers are generated by the serializer—never build strings manually as shown here.
6. On HTTP, `Content-Length`/chunking are managed by transport (omitted here for clarity).

With **SOAP 1.1 + MTOM**, MIME parameters and the root part must reflect SOAP 1.1 (`text/xml`) rather than SOAP 1.2's `application/soap+xml`. Never swap only the Envelope namespace while keeping mismatched MIME media types or actions.

### 11.2. SwA MIME Packages Differ from MTOM in XML Linking

An SwA request may carry a `text/xml` root part containing metadata and an `application/pdf` attachment. **`xop:Include` is not required.** When the Body contains `<attachmentCid>cid:binary-001@example.org</attachmentCid>`, the server performs CID resolution per contract.

If the WSDL describes SwA using `mime:multipartRelated`, `mime:part`, and `mime:content`, client codegen must support WSDL MIME extensions. If one side expects MTOM/XOP while the other sends an SwA reference, both MIME packages carry a PDF yet bind into JAXB completely differently.

### 11.3. MIME Part `Content-Type` Is Untrusted Input

Sender-supplied `Content-Type: application/pdf` **does not prove** actual bytes are a PDF. A malicious file can use a `.pdf` extension or `application/pdf` header while carrying arbitrary payloads. Enforce:

- Content-type allowlists per operation and client policy;
- Magic-byte and structural inspection via safe parsers, not just extensions;
- Size limits on **both the total request and each MIME part**;
- Virus/malware scanning and rules against embedded scripts, macros, or dangerous archives per environment;
- Server-generated storage names/IDs rather than building paths from `Content-Disposition filename`;
- Protection against path traversal, symlinks, and overwrites;
- Separation between staging/quarantine and publicly served storage.

WSDL/XSD validation of the SOAP Body **does not inspect MIME attachment bytes**. Enforce media/file checks at the application and security policy layers.

## 12. Securing SOAP Attachments and WS-Security

### 12.1. Threats and Mandatory Controls

| Threat | How it occurs | Mandatory control |
| --- | --- | --- |
| **Oversized attachment** | Request uploads a file exhausting heap/disk. | HTTP/part quotas, bounded streaming, concurrency caps, timeouts, disk monitoring. |
| **Too many MIME parts** | Many small parts add up to huge load. | Cap total bytes, part count, header count, and metadata size. |
| **Duplicate Content-ID** | Two parts share a CID, making Body lookup ambiguous. | Enforce unique CIDs and reject duplicates per policy. |
| **Missing/orphan part** | Body points to nonexistent part or extra unreferenced parts arrive. | Enforce 1-to-1 contract matching; reject invalid/extra parts. |
| **Spoofed Content-Type** | Dangerous file claims to be PDF. | Content sniffing/safe file parsers, malware scanning, allowlists. |
| **Path traversal** | MIME filename contains `../` or absolute paths. | Server-generated filenames; never append raw client filenames. |
| **XXE via embedded XML** | Attachment holds XML/SVG/Office XML with external entities. | Harden every file parser, not just the SOAP parser. |
| **ZIP/decompression bomb** | Small compressed upload expands enormously. | Cap decompressed bytes, depth, entry count, expansion ratio, and timeout. |
| **Temp data leakage** | AXIOM cache leaves secrets in temp directory. | Strict ACLs, disk encryption, cleanup, retention, quotas, incident policy. |
| **Signature omits attachments** | Only SOAP Body XML is signed; file bytes are altered. | Agree on WS-Security attachment protection; verify actual bytes/parts. |
| **Request replay** | An upload operation is replayed. | Idempotency keys, authenticated principals, dedup, timestamps, business rules. |
| **Data leak via Faults/logs** | Logging raw MIME or client tokens/filenames. | Redaction, trace IDs, log caps; public Faults never expose raw file content. |

### 12.2. SOAP Message Signatures Do Not Automatically Cover Every MIME Part

Seeing `wsse:Security` and an XML Signature does not prove attachment bytes lie inside the **signed scope**. Verify:

- Which **Body elements** and which attachments are covered by signature references;
- Whether WS-Security **SOAP Message Security / SwA attachment profile** or a partner-supported MTOM/XOP protection profile is active;
- Whether the receiver verifies the exact MIME part bytes later consumed by the application;
- Whether MIME part substitution, duplicate CIDs, or signature wrapping is possible;
- Where decryption happens and how staging files are protected when encryption is used;
- Whether certificate chains, truststores, algorithm policies, and timestamp/replay checks are aligned.

**Never look at a `Signature` element and assume the file is protected.** Test altering **one byte in the attachment** and confirm rejection per policy. For SOAP Faults or pre-auth upload failures, never dump confidential file bytes into Fault details for debugging.

### 12.3. TLS/mTLS and Transport Security

HTTP attachment bytes must be protected in transit:

- HTTPS with proper certificate chain and hostname verification.
- mTLS when partners require client-certificate identity verification.
- When a reverse proxy terminates TLS, protect backend hops and trust `Forwarded` headers only from configured proxies.
- Enforce quotas/size caps at both the gateway **and** backend; gateways may return `413` or `415` before the SOAP stack runs.
- Never install a trust-all `TrustManager` or disable hostname verification to fix TLS tests.

TLS secures the **transport channel**, not `documentId` authorization, XML Signatures/WS-Security, or malware scanning on received files.

### 12.4. MIME Parsers and XML Parsers Must Be Hardened Independently

A multipart SOAP message passes through multiple parsers: HTTP, MIME, XML/Envelope, XSD, and sometimes PDF/ZIP/XML file parsers. Hardening one does not protect the others.

Enforce limits at every layer:

```text
Gateway:
  max request bytes, header bytes, timeout, concurrency
      ↓
MIME parser:
  max parts, part bytes, header length, boundary sanity
      ↓
SOAP parser:
  Envelope size, XML entity/DTD policy, depth
      ↓
WS-Security:
  trusted certificate, signatures, timestamps, references
      ↓
XSD/JAXB:
  Body QName, required fields, type, cardinality
      ↓
Attachment handler:
  CID, file type, actual bytes, malware scanning, storage ACL
      ↓
Business:
  authorization, dedup/idempotency, retention, audit
```

This is a **responsibility stack**, not a rigid physical ordering when messages are encrypted or interceptors validate early. The key is **never skipping a layer just because `attachmentCaching` or MTOM is enabled**.

## 13. SOAP Faults and HTTP Errors When Attachments Fail

### 13.1. Distinguishing Pre-Endpoint vs. Post-Endpoint Failures

| Scenario | Typical detection layer | Handling to verify |
| --- | --- | --- |
| HTTP entity exceeds gateway limit | HTTP gateway/servlet | May return `413` with no SOAP Fault; endpoint never runs. |
| Top-level `Content-Type` unsupported by binding | HTTP/SOAP message receiver | May return `415` or protocol error; skip JAXB unmarshalling. |
| Missing multipart boundary or malformed MIME | MIME parser/message factory | Fails before endpoint mapping; Fault not always possible. |
| SOAP 1.2 Envelope sent to 1.1-only factory | SOAP parser/protocol | Version mismatch/binding error; never switch factory by filename. |
| Body CID has no matching part | Endpoint/application validation | Contract Fault `INVALID_ATTACHMENT_REFERENCE` if published. |
| Disallowed attachment content type | Attachment validation | Sender/Client Fault or published business error. |
| File exceeds `MAX_BYTES` during real streaming | Application/storage | Abort read safely, clean up staging, Fault per policy. |
| WS-Security signature of part tampered | Security layer | Security Fault; never invoke business handler. |
| Disk cache / storage volume full | Message factory/storage | System failure; Fault impossible if transport already failed. |
| Backend saved file but response dropped | Connection/transport | Client state indeterminate; use receipts/idempotency/status query. |

**Do not force every failure into an HTTP 500 SOAP Fault:** TLS, gateway, and MIME parser failures happen before a valid SOAP message exists. Proper classification lets clients decide whether to fix the request, verify the contract, run bounded retries, or escalate to ops.

### 13.2. Typed Fault Detail for Attachment Errors

An enterprise fault schema may publish a global `DocumentFaultDetail` element:

```xml
<docerr:DocumentFaultDetail
    xmlns:docerr="https://example.com/documents/fault/v1">
    <docerr:code>ATTACHMENT_NOT_FOUND</docerr:code>
    <docerr:message>Invalid attachment</docerr:message>
    <docerr:correlationId>req-20261127-aaa</docerr:correlationId>
</docerr:DocumentFaultDetail>
```

This is a **business element for inside a SOAP Fault detail**, not a complete SOAP Envelope/Fault. When used, publish an **XSD/WSDL fault message** defining valid error codes and field constraints, and ensure `SoapFaultMappingExceptionResolver` or another resolver emits schema-valid details.

Never put raw `Content-ID`s, secret filenames, file contents, cache paths, SQL, or stack traces into public Faults. `correlationId` should be server-generated/normalized for log lookup.

### 13.3. Upload Side Effects and Retries

SOAP `UploadDocument` is typically an **HTTP POST with side effects**. If the server writes the file yet the response is lost, a client retry risks creating duplicate records. Design:

- A `documentId`/idempotency key or checksum bound to principal and operation;
- Explicit duplicate rules (return same receipt, reject, or intentional versioning);
- Transactions/staging preventing saved blobs without committed DB metadata;
- A `GetUploadStatus` operation to verify uncertain outcomes;
- Retry caps, backoff, and cleanup;
- A clear way to distinguish a file needing re-upload vs. already persisted with matching checksum.

HTTP `Retry-After` or `retryable=true` in a typed Fault **is not a license for unbounded retries**. Define these behaviors in the contract and test timeouts at multiple points.

## 14. Testing Message Factories and Attachments

A JAXB test inspecting Java objects does not prove the HTTP request emitted **MIME multipart** with the right attachment. Conversely, a MIME test seeing `application/pdf` does not prove the Body passes XSD or the file passed security checks. Multiple test tiers are necessary.

### 14.1. Component Test Matrix

| Level | What it verifies | What it cannot prove |
| --- | --- | --- |
| **XSD/JAXB unit** | `documentId`/`content` or `attachmentCid`, QNames, enums, required fields, binary bindings. | MIME headers, `Content-ID`s, real HTTP/WS-Security. |
| **Message factory unit** | `SaajSoapMessage`/`AxiomSoapMessage` adds attachments and MIME APIs work. | Proxies/TLS, HTTP `Content-Type`, and wire serialization via sender. |
| **`MockWebServiceClient` server** | Endpoint mapping, `MessageContext`, reading attachments, app validation, SOAP Faults. | HTTP framing/boundaries, gateway limits, or certificates. |
| **`MockWebServiceServer` client** | `WebServiceTemplate` builds `MimeMessage` and callback attaches parts/CIDs properly. | Actual HTTP bytes, proxies/compression, transport. |
| **HTTP E2E** | `multipart/related`, root part, XOP/SwA CIDs, MIME boundaries, SOAP versions, status/Faults. | Extreme load risks if tested only with tiny payloads. |
| **Load/security** | Heap/GC/disk quotas/cleanup, WS-Security, TLS/mTLS, file checks, concurrency. | Legacy client compatibility without legacy fixtures. |

### 14.2. Client-Side Test: `MockWebServiceServer` Inspecting Attachments

Example inside a JUnit test with wired `WebServiceTemplate template`, JAXB request, and valid `FileSystemResource`:

```java
import java.io.InputStream;
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.ws.mime.Attachment;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

String cid = "report-001@example.org";
MockWebServiceServer server =
    MockWebServiceServer.createServer(template);

server.expect((uri, message) -> {
    assertInstanceOf(MimeMessage.class, message);
    MimeMessage mime = (MimeMessage) message;
    Attachment filePart = mime.getAttachment(cid);
    assertNotNull(filePart, "Missing attachment CID");
    assertEquals("application/pdf", filePart.getContentType());
    try (InputStream data = filePart.getInputStream()) {
        assertTrue(data.read() >= 0, "Unexpectedly empty attachment");
    }
}).andRespond(withPayload(new StringSource("""
    <doc:UploadDocumentResponse
       xmlns:doc="https://example.com/documents/v1">
      <doc:receiptId>REC-001</doc:receiptId>
    </doc:UploadDocumentResponse>
    """)));

UploadDocumentRequest request = new UploadDocumentRequest();
request.setDocumentId("DOC-2026-001");
request.setAttachmentCid("cid:" + cid);

template.marshalSendAndReceive(
    "https://api.example.com/ws",
    request,
    message -> {
        ((org.springframework.ws.soap.SoapMessage) message)
            .addAttachment(
                cid,
                new FileSystemResource(pdfPath),
                "application/pdf");
    });
server.verify();
```

**This is an illustrative test body**, not a complete class: `pdfPath` is a `Path` to a valid PDF test fixture, `template` has marshaller/JAXB bindings configured, and the request/response pair maps to global XML elements. `MockWebServiceServer` verifies Spring-WS's **logical MIME API** on the message, not raw HTTP `Content-Type` or MIME boundaries. Add tests beyond `assertTrue(data.read() >= 0)` for file type and size policies; that check only proves the stream is non-empty.

### 14.3. Server-Side Test: Building a Request with MIME Parts for `MockWebServiceClient`

`MockWebServiceClient` accepts a `RequestCreator` where you can build the SOAP payload and add an attachment **before the dispatcher runs**:

```java
import org.springframework.core.io.ByteArrayResource;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.mime.MimeMessage;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

client.sendRequest(messageFactory -> {
    WebServiceMessage requestMessage = withPayload(
        new StringSource("""
          <doc:UploadDocumentRequest
              xmlns:doc="https://example.com/documents/v1">
            <doc:documentId>DOC-2026-001</doc:documentId>
            <doc:attachmentCid>cid:test-001@example.org</doc:attachmentCid>
          </doc:UploadDocumentRequest>
          """)).createRequest(messageFactory);

    ((MimeMessage) requestMessage).addAttachment(
        "test-001@example.org",
        new ByteArrayResource(new byte[]{37, 80, 68, 70, 45}),
        "application/pdf");
    return requestMessage;
}).andExpect(noFault());
```

This is also an **illustrative test body**, requiring a Spring test context and mock application storage suited to the fixture. The five bytes `{37, 80, 68, 70, 45}` represent `%PDF-`, **not a complete valid PDF**; if your real service validates PDF structure, supply a valid PDF fixture or mock the storage/validation boundary appropriately. `noFault()` applies only when all test conditions yield success.

Add dedicated negative tests:

- Body references a missing CID → rejected, no file saved.
- Two MIME parts share a duplicate CID → never reads the wrong file.
- Attachment has a disallowed MIME type → rejected.
- `Attachment.getSize() == -1` → byte limits still enforced while reading.
- Empty file, oversized file, truncated stream → safe staging/cleanup.
- Request lacks MIME support while Body carries `cid:...` → never treated as success.
- `@PayloadRoot` and `PayloadValidatingInterceptor` still work after switching the factory to AXIOM.

### 14.4. Do Not Mistake `@PayloadRoot` Tests for Wire-Level Attachment Tests

The two tests above verify the **Spring-WS dispatcher and message API**. They do not necessarily produce a full HTTP `multipart/related` byte stream or exercise proxies, TLS, or network MIME parsers. Verify integration contracts with real HTTP E2E client/receiver tests.

### 14.5. Testing Over Real HTTP

A wire test should safely record:

```text
Request:
  HTTP method: POST
  SOAP version: 1.1 or 1.2
  Content-Type: multipart/related (+ type, boundary, start, start-info)
  Root part: SOAP/XOP XML matching binding
  Binary part: Content-Type, Content-ID, Content-Transfer-Encoding
  SOAP Body: QName + cid reference/XOP include
  Request bytes: total, per MIME part, file checksum

Response:
  HTTP status + Content-Type
  SOAP Envelope version, Body, Fault/Detail if present
  Binary response parts if required by contract
  Business outcome: receiptId, checksum, idempotency

Runtime:
  actual factory, peak heap/GC, disk cache, temp cleanup
  TLS/mTLS, WS-Security validation, gateway limits
```

When capturing traffic for debugging, never persist real customer files or WS-Security Headers into public logs. Use harmless synthetic test fixtures with known IDs, bytes, hashes, and sizes.

## 15. Version and Technology Compatibility Matrix

### 15.1. Changing the Factory Does Not Change the XML Contract

Good design principle: **wire contracts in WSDL/XSD/MIME policies do not depend on Java factory class names**. If the server switches SAAJ → AXIOM while preserving SOAP version and attachment contract, legacy clients **can** continue working. Still, test thoroughly because serializers/providers may differ in MIME boundaries, Content-ID formatting, inline vs. optimized binaries, `SOAPAction`/`Content-Type`, and Faults.

| Server factory/binding | Client | Condition to PASS |
| --- | --- | --- |
| SAAJ SOAP 1.1 + SwA | SAAJ client SOAP 1.1 + SwA | Body CID/attachment, SOAPAction, MIME root/parts match. |
| AXIOM SOAP 1.1 + SwA | **Legacy SAAJ client** | Client reads MIME parts, CIDs, XML responses, and Faults cleanly. |
| SAAJ SOAP 1.1 + MTOM | Java/.NET MTOM client | XOP package, JAXB binary bindings, and WSDL/WS-Security policies align. |
| AXIOM SOAP 1.2 + MTOM | SOAP 1.2 MTOM client | Envelope/action/`Content-Type`, XOP, attachments, and SOAP 1.2 Faults match. |
| SOAP 1.2 server | SOAP 1.1-only client | Not compatible by default; requires matching binding/endpoint. |
| New MTOM server | Old inline-base64-only client | May fail on MIME packages; evaluate fallback/versioning. |
| SwA CID contract server | Client expecting inline `xs:base64Binary` | Incompatible despite both "sending files". |
| Spring-WS 4.x Jakarta server | .NET SOAP 1.1/1.2 client | Java packages don't affect wire XML directly, yet MIME/SOAP policies must be tested. |

### 15.2. Migrating from `javax` to `jakarta`

During a Spring Framework/Spring-WS upgrade to Jakarta, audit:

1. `javax.xml.soap.*` → `jakarta.xml.soap.*` in SAAJ APIs where applicable.
2. `javax.activation.*` → `jakarta.activation.*` for `DataHandler`/`DataSource`.
3. `javax.xml.bind.*` → `jakarta.xml.bind.*` in JAXB/XJC classes.
4. Compatible runtime SAAJ/Activation/JAXB providers and versions.
5. XJC plugins/binding customizations emitting annotations for the right generation.
6. Whether the servlet's `messageFactory` bean and `WebServiceTemplate` factory are actually wired.
7. SOAP 1.1/1.2 and MTOM/SwA interoperability with **un-upgraded** legacy partners.

**Java's `javax.xml.transform.*`, `javax.xml.namespace.QName`, and `javax.xml.datatype.*` remain standard Java XML APIs** on modern JDKs; never blindly rename every `javax` import to `jakarta`.

### 15.3. Migrating from SAAJ to AXIOM

A controlled migration plan:

```mermaid
flowchart TD
    A["Baseline with current SAAJ"] --> B["Lock XSD/WSDL + SOAP/MIME fixtures"]
    B --> C["Add AXIOM dependencies and swap factory"]
    C --> D["Keep payloadCaching=true"]
    D --> E["Enable attachmentCaching and quota-capped cacheDir"]
    E --> F["Run server/client mocks + HTTP E2E"]
    F --> G["Test TLS/WS-Security/MTOM + malformed MIME"]
    G --> H["Load test heap/disk/latency/concurrency"]
    H --> I{"Passes compatibility and ops?"}
    I -->|Yes| J["Canary/rollout with metrics and rollback"]
    I -->|No| K["Keep SAAJ or adjust design"]
```

**Crucially:** never bundle **"SAAJ → AXIOM", "SOAP 1.1 → 1.2", and "SwA → MTOM"** into a single step when separable—otherwise diagnosing broken legacy clients becomes guesswork. Change one axis at a time, lock XML fixtures, and measure separately.

### 15.4. SAAJ or AXIOM: Which Fits Which Case?

| Scenario | Initial recommendation | What to prove |
| --- | --- | --- |
| Small SOAP, few files, stable legacy SAAJ | **Keep SAAJ** if goals are met. | Attachments, MIME, performance, and security all pass. |
| Medium PDFs, low traffic | **SAAJ or AXIOM** per existing stack. | No need to swap factories without a measured bottleneck. |
| Large uploads, high concurrency, heap/GC pain | **Try AXIOM `attachmentCaching`** with resource caps. | Peak heap drops, disk quota/cleanup hold, security/mapping intact. |
| Endpoints using `@PayloadRoot` + `PayloadValidatingInterceptor` | Either works; **AXIOM keeps `payloadCaching=true`**. | Root mapping and validation continue working accurately. |
| Strict single-pass Body streaming needed | Evaluate AXIOM with custom pipeline. | No Body-consuming mappings/interceptors, or valid alternative design. |
| Client mandates MTOM | Either can support with matching JAXB/MTOM provider. | XOP wire format and client interop verified. |
| Massive files, long business transactions | Evaluate async/chunked uploads or object storage links via a new contract. | Throughput, retry/idempotency, quotas, and security resolved. |

**There is no universal rule like "files over 10 MB require AXIOM".** Measure real payloads, concurrent requests, heap, disk, GC, latency, and WS-Security impact.

## 16. Troubleshooting Factory and Attachment Configuration

### 16.1. Common Incident Table

| Symptom | Possible cause | Investigation step |
| --- | --- | --- |
| `NoClassDefFoundError: jakarta/xml/soap/...` | Missing Jakarta SAAJ API/impl or mixed `javax`/Jakarta. | Check dependency generation, runtime classpath, providers. |
| `NoClassDefFoundError: jakarta/activation/DataHandler` | Missing compatible Activation dependency. | Check Jakarta Activation API/provider and JAXB runtime. |
| `NoSuchMethodError` in JAXB/SAAJ | Conflicting JAR versions. | Lock BOM/dependency tree cleanly; never drop old JARs into classpath. |
| `messageFactory` bean ignored | Wrong auto-config/servlet Spring context or bean name. | Inspect runtime factory in `MessageDispatcherServlet` and `WebServiceTemplate`. |
| `@PayloadRoot` breaks after switching to AXIOM | `setPayloadCaching(false)` or an interceptor consumed Body. | Keep `true` or redesign pipeline deliberately; test mapping + validation. |
| `getAttachment(cid)` returns `null` | Wrong CID, raw angle brackets, missing part, or mismatched reference. | Compare QName metadata, `cid:` URI, and actual part `Content-ID`. |
| PDF sent yet JAXB `content` field is null | Client sent SwA instead of MTOM, or wrong JAXB/binding. | Check XSD `base64Binary`, `xmime`, `setMtomEnabled`, wire XOP. |
| Response still inline base64 with MTOM on | Wrong marshaller wired, provider inlined, or small payload. | Inspect JAXB type/`DataHandler`, factory, actual MIME package, runtime options. |
| `415 Unsupported Media Type` with attachments | Wrong MIME top-level `Content-Type` or SOAP binding. | Inspect `multipart/related`, `type`/`start-info`/boundary, SOAP 1.1/1.2. |
| MIME parser reports broken boundary | Hand-built multipart mismatched boundary/body or altered bytes. | Let the factory serialize; inspect proxies and HTTP senders. |
| Downloaded file corrupted | Base64/`Content-Transfer-Encoding`, newline/transcoding, or early-closed stream. | Compare source/received checksums, Content-IDs, bytes, lifecycle. |
| SAAJ heap spikes on large requests | DOM and provider buffering, or app loading files into `byte[]`. | Profile heap, concurrency, file sizes; evaluate AXIOM/batching. |
| AXIOM temp disk grows unboundedly | Cache cleanup/lifecycle gaps, mid-flight failures, missing quotas. | Enforce disk quotas, inspect temp files, test Fault/timeout/cancel behavior. |
| AXIOM fails writing cache dir | Missing dir, ACLs, or full volume. | Verify init checks, process user, disk quota, container mounts. |
| PDF saved yet HTTP response timed out | Server committed storage before sending receipt. | Use idempotency/receipt lookup and correlation IDs; never retry blindly. |
| XSD validation flags `xop:Include` | Validator sees raw XOP package instead of logical Infoset/binding. | Verify MTOM-aware unmarshalling/validation pipeline. |
| SOAP security signature invalid with MTOM | Attachment signing/canonicalization/policy mismatch. | Check signed references and WS-Security attachment profiles. |
| Gateway blocks upload with no endpoint log | `413`/`415`/TLS/auth failed before dispatcher. | Check gateway/HTTP logs, request quotas, and MIME headers. |
| SOAP Fault lacks business detail | Error occurred in transport/parser/security prior to endpoint. | Diagnose earlier layers instead of forcing one Fault resolver. |
| Java and .NET clients receive different files | WSDL/MIME binding interop, CID normalization, inline vs. MTOM. | Send identical fixtures; compare wire bytes/checksums and SOAP versions. |

### 16.2. Quick Investigation Workflow

```mermaid
flowchart TD
    A["Attachment upload/download fails"] --> B{"Did HTTPS/HTTP request reach /ws?"}
    B -->|No| C["Check URL, TLS/mTLS, proxy, auth, 404/413/415"]
    B -->|Yes| D{"Do SOAP version and top-level MIME match contract?"}
    D -->|No| E["Check factory, Content-Type, boundary, XOP/SwA"]
    D -->|Yes| F{"Can factory parse SOAP + attachments?"}
    F -->|No| G["Jakarta/SAAJ/AXIOM deps, MIME parser/cache dir"]
    F -->|Yes| H{"Do @PayloadRoot, validator, WS-Security pass?"}
    H -->|No| I["payloadCaching, QName, XML Signature, interceptors"]
    H -->|Yes| J{"Do Body CID reference/MTOM binding match?"}
    J -->|No| K["getAttachment, xop:Include, Content-ID"]
    J -->|Yes| L{"Are file bytes/type/size/storage valid?"}
    L -->|No| M["Bounded stream, malware scan, quota, disk/temp"]
    L -->|Yes| N["Verify receipt/response/Fault, retries, client compatibility"]
```

Follow the order **transport → SOAP/MIME parsing → mapping/security → attachment binding → business/storage**. Never tweak `@PayloadRoot` or business schemas just to mask a wrong `Content-Type`.

## 17. Benchmarking and Production Monitoring

### 17.1. Do Not Measure File Size Alone

Two systems receiving the same 20 MB PDF consume vastly different resources depending on:

- Concurrent request volume and SOAP Envelope size;
- JAXB `byte[]`/inline base64 vs. `DataHandler`/file streaming;
- SAAJ DOM vs. AXIOM payload/attachment caching;
- Virus scanning, PDF parsing, encryption, and WS-Security signatures;
- HTTP client/proxy buffering and compression;
- Cache/storage disk throughput, RAM, and garbage collection;
- Retrying the same file after timeouts.

A fair benchmark holds **XSD/WSDL, SOAP version, MIME/MTOM contract, file contents, security/validation**, and business logic constant when comparing SAAJ against AXIOM. Never benchmark an AXIOM setup with schema validation turned off and claim it outperforms a fully validating SAAJ server.

### 17.2. Benchmark Matrix

| Case | Payload | What to measure |
| --- | --- | --- |
| No attachment | Small SOAP request/response | Per-factory baseline: overhead without file traffic. |
| Small attachment | A few KiB | MIME overhead, serializer cost, latency. |
| Around AXIOM cache threshold | Below/at/above threshold | When disk cache activates; heap/disk trade-off. |
| Typical attachment | Production size distribution | Throughput, p95/p99, CPU, peak heap, disk I/O. |
| Maximum allowed file | File right at hard limit | Safe accept/reject without exhausting resources. |
| High concurrency | Planned load profile | GC pauses, pool/thread saturation, inode/volume pressure. |
| Full WS-Security | Same file and signing policy | Is attachment protected? XML Signature/encryption overhead. |
| Cancelled/timed-out requests | Mid-cache/storage write | Temp cleanup, staging rollback, and idempotency. |
| Malformed MIME / missing CID | Broken structural fixtures | Error/Fault at the proper layer with zero side effects. |
| Un-upgraded legacy client | Legacy WSDL/XSD & JAXB client | MIME compatibility, SOAP Faults, and business outcomes. |

### 17.3. Recommended Metrics and Logs

Suitable metric examples:

```text
soap_attachment_requests_total{operation, outcome}
soap_attachment_bytes_received_total{operation}
soap_attachment_bytes_sent_total{operation}
soap_attachment_rejected_total{reason}
soap_attachment_processing_seconds{operation, outcome}
soap_attachment_cache_disk_bytes
soap_attachment_cache_failures_total
soap_attachment_content_type_rejections_total
soap_fault_total{public_code}
```

These are **suggested metric names**, not built-in Spring-WS metrics. Never put `documentId`, `Content-ID`, filename, correlation ID, or raw `SOAPAction` into metric labels, as that causes cardinality explosions and leaks sensitive data.

Logs should typically record **operation, public error code, correlation ID, byte count, normalized MIME category, latency, and outcome**. Capture raw MIME/attachments only in dedicated, redacted, strictly authorized test environments—never write customer files into production logs.

### 17.4. Managing Temporary Volumes

On containers/Kubernetes/cloud VMs:

1. Identify the exact temp path used by AXIOM.
2. Grant least-privilege permissions and enforce storage quotas for the workload.
3. Monitor `DiskPressure`, filesystem quotas, inodes, and I/O errors.
4. Plan cleanup even on process kills rather than relying solely on happy-path deletion.
5. Never use long-lived business data stores as unmanaged cache directories.
6. Benchmark I/O performance if temp volumes are encrypted or protected by security agents.
7. Test rolling restarts and cancelled uploads to ensure sensitive temp files aren't left behind indefinitely.

**Optimizing memory can shift pressure onto disk.** Comparing heap before/after without measuring I/O, quotas, and cleanup risks overlooking new operational failure modes when concluding "AXIOM is better".

## 18. Case Study: Moving from SAAJ to AXIOM for Large PDFs

### 18.1. Context

An enterprise integration gateway uses **Spring-WS SOAP 1.1**, XSD/WSDL v1, and `@PayloadRoot` to ingest PDF documents. During peak hours, dozens of concurrent requests arrive, with some PDFs much larger than average. The server uses `SaajSoapMessageFactory` with JAXB requests and SwA attachments.

Measured problem: **high peak heap and GC pauses during uploads**, yet the team cannot change WSDL/XSD or force .NET partners to alter clients.

### 18.2. The Wrong Approach

A developer swaps the factory to AXIOM and writes:

```java
factory.setPayloadCaching(false);
factory.setAttachmentCaching(false);
```

They expect faster streaming, yet `@PayloadRoot` and `PayloadValidatingInterceptor` require reading the Body, and `attachmentCaching=false` never enables disk caching for large files. Endpoint mapping/validation breaks while large files still stress memory.

### 18.3. Controlled Redesign

Experimental solution:

1. **Keep contract v1**: SOAP 1.1, `UploadDocumentRequest`, `attachmentCid`, WSDL `SOAPAction`, typed Faults.
2. **Keep `payloadCaching=true`** to preserve `@PayloadRoot` and validators.
3. **Enable `attachmentCaching=true`**, pick a benchmarked threshold, and configure a quota-limited cache directory.
4. Refactor application services from huge `byte[]` to bounded `InputStream`/staging if loading entire files into heap.
5. Verify **MIME CIDs**, `Content-Type`, checksums, size/part limits, WS-Security, and authorization.
6. Test missing attachments, oversized files, disk-full scenarios, disconnects, and rollback/cleanup.
7. Run un-regenerated legacy Java/.NET clients against WSDL v1.
8. Compare p95 latency, heap, GC, disk I/O, throughput, and error rates.
9. Roll out via canary with a rollback plan to SAAJ if interop or storage issues arise.

**Never assume AXIOM is always faster:** if the app still materializes `byte[]` or most payloads are small, performance may stay flat or even regress on disk I/O. Base decisions on measurements.

### 18.4. When Must You Change the Contract Instead of Just the Factory?

If requirements allow uploads of hundreds of MB or multiple GB—exceeding SOAP/gateway capabilities and demanding async processing—consider a **new contract**:

```text
BeginUpload(documentId, metadata)
    → uploadToken / allowedSize / expiry

UploadBinary(...) or authenticated object-storage channel
    → uploadedBytes / checksum

CompleteUpload(documentId, checksum)
    → receiptId / status

GetUploadStatus(receiptId)
    → PENDING / ACCEPTED / REJECTED
```

This is a **reference design pattern**, not a built-in Spring-WS feature. Moving binary transfers out of SOAP makes sense only when security, authorization, signed URLs, expiry, idempotency, and partners support it. Because it changes the contract, keep endpoint v1 per a migration plan—never silently alter the binary transport.

## 19. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Only AXIOM supports SOAP attachments." | Both SAAJ and AXIOM support `MimeMessage` attachments with compatible runtime dependencies. |
| "Configuring `AxiomSoapMessageFactory` turns on MTOM." | Also requires XSD/JAXB MTOM bindings, marshaller, provider, and compatible consumer. |
| "Changing JAXB to `DataHandler` switches `Content-Type` to `multipart/related`." | Requires MTOM/attachment-aware marshalling plus a compatible SOAP factory and transport. |
| "Turning off `payloadCaching` is a default optimization." | It makes the payload single-read, breaking common mappings and interceptors. |
| "`attachmentCaching=true` and `payloadCaching=false` always go together." | They govern **two separate things**: MIME binary parts vs. XML Body. |
| "SAAJ uses DOM, so it cannot handle MIME files." | SAAJ exposes full attachment APIs; the trade-off is heap/performance management. |
| "AXIOM guarantees low-memory end-to-end streaming." | JAXB, WS-Security, proxies, storage, and logging can still buffer. |
| "Spring-WS 4.x removed AXIOM." | 4.1.x Javadoc includes `AxiomSoapMessageFactory`; verify artifacts/dependencies for your build. |
| "SOAP 1.2 is Spring-WS 4.2." | SOAP version and framework release are completely independent axes. |
| "Server and client must use the same SAAJ/AXIOM factory." | Only wire contracts/bindings must match; implementations can differ. |
| "Having a Content-ID in the Body means the attachment exists." | Always inspect actual MIME parts and match CIDs. |
| "A file with `Content-Type: application/pdf` is a safe PDF." | MIME type is sender-declared; inspect actual bytes and enforce file policies. |
| "`getSize()` always returns the true size." | It can return `-1`; bounded stream reading and HTTP/app caps are mandatory. |
| "Enabling MTOM shrinks every large SOAP XML." | MTOM optimizes binary fields, not giant XML element lists. |
| "Signed SOAP Body means the PDF attachment is signed." | Check WS-Security signature scope and attachment protection profiles. |
| "`MockWebServiceClient` verifies HTTP MIME boundaries." | It tests the Spring-WS dispatcher; HTTP E2E tests are needed for wire bytes. |
| "If it's multipart, every client understands it." | Distinguish SwA, MTOM/XOP, MIME bindings, and SOAP versions. |
| "AXIOM's disk cache is durable document storage." | Temp cache and business storage have separate lifecycles, ACLs, and retention. |
| "On HTTP timeout, retrying upload is always safe." | The server may have persisted the file; use idempotency/status/receipt contracts. |
| "Upgrading `javax` to `jakarta` is just renaming imports." | APIs, runtime providers, generated JAXB classes, SAAJ, and Activation must all align. |

## 20. Checklist for Attachment-Capable Message Factories

### Contracts and Versions

- [ ] **Contract-first** XSD/WSDL clearly specifies binary fields/attachment references and operations.
- [ ] Explicitly chose **SwA, MTOM/XOP, or inline base64** without conflating terms.
- [ ] Confirmed **SOAP 1.1 or SOAP 1.2** and matching MIME/HTTP bindings.
- [ ] WSDL/WS-Security policies and partner clients agree on attachment behavior.
- [ ] Versioning plan and tests cover **un-regenerated legacy clients**.

### Message Factory and JAXB

- [ ] Server `messageFactory` bean is genuinely wired into `MessageDispatcherServlet`, not just declared.
- [ ] Client `WebServiceTemplate` uses the **right factory** and compatible marshaller.
- [ ] SAAJ provider / Jakarta XML SOAP + Activation runtime implementations are present.
- [ ] If using AXIOM, exact Spring-WS/Jakarta artifacts and dependencies are locked.
- [ ] Factory `soapVersion` matches WSDL, Envelope, and HTTP `Content-Type`/action.
- [ ] If using `@PayloadRoot`/`PayloadValidatingInterceptor`, AXIOM **keeps `payloadCaching=true`** or uses a verified alternative pipeline.
- [ ] When using AXIOM attachment caching, `attachmentCaching` is enabled with a benchmarked threshold.
- [ ] `attachmentCacheDir` exists with least-privilege permissions, quotas, monitoring, and cleanup.
- [ ] `Jaxb2Marshaller.setMtomEnabled(true)` is set on the **exact marshaller wired** for MTOM, not an unused bean.
- [ ] Generated classes match the runtime's `javax` or `jakarta` generation; standard JDK XML APIs remain untouched.

### MIME and File Handling

- [ ] HTTP `Content-Type` is `multipart/related` when MIME parts are present, with SwA/MTOM-aligned parameters.
- [ ] Root MIME part and SOAP Envelope match SOAP version; `Content-ID`/boundary/`start` are valid.
- [ ] Every `cid:...` in Body/`xop:Include` maps to a matching attachment with no disallowed duplicate/orphan parts.
- [ ] `Attachment.getContentType()` is checked alongside **actual file content**, never trusting client MIME types blindly.
- [ ] Application caps **actual bytes read**, even when `getSize() == -1`.
- [ ] Streams close and temp files are cleaned up even on exceptions, timeouts, or security errors.
- [ ] Large files are never read wholly into `byte[]` when memory must stay bounded.
- [ ] File paths are never built from `Content-Disposition filename` or unsanitized user data.
- [ ] Business storage, caches, and quarantine enforce distinct retention, ACLs, checksums, and dedup.

### Security, Faults, Compatibility, and Operations

- [ ] HTTPS/TLS/mTLS and certificate trust/hostname verification are tested and never bypassed.
- [ ] WS-Security signatures/encryption cover **attachment data** per policy when required.
- [ ] Principal authentication/authorization is enforced independently of XSD, MIME, and file types.
- [ ] XML parsers and attachment content parsers (PDF/ZIP/XML) are hardened against XXE and zip bombs.
- [ ] Missing parts, duplicate CIDs, oversized files, wrong types, and full storage return safe errors with no unintended side effects.
- [ ] Clients distinguish SOAP Faults from HTTP/proxy failures and avoid blind retries.
- [ ] Both `MockWebServiceClient`/`MockWebServiceServer` tests **and** HTTP MIME wire tests exist.
- [ ] Tests cover SOAP 1.1/1.2, SwA/MTOM, SAAJ/AXIOM, small/large files, and Java/.NET clients where relevant.
- [ ] Benchmarks cover peak heap/GC, disk cache, p95/p99 latency, throughput, and concurrency.
- [ ] Metrics, redacted logs, and rollback plans exist in case a factory upgrade breaks compatibility.

## 21. Self-Check Questions

1. How do the responsibilities of `WebServiceMessageFactory` differ from `Jaxb2Marshaller`?
2. Why can `SaajSoapMessageFactory` send MIME attachments despite relying on DOM?
3. Which XML foundation does `AxiomSoapMessageFactory` use, and what are its potential benefits and trade-offs for large files?
4. How do the three "version" axes—Spring-WS, SOAP, and WSDL/XSD—differ?
5. Why doesn't Spring-WS 4.x/Jakarta automatically imply SOAP 1.2 or MTOM?
6. How do inline `xs:base64Binary`, SwA, and MTOM/XOP differ in Body structure and MIME parts?
7. Should `xop:Include` be declared as an element directly replacing `xs:base64Binary` in a business XSD? Why or why not?
8. What content do AXIOM's `attachmentCaching` and `payloadCaching` affect?
9. What happens if AXIOM sets `payloadCaching=false` while the app still uses `@PayloadRoot` and `PayloadValidatingInterceptor`?
10. When caching large attachments to disk, which properties and operational concerns must you manage?
11. Why is `FileSystemResource` generally preferable to `ByteArrayResource` for large files?
12. Why must `InputStreamSource.getInputStream()` be able to open a fresh stream in certain pipelines?
13. What two distinct approaches do `SoapMessage.addAttachment(...)` and JAXB `@XmlMimeType`/`setMtomEnabled` represent?
14. When the Body contains `cid:report-001@example.org`, why must you still call `getAttachment` and check for duplicate CIDs?
15. What does `Attachment.getSize() == -1` imply for size enforcement?
16. Why is checking `Content-Type: application/pdf` on a MIME part insufficient before saving a file?
17. Can AXIOM disk cache files serve as long-term business document storage?
18. If a SOAP Body is signed, are MIME attachments automatically protected by WS-Security?
19. Why can't `MockWebServiceClient` tests replace wire-level HTTP/MIME tests?
20. When upgrading Spring-WS 3.x → 4.x, which API packages and runtime providers must be audited?
21. Why should swapping SAAJ for AXIOM be tested independently of upgrading SOAP 1.1 → 1.2?
22. If the server persisted a PDF successfully yet the response dropped, what must the client do before retrying?

## 22. Practice Exercise

**Scenario:** An enterprise needs to ingest PDF delivery documents via Spring-WS. Internal Java clients and partner .NET clients use SOAP 1.1; average files are a few MB, with occasional much larger files under concurrent traffic.

### Part A — Choosing the Contract

1. Design XSD/WSDL v1 for `UploadDocument` with `documentId` and either a MIME attachment reference or `xs:base64Binary` following **SwA or MTOM**.
2. Build a comparison table of SwA vs. MTOM/XOP covering wire format, bindings, JAXB, client interoperability, and security.
3. Define `max file bytes`, max MIME part count, allowed file types, checksums, idempotency, and typed Fault codes.
4. Explain why you should **not change SOAP version** simultaneously just to enable attachment caching.

### Part B — SAAJ Baseline

5. Configure a SOAP 1.1 `SaajSoapMessageFactory` bean for servlet `/ws/*`.
6. Configure a client `WebServiceTemplate` + `Jaxb2Marshaller`.
7. If using SwA, wire `addAttachment` callbacks and endpoint `MessageContext`; if using MTOM, wire `xs:base64Binary`/JAXB bindings + `setMtomEnabled(true)`.
8. Test `Content-ID`/MIME parts and returned file checksums; record heap, CPU, throughput, and p95 latency.

### Part C — AXIOM Prototype

9. Swap the server factory bean to `AxiomSoapMessageFactory` while **keeping SOAP 1.1 and WSDL/XSD v1**.
10. Enable `attachmentCaching=true`, configure a quota-managed cache directory, test thresholds, and keep `payloadCaching=true`.
11. Re-run `@PayloadRoot`/XSD validation/WS-Security tests to confirm the new factory preserves the pipeline.
12. Benchmark files below/at/above the threshold, concurrent loads, disk-full failures, and cancelled requests.
13. Temporarily disable `payloadCaching` **in isolated tests only** to observe Body-consuming mappings/interceptors fail; document why that mode is unsuitable here.

### Part D — Negative, Security, and Compatibility

14. Send requests with missing parts, duplicate CIDs, wrong MIME types, oversized files, invalid references, and malformed multiparts.
15. Verify zero side effects when authorization fails, malware appears, or XML Signatures fail.
16. Verify WS-Security attachment protection per policy, TLS/mTLS/certificates, and temp-file cleanup.
17. Exercise the new AXIOM server using **un-regenerated** Java/.NET clients built from **old WSDL v1**.
18. Produce a decision report covering final factory choice, memory/disk before-and-after, performance/security gaps, Fault outcomes, and migration/rollback plans.

**Completion criteria:** attachment requests succeed per SOAP/MIME contract; Body QName/validation works; files are inspected and stored safely; memory/disk stay within quotas; SOAP Faults and HTTP errors are cleanly separated; legacy clients stay compatible; and choosing SAAJ vs. AXIOM is backed by **empirical measurements**, not implementation hype.

## 23. API References

When applying to a real project, cross-check Javadoc for **your exact Spring-WS version**, especially setters, constructors, and Jakarta dependencies:

- [Spring-WS Reference 4.1.x — Web Service Messages / Message Factories](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — SAAJ vs. AXIOM, SOAP versions, payload caching caveats.
- [SoapMessageFactory API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/SoapMessageFactory.html) — factory creating/reading SOAP messages and `soapVersion`.
- [SaajSoapMessageFactory API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/saaj/SaajSoapMessageFactory.html) — SAAJ implementation, SOAP version, constructors/properties.
- [AxiomSoapMessageFactory API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/axiom/AxiomSoapMessageFactory.html) — `payloadCaching`, `attachmentCaching`, cache dir/threshold, and endpoint mapping notes.
- [MimeMessage API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/mime/MimeMessage.html) — adding/finding/iterating MIME attachments and XOP packages.
- [Attachment API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/mime/Attachment.html) — `getContentId`, `getContentType`, `getSize`, `getInputStream`, and closing streams.
- [MessageContextMethodArgumentResolver API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/adapter/method/MessageContextMethodArgumentResolver.html) — receiving `MessageContext` in endpoint methods.
- [Spring Integration WS MTOM support](https://docs.spring.io/spring-integration/reference/ws.html) — interacting with `MimeMessage` and MTOM via integration gateways.
- [MockWebServiceClient API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/MockWebServiceClient.html) — testing server dispatchers and endpoints.
- [MockWebServiceServer API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/client/MockWebServiceServer.html) — testing SOAP clients with a mock server.

These links are **reference material**, not an assertion that every project uses Spring-WS 4.1.x. When upgrading or downgrading, check your exact Javadoc, Spring/SOAP/JAXB/Activation providers, and run integration tests on the target runtime.

## 24. Summary

To **configure attachment-capable message factories by version**, start with the agreed **SOAP/MIME contract**, then select the matching factory and bindings:

- **SAAJ**: supports MIME attachments out of the box and is typically the baseline choice for standard SOAP integrations; watch DOM/heap usage on large payloads.
- **AXIOM**: supports disk-backed attachment caching; worth testing when memory/GC is a measured bottleneck, while managing cache quotas and **keeping `payloadCaching=true`** whenever `@PayloadRoot` or Body-reading interceptors are used.
- **SwA**: application manages MIME attachments and CID references per contract; **MTOM/XOP**: optimizes logical XML binary values via JAXB/MTOM-aware SOAP stacks; inline base64 remains an option with its own costs.
- **SOAP 1.1/1.2**, **Spring-WS `javax`/Jakarta generation**, and **XSD/WSDL version** are **three independent version axes**—never change them all at once without interoperability tests.

**Remember:** a message factory alone cannot guarantee binary streaming, MTOM, file safety, or partner interoperability. A resilient **contract-first Spring Web Services** service coordinates the factory, JAXB/OXM, MIME/XOP serialization, SOAP endpoints, XML security/WS-Security/certificates, SOAP Faults, storage quotas, retry/idempotency, and **real HTTP testing with legacy clients**. Pick the simplest approach meeting your contract and measured load, and optimize only after identifying the real bottleneck.
