# XPath, Namespace Context, and Selecting Data Nodes

In SOAP integrations with **Spring Web Services (Spring-WS)**, business data resides in XML nodes belonging to specific namespaces. Reading `orderId`, an attribute, or multiple order line items accurately is not just matching tag name strings: you must understand the **current context node**, **QName (namespace URI + local name)**, and the **return type of an XPath expression**. This is foundational for the **contract-first** service workflow using XSD/WSDL, JAXB, endpoints, and SOAP clients; it also helps diagnose SOAP Faults, interceptors, compatibility tests, and XML security/WS-Security risks.

This lesson focuses on **XPath 1.0 via the Java XPath API (JAXP)** because that is the standard capability level when working with DOM in Java. XPath 2.0/3.x features differ; do not assume JAXP supports them out of the box.

## Objectives

After this lesson, you will be able to:

1. Explain nodes, axes, XPath context, and distinguish absolute vs. relative paths.
2. Select the right elements, attributes, and text nodes from SOAP Envelope, Header, and Body, even when XML uses a **default namespace**.
3. Use predicates, functions, and XPath 1.0 result types to locate one or more data nodes.
4. Configure `NamespaceContext` and invoke `XPath.evaluate` safely with DOM/JAXP in Java.
5. Recognize common pitfalls and limitations of XPath when working with SOAP contracts, JAXB, interceptors, and XML signatures.

## 1. A Practice SOAP Message

Suppose a client sends an order creation request to Spring-WS. This is a **structural XML illustration**, not a complete XSD/WSDL contract:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:obs="urn:example:observability:v1"
    xmlns:ord="urn:example:orders:v1">
  <s:Header>
    <obs:Trace>
      <obs:correlationId>req-123</obs:correlationId>
    </obs:Trace>
  </s:Header>
  <s:Body>
    <CreateOrderRequest xmlns="urn:example:orders:v1"
                        version="1">
      <customerId>C-08</customerId>
      <items>
        <item sku="A-01" ord:category="physical">
          <quantity>2</quantity>
        </item>
        <item sku="B-02" ord:category="service">
          <quantity>1</quantity>
        </item>
      </items>
    </CreateOrderRequest>
  </s:Body>
</s:Envelope>
~~~

Key details governing node selection:

| XML Component | Namespaced Name (QName) | Meaning |
| --- | --- | --- |
| `s:Envelope` | `{http://schemas.xmlsoap.org/soap/envelope/}Envelope` | SOAP 1.1 Envelope |
| `s:Body` | `{http://schemas.xmlsoap.org/soap/envelope/}Body` | Holds the business payload |
| `CreateOrderRequest` | `{urn:example:orders:v1}CreateOrderRequest` | Payload root element, even though **written without a prefix** |
| `customerId`, `item`, `quantity` | Belong to `urn:example:orders:v1` | Inherit the payload's default namespace |
| `obs:correlationId` | `{urn:example:observability:v1}correlationId` | Header metadata |
| `sku`, `version` | **No namespace** | Unprefixed attributes do not inherit the default namespace |
| `ord:category` | `{urn:example:orders:v1}category` | Namespaced attribute because it carries the `ord` prefix |

Note: `version="1"` is merely an example XML attribute, not a substitute for contract versioning via namespaces/XSD/WSDL. A namespace URI is an identifier; it does not have to be a reachable HTTP address.

## 2. XPath Views an XML Document as a Tree of Nodes

XPath selects nodes on a tree model. To read expressions accurately, know the basic node kinds:

- **Document/root node:** root of the document model; distinct from the `Envelope` element.
- **Element node:** elements such as `Body`, `CreateOrderRequest`, `item`.
- **Attribute node:** attributes such as `sku` or `ord:category`.
- **Text node:** character content, such as `C-08` or `2`.
- Additionally, comments, processing instructions, and namespace nodes exist in the XPath 1.0 data model.

A typical XPath expression consists of **steps**, each specifying an axis, a node test, and optional predicates.

