# Different Prefixes with the Same QName and Common Namespace Errors

In SOAP integration, two XML messages can look **completely different in their prefixes** yet still carry the exact same business element. Conversely, two messages sharing the tag name `GetOrderStatusRequest` can have **different QNames** and be routed by Spring Web Services (Spring-WS) to two different endpoints—or to no endpoint at all.

For example, `<a:GetOrderStatusRequest xmlns:a="urn:example:order:v1">` and `<b:GetOrderStatusRequest xmlns:b="urn:example:order:v1">` share the **same QName**, because both prefixes point to the same namespace URI. However, `<a:GetOrderStatusRequest xmlns:a="urn:example:order:v2">` no longer shares a QName with the `v1` element even though the tag name and prefix `a` stayed the same.

This lesson belongs to the **Message Routing** chapter of the **SPRING_WEB_SERVICES** module. In the **contract-first** approach, XSD/WSDL defines XML elements and namespaces; JAXB/OXM maps between objects and XML; `@PayloadRoot` routes requests to endpoints; and SOAP clients, interceptors, SOAP Faults, XML security, and WS-Security must all handle those QNames consistently. Understanding prefixes and QNames prevents "No endpoint mapping found," "unexpected element," and validation failures when connecting enterprise systems.

## 1. Learning objectives

After this lesson, you will be able to:

- Define and distinguish **namespace URI**, **prefix**, **local name**, **QName**, and **expanded name**.
- Prove that two elements with different prefixes but matching URI and local name share the same QName.
- Explain why a default namespace applies to unprefixed elements but **does not apply to unprefixed attributes**.
- Read `targetNamespace`, `elementFormDefault`, `form`, and XSD declarations to determine the payload's actual QName.
- Understand how Spring-WS uses `@PayloadRoot` to choose an endpoint and why `SOAPAction`/WS-Addressing do not replace QNames by default.
- Diagnose namespace errors: wrong URI, casing changes, trailing `/`, inherited namespaces, undeclared prefixes, unqualified child elements, and SOAP version mix-ups.
- Test routing, JAXB unmarshalling, XSD validation, and SOAP Faults with prefix and default-namespace variants.
- Recognize the impact of prefixes and canonicalization on XML Signatures/WS-Security so XML is not altered carelessly.

## 2. What is a QName and why is a prefix not an identity?

XML Namespaces allow identical names like `Request` to coexist across different systems without ambiguity. Every element name has two fundamental parts:

1. **Namespace URI**: a string identifying the namespace.
2. **Local name**: the name after the colon, or the entire tag name if unprefixed.

When serialized, a QName may appear as `prefix:localName`, yet **a prefix is merely an alias scoped to where it is declared**. When comparing XML by namespace, readers usually express it as an **expanded name**:

```text
{namespaceURI}localName
```

Example:

```xml
<a:GetOrderStatusRequest xmlns:a="https://example.org/contracts/order/v1"/>
<b:GetOrderStatusRequest xmlns:b="https://example.org/contracts/order/v1"/>
```

Both elements have the expanded name:

```text
{https://example.org/contracts/order/v1}GetOrderStatusRequest
```

Prefixes `a` and `b` **do not create two element types**. An endpoint matching by QName must treat them as the same business element.

Compare these examples:

| XML Element | Namespace URI | Local Name | Compared to First Example |
|---|---|---|---|
| `<a:Request xmlns:a="urn:order:v1"/>` | `urn:order:v1` | `Request` | Reference baseline |
| `<x:Request xmlns:x="urn:order:v1"/>` | `urn:order:v1` | `Request` | **Same QName** |
| `<Request xmlns="urn:order:v1"/>` | `urn:order:v1` | `Request` | **Same QName** |
| `<a:Request xmlns:a="urn:order:v2"/>` | `urn:order:v2` | `Request` | **Different QName** |
| `<a:request xmlns:a="urn:order:v1"/>` | `urn:order:v1` | `request` | **Different QName** |
| `<Request/>` | No namespace | `Request` | **Different QName** |

XML is case-sensitive for both local names and namespace URIs. Never use `equalsIgnoreCase` to compare QNames.

### Namespace URIs do not have to be reachable URLs

`https://example.org/contracts/order/v1` looks like a URL, but as a namespace it acts purely as an **identifier**; XML parsers do not make HTTP requests to that address to resolve QNames. Fetching XSD/WSDL is a separate mechanism: `xsi:schemaLocation`, `xs:import/@schemaLocation`, `wsdl:import`, or a published contract URL.

Never rewrite a namespace URI to match a live staging/production hostname unless the contract specifies it. A namespace belongs to the contract, not the transport endpoint URL.

## 3. Scoping rules for prefix declarations and default namespaces

Namespaces are declared via `xmlns:prefix="URI"` or `xmlns="URI"` on an element. The declaration applies to that element and its descendants unless overridden in a nested scope.

### 3.1. Prefixes can be renamed and reused

```xml
<ord:GetOrderStatusRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:orderId>ORD-001</ord:orderId>
</ord:GetOrderStatusRequest>
```

Same content using prefix `p`:

```xml
<p:GetOrderStatusRequest
    xmlns:p="https://example.org/contracts/order/v1">
    <p:orderId>ORD-001</p:orderId>
</p:GetOrderStatusRequest>
```

Both root and child elements have identical QNames across both examples. Choosing `ord`, `p`, or `ns2` is purely an XML serialization choice, not a contract change.

### 3.2. Default namespaces apply to unprefixed elements

```xml
<GetOrderStatusRequest
    xmlns="https://example.org/contracts/order/v1">
    <orderId>ORD-001</orderId>
</GetOrderStatusRequest>
```

Here:

- The root has no prefix yet belongs to `https://example.org/contracts/order/v1`.
- Child `orderId` also has no prefix and **inherits the default namespace**.
- Thus this XML has the exact same expanded names as the `ord`/`p` examples above.

A frequent mistake is thinking **no `:` means no namespace**. That is false whenever a default namespace is in scope.

### 3.3. Default namespaces do not automatically apply to unprefixed attributes

```xml
<GetOrderStatusRequest
    xmlns="https://example.org/contracts/order/v1"
    source="portal"
    ord:channel="web"
    xmlns:ord="https://example.org/contracts/order/v1">
    <orderId>ORD-001</orderId>
</GetOrderStatusRequest>
```

In the XML above:

| Node | Expanded Name |
|---|---|
| Root `GetOrderStatusRequest` | `{https://example.org/contracts/order/v1}GetOrderStatusRequest` |
| Child `orderId` | `{https://example.org/contracts/order/v1}orderId` |
| Attribute `source` | `{}source` (no namespace) |
| Attribute `ord:channel` | `{https://example.org/contracts/order/v1}channel` |

`xmlns` and `xmlns:ord` are **namespace declarations**, not ordinary business attributes matched against `xs:attribute`.

This matters when an XSD specifies `attributeFormDefault="unqualified"` or when JAXB uses `@XmlAttribute`. If a client adds a prefix to an attribute declared with no namespace, the validator may reject it even though the string value is unchanged.

### 3.4. Nested declarations can alter QNames

```xml
<ord:GetOrderStatusRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <ord:orderId>ORD-001</ord:orderId>
    <wrapper xmlns="urn:example:diagnostic">
        <orderId>ORD-002</orderId>
    </wrapper>
</ord:GetOrderStatusRequest>
```

`ord:orderId` belongs to the business namespace; `orderId` inside `wrapper` belongs to `urn:example:diagnostic` because the default namespace was rebound. Both elements share a local name but have different QNames.

Within one XML document, a prefix can also be **rebound** to another URI:

```xml
<root xmlns:a="urn:one">
    <a:item/>
    <nested xmlns:a="urn:two">
        <a:item/>
    </nested>
</root>
```

The two `a:item` elements do not have the same QName: the prefix matches, yet the URI in scope at each use differs. Debugging by comparing **prefix strings** leads to the wrong conclusion.

## 4. End-to-end XSD contract: determining exact QNames from schema

Suppose a SOAP service handles order status lookups. Schema `orders-v1.xsd` contains:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/contracts/order/v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:simpleType name="NonBlankId">
        <xs:restriction base="xs:token">
            <xs:minLength value="1"/>
            <xs:maxLength value="64"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderStatusRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="ord:NonBlankId"/>
                <xs:element name="orderId" type="ord:NonBlankId"/>
            </xs:sequence>
            <xs:attribute name="source"
                          type="xs:string"
                          use="optional"/>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderStatusResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="ord:NonBlankId"/>
                <xs:element name="orderId" type="ord:NonBlankId"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Important namespace constraints:

- `targetNamespace`: both **global elements** `GetOrderStatusRequest` and `GetOrderStatusResponse` belong to `https://example.org/contracts/order/v1`.
- `elementFormDefault="qualified"`: local elements `requestId`, `orderId`, and `status` must also belong to the business namespace (unless overridden by `form`).
- `attributeFormDefault="unqualified"`: local attribute `source` has **no namespace** when unprefixed.
- `ord:NonBlankId` is the QName of an **XSD type**, not an XML element QName.
- `xs:sequence`: the request must place `requestId` before `orderId`. Right namespaces alone do not make a payload valid.

XSD does not name operations, pick the SOAP version, or define HTTP URLs. WSDL binds global elements to inputs/outputs, bindings, and the service address.

### 4.1. Three payloads equally valid by namespace

**Variant A — prefix `ord`:**

```xml
<ord:GetOrderStatusRequest
    xmlns:ord="https://example.org/contracts/order/v1"
    source="portal">
    <ord:requestId>REQ-001</ord:requestId>
    <ord:orderId>ORD-100</ord:orderId>
</ord:GetOrderStatusRequest>
```

**Variant B — prefix `x`:**

```xml
<x:GetOrderStatusRequest
    xmlns:x="https://example.org/contracts/order/v1"
    source="portal">
    <x:requestId>REQ-001</x:requestId>
    <x:orderId>ORD-100</x:orderId>
</x:GetOrderStatusRequest>
```

**Variant C — default namespace:**

```xml
<GetOrderStatusRequest
    xmlns="https://example.org/contracts/order/v1"
    source="portal">
    <requestId>REQ-001</requestId>
    <orderId>ORD-100</orderId>
</GetOrderStatusRequest>
```

All three represent the **same QName tree**: the root and both children share the same namespace URI, local names, and ordering; `source` is a namespaceless attribute in all three. They should be processed as identical contract inputs. A JAXB serializer may emit a different representation that is still QName-equivalent.

### 4.2. Right root, wrong child namespaces

A commonly confusing example:

```xml
<ord:GetOrderStatusRequest
    xmlns:ord="https://example.org/contracts/order/v1">
    <requestId>REQ-001</requestId>
    <orderId>ORD-100</orderId>
</ord:GetOrderStatusRequest>
```

The root has the right QName, yet both children have **no namespace** because there is no default namespace in scope. Under `elementFormDefault="qualified"`, they must be `ord:requestId` and `ord:orderId` (or unprefixed under the matching default namespace). Consequently:

- Spring-WS `@PayloadRoot` can still **route to the right endpoint**, since it checks the root.
- XSD validation will **reject the payload**, because the children have the wrong QNames.
- Without validation enabled, JAXB may fail to bind fields, leaving them null or throwing errors depending on binding/implementation.
- The system must never treat "endpoint was found" as proof the request is valid.

