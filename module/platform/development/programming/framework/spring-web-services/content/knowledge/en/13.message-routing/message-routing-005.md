# EndpointMapping Order and Handling Multiple Coexisting Mechanisms

## 1. The problem: one SOAP request can match multiple routing mechanisms

In a **contract-first** **Spring Web Services (Spring-WS)** SOAP service, a client sends a `GetOrderRequest` message to a SOAP URL. The application can identify the operation via:

- **The QName of the first element in the SOAP Body**, such as `{urn:example:orders:v1}GetOrderRequest`;
- **SOAPAction** from the SOAP/HTTP binding, such as `urn:example:orders:v1:GetOrder`;
- **WS-Addressing Action** in a SOAP Header, if the application actively uses WS-Addressing;
- or a custom `EndpointMapping` mechanism based on system-defined criteria.

A single request can simultaneously carry a payload QName, a `SOAPAction`, and a WS-Addressing Action. Crucially, **Spring-WS does not combine all of these conditions into a logical AND by default**. `MessageDispatcher` consults `EndpointMapping` beans in order; the first mapping that finds a matching endpoint usually determines the execution target.

For example, suppose a system has two endpoints:

```text
OrderQueryEndpoint:
  @PayloadRoot({urn:example:orders:v1}GetOrderRequest)

LegacyOrderEndpoint:
  @SoapAction("urn:example:orders:v1:GetOrder")
```

The client sends a `GetOrderRequest` payload along with `SOAPAction` `urn:example:orders:v1:GetOrder`. **Which endpoint is selected?** The answer cannot be deduced from those two annotations alone: you must inspect the registered mappings, their priority order, and what each mapping matches.

In the `SPRING_WEB_SERVICES` module, this is a critical link connecting XSD/WSDL, JAXB, `@Endpoint`, interceptors, SOAP Faults, and SOAP clients. When a system serves multiple partners or is migrating from legacy integration to contract-first, a subtle mistake in mapping order can route requests to the wrong business logic even when the XML is valid.

### Learning objectives

After this lesson, you will be able to:

1. Explain the role of `EndpointMapping` and how `MessageDispatcher` selects an endpoint.
2. Distinguish mappings based on payload QName, `SOAPAction`, and WS-Addressing Action.
3. Understand `Ordered`/`setOrder`, what "first matching mapping" means, and the limits of fallback.
4. Analyze conflicts between multiple `EndpointMapping` beans or multiple methods claiming the same key.
5. Design clear routing rules when multiple mechanisms coexist without accidentally bypassing security/contract conditions.
6. Test valid requests, conflicting action/payload requests, and unmatched endpoint cases.

## 2. Where does EndpointMapping sit in the Spring-WS pipeline?

```mermaid
flowchart TD
    C["SOAP client"] --> H["HTTP(S) / transport adapter"]
    H --> S["MessageDispatcherServlet"]
    S --> F["WebServiceMessageFactory + MessageContext"]
    F --> D["MessageDispatcher"]
    D --> M1{"First EndpointMapping"}
    M1 -->|"Returns EndpointInvocationChain"| I["EndpointInterceptor(s)"]
    M1 -->|"No match"| M2{"Next EndpointMapping"}
    M2 -->|"Returns EndpointInvocationChain"| I
    M2 -->|"No match"| N["No endpoint found"]
    I --> A["EndpointAdapter / JAXB"]
    A --> E["@Endpoint method"]
    E --> R["SOAP response or SOAP Fault"]
    R --> S
    S --> C
```

This is a simplified logical flow diagram. Distinguish carefully:

| Component | Responsibility | Not Responsible For by Default |
| --- | --- | --- |
| `MessageDispatcherServlet` | Receives HTTP requests per servlet mapping and forwards to Spring-WS | Does not choose Java methods by `@PayloadRoot` |
| `WebServiceMessageFactory` | Creates/parses SOAP messages and Envelopes matching the version | Does not decide the business operation |
| `MessageDispatcher` | Finds a matching mapping, coordinates interceptors/adapters and errors | Does not infer operations from WSDL per request |
| `EndpointMapping` | Inspects the request and finds an endpoint or returns "no match" | Does not execute business logic |
| `EndpointInvocationChain` | Pairs the resolved endpoint with applicable interceptors | Does not guarantee the caller is authorized |
| `EndpointInterceptor` | Checks/intervenes before and after invocation | Does not act as a fallback `EndpointMapping` |
| `EndpointAdapter` | Determines how to invoke the endpoint, resolving arguments and return values | Does not search another mapping when JAXB fails |
| `@Endpoint` | Executes business handling per contract | Does not route transport URLs |

`EndpointMapping` runs **after transport intake and request parsing**, and **before invoking the endpoint adapter and business method**. A malformed XML error at the message factory may never reach any mapping. A TLS or HTTP filter failure can happen even before Spring-WS sees the message.

### 2.1. EndpointInvocationChain is the output of a mapping

When an `EndpointMapping` finds a target, it returns the endpoint to the dispatcher, typically wrapped in an `EndpointInvocationChain` carrying the interceptors configured for that mapping. The dispatcher uses this chain to proceed with processing.

This has two consequences:

- **EndpointMapping order affects both the endpoint and its interceptor chain**, if different mappings carry different interceptor sets.
- **No endpoint found** is completely different from **an endpoint was found and then rejected by an interceptor**.

Never assume the dispatcher will try the next `EndpointMapping` after an `EndpointAdapter` throws an exception or an interceptor returns `false`. That is no longer a "no match" mapping outcome, but an execution/error path of the already-selected endpoint.

## 3. Three routing signals to distinguish

### 3.1. Payload root QName

In SOAP 1.1:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

The payload root element has the expanded name (*expanded QName*):

```text
{urn:example:orders:v1}GetOrderRequest
```

A matching endpoint:

```java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
```

Spring-WS provides `PayloadRootAnnotationMethodEndpointMapping` to scan methods annotated with `@PayloadRoot` and compare payload root QNames.

XML prefixes are **not** part of QName identity. Both payloads below share the same root QName:

```xml
<GetOrderRequest xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-100</ord:orderId>
</ord:GetOrderRequest>
```

However, a root `<GetOrderRequest>` **without a namespace** is `{}GetOrderRequest` and **does not** match the namespace mapping above, even though the local name is identical.

### 3.2. SOAPAction

A SOAP 1.1 HTTP request can carry:

```http
POST /ws HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
```

`SOAPAction` here is an **HTTP header**, not an XML element inside `soap:Header`. In Spring-WS, `@SoapAction` and `SoapActionAnnotationMethodEndpointMapping` can use this action to select an endpoint when registered and configured:

```java
@SoapAction("urn:example:orders:v1:GetOrder")
```

`SOAPAction` is SOAP binding metadata. **Never arbitrarily guess `SOAPAction` from the Java method name or payload QName.** Partners must read `soap:operation/@soapAction` from the published WSDL.

In SOAP 1.1, the header may carry a specific action URI, an empty string, or be omitted depending on binding/stack. Do not assume an empty action is identical to an omitted action; specific parsers/mappings may enforce distinct rules.

