# `SoapActionCallback` and Configuring Call Actions

## Learning Objectives

In the **Spring-WS Client** chapter of the **SPRING_WEB_SERVICES** module, we learn how to configure a **client call's SOAP action** using `SoapActionCallback` and `WebServiceTemplate`. This is a vital part of **contract-first** SOAP integration: XSD/WSDL defines the contract, JAXB translates between XML and Java, the client performs the call, and the server may route by payload QName or SOAPAction.

After this lesson, you will be able to:

1. Read `soapAction` from a **WSDL 1.1 SOAP binding**, distinguishing it from the operation name, `soap:address` URL, and request element QName.
2. Understand the **SOAP 1.1 HTTP `SOAPAction` header**, wire quoting syntax, and why you should not add quotes manually to the `SoapActionCallback` constructor.
3. Use `new SoapActionCallback(action)` with `WebServiceTemplate.marshalSendAndReceive(...)` to set the action **per call**.
4. Explain why a Spring-WS client **does not automatically derive actions from WSDL** merely because a JAXB marshaller or endpoint URI is configured.
5. Distinguish `SoapActionCallback` from `WebServiceMessageCallback`, `ClientInterceptor`, `SoapMessage.setSoapAction(...)`, and WS-Addressing `ActionCallback`.
6. Handle contracts with **multiple operations sharing one endpoint URL**, empty SOAPActions, mismatched actions/payloads, and SOAP 1.2 differences.
7. Design a SOAP client gateway with constructor injection, URI/message sender configuration, exception handling, timeouts, and separated security.
8. Test actions via `MockWebServiceServer`, pure Java callback unit tests, and real HTTP header/binding integration tests.
9. Avoid common mistakes: hardcoding wrong actions, treating actions as authorization proof, confusing actions with WSDL operations or WS-Addressing headers, and storing per-request actions in mutable singleton state.
10. Apply a contract-first checklist to preserve compatibility when WSDL/XSD, SOAP versions, TLS/WS-Security, or client transports change.

## 1. Real-world scenario: Body is valid, yet the partner still rejects it

Suppose a Spring Boot application calls a partner's order-lookup SOAP service. The request sends an XSD-valid element:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-000042</ord:orderId>
</ord:GetOrderRequest>
```

The client JAXB-marshals cleanly and the HTTPS connection succeeds. Yet the server returns a SOAP Fault such as "operation not found", an HTTP error, or an unsupported SOAPAction message.

A common cause is a **missing or mismatched `SOAPAction` relative to the WSDL binding**. For example, the WSDL requires:

```xml
<soap:operation soapAction="urn:example:orders:v1/GetOrder"
                style="document"/>
```

yet the actual HTTP request sent:

```http
SOAPAction: "urn:example:orders:v1/CancelOrder"
```

or omitted the header expected by the server profile.

In a Spring-WS client, the simplest way to set the value for **a single call** is:

```java
new SoapActionCallback("urn:example:orders:v1/GetOrder")
```

and pass that callback to `WebServiceTemplate.marshalSendAndReceive(...)`.

**Key takeaway:** SOAPAction describes **the operation intent per the SOAP binding**; it does not prove sender identity, replace the SOAP Body, or automatically grant authorization to the caller.

## 2. Four easily confused concepts

Suppose the contract defines an operation `GetOrder`. There are four distinct pieces of information:

| Concept | Illustrative value | Where it lives | Meaning |
| --- | --- | --- | --- |
| **Endpoint URL** | `https://partner.example.com/ws/orders` | `wsdl:service/wsdl:port/soap:address` or client config | Where requests are sent over HTTP/TLS. |
| **WSDL operation name** | `GetOrder` | `wsdl:portType/wsdl:operation` and `wsdl:binding/wsdl:operation` | Operation name in the contract. |
| **Payload root QName** | `{urn:example:orders:v1}GetOrderRequest` | `wsdl:message/wsdl:part` referencing global XSD element; actual SOAP Body | XML message type sent to the endpoint. |
| **SOAPAction** | `urn:example:orders:v1/GetOrder` | `soap:operation/@soapAction` in WSDL SOAP binding; HTTP header in SOAP 1.1 | Request action indicator at the SOAP/HTTP binding layer. |

These four values are **related but not interchangeable**.

### 2.1. One URL can serve multiple operations

```text
POST https://partner.example.com/ws/orders

GetOrder:
  Payload QName = {urn:example:orders:v1}GetOrderRequest
  SOAPAction    = urn:example:orders:v1/GetOrder

CancelOrder:
  Payload QName = {urn:example:orders:v1}CancelOrderRequest
  SOAPAction    = urn:example:orders:v1/CancelOrder
```

Both operations share **the same URL**. Hence you cannot infer SOAPAction from the trailing `/orders` path segment.

### 2.2. SOAPAction does not have to match the Java method name

A Spring-WS server may declare:

```java
@Endpoint
public class OrdersEndpoint {

    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse handleLookup(
            @RequestPayload GetOrderRequest request) {
        // ...
    }
}
```

The Java method name `handleLookup` does not govern the literal SOAPAction; the exact value must come from the **WSDL/binding and integration agreement**.

### 2.3. SOAPAction and the HTTP `Authorization` header are separate concerns

Any client capable of sending HTTP can set any `SOAPAction` header. It does not prove the caller holds `orders:read` permission. A production SOAP client requires separate configuration for TLS/mTLS, tokens, WS-Security, and server-side authorization.

## 3. Reading actions from WSDL 1.1

### 3.1. Minimal yet structurally complete contract-first WSDL example

The following WSDL uses SOAP 1.1 **document/literal**, with two operations and one service address. The illustrative XSD is inlined under `wsdl:types`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:service:v1"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:service:v1"
    name="OrdersService">

    <wsdl:types>
        <xs:schema
            targetNamespace="urn:example:orders:v1"
            xmlns:ord="urn:example:orders:v1"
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

            <xs:element name="CancelOrderRequest">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="orderId" type="xs:string"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>

            <xs:element name="CancelOrderResponse">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="cancelled" type="xs:boolean"/>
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

    <wsdl:message name="CancelOrderInput">
        <wsdl:part name="parameters" element="ord:CancelOrderRequest"/>
    </wsdl:message>
    <wsdl:message name="CancelOrderOutput">
        <wsdl:part name="parameters" element="ord:CancelOrderResponse"/>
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
                soapAction="urn:example:orders:v1/GetOrder"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>

        <wsdl:operation name="CancelOrder">
            <soap:operation
                soapAction="urn:example:orders:v1/CancelOrder"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrdersService">
        <wsdl:port name="OrdersSoap11Port"
                   binding="tns:OrdersSoap11Binding">
            <soap:address
                location="https://partner.example.com/ws/orders"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

From this file, the client configuration details to read are:

