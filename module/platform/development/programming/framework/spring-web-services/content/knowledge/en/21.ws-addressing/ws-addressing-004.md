# AnnotationActionEndpointMapping and Routing with @Action

In a SOAP service, a client may call the right URL and send a valid SOAP Body yet the server still **fails to select an endpoint**. One reason is that the service uses **WS-Addressing** for routing: Spring Web Services (Spring-WS) must read the `wsa:Action` header and look up a method annotated with `@Action`, rather than inspecting only the root element QName in the Body.

`AnnotationActionEndpointMapping` is the Spring-WS mechanism that maps **WS-Addressing Actions** to `@Endpoint` methods. It is useful when the contract requires action URIs, when SOAP/.NET/ESB systems exchange Message Addressing Properties, or when replies/faults must be directed by `ReplyTo` and `FaultTo`. However, WS-Addressing does not replace XSD validation, JAXB/OXM, SOAP Faults, authorization, or WS-Security.

This lesson belongs to the **WS-Addressing** chapter of the **SPRING_WEB_SERVICES** module: developing SOAP services **contract-first** with XSD/WSDL, JAXB, endpoints, and SOAP clients, while handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing. The focus is on **how `AnnotationActionEndpointMapping` selects handlers via `@Action`, how to configure and test routing**, and especially common confusions with `@PayloadRoot` and `@SoapAction`.

## 1. What Problem Does WS-Addressing Solve?

A SOAP message has two regions:

- **Body:** the operation payload, described by XSD/WSDL.
- **Header:** metadata for SOAP nodes, including routing, correlation, and security.

WS-Addressing standardizes **Message Addressing Properties (MAPs)** at the message level. Most importantly:

| Property | WS-Addressing Header | Purpose |
| --- | --- | --- |
| **Action** | `wsa:Action` | URI expressing the message's **intent**, usable as a routing key |
| **To** | `wsa:To` | **Logical destination address** of the message |
| **MessageID** | `wsa:MessageID` | URI uniquely identifying a message for correlation |
| **ReplyTo** | `wsa:ReplyTo/wsa:Address` | Endpoint reference where normal replies are sent |
| **FaultTo** | `wsa:FaultTo/wsa:Address` | Endpoint reference where Faults are sent |
| **RelatesTo** | `wsa:RelatesTo` | Links a response or Fault to a prior message |
| **From** | `wsa:From` | Endpoint reference of the source sender when needed |

This mechanism is **conceptually independent of the HTTP transport**: logical addresses and reply addresses can differ from the connection address. When SOAP travels over HTTP, message senders/servlets must still handle the right URL and transport.

~~~mermaid
flowchart TD
    A["SOAP client"] --> T["HTTP/TLS + SOAP parser"]
    T --> D["MessageDispatcher"]
    D --> Q{"Select EndpointMapping"}
    Q --> P["@PayloadRoot<br/>Body root QName"]
    Q --> S["@SoapAction<br/>SOAP transport action"]
    Q --> W["AnnotationActionEndpointMapping<br/>wsa:Action"]
    W --> E["EndpointAdapter / JAXB"]
    E --> B["Application service"]
    B --> R["SOAP response or Fault<br/>wsa:Action / RelatesTo"]
~~~

This diagram gives an **overview of strategies that may participate**. Spring-WS does not necessarily run all three mappings for every request: the dispatcher selects a handler according to **mapping order** and uses the first matching mapping.

## 2. Example SOAP Request with WS-Addressing 1.0

A SOAP 1.1 message using WS-Addressing 1.0:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header>
        <wsa:To>https://api.example.org/soap/orders</wsa:To>
        <wsa:Action>urn:example:orders:action:GetOrder</wsa:Action>
        <wsa:MessageID>urn:uuid:27f09ea4-6b3e-4df4-8a9e-1ac630fe6f16</wsa:MessageID>
        <wsa:ReplyTo>
            <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
        </wsa:ReplyTo>
    </soapenv:Header>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1024</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
~~~

In this XML:

1. `wsa:Action` carries the **URI** `urn:example:orders:action:GetOrder`, the key `@Action` can match.
2. `wsa:To` is the logical destination. It may differ from an internal backend URL behind a reverse proxy.
3. `wsa:MessageID` identifies the message, not automatically a business idempotency key.
4. `ReplyTo=anonymous` indicates the reply normally returns over the current exchange channel (such as the HTTP response).
5. The Body root has QName `{urn:example:orders:v1}GetOrderRequest`. This is a **different** identifier from the action URI.

**Distinguish two namespaces:** `http://schemas.xmlsoap.org/soap/envelope/` is SOAP 1.1; `http://www.w3.org/2005/08/addressing` is WS-Addressing 1.0. SOAP version, WS-Addressing version, and business XSD namespace are **three separate versioning axes**.

The XML prefix `wsa` can be renamed to `a` and the Header keeps the exact same QName; changing the namespace URI to `http://schemas.xmlsoap.org/ws/2004/08/addressing`, however, changes the **WS-Addressing version**.

## 3. Distinguishing @Action, @SoapAction, and @PayloadRoot

| Strategy | Annotation | Read from | Example |
| --- | --- | --- | --- |
| Payload root | `@PayloadRoot(namespace=..., localPart=...)` | Root element QName in SOAP Body | `{urn:example:orders:v1}GetOrderRequest` |
| SOAPAction | `@SoapAction("...")` | SOAP action from binding/transport | `urn:example:orders:soapaction:GetOrder` |
| WS-Addressing Action | `@Action("...")` | SOAP Header `wsa:Action` | `urn:example:orders:action:GetOrder` |

A SOAP 1.1 request might carry:

~~~http
POST /soap/orders HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:soapaction:GetOrder"
~~~

And in the SOAP Header:

