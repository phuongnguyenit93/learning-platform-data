# Distinguishing Spring-WS from Spring MVC, REST, and WebSocket

When building Java applications, the four names **Spring Web Services (Spring-WS)**, **Spring MVC**, **REST**, and **WebSocket** often appear together. However, they are not four directly competing frameworks: Spring-WS and Spring MVC are components within the Spring ecosystem; REST is an architectural style; and WebSocket is a bidirectional communication protocol. Distinguishing them at the right level helps you choose the appropriate integration approach, contract design, and testing strategy.

In the **SPRING_WEB_SERVICES** module, the focus is on building **contract-first SOAP services**: starting from XSD/WSDL, mapping XML data with JAXB, implementing endpoints and SOAP clients, handling SOAP Faults, interceptors, XML/WS-Security, certificates, and interoperability testing with enterprise systems. The remaining technologies serve as points of comparison to determine when Spring-WS is genuinely needed.

## 1. Four concepts sit at different levels

| Concept | Nature | Primary purpose |
| --- | --- | --- |
| **Spring-WS** | Framework supporting SOAP/XML message-based web services | Publishes and consumes SOAP services with XSD/WSDL contracts, handling SOAP headers, SOAP Faults, and WS-* requirements |
| **Spring MVC** | Web framework based on the Servlet MVC model | Handles HTTP requests/responses, builds web pages or HTTP APIs, often used with `@RestController` |
| **REST** | Architectural style for distributed systems | Organizes interfaces around resources, methods, and HTTP semantics when implemented over HTTP |
| **WebSocket** | Communication protocol following an HTTP handshake | Maintains a connection so client and server can exchange bidirectional messages in real time |

Points to remember:

- **Spring MVC can be used to build REST APIs**, yet the two names are not synonymous. A controller returning HTML, serving file downloads, or handling forms also belongs to Spring MVC, and is not necessarily REST.
- **REST does not mandate JSON**. A REST API can return XML or other formats. JSON is a popular choice, not a defining requirement of REST.
- **SOAP is not synonymous with Spring-WS**. SOAP is a messaging protocol; Spring-WS is one way to implement and consume SOAP in Spring.
- **WebSocket is neither SOAP nor REST**. It addresses long-lived bidirectional connections, whereas SOAP and REST describe message styles or service interfaces.

### Comparison by implementation aspect

| Aspect | Spring-WS / SOAP | Spring MVC (commonly for REST APIs) | Spring WebSocket |
| --- | --- | --- | --- |
| Server entry point | `MessageDispatcherServlet`, `@Endpoint` | `DispatcherServlet`, `@Controller` / `@RestController` | WebSocket handler or STOMP message handler |
| Routing mechanism | QName of the XML payload, SOAP action, or supported mapping mechanisms | HTTP path, method, headers, parameters... | Connection path; then per-message routing if using STOMP |
| Common exchange format | SOAP Envelope containing XML; usually request/response | HTTP request/response with JSON, XML, HTML... | Text/binary frames over an open connection |
| Contract | XSD + WSDL at the center; usually designed before code | HTTP API; may be specified with OpenAPI, not mandatory | Message format agreement; no default WSDL |
| Error representation | SOAP Fault, paired with HTTP status depending on binding | HTTP status with response body | Application error message and/or connection close code |
| Typical security | TLS and optionally WS-Security: signing, message encryption, tokens, certificates | TLS, HTTP auth/authz mechanisms, OAuth2/JWT... | TLS (`wss://`), connection authentication, and message authorization |
| Typical use case | Enterprise system integration with SOAP contracts, WS-* requirements | Web apps and resource APIs | Chat, notifications, live-updating dashboards |

These are **common patterns**, not absolute limits: SOAP can run over transports other than HTTP; Spring MVC can accept XML; and WebSocket can carry JSON or binary data.

## 2. What problem does Spring-WS solve?

Suppose an order management system must integrate with an insurance partner. The partner requires `GetOrder` and `SubmitClaim` operations, requests and responses must conform to a specific XML Schema, business errors must be SOAP Faults, and messages must be signed with certificates. Creating an HTTP endpoint that merely returns JSON will not satisfy the agreed contract.

**Spring-WS targets XML messages and contracts.** The common workflow is **contract-first**:

1. Design the **XSD** to define namespaces, elements, data types, and request/response constraints.
2. Publish the **WSDL** to describe operations, messages, bindings, and service addresses; you can use a static WSDL or configure WSDL generation from XSD.
3. Generate or prepare **JAXB** classes corresponding to the XSD; Java classes are the programmatic representation of the XML contract.
4. Write a Spring-WS endpoint to process the **SOAP Body**; add header handling, SOAP Faults, interceptors, and WS-Security as needed.
5. Use a SOAP client to send the proper Envelope and test interoperability against the real system.

