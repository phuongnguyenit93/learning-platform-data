# `@XPathParam` and Declaring Namespaces for XPath Expressions

## 1. Why Does Spring-WS Support Extracting Data Directly via XPath?

In **contract-first** SOAP services, the XSD/WSDL defines the XML message structure clearly, and Spring Web Services (Spring-WS) routes requests to endpoints using the QName of the root element in the SOAP Body. When handling a simple request, an endpoint sometimes needs only a few small pieces of data—such as `orderId`, `correlationId`, or an XML node—without mapping the entire payload into Java objects via JAXB.

Spring-WS provides **`@XPathParam`** to bind an XPath expression's result directly to an endpoint method parameter. Prefixes referenced inside XPath are declared with **`@Namespace`** or **`@Namespaces`**.

Conceptual example:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
@Namespace(prefix = "ord", uri = "urn:example:orders:v1")
public void handle(
        @XPathParam("string(/ord:GetOrderRequest/ord:orderId)")
        String orderId) {
    // orderId extracted from the SOAP request's XML payload.
}
~~~

**Crucial point:** XPath does not match merely by the visible name `orderId` in XML. For namespaced XML, XPath must identify the exact **namespace URI and local name**. If you forget to declare a prefix or specify the wrong URI, XPath may select zero nodes even though the SOAP request is completely valid per XSD.

This lesson belongs to the **Endpoint Construction** chapter of the **SPRING_WEB_SERVICES** module. After completing it, you will understand how `@XPathParam` works, how to declare namespaces across scopes, how to process XPath results safely, how to combine schema validation and JAXB/OXM, and how to test SOAP interoperability.

### Learning Objectives

- Distinguish the roles of `@PayloadRoot`, `@XPathParam`, and `@Namespace`.
- Write accurate XPath expressions for XML with default namespaces, multiple prefixes, and attributes.
- Apply `@Namespace` or `@Namespaces` at the method, class, and package levels.
- Bind results to `String`, `boolean`, `double`, `Node`, or `NodeList`, understanding conversion limits.
- Avoid confusing the XML payload with the entire SOAP Envelope inside XPath expressions.
- Spot missing nodes, empty nodes, multi-node selections, XSD violations, and namespace changes.
- Test endpoints using `MockWebServiceClient` and XML fixtures independent of Java bindings.
- Know when to use XPath vs. JAXB to keep contracts maintainable.

## 2. Foundations: QName, Namespaces, and SOAP Payloads

### 2.1. The SOAP Envelope Wraps the Business Payload

Consider a SOAP 1.1 request:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">

    <soap:Header/>

    <soap:Body>
        <ord:GetOrderRequest correlationId="REQ-1001">
            <ord:orderId>ORD-2048</ord:orderId>
            <ord:includeHistory>true</ord:includeHistory>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

There are two namespaces with distinct roles:

| Namespace | Purpose |
|---|---|
| `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 `Envelope`, `Header`, and `Body` structure |
| `urn:example:orders:v1` | Business elements `GetOrderRequest`, `orderId`, `includeHistory` |

The root payload in the SOAP Body has QName:

~~~text
{urn:example:orders:v1}GetOrderRequest
~~~

In Spring-WS, `@PayloadRoot(namespace=..., localPart=...)` selects the method responsible for handling this QName.

### 2.2. `@XPathParam` Is Evaluated Against the Request Payload

With `@XPathParam`, the starting point in typical endpoint evaluations is the **payload** document/tree supplied by Spring-WS—not the full `soap:Envelope` from the raw HTTP message.

Therefore, the right XPath for the order ID is:

~~~xpath
/ord:GetOrderRequest/ord:orderId
~~~

or, if you want a string result:

~~~xpath
string(/ord:GetOrderRequest/ord:orderId)
~~~

Do not write expressions anchored at the full Envelope such as:

~~~xpath
/soap:Envelope/soap:Body/ord:GetOrderRequest/ord:orderId
~~~

expecting `@XPathParam` to always find data. That expression works only if the XML tree fed into XPath actually has `soap:Envelope` as its root. For Spring-WS's argument resolver, anchor expressions at the **payload root**.

**Do not confuse:** `@XPathParam` reads the payload XML. When you need data from SOAP Headers—such as security tokens, header correlation IDs, or `actor`/`role`—use SOAP Header APIs, `MessageContext`, or appropriate interceptors; never assume XPath can inspect the entire Envelope.

### 2.3. Different Prefixes Can Share the Same QName

These two XML payloads represent the exact same business element:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
</ord:GetOrderRequest>
~~~

~~~xml
<x:GetOrderRequest xmlns:x="urn:example:orders:v1">
    <x:orderId>ORD-2048</x:orderId>
</x:GetOrderRequest>
~~~

In Java XPath, we can use prefix `ord` for both as long as `ord` is mapped to URI `urn:example:orders:v1`. The prefix in the XPath expression **does not need to match** the prefix in the incoming XML request. What must match is the **namespace URI**.

Conversely, changing the namespace to `urn:example:orders:v2` produces a different QName, and v1 XPath expressions will no longer select those elements accurately.

## 3. Writing a Small XSD for Clear Testing Contracts

Sample XSD for `GetOrderRequest`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="includeHistory"
                            type="xs:boolean"
                            minOccurs="0"/>
            </xs:sequence>
            <xs:attribute name="correlationId"
                          type="xs:string"
                          use="required"/>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Details directly affecting XPath:

1. `elementFormDefault="qualified"`: local elements `orderId` and `includeHistory` belong to namespace `urn:example:orders:v1`.
2. `attributeFormDefault="unqualified"`: attribute `correlationId` has no namespace unless explicitly declared qualified.
3. `includeHistory` may be absent due to `minOccurs="0"`.
4. `orderId` element presence is required, though `xs:string` still allows empty strings. To forbid empty values, add facets like `xs:minLength` or business validation.
5. Both request and response roots are **global elements**; endpoints must match exact QNames.

### 3.1. XPath Expressions for Each Field

| Goal | XPath | Expected Result |
|---|---|---|
| Order ID | `string(/ord:GetOrderRequest/ord:orderId)` | `ORD-2048` |
| Correlation attribute | `string(/ord:GetOrderRequest/@correlationId)` | `REQ-1001` |
| Whether `includeHistory` element exists | `boolean(/ord:GetOrderRequest/ord:includeHistory)` | `true` if the node exists |
| Whether `includeHistory` value equals `true` | `boolean(/ord:GetOrderRequest/ord:includeHistory = 'true')` | `true` if string value is literally `true` |
| Fetch `orderId` element | `/ord:GetOrderRequest/ord:orderId` | `Node`/`NodeList` per parameter type |
| Fetch `orderId` text node | `/ord:GetOrderRequest/ord:orderId/text()` | Text node |

**Note:** XPath 1.0 has its own rules for result types and casting. `boolean(node-set)` checks **whether a node exists**, not whether its text is true/false. Given:

~~~xml
<ord:includeHistory xmlns:ord="urn:example:orders:v1">false</ord:includeHistory>
~~~

the expression:

~~~xpath
boolean(/ord:GetOrderRequest/ord:includeHistory)
~~~

still returns **`true`**, because the element exists. To test its value, use a comparison expression or read the string and parse/validate at the appropriate layer.

## 4. `@Namespace`: Declaring Prefixes for XPath

Spring-WS provides the annotation:

~~~java
import org.springframework.ws.server.endpoint.annotation.Namespace;
~~~

Example placed on a method:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
@Namespace(
    prefix = "ord",
    uri = "urn:example:orders:v1"
)
public void handle(
        @XPathParam("string(/ord:GetOrderRequest/ord:orderId)")
        String orderId) {
    // ...
}
~~~

Here:

- `@PayloadRoot` determines **which request is dispatched** to the method.
- `@Namespace` defines which URI the XPath resolver binds to prefix `ord`.
- `@XPathParam` defines **which data** to extract from the payload.

Having `@PayloadRoot(namespace=...)` without `@Namespace` does not automatically teach the resolver what `ord` means inside XPath. The two annotations serve separate purposes.

### 4.1. Declaring at Method, Class, or Package Scope

`@Namespace` can be placed at three scopes:

| Scope | Placement | Best When |
|---|---|---|
| Method | Directly on `@PayloadRoot` method | One operation has its own namespace or prefix |
| Class | Directly on `@Endpoint` class | Multiple operations share one set of namespaces |
| Package | Inside `package-info.java` | Multiple endpoints share the same contract namespace |

Class-level example:

~~~java
@Endpoint
@Namespace(prefix = "ord", uri = "urn:example:orders:v1")
public class OrderEndpoint {

    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "GetOrderRequest"
    )
    public void getOrder(
            @XPathParam("string(/ord:GetOrderRequest/ord:orderId)")
            String orderId) {
        // ...
    }

    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "CancelOrderRequest"
    )
    public void cancelOrder(
            @XPathParam("string(/ord:CancelOrderRequest/ord:orderId)")
            String orderId) {
        // ...
    }
}
~~~

Package-level example in `package-info.java`:

~~~java
@org.springframework.ws.server.endpoint.annotation.Namespace(
    prefix = "ord",
    uri = "urn:example:orders:v1"
)
package com.example.orders.soap;
~~~

When using a package annotation, ensure `package-info.java` compiles inside the exact package containing the endpoints. It differs from a JAXB `package-info.java` using `@XmlSchema`; a package may carry multiple annotations for different roles.

### 4.2. Scope Precedence Rules

In Spring-WS, namespace annotations are discovered across package, class, and method; **a method declaration can override the same prefix on the class, and a class declaration can override the package**.

For instance, if the package declares:

~~~java
@Namespace(prefix = "ord", uri = "urn:example:orders:v1")
~~~

while a method is annotated with:

~~~java
@Namespace(prefix = "ord", uri = "urn:example:orders:v2")
~~~

then XPath expressions in that method use the method's active mapping. This can cause subtle bugs if `@PayloadRoot` still matches v1 QNames. When maintaining v1/v2, keep namespace annotations explicit and consistent rather than silently shadowing prefixes.

### 4.3. Prefix Names Are a Code Choice, Not a Public API

You may write:

~~~java
@Namespace(prefix = "o", uri = "urn:example:orders:v1")
~~~

and use:

~~~xpath
/o:GetOrderRequest/o:orderId
~~~

even when incoming XML uses prefix `ord`. Still, choose clear, consistent prefixes in code for maintainability. What must never change arbitrarily is **the contract's namespace URI**.

## 5. `@Namespaces`: Multiple Namespaces in the Same XPath Expression

In enterprise contracts, requests may reuse shared types from another namespace.

Sample payload:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1"
    correlationId="REQ-1001">

    <ord:meta>
        <com:tenantId>TENANT-A</com:tenantId>
        <com:requestId>REQ-1001</com:requestId>
    </ord:meta>

    <ord:orderId>ORD-2048</ord:orderId>
</ord:GetOrderRequest>
~~~

This is an **extended XSD variant** beyond section 3's simple schema: to be valid, the XSD must declare `meta` and import the `common` types. This payload only illustrates multi-namespace XPath resolution and is not valid against the initial XSD.

Spring-WS provides `@Namespaces` to declare multiple mappings:

~~~java
import org.springframework.ws.server.endpoint.annotation.Namespace;
import org.springframework.ws.server.endpoint.annotation.Namespaces;
import org.springframework.ws.server.endpoint.annotation.XPathParam;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.Endpoint;

@Endpoint
@Namespaces({
    @Namespace(
        prefix = "ord",
        uri = "urn:example:orders:v1"
    ),
    @Namespace(
        prefix = "com",
        uri = "urn:example:common:v1"
    )
})
public class MultiNamespaceEndpoint {

    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "GetOrderRequest"
    )
    public void getOrder(
            @XPathParam(
                "string(/ord:GetOrderRequest/ord:orderId)"
            ) String orderId,
            @XPathParam(
                "string(/ord:GetOrderRequest/ord:meta/com:tenantId)"
            ) String tenantId) {

        // Use data after contract validation and authorization checks.
    }
}
~~~

Both XPath paths resolve through **two namespace URIs**. Do not write `com:meta` simply because its child elements use `com:`: `meta`'s QName depends on where `meta` is declared in the XSD.

### 5.1. Package Scope for Multiple Namespaces

Example `package-info.java`:

~~~java
@org.springframework.ws.server.endpoint.annotation.Namespaces({
    @org.springframework.ws.server.endpoint.annotation.Namespace(
        prefix = "ord",
        uri = "urn:example:orders:v1"
    ),
    @org.springframework.ws.server.endpoint.annotation.Namespace(
        prefix = "com",
        uri = "urn:example:common:v1"
    )
})
package com.example.orders.soap;
~~~

When a package holds several `@Endpoint` classes needing both prefixes, shared package config cuts repetition. However, overly broad package declarations can obscure an operation's true namespaces; organize packages along clear contract boundaries.

### 5.2. When Are Multiple Namespaces Needed?

Not every SOAP request needs `@Namespaces`. Use it when expressions actually reference elements/attributes across multiple namespaces, such as an orders payload embedding elements from a common schema. If XPath only reads `/ord:GetOrderRequest/@correlationId`, a single `ord` mapping suffices because `correlationId` is unqualified in the sample XSD.

## 6. The Biggest Trap: XML's Default Namespace Does Not Apply to XPath

Consider XML using a default namespace, with no prefixes in the text:

~~~xml
<GetOrderRequest xmlns="urn:example:orders:v1"
                 correlationId="REQ-1001">
    <orderId>ORD-2048</orderId>
    <includeHistory>true</includeHistory>
</GetOrderRequest>
~~~

Elements `GetOrderRequest`, `orderId`, and `includeHistory` **still belong to namespace `urn:example:orders:v1`**.

In XPath 1.0, unprefixed element names inside an expression such as:

~~~xpath
/GetOrderRequest/orderId
~~~

are interpreted as **no-namespace** names. Thus, this expression selects nothing from the XML above.

The right approach:

~~~xpath
/ord:GetOrderRequest/ord:orderId
~~~

with:

~~~java
@Namespace(prefix = "ord", uri = "urn:example:orders:v1")
~~~

**Never assume that because XML omits prefixes, XPath can omit prefixes too.** Default XML namespaces govern the XML instance, whereas XPath's namespace context is an independent prefix-to-URI map.

### 6.1. Distinguishing Elements from Unprefixed Attributes

Consider:

~~~xml
<GetOrderRequest xmlns="urn:example:orders:v1"
                 correlationId="REQ-1001"/>
~~~

Here:

- `GetOrderRequest` has QName `{urn:example:orders:v1}GetOrderRequest`.
- `correlationId` is an **unqualified attribute** because default namespaces do not automatically apply to unprefixed attributes.

Correct XPath to read the attribute:

~~~xpath
string(/ord:GetOrderRequest/@correlationId)
~~~

Do not write:

~~~xpath
string(/ord:GetOrderRequest/@ord:correlationId)
~~~

unless the XSD explicitly declares the attribute qualified and incoming XML includes the prefix on the attribute.

A qualified attribute looks like:

~~~xml
<ord:GetOrderRequest
    xmlns:ord="urn:example:orders:v1"
    ord:correlationId="REQ-1001"/>
~~~

Only then does `@ord:correlationId` match. Two attributes with the same local name—one namespaced and one unnamespaced—have **two different QNames**.

### 6.2. Avoid Circumventing Namespaces with `local-name()`

A common workaround to dodge namespaces:

~~~xpath
/*[local-name()='GetOrderRequest']
  /*[local-name()='orderId']
~~~

This expression ignores namespace URIs and can accidentally accept a v2 payload or an element from another domain sharing the same local name. In contract-first SOAP, namespaces are compatibility boundaries.

Consider `local-name()` only in diagnostics or genuinely multi-namespace scenarios governed by strict policy—never as a default patch for forgetting `@Namespace`.

## 7. A Practical Endpoint Using `@XPathParam` and Returning XML

Suppose the business service exposes:

~~~java
public interface OrderLookupService {
    String statusOf(String orderId);
}
~~~

An endpoint can extract two XPath values and build the XML response via DOM. The example intentionally returns `Source` instead of JAXB so `@XPathParam` stands out clearly.

~~~java
package com.example.orders.soap;

import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.transform.dom.DOMSource;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.Namespace;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.server.endpoint.annotation.XPathParam;

import org.w3c.dom.Document;
import org.w3c.dom.Element;

@Endpoint
@Namespace(prefix = "ord", uri = "urn:example:orders:v1")
public class GetOrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderLookupService service;

    public GetOrderEndpoint(OrderLookupService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public DOMSource getOrder(
            @XPathParam(
                "string(/ord:GetOrderRequest/ord:orderId)"
            ) String orderId,

            @XPathParam(
                "string(/ord:GetOrderRequest/@correlationId)"
            ) String correlationId)
            throws ParserConfigurationException {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "orderId must not be blank"
            );
        }

        String status = service.statusOf(orderId);

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);

        // Only creating a fresh Document; not parsing untrusted XML here.
        Document document =
            factory.newDocumentBuilder().newDocument();

        Element response = document.createElementNS(
            NS,
            "ord:GetOrderResponse"
        );
        document.appendChild(response);

        Element id = document.createElementNS(
            NS,
            "ord:orderId"
        );
        id.setTextContent(orderId);
        response.appendChild(id);

        Element state = document.createElementNS(
            NS,
            "ord:status"
        );
        state.setTextContent(status);
        response.appendChild(state);

        return new DOMSource(document);
    }
}
~~~

Key mechanics:

1. `@Endpoint` registers the Spring-WS endpoint.
2. `@Namespace` resolves `ord:` prefixes in XPath to the v1 namespace URI.
3. `@PayloadRoot` routes requests matching QName `GetOrderRequest`.
4. Each `@XPathParam` evaluates an expression against the inbound payload.
5. Each XPath result binds to the corresponding `String` parameter.
6. The response is built with a namespace-aware DOM and returned as `DOMSource` so Spring-WS writes the response payload.

`correlationId` appears in the signature to demonstrate attribute selection; this endpoint does not use it yet. In a real app, pass it to logging/correlation per policy or remove the parameter if unused.

Building responses with DOM here helps illustrate namespaces and XPath, though larger projects **usually prefer returning XSD-generated JAXB responses** for strong typing instead of hand-coding many elements. Whether using DOM or JAXB, verify responses against the published XSD and WSDL.

### 7.1. Why Use `setTextContent` Instead of XML String Concatenation?

Never write:

~~~java
String xml =
    "<ord:status>" + status + "</ord:status>";
~~~

If `status` or other data contains `&`, `<`, or special characters, the XML becomes malformed. Using DOM `setTextContent` or a JAXB marshaller handles escaping properly and prevents XML injection via string concatenation.

This protection does not make every XML parser safe: anywhere you **parse XML from untrusted sources**, configure protections against XXE, external entities, and resource exhaustion.

### 7.2. Do Not Use `@XPathParam` as a Business Validator

In the example, `orderId.isBlank()` is only a basic check. The XSD can specify `minLength`, `pattern`, `maxLength`, and other types, enforced via `PayloadValidatingInterceptor`.

Even after XSD validation succeeds, the domain service still needs to verify whether `orderId` exists, whether the caller has access permissions, and whether the order's state allows lookup. `@XPathParam` performs none of those checks.

### 7.3. Returning a JAXB Response Instead of DOM

In projects with XSD-generated JAXB classes, a method can accept inputs via `@XPathParam` and **return a JAXB object**:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
@Namespace(prefix = "ord", uri = "urn:example:orders:v1")
@ResponsePayload
public GetOrderResponse getOrder(
        @XPathParam(
            "string(/ord:GetOrderRequest/ord:orderId)"
        ) String orderId) {

    GetOrderResponse response = new GetOrderResponse();
    response.setOrderId(orderId);
    response.setStatus(service.statusOf(orderId));

    return response;
}
~~~

This snippet assumes XJC generated `GetOrderResponse` with `@XmlRootElement` matching the QName and Spring-WS has a compatible JAXB return-value processor. If the schema generated `GetOrderResponseType` with a global element declaration, use `ObjectFactory.createGetOrderResponse(...)` to return `JAXBElement<...>`.

**Key takeaway:** Using XPath on the **request side** does not force you to use XPath/DOM on the **response side**.

## 8. Parameter Types Supported by `@XPathParam`

In Spring-WS, types directly supported from XPath evaluation results include:

- `boolean` or `Boolean`.
- `double` or `Double`.
- `String`.
- `org.w3c.dom.Node`.
- `org.w3c.dom.NodeList`.

Additionally, other types can be converted from string results via **Spring `ConversionService`** depending on runtime configuration and registered converters. For instance, the Spring-WS documentation illustrates binding an `int` parameter when a suitable converter is available.

| Goal | Sample Expression | Typical Java Type | Notes |
|---|---|---|---|
| Text value | `string(/ord:GetOrderRequest/ord:orderId)` | `String` | Missing node returns `""` per XPath 1.0 `string()` |
| Node presence | `boolean(/ord:GetOrderRequest/ord:note)` | `boolean` | Checks presence, not whether text is `true` |
| Boolean comparison | `boolean(/ord:GetOrderRequest/ord:includeHistory = 'true')` | `boolean` | Does not automatically treat `1` as `true` like `xs:boolean` |
| XPath number | `number(/ord:GetOrderRequest/ord:quantity)` | `double` | XPath 1.0 uses floating-point numbers; unsafe for exact currency |
| First matching element | `/ord:GetOrderRequest/ord:orderId` | `Node` | May be missing; check for `null` |
| Element list | `/ord:GetOrderRequest/ord:item` | `NodeList` | Handle namespaces and node ordering |

### 8.1. XPath Booleans Differ from XSD Booleans

In XSD, `xs:boolean` permits four lexical values: `true`, `false`, `1`, and `0`. If code writes:

~~~xpath
/ord:GetOrderRequest/ord:includeHistory = 'true'
~~~

then XML:

~~~xml
<ord:includeHistory xmlns:ord="urn:example:orders:v1">1</ord:includeHistory>
~~~

is valid per `xs:boolean`, yet comparing string equality with `'true'` evaluates to `false`.

Choose the right fix based on requirements:

- If full XSD semantics are required, read the raw string and run proper validation/conversion.
- If the actual contract allows only `true`/`false`, document an explicit constraint rather than assuming `xs:boolean` only has two lexical forms.
- For optional fields, avoid silently merging "omitted" and "sent `false`" if business rules distinguish them.

### 8.2. Do Not Read Monetary Amounts via XPath `double`

XPath 1.0's `number` type uses double-precision floating-point representation. Reading an `xs:decimal` currency value as `double` and converting to `BigDecimal` can introduce precision errors.

Safer pattern:

~~~java
@XPathParam(
    "string(/ord:SubmitOrderRequest/ord:amount)"
)
String amountText
~~~

After schema validation, parse:

~~~java
BigDecimal amount = new BigDecimal(amountText);
~~~

and apply appropriate business/scale checks. `BigDecimal` preserves exact decimal precision, though `@XPathParam` **does not enforce** XSD `totalDigits`, `fractionDigits`, or min/max bounds on its own.

### 8.3. `Node` and `NodeList` for Complex Data

When a request carries a list of `item` elements:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:item>
        <ord:sku>SKU-01</ord:sku>
    </ord:item>
    <ord:item>
        <ord:sku>SKU-02</ord:sku>
    </ord:item>
</ord:SubmitOrderRequest>
~~~

You can bind:

~~~java
public void submit(
        @XPathParam(
            "/ord:SubmitOrderRequest/ord:item"
        ) NodeList items) {

    for (int i = 0; i < items.getLength(); i++) {
        Node itemNode = items.item(i);
        // Inspect node by QName and schema, not by prefix.
    }
}
~~~

This snippet illustrates only the `NodeList` parameter; a complete endpoint needs `@Endpoint`, `@PayloadRoot`, `@Namespace`, and appropriate response handling.

For large payloads or deeply nested collections, maintaining numerous XPath expressions and DOM traversals quickly becomes unwieldy. Prefer JAXB for clear data models, or StAX for streaming.

## 9. When XPath Finds No Node: Do Not Jump to "The Value Is Null"

An XPath expression can select zero nodes for several reasons:

1. The element is genuinely absent (`minOccurs="0"`).
2. XPath uses the wrong namespace URI.
3. XPath uses the wrong local name, e.g., `orderID` instead of `orderId`.
4. XPath prepends `soap:Envelope/soap:Body` even though the resolver runs on the payload.
5. The element sits in a different branch or path than the `xs:sequence`/XML model.
6. The attribute has no namespace while XPath prefixes it.
7. Client sends a v2 payload while the endpoint/XPath expects v1.
8. XML is invalid and was not rejected by schema validation.

### 9.1. Comparing Missing, Empty, and Nil

An XSD may declare:

~~~xml
<xs:element name="note"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

Three distinct cases:

~~~xml
<!-- 1. note omitted -->
~~~

~~~xml
<ord:note xmlns:ord="urn:example:orders:v1"/>
~~~

~~~xml
<ord:note
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

If XPath only evaluates:

~~~xpath
string(/ord:UpdateOrderRequest/ord:note)
~~~

all three return an empty string. That **does not mean** they carry identical semantics.

To distinguish them, check both **node existence** and **`xsi:nil` status**:

~~~xpath
boolean(/ord:UpdateOrderRequest/ord:note)
~~~

~~~xpath
boolean(
  /ord:UpdateOrderRequest/ord:note[@xsi:nil = 'true' or @xsi:nil = '1']
)
~~~

The second expression requires declaring:

~~~java
@Namespace(
    prefix = "xsi",
    uri = "http://www.w3.org/2001/XMLSchema-instance"
)
~~~

or placing it inside `@Namespaces` alongside your business prefixes. Ensure the XSD allows `nillable` and incoming XML instances are valid. When absent/nil/empty semantics matter across many fields, JAXB bindings are often easier to maintain than scattered boolean XPath parameters.

### 9.2. `string()` Does Not Distinguish "Missing" from "Empty"

In XPath 1.0:

~~~xpath
string(/ord:GetOrderRequest/ord:orderId)
~~~

returns `""` if the node-set is empty. If `orderId` exists with empty text, the result is also `""`.

Never rely solely on `String.isEmpty()` to test whether an element was provided. With `minOccurs=1`, schema validation catches missing elements. For partial-update operations, separate presence checks from value checks.

### 9.3. Node-Sets with Multiple Elements

When an XPath expression wraps a multi-node selection in `string(node-set)`, XPath 1.0 returns only the string value of the first node in document order. If the contract permits multiple `item` elements, binding to `String` silently discards all remaining items.

Use `NodeList` or JAXB `List<T>`, and verify `minOccurs`/`maxOccurs` in the XSD.

## 10. Combining XPath with Schema Validation

An endpoint using `@XPathParam` must still enforce contract-compliant requests. `@XPathParam` does not replace XSD validation.

Configure Spring-WS's interceptor:

~~~java
import java.util.List;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class SoapValidationConfiguration implements WsConfigurer {

    private final XsdSchema ordersSchema;

    public SoapValidationConfiguration(
            @Qualifier("ordersSchema") XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();

        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);

        interceptors.add(interceptor);
    }
}
~~~

This assumes `ordersSchema` is an `XsdSchema` bean covering both request and response schemas with imports/includes resolved. If the XSD only defines requests, enabling `validateResponse` requires supplying the response schema as well.

Desired processing flow:

~~~mermaid
flowchart TD
    A["SOAP request"] --> B["Envelope + Header processing"]
    B --> C["Payload QName mapping"]
    C --> D["XSD validation"]
    D --> E["XPathParam argument resolution"]
    E --> F["Endpoint"]
    F --> G["Domain validation"]
    G --> H["Response payload / SOAP Fault"]
~~~

Exact execution order of mapping, interceptors, resolvers, and marshalling depends on Spring-WS configuration; this diagram depicts logical responsibilities. Verify in tests that **XSD-invalid requests are rejected before business logic causes side effects**.

### 10.1. XPath Only Extracts Data—It Does Not Guarantee Contract Compliance

Even when `@XPathParam` successfully reads `orderId`, the request might still:

- Omit a required attribute.
- Pass a non-`xs:boolean` value for `includeHistory`.
- Contain unexpected elements forbidden by the XSD.
- Violate `xs:sequence` element order.
- Carry a v2 QName when the schema supports v1.
- Violate `pattern`, `minLength`, or `maxLength` facets.

Test both **happy paths** and **negative cases** using partner-independent XML payloads.

### 10.2. Faults Must Be Designed Without Exposing Internals

If XPath finds no required field or the application service determines `orderId` does not exist, the server should return a SOAP Fault per published policy. Schema errors, business errors, and infrastructure failures may need distinct fault codes and details.

Never leak raw stack traces, detailed internal XPath expressions, SQL, access tokens, or sensitive WS-Security info inside Faults. SOAP 1.1 and SOAP 1.2 use different Fault structures; test against your actual SOAP version.

## 11. Endpoint Configuration: Java vs. XML

### 11.1. Java Config

A Spring Boot / Spring-WS app enables annotation-driven endpoint support via:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;

@Configuration
@EnableWs
public class SoapEndpointConfig {
}
~~~

Combined with component scanning over the `@Endpoint` package, the framework registers the matching mappings and adapters. In modern Spring-WS, `DefaultMethodEndpointAdapter` and `XPathParamMethodArgumentResolver` participate in argument resolution.

If your project already uses Spring Boot auto-configuration or internal starter libraries registering Spring-WS beans, verify you do not duplicate mappings/adapters. Merely having an `@Endpoint` class in source code does not guarantee it is scanned or wired into `MessageDispatcherServlet`.

### 11.2. Spring XML in Legacy Systems

Systems using Spring XML configuration can enable annotation-driven endpoints with:

~~~xml
<beans
    xmlns="http://www.springframework.org/schema/beans"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:context="http://www.springframework.org/schema/context"
    xmlns:sws="http://www.springframework.org/schema/web-services"
    xsi:schemaLocation="
        http://www.springframework.org/schema/beans
        https://www.springframework.org/schema/beans/spring-beans.xsd
        http://www.springframework.org/schema/context
        https://www.springframework.org/schema/context/spring-context.xsd
        http://www.springframework.org/schema/web-services
        https://www.springframework.org/schema/web-services/web-services.xsd">

    <context:component-scan
        base-package="com.example.orders.soap"/>

    <sws:annotation-driven/>
</beans>
~~~

Java endpoints can still use `@Endpoint`, `@PayloadRoot`, `@XPathParam`, and `@Namespace` even when infrastructure beans are declared in XML.

In very old Spring-WS releases, you might encounter `XPathParamAnnotationMethodEndpointAdapter` and XML-registered namespace maps. Those belong to legacy models; modern Spring-WS uses `XPathParamMethodArgumentResolver` with namespace annotations. When upgrading, follow version-specific migration guides instead of copying outdated XML configs.

## 12. When to Choose XPath vs. JAXB/OXM?

There is no rule that XPath is always faster or JAXB is always better. Evaluate based on the contract and processing complexity.

| Criterion | `@XPathParam` | JAXB/OXM |
|---|---|---|
| Very small request with a few fields | Concise; extracts needed fields directly | Requires generating/maintaining binding classes |
| Deeply nested request structures | Many XPath expressions become hard to maintain | Object graph models structure clearly |
| Large repeating lists | `NodeList`/DOM can consume significant memory | JAXB also adds overhead; streaming may need StAX |
| Many optional/nil/empty fields | Must check presence/nil/value manually | Proper bindings preserve `JAXBElement` cleanly |
| Rich data types and enums | XPath returns limited types requiring conversion | XJC generates XSD-aligned Java types |
| Multi-domain namespaces | Requires careful `@Namespaces` and XPath | JAXB/XSD still need exact namespaces, mostly auto-generated |
| Contract changes | String-literal XPath expressions updated manually | Regenerated bindings surface changes at compile/test time |
| Debugging a single node's value | Convenient node inspection | Must inspect object graph |
| XSD validation | Must be configured independently | Still needs validation; not guaranteed automatically |
| Spring-WS integration | Dedicated annotation argument resolver | Built-in JAXB argument/return-value processors |

### 12.1. When XPath Fits Well

An endpoint only needs to extract `orderId` from a compact request and call a domain service. Expressions are simple, stable per XSD, and fully covered by QName tests. `@XPathParam` avoids object-mapping boilerplate for just one or two fields.

### 12.2. When to Prefer JAXB

An endpoint accepts `SubmitOrderRequest` with many line items, `xs:choice` branches, enums, monetary decimals, timestamps, optional/nillable fields, and types from multiple namespaces. JAXB/XJC keeps the contract structure explicit and reduces copy-paste errors across numerous XPath expressions.

### 12.3. Mixing Both Approaches

One endpoint can use XPath for small metadata/correlation lookups while others use JAXB. Within a single service, apply consistent criteria rather than letting individual developer preference decide randomly.

## 13. Testing `@XPathParam` with Edge-Case Inputs

A test suite must prove XPath resolves by **namespace URI**, independent of client-chosen prefixes.

### 13.1. Contract and Input Matrix

| Case | XML Request | Expectation |
|---|---|---|
| T1 | Prefix `ord`, v1 URI, valid `orderId` | Matches endpoint; XPath extracts `orderId` |
| T2 | Prefix changed from `ord` to `x`, v1 URI unchanged | Identical behavior |
| T3 | Default namespace v1, unprefixed elements | Prefixed XPath in Java still selects nodes |
| T4 | URI changed to v2 | Never routed as a v1 payload |
| T5 | Missing `orderId` | Rejected by schema validation when required by XSD |
| T6 | Empty `orderId` | Enforced via facet or business validation; sample XSD allows empty |
| T7 | Missing `correlationId` | Rejected by XSD because attribute is required |
| T8 | `correlationId` unqualified attribute | XPath `@correlationId` reads it cleanly |
| T9 | `includeHistory=false` | XPath presence is `true`; boolean value is `false` |
| T10 | `includeHistory=1` | Valid `xs:boolean`; comparing text to `'true'` does not return `true` |
| T11 | Child element uses wrong namespace | Fails v1 schema validation |
| T12 | Malformed XML or injection attempt | Business logic never runs; safe error response |

In addition, if using `NodeList`, test 0, 1, and multiple nodes plus ordering; if using `nillable`, test absent, nil, and empty cases.

### 13.2. Testing Without HTTP Using `MockWebServiceClient`

Spring-WS provides `MockWebServiceClient` in `spring-ws-test` to dispatch payloads against an application context containing the endpoint. A test skeleton looks like:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

class OrderXPathEndpointTest {

    private final MockWebServiceClient client;

    OrderXPathEndpointTest(ApplicationContext context) {
        this.client = MockWebServiceClient.createClient(context);
    }

    @Test
    void namespacePrefixDoesNotChangeMeaning() {
        String request = """
            <x:GetOrderRequest
                xmlns:x="urn:example:orders:v1"
                correlationId="REQ-1001">
                <x:orderId>ORD-2048</x:orderId>
                <x:includeHistory>true</x:includeHistory>
            </x:GetOrderRequest>
            """;

        String expected = """
            <x:GetOrderResponse xmlns:x="urn:example:orders:v1">
                <x:orderId>ORD-2048</x:orderId>
                <x:status>PAID</x:status>
            </x:GetOrderResponse>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
            .andExpect(payload(new StringSource(expected)));
    }
}
~~~

**This is a test skeleton**, not a standalone runnable JUnit class without `ApplicationContext` injection, Spring Test extensions, and a test `OrderLookupService` bean returning `PAID`. It also requires endpoint component scanning, `@EnableWs`, `spring-ws-test`, and compatible framework versions.

A thorough suite should include **at least one default-namespace case**, one case with an alternate prefix sharing the same URI, and one wrong-namespace case. When comparing XML, use namespace-aware comparators/matchers rather than byte-for-byte prefix matching.

### 13.3. Testing XPath Expressions Independently of Spring

To test a complex expression before placing it into annotations, use the JAXP XPath API:

~~~java
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;

// document is a safely parsed, namespace-aware DOM Document.
XPath xpath = XPathFactory.newInstance().newXPath();

xpath.setNamespaceContext(new NamespaceContext() {

    @Override
    public String getNamespaceURI(String prefix) {
        return switch (prefix) {
            case "ord" -> "urn:example:orders:v1";
            case "xml" -> XMLConstants.XML_NS_URI;
            default -> XMLConstants.NULL_NS_URI;
        };
    }

    @Override
    public String getPrefix(String namespaceURI) {
        return null;
    }

    @Override
    public java.util.Iterator<String> getPrefixes(
            String namespaceURI) {
        return java.util.Collections.emptyIterator();
    }
});

String orderId = (String) xpath.evaluate(
    "string(/ord:GetOrderRequest/ord:orderId)",
    document,
    XPathConstants.STRING
);
~~~

This illustrates a **JAXP** `NamespaceContext`, not a mandatory replacement for Spring-WS `@Namespace`. It assumes a safely parsed DOM `document`; for production systems handling multiple prefixes, implement a complete `NamespaceContext` per contract rather than treating this skeleton as production code.

Notice: prefix `ord` maps to the v1 URI in code; it need not match whatever prefix the XML document used.

### 13.4. Real SOAP-over-HTTP Tests Are Still Essential

`MockWebServiceClient` does not verify everything:

- `MessageDispatcherServlet` URL mappings.
- HTTP `Content-Type` (`text/xml` vs. `application/soap+xml`).
- Binding `SOAPAction`/action headers.
- SOAP Envelope namespaces and version mismatches.
- Proxies, TLS, HTTP authentication, timeouts.
- WS-Security headers/signatures/certificates in the real pipeline.

An HTTP SOAP integration test must verify XPath evaluates cleanly after messages pass through transport, interceptors, and the security stack. Published XSDs/WSDLs should also be tested with independent client tools.

## 14. Security When Using XPath and Untrusted XML Input

### 14.1. XPath Injection and Dynamic Expressions

`@XPathParam` uses static expressions in annotations, which safely prevents concatenating user input into XPath expressions.

Never take a value from a SOAP request and build an XPath string like:

~~~java
String expression =
    "/ord:GetOrderRequest/ord:item[ord:sku='" +
    userSuppliedSku +
    "']";
~~~

If `userSuppliedSku` contains XPath metacharacters, the expression's meaning can change, fail, or suffer XPath injection. If dynamic XPath is genuinely needed, use XPath variables or filter data without embedding raw input into XPath syntax.

When merely extracting data from schema-governed payloads, prefer **fixed static XPath** expressions or switch to JAXB/domain filtering.

### 14.2. XXE and External Entities

XPath evaluation depends on parsing XML into DOM or an equivalent source. For untrusted XML, configure XML parsers and the SOAP message stack to block DTDs, external entities, and external resource lookups.

Checking namespaces in XPath does not defend against XXE. If using `DocumentBuilderFactory` manually, enable secure processing and disallow unnecessary external entity features per JAXP/runtime. In Spring-WS, audit SOAP message factory settings and underlying XML libraries.

### 14.3. Expensive XPath Expressions Can Exhaust Resources

Expressions using `//` across large trees, complex predicates, or materializing huge `NodeList`s can spike CPU and memory. For multi-megabyte requests or huge lists, consider JAXB/StAX, streaming, payload size caps, and element-count limits.