- `wsdl:service/wsdl:port/soap:address/@location`: the **default URL** published by the provider.
- `wsdl:port/@binding`: the **binding** name for that port.
- `wsdl:binding/@type`: references the `portType` listing operations.
- `wsdl:binding/wsdl:operation[@name='GetOrder']/soap:operation/@soapAction`: the **action for calling `GetOrder`**.
- `wsdl:message/wsdl:part/@element`: the XSD element appearing in the SOAP Body, used to construct the JAXB request.

**Note:** Action literals in this binding example were chosen for learning purposes. When integrating with a real partner, **do not substitute** your own naming convention; read from the **WSDL for the exact environment, version, and port**.

### 3.2. Why start from the right `service`/`port`/`binding`?

One WSDL can publish **multiple ports** or **multiple bindings**—for instance, SOAP 1.1, SOAP 1.2, an internal endpoint, and a public endpoint. Never grab the first `soapAction` string in the file and reuse it across all operations.

Workflow:

1. Pick the `wsdl:service` and `wsdl:port` you are calling.
2. Follow the `wsdl:port/@binding` QName to the matching binding.
3. Check whether the binding is SOAP 1.1 or 1.2 and which transport it uses.
4. Locate the matching `wsdl:operation` inside **that binding**.
5. Read `soap:operation/@soapAction`, including empty-string values.
6. Trace the input message → XSD global element to see **which element the JAXB request must represent**.
7. Check security requirements from communication policies / WS-SecurityPolicy rather than guessing from the action.

### 3.3. What changes when the WSDL is dynamically generated?

`DefaultWsdl11Definition` in Spring-WS can generate a WSDL from an XSD and request/response suffix conventions. The published WSDL may **differ** from a handwritten WSDL, especially in operation, action, or binding names.

If a partner requires an **exact** SOAPAction, inspect the **published WSDL**, not just the XSD and Java method names. When strict contract control is needed, consider serving a static WSDL via `SimpleWsdl11Definition` or an approved authoring pipeline.

## 4. SOAP 1.1: what does HTTP `SOAPAction` look like?

The SOAP 1.1 HTTP binding uses the `SOAPAction` request header to signal message intent.

Complete example:

```http
POST /ws/orders HTTP/1.1
Host: partner.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
```

Corresponding SOAP Envelope:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-000042</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

### 4.1. Distinguishing logical value from wire representation

When calling:

```java
new SoapActionCallback("urn:example:orders:v1/GetOrder")
```

pass the **action string** published in the WSDL—do not wrap it with extra `"` characters in the Java string.

SOAP transports serialize the action as a quoted header on the wire:

```http
SOAPAction: "urn:example:orders:v1/GetOrder"
```

The logical value is `urn:example:orders:v1/GetOrder`. Manually passing quotes into the constructor can cause **double quoting** or failed matches on the server/gateway.

### 4.2. Empty `SOAPAction` vs. absent `SOAPAction`

In SOAP 1.1, distinguish semantically:

```http
SOAPAction: "urn:example:orders:v1/GetOrder"
```

```http
SOAPAction: ""
```

```http
SOAPAction:
```

and the case where **no `SOAPAction` header is sent at all**.

Some legacy servers or gateways are sensitive to these variants. If the WSDL specifies `soapAction=""`, do not invent a string from the operation name "for readability"; verify the **exact binding and provider requirements**.

`SoapActionCallback` sets the **action on the SOAP message**. It is not a generic mechanism guaranteeing every empty/absent HTTP header variant serializes identically across all transports. When a partner demands specific wire syntax, test the **actual HTTP request** produced by your chosen sender.

### 4.3. HTTP `SOAPAction` is not a SOAP Header element

`SOAPAction` in the SOAP 1.1 example lives in **HTTP request headers**, not:

```xml
<soap:Header>
    <SOAPAction>urn:example:orders:v1/GetOrder</SOAPAction>
</soap:Header>
```

That XML snippet is **not equivalent** to HTTP `SOAPAction`. Never add a custom `<SOAPAction>` XML header to fix a missing HTTP header error.

## 5. `SoapActionCallback` in Spring Web Services

The class resides at:

```java
org.springframework.ws.soap.client.core.SoapActionCallback
```

It implements:

```java
org.springframework.ws.client.core.WebServiceMessageCallback
```

### 5.1. API concept

```java
import org.springframework.ws.soap.client.core.SoapActionCallback;

SoapActionCallback callback = new SoapActionCallback(
        "urn:example:orders:v1/GetOrder");
```

The callback is invoked by `WebServiceTemplate` while preparing the request message. Conceptually, its core effect equals:

```java
WebServiceMessageCallback callback = message -> {
    SoapMessage soapMessage = (SoapMessage) message;
    soapMessage.setSoapAction(
            "urn:example:orders:v1/GetOrder");
};
```

This equivalent snippet is **illustrative**: it requires importing `WebServiceMessageCallback` and `SoapMessage`, and a message factory creating SOAP messages. Using `SoapActionCallback` avoids manual casts and clarifies intent.

### 5.2. What does the callback change?

- Sets the **SOAP action** on an outgoing `SoapMessage`.
- Does not change the QName of the JAXB payload.
- Does not change the endpoint URI that `WebServiceTemplate` connects to.
- Does not add WS-Security tokens or signatures.
- Does not define a WSDL or validate XSD.
- Does not prove the call has server-side authorization for the operation.
- Does not catch network errors, timeouts, or decode SOAP Faults.

### 5.3. The callback requires a SOAP message

`SoapActionCallback` is designed for `SoapMessage`. If the client uses a `WebServiceMessageFactory` that does not produce SOAP messages or an incompatible transport/message type, do not assume the callback still works.

For SOAP 1.1/1.2, the message factory, SOAP protocol, and sender must all match the real binding.

## 6. Calling directly with `WebServiceTemplate`

### 6.1. Basic example

Suppose you have a `WebServiceTemplate` configured with a JAXB marshaller/unmarshaller:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-000042");

Object reply = webServiceTemplate.marshalSendAndReceive(
        "https://partner.example.com/ws/orders",
        request,
        new SoapActionCallback("urn:example:orders:v1/GetOrder"));

GetOrderResponse response = (GetOrderResponse) reply;
```

Here:

1. First parameter: **endpoint URI** to connect to.
2. Second parameter: **JAXB request payload**.
3. Third parameter: **request callback** invoked to adjust the SOAP message before sending, including the action.
4. `marshalSendAndReceive` returns the unmarshalled Java response object per configuration.
5. If the partner returns a SOAP Fault, transport fails, or the reply has an unexpected type, the call throws or returns a different object; an error-handling policy is required.

### 6.2. Overload using `defaultUri`

If the template already has `defaultUri` configured:

```java
Object reply = webServiceTemplate.marshalSendAndReceive(
        request,
        new SoapActionCallback("urn:example:orders:v1/GetOrder"));
