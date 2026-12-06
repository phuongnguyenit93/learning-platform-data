# XSLT, Structural Transformations, and the Boundary with Object Mapping

In enterprise integration systems, two parties often exchange XML using **different namespaces, element names, and document structures**. For example, a partner sends `<ExternalOrder>` while an internal service expects `<GetOrderRequest>`; both express an order lookup request yet do not share an XSD contract. In that situation, distinguish three concerns:

1. **XML structural transformation**: changing the element tree, attributes, namespaces, element order, and parent–child relationships. This is a natural fit for **XSLT**.
2. **XML-to-Java object mapping**: reading and writing values against a known XML structure to instantiate and work with POJOs. This is the job of **JAXB** (or another XML binding tool).
3. **Business model translation**: authorization checks, data lookups, pricing rules, state transitions, and service calls. This generally belongs in **Java application code**, not crammed into a stylesheet.

Within the **SPRING_WEB_SERVICES** module, Spring Web Services (Spring-WS) is used to build **contract-first** SOAP services with XSD/WSDL, endpoints, SOAP clients, JAXB, SOAP Faults, interceptors, XML security, WS-Security, digital certificates, and compatibility testing. XSLT is a tool you can apply at the **XML integration boundary** to adjust message structure; it does not replace SOAP contracts or Spring-WS's dispatching and security mechanisms.

## 1. What Is XSLT and What Does It Actually Transform?

**XSLT (Extensible Stylesheet Language Transformations)** is a declarative language for transforming a source XML tree into another output, typically a newly structured XML tree. An XSLT stylesheet contains **templates**, conditions, and **XPath** expressions to select nodes, read values, and emit output nodes.

XSLT can:

- Rename elements/attributes, or convert elements into attributes and vice versa.
- Change namespaces, group or split branches, sort elements, and filter or omit data.
- Iterate over lists, apply node-level rules, and map corresponding fields.
- Produce XML, HTML, or plain text depending on output configuration.

XSLT **does not inherently know** whether XML satisfies an XSD, does not generate JAXB classes, and does not understand the business meaning of `orderId`, `amount`, or `currency`. It simply executes the rules written in the stylesheet. A transformation succeeding does not by itself prove that the transformed output is valid against the target contract.

### How Do XSLT, XPath, XSD, WSDL, and JAXB Differ?

| Technology | Question It Answers | Role in SOAP Integration |
| --- | --- | --- |
| **XML** | Which node tree and namespaces represent the data? | Syntax of SOAP Envelopes and payloads |
| **XPath** | Which nodes/values should be selected in the XML tree? | Query language used by XSLT and testing tools |
| **XSLT** | How should this XML tree be transformed into another tree? | Mapping between different XML structures |
| **XSD** | What structure and data types must a valid XML tree have? | Request/response payload contract |
| **WSDL** | Which operations, messages, and bindings does the service expose? | SOAP exchange contract between client and server |
| **JAXB** | How is known XML mapped to/from Java objects? | Payload marshalling/unmarshalling in endpoints or clients |

Consequently, **XSLT and JAXB can work together**. XSLT transforms partner XML into XML matching the internal XSD; JAXB then converts that internal XML into the corresponding Java objects.

## 2. Scenario: Two XML Contracts Expressing the Same Request

A partner system sends an order lookup request:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<p:OrderLookup xmlns:p="urn:partner:orders:v1">
    <p:ExternalId> A-0042 </p:ExternalId>
    <p:ChannelCode>WEB</p:ChannelCode>
</p:OrderLookup>
~~~

The internal system already has a SOAP contract expecting this payload:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<c:LookupOrderRequest xmlns:c="urn:internal:orders:v1">
    <c:orderId>A-0042</c:orderId>
    <c:sourceChannel>WEB</c:sourceChannel>
</c:LookupOrderRequest>
~~~

The differences go beyond field names. The **QName** (qualified name) of the root element changed from `{urn:partner:orders:v1}OrderLookup` to `{urn:internal:orders:v1}LookupOrderRequest`. If JAXB classes were generated from the internal XSD, do not assume they can unmarshal the partner's XML directly.