In SOAP 1.2 over HTTP, the action can be expressed as the `action` parameter on media type `application/soap+xml`. Never apply SOAP 1.1 HTTP `SOAPAction` parsing rules directly to SOAP 1.2 without checking the binding and message factory.

### 3.3. WS-Addressing Action

A SOAP message using WS-Addressing can include the header:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:Action>urn:example:orders:v1:GetOrder</wsa:Action>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

`wsa:Action` is a **SOAP Header element**, not the HTTP `SOAPAction`. It belongs to WS-Addressing and only acts as a routing signal when both sides agree, WS-Addressing support is configured, and the corresponding mapping is active.

All three signals may share the same string `urn:example:orders:v1:GetOrder`, yet they **do not become a single unified field** merely because their values match.

| Signal | Where Is It? | Identifier | Spring-WS Mechanism Available |
| --- | --- | --- | --- |
| Payload root | Business child element of `soap:Body` | QName namespace + local name | `PayloadRootAnnotationMethodEndpointMapping` |
| SOAPAction (SOAP 1.1) | HTTP header | Action URI/string from SOAP binding | `SoapActionAnnotationMethodEndpointMapping` |
| SOAP 1.2 action | Content-Type parameter / binding | Action per SOAP 1.2 binding | Action mapping if stack supports it |
| WS-Addressing Action | `soap:Header/wsa:Action` | Action URI in WS-Addressing | WS-Addressing mapping when explicitly configured |

**Note:** "Multiple ways to select an endpoint exist" does not mean "all ways are enabled by default in every application." Verify the actual `EndpointMapping` beans in the Spring context and your Spring-WS version.

## 4. MessageDispatcher selects EndpointMappings in order

### 4.1. The "first mapping returning an endpoint" model

Imagine the dispatcher holds an ordered list of mappings:

```text
EndpointMappings (ordered)
  [0] PayloadRootMapping
  [1] SoapActionMapping
  [2] CustomLegacyMapping
```

For each request, the dispatcher tries them sequentially:

```text
for mapping in mappings_in_order:
    chain = mapping.find_endpoint(request)
    if chain != null:
        use(chain.endpoint, chain.interceptors)
        stop_searching_mappings()
        invoke_via_endpoint_adapter()
        return_response_or_fault()

no_mapping_matched -> dispatch error / no endpoint
```

This is **pseudocode describing selection behavior**, not Spring-WS Java source code.

| Mapping | Result for Request | Action |
| --- | --- | --- |
| Priority 0 mapping | No endpoint found | Dispatcher tries the next mapping |
| Priority 1 mapping | Endpoint found | Dispatcher stops searching and selects that endpoint |
| Priority 2 mapping | Could also find an endpoint | Never consulted during this dispatch |

The condition to move to the next mapping is that **the current mapping returned no endpoint**. If the current mapping returns an endpoint and invoking it fails, there is no default "fallback" to search a second mapping.

### 4.2. `Ordered`/`setOrder`: smaller numbers have higher priority

Spring-WS mappings build on Spring's `Ordered` precedence model; for implementations exposing `setOrder(...)`:

```java
payloadMapping.setOrder(0);
soapActionMapping.setOrder(10);
```

**Smaller** numbers are typically evaluated **earlier**. Negative values have higher priority than zero; `Ordered.HIGHEST_PRECEDENCE` and `Ordered.LOWEST_PRECEDENCE` are the standard boundary constants when needed.

**There is no fixed universal rule that "0 = PayloadRoot" or "1 = SOAPAction."** Those are purely illustrative application-configured numbers. Actual defaults depend on implementation, Spring-WS version, and active beans; inspect runtime state or your version's API/config.

### 4.3. Tied order is not a routing policy

If two different `EndpointMapping` types share the same priority order and both match a request, the outcome can depend on bean discovery/registration order and sorting internals. **Never treat accidental tie-breaking as a stable contract.**

When two mappings can overlap:

1. Decide which mapping is permitted to take precedence.
2. Set explicit order values in a controlled configuration spot.
3. Ensure the lower-priority mapping genuinely serves only as a **fallback when the higher mapping finds no endpoint**.
4. Write tests for requests matching both mappings, not just requests matching one.

### 4.4. Distinguishing EndpointMapping order, interceptors, and servlet mappings

| Order Type | Who Controls It? | Purpose |
| --- | --- | --- |
| Servlet mapping priority | Servlet container | Decides whether HTTP request goes to `MessageDispatcherServlet` or another servlet |
| EndpointMapping order | Spring-WS dispatcher/mapping beans | Decides the **first mechanism** that finds a SOAP endpoint |
| Interceptor chain order | Mapping/WS interceptor config | Controls sequence of validation, security, and logging around the endpoint |
| Method adapter/argument resolver | Configured endpoint adapter | Controls how the selected method is invoked |
| HTTP filter order | Servlet filter/Spring Security config | Intercepts/transforms requests before the servlet |

Changing `setOrder` on an `EndpointMapping` **does not** give Spring-WS priority over Spring MVC `DispatcherServlet`, does not reorder Spring Security filters, and does not force XSD validation to run before WS-Security if the interceptor chain is ordered differently.

## 5. Conflict scenario: payload and action both match, only one endpoint runs

Suppose the application has:

```text
PayloadRootMapping:
  {urn:example:orders:v1}GetOrderRequest -> OrderQueryEndpoint

SoapActionMapping:
  urn:example:orders:v1:GetOrder -> LegacyOrderEndpoint
```

Request:

```http
POST /ws HTTP/1.1
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-100</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

### 5.1. If PayloadRootMapping has higher priority

`PayloadRootMapping` finds `OrderQueryEndpoint` and the dispatcher stops searching. `SoapActionMapping` is not consulted to "veto" or switch to `LegacyOrderEndpoint`.

### 5.2. If SoapActionMapping has higher priority

`SoapActionMapping` finds `LegacyOrderEndpoint` and the dispatcher stops searching. This can cause errors or misprocessing if the legacy endpoint actually expects a different payload and does not validate that constraint.

### 5.3. If the action is wrong while the payload is right

Suppose the HTTP `SOAPAction` is `urn:example:orders:v1:CancelOrder` while the Body still holds `GetOrderRequest`.

- If payload mapping runs first and matches, `GetOrder` **can still** be selected.
- If action mapping runs first and has a `CancelOrder` endpoint, that endpoint **can** be selected instead of `GetOrder`.
- If the server requires **action and payload to be strictly consistent**, putting both `@PayloadRoot` and `@SoapAction` on the method **does not automatically create an AND**. You must enforce that policy explicitly.

This is not merely cosmetic. When operations have different permissions or side effects, ambiguous routing creates dangerous behavior. Never rely solely on a client-sent `SOAPAction` string to bypass payload authorization and validation.

### 5.4. Essential decision table when multiple signals coexist

Suppose contract policy requires:

```text
GetOrderRequest     <-> SOAPAction GetOrder
CancelOrderRequest  <-> SOAPAction CancelOrder
```

| Payload Root | SOAPAction | Contract Consistent? | Recommended Policy |
| --- | --- | --- | --- |
| `GetOrderRequest` | `GetOrder` | Yes | Allow routing and process after authentication |
| `CancelOrderRequest` | `CancelOrder` | Yes | Allow routing and process after authentication |
| `GetOrderRequest` | `CancelOrder` | **No** | Reject request or return a controlled Fault |
| `CancelOrderRequest` | `GetOrder` | **No** | Reject request or return a controlled Fault |
| `GetOrderRequest` | Missing/empty | Depends on WSDL/binding | Accept or reject **per published contract**, never guess |
| Unknown QName | `GetOrder` | No | Never use action to assume the body is valid |

**Warning:** this table is an **illustrative design policy**, not default Spring-WS behavior. Your runtime must implement and test it if your organization requires enforcing these rules.

## 6. Contract-first XSD for two coexisting operations

To illustrate with concrete data, we publish `GetOrder` and `CancelOrder`, each with a global element pair. Assume `src/main/resources/xsd/orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{3,10}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="CREATED"/>
            <xs:enumeration value="SHIPPED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
            <xs:element name="status" type="tns:OrderStatusType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="CancelOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
            <xs:element name="reason" type="xs:string" minOccurs="0"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="CancelOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
            <xs:element name="status" type="tns:OrderStatusType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="tns:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="tns:GetOrderResponseType"/>
    <xs:element name="CancelOrderRequest"
                type="tns:CancelOrderRequestType"/>
    <xs:element name="CancelOrderResponse"
                type="tns:CancelOrderResponseType"/>