```

This fits when a SOAP client instance calls a single service endpoint. To minimize confusion, keep the URL in a dedicated bean/client and set the action per operation.

### 6.3. Different actions per operation

```java
GetOrderResponse getOrder(String orderId) {
    GetOrderRequest request = new GetOrderRequest();
    request.setOrderId(orderId);

    return (GetOrderResponse) webServiceTemplate
            .marshalSendAndReceive(
                request,
                new SoapActionCallback(GET_ORDER_ACTION));
}

CancelOrderResponse cancelOrder(String orderId) {
    CancelOrderRequest request = new CancelOrderRequest();
    request.setOrderId(orderId);

    return (CancelOrderResponse) webServiceTemplate
            .marshalSendAndReceive(
                request,
                new SoapActionCallback(CANCEL_ORDER_ACTION));
}
```

Both methods illustrate a client holding `webServiceTemplate`, `GET_ORDER_ACTION`, and `CANCEL_ORDER_ACTION`. They share the **same default URI**, yet each call attaches the exact WSDL operation's action.

Never store a mutable `currentSoapAction` field on a singleton client and mutate it before each request; concurrent threads will overwrite it and send the wrong action.

## 7. Building a clean, testable SOAP client

The following example uses Spring Boot/Spring-WS with XSD-generated JAXB classes, dependency injection, and centralized action constants.

### 7.1. Centralizing contract actions

**`OrdersSoapContract.java`**

```java
package com.example.orders.soapclient;

public final class OrdersSoapContract {

    public static final String GET_ORDER_ACTION =
            "urn:example:orders:v1/GetOrder";

    public static final String CANCEL_ORDER_ACTION =
            "urn:example:orders:v1/CancelOrder";

    private OrdersSoapContract() {
    }
}
```

Keeping actions in constants avoids retyping the same URI across methods, yet **never replaces checking the real WSDL**. When the WSDL changes an action, review the diff and update contracts and tests rather than blindly changing strings to make tests pass.

### 7.2. Spring configuration for JAXB and template

**`OrdersSoapClientConfiguration.java`**

```java
package com.example.orders.soapclient;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersSoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();

        // Exact package generated from the partner's XSD/WSDL.
        marshaller.setContextPath(
                "com.example.orders.contract");

        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);

        // Illustrative URL; externalize in configuration for production.
        template.setDefaultUri(
                "https://partner.example.com/ws/orders");

        return template;
    }
}
```

This configuration demonstrates **marshaller + unmarshaller + `defaultUri`**. It does **not** yet configure:

- Connect/read timeouts, connection pooling, or HTTP client senders.
- TLS/mTLS truststores/keystores.
- WS-Security outbound signing/tokens.
- Client interceptors, tracing, and metrics.
- Retries/idempotency, circuit breakers, or exception mapping.
- Proxies or environment-specific endpoint discovery.

These must be added according to enterprise requirements and the chosen message sender stack.

### 7.3. SOAP gateway client using constructor injection

**`OrdersSoapClient.java`**

```java
package com.example.orders.soapclient;

import java.util.Objects;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

import com.example.orders.contract.GetOrderRequest;
import com.example.orders.contract.GetOrderResponse;

import static com.example.orders.soapclient.OrdersSoapContract.GET_ORDER_ACTION;

public final class OrdersSoapClient {

    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = Objects.requireNonNull(template);
    }

    public GetOrderResponse getOrder(String orderId) {
        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);

        Object reply = template.marshalSendAndReceive(
                request,
                new SoapActionCallback(GET_ORDER_ACTION));

        if (reply instanceof GetOrderResponse response) {
            return response;
        }

        throw new IllegalStateException(
                "Unexpected GetOrder SOAP response type");
    }
}
```

Depending on the schema, JAXB/XJC sometimes produces `JAXBElement<GetOrderResponse>` rather than `GetOrderResponse` directly. In that case, unwrap `JAXBElement` or adapt the binding/return type to match actual generated code. **Never alter an XML contract just to satisfy a Java cast.**

### 7.4. Registering the client as a bean

You can add to the configuration:

```java
@Bean
public OrdersSoapClient ordersSoapClient(
        WebServiceTemplate ordersWebServiceTemplate) {
    return new OrdersSoapClient(ordersWebServiceTemplate);
}
```

`OrdersSoapClient` **does not have to** extend `WebServiceGatewaySupport`. If you choose the support class, you call `getWebServiceTemplate()`; callback usage remains identical.

### 7.5. Which layer holds business data?

An application service can consume `OrdersSoapClient` through an `OrderGateway` interface to stay isolated from WSDL/JAXB. Better yet, let it accept domain DTOs/commands and let the SOAP adapter handle JAXB mapping:

```text
Application service
    → OrderGateway (interface)
        → SpringWsOrderGateway (implementation)
            → WebServiceTemplate
            → JAXB generated classes
            → SoapActionCallback(GetOrder/CancelOrder)
```

That way, business unit tests need not send SOAP messages, while SOAP gateway tests focus on **payload + action + Fault/transport**.

## 8. Sequence of how `WebServiceTemplate` executes a call

Conceptual model:

```mermaid
sequenceDiagram
    participant App as Application service
    participant Client as OrdersSoapClient
    participant WST as WebServiceTemplate
    participant CB as SoapActionCallback
    participant Sender as HTTP message sender
    participant Server as SOAP service

    App->>Client: getOrder("ORD-000042")
    Client->>WST: marshalSendAndReceive(request, callback)
    WST->>WST: Create SOAP request, JAXB marshal payload
    WST->>CB: doWithMessage(requestMessage)
    CB->>WST: Set SOAP action on SoapMessage
    WST->>Sender: Prepare/send SOAP request
    Sender->>Server: HTTPS + SOAPAction + Envelope
    Server-->>Sender: SOAP response or SOAP Fault
    Sender-->>WST: WebServiceMessage response
    WST->>WST: Check errors/Fault; unmarshal if appropriate
    WST-->>Client: Object response or exception
    Client-->>App: Domain/response result