~~~xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">urn:example:orders:action:GetOrder</wsa:Action>
~~~

The two values **are not automatically equal**. A contract may require consistency, yet `@SoapAction` does not read `wsa:Action` and `@Action` does not read HTTP `SOAPAction`. Likewise, `wsa:To` is not an action: it specifies the logical target.

**WS-Addressing Action is also not an authorization token.** An unauthenticated caller can set Action to a sensitive operation name. Security and authorization must be enforced independently.

## 4. How Does AnnotationActionEndpointMapping Work?

`org.springframework.ws.soap.addressing.server.AnnotationActionEndpointMapping` implements `EndpointMapping`. It discovers methods on Spring-managed `@Endpoint` beans annotated with `@Action`. When a request carries a `wsa:Action` header matching a supported WS-A version, the mapping can select that method and pass it to an `EndpointAdapter`.

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant D as MessageDispatcher
    participant M as AnnotationActionEndpointMapping
    participant E as @Endpoint method
    participant S as Domain service
    C->>D: SOAP Envelope with wsa:Action
    D->>M: Lookup handler
    M->>M: Read Message Addressing Properties
    M-->>D: MethodEndpoint / no match
    D->>E: Bind @RequestPayload via adapter
    E->>S: Call business logic after validation
    S-->>E: Domain result
    E-->>D: @ResponsePayload
    D-->>C: SOAP response / Fault + WS-A headers
~~~

The method annotation in the right package:

~~~java
import org.springframework.ws.soap.addressing.server.annotation.Action;
~~~

`@Action` is placed on **methods**; it has three attributes:

| Attribute | Meaning |
| --- | --- |
| `value` | Action URI of the **request**, used for routing |
| `output` | Action URI of the **success response** |
| `fault` | Action URI of an outgoing **SOAP Fault** |

`output` and `fault` are optional. When omitted, `AnnotationActionEndpointMapping` can derive response Actions from the request action using configured `outputActionSuffix`/`faultActionSuffix`. When the WSDL defines exact URIs, **declare them explicitly** instead of relying on suffixes.

Example:

~~~java
@Action(
    value = "urn:example:orders:action:GetOrder",
    output = "urn:example:orders:action:GetOrderResponse",
    fault = "urn:example:orders:action:GetOrderFault")
~~~

**Routing is not JAXB validation.** `@Action` selects the handler; `@RequestPayload` and `@ResponsePayload` drive XML binding in the SOAP Body; XSD validation and authorization remain separate responsibilities.

## 5. Contract-First: XSD for GetOrder and an @Action Endpoint

Example `orders.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="CONFIRMED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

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
                <xs:element name="status" type="ord:OrderStatusType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Illustrative endpoint:

~~~java
package org.example.orders.soap;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.addressing.server.annotation.Action;

@Endpoint
public class AddressingOrderEndpoint {
    private final OrderQueryService service;

    public AddressingOrderEndpoint(OrderQueryService service) {
        this.service = service;
    }

    @Action(
        value = "urn:example:orders:action:GetOrder",
        output = "urn:example:orders:action:GetOrderResponse",
        fault = "urn:example:orders:action:GetOrderFault")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        OrderStatusType status =
                service.findStatus(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(status);
        return response;
    }
}
~~~

This is **illustrative code**: `OrderQueryService` and the generated JAXB classes must exist, the XJC/JAXB runtime must match, and the Spring-WS endpoint adapter must support the model. If XSD generates global elements via `JAXBElement<T>` rather than `@XmlRootElement`, use `ObjectFactory`/appropriate resolvers rather than hand-editing generated Java code.

For a request with `wsa:Action=urn:example:orders:action:GetOrder`, the mapping can select `getOrder`, bind the Body to `GetOrderRequest`, and marshal `GetOrderResponse`. `output` describes the response's WS-A Action; `fault` describes the WS-A Action when returning a Fault through the mapping's processing path.

**Avoid two methods with the same request Action:** different Java method names or JAXB parameter types do not turn one `Action URI` into two routing keys. Each Action belongs to one intentional handler within a given mapping strategy.

## 6. @Address Adds a Constraint on Logical Destination wsa:To

Spring-WS provides `org.springframework.ws.soap.addressing.server.annotation.Address` for **endpoint classes**. When present, its value is compared against the request's `To` property.

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.soap.addressing.server.annotation.Action;
import org.springframework.ws.soap.addressing.server.annotation.Address;

@Endpoint
@Address("https://api.example.org/soap/orders")
public class PublicOrderEndpoint {

    @Action("urn:example:orders:action:GetOrder")
    public void handleExample() {
        // Illustrative @Address skeleton; omits JAXB parameters
        // and must not run alongside the Section 5 endpoint with the same Action.
    }
}
~~~

`@Address` is an **additional constraint**, not an alternative handler-selection key replacing `@Action`.

| Request To | @Address | Result |
| --- | --- | --- |
| `https://api.example.org/soap/orders` | Matches example value | Eligible to match if `Action` and header validity pass |
| `https://api.example.org/soap/payments` | Does not match | Fails destination constraint |
| Missing `To` or wrong version | `@Address` present | Handled per WS-A header validation; not valid by default |
| No `@Address` declared | No destination constraint | WS-A mapping evaluates `Action` and its other rules |

### Reverse Proxies Often Cause To Mismatches

~~~text
Public SOAP endpoint:  https://api.example.org/soap/orders
Backend servlet:       http://orders-app:8080/ws
Client-sent wsa:To:     https://api.example.org/soap/orders
~~~

Setting `@Address("http://orders-app:8080/ws")` can cause the server to find no matching handler even though the HTTP POST reached the right servlet. **Do not ask clients to change `To` to an internal backend URL** when WSDL/policy publishes the public address; define a consistent logical `To` and test through the proxy.

