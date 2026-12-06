# Namespaces, URIs, Prefixes, and Qualified Names (QName)

In **Spring Web Services (Spring-WS)**, a SOAP message is routed and validated based on its XML structure. An element name like `CreateOrderRequest` is only part of its identity: the system also needs to know which **namespace** the element belongs to. Understanding namespaces, URIs, prefixes, and **QNames** properly is foundational to designing **contract-first** XSD/WSDL, configuring JAXB mappings, and avoiding integration bugs when two parties use different prefixes.

## Learning Objectives

After this lesson, you will be able to:

- Explain why two elements with the same local name can still be two distinct elements.
- Distinguish namespace URI, prefix, local name, QName, and the `{namespaceURI}localName` notation.
- Determine the namespace of elements, attributes, and QName values when reading XML.
- Reconcile QNames across SOAP payloads, XSD/WSDL declarations, JAXB, and Spring-WS `@PayloadRoot`.
- Identify common namespace errors and trace messages from client to endpoint.

## 1. Why Does XML Need Namespaces?

Suppose an enterprise integrates a sales system and a warehouse system. Both use the name `id`, but one means an order ID while the other means a package ID:

```xml
<order>
    <id>ORD-1024</id>
</order>

<parcel>
    <id>PKG-8899</id>
</parcel>
```

In this simple example, the parent element helps a human reader infer the meaning. However, when multiple systems share payloads, relying solely on names like `id` or `status` is not enough to identify an element in an XML contract. Namespaces provide a naming scope to prevent collisions.

```xml
<ord:id xmlns:ord="https://example.org/contracts/order/v1">ORD-1024</ord:id>
<ship:id xmlns:ship="https://example.org/contracts/shipping/v1">PKG-8899</ship:id>
```

Both elements have the **local name** `id`, but different **namespace URIs**, so they have different **QNames**.

In terms of identity, a namespaced element name is determined by the pair:

**(namespace URI, local name)**

The prefix is only a shorthand notation inside an XML document. It plays no part in deciding whether two names are equal.

## 2. Distinguishing Namespace URI, Prefix, Local Name, and QName

Consider the following XML snippet:

```xml
<ord:CreateOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:CreateOrderRequest>
```

| Concept | Value in Example | Role |
|---|---|---|
| **Namespace URI** | `https://example.org/contracts/order/v1` | Identifies the namespace of the contract. |
| **Prefix** | `ord` | An alias declared via `xmlns:ord`, used for concise writing within the XML scope. |
| **Local name** | `CreateOrderRequest` | The name after the `:` character, or the entire name if no prefix is present. |
| **QName in XML** | `ord:CreateOrderRequest` | A prefixed name resolved against the namespace declarations currently in scope. |
| **Expanded name** | `{https://example.org/contracts/order/v1}CreateOrderRequest` | Explicit representation of the URI and local name pair, commonly seen in Java libraries and error messages. |

**A namespace URI does not have to be a reachable URL.** A URI starting with `https://...` may look like a web address, but XML uses it purely as an identifier and does not require a server to serve a document at that address. URIs in the `urn:...` form are equally valid if systems agree to use them.

You should distinguish three things that are often confused:

- **Namespace URI**: the logical identity of a group of XML names.
- **Endpoint URL**: the network address to which a SOAP client sends an HTTP request, such as `https://api.example.org/ws`.
- **Schema path**: the location of an XSD file for tools to load and validate the contract, such as `schemas/order-v1.xsd`.

They may be related within a project, but they are not interchangeable. Changing the endpoint URL does not require changing the namespace; conversely, changing the namespace URI changes the QNames in the payload and breaks compatibility even if element names remain the same.

Namespace URIs must match exactly. For example, `https://example.org/contracts/order/v1` and `https://example.org/contracts/order/v1/` are two different identifier strings.

## 3. A Prefix Is a Scoped Alias, Not a Fixed Identifier

The two documents below represent the exact same expanded name for the root element:

```xml
<ord:CreateOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:CreateOrderRequest>
```

```xml
<x:CreateOrderRequest
    xmlns:x="https://example.org/contracts/order/v1">
    <x:orderId>ORD-1024</x:orderId>
</x:CreateOrderRequest>
```

Because both `ord` and `x` point to the same URI, the two root elements have the same expanded QName. A SOAP endpoint adhering to the namespace contract will treat them as the same message type.

Important rules:

1. A prefix is declared via `xmlns:prefixName="namespaceURI"`; using an undeclared prefix makes the XML document invalid under XML Namespaces.
2. A declaration is in scope on the element containing it and its descendants, unless redeclared in a child scope.
3. The same prefix can be bound to a different URI in a child scope, which changes its QName meaning there.
4. Prefixes such as `xml` and `xmlns` have reserved rules in the specification; do not repurpose them for business namespaces.
5. The prefix `tns` in XSD/WSDL examples is merely a convention standing for "this namespace", not a special keyword.

