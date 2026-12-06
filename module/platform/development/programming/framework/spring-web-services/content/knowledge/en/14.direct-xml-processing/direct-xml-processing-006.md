# Transforming with Transformer and Managing Non-Thread-Safe Component Lifecycles

## 1. Context in Spring Web Services

In **Spring Web Services (Spring-WS)**, **contract-first** SOAP development typically flows from **XSD/WSDL** to **JAXB** mapping, endpoints, and SOAP clients. However, not every integration can map XML directly into Java DTOs under a single schema. An enterprise system may need to:

- Convert a legacy partner's XML payload into the XML structure understood by the current system.
- Normalize namespaces, element names, or field formats per the contract.
- Filter and reshape part of an XML payload before calling another SOAP service.
- Transform data via **XSLT** instead of writing hundreds of manual DOM manipulations.
- Read and write **`Source`/`Result`** directly in Spring-WS when skipping JAXB for a specialized step.

Java provides the **JAXP TrAX** API (`javax.xml.transform`) comprising `TransformerFactory`, `Templates`, `Transformer`, `Source`, and `Result`. They solve XML transformation, yet carry a critical constraint: **many XML processing objects hold mutable state and must not be shared concurrently across requests**.

For example, a `Transformer` holds XSLT parameters, `URIResolver`, `ErrorListener`, and output properties. Placing a `Transformer` in a singleton Spring bean and calling `transform(...)` from multiple HTTP threads can mix parameters or cause hard-to-reproduce behavior. A durable design **reuses the compiled XSLT (`Templates`) and creates a fresh `Transformer` for each transformation**.

Lesson goals:

1. Distinguish **identity** transforms from **XSLT** transforms.
2. Understand the lifecycle and thread safety of `TransformerFactory`, `Templates`, `Transformer`, and related parsers.
3. Integrate XML transformations with Spring-WS without confusing the SOAP Envelope with the payload.
4. Protect XML parsers/transformers against **XXE**, external resource fetching, and untrusted stylesheets.
5. Design tests for XML validation, concurrency, and SOAP errors for reliable enterprise integration.

## 2. Core Model: `Source → Transformer → Result`

Every TrAX transformation follows the general pattern:

~~~mermaid
flowchart LR
    A["XML input: Source"] --> B["Transformer"]
    X["XSLT stylesheet — optional"] --> B
    B --> C["XML output: Result"]
    C --> D["DOM / Stream / SAX / SOAP payload"]
~~~

Common types:

| API | Meaning | Example Use |
| --- | --- | --- |
| `Source` | Interface describing an input source for transformation | Reading SOAP payloads or XML from file/stream |
| `StreamSource` | XML source from `InputStream`, `Reader`, or system ID | Receiving an XML string or stream |
| `DOMSource` | Source backed by a DOM `Node` | Reading a parsed XML tree |
| `SAXSource` | Source from SAX event stream, optionally wrapping a hardened `XMLReader` | Processing XML without building a full DOM |
| `Result` | Interface describing where output is written | Target of `transform` |
| `StreamResult` | Writes to `OutputStream`/`Writer` | Sending output to a buffer or file |
| `DOMResult` | Builds a DOM tree from the output | Inspecting/validating output before further processing |
| `SAXResult` | Sends XML events to a SAX handler | Event-driven processing |
| `Transformer` | Executes a single transformation | `transform(source, result)` |
| `Templates` | Compiled stylesheet representation used to spawn transformers | Reusing XSLT definitions across requests |

**`Source` does not imply XSD-valid XML.** It merely specifies how input is supplied to JAXP. Nor can you assume every `Source` is re-readable: a stream-backed `StreamSource` is usually exhausted after one pass.

### 2.1. Two Types of Transformations

An **identity transform** semantically copies input XML to output without a stylesheet:

~~~java
Transformer transformer =
        transformerFactory.newTransformer();
transformer.transform(source, result);
~~~

An identity transform may alter **serialization details** such as prefixes, XML declarations, or whitespace; it makes no guarantee of byte-for-byte copying.

An **XSLT transform** applies rules defined in a stylesheet:

~~~java
Templates templates =
        transformerFactory.newTemplates(stylesheetSource);
Transformer transformer = templates.newTransformer();
transformer.transform(source, result);
~~~

In a multi-request server application, split the second pattern into a **one-time preparation step** (`newTemplates`) and a **per-request execution step** (`newTransformer` followed by `transform`).

## 3. How Do `TransformerFactory`, `Templates`, and `Transformer` Differ?

### 3.1. `TransformerFactory`: Creation and Compilation Component

`TransformerFactory` selects the TrAX implementation on the classpath/runtime, configures processing properties, and creates:

- A `Transformer` for identity transforms via `newTransformer()`.
- A `Transformer` from a stylesheet via `newTransformer(Source)`.
- Compiled `Templates` via `newTemplates(Source)`.