An explicit path like:

~~~xpath
/ord:GetOrderRequest/ord:orderId
~~~

is clearer and less risky than:

~~~xpath
//ord:orderId
~~~

because the second form can match an unintended `orderId` nested in another branch.

### 14.4. Do Not Rely on XPath to Verify Authorization or Signatures

SOAP Headers may carry WS-Security tokens/signatures while the Body carries business data. XPath locating `orderId` **never proves** the caller is authorized to view the order or that the signature is valid.

Place authentication/trust policies, WS-Security, and domain authorization in their proper layers. If the SOAP Body is signed, ensure the pipeline verifies signatures before trusting data, and never mutate signed XML in ways that invalidate signatures.

## 15. Common Pitfalls and How to Diagnose Them

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| XPath returns empty string despite XML having the element | Missing `@Namespace` or wrong prefix mapping | Check `targetNamespace`, `@Namespace`, and XPath |
| XPath misses element when XML uses default namespace | Unprefixed XPath written | Add prefix in XPath mapped to the right URI |
| Sending a different prefix breaks tests | Comparing prefix strings instead of QNames | Match namespace URI + local name |
| `@PayloadRoot` matches yet XPath returns nothing | XPath anchored at SOAP Envelope or wrong path | Anchor from payload root |
| Attribute XPath returns empty | Unqualified attribute queried with prefix, or vice versa | Check `attributeFormDefault` and `form` |
| Boolean returns `true` when XML says `false` | Using `boolean(node-set)` to test value | Distinguish node presence from `xs:boolean` value |
| `<x/>` and absent element both return `""` | Using `string(...)` | Check presence/`nil` before interpreting value |
| Only the first item is returned | Binding multi-node XPath to `String` | Use `NodeList` or JAXB `List` |
| Converter fails for parameter type | Unsupported type with no `ConversionService` converter | Use `String`/`Node`/`NodeList` or register converter |
| XSD-invalid request reaches business logic | Validation disabled or incomplete schema | `PayloadValidatingInterceptor` and negative tests |
| Runtime reports missing endpoint adapter | Missing annotation infra or bean context | `@EnableWs`, `<sws:annotation-driven/>`, resolvers |
| v2 request hits v1 endpoint | QName/versioning bypassed | Eliminate `local-name()` workarounds |
| Unexpected SOAP Fault | Differing SOAP version/resolver/interceptor config | Check bindings, Fault mapping, and HTTP status |

