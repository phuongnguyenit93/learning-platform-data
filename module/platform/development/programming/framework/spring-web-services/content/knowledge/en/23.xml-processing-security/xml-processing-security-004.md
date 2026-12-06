# Bounding Depth, Element Count, Length, and Entity Expansion

## 1. Scenario: A Syntactically Valid SOAP Request Can Still Exhaust Resources

A **Spring Web Services (Spring-WS)** application receives a `SubmitOrderRequest` from a partner. The XSD/WSDL contract defines an order with several fields, and the application uses JAXB to bind XML into Java objects. A normal-looking XML request can cause:

- **Excessive nesting depth**: parsers, validators, or recursive code burn CPU/stack and can trigger `StackOverflowError`.
- **Too many elements**: even at shallow depth, hundreds of thousands of sibling elements cause DOM/JAXB to exhaust heap.
- **Oversized text/attributes**: a single multi-megabyte string field triggers heavy memory allocation, logging, XPath, or regex processing.
- **Entity expansion**: a short XML document using DTD/entities expands after parsing into far more text/nodes than the incoming bytes.
- **External resource loading**: external entities, external DTDs, XInclude, or schema imports leak local files, cause SSRF, or consume network resources.
- **Compressed payloads or oversized attachments after decompression**: HTTP `Content-Length` is small, yet actual data to process is huge.

A single limit like "HTTP request max 2 MB" is **not enough** to cover every case. For instance, 200 KB of XML can contain thousands of nested levels; 1 MB of compressed XML can expand dramatically or contain an external entity causing the parser to fetch external data.

This lesson belongs to the **XML Processing Security** chapter of module `SPRING_WEB_SERVICES`. We connect parser security with **contract-first (XSD/WSDL)** development, SOAP message factories, JAXB, endpoints/interceptors, SOAP clients, XML/WS-Security, certificates, SOAP Faults, and enterprise interoperability testing. The focus is on **enforcing and verifying multi-layered XML resource quotas**, not merely toggling one anti-XXE flag.

### Learning Objectives

After this lesson, you will be able to:

1. Classify XML resource exhaustion across depth, node count, text/attribute length, entity expansion, and external resources.
2. Distinguish **input bytes**, **XML event counts**, **DOM/JAXB tree size**, **CPU time**, and **heap**—resources measured at different points.
3. Use JAXP security properties such as `jdk.xml.maxElementDepth`, `jdk.xml.entityExpansionLimit`, and `jdk.xml.totalEntitySizeLimit`.
4. Reject DTDs, restrict external entities, XInclude, and external schemas/XSLT at the right parsers, validators, and transformers.
5. Design **application-level counting limits** for element count, text length, and attribute length when JAXP lacks a universal quota.
6. Understand why configuring a standalone `DocumentBuilderFactory` **does not automatically protect the entire Spring-WS/SAAJ/JAXB pipeline**.
7. Place limits at gateway/servlet, XML parser, XSD validator, endpoint, and SOAP attachment layers.
8. Write boundary tests at and above thresholds, emit controlled Fault/HTTP errors, and track safe metrics.

## 2. Five Different Kinds of XML "Size"

| Resource | Example | Why Dangerous? | Primary Control |
| --- | --- | --- | --- |
| **Byte count** | 50 MB SOAP Envelope | I/O, buffers, heap, network | Reverse proxy / HTTP input-stream byte quota |
| **Depth** | `<a><a><a>...` nested 2,000 levels | Stack recursion, CPU, parser/validator | `maxElementDepth` + streaming depth counter |
| **Element / attribute count** | 300,000 `<item/>` or an element with 10,000 attributes | DOM/JAXB object count, validation, GC | Custom element counter, `elementAttributeLimit` |
| **Long text / values** | `<description>` containing 20 MB text | Strings/char arrays, regex, logs, DB | Text and attribute limits, XSD length + application counters |
| **Entities / external sources** | Internal entity recursion, external DTD | Exponential expansion, file read/SSRF | Forbid DTD/XXE, JAXP entity limits, external access restrictions |

Two XML payloads both measuring 100 KB on the wire can consume vastly different CPU/memory across XML trees, JAXB allocations, signature canonicalization, schema validation, or XPath.

### 2.1. Depth and Element Count Are Independent Dimensions

Deep XML:

```xml
<root>
    <level1>
        <level2>
            <level3>
                <value>ok</value>
            </level3>
        </level2>
    </level1>
</root>
```

Wide XML:

```xml
<root>
    <item id="1"/>
    <item id="2"/>
    <item id="3"/>
    <item id="4"/>
</root>
```

The first has more nesting levels; the second has many sibling elements. A **depth limit of 64** does not stop millions of `<item/>` elements at depth 2. Conversely, a quota of **10,000 elements** may not stop 2,000 nested elements before recursive code overflows the stack.

### 2.2. Single-Field Length Differs from Total Text Volume

A request with 100,000 `<note>` elements of just 50 characters each still produces 5 million characters of text. Thus you need at least:

- **Per-field text length** limits per contract.
- **Total message text/character** limits.
- **Element count** limits, including empty elements.
- **Actual bytes read** limits at transport.

XML parsers can split a single text node across multiple `CHARACTERS` events. When checking text in streaming code, never inspect individual events in isolation while ignoring **cumulative text across events**.

### 2.3. Attribute Count, Attribute Value, and XML Name Length

`jdk.xml.elementAttributeLimit` bounds the **number of attributes on a single element** in supporting JDK XML processors, but **does not substitute** for limiting attribute value length.

Example:

```xml
<order externalReference="ABC-123" source="PARTNER-A"/>
```

An attacker can send **one very long attribute**, staying well under `elementAttributeLimit`. `jdk.xml.maxXMLNameLimit` bounds XML name lengths, not text/attribute values. Keep both limit types separate.

### 2.4. Do Not Mistake XSD `maxOccurs` for a Full-Envelope Quota

An XSD containing:

```xml
<xs:element name="item"
            type="xs:string"
            minOccurs="0"
            maxOccurs="100"/>
```

governs occurrences of `item` at that **specific XSD location** when schema validation actually runs. It does not automatically bound:

- The entire SOAP Envelope/Header;
- Payloads prior to reaching validation;
- XML attachments;
- External schemas or WSDL XML;
- Elements outside that constraint;
- Memory/CPU consumed by the parser **before validation** detects the error.

`maxOccurs` is a **contract constraint**, not a standalone resource-exhaustion defense.

## 3. Attack Models and Consequences

### 3.1. Deeply Nested XML

Small example:

```xml
<a><a><a><a><a>data</a></a></a></a></a>
```

If code walks XML recursively:

```java
void visit(Node node) {
    for (Node child = node.getFirstChild();
         child != null;
         child = child.getNextSibling()) {
        visit(child);
    }
}
```

excessive depth produces deep call stacks. Even with streaming SAX/StAX parsers, application code or XML Signature canonicalization may still traverse tree structures.

**Defense:** bound depth **before building large trees**, use JAXP `maxElementDepth` where supported, and enforce total element limits and XSD rules.

### 3.2. Wide XML and Object Proliferation

Example of a valid 5-line order:

```xml
<ord:items xmlns:ord="urn:example:orders:v1">
    <ord:item><ord:sku>A001</ord:sku></ord:item>
    <ord:item><ord:sku>A002</ord:sku></ord:item>
    <ord:item><ord:sku>A003</ord:sku></ord:item>
    <ord:item><ord:sku>A004</ord:sku></ord:item>
    <ord:item><ord:sku>A005</ord:sku></ord:item>
</ord:items>
```

If a client sends 100,000 `item` elements in the same pattern, the XML remains well-formed and shallow. Yet JAXB may instantiate 100,000 Java objects, the schema validator processes all those nodes, and the business service performs excessive work.

**Defense:** business-aligned `maxOccurs`, **maxTotalElements** independent of XSD, business collection caps, HTTP body quotas, backpressure, and request concurrency limits.

### 3.3. Text Nodes, CDATA, and Long Unicode Strings

```xml
<ord:description xmlns:ord="urn:example:orders:v1">
    Short description text
</ord:description>
```

A description field can be replaced with massive text or CDATA having the same memory allocation effect. `CDATA` is still XML character data, never a bypass around total text quotas.

A Java `String.length()` counts **UTF-16 code units**, differing from Unicode code points and UTF-8 byte counts. Therefore:

- Use **byte quotas** to protect transport and buffers;
- Use **character quotas** to protect XML/Java processing;
- Use **code point/grapheme** limits when the contract requires user-perceived length;
- Keep definitions consistent between client and server in XSD/business rules.

### 3.4. Entity Expansion: Small XML, Huge Unpacked Content

This toy example illustrates internal entity expansion:

```xml
<?xml version="1.0"?>
<!DOCTYPE root [
    <!ENTITY word "AB">
    <!ENTITY pair "&word;&word;">
]>
<root>&pair;</root>
```

`&pair;` can expand to `ABAB` if the parser processes internal entities. **"Billion laughs"** attacks layer multiple reference levels to multiply text/nodes and exhaust memory/CPU. You do not need massive payloads to grasp the danger: the risk is the **expansion ratio**, not just input bytes.

**Priority:** for SOAP applications that do not need DTDs, **reject DOCTYPE completely**. When legacy DTDs must be supported, bound entity expansions, individual/total entity sizes, external access, and resource quotas.

### 3.5. External Entities (XXE), File Reads, and SSRF

```xml
<?xml version="1.0"?>
<!DOCTYPE order [
    <!ENTITY external SYSTEM "file:///path/to/local-file">
]>
<order>&external;</order>
```

This only illustrates **dangerous syntax**; never run it against real files. If a parser loads external entities from untrusted input, it can read local files, call unauthorized URLs (SSRF), or stall the service.

**Defense:** reject DTDs whenever possible; otherwise disable external general/parameter entities, external DTD loading, block external access via JAXP properties, and use fail-closed resolvers.

### 3.6. External Schemas, XSLT, and XInclude

Even with DTDs blocked in the main parser, other components can fetch external resources:

- `xsi:schemaLocation` in XML;
- `xs:include` / `xs:import` during schema compilation;
- `xsl:import` / `xsl:include` or `document()` in XSLT;
- `xi:include` if XInclude is enabled;
- External references in certain XML Signature/validation flows.

Hence **XXE protection on `DocumentBuilderFactory` alone is insufficient**. Every XML factory/validator/transformer in use must have its own **external resource policy**, alongside outbound network restrictions.

## 4. Designing Multi-Layered Defenses for Spring-WS

```mermaid
flowchart TD
    C["SOAP Client / External Partner"] --> P["API Gateway / Reverse Proxy"]
    P -->|"byte size, timeout, rate limit"| F["HTTP Servlet Filter / Input limit"]
    F --> M["Spring-WS SOAP Message Factory"]
    M -->|"DOCTYPE/XXE + parser quotas"| V["XML parser / XSD Validator"]
    V -->|"depth, count, lengths"| J["JAXB / EndpointAdapter"]
    J --> B["@Endpoint / Business Service"]
    B --> R["SOAP response / SOAP Fault"]
    R --> O["Output size + security checks"]
    O --> C
    P -.->|"reject"| E1["HTTP 413/4xx per transport policy"]
    M -.->|"parse failure"| E2["SOAP/HTTP error per message policy"]
    V -.->|"limit exceeded"| E3["SOAP Fault or controlled rejection"]
```

