# Naming Namespaces, Elements, and Operations for Stability

## 1. Why Are Names in a SOAP Contract an Architectural Decision?

In Spring Web Services (Spring-WS), a SOAP service is not identified solely by a Java method name. External systems read **WSDL/XSD**, send XML containing **namespaced names (QNames)**, and expect responses or SOAP Faults matching the contract structure. If you rename an element, change a namespace URI, or rename a WSDL operation, clients generated from the earlier contract may break even if server business logic did not change.

For example, a partner currently sends:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:types:v1">
    <ord:orderId>ORD-2026-1042</ord:orderId>
</ord:GetOrderRequest>
~~~

If the server unilaterally renames `GetOrderRequest` to `FindOrderRequest` or changes the namespace to `urn:example:orders:types:v2`, the two XMLs no longer share a QName. For a Spring-WS endpoint routing via `@PayloadRoot`, older requests may stop matching any endpoint. For a JAXB client, metadata generated from XSD may also reject the new payload.

Therefore, **names in a public contract are part of the integration interface** and must be designed, versioned, and compatibility-tested just like an API.

This lesson belongs to the **Contract Design** chapter of the **SPRING_WEB_SERVICES** module. The focus is **contract-first** SOAP design: choosing namespaces, naming elements/types/operations in XSD/WSDL, connecting them to JAXB and Spring-WS endpoints, and maintaining stability as enterprise systems evolve.

After this lesson, you will be able to:

- Distinguish prefixes, local names, QNames, `targetNamespace`, operation names, and `SOAPAction`.
- Name requests, responses, XSD types, WSDL `message`, `portType`, `binding`, and `service` consistently.
- Design namespaces with clear ownership, versioning rules, and independence from deployment addresses.
- Analyze which changes affect SOAP clients/JAXB, endpoint routing, or validation.
- Propose a contract change workflow with compatibility testing against existing partners.

## 2. Foundations: QNames Differ from Plain String Names

### 2.1. A QName Consists of a Namespace URI and a Local Name

A QName (qualified name) can be thought of as the pair:

~~~text
QName = {namespace URI}localName
~~~

For example:

~~~text
{urn:example:orders:types:v1}GetOrderRequest
{urn:example:payments:types:v1}GetOrderRequest
~~~

These two QNames are **different**, even though both share the local name `GetOrderRequest`.

In XML, a prefix is just a shorthand alias:

~~~xml
<a:GetOrderRequest xmlns:a="urn:example:orders:types:v1"/>
<b:GetOrderRequest xmlns:b="urn:example:orders:types:v1"/>
~~~

The two elements above have the **same QName** because prefixes `a` and `b` point to the same namespace URI. Changing a prefix does not change the contract; changing the namespace URI or local name does.

An example using a default namespace carries the exact same meaning:

~~~xml
<GetOrderRequest xmlns="urn:example:orders:types:v1"/>
~~~

Conversely, two namespace URIs differing only by a trailing `/`, casing, or final character are still treated as distinct:

~~~text
urn:example:orders:types:v1
urn:example:orders:types:v1/
URN:example:orders:types:v1
~~~

**Do not casually normalize, append slashes to, or alter the casing of namespace URIs.** XML processors match names by exact namespace name and local name, not by whether two URIs look semantically similar.

### 2.2. A Namespace URI Is Not an Endpoint URL

A namespace can be an HTTP-form URI:

~~~text
https://schemas.example.com/orders/v1
~~~

or a URN:

~~~text
urn:example:orders:types:v1
~~~

For XML namespaces, the URI acts as an **identifier**; XML parsers do not need to make network calls to that URI to resolve QNames. An organization may pick a stable HTTP URI it controls and, if desired, host documentation/schemas at that address. That is a governance convenience, **not a requirement that every namespace URI be downloadable over HTTP**.

Distinguish these three kinds of addresses:

| Concept | Example | Meaning |
|---|---|---|
| Namespace URI | `urn:example:orders:types:v1` | Identifies XML element/type names |
| WSDL publication location | `https://docs.example.test/wsdl/orders-v1.wsdl` | Where partners download the contract |
| SOAP endpoint address | `https://api.example.test/soap/orders` | URL where clients send HTTP requests |

An endpoint can move from one server to another **without changing the namespace**. Conversely, changing a namespace changes XML identity even if the SOAP endpoint URL remains untouched.

### 2.3. Default Namespaces Affect Elements, Not Unprefixed Attributes

Example:

~~~xml
<GetOrderRequest xmlns="urn:example:orders:types:v1" trackingId="T-123">
    <orderId>ORD-2026-1042</orderId>