This is why you must inspect **QNames at every level**, not just the first element of the SOAP Body.

## 5. WSDL links XSD QNames to inputs, outputs, and operations

A document/literal WSDL 1.1 can link them as follows (excerpt):

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="https://example.org/wsdl/order-service/v1"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/wsdl/order-service/v1">

    <wsdl:message name="GetOrderStatusInput">
        <wsdl:part name="parameters"
                   element="ord:GetOrderStatusRequest"/>
    </wsdl:message>

    <wsdl:message name="GetOrderStatusOutput">
        <wsdl:part name="parameters"
                   element="ord:GetOrderStatusResponse"/>
    </wsdl:message>

    <wsdl:portType name="OrderPortType">
        <wsdl:operation name="GetOrderStatus">
            <wsdl:input message="tns:GetOrderStatusInput"/>
            <wsdl:output message="tns:GetOrderStatusOutput"/>
        </wsdl:operation>
    </wsdl:portType>
</wsdl:definitions>
```

This is an **excerpt**, not a complete WSDL: you must declare/import the schema inside `wsdl:types` and define `wsdl:binding` and `wsdl:service` so clients know the SOAP binding and address.

Distinguish two namespaces:

```text
WSDL targetNamespace:
  https://example.org/wsdl/order-service/v1

XSD targetNamespace:
  https://example.org/contracts/order/v1