Layers must **complement**, not replace, each other:

| Layer | Controls | What It Does Not Guarantee Alone |
| --- | --- | --- |
| Reverse proxy/gateway | Request bytes, compressed/uncompressed limits per stack, connection timeouts, rate/concurrency | XML depth, JAXB object allocations |
| Servlet filter/transport | Reads at most N bytes even if chunked | Post-parse entity expansion |
| XML parser | DTD/external resources, JAXP processing limits | Business `items` totals or text fields without custom quotas |
| StAX/SAX stream counting | Depth/elements/characters/attributes in XML stream | Does not help if the SOAP factory **already built a huge tree earlier** |
| XSD validation | `minOccurs`, `maxOccurs`, `maxLength`, types, sequences | Resource quotas prior to validation |
| JAXB/endpoint logic | Post-mapping collection/field length caps | Protection before objects were allocated |
| WS-Security/XML Signature | Authentication, integrity, encryption, signed parts | Bounding total XML CPU/memory |
| Runtime/infra | Heap, CPU, pod/container memory, concurrency, thread limits | Replacing input checks at the application layer |

**Principle:** reject input as early as possible **at the layer that can accurately measure that resource**. For example, a 1 MB transport limit stops a 100 MB body before JAXB allocates anything, yet you still need independent depth/entity/element quotas to stop small malicious XML.

### 4.1. Actual Processing Sequence

```text
HTTP bytes (possibly chunked/compressed)
   -> (decompression if supported by stack, with its own quota)
   -> servlet input stream
   -> SOAP message factory / parser
   -> MessageDispatcher / EndpointMapping
   -> Interceptors (security, schema validation, ...)
   -> EndpointAdapter + JAXB
   -> @Endpoint / business
   -> SOAP response/Fault
```

`EndpointInterceptor.handleRequest` usually runs **after the SOAP message has already been parsed for mapping**. Putting all XML protections in an interceptor allows the parser/message factory to burn resources **before the interceptor ever runs**. That is a common design mistake.

### 4.2. Assign Clear Ownership for Input Limits

In an organization, clarify:

1. The gateway team owns HTTP body/concurrency limits ahead of the application.
2. The platform team configures SOAP message factories, XML parsers/JAXP providers, and external resource controls.
3. The API team authors XSDs/WSDLs with appropriate `maxOccurs`/`maxLength` facets.
4. The application team enforces collection/content quotas post-JAXB.
5. SRE/security teams test, monitor rejection rates, parse latencies, heap usage, and adjust limits as workloads evolve.

Never leave a critical limit "between two teams" without an owner and tests.

## 5. JDK JAXP Resource Limits

**Java API for XML Processing (JAXP)** provides limit properties for JDK-bundled XML processors. On modern JDKs, property names generally follow the `jdk.xml.*` naming scheme.

| JAXP System Property | What It Measures | Risk Group |
| --- | --- | --- |
| `jdk.xml.maxElementDepth` | Maximum element nesting depth | Deeply nested XML |
| `jdk.xml.elementAttributeLimit` | Max attributes on **a single element** | Elements with excessive attributes |
| `jdk.xml.maxXMLNameLimit` | XML name length, including element/attribute names and namespace prefix/URI | Extremely long names/namespaces |
| `jdk.xml.entityExpansionLimit` | Number of entity expansions | Entity expansion bombs |
| `jdk.xml.entityReplacementLimit` | Total nodes produced by entity references | Entities inflating node counts |
| `jdk.xml.totalEntitySizeLimit` | Total size of general/parameter entities | Entities producing massive text |
| `jdk.xml.maxGeneralEntitySizeLimit` | Max size of a single general entity | Oversized single entity |
| `jdk.xml.maxParameterEntitySizeLimit` | Max size of a single parameter entity | Oversized parameter entities |
| `jdk.xml.maxOccurLimit` | Schema content-model grammar complexity for `maxOccurs` | Huge XSD grammars |
| `jdk.xml.xpathExprGrpLimit` | Number of groups in an XPath expression | Complex XPath expressions |
| `jdk.xml.xpathExprOpLimit` | Number of operators in an XPath expression | Complex XPath expressions |
| `jdk.xml.xpathTotalOpLimit` | Total XPath operators in an XSLT stylesheet | Complex XSLT |

**Two common misconceptions:**

- `jdk.xml.maxOccurLimit` does **not** limit runtime `<item>` occurrences in a SOAP request; it governs complexity when building an **XSD grammar**. To cap runtime XML elements, use a dedicated counter and XSD constraints.
- `jdk.xml.maxXMLNameLimit` does **not** limit element/attribute values like `<description>...`. To cap total text or value length, use application budgets and schema validation.

### 5.1. Configuration at JVM Startup

Example configuration for **a test system**:

```bash
java \
  -Djdk.xml.maxElementDepth=64 \
  -Djdk.xml.elementAttributeLimit=64 \
  -Djdk.xml.maxXMLNameLimit=256 \
  -Djdk.xml.entityExpansionLimit=100 \
  -Djdk.xml.totalEntitySizeLimit=65536 \
  -Djdk.xml.entityReplacementLimit=10000 \
  -jar orders-soap-service.jar
```

**These numbers are illustrative examples for learning**, not mandatory defaults or production values. A SOAP Envelope carrying WS-Security Signatures, namespaces/headers, and complex JAXB payloads may require higher thresholds. Choose limits based on **real contracts, measurements, valid worst-case payloads, and available capacity**.

In JDK XML processors, a limit value **less than or equal to 0 usually means unlimited**; never pass `0` intending to "forbid entity expansion". To block DTDs/external entities, **forbid DTDs** and disable external access explicitly rather than relying on a numeric cap.

### 5.2. Configuration via Factory or JAXP Config

Depending on provider/JDK, JAXP properties can be set via **factories**, **system properties**, or a **JAXP config file**. Precedence and factory-level syntax depend on provider and version. For example, Oracle JDK documentation describes the property URI:

```text
http://www.oracle.com/xml/jaxp/properties/maxElementDepth
```

corresponding to:

```text
jdk.xml.maxElementDepth
```

**Never assume** every third-party XML processor or SAAJ provider honors those properties. When using external Xerces, Woodstox, Axiom, or another SAAJ implementation, check the **actual provider documentation** and test that XML exceeding limits is rejected.

### 5.3. Defaults Vary by Java Version and Processing Mode

JDK releases, `FEATURE_SECURE_PROCESSING` settings, and `jaxp.properties` files can yield different defaults. Therefore, never design security assuming "Java always caps entity expansions at 64,000" or "default max depth is 100" across all environments.

Proper process:

1. Identify the **JDK vendor and major/update version** running in production.
2. Identify the actual XML provider selected for DOM/SAX/StAX/JAXB/transformers.
3. Set explicit appropriate quotas and fail if required settings are unsupported.
4. Run boundary tests for every factory/message path.
5. Re-run after upgrading Spring-WS, Java, JAXB, SAAJ/AXIOM, or the WS-Security stack.

### 5.4. `FEATURE_SECURE_PROCESSING` Is Necessary but Not All-Powerful

`XMLConstants.FEATURE_SECURE_PROCESSING` instructs many JAXP factories to enable resource/feature safeguards. However:

- It does not replace **rejecting DOCTYPE**.
- It does not guarantee every external resource access is blocked across every provider.
- It does not enforce **total element counts** or **business field lengths** per contract.
- It does not bound HTTP body bytes or decompressed payloads.
- It does not replace concurrency, CPU/memory, and timeout limits.

In particular, StAX `XMLInputFactory` does not share the exact same FSP mechanism as DOM/SAX; apply corresponding StAX properties and resource limits.

### 5.5. Initialization Order Matters

When using system properties, set them at **JVM startup** before XML factories initialize to avoid provider caching issues and concurrency hazards. Never mutate `System.setProperty("jdk.xml.maxElementDepth", ...)` per request; it is process-wide state that can introduce races or alter other services in the same JVM.

When a factory supports local settings, apply factory-level config to parsers the application **actually owns**, rather than configuring a standalone parser while the framework uses a different one.

## 6. Rejecting DOCTYPE and External Resources: Primary Defense for Entity Expansion and XXE

For standard SOAP endpoints, XML messages have no valid reason to supply external DTDs. The safest policy is usually:

> **Do not accept DOCTYPE in untrusted SOAP messages.**

Forbidding DTDs simultaneously eliminates DTD-based internal and external entity exploitation. Still keep depth/element/text limits and other XML processing controls.

### 6.1. Configuring DOM `DocumentBuilderFactory`

Java 17+ example using the JDK DOM provider:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;

public final class SecureDomParser {

    private SecureDomParser() {}

    public static Document parse(InputStream xml) throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newDefaultInstance();

        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);

        // For untrusted SOAP inputs: reject DTDs.
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        // Defense-in-depth: prevent fetching external resources via parser.
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver(
            (publicId, systemId) -> {
                throw new SAXException(
                    "External XML entities are forbidden"
                );
            }
        );

        // InputStream must already be size-bounded beforehand.
        return builder.parse(xml);
    }
}
```

**Key points:**

- `newDefaultInstance()` is a Java 9+ API preferring the built-in JDK provider. In projects using another XML provider, verify feature support for that provider.
- Any `ParserConfigurationException`/`IllegalArgumentException` when setting security features/properties must **stop the application from parsing untrusted input**. Never `catch` and ignore.
- `ACCESS_EXTERNAL_DTD`/`ACCESS_EXTERNAL_SCHEMA` block external accesses during supported stages; they **do not stop an application from explicitly opening an untrusted URL as its initial input stream**.
- `setExpandEntityReferences(false)` (if used) only affects how entity references appear in the DOM; it **does not replace** forbidding DTDs/external resources.
- This only configures the parser created by this method. Spring-WS `SaajSoapMessageFactory` does not automatically switch to this parser just because a `SecureDomParser` bean exists.

### 6.2. SAX `SAXParserFactory`

When using SAX/`XMLReader` for streaming:

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.SAXParserFactory;
import org.xml.sax.InputSource;
import org.xml.sax.XMLReader;
import org.xml.sax.helpers.DefaultHandler;

public final class SecureSaxParser {

    public static void parse(InputStream input) throws Exception {
        SAXParserFactory factory =
            SAXParserFactory.newDefaultInstance();

        factory.setNamespaceAware(true);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true
        );
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );

        XMLReader reader =
            factory.newSAXParser().getXMLReader();

        reader.setEntityResolver((publicId, systemId) -> {
            throw new org.xml.sax.SAXException(
                "External XML references are denied"
            );
        });
        reader.setContentHandler(new DefaultHandler());

        reader.parse(new InputSource(input));
    }
}
```