</GetOrderRequest>
~~~

Here:

- `GetOrderRequest` belongs to `urn:example:orders:types:v1`.
- `orderId` also belongs to the default namespace.
- Attribute `trackingId` **has no namespace** because unprefixed attributes are not affected by the default namespace.

This matters whenever you change `elementFormDefault`, `attributeFormDefault`, or JAXB annotations. Java names may look unchanged while the emitted XML fails XSD validation.

## 3. Types of Names to Design in a SOAP Contract

A contract-first system involves multiple kinds of names serving distinct roles:

| Component | Example | Primary Role |
|---|---|---|
| XSD `targetNamespace` | `urn:example:orders:types:v1` | Namespace for global elements/types |
| Global request element | `GetOrderRequest` | Root element in the request SOAP Body |
| Global response element | `GetOrderResponse` | Root element in the response SOAP Body |
| XSD complex type | `GetOrderRequestType` | Reusable data structure definition |
| Local child element | `orderId` | XML field inside request/response |
| WSDL `operation` | `GetOrder` | Logical action of the service |
| WSDL `message` | `GetOrderInput`, `GetOrderOutput` | Declares message parts |
| WSDL `portType` | `OrderPortType` | Interface grouping operations |
| WSDL `binding` | `OrderSoap11Binding` | Transmission rules, SOAP style, and transport |
| WSDL `service` / `port` | `OrderService` / `OrderSoap11Port` | Service publication point and address |
| HTTP `SOAPAction` | `urn:example:orders:actions:GetOrder` | Action value for SOAP 1.1 over HTTP binding |
| Spring `@PayloadRoot` | namespace + `GetOrderRequest` | Selects endpoint by payload QName |

Key reminder: `GetOrder` (operation) and `GetOrderRequest` (root element) are **two distinct names**, even when designed with a clear relationship. Nor is HTTP `SOAPAction` automatically equal to the operation name, root element local name, or namespace URI.

In a stable architecture, teams should manage all of these names as **contract assets**, independent of Java package names, class names, method names, or internal API routes.

## 4. Designing Sustainable Namespaces

### 4.1. Assign Namespaces by Business Domain and Owner

Suppose an organization operates three business domains:

~~~text
urn:example:orders:types:v1
urn:example:billing:types:v1
urn:example:customers:types:v1
~~~

The domains are separated because they have separate ownership and change cycles. This reduces naming collisions for `id`, `status`, and `Customer` across teams.

Another approach uses a DNS domain controlled by the organization:

~~~text
https://schemas.example.com/orders/v1
https://schemas.example.com/billing/v1
~~~

Both approaches are valid. What matters is having an **agreed convention**, maintaining authority over the names, and never accidentally reusing an identifier for different meanings.

Avoid ad-hoc namespaces such as:

~~~text
http://localhost:8080/orders
http://dev-machine/orders
http://com.mycompany.impl.service
~~~

Development machine hostnames or Java package structures are volatile implementation details. Once embedded into public XML QNames, they become migration costs for every client.

### 4.2. Choose a Transparent Versioning Strategy

Two common options:

**A. Namespaces with a major version**

~~~text
urn:example:orders:types:v1
urn:example:orders:types:v2
~~~

This draws crisp boundaries between contract versions. For breaking changes, v2 uses distinct QNames, allowing server and clients to run v1 and v2 in parallel.

**B. Stable unversioned namespace**

~~~text
urn:example:orders:types
~~~

Some organizations keep a single namespace across releases and govern compatibility via backward-compatible change rules, documentation versions, or WSDL versions. That reduces QName proliferation, yet demands strict discipline: you cannot make structural changes that break older clients under the same identity.

No single strategy fits every system. For multi-partner SOAP integrations with strict XSD validation, **separating v1/v2 namespaces on breaking changes** is easy to control. Still, avoid bumping namespace versions for minor changes if it forces every client to switch QNames unnecessarily.

### 4.3. Data Type Namespaces vs. Service Namespaces

You can share one namespace across XSD and WSDL for simplicity. When multiple services share business types or have different owners, separate them cleanly:

~~~text
urn:example:orders:types:v1
urn:example:orders:service:v1
~~~

When separated, declare prefixes explicitly:

~~~xml
xmlns:ord="urn:example:orders:types:v1"
xmlns:tns="urn:example:orders:service:v1"
~~~

In this example:

- `ord:GetOrderRequest` is an element from the business XSD.
- `tns:OrderPortType` is a WSDL component of the service.

Splitting namespaces only pays off when genuinely needed, since it increases the number of namespaces clients, WSDLs, schema imports, and docs must track. If using a single namespace, ensure teams do not accidentally define colliding QNames.

