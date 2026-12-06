# Choosing Axiom and Streaming Based on Version Support

**Spring Web Services (Spring-WS)** helps build **contract-first** SOAP services: designing XSD/WSDL, JAXB mapping, building `@Endpoint` and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, and interoperability testing. When SOAP Body payloads grow large or messages include attachments, a key architectural decision is **whether to keep the default SAAJ message factory or switch to Axiom to leverage streaming XML processing**.

Do not decide based merely on the slogan "streaming is faster and saves RAM." You must simultaneously answer:

1. **Do the current versions of Spring-WS, Spring Boot, Java/Jakarta, and Apache Axiom support the intended APIs?**
2. **Does the application read the payload multiple times?** Endpoint mapping, schema validation, tracing, SOAP logging, and security interceptors may all need to read before or after the handler.
3. **Where is streaming targeted?** Reading requests, generating responses, handling attachments, or the entire HTTP transport stream? Each stage has its own buffering behavior.
4. **Do performance measurements and contract/security tests prove a net benefit under realistic workloads?**

This lesson belongs to the **Processing Architecture** chapter and uses a `CreateOrderRequest` order-creation example in namespace `urn:example:orders:v1`. APIs and configurations are illustrated according to **Spring-WS versions that support them**; always verify against the Javadoc and dependencies of the exact version being deployed rather than applying them mechanically across all versions.

## 1. Position of the Message Factory in the Spring-WS Architecture

SOAP is not handed straight into a Java method. Before `@Endpoint` runs, the system must create and read a `WebServiceMessage` from HTTP bytes and process protocol layers.

~~~mermaid
flowchart TD
    A["HTTP(S) POST + SOAP bytes"] --> B["MessageDispatcherServlet / Transport"]
    B --> C["WebServiceMessageFactory"]
    C --> D["SoapMessage / Envelope + Header + Body"]
    D --> E["MessageDispatcher"]
    E --> F["EndpointMapping / EndpointInterceptor"]
    F --> G["EndpointAdapter, JAXB or XML Source"]
    G --> H["@Endpoint + Business Service"]
    H --> I["SOAP Response or SOAP Fault"]
    I --> J["Factory / serializer / HTTP(S) response"]
~~~

`WebServiceMessageFactory` creates empty messages when a response is needed and reads messages from an `InputStream` for incoming requests. For SOAP, two major implementations to evaluate are:

- `org.springframework.ws.soap.saaj.SaajSoapMessageFactory`: based on **SAAJ** (SOAP with Attachments API for Java), processes messages using an XML tree model and typically holds substantial content in memory.
- `org.springframework.ws.soap.axiom.AxiomSoapMessageFactory`: based on **Apache AXIOM** (AXis Object Model), built on **StAX/pull parsing**, capable of deferring tree construction and supporting stream-oriented reads/writes.

The difference lies in **message representation and lifecycle**; partner XSDs/WSDLs do not automatically change when switching factories. However, software may rely on DOM's multi-read behavior, so changing the factory is an architectural change requiring testing.

### 1.1. Which Layer Handles Which Task?

| Component | Function | Impact on Streaming |
| --- | --- | --- |
| `MessageDispatcherServlet`, transport | Receives HTTP(S), creates message context, passes request to dispatcher. | HTTP requests may be buffered by proxies, servlet container, or senders. |
| `WebServiceMessageFactory` | Chooses how SOAP messages are represented/parsed. | SAAJ and Axiom differ in memory footprint, caching, and serializers. |
| `EndpointMapping` | Selects endpoint by payload QName, SOAPAction, or other criteria. | Reading the Body's first QName can consume the stream when uncached. |
| `EndpointInterceptor` | Validation, logging, tracing, WS-Security, payload transformation. | May read/transform XML before or after the endpoint. |
| `EndpointAdapter`, `Jaxb2Marshaller` | Converts payload XML to Java and back. | Can marshal/unmarshal over streams, yet Java objects still consume memory. |
| `@Endpoint` and business service | Executes logic, accesses DB, constructs response. | May allocate huge data lists in memory regardless of transport streaming. |
| HTTP message sender, server container | Sends/receives HTTP bytes, TLS, and MIME. | Buffering, compression, and chunking affect real memory and latency. |

**Separate the two layers:** using StAX to parse the payload does not mean the entire SOAP Envelope, JAXB objects, XML signatures, attachments, and HTTP request are processed completely *zero-copy*.

## 2. How Do SAAJ and Axiom Differ?

### 2.1. SAAJ: Simple Choice When Messages Need Inspection and Modification

SAAJ operates on a SOAP/XML tree model; once the message is constructed in memory, multiple operations accessing Headers, Body, Faults, or nodes are more convenient for logging and interceptors.

~~~text
HTTP InputStream
  → SAAJ SOAPMessage / XML tree
  → EndpointMapping, Interceptor, JAXB/DOM
  → Response SOAP tree
  → HTTP OutputStream
