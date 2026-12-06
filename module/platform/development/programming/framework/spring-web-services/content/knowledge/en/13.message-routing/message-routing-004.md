# @SoapAction and SoapActionAnnotationMethodEndpointMapping

In **contract-first** SOAP services, Spring Web Services (Spring-WS) must determine which endpoint method will process an incoming message. Several routing signals exist: the QName of the SOAP Body's root element, the HTTP **SOAPAction** value, or WS-Addressing's `wsa:Action`. This lesson covers **`@SoapAction` and `SoapActionAnnotationMethodEndpointMapping`**: how to declare them, how they work together, how they relate to WSDL, and the mismatches that commonly cause integration failures.

This lesson belongs to the **Message Routing** chapter of the `SPRING_WEB_SERVICES` module. Examples use an order lookup/cancellation service, predefined XSD and WSDL, JAXB classes generated from schema, a Spring-WS endpoint processing the SOAP Body, and a SOAP client sending the exact action. The end of the lesson covers distinguishing action errors from XML/XSD errors, SOAP Faults, interceptors, WS-Security, and enterprise interoperability test cases.

## 1. Two completely different routing questions

When a client sends:

```text
POST https://api.example.com/ws
SOAPAction: "urn:example:orders:v1:GetOrder"
```

with a SOAP Body containing `ord:GetOrderRequest`, intake involves two layers:

1. **HTTP/servlet routing:** `MessageDispatcherServlet` configuration, e.g., mapping `/ws/*`, determines whether the HTTP request enters Spring-WS.
2. **SOAP method routing:** `MessageDispatcher` uses an appropriate `EndpointMapping` to determine which **`@Endpoint` method** is invoked.

`SoapActionAnnotationMethodEndpointMapping` belongs to the **second** layer. It does not create new HTTP URLs and does not alter servlet mapping. With this mechanism, Spring-WS finds the method annotated with `@SoapAction` whose value matches the SOAP message's action.

```mermaid
flowchart TD
    A["HTTP POST /ws + SOAP Envelope"] --> B["MessageDispatcherServlet"]
    B --> C["MessageDispatcher"]
    C --> D{"Selected EndpointMapping"}
    D -->|"SOAPAction"| E["SoapActionAnnotationMethodEndpointMapping"]
    D -->|"Payload QName"| F["PayloadRootAnnotationMethodEndpointMapping"]
    D -->|"WS-Addressing Action"| G["AnnotationActionEndpointMapping if supported"]
    E --> H["@Endpoint method"]
    F --> H
    G --> H
    H --> I["JAXB / application service"]
    I --> J["SOAP response or Fault"]
```

This diagram shows **mechanisms that can be registered**; it does not assert that all three run together or share a fixed priority in every Spring-WS configuration. During a specific dispatch, the framework chooses the matching mapping according to the active endpoint mappings' order and configuration.

## 2. What is SOAPAction and where does it live?

In **SOAP 1.1 over HTTP**, `SOAPAction` is an HTTP request header used to indicate the intent of a SOAP request. For example:

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
```

The action value is a URI whose semantics are defined by the **service contract**. It does not have to point to a real server or an address reachable via HTTP GET. An absolute URI like `https://example.com/actions/GetOrder` or a URN like `urn:example:orders:v1:GetOrder` can be used as long as both sides agree on the exact value.

In **WSDL 1.1 with a SOAP 1.1 binding**, the action can be published in the `soapAction` attribute:

```xml
<wsdl:operation name="GetOrder">
    <soap:operation soapAction="urn:example:orders:v1:GetOrder"/>
    <wsdl:input>
        <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
        <soap:body use="literal"/>
    </wsdl:output>
</wsdl:operation>
```

This snippet is a **fragment** inside `wsdl:binding`, assuming `wsdl` is `http://schemas.xmlsoap.org/wsdl/` and `soap` is `http://schemas.xmlsoap.org/wsdl/soap/`. It is not a complete WSDL.

### Distinguishing action from other names