### 4.4. Namespace Naming Rules Must Be Documented

A practical policy should specify:

- Who has authority to create and modify namespaces per domain.
- Standard URI structure, e.g., `urn:<organization>:<domain>:types:v<major>`.
- When a new versioned namespace is required.
- How namespaces are assigned for shared types and fault details.
- Deprecation rules, v1 endpoint support windows, and where released WSDLs/XSDs are stored.

Prevent teams from inventing new namespaces simply because a deployment, repository, or package name changed.

## 5. Naming XSD Elements and Types for Stable Meaning

### 5.1. Request/Response Are Business Messages, Not Java Methods

A readable convention for an order service:

| Function | Operation | Root Request Element | Root Response Element |
|---|---|---|---|
| Look up order | `GetOrder` | `GetOrderRequest` | `GetOrderResponse` |
| Submit new order | `SubmitOrder` | `SubmitOrderRequest` | `SubmitOrderResponse` |
| Cancel order | `CancelOrder` | `CancelOrderRequest` | `CancelOrderResponse` |
| List orders | `ListOrders` | `ListOrdersRequest` | `ListOrdersResponse` |

The verb + noun convention makes it easy to connect WSDL operations with payloads, though it is not a mandatory SOAP rule. Existing contracts may use other names; once published, **do not rename them merely for stylistic preference**.

Use consistent business vocabulary. For instance, if "order" across the system is `Order`, avoid mixing `Purchase`, `Transaction`, and `Order` interchangeably for the same concept without semantic distinction.

### 5.2. Use Global Elements for Public Messages

XSD example for order lookup:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:types:v1"
    targetNamespace="urn:example:orders:types:v1"
    elementFormDefault="qualified">

    <xs:element name="GetOrderRequest" type="ord:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse" type="ord:GetOrderResponseType"/>

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="status" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:schema>
~~~

Characteristics of this design:

1. `GetOrderRequest` and `GetOrderResponse` are **global elements**, suitable for WSDL references by QName.
2. `GetOrderRequestType` and `GetOrderResponseType` are **complex types** defining data shape. Type names do not have to match element names.
3. `elementFormDefault="qualified"` requires local elements such as `orderId` and `status` to belong to the schema's target namespace (unless overridden with `form`).
4. Clients know the exact root request QName: `{urn:example:orders:types:v1}GetOrderRequest`.

Contract-first design does not end at picking readable names. You must ensure every name represents a stable concept usable throughout the contract lifecycle.

### 5.3. Name Fields After Data Meaning, Not Database Columns

In a payload:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:types:v1">
    <ord:orderId>ORD-2026-1042</ord:orderId>
</ord:GetOrderRequest>
~~~

`orderId` is the business meaning. If the backend renames column `order_no` to `order_external_ref`, the XML element name can remain intact; the Java mapper handles the translation.

Pragmatic guidelines:

- Use `PascalCase` for global message elements, complex types, and operations if the team adopted that convention; use `camelCase` for child fields.
- Prefer descriptive names over abbreviations like `id1`, `a`, `data`, `param`.
- Apply `Request`, `Response`, `Type` suffixes consistently when they add clarity; do not use suffixes merely to mask a tangled model.
- Keep Java implementation class details (`OrderEntity`, `JpaOrder`, `GetOrderDtoImpl`) out of public contract names.
- Once released, preserve spelling, singular/plural forms, and casing of elements.
- Avoid temporary workflow names like `NewGetOrderRequest` or `GetOrderV2Fix`; if a breaking change is truly needed, handle it through deliberate versioning.

### 5.4. Element QNames and Type QNames Are Not the Same

In the XSD above, there are two distinct identifiers:

~~~text
Element: {urn:example:orders:types:v1}GetOrderRequest
Type:    {urn:example:orders:types:v1}GetOrderRequestType
~~~

An element can be assigned a reusable type; a type is not necessarily an element appearing directly in the SOAP Body. When writing document/literal WSDL, `wsdl:part` normally references the **global element** of the request/response. Thus, designing stable root elements is just as important as designing internal data types.

## 6. Naming Operations in WSDL and Wiring to XSD

