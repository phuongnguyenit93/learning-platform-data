# Spring-WS, JAX-WS, and Apache CXF: Programming Models and Responsibility Boundaries

> **Chapter:** Spring-WS Overview  
> **Focus:** Distinguish the message-based endpoint model of Spring Web Services (Spring-WS), the JAX-WS API standard, and the Apache CXF runtime platform; from there, choose the right tool when developing **contract-first** SOAP services.

## 1. Three names, three roles across different layers

When integrating SOAP in Java, the names **Spring-WS**, **JAX-WS**, and **Apache CXF** frequently appear side by side. However, they should not be viewed simply as three libraries that can replace each other API-for-API:

- **Spring-WS (Spring Web Services)** is a framework in the Spring ecosystem dedicated to handling *XML messages*. Endpoints are routed primarily by SOAP Body content, typically via the `QName` of the root XML element. Contract-first design with XSD/WSDL is the central approach.
- **JAX-WS** is the historical name of **Java API for XML Web Services**; versions under Jakarta EE are called **Jakarta XML Web Services**. It is a **programming specification/API** for SOAP services and clients, such as `@WebService`, `@WebMethod`, `Service`, and `BindingProvider`. The API requires an **implementation runtime** to receive, send, and process SOAP.
- **Apache CXF** is a **framework/runtime** providing a JAX-WS implementation, WSDL code-generation tools, transports, interceptors, and many WS-* capabilities; CXF also supports JAX-RS for REST. Thus, **JAX-WS and CXF can go together**: application code uses the JAX-WS API, while CXF executes it.

The most important point: **Spring-WS and JAX-WS differ in programming model; JAX-WS and CXF differ in abstraction level**. A project can run JAX-WS endpoints on CXF without Spring-WS, or use Spring-WS with no JAX-WS runtime at all. CXF integrates with Spring, yet doing so does not turn a CXF endpoint into a Spring-WS `@Endpoint`.

| Question | Spring-WS | JAX-WS / Jakarta XML WS | Apache CXF |
|---|---|---|---|
| Nature | Spring's SOAP framework | Standard specification and API | Runtime/framework, includes a JAX-WS implementation |
| Primary programming unit | XML payload, `@Endpoint`, `@PayloadRoot` | Service/port, Java operations, `@WebService`, `@WebMethod` | JAX-WS endpoints or CXF-specific APIs |
| Typical starting point | XSD/WSDL, then map requests/responses | Can be code-first or WSDL-first | Can be Java-first or WSDL-first |
| Request routing | `MessageDispatcher`, endpoint mapping by payload or SOAP action | Runtime maps SOAP operation to service/port/method per binding | Bus, transport, interceptor chain, and JAX-WS frontend |
| SOAP client | `WebServiceTemplate` | `Service` and `port` proxy | JAX-WS proxy, CXF client APIs/configuration |
| XML ↔ Java mapping | JAXB, DOM, `Source`, StAX, etc., depending on adapter | Spec-compliant binding; JAXB is most common | JAXB and other data bindings provided by CXF |
| Extension points | `EndpointInterceptor`, resolvers, marshallers | Handlers and standard extension APIs | CXF interceptors, features, policies, transports |
| WS-Security | Integrates WSS4J via Spring-WS Security | Runtime-dependent; JAX-WS API alone does not guarantee all WS-* features | WSS4J, policies, and CXF extensions |

**Java package note:** legacy code often imports `javax.jws.*`, `javax.xml.ws.*`, `javax.xml.bind.*`; modern Jakarta stacks use `jakarta.jws.*`, `jakarta.xml.ws.*`, `jakarta.xml.bind.*`. Never mix API/runtime stacks across these two generations arbitrarily. Since JDK 11, JAX-WS and JAXB are no longer bundled in the JDK as in Java 8; you must declare the corresponding dependencies and code-generation tools.

## 2. The most important boundary lies in the SOAP contract