Typical flow when SOAP runs over HTTP:

~~~mermaid
flowchart LR
    A["SOAP client<br/>JAXB / WebServiceTemplate"] -->|SOAP Envelope over HTTPS| B["MessageDispatcherServlet"]
    B --> C["MessageDispatcher<br/>Endpoint mapping"]
    C --> D["@Endpoint<br/>@PayloadRoot"]
    D --> E["Business service"]
    E --> D
    D -->|Response payload| C
    C -->|SOAP Response or Fault| A
~~~

`MessageDispatcherServlet` receives requests at the configured servlet URL. `MessageDispatcher` and endpoint mappings locate the handler method for the message. This is the **Spring-WS** pipeline, distinct from **Spring MVC**'s `DispatcherServlet` and controller selection mechanism.

### 2.1. XSD is the data contract, not Java classes

Abbreviated example for an order status lookup operation:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           xmlns:tns="https://example.org/orders/v1"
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
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Under this contract, the body of a SOAP 1.1 request can look like:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>O-1024</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
~~~

The namespace and XML element name identify the message; replacing prefix `ord` with another prefix remains valid as long as the namespace URI stays intact. Conversely, changing `https://example.org/orders/v1` or `GetOrderRequest` can prevent the endpoint from matching or cause the payload to fail schema validation.

**WSDL** describes the service at a higher level than XSD: the `types` section references data definitions, while corresponding sections define messages, operations, bindings (such as SOAP/HTTP), and the endpoint URL that clients invoke. Some projects maintain a static WSDL as a versioned artifact; Spring-WS also supports configuration to generate WSDL 1.1 from XSD.

### 2.2. Spring-WS endpoints work with XML payloads

The following example assumes `GetOrderRequest` and `GetOrderResponse` classes have been generated from the XSD via JAXB tooling and appropriate marshalling has been configured:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NAMESPACE = "https://example.org/orders/v1";
    private final OrderService orderService;

    public OrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NAMESPACE, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        GetOrderResponse response = new GetOrderResponse();
        response.setStatus(orderService.getStatus(request.getOrderId()));
        return response;
    }
}
~~~

Each annotation has a specific purpose:

- `@Endpoint`: marks a Spring-WS message-handling component.
- `@PayloadRoot`: selects the method based on the **QName of the root element in the SOAP Body**, consisting of namespace and local name.
- `@RequestPayload` and `@ResponsePayload`: bind incoming/outgoing payloads; JAXB can convert XML to Java objects and back.

The endpoint does not need to parse XML strings manually. However, this code snippet is only **one piece** of the application: running it also requires the SOAP servlet, JAXB marshaller, XSD/WSDL, bean configuration, and an appropriate `OrderService` class.