Example requiring careful scope reading:

```xml
<root xmlns:a="urn:example:orders">
    <a:id>ORD-1</a:id>
    <inner xmlns:a="urn:example:shipping">
        <a:id>PKG-1</a:id>
    </inner>
</root>
```

The two `a:id` tags in the two scopes have different expanded names. You cannot conclude two elements share the same QName just because you see the same prefix and local name.

## 4. Default Namespace and Differences Between Elements and Attributes

A declaration `xmlns="..."` sets the **default namespace** for **unprefixed element names** within that scope:

```xml
<CreateOrderRequest xmlns="https://example.org/contracts/order/v1">
    <orderId>ORD-1024</orderId>
</CreateOrderRequest>
```

Here both `CreateOrderRequest` and `orderId` belong to the namespace `https://example.org/contracts/order/v1`. Their corresponding expanded names are:

- `{https://example.org/contracts/order/v1}CreateOrderRequest`
- `{https://example.org/contracts/order/v1}orderId`

**The default namespace does not automatically apply to unprefixed attribute names.** Example:

```xml
<order xmlns="urn:example:orders"
       xmlns:meta="urn:example:metadata"
       id="A01"
       meta:id="EXT-99">
    <orderId>ORD-1024</orderId>
    <debug xmlns="">no-namespace</debug>
</order>
```

- Elements `order` and `orderId` belong to `urn:example:orders`.
- Attribute `id` is in **no namespace** (empty namespace); attribute `meta:id` belongs to `urn:example:metadata`.
- `xmlns=""` undeclares the default namespace in the scope of `debug`, so `debug` belongs to no namespace.

To place an attribute in a namespace, you must specify a prefix, such as `meta:id`. An unprefixed attribute and a prefixed attribute can have the same local name and still be two distinct attributes if their expanded names differ.

### Names in Attribute Values Do Not Automatically Become QNames

Consider the declaration:

```xml
<item xmlns:ord="urn:example:orders" type="ord:OrderType"/>
```

At the pure XML syntax level, `type` simply holds a character string. Only when a specification or schema defines this value as having type **QName** does the processor resolve `ord:OrderType` against the `xmlns:ord` declaration. Attributes such as `xsi:type`, `wsdl:part/@element`, or `ref` in XSD carry QName semantics; arbitrary business attributes do not implicitly have that semantics.

To avoid ambiguity in places that hold QName-typed values, use an explicitly declared prefix.

## 5. QName in Java: URI and Local Name Determine Equality

Java provides `javax.xml.namespace.QName` (part of the JDK, which keeps this package name even when applications migrate to Jakarta XML Binding):

```java
import javax.xml.namespace.QName;

String ns = "https://example.org/contracts/order/v1";

QName first  = new QName(ns, "CreateOrderRequest", "ord");
QName second = new QName(ns, "CreateOrderRequest", "x");

System.out.println(first.equals(second)); // true
System.out.println(first);                // {https://example.org/contracts/order/v1}CreateOrderRequest
```

`QName` stores a namespace URI, a local part, and an optional prefix. Its `equals` comparison relies on **namespace URI and local part**, ignoring the prefix. The `{URI}localName` format returned by `toString()` is a common notation for representing expanded names, not XML tag syntax that you write directly in a document.

Conversely:

```java
QName v1 = new QName("urn:example:orders:v1", "CreateOrderRequest");
QName v2 = new QName("urn:example:orders:v2", "CreateOrderRequest");

System.out.println(v1.equals(v2)); // false
```

Changing a URI when versioning a contract is a decision that directly affects SOAP routing, schema constraints, and generated clients. You should not arbitrarily change a namespace just to match a renamed folder or XSD file location.

## 6. Namespaces in XSD: `targetNamespace` and `elementFormDefault`

In **contract-first** SOAP development, XSD is typically the source defining the request/response structure before generating JAXB classes and writing endpoints. Consider a minimal schema:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/contracts/order/v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:element name="CreateOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="amount" type="xs:decimal"/>
            </xs:sequence>
            <xs:attribute name="requestId" type="xs:string"/>
        </xs:complexType>
    </xs:element>

    <xs:element name="CreateOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

There are four key points to understand:

- `xmlns:xs` specifies the namespace of the **XML Schema language**. It lets tools understand `xs:element`, `xs:string`, and `xs:complexType`. This URI is not the namespace of your business data.
- `targetNamespace` is the namespace to which the **global declarations** of this schema belong, such as the `CreateOrderRequest` element.
- `xmlns:tns` creates a convenient prefix to **reference** declarations in the same namespace, such as `type="tns:OrderType"` if such a global type existed. `targetNamespace` does not automatically create the `tns` prefix.
- `elementFormDefault="qualified"` requires **local elements** like `orderId` and `amount` to appear in the target namespace unless overridden by an explicit `form` attribute. `attributeFormDefault="unqualified"` keeps the local attribute `requestId` in no namespace unless declared otherwise.

An XML instance conforming to this schema is:

```xml
<ord:CreateOrderRequest
    xmlns:ord="https://example.org/contracts/order/v1"
    requestId="REQ-88">
    <ord:orderId>ORD-1024</ord:orderId>
    <ord:amount>125.50</ord:amount>
</ord:CreateOrderRequest>
```

If you send `<orderId>` without a prefix and without declaring a default namespace, that element is in no namespace, violating `elementFormDefault="qualified"` in this schema. Even if the text content is valid, the XSD validator may reject the message.

### `xs:import` and `xs:include` Differ in Namespace Handling

When splitting a schema across multiple files:

- `xs:include` is used for schemas sharing the same target namespace (or when an included schema declares no target namespace, per XSD chameleon rules).
- `xs:import` is used to declare a dependency on a **different namespace**, after which you use a declared prefix to reference external types/elements.

For example, an order schema needing an element defined in the customer namespace:

```xml
<xs:import
    namespace="https://example.org/contracts/customer/v1"
    schemaLocation="customer-v1.xsd"/>
```

`namespace` specifies the **identity** of the imported namespace; `schemaLocation` is a hint for **where to find the schema**. They are not two ways of writing the same value.

## 7. Namespaces in WSDL and SOAP Messages

WSDL 1.1 uses its own namespace for service description components; at the same time, it can reference elements declared by XSD.

A condensed example of a `wsdl:message`:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/wsdl/order-service">

    <wsdl:message name="CreateOrderInput">
        <wsdl:part name="parameters" element="ord:CreateOrderRequest"/>
    </wsdl:message>
</wsdl:definitions>
```

Here:

- `wsdl:definitions`, `wsdl:message`, and `wsdl:part` are elements belonging to the WSDL namespace.
- The `targetNamespace` of the **WSDL** identifies the WSDL components declared in it; it can differ from the `targetNamespace` of the **XSD**.
- `element="ord:CreateOrderRequest"` references the **global element in the XSD** by QName. For the full WSDL document to be valid and usable, that element must be present in a schema embedded or imported inside `wsdl:types`.

In SOAP, the wrapper (Envelope) and the business element (payload) belong to different namespaces:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Header/>
    <soap:Body>
        <ord:CreateOrderRequest requestId="REQ-88">
            <ord:orderId>ORD-1024</ord:orderId>
            <ord:amount>125.50</ord:amount>
        </ord:CreateOrderRequest>
    </soap:Body>
</soap:Envelope>
```

This is SOAP **1.1**, whose Envelope namespace is `http://schemas.xmlsoap.org/soap/envelope/`. SOAP **1.2** uses the Envelope namespace `http://www.w3.org/2003/05/soap-envelope`. These two URIs are not interchangeable; client and server must agree on the SOAP version, message format, and corresponding binding.

The **payload QName** in this example is `{https://example.org/contracts/order/v1}CreateOrderRequest`. This QName is independent of the `soap` prefix used on the Envelope and of the target HTTP address.

## 8. Connecting to JAXB and Spring Web Services Endpoints