~~~text
/s:Envelope/s:Body/o:CreateOrderRequest/o:customerId
│          │      │                      └── select child customerId
│          │      └── select child CreateOrderRequest
│          └── select child Body
└── start at document root and select Envelope
~~~

Here `s` and `o` are prefixes mapped by the **XPath context** to namespace URIs. They do not have to match the prefixes written in the XML. We will configure them shortly.

### 2.1. Key XPath Syntax

| Syntax | Meaning | Example |
| --- | --- | --- |
| `/` | Step separator; at the start of an expression, begins at the root node | `/s:Envelope/s:Body` |
| `.` | Current context node | `./o:customerId` |
| `..` | Parent node | `../o:customerId` |
| `//` | Searches descendant levels; use deliberately | `//o:item` |
| `@` | Selects an attribute | `@sku` |
| `text()` | Selects child text nodes | `o:customerId/text()` |
| `*` | Selects elements along the current axis regardless of name | `o:items/*` |
| `[...]` | Filters the node-set by condition (predicate) | `o:item[@sku='A-01']` |
| `|` | Union of two node-sets | `o:customerId | o:items` |
| `ancestor::` | Selects ancestor nodes | `ancestor::s:Body` |
| `following-sibling::` | Selects subsequent sibling nodes | `following-sibling::o:item` |

A leading `/` starts from the document **root node**; a relative path such as `o:customerId` works only when the context node is `CreateOrderRequest` (or another appropriate parent node for that path).

### 2.2. Context Determines Meaning

The exact same XPath expression can yield different results when evaluated against different context nodes:

~~~text
Context = Document
/s:Envelope/s:Body/o:CreateOrderRequest/o:customerId   → C-08

Context = CreateOrderRequest
o:customerId                                             → C-08

Context = an item element
o:quantity                                               → 2 or 1
../..                                                    → CreateOrderRequest
~~~

In the XML tree above, `..` from `item` is `items`; `../..` is `CreateOrderRequest`. Once an `item` is selected, use `o:quantity` directly to get the quantity of **that specific line**. A path like `//o:quantity` can accidentally pick up quantities from other lines or other parts of the message.

### 2.3. Selecting Nodes vs. Extracting Values

Given:

~~~xml
<customerId xmlns="urn:example:orders:v1">C-08</customerId>
~~~

- `o:customerId` selects the **element node**.
- `o:customerId/text()` selects the child **text node(s)**.
- `string(o:customerId)` computes the **string value** of the element (concatenated text from its descendant text nodes).
- `normalize-space(o:customerId)` trims leading/trailing whitespace and collapses internal whitespace sequences, useful when permitted by the contract.

Do not equate `text()` with `string()` when an element contains mixed content or multiple text nodes. In business SOAP, data is usually structured cleanly with XSD to avoid such ambiguity.

## 3. `NamespaceContext`: The Most Error-Prone Part of XPath on SOAP

### 3.1. Display Name Is Not Element Identity

The element:

~~~xml
<CreateOrderRequest xmlns="urn:example:orders:v1">
  <customerId>C-08</customerId>
</CreateOrderRequest>
~~~

and the element:

~~~xml
<o:CreateOrderRequest xmlns:o="urn:example:orders:v1">
  <o:customerId>C-08</o:customerId>
</o:CreateOrderRequest>
~~~

share the exact same corresponding QNames. Prefixes may differ—or the XML may use a default namespace—while the namespace URI and local name remain unchanged.

**Critical rule in XPath 1.0:** an **unprefixed** element name in an XPath expression selects elements in **no namespace** only. The fact that the XML declares a default namespace does not make `/CreateOrderRequest/customerId` infer that namespace automatically.

Therefore, for the opening example:

~~~xpath
/s:Envelope/s:Body/CreateOrderRequest/customerId
~~~

fails to select the payload because `CreateOrderRequest` and `customerId` actually belong to `urn:example:orders:v1`. The correct expression is:

~~~xpath
/s:Envelope/s:Body/o:CreateOrderRequest/o:customerId
~~~

provided the context maps:

| Prefix **in XPath** | Namespace URI |
| --- | --- |
| `s` | `http://schemas.xmlsoap.org/soap/envelope/` |
| `o` | `urn:example:orders:v1` |
| `obs` | `urn:example:observability:v1` |