WSDL 1.1 defines a logical operation in `wsdl:portType` and physical transmission in `wsdl:binding`. Minimal complete example for one SOAP 1.1 operation:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="urn:example:orders:service:v1"
    xmlns:ord="urn:example:orders:types:v1"
    targetNamespace="urn:example:orders:service:v1"
    name="OrderService">

    <wsdl:types>
        <xs:schema
            targetNamespace="urn:example:orders:types:v1"
            elementFormDefault="qualified">

            <xs:element name="GetOrderRequest">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="orderId" type="xs:string"/>
                    </xs:sequence>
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
    </wsdl:types>

    <wsdl:message name="GetOrderInput">
        <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
    </wsdl:message>

    <wsdl:message name="GetOrderOutput">
        <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
    </wsdl:message>

    <wsdl:portType name="OrderPortType">
        <wsdl:operation name="GetOrder">
            <wsdl:input message="tns:GetOrderInput"/>
            <wsdl:output message="tns:GetOrderOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="OrderSoap11Binding" type="tns:OrderPortType">
        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetOrder">
            <soap:operation
                soapAction="urn:example:orders:actions:GetOrder"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrderService">
        <wsdl:port name="OrderSoap11Port"
                   binding="tns:OrderSoap11Binding">
            <soap:address
                location="https://api.example.test/soap/orders"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
~~~

The example embeds schemas directly inside `wsdl:types` so it is self-contained. When a project stores XSDs in separate files, the WSDL typically uses `xs:import` with an appropriate `namespace` and `schemaLocation`; verify that import paths resolve cleanly in the contract distribution environment.

### 6.1. Relationships Among Names in the Example

~~~mermaid
flowchart TD
    A["WSDL service: OrderService"] --> B["WSDL port: OrderSoap11Port"]
    B --> C["Binding: OrderSoap11Binding"]
    C --> D["Port type: OrderPortType"]
    D --> E["Operation: GetOrder"]
    E --> F["Input message: GetOrderInput"]
    E --> G["Output message: GetOrderOutput"]
    F --> H["XSD element: ord:GetOrderRequest"]
    G --> I["XSD element: ord:GetOrderResponse"]
    C --> J["SOAPAction: urn:example:orders:actions:GetOrder"]
    B --> K["Endpoint URL: /soap/orders"]
~~~

Explanation:

- `wsdl:operation name="GetOrder"` names the operation in the WSDL interface.
- `wsdl:message` links inputs/outputs to global elements described in XSD.
- `soap:operation soapAction="..."` declares the SOAP 1.1 binding action; its value is a contract-chosen URI.
- `soap:address location="..."` is the request destination URL, which can differ between test and production environments.
- `wsdl:binding` describes SOAP transmission rules and may have a separate SOAP 1.2 variant if provider and clients support it.

**Do not equate these four values:** `GetOrder`, `GetOrderRequest`, `urn:example:orders:actions:GetOrder`, and `https://api.example.test/soap/orders`. They are related, yet belong to four different naming layers.

### 6.2. Must `SOAPAction` Match the Operation Name?

No. With the SOAP 1.1 HTTP binding, `SOAPAction` is the action string published in the WSDL/binding, not an XML rule requiring equality with the operation name or payload QName. Gateways or servers may route based on this action, so changing it can break clients even when the request element is unchanged.

Example:

~~~http
POST /soap/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:actions:GetOrder"
~~~

In SOAP 1.2 over HTTP, action metadata may appear in the `action` parameter of the `application/soap+xml` media type per the corresponding binding. Inspect SOAP 1.2 bindings separately; do not blindly carry over SOAP 1.1 `SOAPAction` header rules.

### 6.3. Name Operations After Business Capabilities

A good name answers "what does this action accomplish?" without leaking internal workflows. For example:

| Brittle / Unclear Name | Suggested Name for New Design | Reason |
|---|---|---|
| `ExecuteOrder2` | `SubmitOrder` | Verb reflects business action |
| `ProcessSomething` | `CancelOrder` | Identifies target entity and intent |
| `GetData` | `GetOrder` | Indicates which data is retrieved |
| `UpdateOrderDb` | `UpdateOrder` | Avoids coupling contract to database operations |
| `GetOrdersByStatusPageNew` | `ListOrders` with clear filters in XSD | Keeps operation stable as suitable filters are added |

These suggestions apply **when creating a new contract**. If partners already call `ExecuteOrder2` in production, renaming it to `SubmitOrder` purely for aesthetics is a breaking change requiring a migration plan.

## 7. Names in Spring-WS and JAXB: Code Can Change, Contracts Must Be Governed

### 7.1. Spring-WS Routes by Payload QName

Suppose the request in the SOAP Body is:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:types:v1">
    <ord:orderId>ORD-2026-1042</ord:orderId>
</ord:GetOrderRequest>
~~~

The endpoint can declare:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {

    private static final String CONTRACT_NS =
        "urn:example:orders:types:v1";

    private final OrderApplicationService service;

    public OrderEndpoint(OrderApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(
        namespace = CONTRACT_NS,
        localPart = "GetOrderRequest"
    )
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        return service.getOrder(request);
    }
}
~~~