The factory holds configuration like `URIResolver`, `ErrorListener`, security flags, and provider-specific properties. **There is no universal guarantee that `TransformerFactory` can be called concurrently across threads.** The safest pattern is creating and configuring it during service initialization, compiling stylesheets there, and never sharing the factory to run per-request transforms.

### 3.2. `Templates`: Concurrently Reusable Compiled Stylesheet

`javax.xml.transform.Templates` is the compiled representation of a stylesheet. By the JAXP contract, `Templates` implementations are designed to be **thread-safe**: multiple threads may invoke `newTransformer()` on the **same `Templates`** to obtain isolated `Transformer` instances.

In Spring, `Templates` is suitable for holding in a singleton or singleton service:

~~~java
private final Templates templates;

public void transform(Source source, Result result)
        throws TransformerException {
    Transformer transformer = templates.newTransformer();
    transformer.transform(source, result);
}
~~~

Each `transform` call obtains a fresh `Transformer`. `Source` and `Result` must likewise be **per invocation**; never store a shared `StreamSource` or `DOMResult` in a singleton field.

### 3.3. `Transformer`: Stateful Processing Object

`Transformer` exposes state-mutating operations:

~~~java
transformer.setParameter("currency", "VND");
transformer.setOutputProperty(OutputKeys.INDENT, "yes");
transformer.setURIResolver(resolver);
transformer.setErrorListener(errorListener);
~~~

JAXP **does not guarantee `Transformer` is safe for concurrent use by multiple threads**. In some cases, `reset()` restores certain settings to their initial state, yet it does not make the instance synchronized; detailed reset behavior for attached components varies by implementation. Never keep a singleton `Transformer` and call `reset()` between requests to try making it thread-safe.

### 3.4. Lifecycle Decision Table

| Object | Recommended Usage | Reason |
| --- | --- | --- |
| `TransformerFactory` | Create/configure during startup; avoid concurrent calls unless guaranteed by provider | No universal thread-safety guarantee on factories |
| `Templates` | Store in singleton, share across requests | Designed to be thread-safe; avoids repeated XSLT compilation |
| `Transformer` | **Create fresh per transformation** | Mutable state and not thread-safe |
| Stream-backed `Source` | Create per call | Stream may be exhausted after a single read |
| `Result` / `ByteArrayOutputStream` / `DOMResult` | Create per call | Output target accumulates written data |
| `URIResolver` / `ErrorListener` | Use stateless or request-scoped implementations | Do not assume custom callbacks are thread-safe |
| Input XML DOM `Document` | Request-owned or strictly read-only | DOM has mutable state; races occur if mutated concurrently |

**Core principle:** cache the **transformation definition**, not the **transformation execution instance**.

## 4. XSLT 1.0 Example: Converting a Legacy Partner XML Request

Suppose a partner sends:

~~~xml
<old:LegacyOrder xmlns:old="urn:example:legacy-orders:v1">
    <old:code>ORD-1001</old:code>
    <old:priority>HIGH</old:priority>
</old:LegacyOrder>
~~~

While the new integration layer requires:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v2">
    <ord:orderId>ORD-1001</ord:orderId>
    <ord:priority>HIGH</ord:priority>
</ord:SubmitOrderRequest>
~~~

A stylesheet at `src/main/resources/xslt/legacy-order.xsl`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet
    version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:old="urn:example:legacy-orders:v1"
    xmlns:ord="urn:example:orders:v2"
    exclude-result-prefixes="old">

    <xsl:output method="xml"
                encoding="UTF-8"
                omit-xml-declaration="yes"/>

    <xsl:template match="/">
        <ord:SubmitOrderRequest>
            <ord:orderId>
                <xsl:value-of
                    select="/old:LegacyOrder/old:code"/>
            </ord:orderId>
            <ord:priority>
                <xsl:value-of
                    select="/old:LegacyOrder/old:priority"/>
            </ord:priority>
        </ord:SubmitOrderRequest>
    </xsl:template>
</xsl:stylesheet>
~~~

In this XSLT:

1. `xsl:stylesheet` defines the transformation rules; prefix `xsl` must point to `http://www.w3.org/1999/XSL/Transform`.
2. `match="/"` selects the root of the input document tree.
3. The XPath expressions `/old:LegacyOrder/old:code` and `.../old:priority` **match by namespace URI**, not by the literal prefix used in the source XML.
4. `ord:SubmitOrderRequest` and its child elements belong to the new namespace.
5. `xsl:value-of` extracts text content; `<` and `&` in data are handled by the XML serializer according to normal XML output rules rather than unescaped string concatenation.

This is a **contract transformation**, not merely renaming Java variables. Maintain proper XSD/WSDL for the target payload and test data mapping: required fields, enum values, namespaces, element order, and detecting missing `code` all require handling.

### 4.1. Do Not Turn an Illustrative Stylesheet into a Validator

If the input XML omits `old:code`, `xsl:value-of` in the example produces an empty `ord:orderId`. XSLT does not automatically enforce that an order needs a valid ID. In a real system:

- Validate input against the legacy XSD or business rules.
- Transform using the managed stylesheet.
- Validate output against the **target XSD**.
- Invoke downstream business logic or SOAP clients only once the data is valid.