**Contract-first** means defining the data and protocol exchanged by two systems **before** designing the implementing Java classes:

1. **XSD** defines element names, namespaces, structure, data types, and XML constraints.
2. **WSDL** describes services, operations, messages, ports, bindings, endpoints, and how payloads sit in SOAP.
3. **SOAP** is the over-the-wire message format consisting of `Envelope`, optional `Header`, `Body`, and `Fault` conventions.
4. **The Java framework/runtime** reads and emits XML per the contract; endpoint classes, proxies, or JAXB are purely internal implementation details.

```mermaid
flowchart TB
    C["Shared contract: XSD + WSDL"] --> Consumer["Clients in Java, .NET, or other systems"]
    C --> Server["Java-side service"]
    Consumer -->|"SOAP XML over HTTP(S), or suitable transport"| Server
    Server --> Choice{"Programming model"}
    Choice --> WS["Spring-WS: MessageDispatcher → @Endpoint"]
    Choice --> JAX["JAX-WS API → runtime, e.g., Apache CXF"]
```

External partners **do not need to know** whether the server runs Spring-WS, CXF, or another stack. What determines compatibility is **the WSDL/XSD and actual SOAP messages**: `targetNamespace`, body QName, operation names, document/literal binding, SOAP version, headers, faults, security policies, etc. Swapping libraries and accidentally altering the WSDL can still break clients even though server-side Java compiles cleanly.

### Example contract for an order lookup service

Suppose the business requirement is to send `orderId` and receive `status`. We define the XSD first; the example below shows the core of `orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:demo:orders:v1"
           xmlns:tns="urn:demo:orders:v1"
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
```

A structurally valid SOAP 1.1 request for this XSD could be:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:demo:orders:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Here `GetOrderRequest` and namespace `urn:demo:orders:v1` are data **on the wire**, not Java method names. A CXF/JAX-WS client can still call a Spring-WS server as long as both match the same WSDL, binding, and operational requirements.

## 3. Spring-WS model: receive messages, process payloads

In Spring-WS, `MessageDispatcherServlet` receives the SOAP request and hands it to `MessageDispatcher`. The dispatcher uses endpoint mappings, endpoint adapters, and related components to invoke the right handler. A common pattern is routing via `@PayloadRoot`, based on the **namespace** and **localPart** of the first XML element in the SOAP Body.

```java
@Endpoint
public class OrdersEndpoint {
    private static final String NS = "urn:demo:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        GetOrderResponse response = new GetOrderResponse();
        response.setStatus(findStatus(request.getOrderId()));
        return response;
    }

    private String findStatus(String orderId) {
        return "PROCESSING"; // Illustrative; in practice, call the business layer.
    }
}
```

`GetOrderRequest` and `GetOrderResponse` in the example are **JAXB classes matching the XSD**, generated from the schema or written with appropriate JAXB annotations. You must ensure XML binding and method argument/return adapters support the types used; JAXB is not generated automatically merely by adding `@Endpoint`.

An illustrative configuration to expose WSDL 1.1 from a schema in a Spring-WS application:

```java
@Configuration
@EnableWs
public class WsConfig {
    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace("urn:demo:orders:v1");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
```

For this configuration to work over HTTP, you also need to register `MessageDispatcherServlet` and a suitable URL mapping such as `/ws/*` (or use auto-configuration appropriate for your Spring Boot version). When the servlet is mapped that way, the WSDL bean named `orders` is typically exposed at `/ws/orders.wsdl`. `DefaultWsdl11Definition` infers operations using default `Request`/`Response` suffixes; hence naming `GetOrderRequest` and `GetOrderResponse` in the example is intentional. **Dynamically generated WSDLs** should be inspected and stabilized before publishing to partners; if a static WSDL is supplied externally, adhere strictly to that contract.

The processing flow typically looks like:

```text
HTTP → MessageDispatcherServlet → MessageDispatcher
     → EndpointMapping (@PayloadRoot) → EndpointAdapter
     → JAXB/XML binding → @Endpoint → business service
     → response payload → SOAP response
```

Responsibility boundaries in Spring-WS are quite clear:

- **XSD/WSDL:** external contract, versioning, and data compatibility.
- **`@Endpoint`:** maps the message to a business use case; avoid stuffing database queries, complex business rules, or distributed authentication logic here.
- **JAXB/marshaller:** converts between XML and Java; does not replace business constraint validation.
- **`EndpointInterceptor`, resolvers:** safe logging, schema validation, SOAP fault handling, and cross-cutting concerns.
- **`WebServiceTemplate`:** client sending/receiving SOAP, managing marshalling, transport, callbacks, and client-side errors.

Spring-WS's strength lies in keeping the focus on the **message contract**. This fits particularly well when an organization owns strict XSDs, wants to decouple XML boundaries from domain models, and needs contract-first SOAP development.

## 4. JAX-WS model: service, port, and Java operations

JAX-WS provides a standard set of annotations and APIs to express web services as Java operations. In a **code-first** model, the runtime can derive and publish a WSDL from methods/annotations:

```java
import jakarta.jws.WebMethod;
import jakarta.jws.WebParam;
import jakarta.jws.WebService;

@WebService(serviceName = "OrdersService",
            targetNamespace = "urn:demo:orders:v1")
public class OrdersServiceEndpoint {
    @WebMethod(operationName = "GetOrderStatus")
    public String getOrderStatus(
            @WebParam(name = "orderId") String orderId) {
        return "PROCESSING";
    }
}
```

This is a **separate code-first example**, not implying that it generates a WSDL identical to the `GetOrderRequest` XSD in the previous section. Depending on wrapper style, annotations, and bindings, the runtime may emit XML messages that differ from the intended contract. In integrations with a fixed WSDL, **do not start with a code-first snippet and assume clients will be compatible**.

In the **WSDL-first** model of JAX-WS, tools such as `wsimport` or `wsdl2java` are typically used to generate:

1. **SEI (Service Endpoint Interface)** annotated with `@WebService` describing operations/bindings from the WSDL.
2. **JAXB model** for XML types used in messages.
3. **Service/port proxy** on the client side.

The server implementation class writes logic for the generated interface, for example (the method signature is illustrative and must match the exact SEI generated by the tool):

```java
@WebService(endpointInterface = "demo.orders.OrdersPortType")
public class OrdersPortImpl implements OrdersPortType {
    @Override
    public GetOrderResponse getOrder(GetOrderRequest request) {
        GetOrderResponse response = new GetOrderResponse();
        response.setStatus("PROCESSING");
        return response;
    }
}
```

In practice, method signatures depend on the WSDL and parameter style rules; generated code may *unwrap* requests/responses into separate parameters. **Read the generated SEI** rather than hand-editing it to fit an imagined signature.

On the client side, the application calls the proxy almost like a normal Java method, while the runtime still sends SOAP:

```java
// OrdersService and OrdersPortType are generated by WSDL-first tooling.
OrdersService service = new OrdersService();
OrdersPortType port = service.getOrdersPort();
GetOrderResponse response = port.getOrder(request);
```

Names like `getOrdersPort()`/`getOrder()` depend on the WSDL and generated code; they are illustrative only. `BindingProvider` allows configuring the endpoint address, request context, and certain proxy binding properties. **JAX-WS specifies only the API and interaction rules**; opening HTTP ports, deploying a runtime, servlet integration, SOAP handlers, security, and build tooling still require compatible choices outside the API.

## 5. Apache CXF: runtime and integration layer

CXF can **implement JAX-WS**: application classes keep the standard annotations/SEI, while CXF handles endpoint creation, SOAP binding, data binding, transports, interceptors, features, and policies. CXF also supplies `wsdl2java` for WSDL-first generation, `java2ws` for certain Java-first scenarios, and Spring-integrated endpoint/client configuration options.

