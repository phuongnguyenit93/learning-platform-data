# XPathExpression, XPathOperations, and Namespace-Aware Data Extraction

> **Chapter:** Direct XML Processing  
> **Module:** SPRING_WEB_SERVICES — building contract-first SOAP services with Spring Web Services (Spring-WS), designing XSD/WSDL, JAXB mapping, building endpoints and SOAP clients; while controlling SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability across enterprise systems.

## 1. Objectives and Context

Not every SOAP endpoint needs a full generated JAXB class for each request. When you only need to read a few fields, support legacy XML contracts with many extension elements, or extract data from an existing XML document, you can use **XPath** to query the XML tree directly.

Spring-WS provides two API families in the `org.springframework.xml.xpath` package:

- **`XPathExpression`:** a **pre-compiled** XPath expression created via `XPathExpressionFactory` or `XPathExpressionFactoryBean`, evaluated against an `org.w3c.dom.Node`.
- **`XPathOperations`:** an interface evaluating an XPath string expression at call time against a `javax.xml.transform.Source` context; typical implementations are `Jaxp13XPathTemplate` and `JaxenXPathTemplate`.

XPath selects elements accurately, yet **does not replace XSD validation, JAXB when a large model is needed, or business authorization checks**. This lesson focuses on using both APIs properly and, most importantly, querying by **namespace URI + local name** rather than relying on the XML prefix appearing on the wire.

After this lesson, you should be able to:

1. Write XPath 1.0 expressions to extract an element, attribute, string, number, boolean, or multiple nodes.
2. Explain why `//invoiceId` usually returns nothing when XML uses a default namespace.
3. Build a prefix → namespace URI map and apply the same XPath to XML instances with different prefixes.
4. Distinguish `XPathExpression.evaluateAsString(Node)` from `XPathOperations.evaluateAsString(String, Source)`.
5. Write an `@Endpoint` reading a SOAP payload with DOM/XPath and building an XSD/WSDL-compliant response.
6. Test namespace errors, missing fields, duplicate nodes, XML security, and regression checks with an independent SOAP client.

## 2. Sample Data: A Namespaced SOAP Request

Example invoice service receiving a request with an invoice ID, customer, and line items. SOAP 1.1 Envelope:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:invoices:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <inv:GetInvoiceRequest>
      <inv:invoiceId>INV-1001</inv:invoiceId>
      <inv:customer>
        <inv:id>CUS-009</inv:id>
        <inv:displayName>Nguyễn An</inv:displayName>
      </inv:customer>
      <inv:lines>
        <inv:line status="ACTIVE">
          <inv:sku>BOOK-01</inv:sku>
          <inv:quantity>2</inv:quantity>
          <inv:unitPrice>125000.50</inv:unitPrice>
        </inv:line>
        <inv:line status="CANCELLED">
          <inv:sku>PEN-02</inv:sku>
          <inv:quantity>1</inv:quantity>
          <inv:unitPrice>18000.00</inv:unitPrice>
        </inv:line>
      </inv:lines>
    </inv:GetInvoiceRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

In Spring-WS, `@RequestPayload Element` typically supplies the `inv:GetInvoiceRequest` element directly. Thus, the **context node** for XPath is the payload root rather than the entire SOAP Envelope.

~~~mermaid
flowchart TD
    A["SOAP Envelope"] --> B["SOAP Body"]
    B --> C["Payload root: GetInvoiceRequest"]
    C --> D["invoiceId"]
    C --> E["customer"]
    E --> F["id"]
    E --> G["displayName"]
    C --> H["lines"]
    H --> I["line 1: ACTIVE"]
    H --> J["line 2: CANCELLED"]
    I --> K["sku / quantity / unitPrice"]
    J --> L["sku / quantity / unitPrice"]
~~~

With payload root `GetInvoiceRequest`, we can select the invoice ID with:

~~~xpath
./i:invoiceId
~~~

Here `i` is an **XPath expression prefix** bound by the application to namespace URI `urn:example:invoices:v1`. It **does not have to match** the `inv` prefix in the incoming XML request.

### 2.1. A Minimal XSD for the Example

The XSD defines the exact types, order, and namespaces agreed between SOAP peers:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:invoices:v1"
    targetNamespace="urn:example:invoices:v1"
    elementFormDefault="qualified">

  <xs:element name="GetInvoiceRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="invoiceId" type="xs:string"/>
        <xs:element name="customer">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="id" type="xs:string"/>
              <xs:element name="displayName" type="xs:string"
                          minOccurs="0"/>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
        <xs:element name="lines">
          <xs:complexType>
            <xs:sequence>
              <xs:element name="line" minOccurs="1"
                          maxOccurs="unbounded">
                <xs:complexType>
                  <xs:sequence>
                    <xs:element name="sku" type="xs:string"/>
                    <xs:element name="quantity"
                                type="xs:positiveInteger"/>
                    <xs:element name="unitPrice" type="xs:decimal"/>
                  </xs:sequence>
                  <xs:attribute name="status"
                                type="xs:string"
                                use="required"/>
                </xs:complexType>
              </xs:element>
            </xs:sequence>
          </xs:complexType>
        </xs:element>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetInvoiceResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="invoiceId" type="xs:string"/>
        <xs:element name="accepted" type="xs:boolean"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

The `GetInvoiceRequest` and `GetInvoiceResponse` elements are typically referenced by WSDL 1.1 document/literal via `wsdl:part/@element`. `elementFormDefault="qualified"` places **child elements** in `urn:example:invoices:v1`. Conversely, attribute `status` has no prefix because local attributes default to **unqualified** unless `attributeFormDefault` is set to `qualified`.

**Note:** This XSD leaves `status` as an arbitrary string to focus on XPath. A real service might constrain it via an enum, `pattern`, or dedicated simple type; XPath does not enforce those constraints automatically.

## 3. XPath 1.0: Syntax to Use Correctly

Spring-XML supports XPath via JAXP/Jaxen. For enterprise SOAP compatibility, start with **standard XPath 1.0 expressions** rather than assuming the runtime supports XPath 2.0/3.x.

| Expression from Payload Root | Result | Notes |
|---|---|---|
| `./i:invoiceId` | Direct child `invoiceId` element under root | `.` means the current context |
| `string(./i:invoiceId)` | String `INV-1001` | Returns as string |
| `normalize-space(./i:invoiceId)` | String with leading/trailing whitespace stripped and runs collapsed | Do not apply automatically if whitespace is meaningful |
| `./i:customer/i:id` | Customer's `id` element | Parent–child path |
| `./i:lines/i:line` | Both `line` nodes | Used with node-list methods |
| `./i:lines/i:line[1]` | First line item | Positional XPath predicate |
| `./i:lines/i:line[@status='ACTIVE']` | Lines with `status="ACTIVE"` | `@status` has no namespace |
| `./i:lines/i:line[@status='ACTIVE']/i:sku` | SKUs of ACTIVE lines | Filter before selecting child |
| `count(./i:lines/i:line)` | `2` | Numeric XPath result is a `double` |
| `boolean(./i:customer/i:id)` | `true` if node exists | Does not check schema content validity |
| `./i:lines/i:line[last()]/i:sku` | SKU of the last line | `last()` predicate |
| `.//i:sku` | `sku` at any depth under context | Broader than an explicit path |