This snippet illustrates the API; `DefaultHandler` merely demonstrates parsing and does not limit **element/text counts**. If you need structural counting in SAX, use a stateful/budgeted `ContentHandler` similar to the StAX approach in Section 8.

**Note:** calling `reader.parse(...)` directly avoids `SAXParser.parse(..., handler)` overloads that may overwrite the `EntityResolver` registered on the reader. When custom resolvers are required, test the exact code path used by the application.

### 6.3. StAX `XMLInputFactory`

StAX is well suited for streaming XML event counting, yet DTDs and external resolution must still be disabled:

```java
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import java.io.InputStream;

public final class SecureStaxFactory {

    public static XMLStreamReader newReader(InputStream input)
            throws XMLStreamException {

        XMLInputFactory factory =
            XMLInputFactory.newDefaultFactory();

        factory.setProperty(
            XMLInputFactory.IS_NAMESPACE_AWARE, true
        );
        factory.setProperty(
            XMLInputFactory.SUPPORT_DTD, false
        );
        factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false
        );
        factory.setXMLResolver(
            (publicId, systemId, baseUri, namespace) -> {
                throw new XMLStreamException(
                    "External XML references are forbidden"
                );
            }
        );
        return factory.createXMLStreamReader(input);
    }
}
```

**StAX note:** setting `SUPPORT_DTD=false` does not always cause the parser to **throw an exception upon seeing DOCTYPE**; some providers simply ignore the DTD. If policy requires **rejecting** rather than ignoring, test or explicitly detect DTD events per provider (e.g., `XMLStreamConstants.DTD`) and fail closed when encountered.

`newDefaultFactory()` prefers the built-in JDK provider on Java 9+; if Spring-WS/JAXB uses Woodstox or another provider, test how that provider handles these properties.

### 6.4. When Legacy DTDs Must Be Supported

Some older XML workflows require internal DTDs. In that case:

1. Disallow external general entities.
2. Disallow external parameter entities.
3. Disallow arbitrary external DTD loading.
4. Configure an `EntityResolver`/`XMLResolver` that rejects or maps **only approved resources**.
5. Set `entityExpansionLimit`, `totalEntitySizeLimit`, `maxGeneralEntitySizeLimit`, and `maxParameterEntitySizeLimit`.
6. Still enforce byte, depth, element count, and text length limits.
7. Block unnecessary network egress at the infrastructure layer.

Common SAX/Xerces features include:

```text
http://xml.org/sax/features/external-general-entities = false
http://xml.org/sax/features/external-parameter-entities = false
http://apache.org/xml/features/nonvalidating/load-external-dtd = false
```

**Do not** apply provider-specific feature names uniformly and swallow "not recognized" errors. Any unsupported mandatory defense must fail as a configuration error.

### 6.5. Still Block XInclude

`setXIncludeAware(false)` on DOM factories (where supported) is a separate guard. DTD/external entity controls do not mean every `xi:include` mechanism is disabled. Check whether other XML processors enable XInclude or use custom resolvers.

## 7. Secure XML Transformation and Schema Validation

In Spring-WS, XML may pass through XSLT transformers, XSD schema compilers, JAXB unmarshallers, or WS-Security canonicalization. Securing the first parser **does not guarantee** subsequent steps cannot load external resources.

### 7.1. `TransformerFactory` / XSLT

```java
import javax.xml.XMLConstants;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;

public final class SecureTransformFactory {

    public static Transformer newIdentityTransformer()
            throws Exception {

        TransformerFactory factory =
            TransformerFactory.newDefaultInstance();

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
        );

        return factory.newTransformer();
    }
}
```

Disabling external stylesheet access blocks mechanisms like `xsl:include`/`xsl:import` and certain `document()` calls from loading external resources via the processor. Even so, **never let untrusted XML input select arbitrary XSL stylesheets** and treat `FEATURE_SECURE_PROCESSING` as a complete sandbox.

An identity `Transformer` is not safe if given a `StreamSource` pointing to an untrusted URL opened earlier by the application. Constrain **initial resource access** at the application input layer.

### 7.2. `SchemaFactory` and `Validator`

```java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class SecureSchemaValidation {

    public static Validator compileValidator(
            InputStream trustedXsd) throws Exception {

        SchemaFactory factory =
            SchemaFactory.newDefaultInstance();

        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING,
            true
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );

        Schema schema = factory.newSchema(
            new StreamSource(trustedXsd)
        );
        Validator validator = schema.newValidator();

        // Defense-in-depth on the specific Validator instance.
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, ""
        );
        return validator;
    }
}
```

This assumes `trustedXsd` comes from a **packaged/application-selected resource**, never a client URL. If the XSD requires valid includes/imports, configure a strict schema catalog/`LSResourceResolver` mapping **only approved identifiers** to local resources; never disable security so the compiler can reach the internet.

**Remember:** a custom resolver set on `SchemaFactory` is **not automatically inherited by every `Validator`**. When an allowlist resolver is needed, set and verify it on the actual objects used in both compile and validate phases.

### 7.3. XML Parser and Schema Validator Are Distinct Layers

An XML input:

```xml
<ord:Order xmlns:ord="urn:example:orders:v1">
    <ord:itemCount>999999999</ord:itemCount>
</ord:Order>
```

may be completely well-formed, free of DTDs, and under byte/depth quotas. Yet it violates the business schema (e.g., `itemCount` max 1,000). **XSD validation** catches contract violations; **parser quotas** catch resource violations.

Conversely, deeply nested XML can exhaust parser resources **before** XSD validation identifies any contract error. You need both.

### 7.4. External Resources Go Beyond XXE

`ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` restrict which protocols a processor may use when loading dependencies. Allowing `https` is **not a host allowlist**; the processor can still contact unwanted HTTPS endpoints without a dedicated resolver/egress policy.

In enterprise SOAP integrations, prefer XSD/WSDL files and transforms packaged and versioned with the application. Only allow dynamic fetching when truly required, backed by resource allowlists and thorough testing.

## 8. Counting Depth, Element Count, and Length Manually with StAX

JAXP offers several resource limits, yet **there is no universal `jdk.xml.totalElementCountLimit` property** bounding total elements or total business text length across all XML providers. When explicit counts and lengths are required, implement an **application-level budget**.

StAX lets you walk XML events sequentially:

```text
START_ELEMENT  -> depth++, totalElements++
                  check attribute count / value lengths
CHARACTERS    -> increment textByDepth[depth], totalText
CDATA         -> also counts as text
END_ELEMENT   -> depth--
DTD           -> reject
ENTITY_REFERENCE -> reject (under no-entities policy)
```

Subtlety: a parser can split a single `description` field across **multiple `CHARACTERS` events**. Checking each chunk individually is insufficient; accumulate lengths across chunks.

### 8.1. A Testable XML Budget Set

Hypothetical contract example for a small SOAP request:

| Limit | Illustrative Value | Meaning |
| --- | ---: | --- |
| `maxDepth` | 32 | Maximum XML depth, including Envelope/Header/Body |
| `maxElements` | 5,000 | Total `START_ELEMENT` count across the message |
| `maxAttributesPerElement` | 32 | Attributes per single element |
| `maxAttributeValueChars` | 1,024 | Length of a single attribute value |
| `maxTotalAttributeChars` | 16,384 | Total length across all attribute values |
| `maxDirectTextCharsPerElement` | 4,096 | Accumulated direct text on each element |
| `maxTotalTextChars` | 65,536 | Total text including non-element character data |
| `maxXmlBytes` | 256 KiB | Bytes read before parsing |

**These thresholds are illustrative for learning and testing, not production defaults.** A SOAP Envelope carrying `wsse:Security`, certificates, signatures, encrypted payloads, or valid namespace attributes may require higher limits. Set budgets by measuring the largest valid payloads plus operational headroom.

### 8.2. StAX Structural Budget Enforcement Code

The example below assumes `SecureStaxFactory.newReader(...)` from Section 6.3 creates a parser with DTDs/external entities disabled. It bounds `START_ELEMENT` count, depth, attributes, and text **before constructing JAXB objects**.

```java
import java.io.InputStream;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class XmlEventBudget {

    private static final int MAX_DEPTH = 32;
    private static final long MAX_ELEMENTS = 5_000;
    private static final int MAX_ATTRIBUTES_PER_ELEMENT = 32;
    private static final int MAX_ATTR_VALUE_CHARS = 1_024;
    private static final long MAX_ALL_ATTR_CHARS = 16_384;
    private static final long MAX_DIRECT_TEXT = 4_096;
    private static final long MAX_TOTAL_TEXT = 65_536;

    private XmlEventBudget() {}

    public static void validate(InputStream boundedInput)
            throws XMLStreamException {

        XMLStreamReader xml =
            SecureStaxFactory.newReader(boundedInput);

        int depth = 0;
        long elements = 0;
        long allAttributeChars = 0;
        long allTextChars = 0;

        // Each element tracks its own direct text total;
        // consecutive CHARACTERS events are accumulated.
        long[] directText = new long[MAX_DEPTH + 1];

        try {
            while (xml.hasNext()) {
                int event = xml.next();

                switch (event) {
                    case XMLStreamConstants.START_ELEMENT -> {
                        depth++;
                        if (depth > MAX_DEPTH) {
                            reject("XML nesting depth exceeded");
                        }
                        elements++;
                        if (elements > MAX_ELEMENTS) {
                            reject("Too many XML elements");
                        }

                        directText[depth] = 0;
                        int attributes = xml.getAttributeCount();
                        if (attributes > MAX_ATTRIBUTES_PER_ELEMENT) {
                            reject("Too many attributes on an element");
                        }

                        for (int i = 0; i < attributes; i++) {
                            String value = xml.getAttributeValue(i);
                            int size = value.length();
                            if (size > MAX_ATTR_VALUE_CHARS) {
                                reject("XML attribute value too long");
                            }
                            allAttributeChars += size;
                            if (allAttributeChars >
                                    MAX_ALL_ATTR_CHARS) {
                                reject("Total attribute data too long");
                            }
                        }
                    }
                    case XMLStreamConstants.CHARACTERS,
                         XMLStreamConstants.CDATA,
                         XMLStreamConstants.SPACE -> {

                        int size = xml.getTextLength();
                        allTextChars += size;
                        if (allTextChars > MAX_TOTAL_TEXT) {
                            reject("Total XML text too long");
                        }

                        if (depth > 0) {
                            directText[depth] += size;
                            if (directText[depth] > MAX_DIRECT_TEXT) {
                                reject("XML element text too long");
                            }
                        }
                    }
                    case XMLStreamConstants.COMMENT -> {
                        allTextChars += xml.getTextLength();
                        if (allTextChars > MAX_TOTAL_TEXT) {
                            reject("XML comment/text budget exceeded");
                        }
                    }
                    case XMLStreamConstants.DTD,
                         XMLStreamConstants.ENTITY_REFERENCE -> {
                        reject("DTD or entity reference is forbidden");
                    }
                    case XMLStreamConstants.END_ELEMENT -> {
                        if (depth <= 0) {
                            reject("Unexpected XML end element");
                        }
                        directText[depth] = 0;
                        depth--;
                    }
                    default -> {
                        // Start document, processing instructions, etc.
                        // Transport byte quota remains mandatory.
                    }
                }
            }

            if (depth != 0) {
                reject("Unexpected XML nesting state");
            }
        } finally {
            xml.close();
        }
    }

    private static void reject(String reason)
            throws XMLStreamException {
        throw new XMLStreamException(reason);
    }
}
```