Conceptual example when publishing a JAX-WS service via CXF:

```java
JaxWsServerFactoryBean factory = new JaxWsServerFactoryBean();
factory.setServiceClass(OrdersPortType.class);
factory.setServiceBean(new OrdersPortImpl());
factory.setAddress("http://localhost:8080/services/orders");
factory.create();
```

This is a **runtime configuration fragment**, not a complete program: the application still needs CXF dependencies, an appropriate transport/server, and valid interface/implementation classes. Publishing endpoints in Spring Boot or a servlet container may look different.

CXF's distinct strength lies in its **processing pipeline and integration breadth**: an `Interceptor` can process messages across inbound/outbound phases; a `Feature` encapsulates configuration; WS-Security/WSS4J and WS-SecurityPolicy support diverse enterprise security requirements with the right versions and modules. When a partner provides a WSDL + policy requiring XML signatures, encryption, timestamps, tokens, or MTOM, check whether the **specific runtime** supports the exact profile and configuration.

**Do not conflate these three concepts:**

| Concept | What is it responsible for? | Examples |
|---|---|---|
| API/specification | Programming conventions and portable semantics | `@WebService`, `BindingProvider` from Jakarta XML WS |
| Runtime/framework | Dispatching, SOAP binding, transport, security, lifecycle | Apache CXF, Eclipse Metro; Spring-WS is a SOAP framework with its own API |
| Contract | XML interface that systems commit to exchanging | `orders.xsd`, `orders.wsdl`, faults, and communication policies |

Using **Spring Framework/Boot** to manage CXF beans does not turn CXF into Spring-WS either: CXF's `@WebService`/SEI and Spring-WS's `@Endpoint`/`@PayloadRoot` belong to two different dispatch mechanisms.

## 6. Same business logic, two ways to build an endpoint

Suppose the WSDL defines an operation to fetch order status:

| Step | Spring-WS | JAX-WS running on CXF |
|---|---|---|
| Contract creation | Write XSD, define/publish WSDL, and control QNames | Receive WSDL, run `wsdl2java` to generate SEI/JAXB; also supports Java-first if no contract exists yet |
| Handler authoring | `@Endpoint`, `@PayloadRoot(namespace, localPart)` | Class implementing the generated SEI, typically with `@WebService` |
| Dispatch | Matches root element in SOAP Body to the right method | Matches service/port/operation per WSDL binding to the method |
| Data handling | JAXB or XML `Source`/DOM; choose your separation from domain | Data binding via runtime and SEI; methods can use generated Java types |
| Client | `WebServiceTemplate.marshalSendAndReceive(...)` | `Service.getPort(...)`, call proxy methods or CXF client |
| Infrastructure extensions | Spring-WS interceptors, fault resolvers, security interceptors | CXF interceptors, handlers, features, WS-* policies |

**Scenario A — internal team controls XSD, Java changes frequently:** Spring-WS keeps the boundary between XML requests and business use cases explicit; the JAXB model can stay independent of domain entities.

**Scenario B — partner provides a large WSDL with many operations and WS-SecurityPolicy:** JAX-WS via CXF is often convenient thanks to WSDL-generated code, proxies, and runtime extensions. Still, verify the concrete WSDL because code-generation tools have their own binding rules.

**Scenario C — system needs the JAX-WS API and potential runtime portability:** coding to the specification reduces vendor lock-in for basic service/port layers; however, any extension APIs, policies, interceptors, and deployment configs must still be reviewed when switching runtimes.

## 7. SOAP Faults, validation, security: who does what?

Operational aspects are where **SOAP standards**, **contracts**, and **framework-specific capabilities** are easily confused.

### 7.1 Business errors and SOAP Faults