An **XSLT 1.0** stylesheet to transform the sample data:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:p="urn:partner:orders:v1"
    xmlns:c="urn:internal:orders:v1"
    exclude-result-prefixes="p">

    <xsl:output method="xml" encoding="UTF-8" indent="yes"/>

    <xsl:template match="/p:OrderLookup">
        <c:LookupOrderRequest>
            <c:orderId>
                <xsl:value-of select="normalize-space(p:ExternalId)"/>
            </c:orderId>
            <c:sourceChannel>
                <xsl:value-of select="p:ChannelCode"/>
            </c:sourceChannel>
        </c:LookupOrderRequest>
    </xsl:template>

</xsl:stylesheet>
~~~

In this example:

- `match="/p:OrderLookup"` matches the root element strictly by **namespace URI + local name**, not by the literal prefix `p`.
- `<c:LookupOrderRequest>` and its children are **literal result elements**: XSLT creates them in the target namespace.
- `select="p:ExternalId"` and `select="p:ChannelCode"` use XPath to extract values.
- `normalize-space(...)` strips leading/trailing whitespace and collapses internal whitespace runs. **Use it only when the business contract permits**; for some identifiers, whitespace is meaningful data.
- `exclude-result-prefixes="p"` keeps the source namespace declaration out of the output when unneeded.

Depending on the processor, output may vary in its XML declaration, indentation whitespace, or prefix choices, yet the **target structure and QNames** must match. Do not compare XML purely as raw character strings when such formatting differences do not alter semantics.

### Why Do Namespaces Matter?

The two documents below express the exact same QName:

~~~xml
<p:OrderLookup xmlns:p="urn:partner:orders:v1"/>
<q:OrderLookup xmlns:q="urn:partner:orders:v1"/>
~~~

However, the following document does **not** share the same QName because the element has no namespace:

~~~xml
<OrderLookup/>
~~~

In XPath 1.0, `/OrderLookup` matches only an element **with no namespace**. Even if the source document uses a default namespace, your stylesheet must still bind that URI to **an XPath prefix** and match using that prefix. Namespace mistakes are a common reason templates fail to match as expected.

## 3. Thinking in XML Trees Rather Than String Replacement

XSLT operates on **nodes**. An XML document consists of elements, attributes, text, comments, processing instructions, and namespaces. Renaming elements via string find-and-replace easily breaks these distinctions.

Source example:

~~~xml
<p:Line xmlns:p="urn:partner:orders:v1" code="A1">
    <p:Quantity>2</p:Quantity>
    <p:Unit>piece</p:Unit>
</p:Line>
~~~

If the target contract requires a `sku` attribute and a `quantity` element, the stylesheet can select them precisely:

~~~xml
<xsl:template match="p:Line">
    <c:Item sku="{@code}">
        <c:quantity>
            <xsl:value-of select="p:Quantity"/>
        </c:quantity>
    </c:Item>
</xsl:template>
~~~

The expression `sku="{@code}"` is an **attribute value template**, reading the `code` attribute of the source node. The snippet assumes prefixes `p` and `c` are declared on the stylesheet as in the previous section.

Important XSLT 1.0 instructions:

| Syntax | Meaning | Things to Watch Out For |
| --- | --- | --- |
| `xsl:template match="..."` | Applies a rule to matching nodes | Pattern matching depends on namespaces and context |
| `xsl:apply-templates select="..."` | Processes selected nodes via matching templates | Helps modularize mapping logic per node type |
| `xsl:for-each select="..."` | Loops over a node-set | Suitable for short, straightforward list mappings |
| `xsl:value-of select="..."` | Extracts the string value of an expression | In XSLT 1.0, a node-set converts to the string value of its first node in document order |
| `xsl:copy` | Copies the current node (does not automatically copy children) | Commonly paired with `xsl:apply-templates` or `xsl:copy-of` |
| `xsl:copy-of` | Deep-copies an entire subtree or selected value | Can carry over unwanted namespaces or details |
| `xsl:if` / `xsl:choose` | Conditional branching | Suitable for structural choices, does not replace validation |
| `xsl:param` | Accepts an external parameter value | Pass via transformer API, never concatenate strings into XSLT |

### List Mapping and Element Order

If a partner sends multiple line items, we can convert each `p:Line` into a `c:item`:

~~~xml
<xsl:template match="p:Lines">
    <c:items>
        <xsl:for-each select="p:Line">
            <c:item>
                <c:sku><xsl:value-of select="@code"/></c:sku>
                <c:quantity><xsl:value-of select="p:Quantity"/></c:quantity>
            </c:item>
        </xsl:for-each>
    </c:items>
</xsl:template>
~~~

With an XSD using `xs:sequence`, **output element order is part of the contract**. XSLT can emit XML with the right tag names in the wrong order, causing validation to fail. XSLT does not automatically align output order to an XSD.

## 4. The Boundary Between XSLT and JAXB

Visualize the pipeline:

~~~mermaid
flowchart LR
    A["Source XML<br/>per partner XSD"] --> B["XSLT<br/>transforms structure and namespace"]
    B --> C["Target XML<br/>per internal XSD"]
    C --> D["XSD validation"]
    D --> E["JAXB unmarshal"]
    E --> F["Java DTO/POJO"]
    F --> G["Business service"]
~~~

**XSLT converts one XML tree into another XML tree; JAXB converts between XML and a Java object graph.**

| What Needs to Be Done? | Preferred Tool | Why? |
| --- | --- | --- |
| Rename `ExternalId` to `orderId` and change namespace | XSLT | XML structural change |
| Turn `Line/@code` into `Item/sku` | XSLT | Attribute-to-element restructuring |
| Convert XSD-compliant XML into Java `GetOrderRequest` | JAXB | Typed, annotation-driven XML binding |
| Produce XSD-compliant response XML from Java objects | JAXB marshalling | Emits XML per configured binding classes |
| Check credit limits or order access permissions | Java service/domain | Requires business context, system data, and policies |
| Parse `String amount` to `BigDecimal`, apply currency rounding | Java mapping/domain | Needs exact rules and domain unit tests |
| Verify a SOAP header signature | WS-Security in the SOAP stack | Message security, not an XML transformation |

For instance, once XML has been transformed into `LookupOrderRequest` matching the internal XSD, JAXB can populate a Java object with `orderId` and `sourceChannel`. However, **it cannot automatically know** that a partner's `ExternalId` means `orderId` unless the contract and annotations describe it.

### What If You Don't Use XSLT?

Having two different XML contracts does not always require XSLT. Another common alternative is:

~~~text
Partner XML → JAXB (partner classes) → Java mapper
            → Java DTO (internal classes) → JAXB (internal XML)
~~~

This makes sense when structural changes are tightly coupled to **business rules, Java types, data lookups**, or when mappings are already centralized in code. Conversely, XSLT shines when differences are primarily **XML shape** and you want a standalone stylesheet easy to cross-check against the partner's contract.

Avoid placing a critical business rule in both XSLT and a Java mapper; two sources of truth will easily drift out of sync.

## 5. Where Does XSLT Sit in Spring Web Services?

In a Spring-WS service, the XML payload normally resides inside the **SOAP Body**:

~~~xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Header>
        <!-- Business or WS-Security headers when required by the contract -->
    </soap:Header>
    <soap:Body>
        <p:OrderLookup xmlns:p="urn:partner:orders:v1">
            <p:ExternalId>A-0042</p:ExternalId>
            <p:ChannelCode>WEB</p:ChannelCode>
        </p:OrderLookup>
    </soap:Body>
</soap:Envelope>
~~~

A sensible place for transformation is an **integration adapter layer**, after the SOAP stack receives/verifies the message and before the business service consumes the data. This can be diagrammed as:

~~~mermaid
flowchart TD
    A["Partner SOAP client"] --> B["MessageDispatcherServlet"]
    B --> C["Header checks, security,<br/>endpoint routing"]
    C --> D["XML payload per external contract"]
    D --> E{"Needs structural transform?"}
    E -->|Yes| F["XSLT → internal contract XML"]
    E -->|No| G["XML per selected contract"]
    F --> H["Target XSD validation"]
    G --> H
    H --> I["JAXB / Java mapper"]
    I --> J["Business service"]
~~~

Key design points:

- Spring-WS `@PayloadRoot` typically routes on the **QName of the incoming client payload**. If the partner sends `OrderLookup`, the public endpoint must recognize that QName; do not assume an internal XSLT step automatically changes initial endpoint routing.
- XSLT in this example transforms the **payload**, rather than copying or replacing the entire SOAP Envelope by default. SOAP version, headers, attachments, and Faults remain the responsibility of the SOAP stack and integration contract.
- If the **response contract returned to the partner** differs from the internal model, you need a reverse mapping: internal object/result → XML matching the external response schema. Never return an internal XML namespace to a client expecting its own WSDL.
- When configuring a custom interceptor to transform before the endpoint, carefully verify ordering with **WS-Security, schema validation, endpoint mapping, and fault handling**; an interceptor is not automatically safe or valid across all SOAP signing schemes.

### The Contract-First Perspective

Suppose the target XSD declares:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:internal:orders:v1"
           xmlns:c="urn:internal:orders:v1"
           elementFormDefault="qualified">
    <xs:element name="LookupOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="sourceChannel" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

This XSD specifies the root element, namespace, two child fields, their order, and data types. **The stylesheet must produce a contract-compliant payload**, rather than altering the XSD to fit whatever the stylesheet happens to output. When publishing a WSDL at the SOAP gateway, clearly distinguish which XSD belongs to the **partner-facing interface** and which XSD belongs to **internal adaptation**.

## 6. Executing XSLT in Java with JAXP

Java provides the standard **JAXP** API for creating an XSLT processor via `TransformerFactory`, compiling a stylesheet into `Templates`, and running transformations via `Transformer`. With standard JDK JAXP implementations, write stylesheets compatible with **XSLT 1.0**; XSLT 2.0/3.0 support depends on an external processor such as Saxon and must be explicitly configured via dependencies.

The following snippet parses partner XML, runs a controlled stylesheet, and uses JAXB to unmarshal the result into `LookupOrderRequest` **generated/mapped from the target XSD**:

~~~java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Unmarshaller;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.Templates;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamSource;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.w3c.dom.Document;

public final class XmlContractAdapter {
    // XSLT is stored in an application-controlled file.
    public LookupOrderRequest adapt(Path stylesheet, InputStream sourceXml)
            throws Exception {

        DocumentBuilderFactory parserFactory = DocumentBuilderFactory.newInstance();
        parserFactory.setNamespaceAware(true);
        parserFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        parserFactory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl", true);
        parserFactory.setXIncludeAware(false);
        parserFactory.setExpandEntityReferences(false);

        Document input = parserFactory.newDocumentBuilder().parse(sourceXml);

        TransformerFactory transformerFactory = TransformerFactory.newInstance();
        transformerFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        transformerFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        transformerFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        Templates templates;
        try (InputStream xsl = Files.newInputStream(stylesheet)) {
            templates = transformerFactory.newTemplates(new StreamSource(xsl));
        }

        Transformer transformer = templates.newTransformer();
        DOMResult transformed = new DOMResult();
        transformer.transform(new DOMSource(input), transformed);

        JAXBContext jaxb = JAXBContext.newInstance(LookupOrderRequest.class);
        Unmarshaller unmarshaller = jaxb.createUnmarshaller();
        return unmarshaller.unmarshal(
                new DOMSource(transformed.getNode()),
                LookupOrderRequest.class
        ).getValue();
    }
}
~~~

This example uses `jakarta.xml.bind` per modern Spring/Jakarta versions. If a legacy project uses `javax.xml.bind`, ensure APIs, JAXB runtime, and generated classes share the same version family; **never mix javax/jakarta JAXB**. `LookupOrderRequest` is an illustrative class name, omitting XSD-generated code and project dependencies.

How it works:

1. Source XML is parsed into a **DOM** with namespace awareness and DOCTYPE restrictions.
2. `TransformerFactory` compiles `Templates` from the stylesheet with external resource access restricted.
3. On each call, a `Transformer` transforms the `DOMSource` into a target XML node tree via `DOMResult`.
4. `Unmarshaller` binds the target XML node tree into a JAXB POJO.