~~~

Common strengths:

- Compatible with pipelines that inspect the SOAP Body and Headers multiple times.
- Easy to start with basic Spring-WS configuration and XML-tree-based tools.
- Suitable for small/medium payloads where memory and latency meet requirements.

Trade-off: many XML nodes and objects may coexist concurrently; large payloads, high request concurrency, or attachments can create heap/GC pressure. However, **there is no fixed rule** proving SAAJ is always slower than Axiom across all environments; measure on your actual version and workload.

### 2.2. Axiom: StAX and On-Demand Tree Building

Apache Axiom uses an XML object model capable of pull-parsing via StAX. In Spring-WS, `AxiomSoapMessageFactory` provides a `SoapMessage` that can reduce the overhead of building/holding the entire payload when configured and used appropriately.

~~~text
HTTP InputStream
  → AxiomSoapMessage / StAX
  → [cache payload?] → endpoint/interceptors
  → [stream response?] → HTTP OutputStream
~~~

Two properties must be kept distinct:

- **Streaming on request reads**: affected by `payloadCaching` and how many times the payload is accessed.
- **Streaming on response writes**: can leverage `StreamingWebServiceMessage`/`StreamingPayload` capabilities in response flows supported by Spring-WS adapters, though not every handler type or every transport layer necessarily streams.

Axiom **does not replace** JAXB, XSD validation, SOAP Faults, or WS-Security. The same schema with `<ord:CreateOrderRequest>...` can pass through SAAJ or Axiom; the final XML data must still match the QName and SOAP binding.

### 2.3. Preliminary Selection Table

| Criterion | SAAJ | Axiom, `payloadCaching=true` | Axiom, `payloadCaching=false` |
| --- | --- | --- | --- |
| XML model | Primarily DOM/SAAJ tree. | AXIOM/StAX with payload caching. | Reads body directly from stream, once. |
| Can read Body multiple times? | Generally suitable. | Can access cached payload. | **Must not assume** a second read is possible. |
| `@PayloadRoot` / Body-reading mapping | Normally suitable. | Normally suitable; test on target stack. | **Incompatible** per Axiom factory Javadoc. |
| `PayloadValidatingInterceptor` | Can be used. | Can be used per configuration and tests. | **Incompatible** if payload must be read before handler. |
| `PayloadLoggingInterceptor` | Can be used. | Can be used per configuration and tests. | **Incompatible** if it consumes payload. |
| SOAPAction-based routing | Can be used. | Can be used. | Recommended Body-free mapping approach in Javadoc. |
| Memory benefit | Predictable at moderate loads; may use more heap. | Can reduce some overhead depending on workload. | Can lower peak heap/read latency, with strict constraints. |
| Operational complexity | Usually lower. | Requires extra dependencies/config/benchmarks. | Requires auditing full pipeline to prevent re-reading stream. |

**Preliminary conclusion:** if your project uses `@PayloadRoot` alongside payload logging and validation like many contract-first Spring-WS apps, **do not turn on `payloadCaching=false` simply because the option exists**. Either pick a different mapping/processing approach or keep caching; benefits only matter when verified by tests.

## 3. Checking Support by Exact Version

Because SOAP factory classes, dependencies, and streaming behavior can change across releases, never pick Axiom based solely on its name.

### 3.1. Documented Milestones and Confirmed Facts

| Documentation Scope | Verifiable Information | Application Notes |
| --- | --- | --- |
| **Spring-WS 4.1.4** | Javadoc includes `AxiomSoapMessageFactory` and setters `setPayloadCaching`, `setAttachmentCaching`, `setAttachmentCacheDir`, `setAttachmentCacheThreshold`, `setSoapVersion`. | Read **4.1.4** APIs; especially note the "payload only once" warning. |
| **Spring-WS 5.0.0-M1** | Javadoc still documents package `org.springframework.ws.soap.axiom` with `AxiomSoapMessageFactory`; reference docs describe streaming. | **Milestone** release, not representative of every future patch/branch. |
| **Apps on 4.x/5.x or other branches** | Must inspect actual artifacts, version-matched Javadoc, Spring Boot BOM, Java/Jakarta, and Axiom runtime. | Never treat a class existing in another version as proof your current configuration works. |

Official API sources for verification:

- [Spring-WS 4.1.x — AxiomSoapMessageFactory Javadoc](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/axiom/AxiomSoapMessageFactory.html).
- [Spring-WS 4.1.4 — Reference, message factories](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/).
- [Spring-WS 5.0.0-M1 — Axiom package Javadoc](https://docs.spring.io/spring-ws/docs/5.0.0-M1/api/org/springframework/ws/soap/axiom/package-summary.html).

These links confirm **capabilities published at specific milestones**, not a substitute for checking artifacts and release notes for your project's version. For instance, do not infer that because `AxiomSoapMessageFactory` exists in 5.0.0-M1, every 5.x release shares the exact same constructors, dependencies, or behavior.

### 3.2. Verification Checklist Before Enabling Axiom

1. **Pin exact versions** of `spring-ws-core`, Spring Framework, Spring Boot, and Java runtime via your project's dependency tree/lockfile.
2. Open the **version-matched Javadoc** to verify `org.springframework.ws.soap.axiom.AxiomSoapMessageFactory`, its setters, interfaces, and limitation warnings.
3. Verify Apache Axiom and JAXB/Jakarta XML Binding dependencies resolve to compatible versions; avoid mixing Axiom/Activation versions across transitive dependencies.
4. Confirm whether **SOAP 1.1 or 1.2** is used from the WSDL binding, not solely from factory code.
5. Test integration between the factory and **server side**, **client side**, interceptors, security, attachments, and serializers.
6. Run functional/contract tests with small, medium, and large messages, SOAP Faults, and concurrency; only then benchmark memory and latency.

If the Axiom class **does not exist** in the deployed artifact, or the organization's officially supported version lacks compatible dependencies, choose `SaajSoapMessageFactory` or another verified compatible streaming design. Never copy classes from another JAR into runtime to "patch in support."

### 3.3. Distinguishing API Support from Operational Support

A clean compile only proves imports/methods exist. Production "support" also requires:

- The message factory initializes under the active JDK.
- SOAP Envelopes, QNames, and SOAPAction are compatible with WSDL/clients.
- Interceptors, JAXB unmarshalling, validation, SOAP Faults, and WS-Security work accurately.
- No unexpected spikes in heap, off-heap memory, GC, or disk usage under heavy load.
- Request size limits and safe attachment management are in place.

**Do not treat "Axiom supports streaming" as a claim that every Spring-WS feature streams simultaneously.**

## 4. Configuring the Factory: Start with the Safe Mode to Compare

The following Java configuration example applies only when your Spring-WS version provides `AxiomSoapMessageFactory` and compatible Apache Axiom dependencies are on the runtime classpath.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.axiom.AxiomSoapMessageFactory;

@Configuration
public class SoapMessageConfig {

    @Bean(name = "messageFactory")
    public AxiomSoapMessageFactory soapMessageFactory() {
        AxiomSoapMessageFactory factory =
                new AxiomSoapMessageFactory();

        factory.setSoapVersion(SoapVersion.SOAP_11);

        // Default true: preserves ability to re-access payload.
        factory.setPayloadCaching(true);
        return factory;
    }
}
~~~

This code illustrates **a single bean** named `messageFactory`; do not register two beans with the same name simultaneously. Depending on Spring Boot/Spring-WS setup, auto-configuration may already create a message factory; when switching backends, understand how the bean is selected instead of adding a bean without knowing whether the dispatcher or client actually uses it.

**Scope note:** registering `messageFactory` in the server's `ApplicationContext` can affect the message factory `MessageDispatcherServlet` looks up. A client `WebServiceTemplate` may use its own instance/factory; to ensure the client actually uses Axiom, check or configure `WebServiceTemplate#setMessageFactory(...)` with the corresponding bean. Do not assume both server and client use Axiom just from seeing one `@Bean`.

### 4.1. SAAJ Control Baseline

Simple baseline comparison (choose **instead of** the Axiom bean, never simultaneously under the name `messageFactory`):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Bean(name = "messageFactory")
public SaajSoapMessageFactory soapMessageFactory() {
    SaajSoapMessageFactory factory =
            new SaajSoapMessageFactory();
    factory.setSoapVersion(SoapVersion.SOAP_11);
    return factory;
}
~~~

With the same `orders.xsd` and WSDL, both factories must create/read SOAP messages consistently. Test successful requests, responses, SOAP Faults, SOAP Headers, and SOAP 1.1/1.2 if partners use multiple bindings.

### 4.2. Enable `payloadCaching=false` Deliberately, Never by Default

Consider the configuration below **only after auditing every component that reads the payload in the pipeline**:

~~~java
AxiomSoapMessageFactory factory =
        new AxiomSoapMessageFactory();
factory.setPayloadCaching(false);
~~~

Per the 4.1.x Javadoc, `payloadCaching=true` is the default; when switched to `false`, the SOAP Body is read directly from the stream and **can only be read once**. Components such as the following are **incompatible with this mode when they need to read the Body before the handler**:

- `PayloadRootAnnotationMethodEndpointMapping`: parses the payload QName to decide which endpoint to invoke.
- `PayloadValidatingInterceptor`: reads the payload to validate against XSD.
- `PayloadLoggingInterceptor`: reads the payload to log its contents.
- Custom transforms/interceptors accessing `getPayloadSource()` or `getPayloadResult()` in a way that consumes or mutates the stream.

This is not merely a matter of "logs will be missing." If mapping consumes the stream before the JAXB adapter unmarshals, the endpoint may receive an empty payload, hit parser errors, or behave incorrectly even though the initial HTTP request was completely valid.

The Javadoc suggests **SOAPAction-based mapping** to avoid reading the Body when selecting an endpoint, such as `SoapActionAnnotationMethodEndpointMapping`. That does not mean every other component automatically becomes compatible; you must still ensure nothing consumes the stream before the handler actually reads it.

### 4.3. Routing via `@SoapAction`

If the WSDL 1.1 contract defines:

~~~xml
<soap:operation soapAction="urn:example:orders:v1/CreateOrder"/>
~~~

you can consider a handler using the SOAPAction annotation (this snippet **focuses on mapping**, assuming request/response types and the JAXB adapter are already configured):

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@Endpoint
public class OrderEndpoint {

    @SoapAction("urn:example:orders:v1/CreateOrder")
    @ResponsePayload
    public CreateOrderResponse create(
            @RequestPayload CreateOrderRequest request) {
        // Process and return response.
        return new CreateOrderResponse();
    }
}
~~~

**Do not use this snippet as a complete production configuration.** JAXB class names depend on the XSD and may require `JAXBElement`; verify that `SoapActionAnnotationMethodEndpointMapping` is registered/prioritized properly in your project version and that no other endpoint mapping consumes the Body beforehand. For SOAP 1.2, actions typically travel via the `application/soap+xml` media type and different bindings; never treat a SOAP 1.1 example as guaranteeing SOAP 1.2 compatibility.

SOAPAction routing carries an extra risk: the header/action may be missing, empty, or inconsistent between client and WSDL. Always verify the action against the **actual contract** and test thoroughly before trading away QName-based mapping.

## 5. Single-Read Stream Access: What Causes Failures?

A common path in contract-first systems looks like this:

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP request
    participant F as Axiom factory
    participant M as PayloadRoot mapping
    participant V as XSD/Logging interceptor
    participant J as JAXB adapter
    HTTP->>F: SOAP byte stream
    F->>M: getPayloadSource()
    Note over M: Reads QName from Body
    M->>V: continues dispatch
    V->>J: validation/logging may read Body
    Note over J: Unmarshal needs to read payload
    J-->>HTTP: Fails because stream was already consumed
~~~

This diagram illustrates the **risk** when `payloadCaching=false`, not a mandatory order for all interceptors. Once the XML parser pulls through the StAX events of the request, downstream components cannot assume they can rewind to the start without caching or a message copy.

### 5.1. Operations to Audit in Code

| Operation | Risk of Consuming/Copying Payload? | Verdict Under Non-Caching |
| --- | --- | --- |
| `message.getPayloadSource()` then transform/parse | Yes; depends on how Source is processed. | Must prove there is only **one consumer** in the flow. |
| Logging full SOAP Body XML | Usually yes. | Incompatible if handler must still unmarshal after logging. |
| Validating Body against XSD in interceptor | Yes. | Incompatible with non-caching if unmarshalling is also needed. |
| Selecting endpoint by QName in Body | May read start of stream. | Javadoc warns against `PayloadRootAnnotationMethodEndpointMapping`. |
| Selecting endpoint by HTTP SOAPAction header | Does not need to read Body to pick handler. | Potentially viable, but all remaining steps must be checked. |
| JAXB unmarshalling of Body at endpoint | Yes; typically the primary consumption. | Must ensure stream is intact and adapter is compatible. |
| WS-Security XML signature verification | May require full message/multi-node access. | Does not work with non-caching by default; test per policy. |

### 5.2. Do Not "Fix" It by Accidentally Buffering All XML

Some workarounds read the entire stream into a `String` or `byte[]` so interceptors can re-read it. That may make the pipeline run, yet **defeats most of the memory-saving goal**. It can even create multiple simultaneous copies: raw bytes + Java String + DOM + JAXB objects + log buffer.

If security, validation, and logging genuinely require multiple reads, consider:

- Keeping `payloadCaching=true` and evaluating Axiom's other benefits.
- Using SAAJ if overall simplicity is better and benchmarks pass requirements.
- Switching observability to **metadata** logging: correlation ID, SOAPAction, QName, size, latency, faultcode (without logging the full Body).
- Splitting out a dedicated processing path for huge messages if the contract permits and endpoint mapping avoids reading the Body.
- Moving bulk data to attachments/MTOM or a suitable protocol where appropriate, rather than forcing everything into one massive XML string.

**Never disable XSD validation or WS-Security just to boost throughput** if they are safety/contract requirements. When two goals conflict, prioritize correctness and choose an appropriate architectural design.

## 6. Response Streaming: Available, Yet Not Every Response Is Zero-Buffer

`AxiomSoapMessage` implements `StreamingWebServiceMessage`, and Spring-WS provides the `StreamingPayload` concept to write payloads directly to output when the response is written. Reference documentation notes response streaming can be used with handlers returning JAXB-supported objects.

Conceptual path example:

~~~text
Endpoint returns Java/JAXB response
   → EndpointAdapter/Marshaller
   → StreamingPayload (when supported by adapter and message)
   → AxiomSoapMessage.writeTo(OutputStream)
   → HTTP response stream
~~~

Value of this approach: under suitable conditions, there is no need to build the entire response Body DOM before writing bytes to the socket.

However, inspect every stage that could still materialize the payload:

1. **Java response objects**: if the endpoint builds a `List<OrderItem>` of 500,000 items, that list already lives on the heap before marshalling; message streaming cannot make it disappear.
2. **Marshaller and adapter**: requires a return-value handler/JAXB representation supported by your Spring-WS version; not every `Source` or custom return type streams automatically.
3. **SOAP Header and WS-Security**: signing the whole Body, canonicalization, encryption, or transforms may require buffering content in memory.
4. **HTTP stack**: servlet containers, proxies, or gateways may buffer responses, compress, or alter transfer encoding; Axiom streaming at the XML layer does not prove the client receives bytes immediately.
5. **Error handling**: once part of the body has been written to output, you cannot always replace the response with a clean SOAP Fault if an error happens late.

Benchmarks should therefore examine **peak heap, time to first response byte, overall latency, error rate, and rollback behavior on marshal failure**, rather than looking only at `writeTo` speed in a unit test.

### 6.1. Streaming Does Not Change SOAP Fault Rules

A SOAP 1.1 Fault sits inside `soap:Body` and includes elements like `faultcode`, `faultstring`, and `detail`; SOAP 1.2 has its own Fault structure. Streaming the response does not allow emitting malformed XML or half an Envelope and changing course midway.

If the endpoint can throw errors while fetching large datasets, detect/validate predictable errors **before beginning to write the response** whenever the architecture permits. Do not assume every exception during streaming can be turned into a valid Fault by an exception resolver after the HTTP response is already committed.

## 7. Attachments and MTOM: A Different Streaming Problem from SOAP Body

Many enterprise systems transfer PDF documents, invoice images, or binary data over SOAP. Embedding base64 directly inside `soap:Body` inflates data size and forces parsers to process huge XML strings. **MTOM/XOP** lets binary data travel as MIME parts when both the contract and endpoints support it.

### 7.1. Axiom Has Disk-Based Attachment Caching

In supported versions such as Spring-WS 4.1.x, `AxiomSoapMessageFactory` provides:

- `setAttachmentCaching(boolean)`: enables storing large attachments on disk per configuration; the Javadoc documents the default as `false`.
- `setAttachmentCacheThreshold(int)`: byte-size threshold for the attachment cache mechanism.
- `setAttachmentCacheDir(File)`: directory for cache storage, defaulting per implementation/config (typically under temp directory).

**Illustrative configuration** example, to be selected only when the environment has adequate disk space, permissions, and a tested cleanup lifecycle:

~~~java
import java.io.File;
import org.springframework.ws.soap.axiom.AxiomSoapMessageFactory;

AxiomSoapMessageFactory factory =
        new AxiomSoapMessageFactory();

factory.setPayloadCaching(true); // Do not change request stream behavior.
factory.setAttachmentCaching(true);
factory.setAttachmentCacheThreshold(1024 * 1024);
factory.setAttachmentCacheDir(
        new File("/var/app/soap-attachment-cache")
);
~~~

**Operational prerequisites:** the directory must exist, be writable by the process account, and have quota, cleanup, and encryption/access controls if storing sensitive data. The `/var/app/...` path is merely a Linux example; Windows/containers/managed hosting require environment-specific paths. Never treat `setAttachmentCaching(true)` as an automatic guarantee that resolves all memory limits or delivers "end-to-end streaming."

### 7.2. MTOM, Attachment Caching, and Payload Caching Are Three Distinct Concepts

| Concept | What Does It Optimize? | What Does It Not Solve? |
| --- | --- | --- |
| `payloadCaching=false` | How Axiom reads **SOAP Body XML**. | Does not configure attachments, security, or request size limits. |
| `attachmentCaching=true` | How **MIME attachments** are stored, potentially spilling large data to disk. | Does not make every node in the SOAP Body readable multiple times. |
| MTOM/XOP | Encoding/transporting **binary data** alongside SOAP per contract. | Does not guarantee both client/server support it, nor replace XSD/WSDL/security policy. |

When benchmarking attachments, simultaneously measure heap, disk space, I/O, cleanup, and latency. If a gateway caps `Content-Length` or total MIME body size, attachments will still be rejected even though Java code uses Axiom.

## 8. Compatibility with Validation, SOAP Header, and WS-Security

In contract-first projects, XSD checks and message security are not optional extras. Particularly in enterprise integrations, the server may require:

- Validating `CreateOrderRequest` against the XSD, including `xs:sequence`, `enumeration`, and value ranges.
- Reading custom SOAP Headers for correlation IDs or WS-Addressing.
- Verifying `wsse:Security`, timestamps, tokens, XML Signature/Encryption, and certificates.
- Recording audit metadata, mapping exceptions to SOAP Faults, preventing replay, or enforcing resource limits.

These operations may need to access part or all of the SOAP content multiple times. **Never assume they are automatically compatible with non-caching Axiom.** With digital signatures, canonicalization, reference resolution, or policy evaluation may require a DOM/buffered representation; verify via end-to-end tests on your actual WS-Security stack.

### 8.1. Feature Combinations and Initial Choices

| Feature in Use | Streaming Risk Point | Recommended Starting Choice |
| --- | --- | --- |
| `@PayloadRoot` Body-based routing | Mapping reads payload before adapter. | SAAJ or Axiom with `payloadCaching=true`. |
| `PayloadValidatingInterceptor` | Reads Body before JAXB unmarshalling. | Keep caching; do not drop validation arbitrarily. |
| `PayloadLoggingInterceptor` | Reads Body to log XML. | Keep caching or switch to suitable metadata logging. |
| SOAPAction routing without reading Body | Can enable single-read stream use. | Consider Axiom `false` once all other steps are verified compatible. |
| WS-Security signing/encryption | May materialize Body and require node traversal. | Test with caching mode and real policies. |
| Large response payloads | JAXB objects and HTTP/proxies may still buffer. | Measure Axiom response streaming on real handlers. |
| Large attachments/MIME | Heap and disk limits. | Axiom attachment caching/MTOM if contract matches. |
| SOAP Fault/response mutation | Response may already be committed. | Test errors before/during serialization; avoid corrupting Envelope. |

An interceptor that logs `getPayloadSource()` "for easier debugging" in development might let non-caching work in environments with logging disabled yet fail in production when tracing/security are turned on. Always test with **each environment's actual interceptor configuration**, not only factory unit tests.

### 8.2. Protecting the XML Parser and External Data Sources

A SOAP parser processing untrusted network input must protect against XXE/DTDs, external entity resolution, and entity expansion using the real capabilities of the parser/stack. Some Axiom versions expose setters like `setSupportingExternalEntities` and `setReplacingEntityReferences`, yet the mere existence of property names **does not guarantee every XML parser path is safe**.

Illustrative example conveying policy intent:

~~~java
factory.setSupportingExternalEntities(false);
~~~

Check the version-specific Javadoc and test with malicious XML in authorized environments. For systems with legitimate XSD imports, use a controlled schema resolver instead of allowing arbitrary external entity lookups.

Never substitute `payloadCaching=false` for input security controls. Even when data is read via a stream, an oversized request can still exhaust CPU, I/O, memory, execution time, or fill the attachment cache disk.

## 9. Message Size Limits: Version-Specific Security Lessons

One issue that requires special verification on Spring-WS versions deployed in late 2026 is **CVE-2026-59349 — Spring Web Services Memory Consumption via Oversized Incoming Messages**, published on **November 19, 2026**.

According to the [official Spring advisory](https://spring.io/security/cve-2026-59349/), `SaajSoapMessageFactory`, `AxiomSoapMessageFactory`, and `DomPoxMessageFactory` in certain versions can accept oversized HTTP messages without a default limit in the factory itself, causing memory consumption proportional to incoming data. The advisory highlights the risk when servers receive HTTP requests from untrusted sources **without an upstream request-body limit**.

| Range in Advisory | Stated Status |
| --- | --- |
| Spring-WS `5.0.0–5.0.3` | Among affected versions. |
| Spring-WS `4.1.0–4.1.4` | Among affected versions. |
| Spring-WS `4.0.0–4.0.19` | Among affected versions. |
| Spring-WS `3.1.9` and earlier | Among affected versions per advisory. |
| Listed fixed versions | `5.0.4` (OSS), `5.0.3.1` (Enterprise), `4.1.5` (Enterprise), `4.0.20` (Enterprise), `3.1.10` (Enterprise). |

This table summarizes the **advisory as of the time of writing**, without claiming all patched versions are available via every distribution channel at the time you read this. Verify actual releases, commercial support, and patches applicable to your environment.

Patched versions per the advisory enforce a factory default limit of **10 MB** and an adjustable `maxMessageSize` property. **Do not copy `setMaxMessageSize(...)` into code running an older version** if the Javadoc/class lacks this method; confirm you are on a patched version first. When an application legitimately needs to process messages larger than the default limit, raising it must be paired with capacity planning and testing.

If you cannot upgrade immediately:

1. Enforce a **request-body size limit** on the reverse proxy, API gateway, or ingress layer in front of Spring-WS.
2. Enforce limits across multiple layers: server container, request timeouts, connection limits, MIME attachment limits, queue/backpressure.
3. Apply authentication/authorization and concurrency caps commensurate with service risk.
4. Monitor heap, GC, disk I/O, rejected oversized requests, and sanitized audit logs.
5. Schedule the patch upgrade and re-test XSD/JAXB, SOAP Faults, and WS-Security upon upgrading.

**Key message:** Axiom streaming is a performance option, **not a DoS shield**. Out-of-bounds requests must still be rejected at a trusted boundary; whether buffering occurs or not never replaces size limits.

## 10. Measure Performance Properly Before Deciding

Do not pick Axiom simply because `payloadCaching=false` looks faster in a tiny microbenchmark. Results must represent your actual system load.

### 10.1. Four Configurations / Test Modes to Compare

| Test Configuration | Conditions | Testing Goal |
| --- | --- | --- |
| A: SAAJ with existing pipeline | Keep `@PayloadRoot`, validation, logging/security. | Functionally correct baseline. |
| B: Axiom, `payloadCaching=true` | Same pipeline and contract as A. | Performance/memory difference without dropping Body-reading steps. |
| C: Axiom, `payloadCaching=false` | Only when routing/handlers/interceptors are compatible, e.g. SOAPAction mapping. | Request streaming gains and correctness after single read. |
| D: Axiom with attachment caching or MTOM | Only when contract uses MIME attachments/MTOM. | Heap, disk, latency, and cleanup with binary data. |

Do not treat A/B/C as "identical conditions" if C requires disabling validation/security or altering contract semantics. For fair benchmarks, **security and functional guarantees must match**, or explicitly document trade-offs rather than declaring C "faster."

### 10.2. Data and Metrics to Collect

Build a representative test suite: small requests (a few KB), medium (hundreds of KB), large (several MB), payloads with long lists, XSD-invalid requests, SOAP Faults, and attachments up to allowed limits.

At each load tier, measure:

- **Throughput**: contract-compliant SOAP requests/second.
- **Latency**: p50, p95, p99, and time to first response byte (if measurable).
- **Peak heap** and object allocation: using GC logs/profilers, track allocation rate and GC pause count/duration.
- **RSS/off-heap and temp disk**: especially when SOAP attachments spill off-heap.
- **Correctness**: are response XML/namespaces, SOAP Faults, XSD validation, and WS-Security still intact?
- **Stability under concurrency**: concurrent request counts, queue length, timeouts, retries, backpressure, and error rates.

Keep JDK version, container limits, TLS, HTTP keep-alive, parsers, JVM flags, and request sizes constant across runs. Conclusions hold only when load patterns are representative and repeatable, not from a single run.

### 10.3. Analyze Results Before Optimizing

| Observation | Sound Interpretation |
| --- | --- |
| Axiom true uses less heap than SAAJ, functionally correct | Can consider adopting Axiom without changing routing/validation. |
| Axiom false is fast yet drops validation or misroutes | Result is **unacceptable** despite high throughput. |
| CPU/GC unchanged yet temp disk spikes sharply | Shifted cost to I/O; must account for disk quotas and operations. |
| Response streams yet p99 increases | May stem from marshalling, HTTP buffering, backpressure, network, or security; profile further. |
| One huge SOAP message triggers OOM even with Axiom | Inspect size limits, JAXB materialization, security transforms, and attachment buffering. |
| Full XML logging degrades performance | Consider replacing with metrics + sanitized metadata depending on audit rules. |

## 11. Decision Workflow for Projects

~~~mermaid
flowchart TD
    A["Need to optimize SOAP memory/latency?"] --> B{"Version supports Axiom + valid dependencies?"}
    B -- "No or unverified" --> S["SAAJ / supported upgrade"]
    B -- "Yes" --> C{"Pipeline reads Body multiple times?"}
    C -- "Yes" --> D["Try Axiom payloadCaching=true"]
    C -- "No" --> E["Try Axiom payloadCaching=false"]
    D --> F["Test XSD / WS-Security / Fault / heavy load"]
    E --> F
    F --> G{"Meets correctness, security, performance?"}
    G -- "No" --> S
    G -- "Yes" --> H["Adopt config, set limits, monitor production"]
~~~

**Step 1 — Lock down contract and runtime.** Confirm SOAP 1.1/1.2, WSDL/XSD, JAXB version, Spring-WS artifact, Axiom runtime, and JVM. Until they match, do not swap the message factory.

**Step 2 — Inventory every consumer of the payload.** Check endpoint mapping, validation interceptors, logging/tracing, `Wss4jSecurityInterceptor`, and custom handlers. Pay special attention to **the same request being parsed multiple times**.

**Step 3 — Start with the low-risk configuration.** Compare SAAJ against Axiom `payloadCaching=true`. If the pipeline works cleanly, do not strip validation and security just to turn on non-caching.

**Step 4 — Try non-caching only when preconditions hold.** Use mapping that does not read the Body before the handler, audit every interceptor, and test error behavior when streams cannot be replayed.

**Step 5 — Optimize data shape.** If payloads are large due to binary data, evaluate MTOM/attachment caching; if due to huge lists, consider pagination or batching APIs where the contract allows.

**Step 6 — Make safety the release gate.** Cap message sizes and concurrency, enforce authentication, harden XML parsers, and test security, Faults, retries, and compatibility.

**Step 7 — Record measurements and decisions.** Document versions, bean configurations, test matrices, and benchmark metrics. Monitor after release to catch behavioral shifts from dependency upgrades.

## 12. Practice Exercise: Choosing Configurations Across Four Systems

### Scenario A — Standard Order Service

The system uses `@PayloadRoot`, `PayloadValidatingInterceptor`, `PayloadLoggingInterceptor`, and a JAXB endpoint. Each SOAP Body is only a few KB.

**Suggested Answer:** prefer SAAJ if already stable; if optimization is needed, test Axiom `payloadCaching=true` in the same pipeline. `payloadCaching=false` is incompatible with the existing components per Javadoc. Measure before adding complexity.

### Scenario B — Sending and Receiving Large PDF Invoices

The SOAP Body is small and holds metadata, while attachments can reach tens of MB and must use MTOM per contract.

**Suggested Answer:** verify MTOM/XOP support and compatibility on both sides, and evaluate Axiom disk-backed attachment caching if supported by your version. Request size limits and temp disk quotas remain mandatory; do not confuse attachment caching with `payloadCaching=false`.

### Scenario C — Large XML Ingest Requiring XSD Validation and WS-Security Signatures

Strict audit requirements mandate XSD validation and signature verification of inbound XML before processing.

**Suggested Answer:** do not enable non-caching if components read the Body multiple times; keep caching or use SAAJ and measure actual costs. If throughput falls short, rethink stream design, batching, or contract structure instead of disabling validation/signatures.

### Scenario D — SOAPAction Routing with Single-Read Body Handler

WSDL 1.1 defines fixed SOAPActions, the server uses SOAPAction mapping, full Bodies are not logged, no pre-read interceptors are present, and no security policy forces re-reading the payload.

**Suggested Answer:** you can trial Axiom `payloadCaching=false` if your version and real stack support it. Test missing/wrong SOAPActions, responses/Faults, malformed XML, timeouts, concurrency, and resource cleanup before finalizing.

### Self-Check Questions

1. How do `AxiomSoapMessageFactory` and `SaajSoapMessageFactory` differ within `WebServiceMessageFactory`?
2. Why can a `@PayloadRoot` endpoint fail when `payloadCaching=false` even though the XML request is XSD-valid?
3. Why can `PayloadValidatingInterceptor` and `PayloadLoggingInterceptor` conflict with non-caching?
4. What problem does SOAPAction routing solve, and what contract risks does it introduce?
5. Why does Axiom stream output not guarantee an entire JAXB list avoids consuming heap?
6. Does disk-backed attachment caching replace a request-size limit?
7. What must you verify before using `maxMessageSize` in code on an older Spring-WS release?
8. When switching message factories, which test cases for WS-Security, SOAP Faults, SOAP 1.2, and client compatibility are mandatory?

### Takeaways

- **Choose by actual version**: `AxiomSoapMessageFactory`, its setters, Apache Axiom dependencies, and Spring/Jakarta integration must be verified against deployed artifacts.
- **SAAJ and Axiom do not alter the XSD/WSDL contract**, yet differ in how XML is stored and read inside messages.
- **`payloadCaching=false` is a major architectural decision**: the payload is read only once; per Javadoc it is incompatible with `PayloadRootAnnotationMethodEndpointMapping`, `PayloadValidatingInterceptor`, and `PayloadLoggingInterceptor` when those components read the Body.
- **Request streaming, response streaming, MTOM, and attachment caching are separate mechanisms**, none guaranteeing a "completely zero-buffer system."
- **Never sacrifice validation or WS-Security** solely for benchmark numbers; verify routing, Faults, XML security, and compatibility in the real pipeline.
- **Request size limits are operationally mandatory** for services receiving untrusted input, even when using Axiom; check advisories and patches for your running version.
- **Base final decisions on measurements**: throughput, p95/p99, peak heap, GC, temp disk, SOAP errors, and security must all be measured under the same representative load.

#### References for Version-Specific Verification

- [Spring-WS 4.1.x API — AxiomSoapMessageFactory](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/axiom/AxiomSoapMessageFactory.html).
- [Spring-WS 4.1.x API — AxiomSoapMessage and StreamingWebServiceMessage](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/axiom/AxiomSoapMessage.html).
- [Spring-WS 4.1.4 Reference — Message Factories / Axiom / SAAJ](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/).
- [Spring-WS 5.0.0-M1 API — AXIOM package](https://docs.spring.io/spring-ws/docs/5.0.0-M1/api/org/springframework/ws/soap/axiom/package-summary.html).
- [Spring Security Advisory — CVE-2026-59349, 19/11/2026](https://spring.io/security/cve-2026-59349/).