WSDL message QName:
  {https://example.org/wsdl/order-service/v1}GetOrderStatusInput

XML payload root QName:
  {https://example.org/contracts/order/v1}GetOrderStatusRequest
```

`GetOrderStatusInput` is a **WSDL message** name and does not automatically appear inside the SOAP Body. With document/literal and `part element="ord:GetOrderStatusRequest"`, the SOAP Body holds the **XSD element** `GetOrderStatusRequest`. The operation name `GetOrderStatus` does not replace the root QName either.

### When encountering different prefixes in WSDL

One WSDL file may write `ord:GetOrderStatusRequest` while another writes `data:GetOrderStatusRequest`. If `xmlns:ord` and `xmlns:data` point to the **same namespace URI**, the QName of `wsdl:part/@element` **does not change**.

Conversely, changing `xmlns:ord` in the WSDL to `/v2` while the schema only defines `/v1` breaks the contract reference. A **harmless** prefix change can accompany a **breaking** URI change; always check URI/local-name pairs rather than plain text diffs.

## 6. SOAP Envelope, Body, and payload namespaces

SOAP has its own protocol namespace separate from business namespaces:

| Component | Example Namespace |
|---|---|
| SOAP 1.1 Envelope/Body | `http://schemas.xmlsoap.org/soap/envelope/` |
| SOAP 1.2 Envelope/Body | `http://www.w3.org/2003/05/soap-envelope` |
| `GetOrderStatusRequest` payload | `https://example.org/contracts/order/v1` |
| XML Schema instance attributes | `http://www.w3.org/2001/XMLSchema-instance` |
| WS-Security headers | Specific WS-Security standard/policy namespaces |

A QName-valid SOAP 1.1 request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderStatusRequest source="portal">
            <ord:requestId>REQ-001</ord:requestId>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderStatusRequest>
    </soap:Body>
</soap:Envelope>
```

Variant with changed SOAP and payload prefixes:

```xml
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:p="https://example.org/contracts/order/v1">
    <s:Body>
        <p:GetOrderStatusRequest source="portal">
            <p:requestId>REQ-001</p:requestId>
            <p:orderId>ORD-100</p:orderId>
        </p:GetOrderStatusRequest>
    </s:Body>
</s:Envelope>
```

At the element QName level, both messages use SOAP 1.1 Envelope and the exact same business payload. Omitting the empty `Header` in the second variant does not alter the payload name; `Header` is an optional SOAP Envelope component.

**Never infer SOAP version from prefix.** `soap:Envelope` can be SOAP 1.1 or 1.2 depending on which URI `soap` binds to. Changing the URI from SOAP 1.1 to SOAP 1.2 is a **protocol version change**, not a prefix rename.

### Do not let the payload fall into the SOAP namespace

Wrong:

```xml
<Envelope xmlns="http://schemas.xmlsoap.org/soap/envelope/">
    <Body>
        <GetOrderStatusRequest>
            <requestId>REQ-001</requestId>
            <orderId>ORD-100</orderId>
        </GetOrderStatusRequest>
    </Body>
</Envelope>
```

The default namespace of `Envelope` propagates down to `GetOrderStatusRequest` and `requestId`, placing them in the **SOAP Envelope namespace** rather than the business namespace. The parser recognizes Envelope/Body, yet an `@PayloadRoot` endpoint expecting `https://example.org/contracts/order/v1` will not match this payload.

Fix it by resetting the default namespace on the payload or adding a business prefix:

```xml
<Envelope xmlns="http://schemas.xmlsoap.org/soap/envelope/">
    <Body>
        <GetOrderStatusRequest
            xmlns="https://example.org/contracts/order/v1">
            <requestId>REQ-001</requestId>
            <orderId>ORD-100</orderId>
        </GetOrderStatusRequest>
    </Body>
</Envelope>
```

In the corrected example, `Envelope` and `Body` remain in the SOAP namespace from the outer scope, while the payload and its children inherit the new default namespace from the payload itself.

## 7. Spring-WS routes `@PayloadRoot` by expanded QName

Spring Web Services supports endpoint annotations and XML content-based mapping. With `@EnableWs` infrastructure in place, `@PayloadRoot` selects methods by the **namespace URI and local name of the payload element**.

Example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {

    private static final String ORDER_NS =
        "https://example.org/contracts/order/v1";

    private final OrderQueryService service;

    public OrderEndpoint(OrderQueryService service) {
        this.service = service;
    }

    @PayloadRoot(
        namespace = ORDER_NS,
        localPart = "GetOrderStatusRequest"
    )
    @ResponsePayload
    public GetOrderStatusResponse getOrderStatus(
            @RequestPayload GetOrderStatusRequest request) {

        GetOrderStatusResponse response =
            new GetOrderStatusResponse();

        response.setRequestId(request.getRequestId());
        response.setOrderId(request.getOrderId());
        response.setStatus(
            service.findStatus(request.getOrderId())
        );

        return response;
    }
}
```

`OrderQueryService`, `GetOrderStatusRequest`, and `GetOrderStatusResponse` are application classes; the example assumes JAXB classes were generated from XSD and the marshaller/endpoint adapter supports them. When XJC generates `JAXBElement<T>` instead of an `@XmlRootElement` class, adjust the endpoint signature or response wrapper to match the generated code.

Spring-WS ignores whether `ord`, `p`, or a default namespace was used once **`@PayloadRoot` mapping** is configured by QName. It compares against:

```text
{https://example.org/contracts/order/v1}GetOrderStatusRequest
```

Meaning it does **not** compare only the local name, does **not** require a fixed prefix, and does **not** treat `/v2` as `/v1`.

### 7.1. Which mapping types can rely on other signals?

Spring-WS has multiple `EndpointMapping` strategies. With payload-root annotation mapping, `@PayloadRoot` decides by QName. In suitable configurations, it can also map by **`SOAPAction`** or other criteria, such as `@SoapAction`/`SoapActionAnnotationMethodEndpointMapping`.

Never say "Spring-WS always uses only QNames." A more accurate statement is:

> **For methods routed by `@PayloadRoot`, the XML element name inside the SOAP Body is resolved to a QName and used to select the endpoint.**

When an application registers multiple mapping strategies, priority order and runtime config determine which endpoint receives a request. Test against your active config, especially if partners still send an older `SOAPAction` while switching to a new QName.

### 7.2. Two operations with the same local name and different namespaces

You can declare two versions:

```java
@PayloadRoot(
    namespace = "https://example.org/contracts/order/v1",
    localPart = "GetOrderStatusRequest"
)
public Object handleV1(@RequestPayload Object request) {
    // ...
    return null;
}

@PayloadRoot(
    namespace = "https://example.org/contracts/order/v2",
    localPart = "GetOrderStatusRequest"
)
public Object handleV2(@RequestPayload Object request) {
    // ...
    return null;
}
```

This is **hypothetical routing-illustration code**, not a complete endpoint with JAXB/response contracts. The two methods do not collide at the QName level because their namespace URIs differ. Still, build distinct `v1`/`v2` models, validation, and WSDLs rather than using `Object` or `return null` in production code.

If two methods within the same `@PayloadRoot` strategy declare the **exact same namespace/localPart**, the framework can hit a mapping conflict at startup or fail to establish unique routing. Each operation QName should map cleanly to one handler per architecture.

## 8. Common namespace errors table and identification

| Code | Symptom | Cause at QName Level | Layer Usually Failing |
|---|---|---|---|
| N01 | `ord` changed to `x` with same URI | **No QName error** | Proper tests must accept it. |
| N02 | URI `/v1` changed to `/v2` | Root QName changed | Endpoint mapping or XSD. |
| N03 | Trailing `/` added to URI | URI differs character-for-character | Endpoint mapping/XSD. |
| N04 | Case changed in URI | URIs differ under case-sensitive matching | Endpoint mapping/XSD. |
| N05 | Root has right prefix, child unprefixed without default ns | Child QName wrong despite valid root | XSD validation/JAXB. |
| N06 | Unprefixed payload inherits SOAP default namespace | Root sits in SOAP URI, not contract URI | Endpoint mapping. |
| N07 | Prefix used without `xmlns` declaration | XML is not namespace-well-formed | XML parser, before endpoint. |
| N08 | Prefix redeclared in child scope | Some children unexpectedly move to another URI | XSD/JAXB. |
| N09 | Unprefixed attribute assumed to inherit default ns | Misconception: attributes have no namespace | XSD/JAXB attribute mapping. |
| N10 | WSDL part references prefix bound to old namespace | Referenced WSDL element QName no longer exists | WSDL/XSD import, client generation. |
| N11 | SOAP 1.1 Envelope URI changed to SOAP 1.2 | Protocol QName changed | SOAP message factory/binding. |
| N12 | Prefix right, local name casing differs | Local name changed | Mapping/XSD. |
| N13 | Payload namespace right, WSDL operation name wrong | Not necessarily a payload QName issue | WSDL/client binding, depends on mapping strategy. |
| N14 | XML uses `xsi:type` with undeclared prefix | Cannot resolve type QName | Parser/XSD/JAXB. |

**Quick triage:** extract the root element **directly inside the SOAP Body**, print its **namespace URI** and **local name** using a namespace-aware XML parser, and compare against `@PayloadRoot` and `wsdl:part/@element`. If the root matches, check every child element against the XSD.

### 8.1. Trailing `/` and different schemes

```text
https://example.org/contracts/order/v1
https://example.org/contracts/order/v1/
http://example.org/contracts/order/v1
```

These three URIs are **three distinct strings**. XML namespaces do not normalize trailing slashes, `http` vs. `https`, or domains to suit an application.

Never edit a namespace to match the server's deployment URL. A contract can use an `https` URI even when the endpoint runs behind an internal HTTP hostname. Changing `targetNamespace` is a contract change that can break JAXB, WSDL, and existing clients.

### 8.2. Undeclared prefix

```xml
<ord:GetOrderStatusRequest>
    <ord:orderId>ORD-100</ord:orderId>
</ord:GetOrderStatusRequest>
```

Without `xmlns:ord` on the element or an ancestor, this XML is **invalid per XML Namespaces**. A namespace-aware parser rejects it before any `@PayloadRoot` lookup runs.

Never work around this by guessing that prefix `ord` "probably means the order namespace"; fix the client's XML output.

### 8.3. Resetting the default namespace mid-document

```xml
<GetOrderStatusRequest
    xmlns="https://example.org/contracts/order/v1">
    <requestId>REQ-001</requestId>
    <section xmlns="">
        <orderId>ORD-100</orderId>
    </section>
</GetOrderStatusRequest>
```

`xmlns=""` resets the default namespace to **no namespace** for unprefixed elements in that scope. When the schema expects `ord:orderId` directly under the root, this example both breaks structure (`section` is undeclared) and strips the namespace from `orderId` inside.

When debugging, watch for `xmlns=""` declarations accidentally emitted by serializers or XML fragments stitched from multiple sources.

### 8.4. `xsi:type` also contains a QName

Namespaces do not appear only in element names. Certain attribute values are defined by XML Schema as **QName-valued**, such as `xsi:type`:

```xml
<ord:item
    xmlns:ord="https://example.org/contracts/order/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:type="ord:SpecialOrderItemType"/>
```

`ord:SpecialOrderItemType` requires `ord` to be properly declared. Renaming the prefix to `p` and updating `xsi:type="p:SpecialOrderItemType"` with `xmlns:p` bound to the same URI keeps the type QName unchanged. Renaming only the tag prefix while forgetting `xsi:type` prevents parsers, schemas, and JAXB from resolving the type.

Never alter text values shaped like `prefix:name` unless you know whether the field is QName-valued or plain business text. An ordinary attribute like `orderId="ord:123"` does not implicitly represent a QName.

## 9. JAXB and Spring OXM: a valid root QName is not enough

In contract-first development, XSDs usually generate JAXB classes annotated with `@XmlRootElement`, `@XmlType`, `@XmlElement`, `@XmlSchema`, and `@XmlElementDecl`.

Package-level namespace example:

```java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "https://example.org/contracts/order/v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package org.example.order.contract;
```

And an illustrative request class:

```java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "", propOrder = {"requestId", "orderId"})
@XmlRootElement(name = "GetOrderStatusRequest")
public class GetOrderStatusRequest {

    @XmlElement(required = true)
    protected String requestId;

    @XmlElement(required = true)
    protected String orderId;

    // Getters/setters omitted.
}
```

Combined with `@XmlSchema` (in the same Java package), JAXB knows that root `GetOrderStatusRequest` and children `requestId`/`orderId` belong to the contract namespace. During marshalling, the concrete prefix may differ from examples in docs, yet expanded names must match.

**Common pitfalls:**

- `@XmlRootElement(name=...)` has the right local name while the package lacks a namespace: XML marshals with a **namespaceless** root.
- `@XmlSchema` placed on the wrong package: JAXB classes emit an unintended namespace.
- Wrong `@XmlElement(namespace=...)`: root matches, yet children land in a different namespace.
- `@XmlType(propOrder=...)` disagrees with `xs:sequence`: XML is well-formed yet rejected by XSD.
- A global element referencing a **named complex type** may be mapped by XJC via `ObjectFactory` and `JAXBElement<T>` rather than `@XmlRootElement` directly. The root QName then lives on `@XmlElementDecl`/`JAXBElement`.

In Spring-WS, `Jaxb2Marshaller` can act as the OXM bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrderJaxbConfiguration {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.order.contract");
        return marshaller;
    }
}
```

`setContextPath` requires JAXB metadata in the package (such as `ObjectFactory` or `jaxb.index`); `setClassesToBeBound(...)` can also be used depending on generated code structure. In Spring Boot 3 / Spring-WS 4, JAXB annotations belong to `jakarta.xml.bind.*`, while `javax.xml.namespace.QName` remains in the JDK.

Read `unexpected element (uri:"...", local:"...")` errors by inspecting the **exact URI and local name** reported by JAXB. Do not just look for whether the message mentions prefix `ns2`. Prefixes are presentation; URI and local name reveal the binding mismatch.

## 10. Inspecting QNames in Java instead of comparing XML strings

A reliable way to check is parsing with a namespace-aware XML parser and printing the element's QName. Using DOM/JAXP:

```java
import java.io.StringReader;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.xml.sax.InputSource;

String xml = """
    <p:GetOrderStatusRequest
        xmlns:p="https://example.org/contracts/order/v1">
        <p:requestId>REQ-001</p:requestId>
        <p:orderId>ORD-100</p:orderId>
    </p:GetOrderStatusRequest>
    """;

DocumentBuilderFactory factory =
    DocumentBuilderFactory.newInstance();
factory.setNamespaceAware(true);

// Known static input example to illustrate QName extraction.
// For untrusted XML, add DTD/entity restrictions
// and proper parser hardening before parsing.

Document document = factory.newDocumentBuilder()
    .parse(new InputSource(new StringReader(xml)));

Element root = document.getDocumentElement();

System.out.println(root.getNamespaceURI());
System.out.println(root.getLocalName());
System.out.println(root.getPrefix());
```

Corresponding output:

```text
https://example.org/contracts/order/v1
GetOrderStatusRequest
p
```

Changing `p` to `ord` while keeping the same URI leaves the first two lines **unchanged**; only the prefix line changes. In routing logic, compare the first two, or construct a `QName` properly:

```java
import javax.xml.namespace.QName;

QName expected = new QName(
    "https://example.org/contracts/order/v1",
    "GetOrderStatusRequest"
);

QName actual = new QName(
    root.getNamespaceURI() == null ? "" : root.getNamespaceURI(),
    root.getLocalName()
);

boolean sameName = expected.equals(actual);
```

`QName.equals` compares namespace URI and local part; prefixes do not participate. Note that `getLocalName()` can return `null` if the parser is not namespace-aware; always enable `setNamespaceAware(true)`.

### Never use XPath without a namespace context

In XPath, `/GetOrderStatusRequest/requestId` **does not automatically match** namespaced elements just because the XML uses a default namespace. Under standard XPath 1.0, unprefixed element names in expressions are interpreted as having **no namespace**.

Write XPath with a namespace context instead:

```text
/o:GetOrderStatusRequest/o:requestId/text()
```

where prefix `o` in XPath is mapped by the application to `https://example.org/contracts/order/v1`. The XPath prefix does not have to match the prefix in the source XML; it only needs to bind to the right URI.

When writing XML assertions in SOAP tests, use QName-aware XML comparison or XPath with a `NamespaceContext`; avoid raw string comparisons that fail just because JAXB emitted `ns2` instead of `ord`.

## 11. Spring-WS test: prefix changes, endpoint stays the same

`MockWebServiceClient` tests endpoints by sending payloads directly into the Spring-WS application context. Test structure for `getOrderStatus`:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.validPayload;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

class OrderEndpointRoutingTest {

    @Autowired
    private ApplicationContext applicationContext;

    @Test
    void acceptsDifferentPrefixWithSameQName() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        StringSource request = new StringSource("""
            <x:GetOrderStatusRequest
                xmlns:x="https://example.org/contracts/order/v1">
                <x:requestId>REQ-001</x:requestId>
                <x:orderId>ORD-100</x:orderId>
            </x:GetOrderStatusRequest>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(noFault())
              .andExpect(validPayload(
                  new ClassPathResource("xsd/orders-v1.xsd")
              ));
    }
}
```

This example assumes a Spring test context is initialized (e.g., via `@SpringBootTest` or test config) and endpoint/JAXB/`OrderQueryService` beans exist and return valid data. It illustrates prefix testing, **not a standalone test class**: do not copy it alone and assume the entire SOAP server is covered.

`noFault()` confirms processing returned no SOAP Fault; `validPayload(...)` validates the response payload against the XSD. In real tests, also assert specific `requestId`/`orderId` and `status` values so wrong business data cannot slip through a schema-valid response.

### Routing/XSD test matrix

| ID | Request Variation | Expectation |
|---|---|---|
| P01 | Prefix `ord` with `/v1` URI | Routes properly, valid response. |
| P02 | Rename `ord` to `x`, keep `/v1` URI | **Same QName**, still routes properly. |
| P03 | Switch to `/v1` default namespace on root/children | **Same QName**, still routes properly. |
| P04 | Rename SOAP prefix `soap` to `s`, keep SOAP 1.1 URI | SOAP version unchanged, payload routing unchanged. |
| N01 | Root URI `/v1` changed to `/v2` | Must not route as `v1` endpoint. |
| N02 | Root local name changed to `getOrderStatusRequest` | Must not route as old root. |
| N03 | Right root, child unprefixed with no default namespace | Mapping may match; **XSD must reject**. |
| N04 | `requestId`/`orderId` swapped in order | XSD rejects per `xs:sequence`. |
| N05 | Prefix `ord` undeclared | XML parser rejects before dispatch. |
| N06 | Payload inherits SOAP 1.1 default namespace | Wrong payload root QName, misses `@PayloadRoot`. |
| N07 | Trailing `/` added to URI | Different QName, no match. |
| N08 | Attribute `source` accidentally prefixed with `ord` | Root still valid; schema may reject namespaced attribute. |
| N09 | SOAP 1.2 URI sent to SOAP 1.1-only endpoint | Protocol/binding error; do not blame prefixes. |
| N10 | `xsi:type` references undeclared prefix | XML namespace/type resolution fails. |

Distinguish the **first failing layer**: N05 fails at the parser, N01 fails to find an endpoint, and N03 reaches endpoint mapping before being blocked by validator/JAXB. Accordingly, do not assert every case returns the exact same SOAP Fault unless your system policy defines one.

### Testing the SOAP client

For `WebServiceTemplate` clients, use `MockWebServiceServer` to stub the partner, assert the QName of the XML request JAXB emits, and unmarshal a response using a different prefix with the same URI. A well-written client must never depend on which prefix the partner's serializer picks.

Supplement with real HTTP/TLS tests to verify SOAP version, HTTP headers, `SOAPAction`, certificates, and published WSDL/XSD. Mock tests do not prove endpoint URIs or proxy/transport behavior.

## 12. When routing fails: SOAP Faults, HTTP, and logging

A request that fails to match `@PayloadRoot` can cause Spring-WS to report no endpoint found, or be handled by another configured mapping strategy. Exact response behavior depends on version, message factory, exception resolvers, interceptors, and HTTP container. Therefore **do not assume** every namespace error returns HTTP 500 or one fixed Fault code.

When a service standardizes error contracts, a SOAP 1.1 Fault might look like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Request payload is not supported</faultstring>
            <detail>
                <ord:RoutingFault>
                    <ord:code>UNSUPPORTED_PAYLOAD</ord:code>
                    <ord:message>Unsupported operation payload</ord:message>
                </ord:RoutingFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

This is an **illustrative custom-policy Fault**. The XSD in section 4 does not declare `RoutingFault`; to publish this error shape as a real contract, add the global element in XSD, declare `wsdl:fault`/bindings as needed, implement exception/Fault mapping, and test SOAP responses. `@PayloadRoot` and `@EnableWs` do not auto-generate `RoutingFault`.

### Log useful metadata instead of sensitive XML

For routing errors, useful structured logs typically include:

```text
correlationId=REQ-001
soapVersion=1.1
payloadNamespace=https://example.org/contracts/order/v2
payloadLocalName=GetOrderStatusRequest
mappingExpectedNamespace=https://example.org/contracts/order/v1
result=NO_MATCH
```

These fields are only an example, not Spring-WS default output. Validate and bound `correlationId` if supplied by clients. Never log full SOAP Headers containing `UsernameToken`, signatures, tokens, or sensitive customer data just to inspect a namespace URI.

SOAP Faults also have version-specific structures: SOAP 1.1 uses `faultcode`/`faultstring`/`detail`, whereas SOAP 1.2 uses `Code`/`Reason`/`Detail`. Do not blame business namespaces if the SOAP Envelope itself is the wrong version.

## 13. XML Signature and WS-Security: same QName does not guarantee same signature

For SOAP payload routing, two prefix spellings with matching URI and local name share the same QName. However, **that does not mean arbitrary prefix transformations are safe once a message is digitally signed**.

In WS-Security, XML signatures depend on canonicalization, namespace declarations, referenced elements, and signing policies. Altering prefixes, namespace scopes, whitespace, or element order can **change the canonicalized octets** and invalidate the signature, depending on the algorithm and signing setup.

Therefore:

- **Before signing**: serializers may pick different prefixes as long as QNames/contracts match; both sides agree on canonicalization and WS-Security policies.
- **After signing**: never rewrite prefixes or "pretty-print XML" in intermediaries without verifying signature impact.
- **When verifying**: use dedicated XML Signature/WS-Security libraries and policies; never roll custom signature checks by hashing raw XML.
- **When routing**: never treat "matching QName" as proof that the message was authenticated, within timestamp tolerance, or authorized.
- **Across gateways**: if a gateway transforms the SOAP Body or namespaces after the sender signed it, verify permitted verification/transformation/re-signing rules and trust boundaries.

Alongside this, configure XML parsers securely: restrict DTDs/external entities, bound size/depth, and never fetch client-supplied schemas blindly. TLS/certificates secure the transport layer; they do not fix wrong QNames inside the SOAP Body.

## 14. Versioning strategy when namespaces differ

In many enterprise SOAP contracts, `v1` and `v2` use distinct namespace URIs to represent interface changes.

Example:

```text
v1 root QName:
{https://example.org/contracts/order/v1}GetOrderStatusRequest

v2 root QName:
{https://example.org/contracts/order/v2}GetOrderStatusRequest
```

These two QNames differ despite having the same local name. This is intentional contract separation, not a prefix bug.

Design principles:

1. **Keep contracts cleanly separated**: XSD/WSDL/JAXB models for each version must use consistent URIs.
2. **Do not auto-map `v2` into `v1`** merely because the local name matches; required fields, types, or Faults may differ.
3. **Choose explicit endpoint mappings**: two `@PayloadRoot` methods with `/v1` and `/v2` URIs, or separate versioned apps/services.
4. **Guard legacy clients** with golden `v1` SOAP messages; never rename a prefix and mistake it for a version migration.
5. **Use controlled internal converters** if `v1` must map into a `v2` model; handle changed fields and validation explicitly.
6. **Publish complete WSDL/XSDs**: endpoint URLs can change while namespaces stay fixed, or namespaces can change while endpoint URLs stay fixed.
7. **Check Fault details** per version since declared fault QNames may also change.
8. **Enforce security policies** per version; never accept weaker SOAP Headers or signatures just to accommodate an older URI.

**Remember that the namespace URI is part of the contract**, whereas the prefix is a local serialization choice. Changing only the prefix **does not create a new version**; changing the URI can break client/server compatibility even when the XML looks nearly identical.

## 15. Diagnostic workflow when a partner reports "endpoint not found"

Work systematically from outside in:

```mermaid
flowchart TD
    A["SOAP request fails"] --> B{"Right HTTP endpoint / TLS / auth?"}
    B -- "No" --> C["Fix transport/security first"]
    B -- "Yes" --> D{"Valid SOAP Envelope, right version?"}
    D -- "No" --> E["Fix SOAP protocol / message factory"]
    D -- "Yes" --> F["Extract expanded QName of Body root"]
    F --> G{"QName matches @PayloadRoot / mapping?"}
    G -- "No" --> H["Compare URI + localName, inspect WSDL part"]
    G -- "Yes" --> I{"XSD/JAXB accepts child elements?"}
    I -- "No" --> J["Check elementFormDefault, scope, sequence, types"]
    I -- "Yes" --> K["Check service, interceptors, and response/Fault"]
```

In practice:

1. **Transport**: verify HTTP path, hostname, TLS/mTLS, and authentication. HTTP 401 or a handshake failure means the request never reached the SOAP dispatcher.
2. **SOAP protocol**: verify Envelope namespace, SOAP version, Content-Type, and message factory.
3. **Payload QName**: extract `namespaceURI` and `localName` of the first business element in the SOAP Body; if `{.../v2}GetOrderStatusRequest` arrives when the server expects `/v1`, you found the primary cause.
4. **WSDL**: trace `wsdl:operation` → `wsdl:input` → `wsdl:message` → `wsdl:part/@element` → global XSD element to confirm the exact QName the client must send.
5. **Child QNames**: a matching root is not enough; verify `elementFormDefault` and the namespaces of child elements.
6. **JAXB/OXM**: compare `@XmlRootElement`, `@XmlSchema`, `@XmlElementDecl`, and `Jaxb2Marshaller` against the published XSD.
7. **Interceptors**: check whether schema validation or WS-Security blocked the payload; avoid lumping every error into "no endpoint."
8. **Response**: once routed properly, assert output QNames/Fault details and HTTP behavior per binding.

Never tweak `xmlns` declarations by trial and error. Record the **actual expanded QName** and **expected QName**, then fix the exact mismatch.

## 16. Practice exercise: classify twelve messages

Suppose the server declares:

```java
@PayloadRoot(
    namespace = "urn:acme:shipment:v1",
    localPart = "TrackShipmentRequest"
)
```

The XSD also puts child `trackingId` in the same namespace via `elementFormDefault="qualified"`. Classify each payload into three buckets: **(A) routes properly with valid namespace structure**, **(B) root routes properly but child has namespace/naming issues**, **(C) root fails to match or XML parser rejects**.

**1. Prefix `s` with right URI:**

```xml
<s:TrackShipmentRequest xmlns:s="urn:acme:shipment:v1">
    <s:trackingId>T-100</s:trackingId>
</s:TrackShipmentRequest>
```

**2. Prefix `x` with right URI:**

```xml
<x:TrackShipmentRequest xmlns:x="urn:acme:shipment:v1">
    <x:trackingId>T-100</x:trackingId>
</x:TrackShipmentRequest>
```

**3. Default namespace with right URI:**

```xml
<TrackShipmentRequest xmlns="urn:acme:shipment:v1">
    <trackingId>T-100</trackingId>
</TrackShipmentRequest>
```

**4. Root has right URI, child unprefixed with no default namespace:**

```xml
<s:TrackShipmentRequest xmlns:s="urn:acme:shipment:v1">
    <trackingId>T-100</trackingId>
</s:TrackShipmentRequest>
```

**5. Different version URI:**

```xml
<s:TrackShipmentRequest xmlns:s="urn:acme:shipment:v2">
    <s:trackingId>T-100</s:trackingId>
</s:TrackShipmentRequest>
```

**6. Undeclared prefix:**

```xml
<s:TrackShipmentRequest>
    <s:trackingId>T-100</s:trackingId>
</s:TrackShipmentRequest>
```

**7. No namespace:**

```xml
<TrackShipmentRequest>
    <trackingId>T-100</trackingId>
</TrackShipmentRequest>
```

**8. Wrong casing on root:**

```xml
<s:trackShipmentRequest xmlns:s="urn:acme:shipment:v1">
    <s:trackingId>T-100</s:trackingId>
</s:trackShipmentRequest>
```

**9. Trailing `/` on namespace:**

```xml
<s:TrackShipmentRequest xmlns:s="urn:acme:shipment:v1/">
    <s:trackingId>T-100</s:trackingId>
</s:TrackShipmentRequest>
```

**10. Right root, child in a different namespace:**

```xml
<s:TrackShipmentRequest
    xmlns:s="urn:acme:shipment:v1"
    xmlns:x="urn:another">
    <x:trackingId>T-100</x:trackingId>
</s:TrackShipmentRequest>
```

**11. Right root, child using matching default namespace:**

```xml
<s:TrackShipmentRequest
    xmlns:s="urn:acme:shipment:v1"
    xmlns="urn:acme:shipment:v1">
    <trackingId>T-100</trackingId>
</s:TrackShipmentRequest>
```

**12. Right root, different child local name:**

```xml
<s:TrackShipmentRequest xmlns:s="urn:acme:shipment:v1">
    <s:TrackingId>T-100</s:TrackingId>
</s:TrackShipmentRequest>
```

### Answers and explanations

| Sample | Bucket | Reason |
|---|---|---|
| 1 | **A** | `s` points to right URI; root and child have right QNames. |
| 2 | **A** | Renaming prefix `s` → `x` does not change QName. |
| 3 | **A** | Default namespace applies correctly to root and child. |
| 4 | **B** | Root is right; child has no namespace. |
| 5 | **C** | URI `v2` differs from `v1`. |
| 6 | **C** | Prefix `s` is undeclared; namespace-aware XML parser rejects it. |
| 7 | **C** | Root has no namespace. |
| 8 | **C** | Local name is case-sensitive. |
| 9 | **C** | URI `v1/` differs from `v1`. |
| 10 | **B** | Child belongs to `urn:another`. |
| 11 | **A** | Root uses prefix `s`, child inherits the right default namespace. |
| 12 | **B** | Child local name `TrackingId` differs from `trackingId`. |

Classification A only confirms **right QNames and namespace structure in this exercise**. A real request must also satisfy data types, min/max constraints, sequence order, SOAP version, authentication/WS-Security, and business rules. Any additional XSD constraints must still be verified separately.

### Further testing

Use `MockWebServiceClient` with samples 1 and 2 to assert both route to the same handler. Use samples 4 and 10 to prove `@PayloadRoot` can match the root while XSD validation rejects the child. Use samples 5, 7, and 9 to verify the server **does not** treat differing URIs as the same operation.

Next, rename the SOAP Envelope prefix from `soap` to `env` while keeping the SOAP 1.1 namespace; payload routing should remain unchanged. Finally, change the Envelope **namespace URI** to SOAP 1.2 to observe a **protocol version** failure distinct from business namespace errors.

## 17. Summary

**A QName is not identified by its prefix.** In XML namespaces, an element's true identity is the pair **namespace URI + local name**. Thus `ord:GetOrderStatusRequest`, `x:GetOrderStatusRequest`, and `GetOrderStatusRequest` in the matching default namespace are completely QName-equivalent; meanwhile, the same prefix `ord` pointing to a different URI, or the same local name with **no namespace**, represents a different element.

In **contract-first** Spring Web Services, `@PayloadRoot` routes by payload QName, while XSD/JAXB must validate namespaces across child elements and attributes as well. The SOAP Envelope carries its own protocol namespace; WSDL connects operations to global XSD elements; and `SOAPAction`, WS-Security, TLS, and SOAP Faults belong to separate layers. Inspect every message's actual expanded QName, write namespace-aware tests, and keep XSD/WSDL contracts consistent to avoid hard-to-diagnose routing bugs across enterprise systems.