Even though the XML uses `ord` on some attributes, the expression can still use `o`: both bind to the same URI. Conversely, `o:customerId` with the wrong URI still fails to match.

### 3.2. Namespace Rules for Attributes

An element's default namespace **does not apply to unprefixed attributes**:

~~~xpath
/s:Envelope/s:Body/o:CreateOrderRequest/@version
/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item/@sku
/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item/@o:category
~~~

`@o:sku` will not match `sku="A-01"` in the example XML because the `sku` attribute has no namespace. Likewise, `@category` will not match `ord:category` because that attribute **does** have a namespace.

### 3.3. When to Use `local-name()` and `namespace-uri()`

Two diagnostic functions:

~~~xpath
local-name(/s:Envelope/s:Body/*[1])
namespace-uri(/s:Envelope/s:Body/*[1])
~~~

Their respective results are `CreateOrderRequest` and `urn:example:orders:v1`.

You may see the trick:

~~~xpath
//*[local-name()='CreateOrderRequest']
~~~

This trick **should not be your default node-selection method**: it ignores namespaces and can accidentally match elements with the same local name in a Header, another Body, a different contract version, or a node injected by an attacker. When flexible inspection is needed in diagnostic tools, at least combine `namespace-uri()` with explicit parent paths; in business and security code, prefer explicit QNames.

## 4. Practical Data Node Selection with XPath 1.0

The examples below use the three mapped prefixes (`s`, `o`, `obs`) and assume the context node is `Document`, unless stated otherwise.

For brevity, let:

~~~text
BASE = /s:Envelope/s:Body/o:CreateOrderRequest
~~~

`BASE` is an **explanatory shorthand** in this lesson, not an XPath variable declaration syntax. In real code, write the full path or evaluate relative expressions starting from the request node.

| Goal | XPath Expression (from `Document`) | Expected Result |
| --- | --- | --- |
| Get correlation ID | `/s:Envelope/s:Header/obs:Trace/obs:correlationId` | Element with value `req-123` |
| Get customer ID | `/s:Envelope/s:Body/o:CreateOrderRequest/o:customerId` | Element with value `C-08` |
| Get `version` attribute | `/s:Envelope/s:Body/o:CreateOrderRequest/@version` | Attribute with value `1` |
| Select all line items | `/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item` | 2 elements |
| Select SKU A-01 line | `/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item[@sku='A-01']` | 1 element |
| Select lines with quantity > 1 | `/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item[o:quantity > 1]` | `A-01` line |
| Count line items | `count(/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item)` | Number `2` |
| Sum quantities | `sum(/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item/o:quantity)` | Number `3` |
| Check if SKU B-02 is present | `boolean(/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item[@sku='B-02'])` | Boolean `true` |

`count()`, `sum()`, and `boolean()` return **values**, not nodes. `sum()` converts text values to numbers under XPath 1.0 rules; non-numeric values can yield `NaN`. The XSD should enforce numeric types if these are business fields used in calculations.

### 4.1. Predicates and Positional Indexing

XPath **positions are 1-based**, not 0-based:

~~~xpath
/s:Envelope/s:Body/o:CreateOrderRequest/o:items/o:item[1]
~~~

selects the `A-01` item. However, note an important distinction:

~~~xpath
//o:item[1]
(//o:item)[1]
~~~

The first expression selects the first `item` **within each parent's child list**; the second expression selects the first `item` **in the entire result set**. Thus `//o:item[1]` can return multiple nodes if the XML has multiple `items` parents. When you want specifically the first line item, start from `CreateOrderRequest/o:items` or use parentheses explicitly.

### 4.2. Empty Results, Empty Strings, and Absent Nodes

For example:

~~~xpath
string(/s:Envelope/s:Body/o:CreateOrderRequest/o:missingField)
~~~

returns an empty string even when `missingField` does not exist. If `missingField` exists and holds an empty string, the string result is also empty. Therefore, **never use `String.isEmpty()` to conclude whether a node exists**. To distinguish them, evaluate `NODE` and check for `null`, or evaluate `boolean(...)`.

## 5. Practice in Java: DOM, NamespaceContext, and XPath

JAXP lives in Java's `java.xml` module and uses `javax.xml.xpath.*` and `javax.xml.namespace.NamespaceContext`, even when a Spring Boot 3+/Jakarta project uses `jakarta.xml.bind.*` for JAXB. Do not confuse JAXP's Java packages with JAXB's: the two APIs serve different purposes.

### 5.1. Creating a DOM with a Namespace-Aware Parser

Put the illustrative XML from Section 1 into `soapXml` (e.g., loaded from a test fixture), then run:

~~~java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

// soapXml is the XML string from Section 1, supplied by an example or test.
DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

// Security policy for untrusted XML.
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities", false);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities", false);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
factory.setXIncludeAware(false);

Document document = factory.newDocumentBuilder()
    .parse(new InputSource(new StringReader(soapXml)));
~~~

`setNamespaceAware(true)` is mandatory when using QNames in XPath over DOM. Disabling DOCTYPE, external entities, and external access protects against **XXE**. Exact feature support can depend on the parser/provider; if a required security setting is unsupported, treat it as a configuration failure—**never catch the exception and continue parsing**. Also bound XML payload size, nesting depth, and processing resources appropriately for your deployment environment.

In real Spring-WS applications, messages may arrive as a `Source`, SAAJ, or streaming abstraction; do not assume a message is already a `Document` or convert every SOAP message to DOM on every request. This DOM snippet serves to teach XPath/JAXP and handle cases that genuinely require DOM traversal.

### 5.2. Declaring Prefix → Namespace URI Mappings

~~~java
import java.util.Collections;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathFactory;

Map<String, String> ns = Map.of(
    "s",   "http://schemas.xmlsoap.org/soap/envelope/",
    "o",   "urn:example:orders:v1",
    "obs", "urn:example:observability:v1"
);

XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new NamespaceContext() {

    @Override
    public String getNamespaceURI(String prefix) {
        Objects.requireNonNull(prefix, "prefix");
        if ("xml".equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        if ("xmlns".equals(prefix)) {
            return XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
        }
        return ns.getOrDefault(prefix, XMLConstants.NULL_NS_URI);
    }

    @Override
    public String getPrefix(String namespaceURI) {
        Objects.requireNonNull(namespaceURI, "namespaceURI");
        if (XMLConstants.XML_NS_URI.equals(namespaceURI)) {
            return "xml";
        }
        if (XMLConstants.XMLNS_ATTRIBUTE_NS_URI.equals(namespaceURI)) {
            return "xmlns";
        }
        for (Map.Entry<String, String> entry : ns.entrySet()) {
            if (entry.getValue().equals(namespaceURI)) {
                return entry.getKey();
            }
        }
        return null;
    }

    @Override
    public Iterator<String> getPrefixes(String namespaceURI) {
        String prefix = getPrefix(namespaceURI);
        return prefix == null
            ? Collections.emptyIterator()
            : Collections.singleton(prefix).iterator();
    }
});
~~~

The prefixes `s`, `o`, and `obs` are **mapping variables inside the query**, not requirements on how a partner writes prefixes in SOAP. If a partner writes `soap:Envelope` instead of `s:Envelope` while using the exact SOAP 1.1 URI, the XPath above still works.

### 5.3. Evaluating a Single Node, Node Set, and Scalar Values

~~~java
import javax.xml.xpath.XPathConstants;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

// Document document and XPath xpath created in previous snippets.
String base = "/s:Envelope/s:Body/o:CreateOrderRequest";

Node requestNode = (Node) xpath.evaluate(
    base, document, XPathConstants.NODE);

if (requestNode == null) {
    throw new IllegalArgumentException("Missing CreateOrderRequest payload");
}

// When the context node is requestNode, use relative paths.
String customerId = xpath.evaluate("o:customerId", requestNode);

NodeList items = (NodeList) xpath.evaluate(
    "o:items/o:item", requestNode, XPathConstants.NODESET);

for (int i = 0; i < items.getLength(); i++) {
    Node item = items.item(i);
    String sku = xpath.evaluate("@sku", item);
    String quantityText = xpath.evaluate("o:quantity", item);
    String category = xpath.evaluate("@o:category", item);
    System.out.printf("%s: %s (%s)%n", sku, quantityText, category);
}

String correlationId = xpath.evaluate(
    "/s:Envelope/s:Header/obs:Trace/obs:correlationId",
    document
);

Double totalQuantity = (Double) xpath.evaluate(
    "sum(o:items/o:item/o:quantity)",
    requestNode,
    XPathConstants.NUMBER
);
~~~

Expected output:

~~~text
customerId   = C-08
correlationId = req-123
A-01: 2 (physical)
B-02: 1 (service)
totalQuantity = 3.0
~~~

Distinguishing result types:

| `XPathConstants` Type | Typical Java Value Returned | Use Case |
| --- | --- | --- |
| `NODE` | `org.w3c.dom.Node` or `null` | Select a single node and test existence |
| `NODESET` | `org.w3c.dom.NodeList` | Iterate multiple elements/attributes |
| `STRING` | `String` | Read a string value |
| `NUMBER` | `Double` | `count()`, `sum()`, numeric expressions |
| `BOOLEAN` | `Boolean` | `boolean()`, predicates |

Calling `evaluate(expression, context)` without `returnType` returns a `String` per the JAXP API. Cast to `Node` or `NodeList` only when you pass the matching `XPathConstants` constant.

You can use `XPath.compile(...)` when evaluating an expression repeatedly, but do not assume `XPath` or `XPathExpression` instances are thread-safe across concurrent threads because the API does not guarantee thread safety. In concurrent services, manage object lifecycles appropriately.

## 6. Where Does XPath Fit in Spring Web Services?

### 6.1. Endpoint Mapping Relies on the Payload QName

Spring-WS can select an endpoint based on the root element inside the SOAP Body:

~~~java
@Endpoint
public class OrderEndpoint {
    private static final String ORDERS_NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = ORDERS_NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse createOrder(
            @RequestPayload CreateOrderRequest request) {
        // JAXB request/response types and business logic are illustrative.
        // Process data mapped per the XSD contract...
        return new CreateOrderResponse();
    }
}
~~~

Here `@PayloadRoot` inspects the QName of the payload root element; there is no need for XPath to locate `CreateOrderRequest` across the whole Envelope. When the goal is handling schema-stable requests/responses, **JAXB + XSD validation** is typically more type-safe and maintainable than extracting fields one by one with XPath.

XPath is useful when:

- Inspecting or extracting a few XML nodes for **diagnostics or tests**.
- Working with semi-structured XML at integration boundaries where requirements do not justify a rigid Java model.
- Selecting elements inside a controlled transformation, reporting query, or XML processing policy.

Do not use XPath as a substitute for contract-first design, contract namespaces, building SOAP clients with `WebServiceTemplate`, or representing errors with SOAP Faults.

### 6.2. Headers, Interceptors, and SOAP Faults

Headers can hold correlation IDs or security metadata; the Body holds the request payload or a SOAP Fault. Handle each region separately:

| SOAP Region | Data to Read | Approach |
| --- | --- | --- |
| Application Header | Correlation ID, routing metadata | Match exact QName; enforce format and trust policies |
| Body Request | Payload in the business XSD namespace | JAXB/endpoint mapping/validation; XPath for controlled queries when needed |
| Body Response | Contract-compliant success payload | JAXB unmarshalling or XML assertions |
| SOAP Fault | `Fault` with fault code and fault string/detail | Spring-WS/SOAP client fault handling; never cast to a success response |
| WS-Security Header | Signature, token, timestamp | WS-Security validator; **never determine validity via XPath checking token/signature presence** |

If querying a SOAP 1.1 Fault directly, its element is `{http://schemas.xmlsoap.org/soap/envelope/}Fault`. SOAP 1.2 uses a different Envelope namespace and Fault structure. Routing expressions written for SOAP 1.1 are not automatically compatible with SOAP 1.2.

In an interceptor, do not trust a `customerId` extracted via a document-wide query like `//o:customerId` as guaranteed to be the exact node the endpoint processes. When a SOAP message contains duplicate nodes—especially alongside XML Signatures—**validating one node while processing another** can create serious vulnerabilities. Rely on standard verification outputs from the WS-Security library and operate consistently on the verified payload object.

### 6.3. XPath Cannot Replace XSD/WSDL and JAXB

- **XSD** defines which XML is valid: elements, namespaces, order, types, and constraints.
- **WSDL** publishes service operations, bindings, and addresses.
- **JAXB** maps contract-compliant XML to Java types.
- **XPath** selects or computes values over nodes present in an XML tree.
- **SOAP client/endpoint** sends/receives messages and orchestrates processing.

An XPath expression succeeding **does not prove** that the XML complies with the XSD, that WS-Security checks passed, or that client and server agree on the same WSDL. Those guarantees require their own dedicated checks.

## 7. Security, Performance, and Compatibility

### 7.1. Avoiding XPath Injection

Never concatenate untrusted user input directly into an XPath expression:

~~~java
// Unsafe if sku is supplied externally.
String expression = "o:items/o:item[@sku='" + sku + "']";
~~~

If `sku` contains quotes or XPath syntax, the expression can break or alter its logic. JAXP lets you pass **XPath variables** through `XPathVariableResolver`:

~~~java
// sku is an input value already extracted from the request.
xpath.setXPathVariableResolver(name -> {
    if ("sku".equals(name.getLocalPart())
            && name.getNamespaceURI().isEmpty()) {
        return sku;
    }
    throw new IllegalArgumentException("Unknown XPath variable: " + name);
});

// Context = requestNode; sku is never concatenated into the query string.
NodeList matchingItems = (NodeList) xpath.evaluate(
    "o:items/o:item[@sku = $sku]",
    requestNode,
    XPathConstants.NODESET
);
~~~

In this example, `$sku` is an unnamespaced variable; `NamespaceContext` still resolves `o`. If you need multiple dynamic queries, allowlist approved expressions rather than letting clients supply raw XPath.

### 7.2. Reducing Risks from Broad Queries

Document-wide expressions using `//`, `*`, and `local-name()` can select unintended nodes, burn CPU on large XML, and confuse namespaces/versions. Aim to:

1. Start from a known node, such as the root element of the SOAP Body.
2. Specify explicit parent/child paths and namespace mappings.
3. Validate structure with XSD and enforce parser resource limits.
4. Avoid materializing huge SOAP documents into DOM when a streaming processor or JAXB fits better.

Even a syntactically valid `XPathExpression` without input bounds can become expensive when evaluated over deeply nested or wide documents.

### 7.3. Message Security Requires More Than "Picking the Right Node"

In enterprise integrations, HTTPS/TLS with valid certificates protects the transport channel; **WS-Security** (such as XML signatures, timestamps, and encryption) applies message-level protection per partner policy. When verifying signatures, use a proper WS-Security library such as WSS4J integration in Spring-WS, verifying the exact signed element and ensuring it matches the business element being processed. Never treat an XPath match as proof of signature validity, and never disable certificate verification to bypass connection errors.

Namespaces also participate in versioning: changing `urn:example:orders:v1` to `urn:example:orders:v2` changes the QName even if the local name remains `CreateOrderRequest`. Update contracts, endpoint mappings, XPath namespace contexts, and client compatibility tests together—not merely XML prefixes.

## 8. Testing Node Selection in a SOAP Project

| Test Case | Expectation | What It Verifies |
| --- | --- | --- |
| XML uses `ord:` prefix instead of default namespace, same URI | Same namespace-aware XPath still retrieves customer | XPath depends on URI, not XML prefix |
| XML changes `urn:example:orders:v1` to another URI | XPath `o:...` does not match | Namespace is part of QName |
| Unprefixed `sku`, prefixed `ord:category` | `@sku` and `@o:category` both match respectively | Attribute namespaces handled distinctly |
| Two `item` nodes, quantities 2 and 1 | `NODESET` has 2 nodes; `sum()` = 3 | Multi-node selection and aggregation |
| `customerId` omitted | `NODE` returns `null`; `STRING` may return `""` | Distinguish absent node from empty value |
| Header contains a namesake `customerId` element | Body-anchored path does not misselect | Path is sufficiently specific |
| XML with malicious DOCTYPE/external entity | Parser rejects per configuration | XXE prevention |
| SKU contains quotes and XPath characters | Query with `$sku` treats it as literal data | Injection prevention |
| Payload matches XPath but violates XSD | XSD validation rejects | XPath does not replace schema validation |
| Message has invalid WS-Security signature | Security policy rejects | Signatures are not verified with plain XPath |

In Spring-WS tests, you can use `MockWebServiceClient` to verify endpoints and XML responses, and `MockWebServiceServer` for clients. Beyond XPath assertions, test against real XSD/WSDL files, verify faults on namespace mismatches, and test security policies with partner systems. XPath unit tests do not replace SOAP transport, certificate, or cross-platform client compatibility tests.

## 9. Common Errors and How to Fix Them

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Expression returns empty even though tag is visible in XML | Element is in a default namespace while XPath omits prefix | Print `namespace-uri()` and add `NamespaceContext` |
| XML displays a different prefix than XPath | Misunderstanding that prefixes must match | Compare namespace URI, not prefix string |
| `@o:sku` returns empty | `sku` attribute has no namespace | Use `@sku` |
| From `item`, `o:customerId` returns empty | Wrong context node | Use the proper relative path or explicit `../..` |
| `//o:item[1]` returns more than one node | Positional predicate applies per parent group | Use `(//o:item)[1]` or an explicit path |
| `STRING` returns `""` without showing whether node is missing | String value of an empty node-set is empty string | Query `NODE` or `BOOLEAN` |
| `sum()` returns `NaN` | Quantity value cannot convert to a number | Enforce XSD validation and check input |
| Query succeeds, yet endpoint is not matched | Payload root QName differs from mapping | Compare SOAP Body namespace/localPart with `@PayloadRoot` |
| Parser or security middleware rejects XML | DOCTYPE/XXE, SOAP version, signature, or timestamp | Check errors at the exact failing layer; avoid disabling protections |
| Large XML processes slowly | DOM + broad `//` or repeated evaluations | Narrow paths, or switch to JAXB/streaming where appropriate |

## 10. Self-Check Exercises

Using the XML in Section 1, try answering before reading the suggested answers:

1. Why does `/s:Envelope/s:Body/CreateOrderRequest` fail to select the payload while `/s:Envelope/s:Body/o:CreateOrderRequest` succeeds?
2. How does `@sku` differ from `@o:category` even though both attributes sit on the same `item` element?
3. What relative expression selects the quantity of the line with `sku="B-02"` when the context node is `CreateOrderRequest`?
4. Why should you use `NODE` when checking whether `customerId` exists, instead of fetching `STRING`?
5. Should you use `//*[local-name()='CreateOrderRequest']` to select a digitally signed payload in a WS-Security pipeline? Why or why not?
6. When a partner changes the XML prefix while keeping the same namespace URI, do you need to modify the XPath `o:customerId`? What if they change the namespace URI itself?

**Suggested answers:** (1) XPath 1.0 does not automatically apply the document's default namespace to unprefixed names; (2) `sku` is in no namespace while `ord:category` is in the orders namespace; (3) `o:items/o:item[@sku='B-02']/o:quantity`; (4) an absent node converts to an empty string just like an empty-content node; (5) no, because ignoring namespace/context can pick the wrong node and does not verify the signature; (6) no change needed when the URI stays the same, but mappings and contracts must be updated when the URI changes.

**Key takeaway:** In XML/SOAP, selecting data properly means selecting the **right QName, the right position in the tree, and the right context node**. XPath is a query tool; XSD/WSDL contracts, JAXB, Spring-WS endpoints, SOAP Faults, and XML/WS-Security layers each retain their own responsibilities in a reliable integration system.
