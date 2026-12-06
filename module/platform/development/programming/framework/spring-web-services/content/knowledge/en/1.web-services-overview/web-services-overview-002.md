# Messages, Contracts, Endpoints, and Clients in a Single Exchange

In Spring Web Services (Spring-WS), a successful SOAP call is the coordination of an **XML contract**, a **SOAP message**, a **server-side endpoint**, and a **SOAP client**. These four components have distinct responsibilities, yet must agree on namespaces, data structures, and error-handling rules. Understanding an end-to-end exchange is the foundation for developing **contract-first** SOAP services, designing XSD/WSDL, mapping with JAXB, using interceptors, handling SOAP Faults, and building stable enterprise integrations.

## Learning objectives

After this lesson, you will be able to:

- Distinguish XSD, WSDL, SOAP messages, Spring-WS endpoints, and SOAP clients; identify which components are used before and during a call.
- Read the structure of a SOAP Envelope, Header, Body, and Fault; relate the root element in the Body to the contract.
- Describe the flow of JAXB marshalling/unmarshalling, XML validation, endpoint routing, and business processing.
- Create a skeleton XSD contract, publish a WSDL, write an endpoint, and invoke the service using `WebServiceTemplate`.
- Identify where to apply schema validation, interceptors, WS-Security, certificates, and compatibility testing.

## 1. End-to-end scenario: looking up order status

Suppose System A needs to query System B for the status of order **ORD-42**. Both systems integrate via a SOAP operation named **GetOrder**.

- **Request:** XML element `GetOrderRequest` containing `orderId`.
- **Success response:** element `GetOrderResponse` containing `orderId` and `status`.
- **Failure:** the server returns a **SOAP Fault** matching the error type.
- **Illustrative URL:** `http://localhost:8080/ws`; this address is for local examples only.

Two points in time must be distinguished:

1. **Before sending requests:** both sides agree on the XSD/WSDL contract; Java types can be generated from XSD via JAXB; the client side knows the service address and security rules.
2. **During each call:** the client constructs the XML payload, wraps it in SOAP, and sends it to the server; the server validates, locates the endpoint, processes the call, and returns a SOAP response or SOAP Fault.

**WSDL and XSD describe the contract used to create and interpret messages; normally, they are not attached inside individual SOAP requests.**

| Component | Role | Example in the lookup case |
| --- | --- | --- |
| XSD (XML Schema) | Defines XML elements, data types, order, and constraints | `GetOrderRequest`, `GetOrderResponse` |
| WSDL | Publishes operations, messages, binding/protocol, and service access point | Operation `GetOrder`, SOAP address |
| SOAP message | The actual XML envelope traveling over the network on a service call | `Envelope` containing `Body` |
| Spring-WS endpoint | Receives the matching payload, invokes business logic, and produces a response | Method annotated with `@PayloadRoot` |
| SOAP client | Builds/sends requests and reads responses according to the same contract | `WebServiceTemplate` + JAXB |
| Interceptor / security | Validates, enriches, or authenticates messages before/after processing | XSD validation, signature, timestamp |

## 2. The contract comes before Java code: XSD and WSDL

### 2.1. XSD defines the data shape