When defaulting values, normalizing enums, or handling optional fields, document the rules explicitly in the contract and tests; never fabricate dummy values to sneak past validation.

## 5. Java Implementation: Compile XSLT Once, Transform Per Request

A dedicated service can hold immutable `Templates` as a field:

~~~java
package example.orders.xml;

import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;
import javax.xml.XMLConstants;
import javax.xml.transform.Result;
import javax.xml.transform.Source;
import javax.xml.transform.Templates;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerConfigurationException;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;

public final class OrderXsltTransformer {
    private final Templates templates;

    public OrderXsltTransformer()
            throws IOException, TransformerConfigurationException {

        TransformerFactory factory =
                TransformerFactory.newInstance();
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        try (InputStream xsl = Objects.requireNonNull(
                getClass().getResourceAsStream(
                        "/xslt/legacy-order.xsl"),
                "Missing XSLT resource")) {
            templates = factory.newTemplates(new StreamSource(xsl));
        }
    }

    public void transform(Source source, Result result)
            throws TransformerException {
        Transformer transformer = templates.newTransformer();
        transformer.transform(source, result);
    }
}
~~~

**Example assumptions:** the stylesheet is packaged internally on the classpath, **uses no `xsl:include` or `xsl:import`**, and the JAXP implementation supports the standard security attributes used. If the implementation lacks a critical security setting, treat it as a **configuration error to fail on**, rather than silently ignoring it and running unrestricted.

Key details:

- The constructor runs **once** when Spring creates the singleton service.
- `Templates` is built from a **trusted stylesheet** and stored in a `final` field.
- Each `transform(...)` call creates an isolated `Transformer`, preventing parameters or output state from leaking across HTTP requests.
- The stylesheet `InputStream` is closed as soon as `newTemplates(...)` finishes; `Templates` does not depend on keeping that stream open.
- `Source`/`Result` are **created per request by the caller**; the class stores no shared input/output state.

Example Spring registration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class XmlTransformConfig {
    @Bean
    public OrderXsltTransformer orderXsltTransformer()
            throws Exception {
        return new OrderXsltTransformer();
    }
}
~~~

If the stylesheet is missing or fails to compile, the application **fails at startup** instead of serving requests with a broken transformer. For enterprise integration contracts, failing fast is much safer than discovering transform failures on the first production request.

### 5.1. Calling the Service with Request-Scoped Input/Output

~~~java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;

String legacyXml =
        "<old:LegacyOrder " +
        "xmlns:old=\"urn:example:legacy-orders:v1\">" +
        "<old:code>ORD-1001</old:code>" +
        "<old:priority>HIGH</old:priority>" +
        "</old:LegacyOrder>";

StringWriter output = new StringWriter();

orderXsltTransformer.transform(
        new StreamSource(new StringReader(legacyXml)),
        new StreamResult(output));

String transformedXml = output.toString();
~~~

This example uses **trusted, in-code XML** to illustrate the API; for external inputs, construct a hardened `Source` as shown in Section 9. `StringWriter` buffers text in memory and is unsuitable for very large payloads. Even though the service is a singleton, **`StringReader`, `StringWriter`, `StreamSource`, and `StreamResult` are local variables**, never accessed concurrently by other requests.

### 5.2. Per-Request XSLT Parameters

If the stylesheet declares:

~~~xml
<xsl:param name="sourceSystem" select="'UNKNOWN'"/>
~~~

you can pass a value using `Transformer.setParameter(...)`. Across concurrent requests:

~~~java
public void transformWithSystem(
        Source input, Result output, String sourceSystem)
        throws TransformerException {

    Transformer transformer = templates.newTransformer();
    transformer.setParameter("sourceSystem", sourceSystem);
    transformer.transform(input, output);
}
~~~

Each transformer handles parameters for **one invocation only**. Never store `sourceSystem` in a singleton field or read from shared mutable state. Using `setParameter` also does not guarantee input values satisfy XSD or authorization rules; validate separately.

## 6. Why Never Share a `Transformer` Across Threads?

An easy-to-write but lifecycle-broken implementation:

~~~java
@Component
public class UnsafeTransformerService {
    private final Transformer sharedTransformer;

    // Constructor builds sharedTransformer from stylesheet...

    public void process(Source input, Result output, String tenant)
            throws TransformerException {
        sharedTransformer.setParameter("tenant", tenant);
        sharedTransformer.transform(input, output);
    }
}
~~~

Suppose two requests run concurrently:

~~~text
Request A (tenant = A)     Request B (tenant = B)
  setParameter("A")
                           setParameter("B")
  transform(sourceA)
                           transform(sourceB)
~~~

Because the single `Transformer` carries mutable state, Request A may observe the parameter set by B or hit behavior unsupported by the API. Such bugs often appear only under load and resist single-threaded testing.