</xs:schema>
```

With `elementFormDefault="qualified"`, child elements `orderId`, `status`, and `reason` also reside in namespace `urn:example:orders:v1`. XML can use a default namespace or prefixes; prefix names do not affect QName matching.

### 6.1. Four global elements

| Role | Wire QName | XSD Type |
| --- | --- | --- |
| `GetOrder` input | `{urn:example:orders:v1}GetOrderRequest` | `GetOrderRequestType` |
| `GetOrder` output | `{urn:example:orders:v1}GetOrderResponse` | `GetOrderResponseType` |
| `CancelOrder` input | `{urn:example:orders:v1}CancelOrderRequest` | `CancelOrderRequestType` |
| `CancelOrder` output | `{urn:example:orders:v1}CancelOrderResponse` | `CancelOrderResponseType` |

**Type is not element name.** `@PayloadRoot(localPart="GetOrderRequest")` matches `GetOrderRequest`, not `GetOrderRequestType`. This is a frequent cause of "no endpoint found" when a client marshals a Java class without a proper `JAXBElement` or `@XmlRootElement`.

### 6.2. WSDL further defines operations and actions

The following WSDL 1.1 excerpt shows the key messages and bindings relevant to routing. It is **not a complete WSDL**, omitting `definitions`, `types`, `service`, and surrounding namespace declarations:

```xml
<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="tns:GetOrderRequest"/>
</wsdl:message>
<wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="tns:GetOrderResponse"/>
</wsdl:message>
<wsdl:message name="CancelOrderInput">
    <wsdl:part name="parameters" element="tns:CancelOrderRequest"/>
</wsdl:message>
<wsdl:message name="CancelOrderOutput">
    <wsdl:part name="parameters" element="tns:CancelOrderResponse"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
    </wsdl:operation>
    <wsdl:operation name="CancelOrder">
        <wsdl:input message="tns:CancelOrderInput"/>
        <wsdl:output message="tns:CancelOrderOutput"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation
            soapAction="urn:example:orders:v1:GetOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
    <wsdl:operation name="CancelOrder">
        <soap:operation
            soapAction="urn:example:orders:v1:CancelOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

This snippet assumes `xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"`, `xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"`, and `xmlns:tns="urn:example:orders:v1"` are declared on `wsdl:definitions`.

In a static WSDL, both actions are written explicitly as above. If using `DefaultWsdl11Definition` to generate WSDL from XSD, **inspect the actual published actions**. Never assume auto-generated WSDL always produces these exact two `soapAction` strings.

## 7. Annotation-based routing: `@PayloadRoot` and `@SoapAction` can appear on the same method

Java example using Jakarta JAXB bindings generated from XSD; generated classes and the business service are assumed to exist:

```java
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderService orders;
    private final ObjectFactory factory = new ObjectFactory();

    public OrdersEndpoint(OrderService orders) {
        this.orders = orders;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @SoapAction("urn:example:orders:v1:GetOrder")
    @ResponsePayload
    public JAXBElement<GetOrderResponseType> getOrder(
            @RequestPayload JAXBElement<GetOrderRequestType> root) {

        GetOrderResponseType value =
            orders.find(root.getValue().getOrderId());
        return factory.createGetOrderResponse(value);
    }

    @PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
    @SoapAction("urn:example:orders:v1:CancelOrder")
    @ResponsePayload
    public JAXBElement<CancelOrderResponseType> cancelOrder(
            @RequestPayload JAXBElement<CancelOrderRequestType> root) {

        CancelOrderResponseType value =
            orders.cancel(
                root.getValue().getOrderId(),
                root.getValue().getReason()
            );
        return factory.createCancelOrderResponse(value);
    }
}
```

The code above illustrates a Spring-WS server when:

- `OrderService` is a project-defined business component; `find`/`cancel` return the corresponding JAXB types.
- XJC generates `GetOrderRequestType`, `CancelOrderRequestType`, and `ObjectFactory` with the factory methods shown.
- The endpoint adapter/JAXB runtime is configured to support `JAXBElement`; depending on the generator, `@XmlRootElement` classes could also be used directly.
- The `SOAPAction` values are published in the service's actual WSDL.

**Important point:** two annotations on one method create **two paths to find the same method**, not an automatic rule meaning "invoke only when both QName and action match." If payload mapping takes precedence, a request with `GetOrderRequest` payload and `CancelOrder` action can still route to `getOrder` unless an explicit check blocks it.

### 7.1. Should you put both annotations?

It can be helpful when two partner groups use different routing styles and both must reach **one** operation. However:

- If both annotations route to the **same method**, the risk of routing to a **different method** drops, yet the risk of action/payload inconsistency remains.
- If they route to **two different methods**, mapping order becomes a critical business decision.
- If the contract mandates both action and payload together, enforce an explicit **validation/invariant**; never treat dual annotations as a security AND.

### 7.2. Avoid putting duplicate keys on different methods

Bad ownership example:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
public Object getOrderV1(/* ... */) { return null; }

@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
public Object getOrderV2(/* ... */) { return null; }
```

Both register the same `{urn:example:orders:v1}GetOrderRequest` key in the **same mapping type**. This is an ambiguous/duplicate registration; depending on implementation and startup behavior, the app may warn/fail on config or fail to dispatch deterministically. Never rely on method declaration order in a Java file to pick V1/V2.

Solutions:

1. Give each payload root QName one clear endpoint owner **within a mapping**.
2. If you need independent versions, design a new namespace or global element QName in the contract, or separate endpoints cleanly in the architecture.
3. If dispatch depends on conditions beyond QName, use one entry endpoint and perform controlled validation/business dispatch inside rather than competing annotations.

## 8. Configuring EndpointMapping order without creating duplicate mappings

### 8.1. `setOrder` API example

If the application **explicitly owns the lifecycle of its EndpointMappings**, order can define precedence:

```java
import org.springframework.ws.server.endpoint.mapping.PayloadRootAnnotationMethodEndpointMapping;
import org.springframework.ws.soap.server.endpoint.mapping.SoapActionAnnotationMethodEndpointMapping;