| Concept | Example | Function |
| --- | --- | --- |
| SOAP endpoint URL | `https://api.example.com/ws` | HTTP address receiving requests |
| SOAPAction | `urn:example:orders:v1:GetOrder` | SOAP request action indicator, used for action-based mapping |
| Payload QName | `{https://example.com/orders/v1}GetOrderRequest` | Identifies the root element in the SOAP Body |
| WSDL operation | `GetOrder` | Operation name described in the WSDL contract |
| Java method | `getOrder` | Server-side implementation of the operation |
| WS-Addressing `wsa:Action` | An action URI inside the SOAP Header | WS-Addressing action field, **different** from HTTP SOAPAction |

These names can be chosen to look similar for readability, but they **must not be conflated**. For instance, `@SoapAction` is not inferred automatically from the Java method name `getOrder`, and a path like `/ws/GetOrder` does not implicitly select that method.

### Missing, empty, and non-empty headers

In SOAP 1.1 you may encounter:

```http
SOAPAction: "urn:example:orders:v1:GetOrder"
SOAPAction: ""
```

Requests may also omit the header completely. These are **different protocol-level cases**. A client sending an empty or missing action will not automatically match `@SoapAction("urn:example:orders:v1:GetOrder")`. If another mapping like `@PayloadRoot` exists, the request may still be handled; the result depends on mapping order configuration.

On the wire, `SOAPAction` values are usually **wrapped in double quotes per SOAP 1.1**; SOAP libraries typically handle quoting and unquoting this header. When testing, distinguish the **logical URI value** from HTTP header syntax, and avoid putting quote characters into the Java annotation when the framework strips quotes.

## 3. Build a consistent XSD/WSDL contract before writing annotations

Suppose an order system has two operations:

| Operation | Request Payload QName | Response Payload QName | SOAPAction |
| --- | --- | --- | --- |
| `GetOrder` | `{https://example.com/orders/v1}GetOrderRequest` | `{https://example.com/orders/v1}GetOrderResponse` | `urn:example:orders:v1:GetOrder` |
| `CancelOrder` | `{https://example.com/orders/v1}CancelOrderRequest` | `{https://example.com/orders/v1}CancelOrderResponse` | `urn:example:orders:v1:CancelOrder` |

An XSD can define the request/response elements as follows:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CancelOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="CancelOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

In WSDL 1.1, each `wsdl:message` references a corresponding global element; `wsdl:portType` declares `GetOrder` and `CancelOrder`; and the SOAP 1.1 `wsdl:binding` publishes the actions:

```xml
<wsdl:binding name="OrdersSoapBinding" type="tns:OrdersPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation soapAction="urn:example:orders:v1:GetOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
    <wsdl:operation name="CancelOrder">
        <soap:operation soapAction="urn:example:orders:v1:CancelOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

The snippet above is a fragment assuming `tns:OrdersPortType` is defined and WSDL/SOAP namespaces are declared. A complete contract also includes `wsdl:definitions`, `wsdl:types`, `wsdl:message`, `wsdl:portType`, and `wsdl:service` with `soap:address`.

**Crucial point:** The `soap:operation/@soapAction` value is an external commitment that server-side `@SoapAction` annotations must follow. Adding `@SoapAction` in Java code **does not automatically update a static WSDL**. If using `DefaultWsdl11Definition` to generate WSDL dynamically, inspect the **actual published WSDL** to confirm actions reflect the contract rather than inferring from endpoint annotations.

## 4. Writing endpoints with `@SoapAction`

The annotation lives in the Spring-WS package:

```java
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;
```

An endpoint using action as the routing key can be implemented as:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@Endpoint
public class OrdersActionEndpoint {
    public static final String GET_ORDER_ACTION =
            "urn:example:orders:v1:GetOrder";
    public static final String CANCEL_ORDER_ACTION =
            "urn:example:orders:v1:CancelOrder";

    @SoapAction(GET_ORDER_ACTION)
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        GetOrderResponse result = new GetOrderResponse();
        // Illustrative example: in a real project, call an application service.
        result.setStatus("PAID");
        return result;
    }

    @SoapAction(CANCEL_ORDER_ACTION)
    @ResponsePayload
    public CancelOrderResponse cancelOrder(
            @RequestPayload CancelOrderRequest request) {
        CancelOrderResponse result = new CancelOrderResponse();
        result.setAccepted(true);
        return result;
    }
}
```