This uses Java 17 switch arrow syntax and requires `SecureStaxFactory` from Section 6.3. The passed `InputStream` **must already be byte-capped** and closed by the caller; `XMLStreamReader.close()` is not guaranteed to close the underlying stream across all providers.

**Limitations of this illustrative code:**

- `MAX_DIRECT_TEXT` counts direct text of each element without rolling descendant text into parents. `MAX_TOTAL_TEXT` caps the whole message.
- `COMMENT` counts toward total text; processing instructions, namespace declarations, XML names, and entity handling still require parser/JAXP/byte quotas.
- Some parsers materialize a large attribute/text string **before code checks `length()`**; byte caps and parser-specific limits must still operate earlier.
- The event counter does not verify **SOAP Envelope QName**, single Body rules, Header semantics, schemas, or authorization. Those are separate checks.
- This code does not stop a service that already parsed via **SAAJ/DOM before calling this method**. It prevents object materialization **only if it genuinely runs ahead of heavy parsers on the same input**.

### 8.3. Why Track an Array Indexed by Depth?

Given XML:

```xml
<root>
    <description>abc<![CDATA[def]]>ghi</description>
    <description>jkl</description>
</root>
```

The first `description` value may arrive as separate events `abc`, `def`, and `ghi`. Total direct text is 9 characters, not "largest event = 3". `directText[depth]` resets on element entry/exit to accumulate text **for the currently open element**.

When parent-level text is interleaved with child elements, keeping the parent's count at its depth slot preserves accurate direct-text accounting across the parent element's lifetime.

### 8.4. Text Length vs Code Points

`xml.getTextLength()` typically returns the `char` count in `XMLStreamReader`'s buffer, i.e., **UTF-16 code units** in Java. If the business contract measures Unicode code points, measure separately and test characters outside the Basic Multilingual Plane.

For security quotas, `char`-based limits still effectively cap allocation; for XSD `maxLength` contracts, verify schema/type and JAXB provider semantics.

### 8.5. Do Not Add a Counter After the Parser Already Allocated Memory

Wrong:

```text
Servlet receives 10 MB XML
    -> SAAJ creates complete DOM in heap
    -> @Endpoint or interceptor walks DOM and counts elements
    -> rejects at 5,001st element
```

By the time counting rejects the request, the DOM memory cost has **already been paid**.

Better:

```text
Transport byte cap
    -> hardened XML parser with intrinsic limits
    -> stream event count before expensive object materialization
    -> JAXB / endpoint
```

If the Spring-WS message factory architecture prevents inserting event counting before tree creation, prioritize **factory/provider and transport limits**, or a proper ingestion pipeline, rather than claiming an `EndpointInterceptor` provides early protection.

## 9. Transport Byte Limits: Stopping Huge Payloads Before the XML Parser

### 9.1. `Content-Length` Is Not Enough

An HTTP request might send `Content-Length: 10485760`, or use **chunked transfer encoding** without a usable `Content-Length`. Therefore:

- Reject early if `Content-Length` exceeds the quota.
- Still **count bytes actually read** from the request body.
- Enforce a separate limit **after decompression** if HTTP compression is enabled.
- Never buffer the entire request unbounded before checking size.

### 9.2. An `InputStream` Wrapper That Bounds Bytes Read

The following Java snippet illustrates byte capping **at the start of parsing**:

```java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

public final class ByteLimitInputStream extends FilterInputStream {

    private final long maxBytes;
    private long consumed;

    public ByteLimitInputStream(InputStream source, long maxBytes) {
        super(source);
        if (maxBytes < 1) {
            throw new IllegalArgumentException(
                "maxBytes must be positive"
            );
        }
        this.maxBytes = maxBytes;
    }

    @Override
    public int read() throws IOException {
        int value = super.read();
        if (value != -1) {
            account(1);
        }
        return value;
    }

    @Override
    public int read(byte[] buffer, int offset, int length)
            throws IOException {
        int read = super.read(buffer, offset, length);
        if (read > 0) {
            account(read);
        }
        return read;
    }

    @Override
    public long skip(long requested) throws IOException {
        // Do not let skip() bypass the byte counter.
        byte[] scratch = new byte[4096];
        long skipped = 0;
        while (skipped < requested) {
            int count = read(
                scratch, 0,
                (int) Math.min(scratch.length, requested - skipped)
            );
            if (count == -1) {
                break;
            }
            skipped += count;
        }
        return skipped;
    }

    @Override
    public boolean markSupported() {
        return false;
    }

    @Override
    public void mark(int readlimit) {
        // mark/reset is not supported.
    }

    @Override
    public void reset() throws IOException {
        throw new IOException("reset is not supported");
    }

    private void account(int amount) throws IOException {
        if (amount > maxBytes - consumed) {
            throw new IOException("SOAP input byte quota exceeded");
        }
        consumed += amount;
    }
}
```

Usage example:

```java
try (InputStream raw = source.openStream();
     InputStream limited =
         new ByteLimitInputStream(raw, 256 * 1024)) {

    XmlEventBudget.validate(limited);
}
```

`source.openStream()` here represents **an application-trusted/selected input source**, never an arbitrary client-supplied URL; the classes from the previous two sections must exist. This is an **input-scan demo**, not drop-in code for `MessageDispatcherServlet`.

**Important:** if the scan result is not coupled with passing the exact same checked payload to Spring-WS, Spring-WS's parser may still read another stream or re-parse with an insecure configuration. Do not treat an isolated scan demo as hardening the real message factory. Implement a pipeline with clear ownership and test end-to-end.

### 9.3. A Subtle Detail of Byte Wrappers

The wrapper may need to read the **first over-quota byte** to detect remaining input, then throw `IOException` without returning that byte to the parser. This is appropriate for **bounding accepted data**, even though total network bytes consumed may slightly exceed the quota.

If a parser relies on `mark/reset` or other wrappers, this API may not fit directly. In servlets, use a container-compatible `HttpServletRequestWrapper`/`ServletInputStream` supporting async semantics, or configure limits at the connector/proxy. Never force this `InputStream` into servlet APIs without integration testing.

### 9.4. Limits at Reverse Proxy and Servlet

A solid deployment typically layers:

```text
Reverse proxy / gateway:
  max request body bytes
  max headers / header count
  request timeout / idle timeout
  rate limit / concurrency cap
  compressed/decompressed request policy

Spring servlet:
  early Content-Length check
  streaming input byte count
  reject oversized chunked body

XML stack:
  DTD/XXE restrictions
  depth/entity/attribute/name limits
  total elements/text counters
```

Multipart handlers' "max upload size" does not automatically apply to **raw XML SOAP POST requests**. Verify actual endpoint mappings and content types.

### 9.5. Watch Out for Compressed SOAP Payloads

An HTTP request with `Content-Encoding: gzip` or a compressed attachment can be small on the wire yet huge after decompression. When infrastructure performs automatic decompression:

- Enforce byte limits both **before decompression** and **after decompression** wherever possible.
- Bound expansion ratios, CPU, and timeouts.
- Set separate quotas for attachments, MTOM/XOP, and data outside the SOAP Body.
- Never rely solely on the `Content-Length` of compressed bytes.

SOAP `MTOM` can carry large binary parts; a quota on XML elements in the Envelope **does not bound attachment bytes**.

## 10. Structural Limits Must Apply to the Actual Spring-WS Message Factory

In Spring-WS, `WebServiceMessageFactory` determines how XML/SOAP is constructed from an input stream. Implementations may rely on **SAAJ** or **AXIOM/StAX** depending on version and dependencies.

### 10.1. `SaajSoapMessageFactory` and the DOM Memory Model

SAAJ generally uses a DOM-like in-memory object model. Reading the SOAP Envelope can materialize the tree **in memory** before endpoint interceptors or JAXB methods run.

```text
HTTP input
   -> SAAJ message factory parses/builds SOAP message
   -> MessageDispatcher maps endpoint
   -> EndpointInterceptor.handleRequest
   -> EndpointAdapter/JAXB
```

To bound depth/expansion **before** SAAJ constructs a huge tree, you must control the parser/provider SAAJ **actually uses**, paired with an HTTP byte cap. Defining a standalone hardened `DocumentBuilderFactory` bean **does not prove SAAJ uses it**.

Do not expect `PayloadValidatingInterceptor` to rescue the application from an XML bomb that already exhausted heap while building the SOAP message.

### 10.2. `AxiomSoapMessageFactory` and Streaming

AXIOM is based on StAX and can handle certain streaming workloads more efficiently; caching/streaming options depend on the Spring-WS version. However:

- Streaming does not automatically forbid DTD/XXE.
- Streaming does not automatically enforce application `maxTotalElements` or text quotas.
- Read-once payloads can conflict with logging, validation, or security interceptors needing multiple reads.
- WS-Security may require building/transforming the XML tree, incurring significant memory/CPU cost.

Thus, streaming is an **architectural optimization that supports limits**, not a complete security toggle. Test with real SOAP operations, especially when WS-Security/MTOM are enabled.

### 10.3. JAXB Unmarshallers Can Spawn Their Own Parsers

If the application directly calls:

```java
unmarshaller.unmarshal(new StreamSource(untrustedInput));
```

depending on the JAXB provider and source type, the implementation may instantiate its own parser. To enforce parser policy, where appropriate **supply a hardened `XMLStreamReader`**:

```java
XMLStreamReader reader =
    SecureStaxFactory.newReader(limitedInput);

try {
    Object value = jaxbUnmarshaller.unmarshal(reader);
    // Check JAXB root/type and business limits.
} finally {
    reader.close();
}
```

Here `jaxbUnmarshaller` is `jakarta.xml.bind.Unmarshaller` (or `javax` per stack), and `limitedInput` is a byte-capped stream. To count structure in a **single pass**, place a quota-enforcing `StreamReaderDelegate`/`XMLFilter` on the parser pipeline JAXB actually reads, rather than scanning once and passing an exhausted reader.

### 10.4. Avoid Reading an XML Stream Twice Without Understanding the Cost

```text
Byte stream
  -> scan entire XML (StAX), buffer bytes
  -> re-parse entire XML (SAAJ/JAXB)
```

This approach can require large buffers, double CPU cost, and create risk if the two passes use different parser security settings. It may work for use cases with **small bounded input buffers**, but should not automatically be assumed optimal.

For larger data, build **a single hardened streaming pipeline** or cap inputs small enough at transport so provider/parser intrinsic quotas hold. Measure memory and latency under load.