This example assumes JAXB binding generated matching root request/response types and the application configures marshalling properly. **How classes are generated from XSD determines exact Java signatures.** For schemas where global elements reference named complex types, XJC may generate `JAXBElement<GetOrderRequestType>` via `ObjectFactory` rather than a root class named `GetOrderRequest` with `@XmlRootElement`. In that case, parameter and return types must match the generated binding.

Key takeaway: Spring-WS uses **namespace + localPart of the request payload** to choose the endpoint. Renaming the Java method from `getOrder` to `loadOrder` normally leaves the contract intact if QName, output, and published rules remain unchanged. However, changing `@PayloadRoot(localPart="GetOrderRequest")` to `localPart="FindOrderRequest"` breaks routing for existing clients.

### 7.2. JAXB Packages/Classes Are Not XML Namespaces

An XML namespace can map to a Java package through JAXB configuration. For example, `package-info.java`:

~~~java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:types:v1",
    elementFormDefault = jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package com.example.integration.orders.v1;
~~~

The package `com.example.integration.orders.v1` is a Java-side choice. The XML contract still uses `urn:example:orders:types:v1`. You can reorganize Java packages or service layers while keeping XML QNames identical if binding is configured correctly.

Example of a global element using `@XmlRootElement`:

~~~java
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
    name = "GetOrderRequest",
    namespace = "urn:example:orders:types:v1"
)
@XmlType(
    name = "GetOrderRequestType",
    propOrder = {"orderId"}
)
public class GetOrderRequest {

    private String orderId;

    // Matching JAXB getters/setters or access strategy.
}
~~~

This code only illustrates QName-related metadata; proper marshalling/unmarshalling also requires JAXB accessors, constructors, and field mappings. In real projects, prefer generating bindings from XSD and mapping them to separate domain models.

Library version note: modern Jakarta-based Spring-WS uses `jakarta.xml.bind.*`, whereas legacy projects may still use `javax.xml.bind.*`. Match dependencies to your framework version and never mix the two APIs.

### 7.3. Keep SOAP Names Stable Even as Java Domains Evolve

Suppose the domain migrates from `OrderEntity` to `PurchaseOrder`, or from a monolith to multiple microservices. A translation boundary preserves stability:

~~~text
SOAP request GetOrderRequest (stable QName)
                |
       Spring-WS @Endpoint
                |
     JAXB -> domain mapper
                |
          Application service
                |
       New domain model
                |
     domain -> JAXB mapper
                |
SOAP response GetOrderResponse (stable QName)
~~~

This architecture avoids forcing partners to regenerate clients during internal refactoring. However, if **business semantics** change so much that the old contract no longer accurately describes behavior, do not cling to old names while silently shifting meaning. Define a new contract version instead.

## 8. Which Name Changes Break Compatibility?

In SOAP, compatibility means more than "XML still parses." A change can break JAXB code, XSD validation, WSDL-generated clients, QName routing, or business semantics.

| Change | Compatibility Risk | Why? |
|---|---|---|
| Changing prefix `ord` to `o`, keeping URI | Usually QName-compatible | QNames do not depend on prefixes; exceptions occur in non-compliant handlers or representation-sensitive signatures/strings |
| Changing `targetNamespace` | **Breaks QName** | Global elements/types receive new identities |
| Renaming `GetOrderRequest` local name | **Breaks QName** | Endpoints and clients look for the old name |
| Renaming `orderId` to `id` | **Breaks XSD structure** | Old clients/servers expect the prior child element |
| Renaming `wsdl:operation` | Usually breaks WSDL-based clients | Stubs/APIs and operation metadata change |
| Changing SOAP 1.1 `SOAPAction` | Can break requests | Gateways/servers may dispatch or filter by action |
| Changing SOAP Envelope namespace/version | Breaks if client/server lack new version support | Protocol/binding change |
| Renaming `wsdl:service`, `port`, `binding` | Can break WSDL-generated clients | Names and bindings are contract identifiers tools may depend on |
| Changing `soap:address` URL | Affects connectivity/deployment | Clients pointing to old URLs cannot reach the server |
| Changing internal Java package or method names | Usually does not affect XML if binding holds | Internal names do not determine public QNames |
| Adding optional request field `minOccurs="0"` at end of `xs:sequence` | **Conditionally compatible** | Old clients sending old requests usually work on new servers; new clients sending new fields may be rejected by old servers |
| Adding a new response field | **Conditionally compatible** | Old clients with strict schema validators may reject responses with unknown elements |
| Changing field type, e.g., `xs:string` to `xs:integer` | Likely breaking | Valid values and generated binding/type checks change |
| Removing an enum value or altering its meaning | Likely breaking for both logic and validation | Existing clients may still send or expect the previous value |