This example assumes the four request/response classes are **generated by JAXB/XJC from an XSD with global elements and anonymous complex types** as in section 3, and that Spring-WS has suitable argument resolvers/return-value handlers for JAXB. With XSDs using named complex types, `JAXBElement` and `ObjectFactory` may be needed instead of direct marshalling. Values `PAID` and `true` only illustrate routing, not real business logic.

Note:

- `@Endpoint` marks the class as an endpoint bean when Spring component-scans it.
- `@SoapAction(GET_ORDER_ACTION)` declares the action leading to `getOrder`.
- `@RequestPayload` converts the incoming XML payload into `GetOrderRequest`.
- `@ResponsePayload` turns the return value into the SOAP response payload.
- `GET_ORDER_ACTION` is a `static final String` constant initialized with a literal, making it valid for Java annotation values.

Notice that **`@SoapAction` does not automatically check the request's QName or XSD**. If a client intentionally sends `CancelOrderRequest` with the `GetOrder` action, action mapping may pick `getOrder`; JAXB unmarshalling or validation may then reject the payload. Never treat the action as proof that the message actually belongs to the expected operation or is authenticated.

## 5. What does `SoapActionAnnotationMethodEndpointMapping` do?

The class name explains the mechanism:

```text
SoapActionAnnotationMethodEndpointMapping
        ├── Scans @Endpoint methods annotated with @SoapAction
        ├── Registers mappings: action URI -> endpoint method
        └── On incoming SOAP message, reads SOAPAction and finds matching method
```

This class belongs to the **`EndpointMapping`** family and handles mapping based on the SOAP message's action. It is not:

- a Java method to invoke HTTP endpoints;
- a JAXB/XML converter;
- a schema validator;
- a SOAP Fault resolver;
- a security or action-authentication tool;
- a component that generates `soapAction` in WSDL.

In standard annotation-based configurations, `@EnableWs` enables the required endpoint infrastructure, including supported Spring-WS mapping annotations such as `@SoapAction`. With Spring Boot, whether a starter or custom beans configure specific mappings depends on version and integration style. Never add a duplicate manual mapping for one already provided by `@EnableWs` merely because you suspect the annotation isn't working.