**Distinguishing `/`, `./`, and `//`**:

- `/i:GetInvoiceRequest/...` is an absolute XPath from the document root; works when the full document is the context or the engine resolves the context node's owner document appropriately.
- `./i:invoiceId` reads direct children **of the context node**. This is clearest when `@RequestPayload Element` supplies `GetInvoiceRequest`.
- `.//i:invoiceId` searches at any depth below the context. It may accidentally match another deeply nested `invoiceId` as the schema evolves.
- `//i:invoiceId` searches broadly across the document tree, hiding structural errors. Never use it as a "quick workaround" for forgetting namespaces.

### 3.1. XPath Distinguishes Elements and Attributes

Because `status` is an **unnamespaced** attribute, the right predicate is:

~~~xpath
./i:lines/i:line[@status='ACTIVE']
~~~

If you wrote `@i:status`, XPath would look for an attribute in `urn:example:invoices:v1`, which differs from the unprefixed `status` attribute in the sample.

### 3.2. `string`, `boolean`, and `number` Functions Have Specific Semantics

- `string(node-set)` in XPath 1.0 returns the **string-value of the first node in document order**; it does not verify that exactly one node exists.
- `boolean(node-set)` only tests whether the node-set is non-empty, not whether the text is non-empty or formatted validly.
- `number(...)` produces an XPath `double`; if non-convertible, it yields `NaN`. For money/currency, **never use `double` results for financial calculations**.
- `count(...)` returns a number, not a node list.
- `normalize-space(...)` can be convenient for code-like fields, yet alters whitespace; use only if allowed by the contract.

In business checks, distinguish "node absent", "single node with empty string", "multiple nodes", and "node with invalid value". A single `evaluateAsString` call does not enforce all of these.

## 4. Namespaces in XPath: The Biggest Pitfall

### 4.1. XPath Prefixes Are Defined by the Application

An XML client can send the exact same payload in any of these three forms:

~~~xml
<inv:GetInvoiceRequest xmlns:inv="urn:example:invoices:v1">
  <inv:invoiceId>INV-1001</inv:invoiceId>
</inv:GetInvoiceRequest>
~~~

~~~xml
<x:GetInvoiceRequest xmlns:x="urn:example:invoices:v1">
  <x:invoiceId>INV-1001</x:invoiceId>
</x:GetInvoiceRequest>
~~~

~~~xml
<GetInvoiceRequest xmlns="urn:example:invoices:v1">
  <invoiceId>INV-1001</invoiceId>
</GetInvoiceRequest>
~~~

All three instances (with other XSD fields omitted to highlight QNames) share the exact same root QName and child QName. `./i:invoiceId` will find the field in all three **provided** the XPath namespace map binds `i → urn:example:invoices:v1`.

**Never depend on the sender's `inv` prefix.** Prefixes are aliases, not part of an element's identity. What matters is the `{namespaceURI}localName` pair.

### 4.2. XML Default Namespaces Do Not Apply to Unprefixed XPath Names

This is a common trap:

~~~xpath
./invoiceId
~~~

That expression looks for an `invoiceId` element with **no namespace**, even when the XML declares `xmlns="urn:example:invoices:v1"`.

To match a namespaced element, bind an XPath prefix and write:

~~~xpath
./i:invoiceId
~~~

The namespace map is **configuration data for the XPath evaluator**, for example:

~~~java
import java.util.Map;

private static final String NS = "urn:example:invoices:v1";

private static final Map<String, String> XPATH_NAMESPACES =
        Map.of("i", NS);
~~~

You can rename `i` to `a`, `invoice`, or anything else as long as **the XPath expression and namespace map match**. `Map.of` creates an unmodifiable map in modern Java, ideal for static configuration.

### 4.3. Multiple Namespaces in the Same Document

In SOAP, the Envelope namespace differs from the payload namespace:

~~~text
SOAP 1.1 Envelope:
http://schemas.xmlsoap.org/soap/envelope/

Business payload:
urn:example:invoices:v1
~~~

If the XPath context is the **entire Envelope**, an absolute query could be:

~~~xpath
/s:Envelope/s:Body/i:GetInvoiceRequest/i:invoiceId
~~~

Both prefixes must be registered:

~~~java
Map<String, String> namespaces = Map.of(
    "s", "http://schemas.xmlsoap.org/soap/envelope/",
    "i", "urn:example:invoices:v1"
);
~~~

If the context is **`@RequestPayload Element`**, you are already on the `GetInvoiceRequest` root and should use relative path `./i:invoiceId`. An Envelope-level expression will **not** work when given only the payload node; that failure is a **context node** mismatch, not necessarily a wrong namespace.

When a child element belongs to a third-party namespace, such as `{urn:partner:common:v1}referenceId`, bind a dedicated prefix `c` and use `c:referenceId`. Your service's XSD must properly declare/import/wildcard that element; XPath finding a node does not mean the message is schema-valid.

### 4.4. Should You Use local-name() Instead of Namespaces?

A "band-aid" expression like:

~~~xpath
./*[local-name()='invoiceId']
~~~

can match elements in the wrong namespace. When multiple namespaces share a local name, the risk of reading the wrong data rises. If you need a generic XPath while **still checking the QName**, you could write:

~~~xpath
./*[local-name()='invoiceId'
    and namespace-uri()='urn:example:invoices:v1']
~~~

However, prefix + namespace map is clearer, easier to read, and easier to review for a known contract. Reserve `local-name()`/`namespace-uri()` for places genuinely needing dynamic XML inspection and test them thoroughly.

## 5. `XPathExpression`: Compiling XPath When Expressions Are Known

Spring-XML defines `org.springframework.xml.xpath.XPathExpression` as an abstraction for a compiled expression. Build it via `XPathExpressionFactory.createXPathExpression(...)`:

~~~java
import java.util.Map;
import org.springframework.xml.xpath.XPathExpression;
import org.springframework.xml.xpath.XPathExpressionFactory;
import org.w3c.dom.Element;

public final class InvoiceXPathReader {
    private static final String NS = "urn:example:invoices:v1";

    public String readInvoiceId(Element payload) {
        XPathExpression expression =
                XPathExpressionFactory.createXPathExpression(
                        "./i:invoiceId",
                        Map.of("i", NS));

        return expression.evaluateAsString(payload);
    }
}
~~~

**Important API note:** Spring-XML's `XPathExpression` **is not** the JDK's `javax.xml.xpath.XPathExpression` interface, even though Spring may use JAXP under the hood. Methods on Spring's `XPathExpression` take a **`Node`**, not a `Source` or expression string on each call.

This example creates the expression inside the method to show self-contained usage and avoid sharing a single evaluator across requests. In high-throughput applications, pre-compile/configure and reuse according to **thread-safety guarantees supported by the implementation**; never assume every underlying `javax.xml.xpath.XPathExpression` is thread-safe. Verify concurrency for your project's specific resolver or create per-invocation evaluators.

### 5.1. Core Methods

| `XPathExpression` Method | Return Type | Purpose |
|---|---|---|
| `evaluateAsString(Node)` | `String` | String value of the result |
| `evaluateAsBoolean(Node)` | `boolean` | Evaluate XPath boolean condition |
| `evaluateAsNumber(Node)` | `double` | Evaluate numeric expression |
| `evaluateAsNode(Node)` | `Node` | Retrieve a single selected node |
| `evaluateAsNodeList(Node)` | `List<Node>` | Retrieve all matching nodes |
| `evaluateAsObject(Node, NodeMapper<T>)` | `T` | Map a single node to a Java object |
| `evaluate(Node, NodeMapper<T>)` | `List<T>` | Map a list of nodes |

Easily confused method names: `XPathExpression` uses **`evaluateAsNumber`**, whereas `XPathOperations` uses **`evaluateAsDouble`**. Their API signatures are not identical.

### 5.2. Picking the Right Result Type to Avoid Misreads

An XPath selecting a node, such as:

~~~xpath
./i:invoiceId
~~~

can be evaluated for three different goals:

~~~java
XPathExpression expr =
        XPathExpressionFactory.createXPathExpression(
                "./i:invoiceId", Map.of("i", NS));

Node node = expr.evaluateAsNode(payload);
String value = expr.evaluateAsString(payload);
List<Node> nodes = expr.evaluateAsNodeList(payload);
~~~

- `evaluateAsNode` helps detect a **missing node** (typically returning `null`) before reading text.
- `evaluateAsString` is handy when you just want a scalar string, but never treat it as proof that exactly one node exists.
- `evaluateAsNodeList` fits when enforcing **exactly one node** or iterating over multiple lines.

Example enforcing exactly one `invoiceId`:

~~~java
XPathExpression idExpr =
        XPathExpressionFactory.createXPathExpression(
                "./i:invoiceId", Map.of("i", NS));

List<Node> matches = idExpr.evaluateAsNodeList(payload);
if (matches.size() != 1) {
    throw new IllegalArgumentException(
            "Exactly one invoiceId element is required");
}

String invoiceId = matches.get(0).getTextContent().trim();
if (invoiceId.isEmpty()) {
    throw new IllegalArgumentException("invoiceId must not be blank");
}
~~~

This is an application-layer check; it **does not replace** an XSD validator, yet demonstrates how to handle unexpected XPath node-sets.

### 5.3. Using NodeMapper to Map Multiple Nodes

Spring-XML's `NodeMapper<T>` defines `mapNode(Node node, int nodeNum)`, which takes two parameters rather than a single-argument lambda:

~~~java
import java.util.List;
import org.springframework.xml.xpath.XPathExpression;
import org.springframework.xml.xpath.XPathExpressionFactory;
import org.w3c.dom.Node;

XPathExpression lineExpr =
        XPathExpressionFactory.createXPathExpression(
                "./i:lines/i:line[@status='ACTIVE']",
                Map.of("i", NS));

List<String> activeSkus = lineExpr.evaluate(
        payload,
        (Node line, int nodeNum) -> {
            XPathExpression skuExpr =
                    XPathExpressionFactory.createXPathExpression(
                            "./i:sku", Map.of("i", NS));
            Node sku = skuExpr.evaluateAsNode(line);
            if (sku == null) {
                throw new IllegalArgumentException(
                        "Missing sku at index " + nodeNum);
            }
            return sku.getTextContent().trim();
        });
~~~

This ensures the second XPath evaluates relative to **each `line` context node**, not the request root. Under high traffic, pre-compile expressions per your application's thread-safety policy instead of compiling `skuExpr` repeatedly inside the callback. Here the priority is demonstrating **context semantics and the `NodeMapper` signature**.

## 6. `XPathOperations`: Flexibility with Per-Call XPath Strings

`XPathOperations` is another interface in Spring-XML:

~~~java
org.springframework.xml.xpath.XPathOperations
~~~

Common implementations:

- `Jaxp13XPathTemplate` — backed by Java's JAXP XPath, built into modern JVMs.
- `JaxenXPathTemplate` — backed by Jaxen when configured with the corresponding dependency.

`XPathOperations` lets you pass the XPath string at call time, convenient when many expressions are needed or queries vary in a controlled way. API docs also note that templates do not use pre-compiled expressions like `XPathExpression`; for fixed hot-path queries, consider compiled expressions with appropriate reuse policies.

### 6.1. Configuring Jaxp13XPathTemplate with a Namespace Map

~~~java
import java.util.Map;
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;

import org.springframework.xml.xpath.Jaxp13XPathTemplate;
import org.springframework.xml.xpath.XPathOperations;
import org.w3c.dom.Element;

public class InvoiceOperationsReader {
    private static final String NS = "urn:example:invoices:v1";

    private final XPathOperations xpath;

    public InvoiceOperationsReader() {
        Jaxp13XPathTemplate template = new Jaxp13XPathTemplate();
        template.setNamespaces(Map.of("i", NS));
        this.xpath = template;
    }

    public String invoiceId(Element payload) {
        Source source = new DOMSource(payload);
        return xpath.evaluateAsString(
                "./i:invoiceId", source);
    }

    public double lineCount(Element payload) {
        return xpath.evaluateAsDouble(
                "count(./i:lines/i:line)",
                new DOMSource(payload));
    }
}
~~~

Notes:

- `XPathOperations` takes **`String expression` and `Source context`** on each call, not a `Node` directly like `XPathExpression`.
- `setNamespaces(Map<String, String>)` is called on `Jaxp13XPathTemplate` before use; never mutate the namespace map concurrently while requests are being served.
- `DOMSource(payload)` bridges a DOM `Element` to a JAXP `Source`.
- `lineCount` returns `double` per XPath 1.0 semantics; even for integer counts, the API return type is `double`.
- Some `Source` types like streams can only be read once. To run multiple XPath expressions, use a safely prepared DOM or supply a fresh `Source` per pass.

### 6.2. `XPathOperations` Method Summary

| Method | Return Type | Comparison with `XPathExpression` |
|---|---|---|
| `evaluateAsString(String, Source)` | `String` | Expression passed as parameter instead of compiled field |
| `evaluateAsBoolean(String, Source)` | `boolean` | Evaluates true/false condition |
| `evaluateAsDouble(String, Source)` | `double` | Semantic counterpart to `evaluateAsNumber(Node)` |
| `evaluateAsNode(String, Source)` | `Node` | Selects a single node |
| `evaluateAsNodeList(String, Source)` | `List<Node>` | Selects multiple nodes |
| `evaluateAsObject(String, Source, NodeMapper<T>)` | `T` | Maps a single node |
| `evaluate(String, Source, NodeMapper<T>)` | `List<T>` | Maps a list of nodes |
| `evaluate(String, Source, NodeCallbackHandler)` | `void` | Callback handling each node |

Different versions may use different nullability annotations; check the API Javadoc of your actual dependency version, especially when no node matches.

### 6.3. Querying Multiple Line Items with `XPathOperations`

~~~java
XPathOperations xpath = /* bean configured with namespace i */;