With contract-first, you design the XML from integration needs before generating/writing Java code. Illustrative file `orders.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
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
~~~

Key points to read accurately:

- `targetNamespace` establishes the identity of elements in the contract; the **namespace + local name** pair is the full name of an XML element. A prefix such as `ord` is only a changeable alias.
- `elementFormDefault="qualified"` ensures local child elements in the example also belong to the contract namespace.
- `xs:sequence` enforces order: in the response, `orderId` precedes `status`.
- `minOccurs` defaults to 1; both fields above are required in schema-valid XML. However, `xs:string` can still hold an empty string: if disallowed, you must add an XSD restriction or a business rule.
- This is a structural contract. Rules such as "the order must exist" belong to the business layer and cannot be guaranteed by XSD alone.

With the XSD above, JAXB/XJC tooling can generate Java types representing requests and responses. In Spring Boot 3+/Spring Framework 6+ projects, JAXB code uses the `jakarta.xml.bind` stack; do not arbitrarily mix it with code generated from the legacy `javax.xml.bind` stack.

### 2.2. WSDL describes how to communicate

XSD answers "What shape does the XML have?", whereas WSDL answers "Which operations does the service expose, what messages are exchanged, and where do you call it?". A SOAP 1.1 WSDL typically contains:

| WSDL section | Meaning |
| --- | --- |
| `types` | Declares or imports XSD types/elements |
| `message` | Describes input, output, or fault messages |
| `portType` | Logical operation interface, such as `GetOrder` |
| `binding` | Binds operations to SOAP, style, and transport |
| `service` / `port` | Endpoint address that clients can call |

Spring-WS can publish a WSDL from an XSD using `DefaultWsdl11Definition`. When using `Request`/`Response` suffix conventions, it can infer the `GetOrder` operation from `GetOrderRequest` and `GetOrderResponse`. For integrations with an exact partner-supplied WSDL requirement, you can publish a pre-agreed static WSDL instead of an auto-generated one; always inspect the actual published WSDL.

**Key takeaway:** client and server can be written in different languages. They need to adhere to the same XML/WSDL contract, not share Java classes.

## 3. The actual SOAP message sent over the wire

### 3.1. SOAP 1.1 request

Example client call sent via HTTP POST:

~~~http
POST /ws HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
~~~

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-42</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Structural layers:

- **Envelope** is the root element of a SOAP message; the namespace above indicates **SOAP 1.1**.
- **Header** holds message-level metadata, such as WS-Security details, routing, or correlation. Header may be empty or omitted if not needed.
- **Body** holds the business payload. The `{urn:example:orders:v1}GetOrderRequest` element is what Spring-WS can use to select the endpoint.
- **HTTP** is a common transport. SOAP is a messaging protocol; SOAP 1.2 uses a different Envelope namespace and media type (`application/soap+xml`). Both versions must be configured compatibly across parties.

Do not confuse the SOAP Body with the entire HTTP body: **the HTTP body contains the SOAP Envelope**, while **the SOAP Body** is only one component inside the Envelope.

### 3.2. Success response

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-42</ord:orderId>
      <ord:status>SHIPPED</ord:status>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

The response carries the `GetOrderResponse` element matching the XSD. The client decodes the XML back into the corresponding JAXB object. Although the snippet uses prefix `ord`, a different prefix is equally valid as long as it binds to the same namespace URI.

### 3.3. Errors are SOAP Faults, not arbitrary business responses

SOAP 1.1 Fault example:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Invalid order ID</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

In SOAP 1.1, `Client` indicates an error originating from the request; `Server` indicates the processing side could not fulfill the request. In SOAP 1.2, the closest equivalents are `Sender` and `Receiver`, yet **the Fault XML structure differs**. Do not infer the error type solely from the HTTP status: the client must interpret the SOAP Fault as well. Avoid exposing stack traces, tokens, or internal details inside `faultstring`/`detail`. If partners need structured error codes, define and publish a schema for fault details in the contract.

## 4. Spring-WS server: receiving messages and selecting endpoints

### 4.1. Configuration to publish WSDL

The following example illustrates a Spring Boot application with the Web Services starter, an XSD located at `src/main/resources/orders.xsd`, and a servlet accepting requests at `/ws/*`:

~~~java
@Configuration
@EnableWs
public class SoapConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> messageDispatcherServlet(
            ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition = new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
~~~

With this example configuration, the WSDL is typically accessible at `http://localhost:8080/ws/orders.wsdl` and the SOAP endpoint at `http://localhost:8080/ws`. The host/port depends on deployment settings. When running behind a gateway or reverse proxy, check the `soap:address` displayed in the WSDL from an external client's perspective. In addition, verify that generated operations, bindings, namespaces, and elements match the partner contract.

### 4.2. Endpoint processing the payload

Assume `GetOrderRequest` and `GetOrderResponse` have been generated from the XSD using JAXB. Illustrative endpoint:

~~~java
@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderService orderService;

    public OrdersEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        OrderData order = orderService.requireById(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setStatus(order.status());
        return response;
    }
}
~~~

Here `OrderService` and `OrderData` are application-defined business types. The snippet assumes the generated JAXB classes support root objects and getters/setters as shown; depending on how the XSD is declared, JAXB may also use `JAXBElement` as the root element, in which case the endpoint signature or marshalling mechanism must be adjusted accordingly.

Annotation meanings:

- `@Endpoint` registers an endpoint component with Spring-WS.
- `@PayloadRoot(namespace = ..., localPart = ...)` selects the method based on the **QName of the root element inside the SOAP Body**, not by REST path or Java method name.
- `@RequestPayload` instructs Spring-WS to unmarshal the payload into the parameter; in this example, a JAXB object.
- `@ResponsePayload` indicates that the return value is converted into the SOAP response payload.

If an XML request has the right namespace but a different `localPart`, or the right name but the wrong namespace, the endpoint above will not be selected. An application can have multiple endpoints/mappings; exact routing is managed by Spring-WS infrastructure.

### 4.3. Server-side steps happening around the endpoint

Typical flow:

1. `MessageDispatcherServlet` receives the SOAP message over HTTP.
2. Spring-WS reads the SOAP Envelope and identifies the payload; configured interceptors can inspect the message.
3. The endpoint mapping selects the method matching the payload QName.
4. The endpoint adapter together with JAXB converts XML into Java objects and invokes the endpoint method.
5. The business layer looks up the order; the endpoint builds `GetOrderResponse`.
6. Spring-WS marshals the response into XML, constructs the SOAP Envelope, and sends it back to the client.
7. If an error occurs, an appropriate exception resolver can produce a SOAP Fault. Mapping specific business errors must be configured; it does not happen automatically just because an endpoint throws an exception.

This is a conceptual flow: depending on configuration, interceptors, validation, and error handling may run at different points before or after invoking the endpoint.

## 5. Spring-WS client: building requests and reading responses

The client uses `WebServiceTemplate` together with `Jaxb2Marshaller` to convert Java objects to XML and vice versa. Configuration example:

~~~java
@Configuration
public class OrderClientConfiguration {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.ws.schema");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate orderWebServiceTemplate(
            Jaxb2Marshaller orderMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(orderMarshaller);
        template.setUnmarshaller(orderMarshaller);
        template.setDefaultUri("http://localhost:8080/ws");
        return template;
    }
}
~~~

`com.example.orders.ws.schema` is an example package containing generated JAXB code and matching JAXB metadata. A client calls the service as follows:

~~~java
@Component
public class OrderSoapClient {
    private final WebServiceTemplate template;

    public OrderSoapClient(WebServiceTemplate orderWebServiceTemplate) {
        this.template = orderWebServiceTemplate;
    }

    public GetOrderResponse getOrder(String orderId) {
        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);

        Object result = template.marshalSendAndReceive(request);
        if (!(result instanceof GetOrderResponse response)) {
            throw new IllegalStateException("Unexpected SOAP response");
        }
        return response;
    }
}
~~~

The example assumes request/response elements are JAXB types marshalled directly. For JAXB types annotated only with `@XmlType` without `@XmlRootElement`, you may need to wrap them with a `JAXBElement` created by `ObjectFactory`. When receiving a SOAP Fault, `WebServiceTemplate` uses its own fault-handling mechanism; do not cast the result to a success response and treat errors like normal data.

In production, the client must add **connect/read timeouts**, TLS verification, an appropriate retry policy, SOAP Fault handling, and logging with sensitive-data masking. Never auto-retry operations with side effects unless idempotency has been verified.

## 6. In what sequence does an exchange happen?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Application A
    participant T as WebServiceTemplate + JAXB
    participant D as MessageDispatcherServlet
    participant I as Interceptor / Endpoint mapping
    participant E as OrdersEndpoint
    participant B as OrderService

    Note over C,B: Before call: both sides agree on XSD/WSDL and SOAP configuration
    C->>T: getOrder("ORD-42")
    T->>T: Marshal GetOrderRequest into XML
    T->>D: HTTP POST with SOAP Envelope / Body
    D->>I: Read SOAP, enforce policies
    I->>I: Validate XML / Header, route by QName
    I->>E: Invoke @PayloadRoot GetOrderRequest
    E->>B: requireById("ORD-42")
    B-->>E: OrderData("ORD-42", "SHIPPED")
    E-->>I: GetOrderResponse
    I-->>D: Response payload
    D-->>T: Response SOAP Envelope / Body
    T->>T: Unmarshal XML into GetOrderResponse
    T-->>C: Java result
~~~

On the success path, data transitions through these forms:

| Point | Data form | Primary responsibility |
| --- | --- | --- |
| Calling application | Java `GetOrderRequest` | Supplies input data |
| Marshalling | XML `GetOrderRequest` | Maps to exact namespace/schema |
| Network transport | SOAP Envelope over HTTP | Carries message and headers |
| Endpoint | Unmarshalled Java object | Coordinates business logic |
| Business layer | `OrderData` | Evaluates rules, reads data |
| Response | XML `GetOrderResponse` in SOAP | Returns result per contract |
| Receiving application | Java `GetOrderResponse` | Consumes result |

If the schema is invalid, the signature fails, no endpoint matches, or business logic raises an error, the flow may terminate early and return a SOAP Fault instead of the success response branch.

## 7. Where do validation, SOAP Faults, interceptors, and security fit?

### 7.1. XML validation differs from business checks

**XSD validation** checks elements/namespaces, data types, element order, and constraints declared in the schema. Spring-WS provides `PayloadValidatingInterceptor` to check request or response payloads against a configured schema. For instance, a missing `orderId` is a structural error if the schema requires it; an `orderId` that is valid in XML yet absent in the database is a business error.

Do not treat successful JAXB unmarshalling as proof that a payload satisfies every XSD constraint; configure explicit validation when strictness is required. Also validate input data in the business layer for rules that cannot or should not be expressed in XSD.

### 7.2. SOAP Fault is the service's error contract

A minimal design should define upfront:

| Scenario | Expected handling |
| --- | --- |
| Malformed or schema-invalid XML | Reject request, return an appropriate fault, and skip business logic |
| No matching endpoint or SOAP action/policy mismatch | Return appropriate routing/protocol error |
| Order not found | Map business exception to agreed fault |
| Signature/token authentication failure | Reject before running business logic |
| Transient failure in a downstream system | Return server-side fault per error-handling policy |

Spring-WS provides `EndpointExceptionResolver` mechanisms such as `SoapFaultMappingExceptionResolver` to map exceptions to SOAP Faults. Decide whether to include a structured `detail` for clients along with its corresponding XSD/WSDL representation. Never send raw Java exceptions to external systems.

### 7.3. Interceptors support cross-cutting concerns

Interceptors can perform schema validation, header verification, correlation ID logging, or message policy enforcement. Distinguish **Spring-WS interceptors** from servlet filters or HTTP proxies: interceptors understand SOAP messages at the Spring-WS layer, whereas filters/proxies operate at different layers.

For both requests and responses, design failure observability without leaking sensitive payloads. When debugging, logs should include correlation ID, operation name, processing status, and error code; personal data, tokens, and secret keys must be masked or omitted from logs.

### 7.4. TLS and WS-Security solve different requirements

- **HTTPS/TLS** protects the connection channel while data travels between the two TLS endpoints. You must verify server certificates, trust chains, hostnames, and expiration/renewal configuration.
- **WS-Security** provides SOAP message-level security: depending on policy, it may use timestamps, XML digital signatures, XML encryption, and authentication tokens. Spring-WS integrates these capabilities via `Wss4jSecurityInterceptor` and related libraries.
- **Certificates and keys** used for signing/encryption must be managed via keystores/truststores with access control and periodic rotation. Never place private keys or passwords in source code.
- **XML security** includes safe parser configuration against XXE, limits on XML size/complexity, and verifying that signatures cover the actual business elements used. WS-Security configurations must be tested against real partner payloads and policies.

Do not assume HTTPS alone satisfies message-signing requirements, or that XML signatures alone eliminate the need for HTTPS. Which policies are mandatory is determined by the integration agreement.

## 8. Testing the contract and interoperability

A SOAP endpoint returning HTTP 200 does not prove the integration works properly. You need to test across multiple levels:

| Test level | Question to answer | Technical suggestion |
| --- | --- | --- |
| Schema | Do requests/responses match QName, order, types, and required fields? | XSD validation, valid/invalid sample XML |
| WSDL | Can partner clients understand operations, bindings, addresses, and namespaces? | Inspect published WSDL; generate client from WSDL |
| Endpoint | Does a valid payload hit the right `@PayloadRoot`? Is a wrong namespace rejected? | `MockWebServiceClient` from Spring-WS Test |
| SOAP client | Does it send the right XML and headers and parse responses/faults properly? | `MockWebServiceServer` |
| Errors | Do business, schema, and security errors produce consistent faults? | Test fault codes/details and exception mapping |
| Security | Are invalid/expired timestamps, signatures, and certificates rejected? | Test WS-Security/TLS policies |
| Interoperability | Can Java clients talk to .NET/other Java versions? | Integration tests using real XML/WSDL |

Example minimal test cases for the order scenario:

1. Valid `GetOrderRequest` with `ORD-42` returns `GetOrderResponse` with `status=SHIPPED`.
2. Omitting `orderId` makes the request violate the XSD and must be rejected before business logic when validation is enabled.
3. Changing the namespace from `urn:example:orders:v1` to another URI no longer matches `@PayloadRoot`.
4. Looking up a non-existent order ID must produce a fault following the business error contract.
5. Clients calling from outside a reverse proxy must see a usable endpoint address in the WSDL.
6. When WS-Security is enabled, messages with invalid signatures or out-of-window timestamps must be rejected.

For contract changes, do not assume "adding an optional field is always compatible": legacy clients may use strict validators, fixed schemas, or generated code with strict rules. You must actually test both **old client → new server** and **new client → old server** according to the system's versioning policy. Changing namespaces/operations or switching from SOAP 1.1 to 1.2 usually has significant compatibility impact.

## 9. Common misconceptions and how to troubleshoot

| Symptom | Causes to check |
| --- | --- |
| Client sends SOAP but endpoint does not run | QName of root element in Body; misspelled namespace; endpoint mapping; servlet mapping |
| JAXB reports marshalling/unmarshalling failure | Context path, `@XmlRootElement`/`JAXBElement` metadata, package, or Jakarta/Javax version mismatch |
| XML looks right but is rejected by XSD | Missing element, wrong `xs:sequence` order, prefix pointing to another namespace, wrong type |
| WSDL opens but API calls fail | Wrong `soap:address` behind proxy, SOAP version mismatch, TLS error, or auth policy |
| HTTP status shows an error yet code sees no response | SOAP Fault branch; fault resolver and client-side fault handling |
| Works in staging but fails in production | Certificate/truststore, clock/timestamp skew, WS-Security policy, network address |
| Client generated from WSDL fails on real XML | Deployed WSDL and XSD drifted out of sync, contract version or binding mismatch |

Effective debugging order: start from the **published WSDL**, confirm **SOAP version and URL**, inspect the **Body QName**, and only then check **JAXB, interceptors, and business logic**. For security, use logs and traces with sensitive data masked; never disable certificate verification just to make a test environment "work".

## 10. Check your understanding

1. Why is a WSDL not the payload sent on every SOAP call? What information does WSDL provide that XSD alone does not?
2. Do two requests sharing local name `GetOrderRequest` but carrying different namespaces route to the same example endpoint? Why?
3. If a request omits `orderId`, which component can detect the structural error? If `orderId` is a non-existent code, which layer decides the outcome?
4. Which steps do JAXB, `WebServiceTemplate`, `MessageDispatcherServlet`, and `@PayloadRoot` participate in?
5. When a client receives a SOAP Fault, why can't it handle it like a normal `GetOrderResponse`?
6. Why is it necessary to test XSD/WSDL, certificates/WS-Security, and cross-platform clients?

**Takeaway:** A SOAP exchange is reliable only when the **contract** accurately defines structure and operations, the **client** builds compliant messages, the **Spring-WS endpoint** routes and processes payloads properly, and **validation, fault handling, and security** guarantee consistent behavior on both success and failure paths.