Example servlet setup (abbreviated) in a Spring Boot app with Spring-WS:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
@EnableWs
public class SoapServerConfiguration {
    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
    messageDispatcherServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

This snippet illustrates servlet registration alongside `@EnableWs`; `OrdersActionEndpoint` still must be component-scanned and JAXB adapters must be ready. If the Spring Boot starter already auto-configures a servlet, pick **one** registration approach to avoid duplicate mappings. External URLs also depend on port, context path, and reverse proxies.

### Never guess priority order between mappings

Spring-WS may have multiple endpoint mappings: based on `@SoapAction`, `@PayloadRoot`, WS-Addressing, or custom mappings. The infrastructure typically evaluates mappings in **configured order**, picking the first mapping that resolves an endpoint. This order can be influenced by `Ordered`/`order`, configuration, and framework version.

Therefore, never assume "`@SoapAction` always beats `@PayloadRoot`" or vice versa in every project. If the same SOAP message can match **two different methods** via two mappings, treat that as a design risk; test the actual ordering and avoid ambiguous routing.

## 6. Real HTTP requests and how actions are recognized

With SOAP 1.1, an order lookup request may look like:

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
```

Body:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

With the server registered on `/ws/*`, `SOAPAction` matching `GET_ORDER_ACTION`, and matching JAXB bindings, `getOrder` can produce:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:status>PAID</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

**Note:** the response might use prefix `ns2` instead of `ord`. The QName is what matters; XML prefixes are not a fixed contract.

### Testing with curl

Assuming the full Envelope is saved in `get-order.xml` and the local app listens on `http://localhost:8080/ws` with no context path:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order.xml
```

This is a **reference command**, not captured execution output. On Windows PowerShell, call `curl.exe` to use the curl binary rather than the older PowerShell alias.

For another operation, changing only the HTTP header is **not enough to form a valid request** if the WSDL requires a different payload. For example, `CancelOrder` needs both:

```http
SOAPAction: "urn:example:orders:v1:CancelOrder"
```

and a SOAP Body with root `ord:CancelOrderRequest`. In contract-first design, clients should generate requests from the XSD/WSDL rather than manually swapping only the action.

## 7. Sending SOAPAction from a Spring-WS client

With `WebServiceTemplate`, Spring-WS provides `SoapActionCallback` to set the `SOAPAction` on outgoing SOAP messages:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersSoapClient {
    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(GetOrderRequest request) {
        return template.marshalSendAndReceive(
                "https://api.example.com/ws",
                request,
                new SoapActionCallback(
                        "urn:example:orders:v1:GetOrder"));
    }
}
```

This snippet assumes `WebServiceTemplate` has a **contract-compliant JAXB marshaller/unmarshaller** and `GetOrderRequest` has the right root element mapping. If XJC generates a `JAXBElement`, pass the wrapper object with the right QName created by `ObjectFactory`. The actual return value may be a JAXB object or `JAXBElement` and should be checked/cast to the generated model rather than left as raw `Object` in a full application.

A `SoapActionCallback` only supplies the **action** for the message; it does not:

- fix the QName of a JAXB request;
- auto-generate XSD-valid XML;
- set WS-Addressing `wsa:Action` in the SOAP Header;
- sign the SOAP Body or configure WS-Security certificates;
- automatically update the target URL from `soap:address`.

When sending directly via `WebServiceTemplate`'s `sendSourceAndReceive...` methods, a similar callback can set the action, while ensuring the `Source` is valid payload XML and streams remain open.

## 8. `@SoapAction` vs. `@PayloadRoot`: which strategy to pick?

The two annotations drive **different lookup keys**:

```java
// Route by logical HTTP SOAPAction.
@SoapAction("urn:example:orders:v1:GetOrder")
@ResponsePayload
public GetOrderResponse byAction(
        @RequestPayload GetOrderRequest request) { /* ... */ }
```

```java
// Route by payload root QName.
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse byPayload(
        @RequestPayload GetOrderRequest request) { /* ... */ }