```

Exact internal ordering of interceptors, connections, and transport can differ across Spring-WS/message sender versions, yet **the callback must apply to the request message before it is sent**.

### 8.1. Callbacks do not receive HTTP sockets

`SoapActionCallback` does not receive `HttpServletRequest`. It executes on the **SOAP client**, not inside a server `@Endpoint`. Setting the action on `SoapMessage` is translated into appropriate transport metadata by the SOAP message factory and sender.

### 8.2. Do not configure actions by editing the WSDL URL

The URI in `marshalSendAndReceive("https://...", ...)` is the service URL. The callback supplies **operation metadata**. Both can change independently based on configuration and contract.

### 8.3. Never use `SOAPAction` to select private data without authorization

A server may use `@SoapAction` mapping; a client sending the right string still needs authentication and authorization on the operation, tenant, and resource. `SOAPAction` is client-supplied input and can be forged.

## 9. What happens without `SoapActionCallback`?

The answer depends on the message factory, other callbacks, interceptors, and the partner's binding.

When calling:

```java
template.marshalSendAndReceive(request);
```

that call **does not specify an action via a callback**. Never assume Spring-WS automatically fetches the WSDL from the endpoint URL, parses `soap:operation`, and infers the action from the JAXB class or method name.

On the wire, the action may be empty, absent, defaulted by the SOAP message factory, or set by another mechanism. To know for sure, check:

1. Which `WebServiceMessageFactory` builds the request?
2. Does any `ClientInterceptor` or custom callback modify the SOAP action?
3. Is it SOAP 1.1 or SOAP 1.2?
4. Which HTTP message sender is in use?
5. What value does the WSDL/SOAP binding require?
6. What does the actual HTTP request send?

**Unspecified behavior in client configuration is an interoperability risk** when upgrading libraries or switching HTTP senders.

## 10. Server `@SoapAction` and client `SoapActionCallback`

Spring-WS servers provide the annotation:

```java
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@SoapAction("urn:example:orders:v1/GetOrder")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // ...
}
```

`SoapActionAnnotationMethodEndpointMapping` can use the request's action to select the handler method.

On the client side, use:

```java
new SoapActionCallback("urn:example:orders:v1/GetOrder")
```

### 10.1. Never equate "matching action" with "valid payload"

A client might send:

```http
SOAPAction: "urn:example:orders:v1/GetOrder"
```

while the SOAP Body carries:

```xml
<ord:CancelOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-000042</ord:orderId>
</ord:CancelOrderRequest>
```

When a server registers both payload-QName and action mappings, **mapping precedence** affects which method runs. A secure application must detect mismatches rather than silently letting an action bypass validation or authorization.

### 10.2. `@PayloadRoot` still routes by QName

With `@PayloadRoot(namespace=..., localPart=...)`, a server can route solely from the request payload QName. In that case, `SOAPAction` **may not be used by that mapping**, yet gateways or partner systems may still enforce the header per the WSDL.

Hence "my server doesn't need `SOAPAction`" **is not enough to assume partners or gateways don't need it**. The integration contract is decisive.

### 10.3. Choose one consistent policy

If your team owns both client and server:

- Publish exact action literals in the WSDL/binding.
- Ensure `SoapActionCallback` sends the same literal.
- Validate payload QNames against the XSD.
- If using both action-based and payload-based mappings, deliberately test conflicting pairs.
- Never grant permissions solely from action headers.

## 11. Distinguishing `SOAPAction` and WS-Addressing `Action`

Both use the word "Action", causing frequent confusion.

### 11.1. `SOAPAction`

For SOAP 1.1 over HTTP:

```http
SOAPAction: "urn:example:orders:v1/GetOrder"
```

This belongs to the **SOAP HTTP binding**.

### 11.2. WS-Addressing `wsa:Action`

WS-Addressing defines SOAP Headers, for example:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Action soap:mustUnderstand="1">
        urn:example:orders:v1/GetOrder
    </wsa:Action>
    <wsa:To>https://partner.example.com/ws/orders</wsa:To>
</soap:Header>
```

`wsa:Action` lives **inside the SOAP Envelope**. It may accompany `wsa:MessageID`, `wsa:ReplyTo`, or `wsa:FaultTo` depending on the profile.

### 11.3. Spring-WS provides a separate callback for WS-Addressing

In Spring-WS, client-side WS-Addressing uses `org.springframework.ws.soap.addressing.client.ActionCallback` (distinct from `SoapActionCallback`). Exact construction and configuration depend on the WS-Addressing version, endpoint reference, and chosen library.

| Criterion | `SoapActionCallback` | WS-Addressing `ActionCallback` |
| --- | --- | --- |
| Target | SOAP action per SOAP binding/transport. | WS-Addressing header blocks/action. |
| Where visible | SOAP 1.1 HTTP `SOAPAction` or matching SOAP 1.2 metadata. | SOAP Header `wsa:Action`. |
| Used with | `WebServiceTemplate` callback. | `WebServiceTemplate` callback / WS-A infrastructure. |
| Equal to WSDL operation name? | Not required. | Not required. |
| Proof of authorization? | No. | No. |

**Do not set only `SoapActionCallback` and assume `wsa:Action` is present or signed.** If the partner requires both, configure and test both per the WS-Addressing/WS-Security profile.

### 11.4. Must `SOAPAction` and WS-A `Action` be the same string?

Not necessarily, though many profiles require them to be **consistent** or follow a specific rule. If they conflict, a gateway or SOAP node may reject the message. Relying on examples where both happen to match is insufficient; read the WSDL, WS-Addressing metadata, and integration specification.

## 12. SOAP 1.1 and SOAP 1.2: HTTP-layer differences

`SoapActionCallback` sets the **action on the SOAP message**, while wire encoding depends on the SOAP version/binding and sender/message factory implementation.

### 12.1. SOAP 1.1

Envelope namespace:

```text
http://schemas.xmlsoap.org/soap/envelope/
```

HTTP media type is typically:

```http
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
```

### 12.2. SOAP 1.2

Envelope namespace:

```text
http://www.w3.org/2003/05/soap-envelope
```

SOAP 1.2 HTTP binding uses media type `application/soap+xml`, optionally carrying an **`action` parameter**:

```http
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/GetOrder"
```

**Do not** assume the SOAP 1.1 pattern of `text/xml` + `SOAPAction` applies to SOAP 1.2. Servers, frameworks, and gateways may have specific profile behavior; verify against the real system.

### 12.3. Setting the action does not switch the SOAP version

The following **does not turn** a SOAP 1.1 message factory into SOAP 1.2:

```java
new SoapActionCallback("urn:example:orders:v1/GetOrder")
```

To use SOAP 1.2, you need a SOAP 1.2 message factory, Envelope namespace, HTTP Content-Type, WSDL binding, and a SOAP 1.2-capable partner.

### 12.4. Wire testing is mandatory when changing SOAP versions

Verify all of the following together:

- Envelope namespace.
- Actual HTTP Content-Type and action parameter/header.
- `SOAPAction` literal (if applicable).
- WS-Addressing `Action` if required.
- Fault structure (`faultcode/faultstring` vs. `Code/Reason`).
- Client-side message factory and SOAP server binding.
- Security signatures/timestamps when WS-Security is active.

## 13. Combining actions with SOAP Headers or other callbacks

`WebServiceTemplate.marshalSendAndReceive(...)` takes one `WebServiceMessageCallback` for the request. When an operation also needs SOAP Headers, combine them inside a single callback.

### 13.1. Combined callback

```java
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.client.core.SoapActionCallback;

SoapActionCallback action =
        new SoapActionCallback(
                "urn:example:orders:v1/GetOrder");

WebServiceMessageCallback combined = message -> {
    action.doWithMessage(message);

    if (message instanceof SoapMessage soap) {
        // Add contract-defined SOAP Headers using SOAP APIs
        // and controlled marshalling/transformers.
        // Never hand-build fake wsse:Security instead of WSS4J.
    }
};

Object reply = template.marshalSendAndReceive(
        request, combined);
```