### 10.5. Inspect the Actual Runtime Provider

When debugging security settings, log safe metadata:

```text
javaVersion       = 21.x (example)
soapFactoryClass  = org.springframework.ws.soap.saaj.SaajSoapMessageFactory
xmlProvider       = JDK default / selected provider
parserQuotas      = applied and tested
requestByteCap    = configured and tested
```

Never log private keys, credentials, or raw SOAP messages. If a container or dependency introduces a different XML provider at deployment time, limit behavior can change; regression tests must verify runtime behavior rather than config files alone.

## 11. XSD Contracts: Business Limits Complement Parser Budgets

In **contract-first** Spring-WS, XSD/WSDL defines data types, element counts, and field lengths. Parser limits must still run **before schema validation**, because XML can exhaust resources before XSD detects an error.

### 11.1. Example Order XSD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="64"/>
            <xs:pattern value="ORD-[A-Z0-9-]+"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="SkuType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="40"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="QuantityType">
        <xs:restriction base="xs:positiveInteger">
            <xs:maxInclusive value="1000"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="OrderLineType">
        <xs:sequence>
            <xs:element name="sku" type="ord:SkuType"/>
            <xs:element name="quantity" type="ord:QuantityType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="SubmitOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="ord:OrderIdType"/>
            <xs:element name="item"
                        type="ord:OrderLineType"
                        minOccurs="1" maxOccurs="100"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="SubmitOrderRequest"
                type="ord:SubmitOrderRequestType"/>
</xs:schema>
```

The contract specifies `orderId` 1–64 characters, `sku` 1–40 characters, `quantity` 1–1,000, and up to 100 `item` entries per request. Yet **JAXB does not necessarily enforce all facets unless schema validation is enabled**.

### 11.2. XSD Does Not Replace All Quotas

| XSD Constraint | Protects | Does Not Protect Alone |
| --- | --- | --- |
| `xs:maxLength` | Value length for that typed field | Input bytes, total Envelope text, pre-validation parser memory |
| `xs:maxOccurs` | Element count at one position in content model | Total SOAP Header/Body elements and parser CPU |
| `xs:pattern` | Field format | Overly complex regexes, XXE, XML depth |
| `xs:sequence`/`xs:choice` | Payload structure | Parser/transport limits |
| `xs:any` | Extensibility when permitted | Extension XML quotas if policy is missing |

A schema using `xs:any` or `maxOccurs="unbounded"` more broadly than necessary widens the attack surface. If business rules allow only 100 order lines, express that limit in the contract.

### 11.3. Validation Typically Runs After the SOAP Message Factory

Spring-WS `PayloadValidatingInterceptor` validates requests against an XSD **when configured**, yet:

```text
HTTP -> MessageFactory parses SOAP -> EndpointMapping
     -> PayloadValidatingInterceptor -> JAXB -> @Endpoint
```

Thus the parser may already build the SOAP message before the interceptor rejects `maxLength` or `maxOccurs`. Enforce byte/DTD/element-depth caps in **earlier layers**.

### 11.4. SOAP Headers Must Also Be Bounded

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1">
    <meta:CorrelationId>corr-42</meta:CorrelationId>
</soap:Header>
```

Even with a schema-valid Body, thousands of header blocks or an oversized `CorrelationId` can consume resources. Bound header block counts, total elements/bytes, attribute/text lengths, verify QNames/cardinality, and validate IDs before logging.

### 11.5. XML Schema Length and Unicode

Length facets depend on the XML Schema datatype and do not always equal UTF-8 byte counts or Java `String.length()` (UTF-16 code units). For multi-byte Unicode data, separately test **wire byte quotas**, **XML text budgets**, and **semantic XSD `maxLength`**.

## 12. WS-Security, XML Signature, and XML Encryption Also Need Quotas

A SOAP request using WS-Security can be larger than the business payload because of:

- `wsse:Security` containing Base64 tokens/certificates;
- `ds:Signature`, `ds:Reference`, and `ds:Transforms`;
- `wsu:Timestamp` and security token references;
- `xenc:EncryptedData` and decrypted XML;
- MTOM/XOP binary attachments or MIME parts.

### 12.1. Do Not Bound Only the SOAP Body

```text
Whole SOAP Envelope:
    bytes, depth, element count, total text, attributes

SOAP Body:
    XSD constraints, business item count

Security Header:
    token/signature/certificate limits, signed parts,
    trust, timestamp, replay policy

Attachments:
    independent byte/count/decompression quotas
```

`MAX_DIRECT_TEXT=4096` in Section 8's example **may be too low** for a valid Base64 certificate. Never copy illustrative thresholds into production without measuring real headers and worst-case valid messages.

### 12.2. Signatures Do Not Automatically Protect the Parser

XML Signature proves integrity of **the signed parts** once verification succeeds. It does not automatically:

- Block entity expansion/XXE in the parser.
- Cap CPU cost of reference transforms/canonicalization.
- Block thousands of unsigned elements outside signature scope.
- Guarantee all SOAP Headers are protected.
- Prevent XML Signature Wrapping or ID ambiguity.

When using WSS4J, restrict allowed algorithms/transforms, references, and external resource access, and check signed-parts coverage per policy. Parsers must still reject malicious XML **before expensive signature processing**.

### 12.3. XML Encryption Needs Post-Decryption Plaintext Limits

`xenc:EncryptedData` hides the underlying XML structure. After decryption, JAXB/validators may see deep XML, excessive elements, or huge text. Therefore, bounding ciphertext/transport bytes **does not replace** decrypted XML quotas at the plaintext-reading layer.

### 12.4. Security Interceptors Are Not the First Anti-XML-Bomb Layer

`Wss4jSecurityInterceptor` typically runs **after the SOAP message factory parsed enough input to dispatch**. If SAAJ constructs a DOM first, an XML bomb can exhaust resources before the security interceptor runs. Design WS-Security verification and XML parser hardening independently.

### 12.5. TLS/mTLS Does Not Bound XML Structure

TLS certificates authenticate peers and protect transport connections, yet an authenticated client can still send oversized XML due to bugs or compromise. **Authentication does not replace quotas.**

## 13. When Quotas Are Exceeded: SOAP Faults, HTTP Errors, and Safe Handling

An XML input may be rejected before or after Spring-WS builds a SOAP message:

| Detection Layer | Example | Appropriate Response |
| --- | --- | --- |
| Gateway/HTTP input | Request body exceeds byte cap | HTTP 413 or transport-policy rejection |
| TLS/proxy | Handshake failure, rate limit | Connection/HTTP error; SOAP Fault not required |
| XML parser | Forbidden DOCTYPE, depth/entity limit exceeded | Controlled parse/transport error; may not produce a SOAP Fault |
| SOAP processing with valid message | SOAP validation/processing violation | Sender/Client SOAP Fault if runtime can build a message |
| XSD validation interceptor | `maxOccurs`/`maxLength` contract violation | SOAP validation Fault per service policy |
| Business endpoint | Parsed data exceeds business quota | Public business Fault/rejection per contract |

### 13.1. Do Not Promise Every Parser Error Becomes a SOAP Fault

If the parser cannot construct a valid Envelope, Spring-WS may not even have a `SoapMessage` to write `soap:Fault` into. Returning HTTP 400/413 or closing the connection is better than emitting malformed XML fragments.

**SOAP 1.1** uses Fault codes `Client`/`Server`. **SOAP 1.2** uses `Sender`/`Receiver` with `Code`/`Reason`/`Detail`. Never embed a SOAP 1.2 Fault inside a SOAP 1.1 Envelope.

### 13.2. Example Public SOAP Fault

Illustrative SOAP 1.1 Fault when an XML request violates policy:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>XML request was not accepted</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

This is an **illustrative public policy**, not the automatic output of every JAXP parser or `PayloadValidatingInterceptor`. If the contract defines an XSD Fault Detail, include a **stable error code and safe requestId**; never expose stack traces, parser implementations, filesystem paths, or partner-supplied raw XML.

### 13.3. Never Swallow Parser Exceptions and Proceed to Business Logic

Anti-pattern:

```java
try {
    validateXml(input);
} catch (Exception ignored) {
    // Never continue processing a request that failed security policy.
}
processOrder(input);
```

If a security property is unsupported, XML is too deep, or DOCTYPE appears, **fail closed** per policy. Never invoke business logic with a partial SOAP object after a parse failure.

### 13.4. Do Not Log Rejected Raw XML Verbatim

```java
// Anti-pattern: can copy massive XML and leak tokens/PII.
logger.warn("SOAP input rejected: {}", rawSoapXml);
```

A 10 MB input turns into huge logs and adds memory/I/O pressure. Log **filtered metadata** instead:

```text
event=SOAP_XML_LIMIT_EXCEEDED
requestId=req-42
limitType=TOTAL_TEXT
limitValue=65536
operation=SubmitOrder
soapVersion=1.1
bytesReceived=...
```

Never write `wsse:Security`, Bearer tokens, passwords, private keys, SOAP Bodies containing PII, or full parser exception messages to public logs. Detailed exception info belongs only in restricted internal logs after proper redaction.

### 13.5. Do Not Try to Build a Fault After JVM Exhaustion

`OutOfMemoryError` or `StackOverflowError` can cause Fault serialization itself to fail. Never `catch (Throwable)` to swallow those errors and keep processing requests. The goal must be **rejecting before overload**, paired with process/container memory limits, concurrency quotas, and health monitoring.

## 14. Logging, Metrics, and Alerting by Quota Group

### 14.1. Recommended Metrics to Track

| Metric (Suggested Name) | Purpose | Notes |
| --- | --- | --- |
| `soap_xml_rejections_total{reason}` | Rejection rate by XML budget | Keep `reason` labels a small fixed set |
| `soap_xml_parse_duration_seconds` | Parser latency | Correlate with CPU/GC/active requests |
| `soap_xml_max_depth` | Actual depth of accepted messages | Tune thresholds from valid traffic |
| `soap_xml_elements` | Parsed XML element count | Reject before exceeding cap |
| `soap_xml_text_chars` | Total text processed | Never log raw text |
| `soap_payload_bytes` | Request/response bytes | Separate compressed/decompressed where applicable |
| `soap_active_requests` | Concurrency level | Combine with rate limits/backpressure |
| `jvm_memory_used_bytes` | Heap pressure | Pair with GC pauses/throttling |
| `soap_security_failures_total{type}` | WS-Security failure trends | Never use user ID as a label |

These are **metric suggestions**, not built-in Spring-WS metric names.

### 14.2. One End-to-End Request ID

In an integration, an HTTP trace ID, SOAP `CorrelationId`, and WS-Addressing `MessageID` may coexist and differ. Use a service-generated/validated internal ID to correlate logs across:

```text
Gateway -> Servlet -> SOAP parser -> Interceptor -> Business
                                -> SOAP Fault/response
```

Restrict characters/length on client-supplied IDs to prevent log injection. Clean up MDC/thread-locals after every request, including pre-dispatcher rejections.