In particular, `wsa:To` may be inside a **signed SOAP Header**. A proxy altering this field arbitrarily can break WS-Security signature verification.

## 7. Does @EnableWs Register AnnotationActionEndpointMapping?

With Spring-WS Java configuration, `@EnableWs` imports `WsConfigurationSupport`, which registers standard mappings and adapters. Per Spring-WS 4.1 Javadoc:

| Mapping | Annotation | Default `order` |
| --- | --- | --- |
| `PayloadRootAnnotationMethodEndpointMapping` | `@PayloadRoot` | **0** |
| `SoapActionAnnotationMethodEndpointMapping` | `@SoapAction` | **1** |
| `AnnotationActionEndpointMapping` | `@Action` | **2** |

**Lower order numbers are evaluated first.** A request matching `@PayloadRoot` at order 0 can be dispatched before `@Action` at order 2 is ever consulted. Thus, merely adding `@Action` does not guarantee requests route via WS-A if the application also has payload or SOAPAction handlers.

### Typical Configuration

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;

@EnableWs
@Configuration
public class OrdersWsConfiguration {
    // Standard mappings/adapters are registered by @EnableWs.
    // Endpoints must be component-scanned in the right SOAP context.
}
~~~

**Do not register an extra `AnnotationActionEndpointMapping` bean just to use `@Action`** when `@EnableWs` already registers one. Duplicate registration can cause the dispatcher to consult multiple mapping instances with different ordering or policies.

### Why Mapping Order Matters

Suppose a request carries:

~~~text
Body root QName = {urn:example:orders:v1}GetOrderRequest
SOAPAction      = urn:example:orders:soapaction:GetOrder
wsa:Action      = urn:example:orders:action:GetOrder
~~~

If all three strategies have matching handlers, the dispatcher with order 0/1/2 normally picks the **payload QName mapping first**. This is **multi-EndpointMapping behavior**, not a conflict between two `@Action` methods inside one mapping.

For sensitive operations, **never treat handler selection as proof that WS-A headers were verified**. Enforce Action/Body consistency, XSD, WS-Security, and access control independently of mapping order.

## 8. Customizing WS-Addressing Versions per Application

Spring-WS supports two common WS-Addressing variants by default:

| Variant | Header Namespace |
| --- | --- |
| WS-Addressing **1.0** | `http://www.w3.org/2005/08/addressing` |
| WS-Addressing **August 2004** | `http://schemas.xmlsoap.org/ws/2004/08/addressing` |

`AnnotationActionEndpointMapping` inherits `versions` configuration. If a partner allows only WS-A 1.0, one Spring-WS 4.1 customization approach is to **extend `WsConfigurationSupport` instead of using `@EnableWs`**, and restrict `AddressingVersion`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurationSupport;
import org.springframework.ws.soap.addressing.server.AnnotationActionEndpointMapping;
import org.springframework.ws.soap.addressing.version.Addressing10;
import org.springframework.ws.soap.addressing.version.AddressingVersion;

@Configuration
public class WsAddressing10OnlyConfiguration
        extends WsConfigurationSupport {

    @Bean
    @Override
    public AnnotationActionEndpointMapping annotationActionEndpointMapping() {
        AnnotationActionEndpointMapping mapping =
                super.annotationActionEndpointMapping();
        mapping.setVersions(new AddressingVersion[] {
                new Addressing10()
        });
        return mapping;
    }
}
~~~

**Do not combine this class with another `@EnableWs` configuration** without understanding how beans interact. This is an alternative infrastructure setup; in Spring Boot auto-configured projects, inspect the bean registry to avoid duplicate registrations. This example keeps `order=2`; if you alter mapping precedence, design and test it separately.

### SOAP, WS-Addressing, and Business Schema Versions Are Independent

1. **SOAP 1.1 / 1.2:** Envelope namespace, Content-Type, SOAP Fault shape.
2. **WS-A 2005/08 / 2004/08:** `Action`/`To`/`ReplyTo` namespace, addressing rules.
3. **Business XSD v1/v2:** request/response QNames, JAXB classes, WSDL messages.

A SOAP 1.1 Envelope using WS-Addressing 1.0 and business XSD `urn:example:orders:v1` is a normal combination when allowed by binding/policy. **Never mix WS-A headers from both namespaces within a single MAP set.**

## 9. ReplyTo, FaultTo, MessageID, and RelatesTo

WS-Addressing helps direct where **replies** and **faults** are sent:

~~~text
Anonymous (WS-Addressing 1.0):
http://www.w3.org/2005/08/addressing/anonymous

None (WS-Addressing 1.0):
http://www.w3.org/2005/08/addressing/none
~~~

- **Anonymous ReplyTo:** the response normally returns over the current request–response channel.
- **Non-anonymous ReplyTo/FaultTo:** may require the server to open a **new outbound channel** to the callback URI.
- **None:** carries the semantics of no reply endpoint per WS-A version and message exchange pattern; do not apply arbitrarily to every operation.
- **MessageID:** request identifier; the response can use `RelatesTo` to link back to it.

Illustrative SOAP response:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header>
        <wsa:Action>urn:example:orders:action:GetOrderResponse</wsa:Action>
        <wsa:MessageID>urn:uuid:7ad93627-8d13-4cce-85f8-02c615519ef8</wsa:MessageID>
        <wsa:RelatesTo>urn:uuid:27f09ea4-6b3e-4df4-8a9e-1ac630fe6f16</wsa:RelatesTo>
    </soapenv:Header>
    <soapenv:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-1024</ord:orderId>
            <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
    </soapenv:Body>
</soapenv:Envelope>
~~~

`RelatesTo` should point to the **MessageID of the corresponding request**. It is neither client identity nor a substitute for business idempotency. In WS-A 1.0, `Addressing10.hasRequiredProperties(...)` includes checks on `To`/`Action` and `MessageID` when reply/fault destinations are present depending on context.