This illustrates the callback structure; exact header code depends on header QName/XSD and appropriate APIs. Never hand-write `<wsse:Security>` XML and treat it as signed.

### 13.2. When to use `ClientInterceptor`?

`ClientInterceptor` fits **cross-call** policies such as:

- Tracing, correlation, metrics.
- Adding/checking shared contract SOAP Headers.
- Outbound WS-Security signing and inbound verification when configured properly.
- Controlled request/response logging.
- Policy-driven validation or transformation.

`SoapActionCallback` is ideal for an action **specific to a single operation**. Never force a `ClientInterceptor` to guess the operation by looking for Java method names that do not exist in the SOAP message.

### 13.3. Ordering note with security signing

If the SOAP message is signed with WS-Security and action/WS-A Headers belong to signed parts, header creation and signing order must follow the security profile. Never alter signed XML regions after the signature has been generated.

A unit test asserting only the action string **does not prove** WS-Addressing Headers were signed or mTLS tokens are valid. Test security separately.

## 14. Multiple SOAP operations, one template, and concurrency safety

A `WebServiceTemplate` is typically shared as a Spring bean. That alone **does not mean** every setting on the template or underlying sender can be mutated safely at runtime.

### 14.1. Avoid mutable state for the current action

Anti-pattern:

```java
public class UnsafeOrdersClient {
    private String currentAction; // Mutable shared state!

    public Object invoke(Object request, String action) {
        currentAction = action;

        // Another interceptor reads currentAction to set SOAPAction.
        return template.marshalSendAndReceive(request);
    }
}
```

Two concurrent threads calling `GetOrder` and `CancelOrder` can overwrite `currentAction` and send the wrong header; this is a race condition.

### 14.2. Create the callback locally per request

```java
public Object invoke(Object request, String action) {
    return template.marshalSendAndReceive(
            request, new SoapActionCallback(action));
}
```

This keeps the **action scoped to the request callback** instead of a mutable field. However, **the action must come from a valid operation allowlist**—never let arbitrary caller input switch the action to a sensitive operation.

### 14.3. Action mappings can live in an enum or strategy

```java
enum OrderOperation {
    GET("urn:example:orders:v1/GetOrder"),
    CANCEL("urn:example:orders:v1/CancelOrder");

    private final String soapAction;

    OrderOperation(String soapAction) {
        this.soapAction = soapAction;
    }

    String soapAction() {
        return soapAction;
    }
}
```

When using a generic invoker, bind **operation → request type → expected response type → SOAPAction** together so a mapping bug cannot pair `CancelOrderRequest` with the `GetOrder` action.

## 15. When `SOAPAction` is wrong, where does the error appear?

A request can fail across multiple layers.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| HTTP 404 from gateway | Wrong URL/route. | `defaultUri`, target URI, reverse proxy path. |
| HTTP 415 Unsupported Media Type | SOAP 1.1/1.2 Content-Type or encoding mismatch. | Message factory, wire Content-Type. |
| HTTP 401/403 | Missing/invalid authentication/authorization or gateway policy. | Tokens, mTLS, WS-Security, account permissions; never tweak `SOAPAction` randomly. |
| SOAP Fault "No endpoint mapping" | Action/Payload QName matches no mapping. | WSDL binding, server `@PayloadRoot`/`@SoapAction`, mapping order. |
| SOAP Fault "Action not supported" | Wrong action string, WS-A Action, or SOAP version. | Distinguish HTTP `SOAPAction` from `wsa:Action`. |
| JAXB marshal failure | Wrong generated class/schema/root element. | `@XmlRootElement`, `ObjectFactory`, package, marshaller; **not an action error**. |
| JAXB unmarshal failure | Response QName/type mismatch. | WSDL output message, schema, generated classes. |
| Business SOAP Fault `ORDER_NOT_FOUND` | Service processed operation and found no record. | Fault code/reason/detail; do not assume wrong action. |
| TLS handshake failure | Invalid certificate/truststore/protocol. | Message sender/TLS config, HTTPS tests; do not expect a SOAP Fault. |
| Timeout | Network, server, downstream, or sender config. | Connect/read timeouts, retry/idempotency, and traces. |

### 15.1. Don't see `SOAPAction` in client logs?

A client logger printing only the SOAP Envelope may **omit HTTP headers**, because `SOAPAction` belongs to the transport binding. To inspect it reliably, use:

- Controlled logging at the HTTP sender, gateway, or HTTP mock server.
- Wire capture in an authorized test environment with tokens/credentials masked.
- An HTTP client interceptor if supported by the sender.
- `MockWebServiceServer` tests verifying the action **at the SOAP message level**.

**Never turn on full SOAP Envelope/Authorization header logging in production** just to inspect `SOAPAction`.

### 15.2. Must the client send an action matching the operation name?

No. `GetOrder` is the WSDL operation name, while the literal action might be `urn:company:v1/actions/orderLookup`, `http://example.org/soap/GetOrder`, or empty. Read the binding; never guess.

### 15.3. Partner reports "Action mismatch" even though the client set the exact string?

Check step by step:

1. Is the client calling the **right port/binding/version**, not just the right hostname?
2. Does the partner expect SOAP 1.1 or 1.2?
3. Is the action expected in **HTTP `SOAPAction`** or **WS-A `Action`**?
4. Are there double quotes, case differences, trailing slashes, or whitespace?
5. Is a proxy/gateway rewriting or stripping the header?
6. Does the SOAP Body QName match the operation described by that action?
7. Is HTTP `Content-Type` compatible?
8. Does the server have custom mapping order or an interceptor rejecting it?
9. Is there an actual Fault detail distinguishing security from routing?

## 16. Pure Java unit testing of the callback

The first unit test simply checks that `SoapActionCallback` sets the expected value on `SoapMessage`.

```java
package com.example.orders.soapclient;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.client.core.SoapActionCallback;

class SoapActionCallbackTest {

    @Test
    void setsConfiguredSoapAction() throws Exception {
        SoapMessage message = mock(SoapMessage.class);

        String action = "urn:example:orders:v1/GetOrder";

        new SoapActionCallback(action).doWithMessage(message);

        verify(message).setSoapAction(action);
    }
}
```

Valid conclusions:

- The callback invokes `SoapMessage.setSoapAction(...)` with the exact logical value.
- The test runs fast without a Spring `ApplicationContext` or HTTP server.

**This test does not prove** a real HTTP sender formats the `SOAPAction` header properly, how SOAP 1.2 action parameters serialize, or that the server accepts that action.

## 17. Testing the client with `MockWebServiceServer`

Spring-WS Test provides `MockWebServiceServer`, letting you verify requests created by `WebServiceTemplate` and supply mock responses. This tests the **outbound client**, unlike `MockWebServiceClient` which tests the **server `MessageDispatcher`**.

### 17.1. Test verifying `SOAPAction`