**Sample code limitations:** This illustrates the technical boundary, not a production-ready HTTP/SOAP endpoint. It omits schema validation, input size limits, timeouts, error policies, `Templates`/`JAXBContext` caching, and external stream lifecycle management; add those before going to production. If an XML parser or XSLT provider does not support required security settings, **fail with a configuration error instead of falling back to an insecure mode**.

### Improvements for High-Throughput Applications

- **Compile the stylesheet once** into `Templates` at application startup or when deploying a new mapping version. `Templates` is thread-safe for concurrent reuse under the JAXP contract.
- Create a **new `Transformer` per transformation**; it must not be shared across concurrent requests.
- Cache `JAXBContext` where appropriate; create a fresh `Unmarshaller`/`Marshaller` per use or manage lifecycles safely since they are not thread-safe by default.
- For large payloads, consider streaming-capable processors; `DOMSource` and `DOMResult` build trees in memory, so cost scales with document size. Do not assume every XSLT stylesheet is streamable.

## 7. Validating the Contract Before and After Transformation

A request can be **valid against the partner's XSD** yet invalid against the **internal XSD** after transformation. Both checks answer different questions:

~~~text
Partner XML
  → validate against partner XSD (if applicable)
  → XSLT
  → validate against target XSD
  → JAXB
  → business logic
~~~

For example, suppose XSLT emits:

~~~xml
<c:LookupOrderRequest xmlns:c="urn:internal:orders:v1">
    <c:sourceChannel>WEB</c:sourceChannel>
    <c:orderId>A-0042</c:orderId>
</c:LookupOrderRequest>
~~~

The output is still well-formed XML, yet **invalid against the sample XSD** because `orderId` and `sourceChannel` are swapped in `xs:sequence`. JAXB can sometimes still read missing or out-of-order elements depending on bindings and call patterns, so **successful unmarshalling cannot replace schema validation**.

In Java, you can build a `Schema` with `SchemaFactory` and invoke `schema.newValidator().validate(source)` on the **output `DOMSource`** before passing it to JAXB. When loading XSDs, also block untrusted external DTD/schema access, control resolution of `xs:include`/`xs:import` if the schema legitimately needs them, and never load arbitrary schemas from a request.

Checklist of items to validate:

| Condition | Example Error | Consequence |
| --- | --- | --- |
| Namespace URI / local name | Output uses `urn:internal:orders:v2` instead of `v1` | Does not match root element or endpoint |
| Order / occurrence count | Emits two `orderId` elements when XSD allows one | `maxOccurs` violation |
| Required data | Omits `sourceChannel` | `minOccurs` violation |
| Types and formats | Sends text into an `xs:decimal` element | Validation/unmarshalling failure |
| Empty value vs. absent node | `<amount/>` instead of omitting `amount` | May alter semantics of optional fields |
| Attribute namespaces | Emits attributes with/without namespace differing from XSD | Contract violation |
| Dates, timezones, currencies | Reformats string without standardizing rules | May pass schema yet fail business rules |

Keeping **sample source XML, the stylesheet, and expected target XML** together makes mapping bugs far easier to trace than reading JAXB stack traces alone.

## 8. XML Security, XSLT, and WS-Security

XML transformations process externally supplied inputs, so payloads must be treated as **untrusted**. Key risk sources:

**XXE and XML entities:** Parsers allowing DTDs and external entities can read local files or make unintended network requests. Configure the parser safely before passing XML into a transformer; do not rely solely on `TransformerFactory` settings.

**XSLT resource access:** Constructs like `xsl:include`, `xsl:import`, or `document()` can reference external resources. Restrict `ACCESS_EXTERNAL_STYLESHEET` and `ACCESS_EXTERNAL_DTD` where supported by the provider; if a project truly needs imports, use trusted stylesheets and a resolver restricting target access. Some processors also enable **extension functions** or external code execution; disable or restrict them per provider.

**Denial of service:** Huge XML documents, deeply nested nodes, or computationally expensive stylesheets can exhaust memory or CPU. Enforce payload size limits, timeouts, depth/complexity caps, and monitor actual resource usage. `FEATURE_SECURE_PROCESSING` helps bound certain processors, yet **it is not a complete defense on its own**.

**Untrusted stylesheets:** Never accept user-uploaded stylesheets and execute them arbitrarily. Stylesheets are executable logic inside the XML processor and must be managed alongside source code, code-reviewed, and versioned.