PayloadRootAnnotationMethodEndpointMapping payloadMapping =
    new PayloadRootAnnotationMethodEndpointMapping();
payloadMapping.setOrder(0);

SoapActionAnnotationMethodEndpointMapping actionMapping =
    new SoapActionAnnotationMethodEndpointMapping();
actionMapping.setOrder(10);
```

This is an **API illustration**, not a complete Java class. It does not register beans, endpoint adapters, interceptors, or the servlet.

**Important warning:** `@EnableWs` and Spring-WS supporting configurations may **already register** annotation-based `EndpointMapping` beans. Enabling auto-configuration while simultaneously instantiating extra mapping beans of the same type without control can produce duplicate mappings and unpredictable behavior. Never copy the snippet above into two new `@Bean` methods in an app with default mappings without establishing ownership first.

### 8.2. Safe steps when changing priority

1. List all `EndpointMapping` beans **actually present in the Spring application context**. Record bean name, implementation class, order, and configuration source.
2. Identify which mappings come from `@EnableWs`/Spring-WS config and which are manually created by the application.
3. Keep **one** configuration as owner of each mapping; to adjust priority, customize the active bean via extension points supported by your framework version, or use an intentional custom configuration.
4. Do not assume `@Order` on an **endpoint method** sets priority between `PayloadRootAnnotationMethodEndpointMapping` and `SoapActionAnnotationMethodEndpointMapping`. Those are two different levels.
5. Test requests matching both mappings, requests matching only one, and requests matching none.
6. Document the routing decision and run compatibility tests when upgrading Spring-WS/Spring Boot.

### 8.3. Should SOAPAction be placed before payload?

**Only when that is a deliberate policy.** Prioritizing action mapping can support legacy clients that dispatch by `SOAPAction`; however, if action disagrees with XML Body, it can select the wrong endpoint.

Conversely, prioritizing payload QName suits contract-first document/literal because global element QNames directly anchor the WSDL. Still, **prioritizing payload does not automatically validate `SOAPAction`**. Never view it as guaranteed safety if the system also requires consistent actions or WS-Addressing.

### 8.4. Why not rely on default order?

An application's mapping set can shift when:

- Adding a module or custom bean;
- Enabling WS-Addressing support;
- Upgrading Spring-WS or changing annotation configuration;
- Changing child application contexts or servlet structure;
- Adding a mapping for a legacy partner.

Therefore, priority decisions should be documented in the architecture and protected by tests rather than relying on "it seemed to work locally."

## 9. When "payload AND action" is required, enforce it as a separate invariant

Suppose a service specifies:

```text
GetOrderRequest    + GetOrder SOAPAction
CancelOrderRequest + CancelOrder SOAPAction
```

Do not assume putting `@PayloadRoot` and `@SoapAction` on the same method suffices. A sound approach:

1. Pick one **primary routing** mechanism based on the contract (e.g., payload QName).
2. Define the **expected action** for each QName from the reviewed WSDL/config table.
3. At the right processing point (an interceptor or dedicated validation logic), compare the actual action against the expected action.
4. On mismatch, halt business processing and return a **controlled SOAP Fault** per service policy.
5. Still authenticate the caller and authorize the operation at the security/business layers—never use `SOAPAction` as authorization proof.

### 9.1. An invariant table makes testing clear

```text
QName -> expected SOAPAction

{urn:example:orders:v1}GetOrderRequest
    -> urn:example:orders:v1:GetOrder

{urn:example:orders:v1}CancelOrderRequest
    -> urn:example:orders:v1:CancelOrder
```

When a request carries `GetOrderRequest` QName with `CancelOrder` action, policy can return a client/sender Fault due to metadata mismatch. Neither execute `CancelOrder` nor proceed with `GetOrder` while the client might believe the order was cancelled.

### 9.2. Interceptors have scope limits

An `EndpointInterceptor` attached to a mapping only runs **after that mapping has found an endpoint** and only within that chain's scope. If you want to verify action/payload for **every** SOAP request—including unmapped requests—identify an earlier or global execution point and define how unmapped requests are handled.

Never assume an interceptor attached only to `PayloadRootMapping` protects requests that `SoapActionMapping` might match first. With multiple mappings, **audit interceptor chain coverage across all of them**.

### 9.3. Example action check inside an interceptor

This is a **structural skeleton** showing how to read the action. The `expectedActionForEndpoint` lookup table and Fault construction must be implemented per contract; this short snippet does not attempt to be a full security mechanism:

```java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapMessage;

public class ActionConsistencyInterceptor
        implements EndpointInterceptor {

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {

        WebServiceMessage message = context.getRequest();
        if (!(message instanceof SoapMessage soapMessage)) {
            throw new IllegalStateException(
                "Expected SOAP message"
            );
        }

        String actualAction = soapMessage.getSoapAction();
        // TODO: verify actualAction and payload root QName
        // against the approved contract table.
        // On mismatch: create a SOAP Fault per policy,
        // or throw an exception handled by a resolver.
        // Do not just return false assuming a Fault is auto-created.
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Object endpoint,
            Exception ex) {
        // Clean up request-scoped resources if any.
    }
}
```

This snippet **does not yet perform the check** (marked TODO), is not registered into the interceptor chain, and requires a Java version supporting `instanceof` pattern matching. In a real implementation:

- Use Spring-WS/version-appropriate APIs to extract the payload root QName rather than unsafe manual XML parsing.
- Normalize `SOAPAction` extraction per **SOAP version and binding**; avoid ad-hoc HTTP quote stripping in application code.
- Return proper SOAP Faults (without logging sensitive data) and verify via integration tests.
- If `wsa:Action` is also mandatory, enforce a separate invariant and matching rule per the WS-Addressing profile.

**An unregistered interceptor—or one attached only behind a lower-priority mapping—cannot protect all paths into an operation.**

## 10. Real fallback: when is the second mapping tried?

Two commonly confused situations:

### 10.1. Mapping finds no endpoint

```text
Request payload = {urn:example:legacy:v1}LegacyRequest

PayloadRootMapping.findEndpoint -> null
SoapActionMapping.findEndpoint  -> LegacyEndpoint
=> Dispatcher can select LegacyEndpoint
```

This is **fallback during mapping lookup**: the first mapping returns nothing, so the next mapping is tried.

### 10.2. Mapping finds an endpoint, then invocation fails

```text
PayloadRootMapping.findEndpoint -> OrdersEndpoint
EndpointInterceptor            -> XSD validation fails
or EndpointAdapter             -> JAXB unmarshalling fails
or OrdersEndpoint              -> throws exception
=> Enters error/Fault handling, DOES NOT fall back to SoapActionMapping
```

If you want retries, failover to another service, or routing to another version on business errors, that is a **separate application/transport rule** that must carefully account for idempotency and side effects; it is not an automatic feature of `EndpointMapping` order.

### 10.3. "No match" vs. "mapping throws an exception"

A mapping **returning null** lets the dispatcher continue searching. A mapping **throwing an exception** while inspecting invalid data may jump directly to error handling instead of trying the next mapping. Distinguish these two behaviors in logs and tests.

### 10.4. No mapping matches

If every mapping returns no endpoint:

- The dispatcher has no target to invoke.
- Depending on Spring-WS config, exception resolvers, SOAP version, and HTTP transport, the client may see a SOAP Fault or another server error.
- There is **no** automatic fallback to a REST controller or Spring MVC JSON error handler.

Therefore, define a clear policy for unknown QNames/actions and test actual HTTP/SOAP responses.

## 11. Log diagnostics: "never reached mapping" vs. "mapping picked wrong endpoint"

A SOAP request can fail at:

```text
HTTP/TLS/proxy
  -> MessageDispatcherServlet
  -> SOAP message factory
  -> MessageDispatcher
       -> First EndpointMapping
       -> Second EndpointMapping (if first does not match)
       -> EndpointInvocationChain
  -> EndpointInterceptor
  -> EndpointAdapter / JAXB
  -> @Endpoint
  -> SOAP response or Fault