Assuming `OrdersSoapClient`, `WebServiceTemplate`, and JAXB classes are configured as in section 7:

```java
package com.example.orders.soapclient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.soapAction;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;
import com.example.orders.contract.GetOrderResponse;

class OrdersSoapClientTest {

    @Test
    void sendsActionFromWsdlBinding() throws Exception {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.contract");
        marshaller.afterPropertiesSet();

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setDefaultUri(
                "https://partner.example.com/ws/orders");

        MockWebServiceServer server =
                MockWebServiceServer.createServer(template);

        String responseXml = """
            <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-000042</ord:orderId>
                <ord:status>CONFIRMED</ord:status>
            </ord:GetOrderResponse>
            """;

        server.expect(soapAction(
                "urn:example:orders:v1/GetOrder"))
              .andRespond(withPayload(
                      new StringSource(responseXml)));

        OrdersSoapClient client = new OrdersSoapClient(template);

        GetOrderResponse response = client.getOrder("ORD-000042");

        assertEquals("CONFIRMED", response.getStatus());
        server.verify();
    }
}
```

**Code prerequisites:**

- `spring-ws-test`, JUnit Jupiter, JAXB API/runtime, Spring OXM, and a compatible SOAP message factory.
- Import `GetOrderResponse` from the real generated package.
- `Jaxb2Marshaller` initialized after setting context path; JAXB classes carry root elements or wrappers.
- Mock server returns a **valid** payload matching unmarshaller config.
- `OrdersSoapClient` as written in section 7 expects direct `GetOrderResponse` replies; if the generator produces `JAXBElement`, adapt client/test to match actual generated output.

This test verifies **the action stored on the SOAP message**; it does not replace HTTP/TLS integration tests.

### 17.2. Independent payload test

To verify the **JAXB request QName and content**, write a similar test using:

```java
import static org.springframework.ws.test.client.RequestMatchers.payload;

String requestXml = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-000042</ord:orderId>
    </ord:GetOrderRequest>
    """;

server.expect(payload(new StringSource(requestXml)))
      .andRespond(withPayload(new StringSource(responseXml)));
```

This is a **snippet for a separate test**, assuming `server`, `responseXml`, and `marshaller` are initialized as above. Register expectations for **the same request** per your test framework API; avoid accidentally registering two expected requests when the client sends only one message.

### 17.3. Testing when the action is wrong

Write a test expecting SOAPAction `GetOrder` where the client intentionally passes `CancelOrder` and assert the mock server detects the mismatch. Or run an integration test against a stub server enforcing exact headers.

Such negative tests are valuable when refactoring action constants or adding new operations so callbacks are never accidentally reused.

### 17.4. Testing SOAP Fault responses

`MockWebServiceServer` can return SOAP Fault responses matching the client's SOAP version. Verify the client separates **partner SOAP Faults** from **transport exceptions** (timeouts, TLS errors), and when the WSDL defines typed details, verify the client adapter extracts codes per the contract.

Never catch every `Exception` and return an empty `GetOrderResponse`. Default `WebServiceTemplate` behavior uses `SoapFaultMessageResolver` and throws `SoapFaultClientException`; custom message resolvers can change that behavior.

## 18. Checking HTTP `SOAPAction` on the wire

A mock test at the `WebServiceMessage` level does not always verify **actual HTTP header formatting**, proxies, or `Content-Type`. In enterprise integration, run at least one HTTP/HTTPS integration test against a stub or live test server inspecting request headers.

### 18.1. Sample SOAP 1.1 request with `curl`

For authorized test environments:

```bash
curl -i 'https://partner-test.example.com/ws/orders' \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:example:orders:v1/GetOrder"' \
  --data-binary @get-order-envelope.xml
```

`get-order-envelope.xml` is a valid SOAP Envelope prepared by the tester in the test environment; the example does not pre-create it.

Command purpose: manually inspect **HTTP header syntax and WSDL action**. It does not prove `WebServiceTemplate` emits identical headers; to verify the Java client, run the Java client against an HTTP stub or server with controlled logging.

### 18.2. What to verify on the wire

| Property | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Media type | `text/xml` | `application/soap+xml` |
| Action representation | HTTP `SOAPAction` header per binding. | `action` parameter on media type per HTTP binding/profile. |
| WSDL binding | `soap:binding`/`soap:operation`. | SOAP 1.2 binding extension/profile. |
| Fault XML | `faultcode`/`faultstring`. | `Code`/`Reason`. |

**Never conclude "`SoapActionCallback` supports SOAP 1.2" from a `setSoapAction` unit test alone.** Verify the combination of message factory, sender, and wire traffic against a real SOAP 1.2 endpoint.

### 18.3. Partners using HTTPS/mTLS

If TLS/mTLS fails, no HTTP request carrying `SOAPAction` ever reaches the server. Distinguish:

```text
TLS handshake error
  != HTTP 415 / 401 / 403
  != SOAP Fault with action mismatch
  != JAXB marshalling error
```

Check certificates, truststores, keystores, and transport before changing `SOAPAction` strings.

## 19. `SOAPAction`, WS-Security, and trust boundaries

A client sending the right action can still be rejected by security, and conversely a client with a valid WS-Security Header may still lack authorization for the operation.

### 19.1. `SOAPAction` is not authentication proof

A client can send:

```http
SOAPAction: "urn:example:orders:v1/CancelOrder"
```

yet that **never proves** the client is authorized to cancel orders. The server must authenticate the caller and check `order:cancel` on the target order/tenant.

### 19.2. WS-Security and mTLS are separate layers

- **TLS/mTLS** protects the transport channel and optionally authenticates peers at the TLS hop.
- **WS-Security** validates tokens, timestamps, signatures, encryption, and certificate trust at the SOAP message layer.
- **Authorization** checks whether the authenticated principal can invoke the specific operation, tenant, and resource.
- **`SOAPAction`** is **routing/binding metadata**, not a substitute for those three layers.

### 19.3. When action influences security policy selection

If a gateway or SOAP node uses the action to pick a security policy, verify consistency with the payload QName, WS-Addressing Action, and **authenticated/signed** content per profile. Never let a self-declared `SOAPAction` route onto a branch that **skips** WS-Security or uses a weaker truststore.

### 19.4. WS-Addressing signed parts

If a partner requires signing `wsa:Action`/`wsa:To`, setting HTTP `SOAPAction` alone **cannot replace** creating and signing those SOAP Headers. Verify signed parts to prevent tampering and XML Signature Wrapping (where a signature is valid over one XML element while the endpoint processes another).

### 19.5. Safe logging

When debugging actions, log:

```text
operation=GetOrder
soapAction=urn:example:orders:v1/GetOrder
soapVersion=SOAP_11
endpointAlias=orders-partner
result=SOAP_FAULT
correlationId=<server-generated>
```