**Do not "fix" this with `synchronized` unnecessarily.** Locking around the entire transformation forces requests to queue, increasing latency and hurting throughput. Nor does it prevent stale state from previous runs if parameters/properties aren't completely reset. Spawning a fresh `Transformer` from `Templates` is the clean solution.

### 6.1. Why `ThreadLocal<Transformer>` Is Not the Default Choice

`ThreadLocal` avoids simultaneous access to the same object, yet in web servers backed by **thread pools** it introduces new issues:

- Parameters, output properties, resolvers, and listeners may linger from an earlier request on that thread.
- Long-lived pool threads retain objects in memory until explicitly cleaned up.
- Asynchronous handoffs move execution to another thread, breaking thread-local assumptions.
- Code becomes more complex and error-prone during stylesheet reloads or policy updates.

If profiling proves `templates.newTransformer()` is genuinely a bottleneck, measure first and design a bounded pool with explicit reset/lifecycle semantics. **Do not prematurely optimize by caching mutable objects.**

## 7. Other XML APIs Also Require Lifecycle Management

Thread-safety concerns extend beyond `Transformer`. Direct SOAP XML processing may also involve DOM, SAX, XPath, StAX, and JAXB.

| Object | Typical Thread Safety | Recommended Organization |
| --- | --- | --- |
| `DocumentBuilderFactory` | Do not assume thread-safe | Create and configure in controlled scope; avoid concurrent calls unless guaranteed by provider |
| `DocumentBuilder` | **Not thread-safe** | Create per parse or manage with explicit lifecycle |
| `SAXParser` / `XMLReader` | Stateful, not safe for concurrent use | Create per parse or manage lifecycle equivalently |
| `XPathFactory` | Do not assume safe for concurrent use | Configure safely, spawn fresh `XPath` when needed |
| `XPath` | **Not thread-safe** | Create per request or step |
| `XMLStreamReader` | Mutable cursor | Create per read from input stream |
| `JAXBContext` | Designed to be reused across threads | Create once, share via service/marshaller |
| `Marshaller` / `Unmarshaller` | **Not thread-safe** | Create per marshal/unmarshal or pool with proper reset |
| `Templates` | Thread-safe per JAXP contract | Cache and share |
| `Transformer` | Not guaranteed thread-safe | Create fresh per transform |
| DOM `Document` | Mutable and unsafe for concurrent edits | Request-scoped; avoid sharing across writers |

Two common misconceptions:

1. `JAXBContext` is relatively expensive to initialize and should be **cached**; `Marshaller`/`Unmarshaller` instances obtained from it must not be shared across threads.
2. Having *Factory* in `TransformerFactory` does not make it thread-safe; the key thread-safety guarantee lies in **`Templates`**.

### 7.1. Making Only the Right Objects Singletons

A clean Spring structure:

~~~mermaid
flowchart TD
    S["Spring singleton XmlIntegrationService"]
    S --> T["final Templates — shared"]
    S --> J["JAXBContext — shared if needed"]
    T --> A["new Transformer — request A"]
    T --> B["new Transformer — request B"]
    J --> C["new Unmarshaller — request A"]
    J --> D["new Unmarshaller — request B"]
    A --> RA["Source/Result A"]
    B --> RB["Source/Result B"]
~~~

A singleton **service** does not mean every object the service uses should be a singleton. Keep **thread-safe dependencies** in fields and stateful instances in local variables.

## 8. Integrating with Spring-WS `Source`/`Result`

Spring-WS provides `WebServiceMessage.getPayloadSource()` and `getPayloadResult()` to read/write the **XML payload**. In document/literal SOAP messages, the payload is typically the first business element inside `soap:Body`, not the entire `soap:Envelope`.

SOAP 1.1 example:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:old="urn:example:legacy-orders:v1">
    <soap:Header/>
    <soap:Body>
        <old:LegacyOrder>
            <old:code>ORD-1001</old:code>
            <old:priority>HIGH</old:priority>
        </old:LegacyOrder>
    </soap:Body>
</soap:Envelope>
~~~

**The XML source for XSLT payload processing** in a standard Spring-WS API is the `old:LegacyOrder` element inside the Body, **excluding the SOAP Header**. To handle SOAP Headers, actions, or Faults, use `SoapMessage` APIs.

### 8.1. Writing a Transformed Request into a SOAP Client Message

When writing a payload manually before invoking a partner with `WebServiceTemplate`, a callback can work with `WebServiceMessage`:

~~~java
import javax.xml.transform.Source;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;

Source sourceForThisRequest = /* request-owned XML Source */;

WebServiceMessageCallback callback = message -> {
    orderXsltTransformer.transform(
            sourceForThisRequest,
            message.getPayloadResult());

    SoapMessage soap = (SoapMessage) message;
    soap.setSoapAction("urn:example:orders:SubmitOrder");
};
~~~

This is a **callback snippet**, assuming `orderXsltTransformer` and `sourceForThisRequest` exist and `WebServiceTemplate` uses a compatible SOAP message factory. Pass the callback into an actual client call such as `sendAndReceive(...)`; it does not send the request by itself.

Notes:

- `getPayloadResult()` is the **target** for writing the SOAP Body payload; never use it to set an HTTP URL.
- `setSoapAction(...)` sets the SOAP-level action, distinct from the request element QName.
- The XML source must belong strictly to that callback/invocation; never reuse an exhausted `StreamSource` across requests.
- If the stylesheet changes the root QName, the **target** WSDL must permit that new QName, and the client must use the matching SOAP binding/namespace/action.
- SOAP version, TLS, timeouts, WS-Security, and other marshalling/validation settings still require separate configuration.

### 8.2. Endpoint Accepting `@RequestPayload Source`

An endpoint can also accept XML directly:

~~~java
import javax.xml.transform.Source;
import javax.xml.transform.TransformerException;
import javax.xml.transform.dom.DOMResult;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;

@Endpoint
public class LegacyOrderEndpoint {
    private final OrderXsltTransformer converter;

    public LegacyOrderEndpoint(OrderXsltTransformer converter) {
        this.converter = converter;
    }

    @PayloadRoot(
        namespace = "urn:example:legacy-orders:v1",
        localPart = "LegacyOrder"
    )
    public void receive(@RequestPayload Source request)
            throws TransformerException {

        DOMResult normalized = new DOMResult();
        converter.transform(request, normalized);

        // Next: validate normalized.getNode() against target XSD,
        // map or execute business logic, and apply error policy.
        // This only demonstrates Source -> DOMResult.
    }
}
~~~

This method **returns no payload** to focus on the transformation step; it fits an endpoint with no response payload, **not a complete implementation for a request/response WSDL operation**. When the contract defines a response, return the proper JAXB/`Source` response via `@ResponsePayload`. In production, never stop at `DOMResult` without validating and passing the result into business logic.

### 8.3. Warning: Transforming the QName Before or After Routing?

`@PayloadRoot` and `PayloadRootAnnotationMethodEndpointMapping` route based on the **payload QName at mapping time**. For `LegacyOrder`, the endpoint above is selected via the `legacy-orders:v1` namespace QName **before the method runs XSLT**.

Do not assume an `EndpointInterceptor` running **after endpoint mapping selected a handler** can rewrite the root QName and make Spring-WS re-route to a method for `SubmitOrderRequest`. If root conversion must happen **before mapping**, place it in an appropriately ordered layer or build a dedicated adapter endpoint for the legacy contract.

This is a frequent architectural mistake: XSLT turns XML into the new schema format, yet the request was already dispatched by the old payload's endpoint mapping. **Data transformation and endpoint selection are two separate steps.**

## 9. XML Security: Blocking External Resource Access

An XML transformer can encounter **untrusted inputs**: partner SOAP Bodies, downloaded XML, stylesheets, or documents referenced by a stylesheet. Key hazards:

- **XXE (XML External Entity):** parser reads DTD/entities and accesses local files or network endpoints.
- **SSRF / external resource loading:** stylesheets use `xsl:include`, `xsl:import`, or `document()` to open unintended URLs.
- **XSLT extension functions:** some engines support extensions capable of invoking Java or mechanisms outside standard XSLT.
- **DoS:** deeply nested XML, huge entity expansions, CPU/memory-heavy stylesheets, or output blowup.
- **Log leakage:** exceptions exposing filesystem paths, stylesheet locations, or sensitive payload contents.

### 9.1. Hardening TrAX Against External Access

The setup in Section 5 configures:

~~~java
TransformerFactory factory = TransformerFactory.newInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
~~~

Meaning:

| Setting | Purpose |
| --- | --- |
| `FEATURE_SECURE_PROCESSING` | Enables secure processing constraints supported by the JAXP/provider |
| `ACCESS_EXTERNAL_DTD=""` | Blocks external DTD access by the `Transformer`/processor per JAXP contract |
| `ACCESS_EXTERNAL_STYLESHEET=""` | Blocks external stylesheets/resources via import/include/document along provider-supported paths |

**Setting `FEATURE_SECURE_PROCESSING` alone is not enough to prove XXE/SSRF are eliminated.** Explicitly restrict external access and verify with tests. If a provider throws an error because it does not support a security attribute, resolve it in configuration or swap providers—never write `catch (Exception ignored)`.

### 9.2. Building a `SAXSource` with a DTD-Blocking Parser for Partner XML

For untrusted XML input, instead of handing a `StreamSource` straight to the provider and letting it pick whatever parser it defaults to, wrap a `SAXSource` with a configured `XMLReader`:

~~~java
import java.io.StringReader;
import javax.xml.parsers.SAXParserFactory;
import javax.xml.transform.Source;
import javax.xml.transform.sax.SAXSource;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;

public static Source secureSource(String xml) throws Exception {
    SAXParserFactory factory = SAXParserFactory.newInstance();
    factory.setNamespaceAware(true);
    factory.setXIncludeAware(false);

    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true);
    factory.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
    factory.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);

    XMLReader reader = factory.newSAXParser().getXMLReader();
    reader.setFeature(
        "http://xml.org/sax/features/external-general-entities",
        false);
    reader.setFeature(
        "http://xml.org/sax/features/external-parameter-entities",
        false);

    return new SAXSource(
            reader,
            new InputSource(new StringReader(xml)));
}
~~~