List<Node> lineNodes = xpath.evaluateAsNodeList(
        "./i:lines/i:line",
        new DOMSource(payload));

List<String> activeSkus = xpath.evaluate(
        "./i:lines/i:line[@status='ACTIVE']",
        new DOMSource(payload),
        (node, nodeNum) -> {
            // node is currently <i:line>; DOM can be inspected here.
            // For rich business models, extract the mapper into its own class.
            return node.getTextContent().trim();
        });
~~~

`lineNodes` holds `Node`s; `activeSkus` in the snippet above would actually return **all concatenated text of the line**, not just the SKU field. To return only SKUs, point the XPath directly to `./i:lines/i:line[@status='ACTIVE']/i:sku` and map each SKU node's text:

~~~java
List<String> skus = xpath.evaluate(
        "./i:lines/i:line[@status='ACTIVE']/i:sku",
        new DOMSource(payload),
        (node, nodeNum) -> node.getTextContent().trim());
~~~

This is a strength of XPath: targeting the exact node rather than pulling all descendant text and splitting strings manually.

## 7. Comparing the Two APIs and Choosing Between Them

| Criterion | `XPathExpression` | `XPathOperations` |
|---|---|---|
| Construction | `XPathExpressionFactory.createXPathExpression(expression, namespaces)` | Choose `Jaxp13XPathTemplate`/`JaxenXPathTemplate` |
| Where is XPath stored? | Compiled when the object is created | String passed on each call |
| Context | `org.w3c.dom.Node` | `javax.xml.transform.Source` |
| Scalar example | `evaluateAsString(node)` | `evaluateAsString(xpath, source)` |
| Number example | `evaluateAsNumber(node)` | `evaluateAsDouble(xpath, source)` |
| Namespaces | Map passed at compile time | `setNamespaces(map)` on template |
| Flexibility | Lower; fixed expression | Higher; many different expressions |
| Performance | Avoids re-parsing/compiling expressions; verify concurrency | May parse expression per call depending on implementation |
| Best fit | Repeated queries, fixed structure | XML utilities, controlled flexible queries |

**Practical choice:** Not every endpoint has to use XPath. When the schema is stable and requests carry many business fields needing full validation and serialization, **JAXB from XSD** is usually easier to maintain. XPath fits better when reading a small subset of fields, inspecting specific attributes/nested nodes, or analyzing an existing XML document.

## 8. Namespaces and XPath Inside a Spring-WS `@Endpoint`

Below is an endpoint reading `GetInvoiceRequest` via `XPathOperations` and returning `GetInvoiceResponse` via DOM. It preserves contract-first semantics: request and response must match the XSD in Section 2.

~~~java
package com.example.invoice.endpoint;

import java.util.List;
import java.util.Map;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.xpath.Jaxp13XPathTemplate;
import org.springframework.xml.xpath.XPathOperations;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;

@Endpoint
public class InvoiceEndpoint {
    private static final String NS = "urn:example:invoices:v1";

    private final XPathOperations xpath;

    public InvoiceEndpoint() {
        Jaxp13XPathTemplate template = new Jaxp13XPathTemplate();
        template.setNamespaces(Map.of("i", NS));
        this.xpath = template;
    }

    @PayloadRoot(namespace = NS, localPart = "GetInvoiceRequest")
    @ResponsePayload
    public Source getInvoice(@RequestPayload Element request)
            throws ParserConfigurationException {

        List<Node> ids = xpath.evaluateAsNodeList(
                "./i:invoiceId", new DOMSource(request));
        if (ids.size() != 1) {
            throw new IllegalArgumentException(
                    "Exactly one invoiceId is required");
        }

        String invoiceId = ids.get(0).getTextContent().trim();
        if (invoiceId.isEmpty()) {
            throw new IllegalArgumentException(
                    "invoiceId must not be blank");
        }

        // Counting line items via XPath; never use double for
        // currency math or high-precision values.
        double count = xpath.evaluateAsDouble(
                "count(./i:lines/i:line)",
                new DOMSource(request));
        boolean accepted = count > 0;

        Document doc = DocumentBuilderFactory
                .newInstance().newDocumentBuilder().newDocument();

        Element root = doc.createElementNS(
                NS, "i:GetInvoiceResponse");
        root.setAttributeNS(
                "http://www.w3.org/2000/xmlns/",
                "xmlns:i", NS);
        doc.appendChild(root);

        Element idElement = doc.createElementNS(NS, "i:invoiceId");
        idElement.setTextContent(invoiceId);
        root.appendChild(idElement);

        Element result = doc.createElementNS(NS, "i:accepted");
        result.setTextContent(Boolean.toString(accepted));
        root.appendChild(result);

        return new DOMSource(root);
    }
}
~~~

Key points:

1. `@PayloadRoot(namespace, localPart)` dispatches by the **request root QName**; it does not run XPath to pick the method.
2. `@RequestPayload Element` already provides the DOM payload; `./i:invoiceId` is a **relative** path to a child of the payload.
3. `XPathOperations` uses its own prefix map. `i` need not match the SOAP client's `inv` prefix.
4. `evaluateAsNodeList` detects missing/duplicate fields; `count(...)` illustrates a numeric result.
5. `@ResponsePayload Source` returns a DOM payload with QName `{urn:example:invoices:v1}GetInvoiceResponse`. Spring-WS wraps it in the SOAP Envelope.
6. `setTextContent` avoids XML escaping bugs when values contain `&`, `<`, or special characters.
7. `DocumentBuilderFactory.newInstance().newDocumentBuilder().newDocument()` **only creates a new document**, without parsing untrusted XML here. The parser reading client XML must be hardened by the framework/infrastructure.

This logic is illustrative; in production, acceptance must come from a real business service, authorization, and validation. Never compute invoice totals or make transaction decisions using XPath `count(...)` alone. Notably, **this endpoint does not run XSD validation automatically** merely because a schema sits on the classpath.

### 8.1. Sample SOAP Response

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:i="urn:example:invoices:v1">
  <soapenv:Body>
    <i:GetInvoiceResponse>
      <i:invoiceId>INV-1001</i:invoiceId>
      <i:accepted>true</i:accepted>
    </i:GetInvoiceResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

With JAXB/CXF SOAP clients, XML prefixes may vary, yet QNames and child element order must obey the XSD/WSDL. If a partner's WSDL uses a different namespace or root element name, update the **contract and annotations**, not just the XPath.

## 9. Payload XPath vs. Querying the Full SOAP Envelope/Header

In Spring-WS, `@RequestPayload Element` passes **the XML payload** of the SOAP Body into the method. You do not automatically receive the full SOAP Envelope:

~~~text
Envelope
├── Header
│   └── wsse:Security / correlation ID / metadata...
└── Body
    └── i:GetInvoiceRequest   ← @RequestPayload Element
        ├── i:invoiceId
        ├── i:customer
        └── i:lines
~~~

Therefore:

~~~xpath
./i:invoiceId
~~~

makes sense when the context is the payload element. By contrast, an expression like:

~~~xpath
/s:Envelope/s:Header/m:correlationId
~~~