Spring-WS can route requests based on the QName of the **root element inside the SOAP Body**. When using `@PayloadRoot`, the namespace and local part must match the contract:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String ORDER_NS =
            "https://example.org/contracts/order/v1";

    @PayloadRoot(namespace = ORDER_NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse handle(
            @RequestPayload CreateOrderRequest request) {
        CreateOrderResponse response = new CreateOrderResponse();
        response.setAccepted(true);
        return response;
    }
}
```

The illustrative snippet assumes `CreateOrderRequest` and `CreateOrderResponse` are JAXB-mapped to the corresponding root elements from the XSD. In a real project, parameter/return types depend on the generated JAXB code, marshaller configuration, and whether classes carry `@XmlRootElement` or require `JAXBElement` together with `ObjectFactory`.

Routing needs to match:

```text
SOAP Body child QName:
{https://example.org/contracts/order/v1}CreateOrderRequest
                       │
                       ▼
@PayloadRoot(namespace = ORDER_NS, localPart = "CreateOrderRequest")
                       │
                       ▼
             OrderEndpoint.handle(...)
```

If a SOAP client chooses the prefix `x` instead of `ord` while keeping the same namespace URI, the endpoint can still route correctly. If the client changes the **URI** or **local name**, `@PayloadRoot` above will no longer match.

On the JAXB side, namespaces can appear in annotations such as `@XmlRootElement`, `@XmlElement`, and `@XmlSchema`. With Jakarta XML Binding, a declaration in `package-info.java` may look like:

```java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "https://example.org/contracts/order/v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package org.example.orders.contract;
```

This keeps the namespace consistent across mapped elements in the package. On older Spring/JAXB versions, annotations may belong to `javax.xml.bind.annotation`; use the library package consistent with your framework version. Meanwhile, `javax.xml.namespace.QName` remains a JDK class.

When generating code from XSD, treat the QNames in the XSD as the source of truth: manually editing JAXB annotations without updating the contract can break request/response compatibility with partners.

## 9. Common Namespace Errors and How to Diagnose Them

| Symptom | Common Cause | How to Check |
|---|---|---|
| No endpoint found for payload | The QName of the first element in the SOAP Body does not match `@PayloadRoot`. | Print the payload's namespace URI and local name; compare with the annotation; do not look only at the prefix. |
| JAXB reports `unexpected element` | Actual namespace or element name differs from JAXB declarations, or the mapped root element type is wrong. | Compare `{URI}localName` in the error against the XSD and JAXB mapping. |
| XML parser reports undeclared prefix | Using `ord:...` without `xmlns:ord` in the active scope. | Find the nearest `xmlns:ord` declaration on the element or an ancestor. |
| XSD validation reports element declaration not found | Element was sent in an empty or wrong namespace, or schema import is misconfigured. | Check `targetNamespace`, `elementFormDefault`, the element's QName, and `xs:import`. |
| Same prefix but system treats them as two different elements | The prefix is bound to two different URIs in different scopes. | Inspect each `xmlns:prefix` declaration along with its applicable scope. |
| Switching to SOAP 1.2 causes Envelope/binding errors | SOAP Envelope namespace and protocol version do not match service configuration. | Verify SOAP 1.1/1.2, Envelope namespace, and WSDL binding. |
| XSD path loads fine but payload still fails | Having the schema file does not mean the XML's namespace is right. | Check the namespace URI in the XML, not just `schemaLocation` or endpoint URL. |

A practical diagnostic workflow when integrating Spring-WS:

1. **Capture the actual SOAP XML** over the wire or from a test, paying attention to the direct child element of `Body`.
2. **Resolve the QName** of that element: find its prefix, trace the active `xmlns` declaration, and write down `{URI}localName`. If there is no prefix, check the default namespace.
3. **Compare against the XSD**: verify the global element, `targetNamespace`, `elementFormDefault` rules, and `import` statements.
4. **Compare against Spring-WS/JAXB**: check `@PayloadRoot`, XML binding annotations, generated root elements, and marshaller configuration.
5. **Check the SOAP version** if the error involves Envelope, binding, or SOAP Fault handling.

When writing interoperability tests across multiple clients, include at least two cases: one message using the familiar prefix and another using a different prefix with the same namespace URI. Both must be handled as the same QName. Add a case with a different URI to confirm the contract rejects or errors as expected.

## 10. Practice Exercise: Reading QNames

Given the XML document:

```xml
<env:Envelope
    xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns="https://example.org/contracts/order/v1"
    xmlns:a="https://example.org/contracts/audit/v1">
    <env:Body>
        <CreateOrderRequest a:traceId="T-42" source="B2B">
            <orderId>ORD-1024</orderId>
        </CreateOrderRequest>
    </env:Body>
</env:Envelope>
```

Resolve the expanded names of the following elements and attributes. Results:

| Component | Expanded Name |
|---|---|
| `env:Body` | `{http://schemas.xmlsoap.org/soap/envelope/}Body` |
| `CreateOrderRequest` | `{https://example.org/contracts/order/v1}CreateOrderRequest` |
| `orderId` | `{https://example.org/contracts/order/v1}orderId` |
| Attribute `a:traceId` | `{https://example.org/contracts/audit/v1}traceId` |
| Attribute `source` | `source`, in no namespace |

This example shows you can omit a prefix on the payload and still match `@PayloadRoot(namespace = "...", localPart = "CreateOrderRequest")`. Elements and attributes follow two different namespace resolution rules.

## Summary

To read a SOAP contract accurately, always identify **namespace URI + local name** before comparing XML names. Prefixes and default namespaces determine how names are written within document scope; `targetNamespace` and `form` rules in XSD determine valid QNames; WSDL references contract component QNames; and JAXB along with Spring-WS `@PayloadRoot` must map to those exact QNames.

When encountering integration errors, checking the payload's actual QName is usually far more effective than comparing tag names, prefixes, service URLs, or XSD file paths alone.