### 14.3. Alert on Patterns Rather Than Isolated Errors

Example:

```text
soap_xml_rejections_total{reason="MAX_DEPTH"} spikes
soap_xml_parse_duration_seconds p99 rises
soap_active_requests rises
GC pressure and heap usage rise
```

This pattern can signal malicious input, a misconfigured partner, or a too-tight quota. Investigate using verified partner and environment context rather than jumping to conclusions from one isolated request.

### 14.4. Parser Diagnostics Can Include Caller-Controlled Data

A `SAXParseException` or JAXB mapping exception may embed paths, XML snippets, schema locations, or caller data. Emit stable error categories:

```text
DTD_FORBIDDEN
MAX_DEPTH_EXCEEDED
MAX_ELEMENTS_EXCEEDED
ATTRIBUTE_LIMIT_EXCEEDED
TEXT_LIMIT_EXCEEDED
TOTAL_ENTITY_SIZE_EXCEEDED
EXTERNAL_ACCESS_DENIED
```

Never return raw exception messages in SOAP Faults or put raw inputs into metric labels.

## 15. Unit Testing Limits with Small, Safe Inputs

To verify quotas, **you do not need a giant real XML bomb**. Construct inputs just below, exactly at, and one unit above a demo threshold to verify parser/rejection behavior.

### 15.1. Testing Byte Quotas

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

class ByteLimitInputStreamTest {

    @Test
    void rejectsTheFirstByteBeyondLimit() throws Exception {
        byte[] data = "12345678901".getBytes(
            StandardCharsets.UTF_8
        );

        try (InputStream limited = new ByteLimitInputStream(
                new ByteArrayInputStream(data), 10)) {

            assertThrows(IOException.class, () -> {
                while (limited.read() != -1) {
                    // Intentionally read through to hit the 11th byte.
                }
            });
        }
    }

    @Test
    void acceptsExactlyTheLimit() throws Exception {
        byte[] data = "1234567890".getBytes(
            StandardCharsets.UTF_8
        );

        try (InputStream limited = new ByteLimitInputStream(
                new ByteArrayInputStream(data), 10)) {
            assertArrayEquals(data, limited.readAllBytes());
        }
    }
}
```

This code uses the helper from Section 9 and JUnit 5. The first test confirms **the 11th byte is rejected** when the cap is 10; the second confirms the exact boundary is accepted.

### 15.2. Testing Depth Budgets

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import javax.xml.stream.XMLStreamException;
import static org.junit.jupiter.api.Assertions.*;

class XmlEventBudgetTest {

    private static void validate(String xml) throws Exception {
        try (var stream = new ByteArrayInputStream(
                xml.getBytes(StandardCharsets.UTF_8))) {
            XmlEventBudget.validate(stream);
        }
    }

    @org.junit.jupiter.api.Test
    void rejectsElementDeeperThan32() {
        String xml = "<a>".repeat(33) + "</a>".repeat(33);
        assertThrows(XMLStreamException.class, () -> validate(xml));
    }

    @org.junit.jupiter.api.Test
    void acceptsDepthAt32() {
        String xml = "<a>".repeat(32) + "</a>".repeat(32);
        assertDoesNotThrow(() -> validate(xml));
    }
}
```

This test uses `XmlEventBudget` from Section 8 (`MAX_DEPTH=32`) and `SecureStaxFactory` from Section 6. It is a Java 17+ demo that requires the real classes to compile.

### 15.3. Testing Total Elements, Not Just Depth

```java
String wideXml =
    "<root>" + "<item/>".repeat(5_000) + "</root>";

// root + 5,000 items = 5,001 elements; cap is 5,000.
assertThrows(
    XMLStreamException.class,
    () -> validate(wideXml)
);
```

This assertion snippet belongs **inside the test class from Section 15.2**, not as a standalone class. It proves shallow wide XML with excessive elements is still blocked.

### 15.4. Testing Text Split Across Multiple Events

```xml
<root>
    <description>abc<![CDATA[def]]>ghi</description>
</root>
```

A parser may emit multiple text chunks. Using a low test-specific budget, assert that **total direct text** on `description` is checked rather than comparing `MAX_DIRECT_TEXT` per chunk. Similarly, test an element whose text segments are interspersed with comments or child elements.

### 15.5. Testing Forbidden DOCTYPE

With the hardened DOM parser from Section 6.1:

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

String tinyDtd = """
    <?xml version="1.0"?>
    <!DOCTYPE root [<!ENTITY hi "hello">]>
    <root>&hi;</root>
    """;

assertThrows(
    Exception.class,
    () -> SecureDomParser.parse(
        new ByteArrayInputStream(
            tinyDtd.getBytes(StandardCharsets.UTF_8)
        )
    )
);
```

This snippet belongs **inside a test method**, using a tiny payload to verify DOCTYPE blocking. No real "billion laughs" payload is needed. In StAX, `SUPPORT_DTD=false` may **ignore** DOCTYPE instead of throwing; if policy mandates outright rejection, test your **actual provider's behavior** and enforce fail-closed handling.

### 15.6. Testing Unsupported Security Features

When an XML provider throws because `disallow-doctype-decl` or `ACCESS_EXTERNAL_DTD` is unsupported, tests must verify this triggers a **startup/config failure**, never silently continuing to parse. Test with the exact provider, classpath, and JDK image used in production.

## 16. Testing Across Spring-WS, HTTP, and Real Runtime Layers

A unit test calling `SecureDomParser.parse(...)` directly only proves **that parser** is securely configured. It does **not** prove:

- Spring-WS `SaajSoapMessageFactory` uses the same provider/settings.
- A servlet filter enforces byte caps before parsing.
- Proxies handle chunked/compressed bodies properly.
- JAXB or WS-Security does not create another parser with weaker limits.
- SOAP attachments are bounded.
- Requests are rejected **before business services cause side effects**.

### 16.1. Distinct Test Categories

| Test | Verification Scope | What It Does Not Verify |
| --- | --- | --- |
| `XmlEventBudget` unit test | Counter and selected StAX settings | Servlet, SAAJ, gateway, TLS |
| `SecureDomParser` unit test | DOM DTD rejection | Parser used by Spring-WS |
| `MockWebServiceClient` | Spring-WS dispatcher, endpoints, interceptors | HTTP transport limits or real server request readers |
| HTTP integration test | Servlet, message factory, parser, response policy | External proxies/CDNs unless deployed in test |
| Gateway end-to-end test | Proxy → servlet → SOAP stack | Arbitrary external partner implementations |
| Load/concurrency test | Memory/CPU/latency under concurrent requests | Schema/security correctness |

Many `MockWebServiceClient` tests submit XML via `withPayload`, building payload sources directly and **bypassing HTTP byte reading**. To verify oversized HTTP inputs before the SOAP parser, run tests through a real HTTP layer.

### 16.2. Minimal SOAP Request over HTTP

Suppose the test service runs at `http://localhost:8080/ws` and exposes `SubmitOrderRequest`. Save `submit-order.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:SubmitOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
            <ord:item>
                <ord:sku>A001</ord:sku>
                <ord:quantity>2</ord:quantity>
            </ord:item>
        </ord:SubmitOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Send a SOAP 1.1 request:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:SubmitOrder"' \
  --data-binary @submit-order.xml
```

`localhost:8080` and `SOAPAction` are **assumptions**; you need a running local sandbox service and the real URL/action from its WSDL. On Windows PowerShell, use `curl.exe` and adjust quoting/line continuations. This command verifies only the happy path, not security.

### 16.3. HTTP Negative Test Suite

| Test ID | Input / Condition | Expectation |
| --- | --- | --- |
| HTTP-01 | Valid SOAP under all quotas | Succeeds, endpoint executes once |
| HTTP-02 | Body bytes **equal** to cap | Not rejected *solely* by byte limit (if XML is valid) |
| HTTP-03 | Body bytes **exceed** cap by 1 byte | Rejected, business logic never runs |
| HTTP-04 | Chunked body exceeding cap, no `Content-Length` | Still rejected once bytes read exceed quota |
| HTTP-05 | SOAP XML with small DOCTYPE | Rejected or unhandled per explicit policy |
| HTTP-06 | Depth = max, schema-valid | Not rejected *solely* for depth |
| HTTP-07 | Depth = max + 1 | Rejected before business processing |
| HTTP-08 | Width exceeding total element count | Rejected despite shallow depth |
| HTTP-09 | One oversized attribute value | Rejected per policy |
| HTTP-10 | Total text exceeding cap across fields | Rejected even though each field is small |
| HTTP-11 | Huge XML Header with tiny Body | Caught by whole-Envelope budget |
| HTTP-12 | XSD `maxOccurs`=100 with 101 items | Rejected by schema/business validation |
| HTTP-13 | SOAP 1.2 Envelope against SOAP 1.1-only stack | Clear version/protocol failure |
| HTTP-14 | Small gzip body expanding past cap | Enforced by decompression policy if supported |
| HTTP-15 | MTOM attachment exceeding quota | Bounded by attachment policy |
| HTTP-16 | Valid signed SOAP message near limits | Not falsely rejected due to WS-Security headers |
| HTTP-17 | Encrypted payload large after decryption | Caught by plaintext quota where applicable |
| HTTP-18 | Many concurrent requests near quota | CPU/heap/thread limits stay stable |
| HTTP-19 | Malformed XML (incomplete SOAP Envelope) | Does not emit invalid SOAP Fault |
| HTTP-20 | Limit error occurs | Response/logs leak no raw request/tokens/stack trace |

### 16.4. Test More Than HTTP Status

For side-effecting operations like `CancelOrder` or `SubmitOrder`, every rejection test should assert:

```text
Input exceeds quota
    -> OrderService.submit(...) not called
    -> No database/message queue writes
    -> No outbound dependent SOAP/REST calls
    -> Policy-compliant response (SOAP Fault or HTTP rejection)
    -> requestId/limit reason recorded in safe internal logs