**cannot** work when you only supply `Element GetInvoiceRequest`. To read SOAP Headers, use Spring-WS SOAP message/header APIs or supported annotations with their own namespace bindings; never write an XPath assuming the payload node contains the Envelope Header.

### 9.1. Why Does This Distinction Matter?

- **Dispatch:** `@PayloadRoot` routes based on the request payload root QName, not an arbitrary XPath.
- **Security:** WS-Security typically lives in the SOAP Header. Security headers must be processed and verified by a compliant WS-Security component—**never read a few fields with XPath and treat that as successful authentication**.
- **Tracing:** a correlation ID in the Header differs from business data in the Body; it can be spoofed unless the source is verified.
- **Contract:** WSDL/XSD defines payloads and headers per binding; not every header appears in the request Body XSD.
- **Validation:** validating the Body against XSD does not prove the SOAP Header is valid or that signatures/MTOM attachments were handled correctly.

Example header:

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:metadata:v1">
  <meta:correlationId>REQ-001</meta:correlationId>
</soapenv:Header>
~~~

This header has QName `{urn:example:metadata:v1}correlationId`, distinct from `invoiceId` in the invoice namespace. To extract it, bind `meta → urn:example:metadata:v1` for the appropriate XPath context **or** use the built-in header API—do not query `./i:invoiceId` on the payload.

## 10. Choosing Node, DOMSource, StreamSource, and XML Reading Strategies

Spring-XML supports two styles:

- `XPathExpression` operates on `org.w3c.dom.Node`, such as `Document` or `Element`.
- `XPathOperations` operates on `javax.xml.transform.Source`, such as `DOMSource`, `SAXSource`, or `StreamSource` depending on what is passed and the runtime.

### 10.1. Node and DOMSource

When an endpoint receives `Element request`:

~~~java
Element request = ...;                  // Payload root supplied by Spring-WS.
Node contextNode = request;             // Use with XPathExpression.
Source source = new DOMSource(request); // Use with XPathOperations.
~~~

This reuses the already-parsed DOM. If a Java method accepts `Source` rather than `Element`, use `XPathOperations` or a handler compatible with `Source`; never assume every `Source` can be cast to `DOMSource`.

### 10.2. StreamSource Can Be Consumed Once

A `StreamSource` backed by an `InputStream` may be exhausted once an XPath template converts it into a tree for querying. Do not run multiple expressions over the **same stream** without a way to recreate the source. When multiple fields must be read, you can:

1. Convert **once** to DOM using a securely configured parser.
2. Run `XPathExpression` over that DOM node for multiple queries.
3. Or call `XPathOperations` with fresh `DOMSource` wrappers pointing to the same DOM element.
4. Enforce size limits to avoid holding overly large XML documents on the heap.

Before optimizing, measure real workloads: DOM suits small/medium payloads needing random queries; for huge XML/MTOM payloads, streaming XML (SAX/StAX) and piecewise processing may fit better. Because XPath fundamentally operates on a tree model, account for tree construction/retention costs in your implementation.

### 10.3. When Parsing XML Yourself, Enable Namespace Awareness and Hardening

Once Spring-WS has parsed the request into a payload `Element`, there is no need to serialize it back to a string and parse it a second time. However, if the application parses non-SOAP XML or unit test fixtures with a DOM parser, ensure:

~~~java
import java.io.InputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

DocumentBuilderFactory factory =
        DocumentBuilderFactory.newInstance();

factory.setNamespaceAware(true);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

// Typically supported by Xerces;
// if unsupported by the provider, fail closed and reconfigure.
factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true);

factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

// Also configure ACCESS_EXTERNAL_DTD/SCHEMA per provider and
// enforce resource limits at the parser/HTTP layer.
try (InputStream stream = trustedInputStream()) {
    Document document =
            factory.newDocumentBuilder().parse(stream);
}
~~~

`trustedInputStream()` is a hypothetical method the application must define. This snippet focuses on parser configuration, not a standalone program. **Never** swallow exceptions when a provider lacks a security feature: fix the configuration or parser before handling untrusted XML. In a real stack, also block external general/parameter entities, restrict external DTD/schema access per provider, and cap depth, size, and resources.

Two pitfalls worth remembering:

- If you forget `setNamespaceAware(true)` when parsing DOM manually, prefixed/namespaced XPath queries will fail to match nodes.
- Calling `DocumentBuilderFactory.newInstance().newDocumentBuilder().newDocument()` solely to create a new response DOM parses no XML input, so XXE risks differ from parsers reading network data.

## 11. Dynamic XPath and XPath Injection Risks

Building expressions by **concatenating user input** introduces injection risks analogous to other query languages.

**Avoid** code like:

~~~java
String statusFromClient = ...; // Untrusted input.
String expression =
        "./i:lines/i:line[@status='" + statusFromClient + "']";
~~~

If input contains quotes, `]`, or XPath syntax, the query's meaning can be altered, matching unintended nodes or causing syntax failures. This is **XPath injection**, and querying an in-memory DOM rather than a database does not prevent it.

### 11.1. Use Fixed XPath to Select Nodes, Compare Values in Java

When filtering a simple attribute, keep the XPath fixed:

~~~java
XPathExpression lineExpr =
        XPathExpressionFactory.createXPathExpression(
                "./i:lines/i:line",
                Map.of("i", NS));

List<Node> matching = new java.util.ArrayList<>();
for (Node node : lineExpr.evaluateAsNodeList(payload)) {
    if (!(node instanceof org.w3c.dom.Element line)) {
        continue;
    }

    // DOM API retrieves the unnamespaced attribute.
    String actual = line.getAttribute("status");
    if ("ACTIVE".equals(actual)) {
        matching.add(line);
    }
}
~~~

From `List<Node> matching`, proceed to read SKU/quantity per the XSD. In Java 17+, `instanceof ... line` pattern matching is supported; on older JDKs, use an explicit cast.

If dynamic XPath is truly required, build a **whitelist** of reviewed queries or use an XPath variable API explicitly supported by your implementation; avoid inventing fragile string-escaping schemes for untrusted input. Also enforce business authorization so clients cannot drive arbitrary XPath queries against sensitive documents.

### 11.2. Do Not Confuse XPath Checks with Authentication

Expressions such as:

~~~xpath
boolean(./i:customer/i:id)
~~~

only check that a node exists. They **do not prove** the caller is authorized to view invoices for that `customerId`. Authenticate at the transport/WS-Security layer per policy, then enforce authorization in the business service. Never treat caller-supplied namespace URIs, tag names, `SOAPAction`, or headers as authentication proof.

## 12. Numbers, Dates/Times, and Complex Data: XPath 1.0 Limits

XPath 1.0 has scalar strings, booleans, numbers, and node-sets. It does not carry full XSD datatype semantics such as `xs:decimal`, `xs:dateTime`, or `xs:base64Binary`.

### 12.1. Never Use `double` for Currency

In the XSD, `unitPrice` has type `xs:decimal`. If XPath returns `double` from `evaluateAsNumber` or `evaluateAsDouble`, financial calculations risk precision loss.

Better: read the node's text string and convert to `BigDecimal` per contract:

~~~java
XPathExpression priceExpr =
        XPathExpressionFactory.createXPathExpression(
                "./i:unitPrice", Map.of("i", NS));

String text = priceExpr.evaluateAsString(lineElement);
java.math.BigDecimal price = new java.math.BigDecimal(text);
~~~

`lineElement` is the `<i:line>` context; `125000.50` is preserved with exact decimal digits. Before using it, ensure the node exists, is unique, matches the lexical form, and satisfies schema constraints (precision, scale, min/max). `new BigDecimal(text)` rejects certain invalid strings yet **does not replace `xs:decimal` schema validation**, because Java and XSD do not share identical lexical/facet rules in all cases.

### 12.2. Date/Time Values Also Need Explicit Rules

`xs:dateTime` in XSD 1.0 may include or omit a timezone. XPath `string(...)` returns raw text without turning it into a timezone-aware instant. When converting to `Instant` or `OffsetDateTime`, define an explicit policy for offsets/UTC and use `java.time`/`XMLGregorianCalendar` or a proper JAXB adapter.

Never silently append `Z` or assume `ZoneId.systemDefault()` for timestamps missing timezone information unless the contract specifies it.

### 12.3. Binary Payloads Are Unsuited for Large Content Extraction via XPath

For `xs:base64Binary` and MTOM/XOP, XPath can check presence or metadata, but never read tens of MiB of binary content via `string(...)` into heap memory. Use attachment/MTOM APIs with size limits, content validation, and proper stream cleanup for your runtime.

### 12.4. XSD Validation Is a Separate Responsibility

XPath `./i:customer/i:id` may return the right text, yet the request can still violate the XSD due to:

- Missing required `invoiceId`.
- Wrong `xs:sequence` order.
- `quantity=0` despite `xs:positiveInteger`.
- Too few or too many `line` elements.
- `unitPrice` failing decimal lexical rules or facets.

Thus XPath handles **extraction**, `PayloadValidatingInterceptor` (or equivalent validation) enforces the **XML contract**, and business validation enforces **meaning and permissions**.

## 13. Performance and XPath Evaluator Lifecycle

A logically correct XPath expression can still become a bottleneck if large SOAP requests are parsed or scanned repeatedly across the full DOM.

### 13.1. When Is Pre-Compilation Worthwhile?

- **Fixed** expressions run repeatedly: `XPathExpressionFactory` avoids repeated XPath parsing.
- **Varying** expressions across reviewed operations: `XPathOperations` is more flexible; measure overhead in the real app.
- Payloads with many fields: JAXB or structured DOM traversal is often easier to maintain than dozens of scattered XPath expressions.
- Very large XML: consider SAX/StAX streaming and memory limits; do not pick XPath solely to avoid writing a little code.

### 13.2. Thread-Safety Warnings

A Spring SOAP server handles many concurrent HTTP requests. Not every underlying XPath/evaluator implementation is guaranteed thread-safe. In particular, JAXP's `javax.xml.xpath.XPathExpression` must not be shared across threads without checking the implementation's contract.

Design options:

1. Configure an **immutable namespace map** and never mutate template state once serving requests.
2. If sharing compiled expressions, check implementation docs and run concurrent stress tests—or allocate evaluators per request/thread.
3. If using a singleton `XPathOperations`, verify the template and factory are configured at startup and never mutated in request handlers.
4. Avoid storing request `Document` or `Node` instances in singleton fields, which leaks/mixes data across sessions.
5. Set timeouts and resource caps at the SOAP/HTTP layer instead of expecting an optimized XPath alone to prevent denial-of-service.

**Never draw performance conclusions from class names alone.** Benchmark with your real XSD, payload sizes, and JVM/libraries; compare compiled XPath, dynamic templates, JAXB, and streaming on realistic workloads. On small payloads, clarity and correctness usually matter more than unmeasured micro-optimizations.

### 13.3. Broad Queries Increase Complexity

An expression like:

~~~xpath
.//i:sku
~~~

can scan many nodes and accidentally match fields in newly added substructures in future versions. A specific path:

~~~xpath
./i:lines/i:line/i:sku
~~~

is easier to review and has clear XSD semantics. When the schema changes, update the XPath deliberately rather than writing overly broad queries to "tolerate any XML".

## 14. SOAP Faults, Interceptors, and XML Security in XPath Processing

### 14.1. Classifying Error Types

| Issue | Likely Detection Layer | Handling |
|---|---|---|
| Non-well-formed SOAP Envelope | XML parser/message factory | Reject per SOAP/HTTP profile without running XPath |
| Wrong payload root QName | `@PayloadRoot` mapping | Return controlled dispatch error |
| XPath syntax error | Compiling `XPathExpression` or evaluating template | Fix XPath config; never turn technical bugs into business results |
| Unbound XPath prefix | Namespace resolver/XPath evaluator | Register proper namespace map and test expressions |
| XPath finds no node | XPath evaluation | Distinguish optional fields from missing required fields |
| XPath finds multiple nodes | XPath evaluation | Handle list intentionally or reject if contract requires one |
| XML violates XSD | Schema validator | Contract SOAP Fault / validation error |
| Valid data but unauthorized | Business authorization | Reject even if XPath extracted the field |
| Invalid WS-Security signature | Security interceptor/policy | Reject before business execution |
| Response XML violates QName/schema | Response generation/validation | Fix server mapping/serialization |

Spring-WS offers `EndpointExceptionResolver` and SOAP fault resolvers to map endpoint exceptions into SOAP Faults. However, **errors in the parser, transport, security, or mapping layers** may follow different paths; do not assume one endpoint resolver catches every exception across the whole stack.

For an enterprise SOAP contract, design clean fault codes/reasons/details without leaking stack traces, file paths, signing keys, or secrets. Detailed diagnostics belong in access-controlled logs with redaction.

### 14.2. XSD Validation Does Not Run Automatically Just Because You Use XPath

An endpoint annotated with:

~~~java
@PayloadRoot(
    namespace = "urn:example:invoices:v1",
    localPart = "GetInvoiceRequest")
~~~

can match the handler simply because the root QName is right. If `quantity` contains `0`, the sample XSD's `xs:positiveInteger` rejects it **when validation is enabled**. Never assume validation is active merely because an `XsdSchema` or WSDL bean is published.

Spring-WS provides `PayloadValidatingInterceptor`; configure request/response validation with the proper schemas and test fault paths. If multiple services share a servlet, avoid accidentally attaching a single-namespace validator globally to every endpoint and breaking other contracts.

### 14.3. Hardening Inputs Before Evaluating XPath

- Limit HTTP body size, XML depth, attribute count, node count, and processing time; treat `.//` on large XML as a measurable cost.
- Block external entities and DTDs per parser profile; never allow XPath/transformers to fetch external URLs or resources.
- Never accept partner-supplied XPath strings as an "open query language" over sensitive documents unless sandboxed/allowlisted and strictly authorized.
- Avoid logging full SOAP Bodies or Headers containing tokens, signatures, customer data, or binaries.
- For MTOM/XOP, use safe attachment APIs; XPath does not replace MIME part validation and byte checks.