## 10. WebServiceTemplate Client Using ActionCallback

Spring-WS provides `org.springframework.ws.soap.addressing.client.ActionCallback`, a `WebServiceMessageCallback` that lets clients populate WS-Addressing headers. **Do not confuse it with `SoapActionCallback`**, which sets transport `SOAPAction`.

~~~java
import java.net.URI;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;

public final class OrdersSoapClient {
    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(GetOrderRequest request) {
        ActionCallback action = new ActionCallback(
                URI.create("urn:example:orders:action:GetOrder"));
        return template.marshalSendAndReceive(
                "https://api.example.org/soap/orders", request, action);
    }
}
~~~

This example assumes `WebServiceTemplate` already has an SAAJ SOAP factory, JAXB/OXM marshaller/unmarshaller, and HTTP sender/TLS configured, and that `GetOrderRequest` is a supported JAXB root. The returned `Object` must be checked or unwrapped from `JAXBElement` per the generated model. `ActionCallback(URI)` uses **Addressing10** by default and sets `To` to the connection URI.

### Specifying WS-A Version and To Explicitly

~~~java
import java.net.URI;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

ActionCallback callback = new ActionCallback(
        URI.create("urn:example:orders:action:GetOrder"),
        new Addressing10(),
        URI.create("https://api.example.org/soap/orders"));
~~~

### Setting Non-Anonymous ReplyTo and FaultTo

~~~java
import java.net.URI;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.core.EndpointReference;

ActionCallback callback = new ActionCallback(
        URI.create("urn:example:orders:action:GetOrder"));
callback.setReplyTo(new EndpointReference(
        URI.create("https://callbacks.example.org/soap/replies")));
callback.setFaultTo(new EndpointReference(
        URI.create("https://callbacks.example.org/soap/faults")));
~~~

**This only constructs WS-A headers**, not a complete asynchronous callback solution. With non-anonymous replies, the client needs a receiver endpoint handling responses, correlation (`MessageID`/`RelatesTo`), callback security, timeouts, and lost-reply recovery. Synchronous `marshalSendAndReceive` may not be appropriate when responses travel over an out-of-band channel.

## 11. Out-of-Band ReplyTo/FaultTo and SSRF Security Requirements

Suppose a client sends:

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>https://callbacks.partner.example.org/replies</wsa:Address>
</wsa:ReplyTo>
~~~

When the reply destination is non-anonymous, the server may need to send **a new SOAP message** to `ReplyTo` or `FaultTo` using senders configured on `AnnotationActionEndpointMapping`. This mapping inherits `setMessageSenders(WebServiceMessageSender[])`; those senders deliver out-of-band messages over HTTP(S), JMS, or another suitable transport.

**Risk:** client-supplied `ReplyTo` and `FaultTo` can become an **SSRF vector** if the server automatically connects to arbitrary URIs. A malicious client could pass a loopback URI, private network address, cloud metadata endpoint, a redirect to an internal host, or an attacker-controlled server to harvest SOAP Faults containing data.

~~~mermaid
flowchart TD
    A["SOAP Header with ReplyTo/FaultTo"] --> B["SOAP parse and policy check"]
    B --> C["WS-Security identity verification<br/>signature/timestamp/trust"]
    C --> D{"Is callback URI permitted?"}
    D -->|No| X["Reject; do not open connection"]
    D -->|Yes| E["DestinationPolicy / allowlist<br/>DNS/redirect/host rules"]
    E --> F["WS-A messageSenders<br/>TLS/mTLS + bounded timeouts"]
    F --> G["Callback receiver"]
    G --> H["RelatesTo / audit / business correlation"]
~~~

### 11.1. Safeguards When Enabling Callbacks

1. **Strict allowlist** of partner-registered schemes/hosts/ports; never accept arbitrary URIs from SOAP Headers.
2. Account for DNS resolution, private/loopback/link-local IPs, DNS rebinding, and redirects in your actual infrastructure.
3. **Never dispatch Faults before authenticating the request** when callback URIs are client-supplied.
4. Bound outbound concurrency, response sizes, rates, timeouts, and retries to avoid server exhaustion.
5. Never copy credentials, WS-Security keys, or sensitive data to untrusted destinations.
6. Enforce TLS trust/hostname verification; if using mTLS, bind certificates strictly to the callback receiver.
7. Test `FaultTo` specifically: error paths are sometimes easier to trigger than success responses.

According to Spring-WS 4.1 documentation, HTTP message senders for out-of-band replies include default address checks; projects can additionally configure **`DestinationPolicy`** to enforce allowlists and DNS policies. **Do not treat defaults as complete protection** across all DNS/redirect/network topologies. Before letting a remote party specify outbound reply/fault targets, design security controls first.

### 11.2. Ordering WS-Security and WS-Addressing Interceptors

In the inbound pipeline, WS-A endpoint mapping typically attaches an addressing interceptor. For out-of-band senders, Spring-WS 4.1 emphasizes running the **WS-Security interceptor before the WS-Addressing interceptor** (e.g., `Wss4jSecurityInterceptor` and `AddressingEndpointInterceptor`) to prevent sending Faults to a URI supplied by an unauthenticated sender. Even when the framework provides ordering support for these interceptors, **verify and test the actual configuration** in your deployed version.

Note that endpoint-interceptor protections do not replace controls **ahead of endpoint mapping**, such as TLS/gateway allowlists, SOAP parser hardening, and XML size limits.

## 12. Aligning Action URIs with WSDL, XSD, and SOAP Bindings

In a **contract-first** service, WSDL 1.1 publishes operations, input/output/fault messages, SOAP bindings, and port addresses; XSD publishes global elements. WS-Addressing metadata can declare **Action URIs** for those messages.