```

Asserting only HTTP 413/400 while the backend partially executed still fails safety requirements. Use business mocks/spies in integration tests to prove **zero side effects**.

### 16.5. Test on the Real Provider and Dependency Versions

A test using `DocumentBuilderFactory.newDefaultInstance()` can pass while production uses a different SAAJ provider. Before release:

1. Run on the exact production Docker image, JDK vendor, and version.
2. Log which XML provider/SAAJ implementation the classpath actually resolves.
3. Run tests through `MessageDispatcherServlet` and the real SOAP message factory.
4. Re-run after upgrading Spring-WS, JDK, JAXB, WSS4J, or the servlet container.
5. Never just unit test flags; prove over-limit inputs **are actually rejected**.

### 16.6. Performance Testing with Moderate Payloads

In a sandbox, pick **finite, safe** fixtures: 10/100/1,000 elements, depth 8/16/32, text 1/4/16 KiB, scaling within defined bounds. Monitor:

- request latency p50/p95/p99;
- CPU %, memory/GC, active threads;
- parser-limit rejection counts;
- failure rate of valid requests;
- overhead from WS-Security signing/verification and XSD validation.

You do not need gigabyte payloads or real "billion laughs" to verify guards. Testing at `max` and `max+1` is repeatable and far safer.

### 16.7. Post-Parser XSD Tests Do Not Replace Parser Tests

Sending 101 `item` elements and seeing `maxOccurs=100` reject it proves **schema validation works**. It does not prove DTDs are forbidden, body bytes are bounded, or the parser rejects 2,000 nested XML levels.

A complete test suite needs **dedicated assertions** for each guard layer.

## 17. Diagnosing Common XML Processing Security Failures

| Symptom | Possible Cause | Where to Investigate |
| --- | --- | --- |
| FSP enabled yet XXE still loads files | DOCTYPE/external entities not disabled, or different parser used | Harden exact provider, test DTD/external resolution |
| DOM unit tests pass yet SOAP requests OOM | SAAJ parses with another provider before interceptors | Check message factory, JAXP limits, transport bytes |
| Deep XML rejected in tests but not production | Test runs different parser or JVM properties ineffective | Check runtime JDK/provider and integration path |
| Excessive sibling `item` elements slip through | Only `maxElementDepth` configured | Add total element counter and XSD `maxOccurs` |
| 1 MB attribute value still accepted | Only `elementAttributeLimit` (counts attributes) set | Add per-value/total attribute length and byte caps |
| Long text passes when each event is under limit | Checked individual `CHARACTERS` chunks only | Accumulate text per element and across whole message |
| `maxXMLNameLimit` fails to stop long text | Property limits **XML names**, not text content | Use application text budget / XSD `maxLength` |
| `maxOccurLimit` fails to stop 10,000 items | Governs XSD grammar complexity, not runtime element count | Use `maxOccurs` + total elements budget |
| StAX silently ignores DTD without error | `SUPPORT_DTD=false` may ignore rather than throw | Test provider, enforce fail-closed DTD policy |
| Parser blocks external entities yet XSLT fetches URL | Transformer not hardened | Set `ACCESS_EXTERNAL_STYLESHEET` and trusted stylesheets/resolvers |
| XSD compiler reaches the internet | `xs:import`/`xs:include` fetched remotely | Set `ACCESS_EXTERNAL_SCHEMA=""` and strict local catalog |
| XML under byte cap still spikes CPU | Depth, XPath, signature transforms, or complex schema | Check structural budgets / algorithm limits |
| Small gzip body balloons after decompression | Only compressed bytes capped | Cap post-decompression size, ratio/CPU |
| SOAP attachment fills disk | Only XML Envelope capped, not MIME/MTOM | Enforce attachment count/bytes/storage quotas |
| Rejected XML bloats logs | Logging raw XML/exceptions | Log filtered metadata, truncate/redact |
| SOAP client gets HTML HTTP 413 instead of Fault | Proxy rejected before SOAP parser | Distinguish HTTP transport errors from SOAP Faults |
| Client sees parse exception with no server request log | Failure happened before dispatcher/interceptors | Check gateway/servlet/parser logs and tracing |
| Security property exception caught and ignored | App continues parsing with defaults | Fail startup / reject requests when guard is unsupported |
| Signed SOAP response fails after filter | Interceptor mutated XML after signing | Check security order / signed parts |
| Valid WS-Security request rejected by text cap | Demo budget too small for Base64 token | Measure and tune for worst-case valid messages |
| Parser-limit errors spike after Java upgrade | Defaults/provider behavior changed | Regression tests, explicit quotas, release notes |

### 17.1. Layered Diagnostic Flow

```text
1. Did the request reach gateway/servlet?
    |-- no  -> DNS/TLS/proxy/security filter
    |-- yes
2. Did body bytes / chunked / decompressed size exceed quota?
    |-- yes -> HTTP/input limit
    |-- no
3. Did XML provider reject DTD/external resources?
    |-- fail -> parser security settings
    |-- pass
4. Were depth/elements/attrs/text measured before object materialization?
    |-- no  -> missing guard at right stage
    |-- yes
5. Are SOAP version / Envelope QName valid?
    |-- no  -> SOAP protocol
    |-- yes
6. Did XSD/JAXB validate Body contract?
    |-- no  -> schema/adapter
    |-- yes
7. Did WS-Security/authorization/business limits pass?
    |-- no  -> security/business policy
    |-- yes -> invoke endpoint