### 15.1. Short Debugging Workflow

If the endpoint receives requests yet `orderId` arrives empty:

1. Inspect the raw SOAP payload (masking sensitive data), root QName, and namespace URI.
2. Verify `@PayloadRoot(namespace=..., localPart=...)`.
3. Confirm XPath starts from the payload root.
4. Check `@Namespace`/`@Namespaces` on method, class, and package plus override order.
5. Check which elements/attributes actually carry namespaces per XSD.
6. Build a minimal XML fixture and test namespace-aware XPath standalone.
7. Confirm schema validation is enabled and blocking invalid payloads.
8. Re-run integration tests through Spring-WS and an independent SOAP client.

Never "fix" this by stripping namespaces from XPath or grabbing the first `orderId` anywhere in the document without contract approval.

## 16. Advanced Practice: Multiple Namespaces and Boolean Values

Given payload:

~~~xml
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:com="urn:example:common:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    correlationId="REQ-2002">

    <ord:meta>
        <com:tenantId>T-02</com:tenantId>
    </ord:meta>

    <ord:orderId>ORD-2048</ord:orderId>
    <ord:includeHistory>1</ord:includeHistory>
    <ord:note xsi:nil="true"/>
</ord:SubmitOrderRequest>
~~~

Assume the XSD declares these elements accordingly, with `includeHistory` as `xs:boolean` and `note` as `nillable`.