Excerpt of `wsdl:portType`:

~~~xml
<!-- Assumes definitions already declare wsdl, tns, ord, wsaw. -->
<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input
            message="tns:GetOrderInput"
            wsaw:Action="urn:example:orders:action:GetOrder"/>
        <wsdl:output
            message="tns:GetOrderOutput"
            wsaw:Action="urn:example:orders:action:GetOrderResponse"/>
        <wsdl:fault
            name="OrderNotFound"
            message="tns:OrderNotFoundFaultMessage"
            wsaw:Action="urn:example:orders:action:GetOrderFault"/>
    </wsdl:operation>
</wsdl:portType>
~~~

A commonly seen WS-Addressing WSDL metadata extension namespace:

~~~xml
xmlns:wsaw="http://www.w3.org/2006/05/addressing/wsdl"
~~~

**This is not a complete WSDL:** it still needs `definitions`, namespaces, message parts pointing to XSD elements, binding, service/port, and `soap:address`. Some tools/partners use a different **WS-Addressing Metadata** namespace such as `wsam`; align the extension version and schema with what the partner understands rather than mixing `wsaw` and `wsam` arbitrarily.

### 12.1. Three Sets of URIs to Keep Consistent

~~~text
WSDL input Action:
  urn:example:orders:action:GetOrder

SOAP request wsa:Action:
  urn:example:orders:action:GetOrder

Spring-WS @Action.value:
  urn:example:orders:action:GetOrder
~~~

This is **one and the same contractual value**. Likewise:

~~~text
WSDL output Action:
  urn:example:orders:action:GetOrderResponse

Spring-WS @Action.output:
  urn:example:orders:action:GetOrderResponse
~~~

And for Faults:

~~~text
WSDL fault Action:
  urn:example:orders:action:GetOrderFault

Spring-WS @Action.fault:
  urn:example:orders:action:GetOrderFault
~~~

**Do not change URIs because a Java class was renamed.** Action URIs belong to the public contract and may be compiled into generated clients or ESB/WCF flows. Changing an Action can break compatibility even when the Body schema stays identical.

### 12.2. SOAPAction in WSDL Differs from WS-A Action

A WSDL SOAP 1.1 binding may contain:

~~~xml
<soap:operation soapAction="urn:example:orders:soapaction:GetOrder"/>
~~~

`soap:operation soapAction` describes the SOAP binding/transport action. It **does not necessarily** match WS-Addressing `wsaw:Action`/`wsam:Action`, though a partner may require both values to match. When integrating, inspect metadata, real wire headers, and enabled mapping strategies.

### 12.3. Action Does Not Replace XSD

A request with `wsa:Action=GetOrder` and Body `<ord:CancelOrderRequest>` could still select the `GetOrder` method **if mapping checks only Action**. JAXB unmarshalling / schema validation must reject a Body that violates the contract; never try to accept arbitrary Bodies inside one method just because the action matches.

For sensitive operations, verify consistency across **Action ↔ payload QName ↔ WSDL operation ↔ caller permissions**. These serve distinct roles rather than being multiple names for one mechanism.

## 13. Duplicate @Action vs. Shadowing by Another Mapping

Distinguish two very different failure categories.

### 13.1. Two Methods Declaring the Same Request Action

~~~java
@Action("urn:example:orders:action:GetOrder")
public GetOrderResponse handleA(GetOrderRequest input) {
    // ...
    return null;
}

@Action("urn:example:orders:action:GetOrder")
public GetOrderResponse handleB(GetOrderRequest input) {
    // ...
    return null;
}
~~~

This is illustrative **pseudocode**, not production handlers. Both methods share the routing key `urn:example:orders:action:GetOrder`. Different method names `handleA`/`handleB`, packages, or overloads **do not make the Action unique**.

Depending on the Spring-WS version/implementation, duplicate registration may fail at startup or cause unpredictable routing. Never rely on bean registration order for “last wins”; every Action must have a single clear owner.

### 13.2. One Request Matching Multiple EndpointMappings

~~~text
Root QName  = {urn:example:orders:v1}GetOrderRequest
SOAPAction  = urn:example:orders:soapaction:GetOrder
wsa:Action  = urn:example:orders:action:GetOrder
~~~

If an application registers handlers with `@PayloadRoot`, `@SoapAction`, and `@Action`, the default `0/1/2` order can cause the payload-based method to be chosen **before** the WS-A method.

This is **competition between mapping strategies**; it does not necessarily raise a duplicate error inside `AnnotationActionEndpointMapping`. Resolution:

1. Decide which strategy is the **primary routing source** for each operation.
2. Avoid registering multiple handlers that match the same request without an explicit design.
3. If keeping multiple mappings, define priorities explicitly and test cases where Action, SOAPAction, and Body QName disagree.
4. Do not tweak `setOrder` casually to mask symptoms; it can alter routing across all SOAP endpoints.
5. Ensure authorization, WS-Security, and XSD validation **never depend on which specific mapping strategy gets invoked**.

## 14. SOAP Faults Related to WS-Addressing

Errors can arise at multiple layers:

| Fault category | Example | Handling to design |
| --- | --- | --- |
| **Addressing protocol** | Missing required `wsa:Action`; invalid `wsa:To` | Addressing Fault per WS-A version and config |
| **SOAP processing** | `mustUnderstand` header targeted at node not understood | SOAP `MustUnderstand` Fault |
| **SOAP version** | SOAP 1.2 Envelope hits 1.1 stack | `VersionMismatch` / transport handling |
| **Validation/JAXB** | Body violates XSD despite valid Action | Data Fault; do not invoke business logic |
| **Authorization** | Action selects `CancelOrder` without caller permission | Controlled security/business Fault |
| **Domain** | `orderId` does not exist | Typed business Fault per WSDL if published |
| **Transport callback** | `FaultTo` host unreachable | Delivery failure/observability; no infinite retries |