A SOAP Fault is a **SOAP-formatted error message**, not an arbitrary HTTP error or Java stack trace. A WSDL can declare *modeled faults*, often carrying an XSD-defined `detail` section. Therefore, business APIs must align on error codes, SOAP fault codes/reasons, and `detail` structures with partners.

- Spring-WS: can use `SoapFaultMappingExceptionResolver` or a custom resolver to map exceptions to faults; `EndpointExceptionResolver` operates at the endpoint layer.
- JAX-WS/CXF: faults declared in the WSDL can map to checked exceptions (typically annotated with `@WebFault`); the runtime also handles undeclared faults and `SOAPFaultException` depending on the case.
- Both: **never return internal Java exceptions directly** to partners; restrict sensitive information and test the actual fault structure sent over the wire.

### 7.2 XSD validation and XML protection

Generating JAXB classes from XSD **does not automatically** guarantee every SOAP request is fully schema-validated at runtime. With Spring-WS, `PayloadValidatingInterceptor` can validate XML payloads against XSD; with CXF, schema validation can be enabled via mechanisms matching your version/binding. Even after validation, business checks are still required, such as verifying the order exists or the caller is authorized.

At the XML parser layer, configure defenses against risks like XXE, external entities, and excessive resource consumption; untrusted DTDs/external schemas must not be fetched automatically in the pipeline. Payload size limits, timeouts, and safe logging also belong to application/infrastructure configuration and are not solved by the WSDL.

### 7.3 TLS, WS-Security, and signatures

**TLS/HTTPS** protects the transport channel between two connected endpoints. **WS-Security** places tokens, XML signatures, XML encryption, and timestamps at the SOAP message level; it is especially critical when messages traverse intermediaries or when partners mandate specific security policies. These are two complementary layers that often need to work together.

- Spring-WS has a security module using **WSS4J**, commonly configured via `Wss4jSecurityInterceptor`.
- CXF integrates **WSS4J** via interceptors and can process **WS-SecurityPolicy** requirements depending on modules/runtime.
- **The JAX-WS API alone does not guarantee** specific WS-Security features; inspect the runtime and active policy/profile.

Managing keystores, truststores, certificates, key rotation, certificate chain verification, replay protection, and business authorization remains the responsibility of the application and operations team. Having a valid certificate **does not mean** the sender is authorized to invoke every operation.

## 8. Compatibility and pitfalls when switching stacks

A migration from Spring-WS to CXF, or swapping a JAX-WS runtime, is compatible only when **the contract and over-the-wire messages** still satisfy real clients.

| Item to verify | Why does it matter? |
|---|---|
| `targetNamespace`, request/response element QNames | Wrong namespace or XML name prevents the endpoint from routing |
| WSDL `portType`, operations, `message`, `binding`, `service/port` | Clients generate code from WSDL, not from server-chosen method names |
| SOAP 1.1 / SOAP 1.2, HTTP `Content-Type`, SOAPAction (if required by binding) | The two SOAP versions and dispatch rules are not completely uniform |
| Document/literal, wrapped/bare, XML element order, optional/nil | Directly affects JAXB/SEI and client parsing |
| Fault codes, `detail`, and HTTP status on error | Clients may depend strictly on fault schema and behavior |
| WS-Addressing, MTOM, WS-Security, signatures, algorithms, and certificates | Two systems can understand basic SOAP yet disagree on extensions/policies |
| Published WSDL, endpoint address, and reverse proxy path | Dynamic WSDLs may expose internal URLs, breaking external clients |

A practical testing workflow for enterprise integrations:

1. **Lock the contract:** store the partner-approved WSDL/XSD; verify dependencies and namespaces of all imported schemas.
2. **Generate an independent client:** test at least one client built with the consumer's tooling/stack (e.g., Java CXF/JAX-WS or .NET), not just internal calls sharing the same marshaller.
3. **Compare messages:** capture sample SOAP requests/responses and faults; verify QNames, namespaces, content types, headers, and actual values.
4. **Test error cases:** invalid schema, missing data, insufficient permissions, invalid certificates, expired tokens, timeouts, and retries where appropriate.
5. **Verify deployment:** TLS, WS-SecurityPolicy, gateway/proxy paths, actual WSDL URLs, and compatibility after library upgrades.