Example configuration exposing a dynamic WSDL from XSD:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class SoapContractConfig {
    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace("https://example.org/orders/v1");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
~~~

Assuming `MessageDispatcherServlet` is mapped to `/ws/*` and the XSD sits on the classpath as `orders.xsd`, the WSDL document can be published at `/ws/orders.wsdl`. The actual path depends on servlet configuration and deployment environment; **do not treat the example URL as a fixed Spring-WS default**. When providing APIs to partners, maintain stability for both the WSDL content and the service address.

### 2.3. SOAP clients use the same contract

On the client side, Spring-WS provides `WebServiceTemplate` to send/receive SOAP messages and manage marshalling, transport, and error handling. Example once `WebServiceTemplate` has been configured with `Jaxb2Marshaller`:

~~~java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("O-1024");

GetOrderResponse response = (GetOrderResponse) webServiceTemplate
        .marshalSendAndReceive("https://partner.example.org/ws", request);

System.out.println(response.getStatus());
~~~

In practice, some SOAP 1.1 services require the `SOAPAction` HTTP header; you can configure a `SoapActionCallback` when sending. The client also needs the correct SOAP version, namespace, certificates, timeouts, and authentication rules. Never assume JAXB alone is enough to call an external service.

## 3. How does Spring-WS differ from Spring MVC?

**Spring MVC is designed around HTTP and the controller model.** It is well suited for handling URLs, HTTP methods, query parameters, path variables, headers, request bodies, response bodies, and web operations. A REST API is commonly implemented as follows:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderRestController {
    private final OrderService orderService;

    public OrderRestController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public OrderView getOrder(@PathVariable String id) {
        return new OrderView(id, orderService.getStatus(id));
    }
}
~~~

If a client calls `GET /api/orders/O-1024` and the application configures JSON conversion, the response can be:

~~~json
{
  "id": "O-1024",
  "status": "CONFIRMED"
}
~~~

In this example, Spring MVC selects the handler by **HTTP method + URL**. Spring-WS selects the endpoint by **SOAP message**, typically from the Body QName. Although both can use HTTP and XML, their contract modeling and message processing differ:

| Question | Spring-WS | Spring MVC |
| --- | --- | --- |
| Which XML element am I handling? | Typically uses `@PayloadRoot` | Can parse XML manually or bind bodies, but does not target the SOAP Body by default |
| Which contract describes operations? | WSDL, built on messages/types in XSD | Usually describes HTTP endpoints; OpenAPI is a common choice |
| Need SOAP Header / Fault / WS-Security? | Dedicated model and interceptors | Must build manually or adopt a separate SOAP stack |
| Need HTTP resources, queries, cookies, statuses, content negotiation? | Not the focus | Core capability |

**Do not simply write a `@PostMapping` receiving a SOAP string and treat it as equivalent to Spring-WS.** Manual handling may work for very narrow cases, but validating SOAP Envelopes, dispatching by QName, generating SOAP Faults, handling headers, and supporting WS-* standards quickly become brittle custom code.

A Spring Boot application can deploy **both**: for instance, `/api/*` serves HTTP APIs via Spring MVC, while `/ws/*` serves SOAP via Spring-WS. Configure servlet mappings and security accordingly to avoid URL conflicts.

## 4. How does REST differ from SOAP?

**REST** defines architectural constraints such as client–server, statelessness, cacheability, layered system, and **uniform interface**. In an HTTP API designed according to REST, you typically operate on **resources**:

~~~http
GET /api/orders/O-1024 HTTP/1.1
Host: api.example.org
Accept: application/json
~~~

The resource is `/api/orders/O-1024`; `GET` carries read and safe semantics as defined by HTTP. Create/update/delete operations are typically modeled with `POST`, `PUT`, `PATCH`, and `DELETE` preserving their semantics. Caching and conditional requests can leverage HTTP when implemented properly; they do not appear automatically just because an API uses JSON.

**SOAP** defines a message structure with Envelope, Header, and Body, along with a Fault model. Combined with WSDL, clients can determine operations and request/response structures from the contract. SOAP over HTTP commonly uses `POST`, yet SOAP is **not conceptually restricted to HTTP or POST**; the specific transport and binding are decided by the service.

Comparison for the same business goal:

| Finding order status | REST-style HTTP API | SOAP service |
| --- | --- | --- |
| Intent | Read the order resource | Invoke the `GetOrder` operation |
| Input data | ID in the URL | `GetOrderRequest` in the SOAP Body |
| Response | Resource representation, typically JSON | `GetOrderResponse` in the SOAP Envelope |
| Specification | API docs/OpenAPI if present | XSD/WSDL typically serves as the integration contract |
| Not found error | May return HTTP `404` with an error body | May return a SOAP Fault per contract convention |

Do not interpret **every API returning JSON as REST**, or **every HTTP API returning XML as SOAP**. What decides is the communication rules and contract, not just the data format.

### SOAP Faults and HTTP status codes do not replace each other

In SOAP 1.1, a Fault can look like:

~~~xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Invalid Order ID</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

SOAP 1.2 has a different Fault structure, such as `Code` and `Reason`. Over an HTTP binding, a SOAP Fault usually accompanies an error HTTP status per binding rules, yet **the HTTP status code does not fully describe the SOAP error semantics**. SOAP clients must inspect the Fault inside the Envelope rather than looking only at `200` or `500`.

Spring-WS supports exception handling and mapping to SOAP Faults, such as `SoapFaultMappingExceptionResolver`. Fault message conventions, business error codes, and returned detail levels should be agreed upon with service consumers; never include stack traces or secrets in responses.

## 5. How does Spring-WS differ from WebSocket?

Both names contain "WebSocket/WS", yet **"WS" in Spring-WS stands for Web Services**, not WebSocket.

When a client establishes a WebSocket, both sides usually start with an HTTP handshake and upgrade the connection to WebSocket (when deploying WebSocket over HTTP/1.1). Thereafter, the server can **proactively push** messages to the client without waiting for a new HTTP request. Spring applications can use WebSocket directly or use STOMP to organize destinations, subscriptions, and message handlers.

Example order status board in a browser:

1. The browser calls `GET /api/orders/O-1024` to read the current status.
2. The browser connects via WebSocket to `wss://app.example.org/updates` and subscribes to an authorized channel.
3. When the status transitions from `PENDING` to `CONFIRMED`, the server pushes an update message.
4. The user sees the new result without continuously polling over HTTP.

Spring-WS does not provide this kind of WebSocket push mechanism just because its name contains "WS". Conversely, WebSocket does **not by default** include XSD, WSDL, SOAP Envelopes, SOAP Faults, or WS-Security. If you want to send XML messages over WebSocket, the application still has to define its own format and contract at the application layer.

| Need | Spring-WS / SOAP | WebSocket |
| --- | --- | --- |
| Send business requests and receive results per a WSDL contract | Well suited | Possible to build manually, but lacks built-in WSDL/SOAP semantics |
| Server pushes bursts of independent updates to clients | Not the main target in the standard SOAP request/response model | Well suited thanks to bidirectional connections |
| Integrate with partners requiring signed SOAP messages | Dedicated WS-Security components | Must design a custom mechanism if message-level security is needed |
| Maintain long-lived connections | Usually unnecessary | Core part of the model |

WebSocket also carries its own operational costs: connection management, heartbeats, reconnects, subscription authorization, load balancing, and distributing events across multiple instances. **Choose WebSocket only if proactive updates or bidirectional conversations genuinely exist.**

## 6. Security and interoperability: where Spring-WS shines

In enterprise integrations, security does not stop at HTTPS. You must distinguish:

- **TLS/HTTPS**: protects the transport channel between two connection endpoints. Data is decrypted at TLS termination points; if messages pass through intermediaries, channel protection may not satisfy end-to-end message signing requirements.
- **WS-Security**: places tokens, digital signatures, encryption metadata, and related security elements inside the SOAP Header. It can protect the integrity and origin of signed message parts, or confidentiality of encrypted parts according to an agreed policy.
- **Certificates**: can be used in mutual TLS (mTLS), SOAP message signing/verification, or XML encryption. Usage purpose, keystores, and truststores must be configured for their exact roles; having a certificate does not mean WS-Security is enabled.

Spring-WS includes `Wss4jSecurityInterceptor` to integrate supported WS-Security operations, such as signature verification and UsernameToken processing, depending on configuration. Spring-WS interceptors process **SOAP messages**; they differ from Servlet Filters or Spring MVC `HandlerInterceptor`s that handle web requests. In real systems, verify that critical fields lie within the signed scope, enforce XML size limits, and guard against replay when policy requires.

XML carries characteristic risks: unexpected data, external resource loading (XXE if parsers are insecurely configured), entity expansion, oversized XML payloads, wrong namespaces, schema-invalid data, and invalid signatures. Use updated libraries, configure parsers securely, enforce size limits, and validate schemas/WS-Security against the contract.

### Cross-platform interoperability

A SOAP service may be consumed by Java, .NET, or ESB products. For interoperability, you must inspect **messages on the wire**, not only test Java methods:

| Area to verify | Common failure |
| --- | --- |
| Namespace, element order, and cardinality in XSD | JAXB marshals fine, but partner rejects due to schema error |
| WSDL, `soap:binding`, operations, endpoint address | Client generated from WSDL calls wrong operation or URL |
| SOAP 1.1 vs. SOAP 1.2 | Envelope namespace and `Content-Type`/SOAP action mismatch |
| Data types, date/time, timezone, null/optional | Value valid in Java yet misinterpreted by another system |
| SOAP Faults and business errors | Client cannot tell data errors, auth errors, and server errors apart |
| Signatures, certificates, encryption, timestamps | Signature fails verification or is rejected by security policy |
| Attachments/MTOM if present | Large payloads or attachments mismatch binding |

Version note: projects using Spring Framework 6 / Spring Boot 3 typically work with the **`jakarta.xml.bind`** namespace; older code and libraries may still use **`javax.xml.bind`**. When generating JAXB classes from XSD, choose tool/dependency versions compatible with the runtime; never modify the XSD just to hide a Java version mismatch.

## 7. Choosing technologies based on contracts and exchange flows

### Scenario A — Connecting to core banking or insurance systems with a WSDL

The partner supplies a fixed WSDL/XSD, requires the `SubmitPayment` operation, and uses WS-Security to sign messages. **Choose Spring-WS for the SOAP integration layer**, because the endpoint/client must comply with namespaces, SOAP Headers, Faults, and signing policies. Inside the application, you can still use plain Java services for business logic.

### Scenario B — Order management API for mobile apps

Clients need to list, create, and update order resources over HTTP; there are no WSDL or WS-Security requirements. **Spring MVC with a REST-style HTTP API** is usually easier for implementation, status management, caching, and API tooling. If the system uses Spring WebFlux, REST APIs can also be implemented there; REST is not tied to Spring MVC.

### Scenario C — UI requiring continuous notifications

Operations staff keep a dashboard open and need instant notifications when payment statuses change. **WebSocket** fits the update channel. The application can still use Spring MVC to fetch initial data and Spring-WS to communicate with an external payment system.

### Scenario D — One system needing all three

There is no requirement to pick a single technology. The architecture can look like:

~~~mermaid
flowchart LR
    U["Web / Mobile client"] -->|HTTP API| M["Spring MVC<br/>/api/*"]
    U <-->|WebSocket / STOMP| W["Spring WebSocket<br/>/updates"]
    M --> S["Application service"]
    W --> S
    S --> C["Spring-WS client<br/>WebServiceTemplate"]
    C <-->|SOAP + WSDL + WS-Security| P["Enterprise partner"]
~~~

In this design, **the business service is shared**, while each adapter handles its own protocol. Avoid letting JAXB objects generated from XSD become the public data model of every REST API or WebSocket message; separating DTO/API models limits the blast radius when the SOAP contract changes.

## 8. Misconceptions to avoid

1. **"Spring-WS is another name for Spring WebSocket."** False. Spring-WS serves SOAP Web Services; WebSocket is a protocol for bidirectional connections.
2. **"Spring MVC cannot read XML."** False. Spring MVC can process XML given appropriate converters/serializers; it just does not take on full SOAP semantics like Spring-WS does.
3. **"Using POST and returning JSON makes it REST."** Insufficient. REST design must address resources, uniform interface, and HTTP semantics.
4. **"WSDL and XSD are just boilerplate, and endpoints can be changed freely."** False in contract-first integration. The contract is the external interface and requires versioning and compatibility checks.
5. **"Enabling HTTPS satisfies WS-Security."** False. HTTPS and WS-Security protect different layers; SOAP message signing requires dedicated handling.
6. **"A SOAP Fault is just an HTTP 500."** Inaccurate. SOAP Faults have their own structure; clients must read fault details and distinguish SOAP 1.1/1.2 and active bindings.
7. **"Green JAXB tests mean the integration definitely works."** Insufficient. You still must test the WSDL, schema, SOAP version, message headers, security, certificates, and the partner's client.

## 9. Testing at the right communication layer

**For Spring-WS**, you should test at least four layers:

1. **Contract**: verify the published XSD/WSDL; sample payloads are valid with accurate namespaces and cardinality.
2. **Endpoint**: use `MockWebServiceClient` to send simulated SOAP requests and assert response payloads, SOAP Faults, or headers.
3. **SOAP client**: use `MockWebServiceServer` to verify `WebServiceTemplate` sends the expected XML and SOAPAction and handles responses/Faults properly.
4. **Interoperability**: test with actual partner tools or clients, covering success, business errors, invalid signatures, expired certificates, timeouts, and mismatched SOAP versions.

With **Spring MVC**, you can test routing, validation, serialization, and HTTP statuses using `MockMvc` or integration tests. With **WebSocket**, verify handshakes, authentication, subscriptions, message ordering (if required by the app), reconnects, and disconnect behavior. Each technology's test suite reflects differences in **protocol and contract**; never rely solely on Java service unit tests as a substitute.

## 10. Quick decision guide for projects

Start from **the specification required by external systems**:

- If you must exchange **SOAP Envelopes defined by WSDL/XSD**, especially with SOAP Faults, WS-Security, or Java–.NET/ESB interoperability requirements: evaluate **Spring-WS**.
- If you are building **resource-oriented HTTP APIs** for browsers, mobile apps, or microservices: consider **REST** and implement with **Spring MVC** or an appropriate HTTP framework.
- If you need **client and server to push bidirectional updates over a long-lived connection**: consider **WebSocket** (optionally with STOMP).
- If one product needs multiple communication channels: allow **Spring-WS, Spring MVC, and WebSocket to coexist**, while clearly separating endpoint URLs, data models, authentication, and tests for each channel.

**Conclusion:** Spring-WS excels when the primary responsibility is **enforcing and operating contract-first SOAP contracts**; Spring MVC handles HTTP web/APIs; REST guides resource-interface design; and WebSocket serves continuous bidirectional exchanges. Choosing according to actual communication requirements avoids reimplementing protocol mechanics already supported by frameworks and keeps enterprise integrations stable as both sides evolve independently.