```

These are **isolated signature illustrations**: place them inside `@Endpoint` and implement response logic. **Do not register both methods like this simultaneously in the same application just to compare**, because one message can match both action and payload root, making behavior dependent on mapping order.

| Criterion | Routing with `@SoapAction` | Routing with `@PayloadRoot` |
| --- | --- | --- |
| Method selection key | SOAP message's Action URI | Root element QName in SOAP Body |
| WSDL relationship | `soap:operation/@soapAction` in SOAP binding | Input message global element in XSD |
| When action is missing | May fail to match; depends on other mappings | Can still match if payload root is right |
| Distinguishing ops sharing a payload QName | Useful when actions differ and contract allows | Cannot distinguish if QNames are identical |
| Risks | Action diverges from WSDL, client sends empty, proxy/client header bugs | Namespace/localPart diverges from schema, duplicate QNames across handlers |
| Security/validation | Does not replace XSD checks or authentication | Also does not replace XSD checks or authentication |

In many document/literal services, the request QName is the natural routing signal because it ties directly to XSD global elements. However, some contracts and integrations mandate `SOAPAction`; using `@SoapAction` makes that convention explicit. Choose the strategy based on **the WSDL and partner profile**, not per-method preference.

### When one method has both annotations

You may see code placing both `@PayloadRoot` and `@SoapAction` on the same method. That does not automatically force Spring-WS to check **both** conditions simultaneously as a logical AND. They are processed by separate mappings. If you need a policy requiring "action must match **and** payload QName must match," add an explicit **consistency check** via an interceptor/validator or custom endpoint mapping, and test real behavior.

Never annotate both and assume a request failing one condition will always be blocked: one mapping may already select the handler before the other is even consulted.

## 9. SOAP 1.2 and WS-Addressing: three easily confused action types

### SOAP 1.1: HTTP SOAPAction

Common in WSDL 1.1 SOAP 1.1 bindings:

```http
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
```

### SOAP 1.2: media type `action` parameter

The SOAP 1.2 HTTP binding uses media type `application/soap+xml`; the action can appear as the `action` parameter:

```http
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1:GetOrder"
```

This is **not** SOAP 1.1's HTTP `SOAPAction` header model. How Spring-WS extracts/maps the `action` parameter depends on the `WebServiceMessageFactory`, SOAP version, and implementation; test `@SoapAction` on real **SOAP 1.2** traffic if your integration profile requires it. Do not assume switching the Envelope namespace alone suffices.

### WS-Addressing: `wsa:Action` in the SOAP Header

When WS-Addressing is used, the action lives inside the SOAP Header. Illustrative example:

```xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:GetOrder
</wsa:Action>
```

WS-Addressing also involves related headers/policies such as `To`, `MessageID`, and reply mechanics. Spring-WS provides separate endpoint mappings/annotations for WS-Addressing where supported, such as `AnnotationActionEndpointMapping` and `@Action`. Never confuse that `@Action` with `@SoapAction`.

| Action | Location | Mechanism to Inspect |
| --- | --- | --- |
| SOAP 1.1 `SOAPAction` | HTTP header | `@SoapAction`, `SoapActionAnnotationMethodEndpointMapping` |
| SOAP 1.2 media type `action` | `Content-Type` parameter | Corresponding SOAP 1.2 HTTP binding/message factory |
| WS-Addressing `wsa:Action` | SOAP Header | WS-Addressing endpoint mapping and policy |

Some integration standards/profiles require actions in multiple places to be **consistent**. However, that consistency is a rule of the active binding/profile, not an automatic consequence of adding `@SoapAction`.

## 10. Right action, wrong payload: routing is not validation

Suppose the client sends the header:

```http
SOAPAction: "urn:example:orders:v1:GetOrder"
```

yet the Body contains:

```xml
<ord:CancelOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>42</ord:orderId>
</ord:CancelOrderRequest>
```

Action-based mapping can select `getOrder`, yet **the XML payload is not `GetOrderRequest`**. Different outcomes may occur depending on configuration:

- The JAXB argument resolver fails to unmarshal the payload into the expected type and throws an error.
- Schema validation may confirm `CancelOrderRequest` is itself a valid global element, yet **fail to catch the mismatch between operation and action** if the shared schema allows both elements.
- If the adapter matches XML loosely or the method takes `Source`, business code could receive the wrong payload with no automatic error.

To enforce **operation/action/payload consistency**, check all three: the contract action value, the expected payload QName, and the request XSD. For strict control, an interceptor or processing layer should reject invalid combinations before business execution.

**Never use `SOAPAction` as an authentication/authorization mechanism.** Clients can send any action value they choose. `SOAPAction` is a routing hint, not proof of identity or permissions. Use TLS, authentication, authorization, and WS-Security whenever an operation touches sensitive data; for instance, cancelling an order must verify the caller's permissions, not just the `CancelOrder` header.

### How can validators and interceptors help?

- `PayloadValidatingInterceptor`: validates payload shape against XSD (request and/or response).
- Business-policy interceptor: can cross-check action against the expected QName and log errors safely.
- WS-Security interceptor: verifies tokens, signatures, timestamps/certificates per policy; does not replace contract action/QName checks.
- Exception resolvers: translate appropriate contract/business errors into SOAP Faults; do not assume all routing errors share the same fault code across versions.

When using XML Signatures, ensure the processed payload is the exact payload that was verified. Altering the SOAP Body after signature verification can defeat protection and skew authorized data.

## 11. Error symptoms and SOAP Fault classification

| Symptom | Where to Look First | Explanation and Next Step |
| --- | --- | --- |
| HTTP `404` before SOAP processing | Servlet URL mapping/context path/gateway | Request may never reach Spring-WS; unrelated to `@SoapAction` |
| WSDL GET works, POST misses endpoint | `soap:address` URL/HTTP method/TLS | Fetching the contract and POSTing operations are separate paths |
| "No endpoint mapping found" | `SOAPAction`, QName, mapping registration/order | No mapping claimed the message; inspect the actual received action |
| Empty `SOAPAction` header | Client callback, WSDL action, SOAP version | An empty action does not match a non-empty URI annotation |
| Right action, JAXB unmarshal fails | Body QName and generated JAXB classes | Action picked the method, but payload may be wrong |
| Header and payload both right, response fails | Application service, JAXB response, XSD | Stop tweaking routing once the method already ran |
| Different method runs across deploys | Mapping order/custom mappings/duplicate actions | Ambiguous handlers or altered mapping configuration |
| SOAP 1.2 client fails action match | SOAP 1.2 message factory/content-type | Do not apply SOAP 1.1 `SOAPAction` header rules |
| `wsa:Action` present, no `SOAPAction` | WS-Addressing mapping/policy | Different fields; confirm which profile is active |
| Request rejected before endpoint despite right action | TLS/filters/WS-Security/schema interceptor | Routing does not substitute for security/validation |
| SOAP Fault `Client`/`Sender` | Client XML, contract, or action policy error | Client must fix request; exact code depends on framework |
| SOAP Fault `Server`/`Receiver` | Internal/server response error | Do not blame client just because action was valid |

A request that finds no endpoint may yield a SOAP Fault, dispatch error, or HTTP status depending on message factory, resolvers, servlet, and configuration. Avoid **hard-coding one single HTTP status/faultcode** as the signature of an action mismatch unless your system explicitly standardizes that error contract.

### Sequential diagnostic strategy

1. **Capture the final URL** the client POSTs to; rule out context path/HTTP filter bugs.
2. **Verify SOAP version and `Content-Type`**; do not compare SOAP 1.1 and SOAP 1.2 identically.
3. **Read the actual action** at the processed transport/message layer; avoid recklessly logging sensitive SOAP Headers.
4. **Cross-check the WSDL action** (`soap:operation/@soapAction`) against server `@SoapAction` and what the client sent.
5. **Inspect registered `EndpointMapping` beans**, their order, and interactions with `@PayloadRoot` or WS-Addressing.
6. **Confirm SOAP Body QName** and active schema match the expected operation.
7. **Inspect JAXB/OXM, interceptors, and Faults** once you know the method was selected; fix the right layer instead of randomly altering actions.

## 12. Testing the client: prove SOAPAction is actually sent

A unit test calling `OrdersActionEndpoint#getOrder(...)` directly **does not test SOAPAction mapping**. You must send a SOAP message through Spring-WS message dispatch or over HTTP transport.