```

### 11.1. Symptom matrix

| Symptom | Priority Layer to Check | What to Measure / Record |
| --- | --- | --- |
| Client cannot open HTTPS connection | Network/TLS/certificates | DNS, truststore, hostname, mTLS |
| HTTP 404 with HTML body | Proxy/servlet mapping | Public URL, context path, `/ws/*` mapping |
| HTTP 415 | Media type/SOAP version | `text/xml` vs. `application/soap+xml`, Envelope namespace |
| XML parse error before endpoint | `WebServiceMessageFactory` | XML syntax, DTD/security, prefix/namespace |
| No endpoint for root QName | `PayloadRootAnnotationMethodEndpointMapping` or full chain | Actual QName, bean registration, mapping order |
| Right payload, enters legacy method | Another mapping has higher priority | `SOAPAction`, WS-Addressing, bean orders |
| Method selected but never executes | Interceptors/adapter | Validation, WS-Security, JAXB exception |
| JAXB reports unexpected element | JAXB/root binding | `JAXBElement`/`@XmlRootElement`, XSD namespace |
| Method runs but client gets Fault | Endpoint/exception resolver/response interceptor | Exception, fault code/detail, response serialization |
| No SOAP interceptor logs at all | Request blocked before mapping | Filter chain, HTTP auth, TLS, XML parse |
| GET WSDL succeeds, POST fails | WSDL publishing does not verify dispatch | `soap:address`, action, payload QName, servlet |

### 11.2. Observability fields worth logging

In test environments, log at least:

```text
correlationId=req-100
httpPath=/ws
soapVersion=1.1
payloadQName={urn:example:orders:v1}GetOrderRequest
soapAction=urn:example:orders:v1:GetOrder
wsAddressingAction=<absent>
matchedMapping=PayloadRootAnnotationMethodEndpointMapping
matchedEndpoint=OrdersEndpoint.getOrder
result=SOAP_RESPONSE
elapsedMs=52
```

This is an **illustrative log format**; Spring-WS does not emit all of these fields automatically. Teams must configure logging/metrics/tracing intentionally and record only safe fields. Never log passwords, bearer tokens, `wsse:Security`, signatures, or SOAP payloads containing personal data.

When reading logs, distinguish:

- **Missing `payloadQName`:** request failed to parse, or instrumentation sits at the wrong layer.
- **QName present, no `matchedMapping`:** endpoint discovery/mapping issue.
- **Mapping/endpoint present, no business log:** likely blocked in an interceptor or adapter.
- **Business log present, client still sees error:** check response serialization, Faults, gateway, and SOAP client unmarshalling.

### 11.3. Inspect the actual runtime mapping beans

When multiple configuration modules exist, inspect the **`EndpointMapping` beans that actually exist**, rather than reading only one `@Configuration` class:

```java
import java.util.Map;
import org.springframework.context.ApplicationContext;
import org.springframework.core.Ordered;
import org.springframework.ws.server.EndpointMapping;

public class EndpointMappingInspector {

    private final ApplicationContext context;

    public EndpointMappingInspector(ApplicationContext context) {
        this.context = context;
    }

    public void printMappings() {
        Map<String, EndpointMapping> mappings =
            context.getBeansOfType(EndpointMapping.class);

        mappings.forEach((name, mapping) -> {
            String order = (mapping instanceof Ordered ordered)
                ? Integer.toString(ordered.getOrder())
                : "<not-Ordered>";

            System.out.printf(
                "name=%s type=%s order=%s%n",
                name,
                mapping.getClass().getName(),
                order
            );
        });
    }
}
```

This is an **example diagnostic utility**, not something that runs automatically at startup. Use it under controlled conditions in tests or startup diagnostics; never expose internal bean details through a public API.

Important notes:

- `getBeansOfType` is used to **enumerate** beans; map iteration order does not determine dispatcher order.
- To know which mapping wins when two match, combine **order inspection + integration tests**.
- If the system uses multiple application contexts (root/child), inspect the context actually used by `MessageDispatcherServlet`/`MessageDispatcher`; checking only the root context can miss beans.
- With Spring AOP proxies or wrappers, `mapping.getClass()` may not be the underlying implementation class. Unwrap the target type via the appropriate API if needed.

### 11.4. Do not rely on REST controller logs to debug SOAP

`MessageDispatcherServlet` (Spring-WS) is separate from `DispatcherServlet` (Spring MVC). A `@RestController` with `@PostMapping("/ws")` will not automatically receive requests routed by the servlet container to Spring-WS. Likewise, Spring MVC `@ControllerAdvice` handlers do not automatically handle all SOAP Faults from `@Endpoint`.

If SOAP requests never appear in Spring-WS mapping logs, verify servlet URL ownership before adjusting `EndpointMapping` order. Changing mapping order inside Spring-WS **cannot fix an HTTP path routed to the wrong servlet**.

## 12. Testing routing with real SOAP requests

### 12.1. Use one SOAP URL and vary signals independently

In this example, assume the app runs locally at:

```text
POST http://localhost:8080/ws
```

with endpoints and bindings from section 6 deployed. Before testing, verify whether the app currently prioritizes `PayloadRootMapping` or `SoapActionMapping`.

Create `get-order.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Send a request with consistent action:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order.xml
```

Send the same payload with another operation's action:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:CancelOrder"' \
  --data-binary @get-order.xml
```

**Define expected behavior per policy before looking at the response.** If the system requires action and payload to identify the same operation, the second case must be rejected **before order cancellation runs**. If the service routes solely by QName and ignores action, document that difference from WSDL/binding so partners aren't misled.

Never use production data or real order IDs when sending deliberately conflicting requests. Side-effecting operations like `CancelOrder` must be tested against sandbox/mock data with assertions verifying no unintended state mutations occur.

### 12.2. Sending a request without SOAPAction

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  --data-binary @get-order.xml
```

The outcome depends on WSDL/binding, SOAP version, and server policy. A payload-based mapping can still find the endpoint; a `SOAPAction`-only mapping may lack a matching key.

Distinguish all four cases:

- Omitting the `SOAPAction` header;
- Sending `SOAPAction: ""`;
- Sending a specific non-matching action;
- SOAP 1.2 with action in `Content-Type`.

These can behave differently and all warrant tests when supporting diverse clients.

### 12.3. Wrong QName with valid SOAPAction

Save `unknown-order.xml`:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:UnknownRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:UnknownRequest>
    </soap:Body>
</soap:Envelope>
```

Send:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @unknown-order.xml
```

If `SoapActionMapping` has a `GetOrder` endpoint, it may select the method, after which JAXB/validation can reject `UnknownRequest`. If the system enforces strict dual-signal checks, it should reject before side effects occur.

Never assert a universal fixed HTTP status or SOAP Fault code across all servers. Exact behavior depends on mappers, interceptors, adapters, validators, and fault resolvers; tests must verify your actual configuration.

### 12.4. Comparing HTTP responses vs. SOAP Faults

On dispatch failure, the response can be:

- A version-matching SOAP Fault with code/reason/detail;
- A non-SOAP HTTP error (e.g., from proxy or servlet);
- A transport failure leaving no complete response.

In particular, `HTTP 500` alone does not prove a SOAP Fault was returned. Inspect `Content-Type` and body; SOAP 1.1 typically carries `soap:Fault` inside `soap:Body`.

## 13. Testing internal mappings with Spring-WS test support

`MockWebServiceClient` is useful for testing SOAP dispatch at the Spring-WS layer without opening a real HTTP socket. Suppose `GetOrderRequest` routes by QName to `OrdersEndpoint` and `OrderService` returns fixed data:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

@SpringBootTest
class PayloadRoutingTest {

    @Autowired
    ApplicationContext context;

    @Test
    void routeGetOrderByPayloadQName() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(context);

        StringSource request = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        StringSource expected = new StringSource("""
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
```

**Prerequisites:** requires `spring-ws-test`, compatible JUnit/Jakarta JAXB stack, endpoint bean, mapping/adapter, and stubbed `OrderService` test data. Text blocks require a Java version supporting them. If security interceptors or action mappings require an action, supply SOAP headers/action in the request creator.

**Test scope:** this test verifies message-level mapping and XML responses, yet is **insufficient** to prove `MessageDispatcherServlet`, servlet mappings, HTTPS, or reverse proxies are configured properly. Add end-to-end HTTP tests as well.

### 13.1. Conflict tests must observe which method ran

When two mappings can return two different endpoints, asserting only the response XML may be insufficient if both endpoints happen to return similar output.

Add service/handler-level assertions:

```text
Given:
  payload QName = GetOrderRequest
  SOAPAction = CancelOrder

Expect:
  invariant check rejects request
  OrderService.cancel(...) is NOT called
  response is a Fault per policy
```

In test code, mock the service and assert **zero invocations** of side-effecting operations. This catches misrouting risks that carry business impact.

### 13.2. Testing order changes

If the application declares:

```text
PayloadRootMapping order = 0
SoapActionMapping order = 10
```

verify:

1. Do the active runtime mapping beans actually hold those `order` values?
2. Does a request with only a valid payload route properly?
3. Is an action-only request accepted or blocked per contract?
4. Is a request matching both on the same endpoint processed once?
5. Is a request matching two different endpoints handled per policy without **accidentally hitting the wrong one**?
6. When the first mapping returns null, does fallback actually engage?
7. When an interceptor/adapter/endpoint fails, does it **never** fall back to subsequent mappings or endpoints?

For partner integrations, keep a **contract/routing regression suite** whenever editing annotations, orders, interceptor registrations, WSDLs, or upgrading frameworks.

## 14. Version and contract compatibility when switching routing mechanisms

### 14.1. Migrating from SOAPAction to payload QName

A legacy service may route primarily by `SOAPAction`, while new contract-first design prefers global element QNames. Abruptly flipping priority order can change behavior for legacy clients:

| Client Type | Before Switch | After Prioritizing Payload QName |
| --- | --- | --- |
| WSDL-compliant client, consistent action and payload | Works | Should keep working |
| Right action, wrong payload | Routed by action, failed later | Payload mapping may miss or hit fallback |
| No action, right payload | May fail to route | Can route if policy permits |
| Action from a different operation | Could hit wrong method | May route by payload; still needs invariant check |
| Legacy namespace payload | Depends on action mapping | New QName mapping typically won't match if namespace changed |

For legacy clients violating the WSDL that the server previously tolerated, changing order can be a breaking behavioral change. Decide explicitly **whether to preserve that behavior** rather than calling every change an "internal refactor."

### 14.2. Versioning by namespace

Example:

```text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v2}GetOrderRequest
```

These are two distinct QNames despite sharing a local name. To support both in parallel:

- Define clear schemas/WSDLs for each version.
- Register separate endpoint methods per version QName, or use a controlled translation adapter.
- Review actions per version so a generic action doesn't accidentally steer both v1 and v2 to a legacy endpoint.
- Apply consistent validation and authorization across every supported routing path.

**Never** create multiple methods with the same `@PayloadRoot` QName hoping Spring-WS will auto-pick the newest version.

### 14.3. Publishing WSDL does not configure mappings automatically

WSDL `wsdl:operation` and `soap:operation/@soapAction` describe the contract for clients. Spring-WS runtime selects endpoints using registered `EndpointMapping` beans.

Therefore:

- Adding an operation in WSDL **does not** add an `@Endpoint` method.
- Changing WSDL `SOAPAction` while forgetting `@SoapAction` and clients breaks routing compatibility.
- Changing a global element QName in XSD while forgetting `@PayloadRoot` causes "no endpoint found."
- Having right Java annotations with an incorrect published WSDL causes clients to generate code and send wrong messages.

When changing routing mechanisms, always compare the **WSDL/XSD partners actually fetch** against the **active runtime mappings**, not just source code.

### 14.4. WS-Addressing requires its own consistency policy

If the system uses WS-Addressing:

- `wsa:Action` is a **SOAP Header** signal, not an automatic mirror of HTTP `SOAPAction`.
- Profiles/bindings govern the relationship between actions across layers; apply the exact profile rules.
- WS-Addressing also brings `To`, `ReplyTo`, `MessageID`, or correlation headers; payload mappings do not validate these automatically.
- Securing SOAP Header signatures, replay protection, and sender authentication must be designed explicitly.

When multiple mappings exist and WS-Addressing mapping is enabled, include it in your ordering, invariant, and test policies rather than checking only payload and `SOAPAction`.

## 15. Security and error handling with multiple EndpointMappings

### 15.1. Mapping is not authentication or authorization

`EndpointMapping` answers **"which method will handle this message?"**, not **"is this caller allowed to perform that action?"**

A request can:

1. Carry a `SOAPAction` matching the target operation;
2. Carry a payload with a valid QName;
3. Yet the caller still **lacks permission** to cancel orders or view another customer's data.

Authorization must be enforced using authenticated caller identity and the business operation/resource—never client-supplied `SOAPAction` or QNames.

| Defense Layer | Question Addressed | Example |
| --- | --- | --- |
| TLS/mTLS | Is the transport connection/sender authenticated? | Valid client certificate |
| HTTP auth/filters | Does the request pass HTTP entrypoint policy? | Tokens, auth headers, CSRF per model |
| WS-Security interceptor | Are SOAP Headers/tokens/signatures valid? | `wsse:Security`, XML Signature |
| Action/payload invariant | Do protocol signals agree on one operation? | `GetOrderRequest` not paired with `CancelOrder` action |
| XSD validation | Does XML match contract structure? | `orderId` matches pattern |
| Business authorization | Can caller act on this specific order? | Only owner/staff permitted to cancel |

Incorrect mapping order can apply these layers **inconsistently**, especially if mappings carry different interceptor chains.

### 15.2. An interceptor on only one mapping creates a "side-door gap"

Suppose:

```text
PayloadRootMapping (order=0):
  - PayloadValidatingInterceptor
  - Wss4jSecurityInterceptor

SoapActionMapping (order=10):
  - LegacyLoggingInterceptor
```

If the payload misses the first mapping while `SOAPAction` matches the second, the request reaches the legacy endpoint through a chain **lacking the validation/security of the first chain**. This is an architectural flaw to prevent proactively.

The fix is not merely "change order so security runs first." Ensure **every entry path to an operation enforces mandatory invariants and security**, either via shared/global interceptor registration or by removing unnecessary fallback mappings.

### 15.3. XML Signatures cannot be replaced by routing metadata

WS-Security signatures protect whichever SOAP parts are configured for signing. That does not guarantee every HTTP header or every WS-Addressing field was signed. If operation selection relies on unverified fields outside the signed scope, evaluate spoofing/mismatch risks.

For instance, if the SOAP Body is signed while HTTP `SOAPAction` could be altered in transit, prioritizing action dispatch without verifying body and permissions can subvert signed intent. Conversely, routing by Body while ignoring a mandatory WS-Addressing Action can violate an integration profile.

Let dedicated WS-Security libraries validate signatures/canonicalization, certificate chains, and signed regions. **Never parse or modify XML signatures with string manipulation**, and never infer security validity from `@PayloadRoot` matching.

### 15.4. SOAP Fault on action/payload inconsistency

When the contract requires synchronized action and payload, the server should fail deliberately without running side-effecting endpoints.

Illustrative SOAP 1.1 Fault example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="urn:example:orders:fault:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>SOAPAction does not match payload</faultstring>
            <detail>
                <err:ContractError>
                    <err:code>ACTION_PAYLOAD_MISMATCH</err:code>
                </err:ContractError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

This is a **message sample**, not a Fault automatically generated by Spring-WS. Publishing and returning `ContractError` requires an XSD/WSDL fault detail contract and an appropriate resolver/interceptor. SOAP 1.1 Faults normally return HTTP `500` per SOAP/HTTP binding, though infrastructure, SOAP version, and error config may differ: verify empirically rather than assuming.

### 15.5. Clients must still handle transport errors

On the client side, `WebServiceTemplate` may:

- Fail to connect due to timeout or TLS;
- Receive an HTTP error from a reverse proxy with no SOAP Envelope;
- Receive a server-generated SOAP Fault;
- Receive a normal SOAP response that JAXB cannot unmarshal due to a wrong QName or enum.

Reordering server mappings **does not fix** client transport or JAXB errors. Classify errors by layer before retrying. For side-effecting operations like `CancelOrder`, a timeout does not prove the server didn't cancel the order; use idempotency/transaction correlation and status lookup.

## 16. Common design mistakes and fixes

| Design / Symptom | Why It Is Dangerous or Wrong | Remedy |
| --- | --- | --- |
| Multiple mappings share same order and match request | Winner can depend on runtime bean registration order | Set explicit precedence and test overlapping cases |
| Two methods share one `@PayloadRoot` QName | One key claimed by multiple methods | Separate QNames/versions or assign one deliberate owner |
| Adding `@PayloadRoot` and `@SoapAction` expecting both must match | Two mappings act as two independent lookup paths | Enforce action/payload invariant separately |
| Action mapping takes precedence while action mismatches Body | Can route into the wrong operation | Enforce consistency validation and authorization |
| Priority mapping lacks security interceptor while fallback has it | Priority path can bypass security checks | Ensure protection across every routing path |
| Fallback mapping lacks XSD validation | Invalid client payloads reach adapter/service | Apply consistent validation per contract |
| Reordering mappings hoping to fix JAXB errors | Adapter runs only after endpoint selection | Fix root binding, `JAXBElement`, and XSD |
| Putting `@Order` on endpoint method to change mapping precedence | Does not order `EndpointMapping` beans | Configure the mapping beans themselves |
| Adding custom mapping beans under `@EnableWs` without checking defaults | Can duplicate mappings of the same type | Establish ownership and inspect runtime mappings |
| Switching to WS-Addressing without checking `wsa:Action` | Cross-layer actions can diverge | Verify profile, policy, and regression tests |
| Changing `SOAPAction` in WSDL without updating annotations/clients | Contract and runtime drift apart | Diff WSDL/Java and test against public URL |
| Changing global element namespace v1→v2 while keeping v1 `@PayloadRoot` | QName stops matching | Version contract and update mappings |
| Treating HTTP 200 on GET WSDL as proof routing works | WSDL publishing is separate from SOAP POST | Test real SOAP requests and endpoint execution |
| Mistaking HTTP 500 HTML for a SOAP Fault | Error may originate at proxy/server | Inspect Content-Type, SOAP Envelope, and logs |
| Logging full SOAP Headers to debug action | Can expose WS-Security tokens and sensitive data | Log only safe metadata with masking |

### 16.1. Right questions to ask when "a request runs the wrong endpoint"

1. Which **Spring-WS servlet** did the request enter, via which URL/context path?
2. Are the SOAP version and Envelope namespace right?
3. What is the actual payload root QName?
4. What string did Spring-WS parse `SOAPAction` into?
5. Is a WS-Addressing Action present?
6. Which `EndpointMapping` beans are active, and what are their orders?
7. Which mapping found an endpoint first?
8. What interceptor chain does that mapping have—does it include validation/security?
9. Is the selected method compatible with JAXB and the contract?
10. Are there assertions ensuring no side-effecting method is invoked mistakenly?

Answering these in order separates **routing** bugs from **adapter**, **validation**, **security**, **business**, or **transport** failures.

## 17. Practice exercises with answers

### Exercise 1. Mapping order

Suppose the Spring-WS dispatcher has:

```text
PayloadRootMapping: order=0
SoapActionMapping:  order=20
```

A request carries `GetOrderRequest` payload and `GetOrder` `SOAPAction`. Both mappings find endpoints, pointing to two different methods.

**Question:** Which method is selected?

**Answer:** Assuming those mappings and orders are active, `PayloadRootMapping` runs first, finds its endpoint, and stops selection; `SoapActionMapping` is not used to override the method. Note this is **selection behavior**, not proof the request is contract-compliant; an action/payload consistency policy is still needed.

### Exercise 2. Reversing the order

Change to:

```text
PayloadRootMapping: order=20
SoapActionMapping:  order=0
```

Same request as Exercise 1.

**Answer:** The action mapping is tried first and selects its method. This demonstrates that changing `order` is a **business-behavior change**, not a harmless performance tweak.

### Exercise 3. One method with two annotations

```java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
@SoapAction("urn:example:orders:v1:GetOrder")
public Object getOrder(/* ... */) { return null; }
```

**Question:** If a client sends action `CancelOrder` with Body `GetOrderRequest`, is it rejected by default because both annotations didn't match?

**Answer:** No. The two annotations can be evaluated independently by **two different `EndpointMapping` beans**. If payload mapping runs first and matches, the method can still be selected. To reject mismatches, implement and test an action/payload invariant.

### Exercise 4. Valid fallback

`PayloadRootMapping` finds no endpoint and returns "no match." `SoapActionMapping` finds a legacy endpoint.

**Question:** Can the dispatcher use the second mapping?

**Answer:** Yes—this is true fallback **during endpoint lookup**. Still, the legacy endpoint must validate the payload and enforce proper authorization/security; finding a mapping does not guarantee valid XML.

### Exercise 5. No fallback after a JAXB exception

`PayloadRootMapping` selects `OrdersEndpoint`, then `EndpointAdapter` fails to unmarshal `GetOrderRequest` because JAXB does not recognize the root.

**Question:** Does the dispatcher try `SoapActionMapping` to "rescue" the request?

**Answer:** No. Endpoint lookup already succeeded. The error goes to invocation exception/Fault handling rather than falling back to another mapping. Fix the JAXB root mapping (`ObjectFactory`/`JAXBElement`) or XSD/adapter config.

### Exercise 6. Two methods with duplicate QNames

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
public Object getV1(/*...*/) { return null; }

@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
public Object getV2(/*...*/) { return null; }
```