Spring-WS provides corresponding WS-Addressing error handling such as **invalid addressing header** or **message addressing header required**, depending on `AddressingVersion`. `SoapFaultMappingExceptionResolver` and `@SoapFault` map certain Java exceptions, but not all pre-dispatch errors go through the same resolver.

### 14.1. Fault Action Is Not the SOAP Fault Code

In SOAP 1.2, a Fault message may have a Header:

~~~xml
<env:Header xmlns:env="http://www.w3.org/2003/05/soap-envelope"
            xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Action>urn:example:orders:action:GetOrderFault</wsa:Action>
</env:Header>
~~~

And Body:

~~~xml
<env:Fault xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    <env:Code>
        <env:Value>env:Sender</env:Value>
    </env:Code>
    <env:Reason>
        <env:Text xml:lang="en">Invalid request</env:Text>
    </env:Reason>
</env:Fault>
~~~

These are **two excerpts**, not two complete SOAP messages. `@Action(fault="...")` sets the **WS-Addressing Action of the Fault message**, whereas `env:Code`/`env:Reason` describe the **SOAP Fault**; XSD-typed Fault detail is separate application content.

### 14.2. FaultTo Does Not Guarantee Every Error Uses a Callback

If a request fails before SOAP parsing, during the TLS handshake, or before sufficient MAPs are parsed, the server may **not have** a valid SOAP message to send a Fault to `FaultTo`. Similarly, when a `FaultTo` URI is blocked by SSRF policy, the server must not attempt delivery merely because the client requested it.

Never build an SLA assuming every HTTP error will be converted into a SOAP Fault delivered to a callback URL.

## 15. WS-Addressing and WS-Security: Two Separate Responsibilities

An unauthenticated caller can easily send:

~~~xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">urn:example:orders:action:CancelOrder</wsa:Action>
~~~

`@Action` routes on an **untrusted header URI**; it does not prove the caller is allowed to cancel orders.

| Header | Risk if trusted directly |
| --- | --- |
| `Action` | Caller invokes sensitive operation without permission |
| `To` | Spoofing logical destination/tenant |
| `ReplyTo`/`FaultTo` | SSRF, exfiltrating sensitive responses to an attacker |
| `MessageID` | Spoofing correlation, triggering replay or ID collisions |
| `RelatesTo` | Spoofing message relationships |

An enterprise system needs:

- TLS/mTLS per transport policy, without disabling hostname verification.
- WS-Security signatures, tokens, certificate trust, timestamps, and replay protection per contract.
- Verification of the **exact signed SOAP parts and headers**; if Action/To/ReplyTo affect security, they must be integrity-protected and bound to a trusted identity.
- Authorization based on the verified principal, scope, and customer/tenant/resource in the Body.
- XSD/JAXB validation after appropriate security processing and before business side effects.
- `DestinationPolicy`/allowlist for all out-of-band callbacks.

**`MustUnderstand` does not replace a signature.** `soapenv:mustUnderstand="1"` requires the target SOAP node to process the header; it does not prove the header is authentic.

### A Valid Signature on Another Node Is Still Not Enough

A request may contain a valid `ds:Signature` that signs **different** nodes than the Body/Action consumed by the endpoint, opening the door to XML Signature Wrapping or header tampering. The security stack must verify **coverage of the actual data consumed**, not just the existence of a `Signature` element.

## 16. Testing Routing with SOAP Messages, Not Just Java Method Calls

A unit test like:

~~~java
endpoint.getOrder(request);
~~~

proves only that method logic runs with a Java input. It **does not prove** the Spring-WS dispatcher reads WS-A Action, handles `To`/`ReplyTo`, picks the right mapping order, or emits output/fault Actions.

### 16.1. Server-Side MockWebServiceClient

With a Spring test application context where endpoints are registered, write a custom `RequestCreator` to build a SOAP request carrying WS-A headers:

~~~java
import java.io.IOException;
import javax.xml.namespace.QName;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.ws.test.server.RequestCreator;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