Two key conclusions:

1. **Same namespace does not guarantee compatibility.** Changing structure or data meaning under the same QName can still break clients.
2. **Adding an optional element does not guarantee two-way compatibility.** You must evaluate old client → new server, new client → old server, and server → client response flows.

### 8.1. Case Study: Adding an Optional Field

XSD v1:

~~~xml
<xs:complexType name="GetOrderRequestType">
    <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
    </xs:sequence>
</xs:complexType>
~~~

XSD after adding a field:

~~~xml
<xs:complexType name="GetOrderRequestType">
    <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="includeHistory"
                    type="xs:boolean"
                    minOccurs="0"/>
    </xs:sequence>
</xs:complexType>
~~~

If the new server treats an omitted field as `false`, old requests may remain valid. However:

- New clients sending `includeHistory` to an old server may be rejected when the server validates against the old XSD.
- Old clients will remain unaware of the new field.
- If the default behavior alters results compared to before, even old requests can experience behavioral changes.
- Inserting into the wrong position in `xs:sequence` or reordering fields causes broader breakage.

Therefore, declare a change compatible only after **testing every real communication direction**, not merely because you see `minOccurs="0"`.

### 8.2. Renaming with Equivalent Meaning Is Still a Contract Change

Suppose a team wants to rename `GetOrderRequest` to `LookupOrderRequest` to standardize terminology. Already-generated SOAP clients may be sending:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:types:v1">
    <ord:orderId>ORD-2026-1042</ord:orderId>
</ord:GetOrderRequest>
~~~

If the new server only registers:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:types:v1",
    localPart = "LookupOrderRequest"
)
~~~

Old requests fail to match. A safer migration keeps supporting the old QName during a transition window, or publishes a new version and configures partner endpoints appropriately.

Never perform a "silent rename" merely because two names mean the same thing to humans.

## 9. A Version-Based Contract Evolution Strategy

Suppose OrderService v1 serves multiple partners. New requirements mandate adding a required `tenantId` to lookup requests and substantially changing the response. This is a breaking change because older clients omit the new required field.

A strategy:

~~~mermaid
flowchart TD
    A["Active Order v1 contract"] --> B{"Does the change break existing clients?"}
    B -- "Unclear" --> C["Run contract/interoperability tests"]
    C --> B
    B -- "No" --> D["Consider updating same namespace<br/>per compatibility policy"]
    B -- "Yes" --> E["Define v2 contract"]
    E --> F["v2 XSD namespace + explicit WSDL binding/port"]
    F --> G["Spring-WS endpoint/adapter supporting v2"]
    G --> H["Run v1 and v2 side-by-side during migration"]
    H --> I["Migrate partners and manage deprecation"]
~~~

Example identifiers:

~~~text
v1: {urn:example:orders:types:v1}GetOrderRequest
v2: {urn:example:orders:types:v2}GetOrderRequest
~~~

You can keep the local name `GetOrderRequest` because the business action is still "look up order"; the different namespace separates the contracts. If the action's semantics change sharply, pick an appropriate new operation name.

The service can publish two WSDLs or two bindings/ports and route to matching endpoints. In Spring-WS, each handler must match the exact QName for its version. Do not expect a v2-namespaced endpoint to automatically accept v1 payloads; any cross-version translation must be designed explicitly.

### 9.1. Do Java Class Names Need Version Suffixes?

There is no single mandatory rule, yet two XSD versions sharing the same local type names should be cleanly separated in Java bindings, typically via distinct packages:

~~~text
com.example.integration.orders.v1.GetOrderRequestType
com.example.integration.orders.v2.GetOrderRequestType
~~~

This avoids class collisions and supports controlled migration. The internal domain service can share a common business model as long as v1/v2 adapters map semantics accurately.

### 9.2. Things That Should Stay Immutable Within a Major Contract

Once a version is published, exercise strict caution with:

- Namespace URIs and QNames of global elements/types referenced by partners.
- WSDL operation names, inputs/outputs, and Fault messages.
- Schema constraints that could turn previously valid XML invalid.
- `SOAPAction`/action values that callers or infrastructure depend on.
- Conventions for optional/nil fields, enum values, currencies, timezones, and semantics.
- SOAP version and security requirements covering Headers/WS-Security.

Compatibility must be evaluated from the viewpoint of **clients running in production**, not solely from "does the server still build?"