### Crucial Boundary with SOAP Signatures

A WS-Security digital signature may protect the SOAP Body itself. If you **modify the XML of a signed section after the signature was computed**, the signature can become invalid. Even if data looks equivalent to a human, changing structure, namespaces, or canonicalized content changes the signature digest.

Therefore:

1. For **incoming** messages, verify signatures, tokens, timestamps, and required WS-Security policies before trusting content; run payload adaptation at an explicitly designed boundary.
2. For **outgoing** messages, finalize the outgoing payload first, then apply signing/security steps to the final Envelope in the proper order.
3. Never use XSLT to arbitrarily alter `wsse:Security`, signatures, certificates, or SOAP Headers. Those belong to a dedicated SOAP/WS-Security stack, such as WSS4J-based interceptors in Spring-WS.

**TLS/mTLS and WS-Security have different scopes**: TLS protects the transport connection, whereas SOAP signatures/encryption protect message content across intermediaries according to integration policy. XSLT itself provides neither authentication nor data integrity verification.

### Transform Errors Should Become Controlled Communication Errors

Never leak raw parser error messages or internal stylesheet file paths directly back to a SOAP client. Classify failures:

- Non-well-formed input XML, XSD mismatch, or missing required fields: **request data error**, typically fitting the client-fault category of the SOAP contract.
- Broken stylesheet, wrong deployed version, or non-working security configuration: **system error**, requiring internal logging and alerting.
- Signature/certificate verification failure: **security error**, handled according to the service's WS-Security policy—never transform data to bypass verification.

In Spring-WS, map errors to generate a **SOAP Fault matching the SOAP version and contract**, rather than returning a raw Java exception or a non-SOAP JSON body.

## 9. XSLT 1.0, 2.0, and 3.0: Processor Dependencies

The stylesheet version and processor must be compatible:

| Version | Example Capabilities | Java Notes |
| --- | --- | --- |
| **XSLT 1.0** | Templates, XPath 1.0, `for-each`, `choose`, `value-of`, `copy-of` | Generally the default baseline supported by standard JDK processors |
| **XSLT 2.0** | Stronger typing, grouping, richer functions and expressions | Requires a dedicated processor; not built into the JDK by default |
| **XSLT 3.0** | Packages, advanced features, streaming when supported by processor | Requires a compatible processor; features and licensing may depend on edition |

To keep examples runnable in standard Java environments, stylesheets in this lesson use **1.0** syntax. If a contract is complex enough to require modern grouping or functions, deliberately choose the processor and version in your dependencies; do not simply change `version="3.0"` and expect default JAXP to support it.

In real projects, test stylesheets with the **exact processor and version used in deployment**, because details around number formatting, timezones, extension functions, sorting, serialization, or error handling can vary across implementations.

## 10. Testing Transformations as a Contract

Testing XSLT merely by checking "the transform threw no exception" is insufficient. Maintain a fixture suite with **source XML + expected target XML + target XSD**, plus error and security cases.

| Test Category | Scenario | What to Verify |
| --- | --- | --- |
| Happy path | Valid `OrderLookup` with ID and channel | Target XML has expected QNames and values |
| Namespaces | Source changes prefix `p` to `q` while keeping URI | Mapping still succeeds |
| Wrong namespace | Source URI is altered | Rejected or flagged as schema mismatch, never silently returning empty response |
| Lists | 0, 1, many `Line` elements | Counts, order, and optional elements match XSD |
| Blank fields | Missing ID or whitespace-only ID | Validation/business logic produces clear outcome |
| Special XML | `&amp;`, `&lt;`, Vietnamese Unicode | Characters preserved without corruption |
| Data types | Timestamps with timezones, decimals, null | Matches XSD formatting and domain rules |
| XML attacks | DOCTYPE, external entities, external stylesheet imports | Parser/transformer rejects per configuration |
| Real SOAP | SOAP 1.1/1.2, Faults, Headers, WS-Security | Contract and message security preserved |
| High load | Large payloads, concurrent requests | No unsafe `Transformer` sharing, no memory exhaustion |

A more meaningful way to assert target XML than string comparison:

1. Parse output XML with a namespace-aware, securely configured parser.
2. Assert QNames of the root and target nodes via namespace-aware XPath.
3. Validate against the target XSD.
4. Run JAXB unmarshalling to confirm Java classes receive complete data.
5. In Spring-WS, test SOAP requests/responses with `MockWebServiceClient` and SOAP clients with `MockWebServiceServer` where appropriate.

Conceptual assertion example:

~~~text
Given:
  {urn:partner:orders:v1}OrderLookup
  ExternalId = " A-0042 ", ChannelCode = "WEB"

When:
  applying the deployed stylesheet version

Then:
  root QName = {urn:internal:orders:v1}LookupOrderRequest
  /c:LookupOrderRequest/c:orderId = "A-0042"
  /c:LookupOrderRequest/c:sourceChannel = "WEB"
  target XSD validation = PASS
  JAXB unmarshal = PASS
~~~

When comparing two XML documents, prefer tree-based comparison or appropriate canonicalization over byte-by-byte comparison; differences in prefixes or indentation generally do not change XML meaning. Specifically for digital signature and interoperability tests, follow actual canonicalization rules and signature policies rather than simplifying to plain string comparisons.

## 11. When to Use XSLT vs. Object Mapping

A practical rule of thumb:

| Context | Suggested Approach | Rationale |
| --- | --- | --- |
| Client and server share XSD, just need Java objects | **JAXB** | Keeps structure faithful to contract without extra transformation layers |
| Two XSDs differ mainly in names, namespaces, or node layout | **XSLT → JAXB** | Centralizes structural adaptation in one place |
| Must query databases, apply domain rules, compute amounts | **JAXB → Java mapper/service → JAXB** | Business logic needs typed Java, transactions, and domain tests |
| Only extracting a few fields from simple XML | **XPath or JAXB** depending on case | A stylesheet may be unnecessary |
| Must sign SOAP Body, verify UsernameTokens, certificates | **Spring-WS WS-Security stack** | Protocol security responsibility |
| REST/JSON service exchanging data with SOAP | **Gateway adapter + mapper** | XML/JSON serialization, transport, and contracts need explicit handling |

### Clear Separation-of-Concerns Architecture

~~~mermaid
flowchart TB
    P["SOAP Partner<br/>external WSDL/XSD"] --> E["Spring-WS endpoint<br/>routing and WS-Security"]
    E --> X["XML adapter<br/>XSLT if needed"]
    X --> V["Target XSD validation"]
    V --> B["JAXB binding"]
    B --> S["Application / Domain service"]
    S --> R["Response mapper"]
    R --> E
~~~

Each layer has its own correctness criterion: **Spring-WS** handles SOAP protocol compliance, **XSLT** handles structural mapping, **XSD** defines valid data, **JAXB** handles XML binding, and the **service** executes business rules. Layering allows partners to rename fields or namespaces without forcing rewrites of core business algorithms.

## 12. Self-Check Exercise

Suppose the partner changes the payload to:

~~~xml
<q:OrderLookup xmlns:q="urn:partner:orders:v1">
    <q:ExternalId>B-0099</q:ExternalId>
    <q:ChannelCode>MOBILE</q:ChannelCode>
</q:OrderLookup>
~~~

Try the following:

1. Reuse the stylesheet from Section 2. Explain why changing prefix `p` to `q` does not break template matching.
2. Verify the output uses `urn:internal:orders:v1` and places `orderId` before `sourceChannel`.
3. Remove `ChannelCode` from the input and inspect the output; compare against the target XSD. Explain why **XSLT finishing** does not mean the request is business-valid.
4. Test an input using namespace `urn:partner:orders:v2`; determine how the application should report an error instead of silently misinterpreting the contract.
5. Explain why signing a SOAP Body must be sequenced properly relative to an XSLT transformation.

**Core takeaway:** XSLT changes the **shape of XML**; JAXB converts between **XML and Java objects**; XSD/WSDL is the **integration contract** to enforce; Spring-WS manages the **SOAP protocol**; and business rules along with WS-Security belong in their dedicated layers. Keeping these boundaries clear helps contract-first integrations stay reliable, testable, and adaptable as partner XML contracts evolve.