Never log raw `wsse:Security`, tokens, private keys, signatures, raw SOAP Bodies containing sensitive data, or URLs with credentials. Limit label cardinality if including actions in metrics; emit only normalized operation/action enums.

## 20. Timeouts, retries, and client Fault handling

`SoapActionCallback` only handles **the action**; it does not configure call reliability.

### 20.1. Timeouts

`WebServiceTemplate` delegates HTTP transport to `WebServiceMessageSender`. Connect/read timeouts and connection pooling are configured on the **message sender / HTTP client** matching your Spring-WS version and chosen library.

**Never** try to fix timeouts by changing actions or waiting for callbacks to handle them.

### 20.2. Retries based on business semantics

Read-only `GetOrder` calls are far easier to retry than state-mutating `CancelOrder` calls. If the SOAP client drops while awaiting a response, the partner **may already have executed the operation**.

For write operations:

- Define an idempotency key/request ID in the contract.
- Bind that key to the authenticated caller and business scope.
- Cap retries and apply backoff, tracking processed state.
- Never assume `SOAPAction=CancelOrder` proves the operation was not executed.
- On Faults or timeouts, query state before retrying.

### 20.3. Distinguishing SOAP Faults from transport errors

| Event | Example | How the application should respond |
| --- | --- | --- |
| Business SOAP Fault | `ORDER_NOT_FOUND` in `detail` | Decode typed detail and report to use case. |
| Server-side SOAP Fault | `Server`/`Receiver` | Consult retry policy; never auto-retry writes blindly. |
| HTTP/gateway error without SOAP Envelope | 502/503 or HTML body | Handle transport/proxy error separately and log trace. |
| TLS exception | Invalid certificate/handshake | Fix trust/security config; do not change action. |
| JAXB marshal/unmarshal error | Schema differs from generated model | Check XSD/WSDL/namespace. |
| Action mismatch | Wrong literal or SOAP version/profile | Check WSDL binding, HTTP wire, WS-A Action. |

Design the client adapter to translate infrastructure exceptions into **appropriate application error types** while keeping safe diagnostics internal. Never expose raw SOAP Faults containing sensitive partner details directly to downstream APIs.

## 21. Anti-patterns to avoid

### 21.1. Generating actions from JAXB class names

`GetOrderRequest.class.getSimpleName()` is not equivalent to `soapAction`. The WSDL may specify a completely different URI. Always use the binding's action.

### 21.2. Passing the service URL as the action

`new SoapActionCallback("https://partner.example.com/ws/orders")` is wrong when the WSDL requires `urn:example:orders:v1/GetOrder`. A URL does not necessarily identify the operation.

### 21.3. Manually adding double quotes to the Java string

`new SoapActionCallback("\"urn:example:orders:v1/GetOrder\"")` can produce double quoting on the wire. Pass the **logical value** without surrounding quotes.

### 21.4. Using `SOAPAction` in place of WS-Addressing

An HTTP `SOAPAction` header does not create `wsa:Action`. If the contract requires WS-Addressing, use the proper API/header handling and test it.

### 21.5. Storing the action in a mutable singleton field per request

Invites race conditions across threads. Construct `SoapActionCallback` locally per operation/request.

### 21.6. Catching every SOAP Fault and returning an empty response

Hides error details and tricks the application into assuming success. Decode Faults per contract or throw explicit typed application errors.

### 21.7. Ignoring the SOAP 1.2 message factory/binding

Changing the `SOAPAction` string does not switch the SOAP version. Verify Envelope, Content-Type, and action encoding on the wire.

### 21.8. Assuming `MockWebServiceServer` tests real TLS

It verifies client messages and expectations against a mock transport. Write dedicated integration tests for TLS/mTLS, proxies, HTTP Content-Type, and headers.

### 21.9. Using actions for authorization

`SOAPAction` is not a credential and can be spoofed. Enforce authentication, WS-Security/mTLS, and operation/tenant/resource authorization.

### 21.10. Checking only the action without checking payload QName

A client sending action `GetOrder` with Body `CancelOrderRequest` creates ambiguity, rejections, or misrouting depending on server mappings. Test **action + payload pairs**.

## 22. Contract-first SOAP client integration checklist

- [ ] Identified exact WSDL `service/port/binding` for the target environment/version.
- [ ] Read `soapAction` literal from the **binding operation**, never inferred from operation name or URL.
- [ ] Matched input `wsdl:message/wsdl:part` to global XSD element and JAXB class.
- [ ] Client uses the matching SOAP 1.1/1.2 message factory and HTTP binding.
- [ ] `SoapActionCallback` is passed to every `marshalSendAndReceive(...)` requiring an action.
- [ ] Callback value is the **logical** action URI/string, without manual outer quotes.
- [ ] For empty actions, verified sender wire behavior and partner requirements.
- [ ] Across multiple operations, actions stay paired with the right request/response types without shared mutable state.
- [ ] When WS-Addressing is required, configured and tested `wsa:Action`/`wsa:To` separately.
- [ ] Server/gateway enforces rules for conflicting action and payload QName pairs.
- [ ] Actions are never treated as authentication or authorization proof.
- [ ] Connect/read timeouts and HTTPS/mTLS/truststores match the environment.
- [ ] Outbound/inbound WS-Security configured per policy (if applicable).
- [ ] JAXB runtime, schema version, response mapping, and Fault details match WSDL/XSD.
- [ ] Unit tests for `SoapActionCallback` verify `SoapMessage.setSoapAction(...)`.
- [ ] `MockWebServiceServer` tests verify SOAP action and payload on the client.
- [ ] HTTP/HTTPS integration tests verify wire headers, Content-Type, and action.
- [ ] Negative tests cover missing/wrong actions, action/payload mismatches, SOAP 1.2 mismatches, and security failures.
- [ ] Error handling covers SOAP Faults, transport exceptions, retries, and idempotency for writes.
- [ ] Logging records safe metadata and correlation IDs only, leaking no tokens or PII.
- [ ] When the WSDL version changes, constants are updated and conformance tests re-run with the partner.

## 23. Hands-on exercises with answers

### Exercise 1. Reading `SOAPAction` properly from WSDL

A WSDL defines operation `GetOrder` whose SOAP binding declares `soapAction="urn:partner:orders/lookup"`. Which value should the client use?

**Answer:** `new SoapActionCallback("urn:partner:orders/lookup")`. Do not pass `GetOrder` or invent `urn:.../GetOrder` unless the binding declares it.

### Exercise 2. Distinguishing URI and action

A service publishes URL `https://partner.example.com/ws/orders` and action `urn:partner:GetOrder`. Which argument is the URI in `marshalSendAndReceive(uri, request, callback)`?

**Answer:** `uri` is the service URL `https://partner.example.com/ws/orders`, while the callback holds `urn:partner:GetOrder`. Never swap them.

### Exercise 3. Double quotes

The expected HTTP header is `SOAPAction: "urn:partner:GetOrder"`. Should you add `"` around the action string when constructing the callback?