**Question:** Can we rely on method order in the Java file to select v2?

**Answer:** No. Both methods compete for the same mapping key, causing ambiguity/conflict. Use one owner or distinct QNames/versions. Java method order is not a SOAP versioning mechanism.

### Exercise 7. Missing payload namespace

Client sends:

```xml
<GetOrderRequest>
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

Endpoint expects `{urn:example:orders:v1}GetOrderRequest`.

**Answer:** The payload root lacks a namespace (`{}GetOrderRequest`), so the `v1` `@PayloadRoot` mapping does not match. Produce an XML root with the right QName, typically via JAXB-generated root bindings.

### Exercise 8. HTTP SOAPAction vs. WS-Addressing Action

Client sends HTTP `SOAPAction: "urn:example:orders:v1:GetOrder"` while SOAP Header contains:

```xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:CancelOrder
</wsa:Action>
```

**Question:** Does the framework automatically treat these two values as one unified signal?

**Answer:** Never assume that. They belong to **two different locations/protocols**. When using WS-Addressing, define the profile's action policy/relationship, configure the matching mapping, and test mismatches to prevent misrouting.

### Exercise 9. Interceptors and fallback paths

The payload mapping has validation/security interceptors, while the legacy action mapping lacks them. Payload does not match, yet action matches the legacy endpoint.

**Question:** Why is this dangerous?

**Answer:** Requests can enter the legacy mapping through an interceptor chain missing required protections. Ensure every entry path into an operation applies mandatory checks or remove uncontrolled fallbacks. Reordering mappings alone does not fix security coverage.

### Exercise 10. SOAP Fault or HTTP error?

Case A: HTTP `500` returns a SOAP 1.1 Envelope with `Fault`. Case B: HTTP `500` returns HTML "Gateway error."

**Answer:** A is a SOAP Fault; B is an HTTP/proxy/server error with no SOAP message. Check `Content-Type`, body, logs, and correlation ID before blaming `EndpointMapping`.

### Exercise 11. Framework upgrade alters routing behavior

After upgrading Spring-WS, all endpoints are still present, yet a set of legacy requests routes to a different method.

**Question:** What should you check?

**Answer:** Runtime `EndpointMapping` beans, `order` values and registration sources, overlap across payload/action/WS-Addressing, annotation scanning changes, interceptor chains, and published WSDL/XSD. Re-run regression tests for multi-mapping requests and business side effects, not just happy paths.

### Exercise 12. Client changes action while body stays unchanged

A client sends `GetOrderRequest` with `CancelOrder` `SOAPAction`. The server has a side-effecting cancellation operation.

**Question:** What test assertion must protect against this?

**Answer:** Beyond asserting the Fault from the invariant mismatch, the test must verify **`OrderService.cancel(...)` was never called** and the order state did not change. This catches misrouting with business side effects.

## 18. EndpointMapping design checklist when multiple mechanisms coexist

| Item | Verification Requirement |
| --- | --- |
| Contract | WSDL/XSD clearly specifies input/output QNames, `SOAPAction`, and SOAP version |
| Endpoint ownership | Every QName/action key has a clear owner with no unintended duplicates |
| Mapping beans | Know exactly which mappings are registered and in which context |
| Order | Intentional priority values, avoiding ties when mappings overlap |
| Fallback | Fallback occurs only when a mapping fails to match, never after invocation failure |
| Action/payload | Decide whether consistency is mandatory and where it is enforced |
| WS-Addressing | If used, define the role of `wsa:Action` and related headers |
| Interceptors | Validation, WS-Security, and logging cover every routing path |
| Authorization | Every endpoint enforces identity/resource permissions, never trusting client-sent actions |
| JAXB/adapter | Root elements, `JAXBElement`/`@XmlRootElement`, and XSD match contract |
| SOAP Fault | Clear error policy, no leaked stack traces/tokens, Fault matches SOAP version |
| Observability | Correlation IDs and safe metadata for selected mapping/endpoint |
| Regression | Test consistent, inconsistent, missing action, unknown QName, duplicate mapping |
| Compatibility | Diff WSDL/XSD, test legacy clients, and verify behavior on framework upgrades |

## 19. Summary

- Spring-WS offers multiple ways to locate a SOAP endpoint; each is implemented by an `EndpointMapping` and only works when registered.
- `MessageDispatcher` evaluates mappings in **priority order** and normally stops at the **first mapping that finds an endpoint**.
- Under `Ordered`, **smaller order numbers generally run first**. However, never assume every mapping has one fixed numeric order across all versions.
- `@PayloadRoot` routes by the SOAP Body payload QName; `@SoapAction` by the SOAP binding action; `wsa:Action` is a WS-Addressing signal in the SOAP Header.
- **Putting both `@PayloadRoot` and `@SoapAction` does not automatically create a logical AND.** When the contract requires both to agree, enforce and test an explicit invariant.
- Fallback occurs only when **an earlier mapping finds no endpoint**, never automatically after validation, interceptor, adapter, or business-method failures.
- Multiple mappings require controlling **both precedence order and interceptor/security coverage**, so legacy paths cannot bypass checks.
- Always inspect the **actual published WSDL/XSD**, runtime mapping beans, and real SOAP requests to diagnose issues accurately.

Mental model to remember:

```text
Transport
   -> SOAP message
   -> EndpointMappings (ordered; first successful match)
   -> EndpointInvocationChain (endpoint + interceptors)
   -> EndpointAdapter / JAXB
   -> Business method
   -> SOAP response or SOAP Fault
   -> Transport
```

In enterprise integration, **correct routing is not just invoking a method**—it means choosing the **right contract operation**, enforcing **full validation and security** on every path, and ensuring no unintended side effects occur when action and payload signals conflict.

### References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
- [Spring Framework — Ordering](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — SOAP 1.2 Part 2: Adjuncts](https://www.w3.org/TR/soap12-part2/).
- [W3C — Web Services Addressing 1.0 Core](https://www.w3.org/TR/ws-addr-core/).
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