### 14.4. WS-Security and Certificates Sit Outside QName/XPath

WS-Security handles signatures, encryption, tokens, and timestamps per policy; TLS/HTTPS protects the transport channel. Both layers involve keystores, truststores, certificates, hostname verification, rotation, replay protection, and agreed WS-SecurityPolicy.

**Extracting valid data with XPath does not prove the data is trustworthy or authenticated.** An attacker can still craft a SOAP Body with a well-formed `invoiceId`. Access invoices only after completing security verification and business authorization.

## 15. Testing Namespace-Aware XPath and Real SOAP Calls

### 15.1. Unit Testing XPath on DOM

JUnit 5 example using a static XML fixture without network I/O. It verifies that an XPath using prefix `i` still extracts data when the client sends prefix `x`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.StringReader;
import java.util.Map;

import javax.xml.parsers.DocumentBuilderFactory;

import org.junit.jupiter.api.Test;
import org.springframework.xml.xpath.XPathExpression;
import org.springframework.xml.xpath.XPathExpressionFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

class InvoiceXPathTest {

    @Test
    void matchesNamespaceUriNotLiteralPrefix() throws Exception {
        String xml = """
            <x:GetInvoiceRequest xmlns:x="urn:example:invoices:v1">
              <x:invoiceId>INV-1001</x:invoiceId>
            </x:GetInvoiceRequest>
            """;

        DocumentBuilderFactory f =
                DocumentBuilderFactory.newInstance();
        f.setNamespaceAware(true);

        // Test-owned XML fixture; do not reuse this parser setup
        // for network data without XXE/DTD hardening.
        Document doc = f.newDocumentBuilder()
                .parse(new InputSource(new StringReader(xml)));

        XPathExpression expr =
                XPathExpressionFactory.createXPathExpression(
                    "./i:invoiceId",
                    Map.of("i", "urn:example:invoices:v1"));

        assertEquals("INV-1001",
                expr.evaluateAsString(doc.getDocumentElement()));
    }
}
~~~

Because the fixture intentionally keeps only `invoiceId` to isolate XPath, this XML is **incomplete relative to the XSD in Section 2**. XPath unit tests do not replace XSD validation tests on complete requests.

### 15.2. Testing XPathOperations with StringSource

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.xml.transform.StringSource;
import org.springframework.xml.xpath.Jaxp13XPathTemplate;
import org.springframework.xml.xpath.XPathOperations;

class InvoiceXPathOperationsTest {

    @Test
    void readsValueThroughSource() {
        String xml = """
            <GetInvoiceRequest xmlns="urn:example:invoices:v1">
              <invoiceId>INV-1001</invoiceId>
            </GetInvoiceRequest>
            """;

        Jaxp13XPathTemplate template = new Jaxp13XPathTemplate();
        template.setNamespaces(
                Map.of("i", "urn:example:invoices:v1"));

        XPathOperations operations = template;
        String invoiceId = operations.evaluateAsString(
                "./i:invoiceId", new StringSource(xml));

        assertEquals("INV-1001", invoiceId);
    }
}
~~~

This specifically tests `Source` context semantics and default namespaces. It requires matching `spring-xml`/Spring-WS dependencies, JUnit 5, and project test setup.

### 15.3. Testing Endpoints with MockWebServiceClient

Once `InvoiceEndpoint` and Spring-WS beans are registered, `MockWebServiceClient` can dispatch SOAP **payloads** into the application context:

~~~java
@SpringBootTest
class InvoiceEndpointTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void extractsInvoiceIdAndResponds() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(applicationContext);

        Source request = new StringSource("""
            <x:GetInvoiceRequest xmlns:x="urn:example:invoices:v1">
              <x:invoiceId>INV-1001</x:invoiceId>
              <x:customer>
                <x:id>CUS-009</x:id>
              </x:customer>
              <x:lines>
                <x:line status="ACTIVE">
                  <x:sku>BOOK-01</x:sku>
                  <x:quantity>2</x:quantity>
                  <x:unitPrice>125000.50</x:unitPrice>
                </x:line>
              </x:lines>
            </x:GetInvoiceRequest>
            """);

        Source expected = new StringSource("""
            <i:GetInvoiceResponse xmlns:i="urn:example:invoices:v1">
              <i:invoiceId>INV-1001</i:invoiceId>
              <i:accepted>true</i:accepted>
            </i:GetInvoiceResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
~~~

This illustrative snippet requires JUnit, Spring Test, `org.springframework.ws.test.server.MockWebServiceClient`, `org.springframework.xml.transform.StringSource`, plus static imports `withPayload` from `RequestCreators` and `payload` from `ResponseMatchers`. `spring-ws-test` must be in test dependencies. It tests dispatch and responses inside the application context, yet **does not** verify the HTTP servlet, `Content-Type`, reverse proxies, TLS, or interoperability with independent clients.

### 15.4. Negative and Boundary Test Matrix

| Input | Expected XPath Result | Expected Contract Result |
|---|---|---|
| Prefix `inv` changed to `x`, same URI | Still selects `invoiceId` | Request remains valid |
| Valid default namespace used | Still selects via `i:invoiceId` | Request remains valid |
| Root URI changed from `v1` to `v2` | v1 `@PayloadRoot` does not match | Must not dispatch to v1 endpoint |
| Unnamespaced child `invoiceId` | `./i:invoiceId` selects nothing | Invalid per sample XSD |
| Two `invoiceId` elements | Node list size = 2 | Invalid per XSD sequence |
| Missing `invoiceId` | Empty node list | Invalid per XSD |
| `quantity=0` | XPath still reads text `0` | Invalid due to `xs:positiveInteger` |
| `unitPrice=125000.50` | XPath reads exact string | Valid per `xs:decimal` |
| User-supplied input with quotes/XPath syntax | Never concatenated into query | No XPath injection |
| SOAP Header changed while Body is valid | Payload XPath still reads right data | Security/header policy checked separately |
| `SOAPAction` mismatches binding | Payload QName may still match | Test mapping/contract on real stack |

In real integration tests, inspect the complete SOAP response/fault, confirm errors cause no business side effects, and run a WSDL-generated JAX-WS/CXF or .NET client to catch interoperability discrepancies.

## 16. Practice Exercises with Answers

### Exercise 1 — Default Namespace and Unprefixed XPath

Input:

~~~xml
<GetInvoiceRequest xmlns="urn:example:invoices:v1">
  <invoiceId>INV-2002</invoiceId>
</GetInvoiceRequest>
~~~

Two expressions:

~~~xpath
./invoiceId
./i:invoiceId
~~~

**Question:** Which expression matches the node when the map has `i → urn:example:invoices:v1`?

**Answer:** `./i:invoiceId`. Unprefixed XPath matches unnamespaced elements, whereas the child `invoiceId` in the sample belongs to the default namespace.

### Exercise 2 — Same Namespace with a Different Prefix

The expression is compiled with `Map.of("i", "urn:example:invoices:v1")`. The client sends `<p:invoiceId xmlns:p="urn:example:invoices:v1">INV-2002</p:invoiceId>`.

**Answer:** `i:invoiceId` still matches because comparison uses namespace URI + local name. You do not need to change the expression to match the client's `p` prefix.

### Exercise 3 — Context Node Is Not the SOAP Envelope

An endpoint receives `@RequestPayload Element request` and runs:

~~~xpath
/s:Envelope/s:Body/i:GetInvoiceRequest/i:invoiceId
~~~

It finds nothing even though the request is valid.

**Answer:** The context is already the payload root; use `./i:invoiceId`. To read the Envelope/Header, access the SOAP message through the proper API instead of assuming the payload node contains the whole Envelope.

### Exercise 4 — Exactly One Node or First String?

XPath `./i:invoiceId` can match two elements if the XML violates the schema. `evaluateAsString` returns a single string. Can we conclude the request is valid?

**Answer:** No. Use `evaluateAsNodeList`, verify there is exactly one node, and enable XSD validation. `evaluateAsString` simply returns the string-value of the first node in the set.

### Exercise 5 — Number vs. Double Method Name Difference

A developer calls `xpathOperations.evaluateAsNumber("./i:quantity", source)` and hits a compile error. What is the right method?

**Answer:** `XPathOperations` uses `evaluateAsDouble(String, Source)`; `XPathExpression` uses `evaluateAsNumber(Node)`. Both return `double`, and neither should be used for exact monetary amounts.

### Exercise 6 — XPath Injection

Code concatenates `statusFromClient` into XPath:

~~~java
String xpath = "./i:lines/i:line[@status='" + statusFromClient + "']";
~~~

**Question:** What is the risk and the alternative?

**Answer:** Input can break syntax or alter the XPath predicate. Select all lines using a **fixed** expression and compare attributes in Java; if dynamic queries are necessary, use a whitelist or a supported XPath variable API in a controlled way.

### Exercise 7 — Choosing JAXB vs. XPath

A request has 60 fields, multiple nested complex types, enumerations, optional/nillable elements, and date-time adapters. Should you write 60 XPath expressions?

**Hint:** Usually no. With a stable contract-first XSD, a schema-generated JAXB model paired with XSD validation is normally easier to maintain and test. XPath shines when extracting just a few fields or handling irregular XML structures.

### Exercise 8 — Testing Real Security

An endpoint reads `invoiceId` with XPath and returns a successful SOAP response to the client. Is that enough to prove WS-Security and authorization work?

**Answer:** No. Test tokens/signatures/timestamps/certificates and business authorization, including requests from unauthorized callers. XPath only inspects XML data, not caller trustworthiness.

## 17. Checklist for Contract-First SOAP Projects

### XPath Design

- [ ] Start from the **global element** in XSD/WSDL and verify the exact XPath context node.
- [ ] Use XPath prefixes mapped to **namespace URIs**, independent of prefixes appearing in SOAP XML.
- [ ] Distinguish namespaced elements from unnamespaced attributes.
- [ ] Prefer explicit paths `./i:...`, avoiding broad `//` without clear justification.
- [ ] Never use `local-name()` blindly while dropping namespace URI checks.
- [ ] Define behavior for empty, missing, duplicate, or invalid nodes.
- [ ] Keep XPath expressions fixed or allowlisted; never concatenate untrusted input.

### API and Performance

- [ ] `XPathExpression` evaluates on `Node`; `XPathOperations` evaluates `String XPath + Source`.
- [ ] Use `evaluateAsNumber(Node)` vs. `evaluateAsDouble(String, Source)` accurately.
- [ ] Use `NodeMapper.mapNode(Node, int)` or callbacks when mapping multiple nodes.
- [ ] Keep namespace maps immutable and never mutate them during concurrent requests.
- [ ] Verify implementation thread-safety before sharing compiled evaluators.
- [ ] Never use `double` for monetary calculations or exact decimals.
- [ ] Avoid repeated XML parse/serialize cycles and bound resources for large payloads.

### Spring-WS, Contract, and Security

- [ ] `@PayloadRoot` matches the **request** root QName, independent of Java method names.
- [ ] Spring context properly configures `@Endpoint`, endpoint mappings, adapters, and servlet.
- [ ] Response SOAP Body marshals to the exact global element and XSD.
- [ ] Configure dedicated XSD validation; never assume XPath/JAXB checks every facet automatically.
- [ ] SOAP Faults handle parser, mapping, XPath, validation, and business errors cleanly.
- [ ] Parsers, `Transformer`s, and XML infrastructure block XXE/DTD/external resource access.
- [ ] Bound XML/attachment sizes and depth; avoid logging sensitive data.
- [ ] Test WS-Security, TLS, keystores/truststores, certificates, and business permissions separately.
- [ ] Write unit tests for prefixes/default namespaces and integration tests with an independent SOAP client.
- [ ] Evaluate compatibility when changing `targetNamespace`, element names, XSD structure, or SOAP bindings.

## 18. Decision Summary and References

| If You Need… | Tool to Consider |
|---|---|
| Extract a few nodes from namespaced XML | `XPathExpression` or `XPathOperations` |
| Run fixed XPath queries repeatedly | `XPathExpressionFactory` + proper reuse/concurrency policy |
| Run varied XPath queries on a `Source` | `Jaxp13XPathTemplate` implementing `XPathOperations` |
| Map multiple nodes to objects | `NodeMapper<T>` with `(Node, int)` |
| Marshal/unmarshal large XSD-based DTOs | JAXB/OXM with schema validation |
| Process very large XML/attachments | SAX/StAX/streaming with resource limits |
| Verify request contract compliance | XSD validator, SOAP Faults, and compatibility tests |
| Authenticate/authorize requests | TLS/WS-Security and business authorization |

API docs to verify against the **exact Spring-WS version you use**:

- [Spring-WS: XPathExpression](https://www.springframework.org/spring-ws/docs/4.1.2/api/org/springframework/xml/xpath/XPathExpression.html) — `Node` parameter, returning `String`/`Node`/`List<Node>`/`double`.
- [Spring-WS: XPathOperations](https://www.springframework.org/spring-ws/docs/4.1.1/api/org/springframework/xml/xpath/XPathOperations.html) — `String expression`, `Source`, and evaluation methods.
- [Spring-WS: XPathExpressionFactory](https://www.springframework.org/spring-ws/docs/4.1.1/api/org/springframework/xml/xpath/XPathExpressionFactory.html) — creating expressions with a namespace map.
- [Spring-WS: Jaxp13XPathTemplate](https://docs.spring.io/spring-ws/docs/5.0.0-M1/api/org/springframework/xml/xpath/Jaxp13XPathTemplate.html) — `XPathOperations` implementation using JAXP and namespace configuration. This page documents a milestone build; in production, consult the Javadoc of your installed release dependency.

**Key takeaway:** XPath in Spring Web Services works best when you pinpoint the **context node** and **namespace URI** of every element. `XPathExpression` runs compiled expressions on `Node`; `XPathOperations` runs flexible XPath strings on `Source`. Both only select XML data: a reliable SOAP service still requires clear XSD/WSDL, validation, SOAP Faults, XML security, WS-Security, and cross-client compatibility testing.