**Answer:** No. Pass `new SoapActionCallback("urn:partner:GetOrder")`; the message factory/sender handles wire formatting. Test real HTTP requests if the partner is strict about quoting.

### Exercise 4. Multiple operations

`GetOrder` and `CancelOrder` share one URL yet have different actions. Do you need two `WebServiceTemplate` instances just for two actions?

**Answer:** Not necessarily. You can share one template with properly configured marshaller/sender and pass a dedicated callback per operation, avoiding mutable global action state. Split clients/templates along operational boundaries only if security or timeouts differ.

### Exercise 5. Payload root mismatches `SOAPAction`

A client sends Body `GetOrderRequest` with callback `CancelOrder`. Is the server guaranteed to execute `GetOrder`?

**Answer:** No. Depending on server mapping order/config it may route by QName or `SOAPAction`, or a gateway may reject it. Keep action and payload consistent and test conflicting pairs.

### Exercise 6. SOAP 1.2

A client uses a SOAP 1.1 Envelope and `text/xml` yet updates its callback to an action from a SOAP 1.2 binding. Has it switched to SOAP 1.2?

**Answer:** No. You must switch the SOAP message factory, Envelope namespace, Content-Type, and binding, then test with the server. An action string does not change the SOAP version.

### Exercise 7. `SOAPAction` and WS-Addressing

A partner requires `wsa:Action` inside the SOAP Header. The client uses only `SoapActionCallback`. Is that enough?

**Answer:** No. Add WS-Addressing Headers using `ActionCallback` or equivalent, verify namespaces and signed parts, and keep them consistent with `SOAPAction` if the profile demands it.

### Exercise 8. Authentication

A client can send `SOAPAction: "AdminDeleteOrder"`. Does this prove the caller has admin privileges?

**Answer:** No. `SOAPAction` is client-supplied routing metadata. The server must authenticate the principal and authorize the operation/order/tenant independently.

### Exercise 9. `MockWebServiceServer`

The `SoapActionCallback` unit test passes, yet the partner still reports a missing HTTP header. What should you test next?

**Answer:** Run an integration test through a real HTTP/HTTPS sender or stub server inspecting the wire `SOAPAction` header, `Content-Type`, and proxy behavior; `MockWebServiceServer` only checks SOAP messages in memory.

### Exercise 10. Empty action

The WSDL specifies `soapAction=""`. A developer sets `soapAction="GetOrder"` to make it easier to read. Is that valid?

**Answer:** No. Obey the binding and verify how your sender and partner handle empty string vs. empty header vs. omitted header on the wire. Never alter the contract arbitrarily.

### Exercise 11. Faults and timeouts

A `CancelOrder` call drops after the server processes it but before the client receives a response. Should you retry infinitely just because no SOAP Fault arrived?

**Answer:** No. State may already have changed. Use an idempotency key, status lookup, bounded timeout/retry policies, and explicit handling of uncertain outcomes.

### Exercise 12. Reading a multi-binding WSDL

A WSDL contains both SOAP 1.1 and SOAP 1.2 bindings with different actions and endpoints. How do you pick the right action?

**Answer:** Pick the exact `service/port` → `binding` → `operation`, read the action from that binding, align the SOAP version, message factory, and sender with the endpoint, and verify on the wire.

### Exercise 13. XSD changes while action stays constant

A partner bumps the payload namespace from `v1` to `v2` while keeping the same action. Must the client be updated?

**Answer:** Likely yes—regenerate JAXB bindings, update QNames/mappers, WSDL, and contract tests even though the action string stayed constant. A valid `SOAPAction` does not guarantee a valid Body.

### Exercise 14. Where to configure actions

An application invokes ten operations with different actions against one endpoint URL. Should the action live on the `WebServiceTemplate` bean or per call/method?

**Answer:** `WebServiceTemplate` typically holds shared configuration like endpoint URI, marshaller, and sender. Specific actions should be passed **per operation/request** via `SoapActionCallback`, backed by centralized contract constants or a safe mapping.

## 24. Official reference documentation

Check the APIs below against the exact Spring-WS and Spring Boot versions used in your project. Java examples in this lesson follow the Jakarta/JAXB ecosystem and Java 17+ commonly used with Spring-WS 4.x; specific details may differ across major branches.

1. [Spring Web Services Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — client-side `WebServiceTemplate`, SOAP Action, message callbacks, client interceptors, and testing.
2. [SoapActionCallback API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/client/core/SoapActionCallback.html) — constructor with SOAP action and `doWithMessage`.
3. [WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceTemplate.html) — `marshalSendAndReceive` overloads, `defaultUri`, and exception handling.
4. [WebServiceMessageCallback API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceMessageCallback.html) — callback modifying the request message prior to sending.
5. [SoapMessage API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/SoapMessage.html) — `setSoapAction`, SOAP Headers, and SOAP version.
6. [MockWebServiceServer API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/MockWebServiceServer.html) — client-side request/response mocking.
7. [RequestMatchers API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatchers.html) — `soapAction` and `payload` matchers.
8. [ClientInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/support/interceptor/ClientInterceptor.html) — client-side cross-cutting interception.
9. [WS-Addressing ActionCallback API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/addressing/client/ActionCallback.html) — `wsa:Action` SOAP Header and endpoint reference.
10. [W3C WSDL 1.1](https://www.w3.org/TR/wsdl11/) — SOAP binding extension, `soap:operation/@soapAction`, message/portType/binding/service.
11. [W3C SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/) — HTTP binding and `SOAPAction` semantics.
12. [SOAP 1.2 Part 2 — Adjuncts](https://www.w3.org/TR/soap12-part2/) and [RFC 3902: application/soap+xml](https://www.rfc-editor.org/rfc/rfc3902) — media type and `action` parameter.
13. [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — distinguishing authentication/authorization from action routing.

**Example scope:** JAXB types are assumed generated from the illustrative XSD; code blocks do not form a standalone runnable project without generated classes, dependencies, message senders, and a partner servlet/gateway. Callback/message tests are the first step; enterprise interoperability requires verifying live HTTP/TLS/WS-Security and environment-specific WSDLs.

## Summary

**`SoapActionCallback` is the standard Spring-WS client mechanism for attaching a SOAP call's action before `WebServiceTemplate` sends the request.** Always read the action value from the **SOAP binding of the exact WSDL service/port/operation**, never guessing from Java methods, JAXB class names, payload QNames, or endpoint URLs.

Always distinguish **`SOAPAction`** from **WS-Addressing `wsa:Action`**, distinguish **SOAP 1.1 HTTP headers** from **SOAP 1.2 action parameters**, and remember that an action never proves authentication or authorization. A reliable contract-first client needs **XSD-compliant JAXB, WSDL-compliant actions, policy-compliant sender/TLS/WS-Security, both SOAP message and real HTTP wire tests**, plus proper SOAP Fault, timeout, and idempotency handling before production rollout.