## 10. Common Design Mistakes

### Mistake 1: Environment-Specific Namespaces

~~~text
DEV:  http://dev.example.test/orders
TEST: http://test.example.test/orders
PROD: http://api.example.test/orders
~~~

If every environment emits a different QName, clients face separate codegen builds or messy configuration. Use one stable business namespace per contract version and vary only the SOAP endpoint URL by environment.

### Mistake 2: Contract Names Tied to Java Refactoring

~~~text
OrderControllerImplV2
OrderJpaEntity
GetOrderHandlerNew
~~~

These belong to internal code and bring no benefit to public XSD/WSDL files. Partners should not suffer QName changes whenever classes or services are refactored.

### Mistake 3: Updating a Namespace Without Syncing XSD and WSDL

Suppose the XSD changes its target namespace to `urn:example:orders:types:v2`, while the WSDL still reads:

~~~xml
<wsdl:part name="parameters" element="ord:GetOrderRequest"/>
~~~

with `ord` bound to the v1 namespace. The WSDL now references the wrong element or produces an inconsistent contract. Update all QNames referenced in `wsdl:types`, `message`, `portType`, and `binding`, and verify matching XSD imports.

### Mistake 4: Assuming Operation Name Alone Controls Spring-WS Routing

WSDL declares operation `GetOrder`, while the Spring-WS endpoint uses:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:types:v1",
    localPart = "GetOrderRequest"
)
~~~

If you only rename the WSDL operation to `FindOrder`, `@PayloadRoot` at runtime may still accept the same XML QName, yet WSDL-generated clients change their method/API names and integration metadata falls out of sync. **Server routing** and **WSDL contract stability** are two separate checks.

### Mistake 5: Treating XML Prefixes as Part of the Version

~~~xml
<v1:GetOrderRequest xmlns:v1="urn:example:orders:types:v1"/>
<ord:GetOrderRequest xmlns:ord="urn:example:orders:types:v1"/>
~~~

These two elements share the same QName. If a system checks the literal string `<v1:GetOrderRequest>` instead of the QName, that logic depends on serialization formatting and easily breaks interoperability.

### Mistake 6: Reusing an Existing Name for a New Meaning

If `CancelOrder` originally meant canceling an unpaid order, and after refactoring it is also used to request refunds on completed orders, callers can misunderstand its impact. Even though the QName is unchanged, **semantics changed**. Evaluate whether a safe option can be added or whether a new operation/use case is warranted.

## 11. Testing and Governing Contract Names

Good naming only pays off when enforced during release pipelines. A contract-first test suite should cover the following.

### 11.1. Comparing XSD/WSDL Before and After Changes

Before releasing, extract this inventory:

~~~text
XSD targetNamespace
Global element QNames
Global type QNames
WSDL targetNamespace
WSDL operation names
Input/output message references
Binding names, SOAP version
SOAPAction/action values
Service/port names
Endpoint location (per environment)
~~~

Diff against the released version. **Treat every difference as a decision requiring justification**, especially for QNames, `SOAPAction`, and operation names.

### 11.2. Testing QName Equivalence Across Prefix Changes

Both requests below must be treated by the SOAP/XML stack as the exact same element per XSD:

~~~xml
<x:GetOrderRequest xmlns:x="urn:example:orders:types:v1">
    <x:orderId>ORD-2026-1042</x:orderId>
</x:GetOrderRequest>
~~~

~~~xml
<GetOrderRequest xmlns="urn:example:orders:types:v1">
    <orderId>ORD-2026-1042</orderId>
</GetOrderRequest>
~~~

This test catches code that accidentally compares literal prefix strings or evaluates XPath without a namespace context.

Conversely, requests in `urn:example:orders:types:v2` must follow v2 version policy. If an endpoint only publishes v1, never assume v2 requests will be accepted without explicit adapter configuration.

### 11.3. Locking Contracts with Golden Request/Response Samples

Store sample SOAP messages per version as test fixtures; SOAP 1.1 example:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:types:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2026-1042</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

Integration tests should verify:

- The root payload actually carries QName `{urn:example:orders:types:v1}GetOrderRequest`.
- SOAP version and `Content-Type` match the binding.
- Operation/action routes accurately per WSDL and configuration.
- Request/response conform to XSD, including child element order.
- SOAP Faults, business error details, and security policies remain consistent.
- Clients generated from the published WSDL can send requests and parse responses cleanly.

### 11.4. Interoperability Testing Instead of Java-to-Java Only