Complete the following:

1. Declare `@PayloadRoot` for `SubmitOrderRequest`.
2. Declare `@Namespaces` for `ord`, `com`, and `xsi`.
3. Write `@XPathParam` to extract `orderId` as a `String`.
4. Write `@XPathParam` to extract `tenantId` at `ord:meta/com:tenantId`.
5. Write XPath checking whether `note` is present.
6. Write XPath determining whether `note` has `xsi:nil="true"` or `"1"`.
7. Explain why comparing `includeHistory = 'true'` is insufficient for all valid lexical forms of `xs:boolean`.
8. Write a test changing XML prefixes while keeping namespaces intact, and a test changing the namespace URI to ensure it no longer routes as v1.
9. Send an XSD-invalid request and verify the service causes zero side effects.
10. Choose between XPath and JAXB if `item` count grows into the hundreds and multiple `xs:choice` branches appear.

**Completion criteria:** extraction is independent of XML prefixes, never silently drops namespaces, clearly distinguishes absent/nil cases, and rejects contract-invalid requests per configuration.

## 17. Production Checklist for `@XPathParam`

- [ ] `@Endpoint` is component-scanned and annotation infrastructure is enabled.
- [ ] `@PayloadRoot` matches the payload root QName in XSD/WSDL.
- [ ] XPath expressions start from the **payload**, never assuming SOAP Envelope.
- [ ] Every prefix in XPath is declared with `@Namespace` or `@Namespaces`.
- [ ] Method/class/package annotations and prefix overrides have been audited.
- [ ] Default XML namespaces are handled via prefixes in XPath.
- [ ] Namespaced vs. unnamespaced attributes match the XSD.
- [ ] `@XPathParam` parameter types are supported directly or via `ConversionService`.
- [ ] `boolean(node-set)` is never misused to read `xs:boolean` values.
- [ ] `double` is never used for monetary amounts requiring decimal precision.
- [ ] Missing/empty/nil and multi-node lists are handled explicitly.
- [ ] `PayloadValidatingInterceptor`/schema validation and domain validation are enforced properly.
- [ ] XPath expressions are static, or protected against injection if dynamic XPath is truly required.
- [ ] XML parsers and the SOAP stack are hardened with resource limits.
- [ ] Tests cover prefix changes, default namespaces, wrong namespaces, wrong QNames, and negative XSD cases.
- [ ] SOAP/HTTP integration tests and independent client interoperability tests run when required.