Useful testing layers:

| Layer | Tool / Approach | What It Verifies |
| --- | --- | --- |
| JAXB/XSD | XJC, JAXP Validator, marshal/unmarshal tests | Payload QName and data types match the contract |
| Client template | `MockWebServiceServer` with `WebServiceTemplate` | Client requests actually carry the right action and payload |
| Endpoint dispatch | `MockWebServiceClient` / Spring-WS integration tests | Header/action and QName route to the right method |
| HTTP integration | Curl or SOAP client generated from real WSDL | HTTP headers, proxy, SOAP version, URL, action, SOAP Faults |
| Interoperability | Java/.NET/partner client generated from WSDL | Action and payload do not depend on server-specific tooling |

With `MockWebServiceServer`, set expectations checking both **SOAPAction** and **payload** on outgoing requests, then return a sample XML response. When testing endpoints, ensure the test's message creator **sets the action** on the SOAP message; calling `withPayload(...)` alone may be insufficient when an endpoint routes strictly by action. Exact test request/callback builders depend on your Spring-WS Test version.

For HTTP integration, send sequentially:

- `GetOrder` request with right action and right payload.
- Same payload with missing action.
- Same payload with empty action.
- Same payload with action swapped to `CancelOrder`'s action.
- Right action with payload root swapped to a different QName.