```

Diagnosing by the **first failing gate** prevents confusing XML parser errors with business SOAP Faults or HTTP proxy rejections.

### 17.2. Common Wrong Fixes

- **Wrong:** increasing heap to accept arbitrarily deep XML. **Right:** set depth/element/text budgets, then size heap for valid workloads.
- **Wrong:** enabling only `FEATURE_SECURE_PROCESSING` and declaring XXE solved. **Right:** forbid DTDs, disable external access, and test the provider.
- **Wrong:** relying on XSD `maxOccurs` and dropping byte caps. **Right:** schema and transport quotas complement each other.
- **Wrong:** logging raw rejected SOAP XML for debugging. **Right:** log IDs, limit reasons/counters, and filtered metadata.
- **Wrong:** adding an interceptor **after SAAJ** and calling it pre-parse protection. **Right:** harden parsers/message factories and transport upfront.
- **Wrong:** disabling validation so a legacy partner can send larger payloads. **Right:** negotiate contract updates with clear versioning and budgets.
- **Wrong:** allowing `https` in `ACCESS_EXTERNAL_SCHEMA` and treating it as a host allowlist. **Right:** use strict resolvers/catalogs and outbound restrictions.

### 17.3. One Policy Across Multiple Integration Channels

If a service accepts SOAP over both HTTPS and JMS (where supported by the stack), the **same XML quotas** still apply at the message parser, while transport byte, concurrency, ack, and redelivery policies differ. Never assume HTTP 413 makes sense for a JMS consumer. What matters is **rejecting invalid input before business side effects** without triggering uncontrolled retry/redelivery loops.

## 18. Practice Exercises with Answers

### Exercise 1. Same Byte Size, Different Depth

Two SOAP requests are both 20 KiB. Request A has XML depth 8; request B has depth 300.

**Question:** Is a 256 KiB max HTTP body enough?

**Answer:** No. Both fall under the byte cap, yet B can cause recursion/stack/CPU pressure. You need `maxElementDepth` or a streaming depth counter at the parser **before constructing DOM/JAXB trees**, alongside schema and business validation.

### Exercise 2. Wide XML Bypassing Depth Limits

A request has depth 4 yet contains 100,000 `<item/>` elements.

**Answer:** `maxElementDepth=64` does not reject high sibling counts. You need a total element counter, XSD `maxOccurs`, an HTTP byte cap, and a business collection size limit.

### Exercise 3. Does `jdk.xml.maxOccurLimit` Enforce Runtime Item Counts?

You set `-Djdk.xml.maxOccurLimit=100` and receive a request with 101 `item` elements.

**Answer:** You cannot rely on this property to enforce 100 runtime items; it governs XSD grammar compilation complexity. Use `maxOccurs=100` in XSD with validation enabled, plus a total elements budget.

### Exercise 4. Attribute Count vs Attribute Value Length

An element has a single `description` attribute holding 2 MB of text. `elementAttributeLimit=32`.

**Answer:** The attribute count is 1, so it does not exceed 32. Enforce **max attribute value length**, a total attribute data quota, and a transport byte cap.

### Exercise 5. Does `maxXMLNameLimit` Protect `description`?

**Answer:** That property bounds XML name lengths (element/attribute names and namespace components), not text content. Use an application text budget and XSD `maxLength` instead.

### Exercise 6. XML Parser Splitting Text Across Multiple Events

`description` is 15,000 characters long, yet the parser emits three `CHARACTERS` events of 5,000 characters each. Code checks only `event.getTextLength() <= 8,000`.

**Answer:** The check mistakenly accepts all three chunks. Accumulate text **per element** across events and across the whole message rather than checking the largest single event.

### Exercise 7. Why Doesn't `entityExpansionLimit=0` Disable Entities?

**Answer:** In JDK processing limits, values less than or equal to 0 usually mean **unlimited**, not forbidden. If SOAP does not need DTDs, reject DOCTYPE and external resolution; use positive entity limits as defense-in-depth.

### Exercise 8. Is `FEATURE_SECURE_PROCESSING` Enough Against XXE?

**Answer:** Not across all parsers and providers. You need explicit DOCTYPE rejection, external DTD/entity access restrictions, XInclude policy, schema/XSLT external access settings, and tests against the real provider.

### Exercise 9. StAX With `SUPPORT_DTD=false`

A StAX test sees no exception on XML containing a DOCTYPE; the parser simply skips the DTD.

**Answer:** Some StAX providers ignore DOCTYPE rather than throwing. If security policy requires **rejecting messages with DTDs**, use a fail-closed parser/configuration or detect DTD events explicitly per provider and verify with tests. Never equate `SUPPORT_DTD=false` with a guaranteed exception.

### Exercise 10. Separate DOM Parser Hardened, Yet SAAJ Still Overloads

The application has a passing `SecureDomParser`, yet `SaajSoapMessageFactory` builds SOAP messages via another provider and hits OOM.

**Answer:** A standalone hardened parser **does not wire itself into SAAJ**. Inspect the parser SAAJ actually uses, enforce limits at the JAXP/provider and input-byte layers, and run HTTP integration tests through the real message factory.

### Exercise 11. XPath/Transformer Fetching External Resources

SOAP input has no DTD, yet the system lets an XSLT stylesheet fetch a resource via `document()`.

**Answer:** DTD rejection on the input parser does not block external resource access in XSLT. Set `ACCESS_EXTERNAL_STYLESHEET=""`, use trusted stylesheets, strict URI resolvers, and network egress restrictions.

### Exercise 12. Schema Imports from the Internet

`SchemaFactory` sees `xs:import schemaLocation="https://random-host/schema.xsd"`. The service downloads arbitrary URLs.

**Answer:** This is uncontrolled external schema access, creating SSRF and availability risks. Use trusted local XSDs and `ACCESS_EXTERNAL_SCHEMA=""`; when includes/imports are needed, use an XML catalog or strict allowlist resolver rather than open `https`.

### Exercise 13. A SOAP Request with a Massive SOAP Header

The Body holds a single valid `GetOrderRequest`, yet the Header carries 10,000 metadata blocks.

**Answer:** Body-only XSD validation may miss oversized Headers. Enforce whole-Envelope element/byte budgets, header cardinality/size limits, and separate security header policies.

### Exercise 14. Why Does MTOM Need Separate Quotas?

The SOAP Envelope is 8 KiB, yet a MIME attachment carries 100 MB of binary data.

**Answer:** Element/text counters inspecting only the XML Envelope do not bound binary attachments. Enforce attachment count, byte, temporary disk storage, and decompression quotas at the message factory/transport layer.

### Exercise 15. XML Encryption and Post-Decryption Payloads

The encrypted Body is small, yet decrypted plaintext XML expands to 20 MB of text.

**Answer:** Bound ciphertext/transport bytes **and** post-decryption output where the stack allows it. Capping encrypted message bytes alone does not protect downstream JAXB/parser resources.

### Exercise 16. HTTP Request Without `Content-Length`

A client sends a chunked SOAP body over 2 MB; a filter checks `Content-Length` only when present.

**Answer:** The header check is bypassed. Count **actual bytes read** from the input stream regardless of `Content-Length`, and enforce limits at proxy/connector layers as well.

### Exercise 17. SOAP Fault or HTTP 413?

The gateway rejects a body exceeding max size before Spring-WS constructs a SOAP Envelope.

**Answer:** HTTP 413 is the appropriate transport response. There is no requirement or reliable way to build a valid SOAP Fault before entering SOAP processing. Clients must distinguish transport errors from SOAP Faults.

### Exercise 18. SOAP Body Violates `maxOccurs`

XSD defines `item maxOccurs=100`, yet a request arrives with 101 items. `PayloadValidatingInterceptor` has request validation enabled.

**Answer:** XSD validation should reject per contract once XML reaches that stage. Still keep pre-validation parser quotas so oversized XML or DTD/entity bombs cannot exhaust resources prior to schema checking.

### Exercise 19. Quota Exceeded After Business Logic Committed

A response interceptor discovers the response XML is too large after `PayOrder` already committed.

**Answer:** Response-phase rejection **does not roll back** a committed transaction. Enforce input/side-effect limits before the endpoint, along with transaction policies and idempotency for uncertain outcomes. Never blindly retry payments just because the client missed the response.

### Exercise 20. Why Test Both Threshold and Threshold + 1?

The byte cap is 10,240 bytes. Tests only send 100-byte and 10 MB requests.

**Answer:** That leaves **off-by-one** and boundary handling unproven. Test inputs of exactly 10,240 bytes and 10,241 bytes with both valid and invalid XML cases. Do the same for depth `max`/`max+1`, element count `max`/`max+1`, and text field `max`/`max+1`.

### Exercise 21. Unsupported Parser Security Feature

`setFeature("disallow-doctype-decl", true)` throws `ParserConfigurationException`, and code catches it and continues parsing.

**Answer:** That is **fail-open**. When a feature is mandatory to protect inputs, fail startup or reject requests, choose a supporting provider, and re-test. Never silently ignore a security guard.

### Exercise 22. Should Rejected Full SOAP Bodies Be Logged?

A request is rejected due to 10 MB of text. A developer suggests `logger.warn("{}", rawXml)`.

**Answer:** No. Logging raw XML causes memory/log amplification and leaks secrets/PII. Log which limit tripped, the quota configuration, request ID/operation, and filtered counters; keep deep diagnostics in restricted-access systems.

### Exercise 23. Using `XMLStreamReader` After SAAJ Already Parsed

The application converts a SAAJ-created DOM SOAP message into a `Source` and then runs a StAX counter.

**Answer:** The counter can detect violations, yet it runs **too late** to prevent DOM memory allocation. Enforce limits at the message factory/parser/transport before DOM creation, or use a true streaming pipeline.

### Exercise 24. `ReplyTo` and External References

A SOAP Header carries a `wsa:ReplyTo` URL pointing to an unauthorized internal address, and the server sends a callback there.

**Answer:** This is a separate outbound SSRF/callback-routing risk. XML byte/depth limits are insufficient; authenticate callers, validate/allowlist callback destinations, block internal/link-local networks, and control TLS/redirects. Never treat successful parsing as permission to call arbitrary URLs.

## 19. Production Configuration and Testing Checklist

| Layer | Acceptance Question |
| --- | --- |
| HTTP gateway | Are body size, concurrent requests, rate, header count, and timeouts bounded? |
| Chunked | Are actual bytes read counted rather than relying solely on `Content-Length`? |
| Compressed input | Are post-decompression quotas, CPU/time, and ratios enforced if compression is enabled? |
| SOAP factory | Do you know whether `SaajSoapMessageFactory`, AXIOM, or another provider runs, and which XML parser executes? |
| DTD | Is DOCTYPE rejected on untrusted SOAP inputs per policy? |
| XXE | Are external general/parameter entities and external DTD loading blocked? |
| XInclude | Is it disabled or governed by an explicit policy? |
| JAXP FSP | Enabled where supported, without treating it as the sole defense? |
| Depth | Is there an explicit maximum tested at `max`/`max+1` on the real path? |
| Element count | Is there a full-Envelope counter plus XSD `maxOccurs` constraints? |
| Attributes | Are count, per-value length, and total attribute text bounded? |
| Text | Are per-element and total text bounded, accumulated across StAX/SAX events? |
| Entity expansion | Are `entityExpansionLimit`, total entity size, and related limits set and tested? |
| XML names | Is `maxXMLNameLimit` tuned to the workload and not confused with value length? |
| Schema | Trusted XSDs, strict imports/includes resolver, `ACCESS_EXTERNAL_SCHEMA=""`? |
| XSLT | Trusted templates, `ACCESS_EXTERNAL_STYLESHEET=""`, no input-chosen URLs? |
| JAXB | Does the unmarshaller actually use a hardened parser or quota-enforcing provider? |
| WS-Security | Do signatures/references/transforms/encrypted XML have appropriate limits and trust policies? |
| Attachments | Are MTOM/MIME file count, bytes, temp disk, and decompression quotas enforced? |
| Errors | Do parser/HTTP rejections avoid leaking XML, stack traces, or credentials? |
| Side effects | Do over-quota XML requests avoid calling business services/DB/partner APIs? |
| Observability | Are counters/metrics emitted by reason with low-cardinality labels and log redaction? |
| Concurrency | Do heap/CPU/thread limits, rate limits, and timeouts hold under concurrent valid/invalid traffic? |
| Upgrades | Are regression tests re-run when upgrading JDK/Spring-WS/JAXB/SAAJ/WSS4J/providers? |

### 19.1. Initial Budget Design Template

This is a **parameter worksheet**, not ready-to-use config:

```text
Contract operation: SubmitOrder
SOAP version: SOAP 1.1 / SOAP 1.2
Expected max order lines: ____
Expected max header count: ____
Max compressed HTTP bytes: ____
Max decompressed SOAP XML bytes: ____
Max Envelope element depth: ____
Max total elements: ____
Max attributes per element: ____
Max attribute value characters: ____
Max total text characters: ____
Max entity expansions: ____ (or forbid DTD completely)
XSD field length constraints: ____
Max MTOM attachments / total bytes: ____
Request read timeout / processing deadline: ____
Max parallel parses and per-partner quota: ____
Expected rejection response behavior: ____
Integration test environment/provider: ____
```

The development team should fill this out based on WSDL/XSD, the **largest valid sample requests**, WS-Security/attachment requirements, and capacity tests; then finalize thresholds with operations and security teams.

### 19.2. Low-Risk Rollout Sequence

1. **Inventory** all XML ingress paths into the service: HTTP SOAP, JMS if applicable, file imports, attachments, admin endpoints.
2. **Define policy**: forbid DTDs, forbid external access except trusted catalogs, set depth/count/byte quotas.
3. **Configure actual providers**: JAXP/SAAJ/StAX/JAXB/XSLT/SchemaFactory settings.
4. **Add contract constraints**: XSD `maxLength`/`maxOccurs` and SOAP Header policies.
5. **Place earliest guards**: proxy/input byte limits and parser limits ahead of expensive processing.
6. **Run boundary tests**: at cap, cap+1, version mismatches, DTDs, huge XML Headers, and valid WS-Security.
7. **Run HTTP integration** on production-matching Docker/JDK/Spring-WS, not just parser unit tests.
8. **Run concurrency tests** with valid workloads alongside near-quota requests.
9. **Observe** CPU/GC/parse latency/rejections and tune thresholds from evidence.
10. **Lock in regression tests** and re-run on dependency or XSD/WSDL contract upgrades.

## 20. Summary

**Securing XML processing is more than setting a single "secure" flag.** In Spring-WS SOAP, XML carries multiple dimensions of size and cost:

- **Depth**: bound via `jdk.xml.maxElementDepth` or a streaming depth counter to prevent recursion/stack exhaustion.
- **Element count**: enforce a total element cap independently; `jdk.xml.maxOccurLimit` is **not** a runtime element quota. Pair with XSD `maxOccurs`.
- **Attributes and XML names**: `elementAttributeLimit` caps attribute count, `maxXMLNameLimit` caps names; enforce a **separate** quota on attribute value length.
- **Text length**: bound per-element and total text, accumulating across `CHARACTERS`/CDATA events; XSD `maxLength` only applies when validation runs.
- **Entity expansion**: prefer **forbidding DOCTYPE** when DTDs are unneeded; pair with entity expansion/size limits as defense-in-depth.
- **External resources**: forbid external entities/DTDs/XInclude, lock `ACCESS_EXTERNAL_SCHEMA` and `ACCESS_EXTERNAL_STYLESHEET`, and use trusted catalogs/strict resolvers.
- **Bytes**: enforce quotas early at HTTP/proxy/servlet, including chunked inputs; handle compressed payloads and MTOM attachments separately.
- **Spring-WS pipeline**: SAAJ may build the SOAP message before `EndpointInterceptor`; harden the **actual message factory/parser**, not just a standalone DOM parser bean.
- **JAXB/WS-Security**: enforce limits ahead of object materialization and signature verification; bound decrypted XML, signed parts, and attachments.
- **Fault/HTTP responses**: reject in a controlled manner, never promise every parse error produces a SOAP Fault, and never log raw XML or secrets.
- **Testing**: set thresholds from contracts and capacity, test `max` and `max+1` on the real provider, run HTTP integration tests, and prove zero side effects.

Model to remember:

```text
SOAP bytes from partner
    -> Gateway byte/time/concurrency limits
    -> Servlet streaming byte limits
    -> Hardened SOAP XML parser
         DTD/XXE denied
         entity expansion/size limits
         depth/attribute/name limits
    -> Structural event budget
         total elements
         direct/total text
         attribute values
    -> XSD validation
         maxOccurs/maxLength/pattern/types
    -> JAXB / WS-Security / business checks
    -> SOAP response or controlled rejection
    -> Logs/metrics free of sensitive data
```

**Final takeaway:** a small XML request can still be hugely expensive; a syntactically valid request is not necessarily contract-valid; and a system with TLS/WS-Security is not automatically safe from XML resource exhaustion. Apply limits of **the right kind, at the right time, on the right parser**, and prove them with repeatable tests.

### References

- [Oracle — Java API for XML Processing (JAXP) Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html).
- [Oracle — JAXP Processing Limit Definitions](https://docs.oracle.com/javase/tutorial/jaxp/limits/limits.html).
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
- [Java SE 17 — SchemaFactory API](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/validation/SchemaFactory.html).
- [Java SE 17 — XMLInputFactory API](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html).
- [W3C — XML 1.0](https://www.w3.org/TR/xml/).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).