If both client and server update and share the same JAXB library simultaneously, a QName change bug can slip past because both sides "agreed" on the new name. Keep fixtures from the **released version** and run at least one client generated from the old WSDL or an independent SOAP tool.

If WS-Security is enabled, also test Header namespaces, XML signatures, signed element references, and certificate trust. Changing namespaces or element structure can alter signed data even if business logic did not change. Never manually edit XML after signing to "rename" a message.

## 12. Real-World Scenario: Merging Two Order Systems

An enterprise has an internal sales system A using `FindOrder` and partner B calling `GetOrder` over SOAP. The team decides to replace the database, unify domain models, and rename the backend service to `PurchaseService`.

The requirement is not to break integration with B.

**Appropriate design:**

1. Keep `urn:example:orders:types:v1` and QNames `GetOrderRequest`, `GetOrderResponse` if the contract semantics B uses have not changed.
2. Keep the published WSDL operation `GetOrder` and `SOAPAction` if the binding still requires them.
3. Swap the mapping layer from JAXB bindings to the new domain; internal Java classes, methods, and services are free to change.
4. Test with sample requests and B's existing WSDL client.
5. If new requirements demand structural changes, publish `urn:example:orders:types:v2` with a parallel v1/v2 support plan.

**Error-prone design:** renaming every SOAP symbol to match the refactored `PurchaseService` and telling partner B to "just regenerate their client" without a versioning agreement. That is a breaking contract change with real deployment impact, not a harmless refactor.

## 13. Design Practice

Requirement: "The partner service must look up shipment status by shipment ID; in the future it may add filtering by delivery channel."

Propose:

| Item | Suggested Design |
|---|---|
| Namespace | `urn:example:shipping:types:v1` |
| Operation | `GetShipmentStatus` |
| Request element | `GetShipmentStatusRequest` |
| Response element | `GetShipmentStatusResponse` |
| Request fields | `shipmentId` required; `channel` optional if supported from day one |
| Response fields | `shipmentId`, `status`, `updatedAt` with clearly specified types and timezone |
| WSDL portType | `ShippingPortType` |
| WSDL binding | `ShippingSoap11Binding` or a consistently chosen SOAP 1.2 binding |
| Mandatory tests | QName, schema validation, client generated from WSDL, shipment-not-found fault |

If how `channel` will behave is still unknown, do not put it into the contract as an arbitrary field just "for the future." Define its meaning and compatibility cleanly when it is actually added later. If future requirements force `shipmentId` to become a completely different composite ID, evaluate a breaking change and v2 strategy.

## 14. Pre-Release Checklist for WSDL/XSD

- [ ] Namespaces have clear ownership and do not depend on servers or source-code paths.
- [ ] XSD/WSDL `targetNamespace` and prefixes are declared consistently.
- [ ] Every global element/type has a clear name and collision-free QName.
- [ ] Root request/response elements use stable names tied to business use cases.
- [ ] `wsdl:operation`, `message`, `portType`, `binding`, `service`, and `port` follow uniform naming conventions.
- [ ] `wsdl:part` references the right XSD element; `SOAPAction`/action and binding match the SOAP version.
- [ ] Java/JAXB classes are generated or configured from the contract; internal class names never dictate public QNames.
- [ ] XSD/WSDL changes are diffed against released versions and classified for compatibility impact.
- [ ] Tests cover XML/QNames and independent clients, including legacy partner sample messages.
- [ ] Policies exist for v2 releases, parallel support, deprecation, and migration guidance when contract changes are unavoidable.

## 15. Key Takeaways

- **QName = namespace URI + local name**. Prefixes are merely aliases inside an XML document.
- **A namespace URI is not a SOAP endpoint URL**; never change namespaces just because environments or implementations change.
- **XSD elements/types, WSDL operations, `SOAPAction`, and Java methods** serve different purposes; never treat them as interchangeable.
- In Spring-WS, `@PayloadRoot` typically routes by the **QName of the payload element in the SOAP Body**; Java method names can change without affecting the contract if mappings and behavior stay intact.
- **Published names are compatibility commitments to partners.** Renaming namespaces, root elements, operation names, or data meanings must be evaluated like an API change.
- For breaking changes, use versioning and interoperability tests; for internal refactoring, keep XML contracts stable behind the JAXB/mapper boundary.

**Self-check question:** A team renames a Java package, renames method `getOrder()` to `lookupOrder()`, moves the endpoint URL to a new server, and changes the XSD namespace from `urn:example:orders:types:v1` to `urn:example:orders:types:v2`. Which changes require SOAP clients to adjust, and which can preserve the existing XML interface? Explain in terms of QNames, WSDL bindings, and connection addresses.