String wsaNamespace = "http://www.w3.org/2005/08/addressing";
String payloadXml = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
      <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
    """;

RequestCreator request = factory -> {
    WebServiceMessage message = factory.createWebServiceMessage();
    try {
        TransformerFactory.newInstance().newTransformer()
                .transform(new StringSource(payloadXml),
                        message.getPayloadResult());
    } catch (TransformerException ex) {
        throw new IOException("Failed to create SOAP test payload", ex);
    }

    SoapMessage soap = (SoapMessage) message;
    soap.getSoapHeader().addHeaderElement(
            new QName(wsaNamespace, "Action"))
            .setText("urn:example:orders:action:GetOrder");
    soap.getSoapHeader().addHeaderElement(
            new QName(wsaNamespace, "To"))
            .setText("https://api.example.org/soap/orders");
    return message;
};

MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);
client.sendRequest(request)
        .andExpect(payload(new StringSource(expectedResponseXml)));
~~~

This is a **test skeleton** requiring `applicationContext`, `expectedResponseXml`, and a service stub returning a matching response. Java text blocks require Java 15+. Under strict WS-A policies, also add `MessageID` and required MAPs, and assert output/fault WS-A headers with a namespace-aware matcher. `TransformerFactory` here processes a **static test-owned XML fixture**, not an XML parser for untrusted production input.

### 16.2. `withPayload` Does Not Create WS-A Headers

~~~java
client.sendRequest(withPayload(new StringSource(payloadXml)));
~~~

This call builds only the **Body payload**; it **does not add `wsa:Action`**. If a `@PayloadRoot` method matches and runs, the test can pass without testing `AnnotationActionEndpointMapping` at all. To test WS-A routing, send the proper headers and verify which handler/mapping is actually invoked.

### 16.3. `MockWebServiceServer` Is for Client-Side Testing

`MockWebServiceServer` verifies that `WebServiceTemplate` with `ActionCallback` emits the expected `Action`, `To`, `MessageID`, `ReplyTo`, and Body QName while returning simulated responses/Faults. It **does not test** server `@Action` mapping; on the server side, use `MockWebServiceClient`.

Java/.NET/ESB clients may serialize different prefixes. Assert on **QNames, URI text, MAPs, and SOAP bindings**, rather than comparing raw XML bytes or relying on the `wsa` prefix.

## 17. WS-Addressing Integration Test Matrix

| Test | Input or configuration | Expectation |
| --- | --- | --- |
| Happy path | Valid WS-A 1.0 Action, valid To, XSD-valid Body | Right handler invoked, contractual response |
| Wrong Action | Keep Body, switch URI to another operation | `GetOrder` handler not invoked via WS-A mapping |
| Missing Action | No `wsa:Action` | Does not match WS-A mapping; runtime-appropriate error |
| Prefix change | `wsa` renamed to `x`, namespace unchanged | Action still parsed properly |
| Legacy namespace | WS-A 2004/08 instead of 2005/08 | Matches configured `versions`; namespaces never mixed |
| Wrong To | `@Address` requires public URL, request sends backend URL | Does not match on To |
| Valid proxy | Public To, different backend servlet | Routing still succeeds |
| Right Action, bad Body | Body root fails JAXB/XSD | Rejected; no wrong business execution |
| Duplicate Action | Two methods share one URI | Conflict detected or registration rejected |
| Shadowing | `@PayloadRoot` also matches with lower order | Observe which handler wins by order |
| Output Action | SOAP success | Response `wsa:Action` matches `@Action.output` |
| Fault Action | Exception mapped to SOAP Fault | Fault Action matches policy when response is produced |
| Correlation | Request carries MessageID | `RelatesTo` echoes request MessageID |
| Anonymous ReplyTo | Normal HTTP request–response | Reply returns on same channel |
| Non-anonymous ReplyTo | Allowlisted callback host | Outbound sender/receiver and proper security active |
| Untrusted FaultTo | localhost/private/attacker URI | No outbound connection opened |
| Tampered signature | Action/To/Body altered post-signing | WS-Security rejects; no side effect |
| SOAP 1.2 | SOAP 1.2 Envelope, WS-A 1.0 header | Correct version/Content-Type/Fault handling |
| Interoperability | Clients generated from WSDL on Java/.NET/ESB | Consistent Action, To, ReplyTo, SOAP version |

In negative tests, **exact HTTP status or SOAP Fault details depend on version and configuration**. The crucial invariant is that the **wrong handler is never called**, no side effects occur, untrusted callbacks are never contacted, and SOAP responses/Faults obey the contract.

## 18. Diagnosing Common @Action Issues

| Symptom | Likely cause | Check first |
| --- | --- | --- |
| No endpoint mapping found | Missing/wrong `wsa:Action` | Actual Action URI and header namespace |
| Action right, still no match | WS-A version unsupported | `versions` on mapping |
| To differs from `@Address` | Public URL vs. backend URL | Logical `wsa:To` and annotation |
| `@Action` method skipped, another handler runs | `@PayloadRoot`/`@SoapAction` takes precedence | Mapping order 0/1/2 |
| Mapping bean missing | Missing/different `@EnableWs` or context | Runtime `ApplicationContext` |
| `@Endpoint` not scanned | Package/conditional bean registration | Registered endpoint beans |
| Two methods share Action | Duplicate action registration | Single owner per Action |
| `SOAPAction` right but `@Action` not invoked | Confusing HTTP `SOAPAction` with WS-A Action | Inspect both fields separately |
| Body fails to unmarshal | Wrong JAXB root/namespace | XSD, JAXB classes, `EndpointAdapter` |
| Wrong response Action | Missing `output` or suffix mismatch | `@Action.output` and WSDL output action |
| Wrong Fault Action | Fault resolver/WS-A policy mismatch | `@Action.fault`, Fault path |
| MessageID missing | Client callback not emitting expected MAPs | `ActionCallback` and SOAP headers |
| Non-anonymous reply never arrives | Missing sender, callback receiver, or TLS | `messageSenders`, endpoint, network |
| Callback URL rejected | `DestinationPolicy`/allowlist | Host, DNS, redirect rules |
| Signature broken behind reverse proxy | Proxy modified signed `To`/Body | Signature coverage and public address |
| Client gets `VersionMismatch` | SOAP 1.1/1.2 mismatch | SAAJ factory, Content-Type, WSDL binding |

### Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["SOAP POST hits service"] --> B{"Transport and SOAP parser OK?"}
    B -->|No| C["HTTP/TLS, SOAP version, XML"]
    B -->|Yes| D{"Action URI and WS-A version right?"}
    D -->|No| E["Check wsa:Action QName and namespace"]
    D -->|Yes| F{"To matches @Address if present?"}
    F -->|No| G["Public logical address vs. backend proxy"]
    F -->|Yes| H{"Another mapping selected earlier?"}
    H -->|Yes| I["Check order 0/1/2, shadowed methods"]
    H -->|No| J{"Endpoint adapter / JAXB OK?"}
    J -->|No| K["Binding, XSD, @RequestPayload"]
    J -->|Yes| L{"Security and authorization pass?"}
    L -->|No| M["Reject; no side effect"]
    L -->|Yes| N["Business → WS-A response/Fault"]
~~~

This flowchart depicts an **investigation sequence**, not an immutable callback execution order: the XML parser must perform minimal parsing before the security engine reads headers, and endpoint mapping may run before endpoint-bound interceptors. **Security must be verified before trusting data or triggering side effects.**

## 19. Practice Exercises

### Exercise 1 — Routing by Action URI

Using the `GetOrderRequest/GetOrderResponse` XSD from Section 5, write an `@Endpoint` using only `@Action`, without adding `@PayloadRoot` to that method. Build a SOAP request with `wsa:Action` and use `MockWebServiceClient` to verify the right method is invoked.

### Exercise 2 — Comparing Three Strategies

Construct a request whose Body QName, HTTP `SOAPAction`, and WS-A Action intentionally differ. When all three mapping strategies have handlers, predict selection order under `WsConfigurationSupport` 0/1/2, then prove it with a test.

### Exercise 3 — `@Address` Behind a Reverse Proxy

Public SOAP endpoint `https://api.example.org/soap/orders` forwards to `http://orders-app:8080/ws`. Choose `@Address` and `wsa:To` per the contract. Try sending the backend URL as `To` and explain why a proxy must not blindly rewrite signed Headers.

### Exercise 4 — Locking Down WS-A Version

Create two SOAP fixtures with header namespaces 2005/08 and 2004/08. Run against the default mapping, then restrict to `Addressing10` via advanced configuration; record the differences.

### Exercise 5 — Output and Fault Action

Declare `@Action(value,output,fault)` with three URIs. Have the domain service return success and then throw a business exception mapped by a resolver; verify response/fault Actions and `RelatesTo` on the resulting SOAP messages.

### Exercise 6 — Client `ActionCallback`

Send a SOAP request with `WebServiceTemplate` + `ActionCallback`. Inspect `Action`/`To`/`MessageID`/`ReplyTo`. Compare with `SoapActionCallback` and explain why the two callbacks cannot replace each other.

### Exercise 7 — Threat Modeling `FaultTo`

An unauthenticated client sends `FaultTo=http://127.0.0.1:8080/admin` and triggers an error. Design defense layers from gateway and WS-Security to `DestinationPolicy`, control DNS/redirects, and ensure no outbound POST reaches localhost.

### Exercise 8 — Interoperability

Build a WSDL with Action metadata for input/output/fault and generate Java/.NET/ESB clients. Test both WS-A versions and SOAP bindings, confirming responses/Faults parse properly by QName, MAPs, and typed details.

## 20. Production Checklist for AnnotationActionEndpointMapping

| Area | Criteria to satisfy |
| --- | --- |
| **Contract** | XSD/WSDL consistently publishes Body messages and input/output/fault Action URIs |
| **Version** | SOAP 1.1/1.2 and WS-A 2005/08 or 2004/08 explicitly chosen |
| **Endpoint registration** | `@Endpoint` is a bean in the right servlet context; `@EnableWs` or alternative config provides mapping |
| **Action keys** | `@Action.value` is accurate, single owner per URI, unshadowed by other mappings |
| **Mapping order** | Aware of default 0/1/2 order; any priority changes covered by regression tests |
| **To/Address** | `@Address` and `wsa:To` match public logical endpoint across reverse proxies |
| **Reply/Fault** | `@Action.output/fault`, `RelatesTo`/`MessageID`, Fault details match contract |
| **Non-anonymous callbacks** | `messageSenders`/callback receiver have TLS, timeouts, auth, and allowlists |
| **SSRF** | `DestinationPolicy` plus hostname/IP/DNS/redirect controls on `ReplyTo` and `FaultTo` |
| **Security** | WS-Security signature coverage/trust/timestamp; authorization by verified caller |
| **Validation** | Body JAXB/XSD and Action/Body consistency; no side effects when invalid |
| **Testing** | `MockWebServiceClient`, `MockWebServiceServer`, negative tests, HTTP(S) partner integration |
| **Observability** | Filtered logging of Action URI, QName, MessageID/RelatesTo; no tokens/secrets logged |

## 21. Reference Specifications and Documentation

- [Spring-WS Reference 4.1.4 — WS-Addressing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): Action mapping, `@Address`, and out-of-band replies.
- [Spring-WS API — AnnotationActionEndpointMapping](https://www.springframework.org/spring-ws/docs/4.1.1/api/org/springframework/ws/soap/addressing/server/AnnotationActionEndpointMapping.html): mapping lookup, inherited configuration, and output/fault actions.
- [Spring-WS API — Action annotation](https://docs.spring.io/spring-ws/docs/4.0.0-M2/api/org/springframework/ws/soap/addressing/server/annotation/Action.html): `value`/`output`/`fault` attributes.
- [Spring-WS API — WsConfigurationSupport](https://docs.spring.io/spring-ws/docs/4.1.x-SNAPSHOT/api/org/springframework/ws/config/annotation/WsConfigurationSupport.html): default order of the three mappings.
- [Spring-WS API — ActionCallback](https://www.springframework.org/spring-ws/docs/4.1.1/api/org/springframework/ws/soap/addressing/client/ActionCallback.html): generating client-side WS-A headers.
- [W3C Web Services Addressing 1.0 — Core](https://www.w3.org/TR/ws-addr-core/) and [SOAP Binding](https://www.w3.org/TR/ws-addr-soap/): Message Addressing Properties and SOAP processing standards.

**Conclusion:** `AnnotationActionEndpointMapping` lets Spring-WS select `@Endpoint` methods using **`wsa:Action` in the SOAP Header**. `@Action(value,output,fault)` defines action URIs for requests, successful responses, and Faults; `@Address` can additionally constrain `wsa:To`. This mechanism **differs** from `@PayloadRoot` and `@SoapAction`, and EndpointMapping precedence can select another strategy first. To keep **SPRING_WEB_SERVICES** contract-first services secure and interoperable, align Action/`To` URIs with WSDL, protect `ReplyTo`/`FaultTo` against SSRF, enforce XSD/JAXB validation and WS-Security/authorization independently, and test with real SOAP messages rather than Java method calls alone.