Assertions should confirm **which method actually ran**, not merely HTTP `200` or an arbitrary SOAP Fault. If the environment has a `@PayloadRoot` fallback, a missing action might still invoke the right method—confirm whether that is **intentional, tested behavior** or a contract loophole to close.

## 13. Detailed test matrix for `@SoapAction`

| Case ID | SOAPAction / SOAP Body | What to Verify |
| --- | --- | --- |
| A01 | Right `GetOrder` action + `GetOrderRequest` | `getOrder` runs; response matches XSD |
| A02 | Right `CancelOrder` action + `CancelOrderRequest` | `cancelOrder` runs; response matches XSD |
| A03 | Missing `SOAPAction` + `GetOrderRequest` | Fallback mapping behaves strictly as agreed in config |
| A04 | `SOAPAction: ""` + `GetOrderRequest` | Not treated as `GetOrder` action; verify fallback if any |
| A05 | Wrong-case action | Not treated as equal to the canonical action URI |
| A06 | `CancelOrder` action + `GetOrderRequest` | Blocked for action/payload mismatch per policy |
| A07 | `GetOrder` action + `CancelOrderRequest` | Blocked before business logic via consistency check |
| A08 | Right action, wrong-namespace root | Not processed as a valid operation request |
| A09 | Right action, request missing `orderId` | Rejected by XSD validation/JAXB |
| A10 | Two endpoint methods with same action | Ambiguous/conflicting configuration detected |
| A11 | `@PayloadRoot` on another method with same payload QName | Mapping priority verified or conflict eliminated |
| A12 | WSDL action differs from annotation | Contract test fails before release |
| A13 | Client uses `SoapActionCallback` | Wire/request test observes the exact URI set |
| A14 | SOAP 1.2 with `application/soap+xml; action=...` | Passes only when message factory/mapping handles the profile properly |
| A15 | Only `wsa:Action`, no SOAP 1.1 `SOAPAction` | Behavior of WS-Addressing mapping tested |
| A16 | Right `SOAPAction`, invalid token/signature | Rejected by security policy; business logic never runs |
| A17 | Right `SOAPAction`, nonexistent order | Returns business fault, not mistaken for routing error |
| A18 | Wrong servlet path URL | Fails at HTTP routing before SOAP mapping |
| A19 | Reverse proxy alters/strips header | Detect difference between client-sent and server-received action |
| A20 | Client regenerated from published WSDL | Sends right action and payload for every operation |

In cases A06/A07, **detecting mismatches before business logic** requires an explicit policy/validator when using action-based routing; never assume JAXB or XSD compares `SOAPAction` against QName automatically. Tests must verify **explicitly configured** behavior rather than merely asserting "some SOAP fault."

With SOAP 1.1 and proxies/API gateways, measure both sides: the action emitted by the client and the action actually received by the server. Never inspect only the request body in client tests and assume the header is right too.

## 14. Versioning and sustainable action policies

`SOAPAction` is part of the external integration contract. When evolving the contract:

| Change | Risk |
| --- | --- |
| Change `SOAPAction` URI while keeping old WSDL/XSD | Existing clients keep sending the old action and fail to route |
| Change annotation action but forget WSDL | Clients generated from WSDL still send the old URI |
| Change request QName while keeping action | Action mapping may select the handler, then JAXB/schema rejects the request |
| Add an operation sharing the same action URI | Creates ambiguous mapping or requires another differentiator |
| Switch SOAP 1.1 to SOAP 1.2 | Header/media type and message factory change |
| Enable WS-Addressing in a new profile | Must manage relationship between `wsa:Action`, `SOAPAction`, and policy |
| Route service behind a new gateway | May alter how HTTP headers are forwarded or rewritten |

Practical recommendations:

1. **Publish action URIs in WSDL and contract docs** alongside request/response QNames.
2. **Centralize action constants** in one controlled place for server/client configs, while still verifying against the published WSDL.
3. **Do not use action as versioning instead of namespaces**: manage XSD/WSDL versions and actions together rather than hiding breaking changes.
4. **Never blindly fall back** from an unrecognized action to a "default" method that could trigger dangerous operations.
5. **Test old and new clients** within one compatibility strategy. If changing an action is unavoidable, provide a migration plan or explicitly versioned endpoints/operations.
6. **Keep logs safe**: record action URI, payload QName, selected operation, and correlation ID; never log tokens, signatures, or sensitive SOAP data.

An action URI does not need to change every time a Java package is refactored. If the wire schema/operation stays unchanged, renaming JAXB classes or Spring service methods is **no reason** to change partner-facing actions.

## 15. Applied exercise: diagnosing when a client omits SOAPAction

**Scenario:** The server has `@SoapAction("urn:example:orders:v1:CancelOrder")` on `cancelOrder`. A hand-written client sends a SOAP Envelope with root `CancelOrderRequest`, but omits the `SOAPAction` header. One test environment returns an endpoint-not-found error; another environment cancels the order successfully.

**Question:** Why can the two environments behave differently, and how should this be fixed?

**Analysis:**

1. The first environment may have only action-based mapping for this method. Missing the action leaves `SoapActionAnnotationMethodEndpointMapping` with no matching lookup key.
2. The second environment may also have `@PayloadRoot` or another custom mapping matching `CancelOrderRequest`. Without an action, the framework still picks the method by QName.
3. Check the **WSDL `soap:operation/@soapAction`** and the client. If the contract mandates an action, the client should use `SoapActionCallback` or configure its client generator to send the exact URI.
4. If the server is expected to accept only requests with the right action, design an explicit mechanism to **require/verify the action** instead of relying on default `EndpointMapping` ordering.
5. Before going to production, test right, missing, empty, and wrong actions; confirm cancellation never executes outside authorized cases.
6. Regardless of whether the action is right or missing, cancelling an order still requires **authentication, authorization, schema validation, and business state checks**.

**Key takeaway:** a request with a valid payload is not guaranteed to route under action-based mapping, and a request routed by a valid action is not guaranteed to have valid data or authorization.

## 16. Checklist when using `@SoapAction` in Spring-WS

1. **Have you confirmed SOAP 1.1/1.2 and which WSDL binding the service uses?** Never mix HTTP `SOAPAction` with SOAP 1.2 media type `action` by default.
2. **Are action URIs published consistently** across `soap:operation/@soapAction`, `@SoapAction`, and SOAP clients?
3. **Is `@Endpoint` component-scanned** and is endpoint mapping infrastructure from `@EnableWs`/equivalent config active?
4. **Is `SoapActionAnnotationMethodEndpointMapping` registered properly** without being accidentally shadowed by custom mappings?
5. **Are no two methods claiming the same action**, or is disambiguation explicitly designed and tested?
6. **Is behavior on missing/empty/wrong actions** explicitly specified and tested rather than left to accidental fallback?
7. **Do `@SoapAction` and `@PayloadRoot` avoid conflicting**; if both must hold, is there a separate consistency check?
8. **Do request QNames/namespaces match the XSD**, and are JAXB/`Source` parameters supported by adapters?
9. **Does `SoapActionCallback` or the client generator actually send the exact action** declared in the published WSDL?
10. **Is WS-Addressing `wsa:Action` distinguished** from `SOAPAction` and checked for consistency if required by profile?
11. **Are XSD validation, SOAP Faults, and WS-Security aligned with policy**, never trusting action as authorization proof?
12. **Have HTTP transport, endpoint dispatch, and partner interoperability been tested**, including reverse-proxy header bugs?
13. **Is every action change managed as a contract change**, not merely editing one Java constant on the server?

**Conclusion:** `@SoapAction` maps an action URI to an endpoint method, while `SoapActionAnnotationMethodEndpointMapping` is the Spring-WS component that resolves and selects the method by action. They do not replace servlet URL mapping, XSD/WSDL QNames, validation, or security. A reliable contract-first SOAP service keeps actions synchronized across **WSDL, client, and server**, understands their relationship with `@PayloadRoot`/WS-Addressing, and tests right, missing, empty, and mismatched actions before cross-system integration.