Example common bug: a system expects `<ord:GetOrderRequest>`, but after switching to code-first JAX-WS, the new WSDL generates a wrapper operation `<ord:getOrderStatus>`. The Java service starts up fine, yet existing clients send messages **per the old contract** and fail. The root cause is a **changed contract**, not general SOAP incompatibility between frameworks.

## 9. How to choose between Spring-WS and CXF/JAX-WS

| Context | Preferred direction | Things to confirm |
|---|---|---|
| Designing new SOAP services, XSD as source of truth, team uses Spring | **Spring-WS** | WSDL, payload mapping, JAXB, validation, fault, and security interceptors |
| WSDL-first from partner; many operations and Java port proxies | **JAX-WS with a runtime like CXF** | Generated SEI, binding style, namespace packages, WS-* features |
| Complex policies: signing, encryption, WS-Addressing, MTOM | **Evaluate CXF** against actual policy profiles | CXF/WSS4J modules, compatibility, and algorithm/certificate configs |
| Want code based on Jakarta XML WS specification | **JAX-WS API** + chosen runtime | Portability and runtime-dependent extensions |
| Spring-WS already runs reliably, contract unchanged | **Keep Spring-WS** if it meets requirements | Do not migrate solely because the other side uses a CXF/JAX-WS client |

These are **selection criteria**, not claims that one framework is always superior. Stability of the XML contract, operational maturity, and partner requirements usually matter far more than library names.

## 10. Thought exercise and self-assessment checklist

**Scenario:** A bank sends `PaymentStatusRequest` under WSDL 1.1, requiring SOAP 1.1 over HTTPS, XML signature on the SOAP Body, timestamp, XSD-defined faults, and accepting only the `urn:bank:payment:v2` namespace.

Try answering on your own before reading the hints:

1. If writing the server in Spring-WS, which component matches `PaymentStatusRequest`? **Hint:** `@PayloadRoot` and endpoint mapping; not simply the Java method name.
2. If using JAX-WS via CXF, what serves as the endpoint interface? **Hint:** the SEI generated from the WSDL and the class implementing it; CXF acts as the runtime.
3. Does enabling HTTPS alone satisfy the SOAP Body signature requirement? **No.** You must configure WS-Security and validate signatures and timestamps per the partner policy.
4. If JAXB unmarshalling succeeds, is the request guaranteed to satisfy all XSD and business constraints? **No.** Dedicated schema validation and business checks are required.
5. If switching from Spring-WS to CXF while keeping the same WSDL, is that enough to conclude compatibility? **Not yet.** You must test actual SOAP exchanges, headers, faults, signatures, certificates, endpoints, and error behavior.

Checklist before starting a contract-first SOAP project:

- [ ] Canonical XSD/WSDL is in place with an owner for versioning/compatibility.
- [ ] Team clearly understands the differences between the JAX-WS API, CXF runtime, and Spring-WS framework.
- [ ] Clear choice on whether routing uses payload QName or operation/SEI.
- [ ] Explicit strategy for XML binding, schema validation, and fault mapping.
- [ ] Identified SOAP version, transport, WS-SecurityPolicy, and certificate requirements.
- [ ] SOAP exchange tests using an independent client and golden sample messages.

**Conclusion:** With **Spring Web Services**, the core mindset is *XML contract → SOAP message → payload-routed endpoint → business logic*. With **JAX-WS**, applications program around *service/port/operation* using a standard API; with **Apache CXF**, a concrete runtime brings that model to life for enterprise integrations. Grasping these boundaries helps design XSD/WSDL cleanly from the start, preserve interoperability, and place JAXB, SOAP Faults, interceptors, and WS-Security in their proper roles.