These feature names are widely supported in Java parsers, yet **not every provider supports all of them**. When enforcing a DTD-blocking policy, **fail closed** if a required feature cannot be configured, and test `DOCTYPE` payloads on your target runtime.

In real applications:

1. Parse only after enforcing appropriate input size limits.
2. Use a hardened parser with XInclude and external entities disabled unless explicitly required.
3. Protect both the **input** XML and the compiled XSLT.
4. Never treat client-supplied XML directly as a stylesheet.
5. Enforce timeouts/resource caps and monitor long-running stylesheets.

The SAX example takes XML as a `String` for illustration; for large payloads, pass a size-bounded `InputStream` instead of loading everything into a string, while managing stream closing and avoiding re-reading consumed sources.

### 9.3. Distinguishing Trusted Stylesheets from Untrusted XML Data

A stylesheet is a **transformation program**, not passive data. Accepting arbitrary XSLT from clients can allow:

- Reading external resources via enabled processor features.
- Invoking unsafe extension functions depending on the engine.
- Triggering CPU-exhausting loops/recursion or massive output amplification.

For contract-first SOAP services, manage stylesheets as **reviewed, versioned configuration code** packaged with the application. If loading stylesheets from an external managed store is unavoidable, authenticate the origin, restrict XSLT features, verify provider configuration, and enforce sandboxing/resource limits.

If a trusted stylesheet legitimately needs `xsl:include`, never open global network access. Use a `URIResolver` allowing only vetted classpath or internal repository resources, and verify how `ACCESS_EXTERNAL_STYLESHEET` and the resolver interact in your processor. Never treat a custom `URIResolver` as safe unless it strictly validates paths and namespaces.

## 10. XSLT 1.0, XSLT 2.0, and Provider Portability

JAXP provides a common abstraction, yet **not every `TransformerFactory` supports the same XSLT version or extension functions**:

- Most standard JDKs ship an **XSLT 1.0** processor.
- XSLT 2.0/3.0 typically require a dedicated engine intentionally integrated and configured.
- `TransformerFactory.newInstance()` resolves providers via service-provider config, system properties, or runtime defaults. Changing dependencies can silently swap the underlying engine.
- Transform output and error messages can differ around extensions or proprietary behavior.

To keep SOAP contracts stable:

1. Use only XSLT features required by the mapping and compatible with your chosen provider.
2. Test stylesheet compilation during application startup.
3. Log/record the active implementation/provider when diagnosing environment issues.
4. Avoid relying on unvetted extension functions or spec-unspecified parsing quirks.
5. Whenever upgrading the JDK or processor, rerun regression tests against realistic payloads.

Do not confuse XSLT versions with **SOAP 1.1/1.2**: they operate at different layers. Swapping XSLT engines does not change SOAP Envelope namespaces or WSDL bindings.

## 11. Transformation Error Handling and SOAP Fault Mapping

Error categories to distinguish:

| Error | Typical Occurrence Time | Appropriate Response |
| --- | --- | --- |
| `TransformerConfigurationException` | Compiling stylesheet or configuring transformer | Fail fast; refuse to start with broken contract |
| `TransformerException` | During XML transformation | Classify input/output XML and apply error policy |
| Non-well-formed XML | Parsing input | Reject request with controlled error |
| XSD validation failure | Before/after transform | Return contract error; do not invoke business logic |
| Root QName mismatch | Spring-WS endpoint mapping | Verify WSDL and routing |
| Business SOAP Fault | Endpoint/interceptor/resolver | Return published SOAP Fault code/detail |
| HTTP 500 returning HTML | Gateway or HTTP infrastructure | Do not try to parse HTML as a SOAP Fault |
| DNS/TLS/read timeout | Transport | Do not fabricate a SOAP Fault without a SOAP response |

When incoming XML is invalid, an endpoint can throw an exception and use `EndpointExceptionResolver` (e.g., `SoapFaultMappingExceptionResolver`) to generate a SOAP Fault. Never assume `TransformerException` automatically maps to a WSDL-typed Fault detail: the application must define its fault contract and mapping.

**Never return stack traces, absolute file paths, internal system IDs, or sensitive raw XML in Faults sent to clients.** In internal logs, record correlation IDs, error codes, payload QName, stylesheet name/version, and sanitized error locations.

### 11.1. Successful XSLT Does Not Mean a Successful Business Transaction

XML transformation is a technical step; it does not prove the business operation succeeded. For instance, an order request can transform and validate cleanly yet be rejected due to inventory, WS-Security signature, or operation permissions.

If transformation runs on a SOAP client before sending, a timeout after sending **does not prove the server never processed the request**. When retrying side-effecting operations, use idempotency keys or reconciliation rather than blindly re-running XSLT and resending.

## 12. Concurrency Testing: Reusing Only What Should Be Reused