## 18. Key Takeaways

- **`@XPathParam`** injects XPath evaluation results into endpoint parameters; it is neither an endpoint routing mechanism nor an XSD validator.
- **`@PayloadRoot`** selects endpoints by payload QName; **`@Namespace`/`@Namespaces`** bind XPath prefixes to namespace URIs.
- **Prefixes in XML do not have to match prefixes in Java XPath.** Only namespace URIs and local names matter.
- **XML default namespaces do not automatically apply to unprefixed names in XPath 1.0**; declare and use prefixes explicitly.
- **Unprefixed attributes generally do not belong to the default namespace**, unlike elements.
- **XPath booleans, strings, and node-sets have distinct semantics**; be careful with absent, empty, nil, and repeating nodes.
- **XPath suits extracting a few simple fields**; for complex payloads, favor JAXB/OXM or structured XML processing.
- **Contract-first and security do not depend on the extraction technique**: XSD validation, SOAP Faults, authorization, and WS-Security remain mandatory per contract.

### Official References

- [Spring-WS Reference — `@XPathParam`](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)
- [Spring-WS API — `XPathParam`](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/annotation/XPathParam.html)
- [Spring-WS API — `Namespace`](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/annotation/Namespace.html)
- [Spring-WS API — `Namespaces`](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/annotation/Namespaces.html)

**Self-check question:** A SOAP client sends `GetOrderRequest` using default namespace `xmlns="urn:example:orders:v1"` with a valid `orderId`. The endpoint uses `@PayloadRoot(namespace="urn:example:orders:v1", localPart="GetOrderRequest")`, yet `@XPathParam("/GetOrderRequest/orderId")` returns empty. Why did routing succeed while XPath found nothing? Fix the annotations, distinguish the `@correlationId` attribute case, and describe a test confirming the fix does not depend on XML prefixes.