Because thread-safety bugs rarely show up in single-request tests, write tests invoking the same transformer service from multiple threads. Key criteria:

- Each task creates its own **Source, Result, and parameters**.
- All tasks share the **same `Templates`** through the singleton service.
- Task A's output never contains Task B's tenant or request values.
- Outputs are parsed and verified by **QName + values**, not just raw string matching.
- No sporadic exceptions, truncated outputs, or interleaved elements occur.

JUnit 5 example demonstrating concurrent execution:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.StringReader;
import java.io.StringWriter;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import org.junit.jupiter.api.Test;

class OrderXsltTransformerTest {

    @Test
    void transformsIndependentRequestsConcurrently() throws Exception {
        OrderXsltTransformer service = new OrderXsltTransformer();
        ExecutorService pool = Executors.newFixedThreadPool(8);

        try {
            List<Callable<String>> tasks = new ArrayList<>();
            for (int i = 0; i < 100; i++) {
                final String orderId = "ORD-" + i;
                tasks.add(() -> {
                    String xml =
                            "<old:LegacyOrder " +
                            "xmlns:old=\"urn:example:legacy-orders:v1\">" +
                            "<old:code>" + orderId + "</old:code>" +
                            "<old:priority>HIGH</old:priority>" +
                            "</old:LegacyOrder>";

                    StringWriter out = new StringWriter();
                    service.transform(
                            new StreamSource(new StringReader(xml)),
                            new StreamResult(out));
                    return out.toString();
                });
            }

            List<Future<String>> results = pool.invokeAll(tasks);
            assertEquals(100, results.size());
            for (int i = 0; i < results.size(); i++) {
                String output = results.get(i).get();
                assertTrue(output.contains("ORD-" + i));
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

This is an **illustrative concurrency check**; by itself it neither validates XSD nor proves total absence of race conditions. In a full test suite:

1. Parse each output with a secure parser.
2. Verify root QName `{urn:example:orders:v2}SubmitOrderRequest` and per-request `orderId`/`priority` values.
3. Pass distinct per-request XSLT parameters to catch state leakage.
4. Run higher iteration counts, vary execution ordering, and profile if anomalies appear.
5. Include malformed/incomplete inputs to confirm one task's exception never corrupts another task.

For SOAP operations, complement this with `MockWebServiceClient`/`MockWebServiceServer` to verify contract payloads, plus HTTP(S) integration tests covering servlets, gateways, TLS, and SOAP Faults. Pure Java transform tests cannot verify the SOAP transport path.

## 13. Functional and Security Test Matrix

| Scenario | Outcome to Verify |
| --- | --- |
| Valid XML in legacy namespace | XSLT produces root QName and fields in new namespace |
| Different prefix with same namespace URI | XPath inside XSLT still selects the right nodes |
| Missing required field | Input/output validation catches it; business logic is not called |
| Special characters `&`, `<` in text | Output serializes valid XML without unescaped concatenation |
| Wrong element order | XSD validator catches `xs:sequence` violations |
| External `DOCTYPE` in input or stylesheet | Parser/security config blocks per policy |
| XSLT calls `document()` on external URL | External access policy denies it |
| XSLT uses disallowed `xsl:include` | Fails compilation or blocked by policy |
| XSLT compilation error | App fails fast instead of serving broken templates |
| 100 concurrent requests | No parameter/output cross-talk; each request gets its own `Transformer` |
| Already-consumed `StreamSource` | Never reuses an exhausted source |
| Root QName changed after transform | Does not expect post-mapping interceptors to re-route endpoints |
| Signed SOAP Header | Never mutates signed content arbitrarily |
| SOAP 1.1 vs. SOAP 1.2 | Envelope, `Content-Type`, binding, and Fault match version |
| Valid XSLT output rejected by business rules | Handled via dedicated SOAP Fault; transform success != transaction success |
| Timeout after sending write operation | No blind retry; checks idempotency/status |

In contract-first testing, save sample XML files as **golden fixtures**, assert expanded names instead of fixed prefixes, and run schema validation against the published XSD. When XSLT formatting whitespace varies, comparing the XML tree/values matters far more than byte-for-byte comparison.

## 14. Performance, Memory, and Streaming

XML transformations can carry significant overhead:

- **XSLT compilation** is generally costlier than spawning a `Transformer` from `Templates`. Compile once at startup or on stylesheet update.
- **DOM** holds the XML tree in memory—convenient for querying/editing, with memory cost proportional to payload size.
- **`StreamSource`/`StreamResult`** work with streams yet do not guarantee fully streaming XSLT execution; certain stylesheets/engines must buffer intermediate data in memory.
- **`StringWriter`/`ByteArrayOutputStream`** keep full output in RAM; unsuitable for huge payloads or attachments.
- **SAX/StAX** help when event/cursor processing fits, while requiring per-request parser and stream lifecycle management.

Never assume switching from `DOMSource` to `StreamSource` achieves streaming for every XSLT. Reverse axes, sorting, grouping, or `document()` may force the processor to buffer substantial state.

### 14.1. When Stylesheets Must Be Reloaded

In long-running systems, if a stylesheet must be replaced at runtime:

1. Load the new stylesheet from a trusted origin and compile it into a **new `Templates`**.
2. Validate syntax, security policy, and XML fixtures before activating.
3. Swap the **`Templates` reference** atomically, e.g., via an `AtomicReference<Templates>` holder.
4. Each request grabs one `Templates` snapshot and spawns its `Transformer` from it.
5. Track version metadata to trace which stylesheet handled each request.

Never mutate a `Transformer` currently serving a request, and never reconfigure a factory while other threads use it. If runtime reloading is unnecessary, **one-time constructor compilation and a `final` field** remain simpler and safer.

## 15. Case Study Exercise

A Spring-WS service receives `LegacyPaymentRequest` and uses XSLT to convert it into `PaymentRequest` for a bank SOAP client. The team writes:

~~~java
@Component
public class PaymentXmlTransformer {
    private final Transformer transformer;

    public PaymentXmlTransformer(TransformerFactory factory,
                                 Source stylesheet)
            throws TransformerConfigurationException {
        this.transformer = factory.newTransformer(stylesheet);
    }

    public void convert(Source source, Result result, String tenant)
            throws TransformerException {
        transformer.setParameter("tenant", tenant);
        transformer.transform(source, result);
    }
}
~~~

Under load, Customer A's responses begin showing Tenant B's code. Meanwhile, the system also lets users submit a stylesheet URL for "customization".

**Questions:**

1. Why is keeping `Transformer` in a singleton dangerous?
2. Which object should be cached instead of `Transformer`?
3. How must `convert(...)` be changed?
4. Why should users never pass arbitrary stylesheet URLs?
5. If XSLT transforms `LegacyPaymentRequest` into `PaymentRequest` inside an interceptor **after endpoint mapping**, will Spring-WS automatically re-select the handler by the new root?
6. After XSLT succeeds, is it safe to retry unconditionally if the bank client call hits a read timeout?

**Suggested answers:**

1. `Transformer` holds mutable state such as the `tenant` parameter and has no thread-safety guarantee; concurrent requests interfere with each other.
2. Cache a compiled `Templates` built from a trusted stylesheet; it is designed for concurrent reuse.
3. In `convert`, create `Transformer local = templates.newTransformer()`, set `tenant` on `local`, and call `transform` with request-scoped `Source`/`Result`.
4. Untrusted stylesheets can access external resources, call extension functions, or exhaust resources; use controlled stylesheets and hardened JAXP settings.
5. **No.** Endpoint mapping already chose the handler based on the message state at mapping time; later transformations do not trigger re-routing.
6. **No.** A read timeout does not prove the bank never processed the request; use idempotency/reconciliation per business rules.

### 15.1. Hands-On Task

Replace `PaymentXmlTransformer` with a service using:

- `TransformerFactory` configured with `FEATURE_SECURE_PROCESSING` and restricted external DTD/stylesheet access.
- `Templates` compiled once from an internal resource.
- A fresh `Transformer` per call.
- `SAXSource` with a DTD-blocking parser for untrusted inputs.
- XSD validation before and after transformation.
- Multi-threaded tests interleaving tenants A/B plus tests verifying external URL access is blocked.

**Acceptance criteria:** every request's output is isolated, no unauthorized external resource fetches occur, output XML satisfies the target schema, and transform failures report SOAP-compliant faults without leaking internals.

## 16. Key Takeaways

- **`Transformer`** executes `transform(Source, Result)` yet holds mutable state and **is not guaranteed thread-safe**; never share one instance across SOAP requests.
- **`Templates`** is a compiled stylesheet **designed to be thread-safe**; cache it in a singleton and call `newTransformer()` per transformation.
- **`TransformerFactory`** is a factory/configuration object; do not assume concurrent calls are safe. Configure it and compile stylesheets cleanly during initialization.
- **`Source`/`Result`** typically hold per-request data or streams; never reuse exhausted streams or output buffers across threads.
- **Direct XML does not equal XSD-valid**: after XSLT, still verify schema, QNames, and data semantics when required by the contract.
- **XML security is mandatory**: block DTDs/external entities, restrict stylesheet access, reject arbitrary untrusted XSLT, and enforce resource limits.
- In **Spring-WS**, `getPayloadSource()`/`getPayloadResult()` operate on the **SOAP Body payload**, not the entire Envelope; SOAP Headers, actions, and Faults have dedicated APIs.
- **Transforming after endpoint mapping does not re-route the request**; place conversion in the right layer or use a dedicated adapter endpoint.
- Manage **`DocumentBuilder`, `XPath`, and `Marshaller`/`Unmarshaller`** as stateful objects; share `JAXBContext`/`Templates` where appropriate.
- Test **concurrency, namespaces, XSD, SOAP version, SOAP Faults, TLS, WS-Security, and timeout/idempotency** for reliable enterprise integration pipelines.
