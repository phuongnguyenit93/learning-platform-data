# @Endpoint and the Responsibility of Translating Messages to Business Calls

In **Spring Web Services (Spring-WS)**, `@Endpoint` marks a component that handles SOAP at the **integration boundary**. It receives an XML message conforming to the XSD/WSDL, converts the data into a form the application understands, orchestrates the call to the business service, and converts the result back into an **XML payload** matching the contract. An endpoint should not take on database queries, business logic processing, TLS configuration, or manual WS-Security signature verification.

This lesson belongs to the **Endpoint Construction** chapter of the `SPRING_WEB_SERVICES` module. We apply the **contract-first** approach: define the XSD/WSDL first, generate JAXB classes to map XML, build a thin endpoint that delegates to an application service, handle errors via SOAP Faults, and test the end-to-end flow. The goal is to clearly distinguish **the endpoint's responsibilities** from **the responsibilities of each surrounding layer**.

The code snippets below illustrate Spring-WS 4.x on Java 17+ with Jakarta JAXB. The generated JAXB class names depend on the XSD code generation tool; if you use an older generation of Spring-WS/JAXB, adjust the dependencies and packages accordingly.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the meaning of `@Endpoint` and the roles of `@PayloadRoot`, `@RequestPayload`, and `@ResponsePayload`.
2. Describe the path from a SOAP Envelope to `MessageDispatcher`, mapping, adapter, endpoint, and application service.
3. Design a thin endpoint: **receive payload → boundary checks → translate → invoke business logic → translate result**.
4. Distinguish between the **JAXB contract model**, **application command/query**, and **domain model**.
5. Build a contract-first endpoint whose QName and response type match the XSD/WSDL, including cases requiring `JAXBElement`.
6. Categorize validation, authorization, SOAP Faults, logging, XML security, and WS-Security into their appropriate processing layers.
7. Write tests proving the endpoint is routed and returns contract-compliant XML/SOAP Faults, rather than only unit-testing the Java method directly.

## 1. Running Scenario: Order Lookup

Suppose a SOAP service provides a `GetOrder` operation. The client sends a `GetOrderRequest` containing an order ID, and the server returns a `GetOrderResponse` with the order ID and its state.

### 1.1. The XSD Contract Before the Endpoint Exists

Sample file `orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
      <xs:pattern value="[A-Z0-9-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="OrderStateType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="CREATED"/>
      <xs:enumeration value="SHIPPED"/>
      <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="ord:OrderIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="ord:OrderIdType"/>
        <xs:element name="state" type="ord:OrderStateType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

The two **global** elements have QNames:

~~~text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v1}GetOrderResponse
~~~

The contract specifies the namespace URI, local name, types, and child element order. With `elementFormDefault="qualified"`, `orderId` and `state` also belong to the namespace `urn:example:orders:v1`. Prefixes in XML may vary; **the namespace URI is the identity**, not the prefix string.

This XSD only describes the data. Whether an order ID exists, whether the caller has permission to view it, or whether the query requires pagination are **business/authorization rules**, not something the XSD decides on its own.

### 1.2. Request and Response on the Wire

SOAP 1.1 request:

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

Successful SOAP 1.1 response:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-42</ord:orderId>
      <ord:state>CREATED</ord:state>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

**The endpoint typically works with the payloads** `GetOrderRequest` and `GetOrderResponse`, without manually constructing or reading the entire `Envelope`. SOAP Headers, protocol versions, HTTP transport, and SOAP Faults are handled by the appropriate Spring-WS components.

### 1.3. WSDL Connects the Operation to the Two Elements

In document/literal WSDL 1.1, the `GetOrder` operation has input/output referencing the global elements in the XSD. When publishing via `DefaultWsdl11Definition`, the `Request`/`Response` suffix on global element names is a convention used to infer the operation. If using a static WSDL, each `wsdl:part/@element` must also point to the exact QName.

The key takeaway: the WSDL describes **the interface partners see**, whereas `@Endpoint` determines **the Java implementation that receives the payload**. Spring-WS does not automatically generate business logic from a WSDL operation.

## 2. Where Does `@Endpoint` Sit in the Spring-WS Architecture?

A typical successful request flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant Client as SOAP Client
    participant Servlet as MessageDispatcherServlet
    participant Dispatcher as MessageDispatcher
    participant Mapping as EndpointMapping
    participant Interceptor as EndpointInterceptor
    participant Adapter as EndpointAdapter
    participant Endpoint as OrdersEndpoint
    participant Service as OrderQueryService

    Client->>Servlet: HTTP POST /ws + SOAP Envelope
    Servlet->>Dispatcher: MessageContext (request)
    Dispatcher->>Mapping: Find endpoint by payload QName
    Mapping-->>Dispatcher: EndpointInvocationChain
    Dispatcher->>Interceptor: handleRequest (schema/security...)
    Interceptor-->>Dispatcher: Allow processing
    Dispatcher->>Adapter: Select adapter and invoke endpoint
    Adapter->>Adapter: Resolve @RequestPayload into JAXB
    Adapter->>Endpoint: getOrder(request)
    Endpoint->>Service: getVisibleOrder(orderId)
    Service-->>Endpoint: OrderSnapshot
    Endpoint-->>Adapter: GetOrderResponse
    Adapter->>Adapter: Write @ResponsePayload to XML
    Dispatcher->>Interceptor: handleResponse + afterCompletion
    Dispatcher-->>Servlet: MessageContext (response)
    Servlet-->>Client: HTTP SOAP response
~~~

Cases involving a SOAP Fault, an interceptor rejecting the request, an adapter not supporting the method signature, or mapping failing to find an endpoint take different branches. **Do not assume every branch automatically generates a SOAP Fault or always returns the same HTTP status**; the outcome depends on the exception resolver configuration, SOAP version, and transport.

Each component has a distinct responsibility:

| Component | Job | Should Not Be Confused With |
| --- | --- | --- |
| `MessageDispatcherServlet` | Receives HTTP/SOAP via servlet URL, coordinates messages, and publishes WSDL/XSD | A place for order business logic |
| `MessageDispatcher` | Coordinates mapping, adapter, interceptors, and exception resolvers | A specific endpoint method |
| `EndpointMapping` | Selects an endpoint by QName, SOAPAction, or WS-Addressing when configured | JAXB unmarshalling |
| `EndpointAdapter` | Invokes the selected method, resolves arguments, and writes the result | Business service |
| `@Endpoint` | Boundary class receiving/sending XML payloads | `@RestController` handling REST/JSON |
| `OrderQueryService` | Applies query rules and authorization checks to read an order | SOAP transport |
| `EndpointExceptionResolver` | Helps translate exceptions into SOAP Faults | Automatically defining the full fault contract |

`@Endpoint` is a Spring stereotype for web service components. It does not mean the method is invoked directly via a URL like `GET /orders/{id}`. In SOAP, multiple operations can pass through the same HTTP endpoint `POST /ws` and be selected via **message content/metadata**.

## 3. Three Primary Annotations in a Contract-First Endpoint

### 3.1. `@Endpoint`: Registering a Class for SOAP Handling

Example:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;

@Endpoint
public class OrdersEndpoint {
    // Handler methods are registered via mapping annotations.
}
~~~

With component scanning and appropriate Spring-WS configuration, this class becomes a bean inspected by endpoint mappings. Simply adding `@Endpoint` is not enough for routing: you need methods with mapping annotations or custom mappings.

### 3.2. `@PayloadRoot`: Selecting a Method Based on QName

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest")
~~~

`PayloadRootAnnotationMethodEndpointMapping` uses the QName of the **root element inside the SOAP Body** to locate the handler. For contract-first document/literal services, this is usually the clearest and most resilient strategy.

Distinguish the following requests:

| Root Payload | Matches Mapping Above? | Reason |
| --- | --- | --- |
| `<o:GetOrderRequest xmlns:o="urn:example:orders:v1">` | Yes | Matching URI + local name |
| `<GetOrderRequest xmlns="urn:example:orders:v1">` | Yes | Default namespace still produces the same QName |
| `<o:GetOrderRequest xmlns:o="urn:example:orders:v2">` | No | Different namespace version |
| `<GetOrderRequest>` with no namespace declared | No | QName has no namespace |

Do not alter `localPart` just to match a Java method name or JAXB class name: it must match the **global element** published by the WSDL/XSD.

### 3.3. `@RequestPayload` and `@ResponsePayload`: Input and Output Data

~~~java
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // ...
}
~~~

`@RequestPayload` tells the adapter that a parameter should be resolved from the XML payload. `@ResponsePayload` tells the adapter that the method's return value should be marshalled into the XML response payload.

Different parameter/return forms are supported depending on the configured adapter/resolvers: JAXB objects with `@XmlRootElement`, `JAXBElement<T>`, `Source`, DOM, and others. **Not every Java type is automatically supported** just because it has the annotation. If the schema generates a named complex type without a root annotation, you must use `JAXBElement`/`ObjectFactory` according to the actual binding.

If a method uses `void` or returns `null`, do not assume it satisfies a request-response contract: it may fail to produce the required `GetOrderResponse` payload. Design the operation type properly and test the output XML.

## 4. Designing a Thin Endpoint: The Translation Boundary

A well-structured endpoint typically performs only six responsibilities near the communication boundary:

1. **Receive the message** converted by Spring-WS into JAXB or a supported XML representation.
2. **Check communication preconditions** when no other layer handles them (e.g., required fields, identifier semantics), without duplicating all domain validation.
3. **Map the payload to application input** such as a command/query, without leaking the SOAP model arbitrarily into the domain.
4. **Invoke the injected application service**, which handles transactions, authorization, idempotency, and business rules.
5. **Map the application result to the response contract** with the exact QName, fields, and XSD types.
6. **Allow policy-driven exceptions** to be translated into SOAP Faults via an exception resolver; do not manually fabricate error XML inside a success response.

A layered diagram:

~~~mermaid
flowchart TD
    X["SOAP XML + WS-Security Header"] --> I["Spring-WS infrastructure<br/>dispatcher, mapping, adapters, interceptors"]
    I --> E["@Endpoint<br/>XML contract ↔ application DTO"]
    E --> A["Application service<br/>use case, orchestration, authorization"]
    A --> D["Domain model/rules"]
    A --> R["Repository / external integration"]
    A --> E
    E --> I
    I --> Y["SOAP response or SOAP Fault"]
~~~

Do not pass `WebServiceMessage`, `JAXBElement`, `SoapHeader`, or `MessageContext` deep into the domain layer unless the application genuinely has that integration need. When a business service has to know a SOAP namespace to decide an order's state, that is a sign of inverted layer dependencies.

### 4.1. Who Owns the Translation?

| Task | Primary Responsible Component |
| --- | --- |
| SOAP Envelope ↔ Spring-WS message | Message factory/transport + Spring-WS infrastructure |
| Selecting method from payload QName | EndpointMapping |
| Payload XML ↔ JAXB object | EndpointAdapter/argument resolver/OXM |
| JAXB object ↔ application query/command | Mapper at the endpoint boundary (or dedicated mapper) |
| Order lookup rules, view authorization checks | Application/domain service |
| Domain result ↔ JAXB response | Mapper at the endpoint boundary |
| JAXB response ↔ payload XML | EndpointAdapter/return value handler/OXM |
| XSD validation / WS-Security | Interceptor or corresponding configured layer |
| Exception ↔ SOAP Fault | EndpointExceptionResolver/fault handler |

Keeping this boundary clear makes it possible to revise the XSD/JAXB or switch SOAP versions without forcing the entire domain logic to change.

## 5. Java Example: From JAXB Request to Business Call

Suppose from the XSD in section 1, XJC generates types in package `com.example.orders.contract.v1`:

- `GetOrderRequest` with `getOrderId()`.
- `GetOrderResponse` with `setOrderId(...)` and `setState(...)`.
- `OrderStateType` as a JAXB enum matching the three values `CREATED`, `SHIPPED`, `CANCELLED`.

This shape is common for **global elements containing an anonymous complex type**; different generators and external bindings can produce different structures. Before using the code, inspect the actual generated classes and `ObjectFactory`.

### 5.1. SOAP-Independent Application Input/Result

~~~java
// Pure application/domain types, with no SOAP/JAXB annotations.

public record GetOrderQuery(String orderId) {
}

public enum OrderState {
    CREATED, SHIPPED, CANCELLED
}

public record OrderSnapshot(
        String orderId,
        OrderState state) {
}

public interface OrderQueryService {
    OrderSnapshot getVisibleOrder(GetOrderQuery query);
}
~~~

These are **conceptual declarations**, placed in separate Java files following the rule of one public top-level type per file. `getVisibleOrder` must resolve the authenticated identity and enforce view permissions based on a trusted security context/policy, not merely on the caller-supplied `orderId`.

A real implementation may use repositories and authorization policies. The endpoint does not need to know about SQL queries, transactions, or cache/database lookup order.

### 5.2. Mapper Separated from the Handler

~~~java
import org.springframework.stereotype.Component;

// JAXB and application model imports omitted for brevity.
@Component
public class OrderSoapMapper {

    public GetOrderQuery toQuery(GetOrderRequest request) {
        return new GetOrderQuery(request.getOrderId());
    }

    public GetOrderResponse toResponse(OrderSnapshot result) {
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(result.orderId());

        // Assumes JAXB and domain enum values share the same names.
        response.setState(OrderStateType.valueOf(result.state().name()));
        return response;
    }
}
~~~

This mapper illustrates a straightforward mapping. In larger systems, translation may involve dates/times with timezones, `BigDecimal` and currencies, collections, optional/nil fields, enum versions, error codes, and identifier formats. **Do not force the mapper to make business decisions**: for example, whether a `SHIPPED` order can be cancelled is a use-case decision, not an enum-to-string conversion.

Separating the mapper also makes it easy to unit-test alignment between domain results and SOAP responses without starting the entire servlet container.

### 5.3. Complete Structural Endpoint

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String ORDERS_NS =
        "urn:example:orders:v1";

    private final OrderQueryService orderQueryService;
    private final OrderSoapMapper mapper;

    public OrdersEndpoint(
            OrderQueryService orderQueryService,
            OrderSoapMapper mapper) {
        this.orderQueryService = orderQueryService;
        this.mapper = mapper;
    }

    @PayloadRoot(
        namespace = ORDERS_NS,
        localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        GetOrderQuery query = mapper.toQuery(request);
        OrderSnapshot result = orderQueryService.getVisibleOrder(query);
        return mapper.toResponse(result);
    }
}
~~~

The `getOrder` method performs the exact job of a **boundary adapter**:

- Input is a JAXB request belonging to the SOAP contract.
- Translates to a pure application `GetOrderQuery`.
- Invokes `OrderQueryService`.
- Translates `OrderSnapshot` back to the contract JAXB response.

It does **not** build a SOAP Envelope manually, query the database, write HTTP cookies, or manually verify digital signatures. If the server must check view permissions on the order, use a testable service/security policy backed by the authenticated identity from the security layer.

### 5.4. Data Flow to Distinguish

~~~text
<ord:GetOrderRequest>             ← XML element, XSD/WSDL
         │
         ▼ JAXB unmarshal / endpoint adapter
GetOrderRequest                   ← Java contract DTO
         │
         ▼ OrderSoapMapper
GetOrderQuery                     ← Application input
         │
         ▼ OrderQueryService
OrderSnapshot                     ← Application/domain result
         │
         ▼ OrderSoapMapper
GetOrderResponse                  ← Java contract DTO
         │
         ▼ JAXB marshal / endpoint adapter
<ord:GetOrderResponse>            ← XML element, XSD/WSDL
~~~

Generating Java contract objects is the job of binding; defining business rules is the job of the domain/application. Both layers might share types in a small demo, but separating them generally keeps the SOAP contract stable as internals evolve.

## 6. `JAXBElement` When Classes Lack `@XmlRootElement`

The example in section 5 assumed XJC generated root classes directly. Another schema might declare:

~~~xml
<xs:complexType name="GetOrderRequestType">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
  </xs:sequence>
</xs:complexType>

<xs:element name="GetOrderRequest"
            type="ord:GetOrderRequestType"/>
~~~

With this pattern, XJC typically generates `GetOrderRequestType` **without** `@XmlRootElement`, and `ObjectFactory` provides `createGetOrderRequest(value)` returning `JAXBElement<GetOrderRequestType>`. Marshalling a type directly without a root element declaration can cause JAXB to fail with a missing `@XmlRootElement` error.

Example endpoint variant—**do not register simultaneously with the method using the same QName in section 5**:

~~~java
import jakarta.xml.bind.JAXBElement;

// Assumes ObjectFactory/GetOrderRequestType/
// GetOrderResponseType are generated from the corresponding XSD.

@PayloadRoot(
    namespace = ORDERS_NS,
    localPart = "GetOrderRequest")
@ResponsePayload
public JAXBElement<GetOrderResponseType> getOrderTyped(
        @RequestPayload JAXBElement<GetOrderRequestType> element) {

    GetOrderRequestType xmlValue = element.getValue();
    GetOrderQuery query = new GetOrderQuery(xmlValue.getOrderId());

    OrderSnapshot result = orderQueryService.getVisibleOrder(query);

    GetOrderResponseType responseValue =
        objectFactory.createGetOrderResponseType();
    responseValue.setOrderId(result.orderId());
    responseValue.setState(
        OrderStateType.valueOf(result.state().name()));

    return objectFactory.createGetOrderResponse(responseValue);
}
~~~

`objectFactory` here is a field/bean from the corresponding generated JAXB model; this method snippet **only illustrates the variant**, so it and its dependencies must be added to a real class. The crucial point is that **the response QName** is attached via `createGetOrderResponse(...)`. `javax.xml.namespace.QName` remains Java's standard QName type even when `JAXBElement` comes from `jakarta.xml.bind`.

Do not assume that simply adding a `Jaxb2Marshaller` bean will automatically make **every** method parameter form supported. The handler signature must be compatible with the argument resolvers/return value handlers of `DefaultMethodEndpointAdapter` in your active Spring-WS configuration. When issues arise, inspect the JAXB annotations and actual return type rather than arbitrarily altering QNames in the XSD.

## 7. Validation Responsibility: The Endpoint Should Not Be a Manual XML Validator

Exchanged data undergoes at least three layers of checks:

| Layer | Key Questions | Example |
| --- | --- | --- |
| **XML / XSD validation** | Are the root QName, types, order, required fields, and cardinality valid? | `orderId` present, matches regex, correct namespace |
| **Application/domain validation** | Does the data make business sense and does system state permit the operation? | Order exists, state allows retrieval |
| **Authorization/security** | Is the authenticated identity permitted to read this order? | Caller may only view orders within their scope |

To validate against XSD at the SOAP boundary, you can use `PayloadValidatingInterceptor`:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
@EnableWs
public class OrdersSoapValidationConfig implements WsConfigurer {

    @Bean
    public PayloadValidatingInterceptor ordersPayloadValidator() {
        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setSchema(
            new ClassPathResource("xsd/orders-v1.xsd"));
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        return validator;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(ordersPayloadValidator());
    }
}
~~~

**API note:** the example uses the `setSchema(Resource)` setter from `AbstractValidatingInterceptor` in Spring-WS. If a project uses an `XsdSchema` bean, you can use `setXsdSchema(...)` according to its API. The resource path is a **runtime** classpath location, not the `src/main/resources` filesystem path. `@EnableWs` should be configured appropriately for your application to avoid unintended duplicate servlets/configurations.

When `setValidateResponse(true)` is enabled, the server's XML response can also be checked against the schema, which is helpful in development and testing. For production, weigh the performance overhead and how invalid responses should be handled. Depending on validator configuration and SOAP version, invalid requests may be rejected and produce a SOAP Fault; verify the actual fault code/reason/detail rather than assuming all cases yield the exact same response.

### 7.1. Do Not Equate `required=true` with Validation

JAXB annotations such as `@XmlElement(required=true)` are binding metadata. They **do not guarantee** that every marshal/unmarshal will enforce all `xs:minLength`, `xs:sequence`, or `maxOccurs` constraints if you have not enabled proper schema validation. Nor should the endpoint simply call `request.getOrderId()` and assume everything is valid.

A critical distinction is whether requests actually pass through the configured validator: a unit test calling `OrdersEndpoint.getOrder(...)` directly **bypasses** interceptors unless the test explicitly invokes them.

### 7.2. XSD Cannot Replace Authorization

`GetOrderRequest.orderId` is an externally supplied parameter. An order ID `ORD-42` that conforms to the XSD does not prove the caller is authorized to view that order's data. Authentication/authorization must use an identity verified from the channel or a token/signature according to policy, and enforce access scope in the application layer.

**Avoid this pitfall:** accepting a `buyerId` in the Body and treating it as a trusted identity. When designing `getVisibleOrder(...)`, ensure you pass or retrieve a trusted principal and check specific permissions, rather than merely checking XML shape.

## 8. SOAP Faults: Endpoints Should Not Disguise Errors as Success Responses

Consider three scenarios:

1. **XML contract violation**: e.g., `GetOrderRequest` is missing `orderId`; validation rejects it.
2. **Valid contract request that fails business rules**: e.g., the order does not exist.
3. **Transient system failure**: e.g., the database is unreachable.

An appropriate design has the business/application service throw meaningful exceptions, and `EndpointExceptionResolver` translate exceptions into SOAP Faults according to the contract. Avoid returning:

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
  <ord:orderId></ord:orderId>
  <ord:state>ERROR</ord:state>
</ord:GetOrderResponse>
~~~

The XML above also **violates the sample XSD**: `orderId` cannot be empty and `ERROR` is not in the `OrderStateType` enum. Even if the schema were loosened to allow it, using a "success response + ERROR string" makes it difficult for clients to distinguish faults from valid business states.

Suggested error mapping conventions:

| Exception / Scenario | Meaning | Recommended Handling |
| --- | --- | --- |
| XML violates XSD | Client sent a contract-invalid message | Request-side SOAP Fault (SOAP 1.1 typically Client; SOAP 1.2 typically Sender) |
| `OrderNotFoundException` | Well-formed Order ID does not exist | SOAP Fault with a stable business code, if required by contract |
| `OrderAccessDeniedException` | Authenticated identity lacks permission | Reject per security policy; do not leak order details |
| Infrastructure timeout | Unable to perform lookup | Server-side fault or transport error, with clear retry policy |
| JAXB fails to produce contract response | Implementation defect | Controlled logging; return appropriate server fault |
| WS-Security validation failure | Invalid signature/token/timestamp | Rejected by security interceptor/fault handler |

In Spring-WS, `SoapFaultMappingExceptionResolver`, `SoapFaultAnnotationExceptionResolver`, or custom exception resolvers can be used as needed. **Do not assume** every Java exception automatically produces a fault detail matching the XSD/WSDL: you must configure the resolver, fault code, message, and detail, and test against the target SOAP version.

### 8.1. Sample SOAP 1.1 Fault

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Order not found</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

This is an illustrative structure. If the contract requires an `ORDER_NOT_FOUND` code so clients can decide how to react, design a **fault detail** element with a schema and standardized mapping rather than forcing clients to match against `faultstring` text. SOAP 1.2 uses a different Fault structure, so do not reuse the 1.1 template verbatim.

## 9. Interceptors, SOAP Headers, and Security: Do Not Stuff Them into the Handler

A SOAP request may carry Headers containing a correlation ID, WS-Security token, signature, or WS-Addressing metadata. The endpoint should not manually parse raw XML strings from Headers to make authentication decisions:

| Concern | Appropriate Place | Notes |
| --- | --- | --- |
| XML schema validation | `PayloadValidatingInterceptor` / schema validation | Validates structure against XSD |
| Correlation ID and tracing | Interceptor/logging infrastructure | Do not log full sensitive payloads |
| WS-Security signature, timestamp, token | `Wss4jSecurityInterceptor` and security stack | Verify signatures using a dedicated library |
| TLS/mTLS and certificate checks | Transport/container/gateway | Verify trust chain, hostname, and client certs per policy |
| Caller's permission to view order | Application service/security policy | Do not trust identity claims from the Body |
| Translating request to business query | Endpoint/mapper | Not WSS4J's responsibility |
| Querying the order | Application/domain service | Not the SOAP transport's responsibility |

**Key architectural point:** `EndpointInterceptor` typically sits in the invocation chain **after endpoint mapping**. Therefore, you cannot assume an endpoint-bound interceptor protects HTTP requests that fail to match a mapping. Defensive layers at the gateway, servlet/filter, and transport must still be configured independently for their proper scope.

### 9.1. XML Security Does Not End at JAXB Unmarshalling

XML parsers must be configured against XXE/external DTDs according to the provider and parsing method, with limits on request size, XML depth, and processing time. For signed messages, ensure the verified element is **the exact element the endpoint processes**, preventing XML signature wrapping attacks where one node is signed while a different node is consumed by the business service.

Avoid broad XPath expressions like `//*[local-name()='GetOrderRequest']` to extract whatever looks like a request and bypass standard QName routing and security context. Routing via `@PayloadRoot` keeps namespace/version as part of the contract and helps prevent selecting the wrong element.

## 10. When Should an Endpoint Process XML Directly?

Not every system uses JAXB for every operation. Spring-WS supports approaches such as `Source`, DOM, or other payload models depending on the adapter/resolvers.

Skeleton example of a `Source`-based handler:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest")
@ResponsePayload
public Source handleRaw(@RequestPayload Source payload) {
    // Perform controlled XML transformation, returning an XSD-valid Source.
    // Must ensure safe parser settings, validation, and resource limits.
    return responseSource;
}
~~~

This is merely a **signature illustration**, without `responseSource` or actual processing code. Do not register this handler concurrently with the JAXB handler in section 5 for the same QName, or endpoint selection will become ambiguous or fail configuration validation. When working directly with XML, the application must have a specific technical reason (semi-structured integration, streaming, or complex document processing) and tightly control namespaces, parsers, XPath, and validation.

For schema-driven business operations, **JAXB contract model + mapper + application service** is typically easier to test and maintain than writing raw XPath directly inside endpoints.

## 11. Endpoints and SOAP Clients Are Two Sides of the Same Contract

On the client side, `WebServiceTemplate` can use `Jaxb2Marshaller` to:

~~~text
GetOrderRequest Java object
        │ marshal
        ▼
<GetOrderRequest> XML payload
        │ Spring-WS wraps in SOAP Envelope
        ▼
HTTP POST /ws
        │ server dispatches to @Endpoint
        ▼
<GetOrderResponse> XML payload
        │ unmarshal
        ▼
GetOrderResponse Java object
~~~

If the client uses `JAXBElement<T>` because the type lacks `@XmlRootElement`, build the wrapper via `ObjectFactory` to ensure the correct QName. If the SOAP 1.1 binding requires a specific `SOAPAction`, the client must send the action defined by the WSDL; in Spring-WS, `SoapActionCallback` can be used.

On the endpoint side, `@PayloadRoot` selects handlers by QName. If the application routes via `@SoapAction` or WS-Addressing `@Action`, align the metadata with the WSDL/clients and test behavior when metadata conflicts. **Successful routing does not mean the request is authenticated or business-valid.**

## 12. Testing: Calling the Java Method Directly Is Not Enough

A test like:

~~~java
GetOrderResponse result = ordersEndpoint.getOrder(request);
~~~

only tests part of the flow: mapping and service invocation (when given appropriate mocks). It **does not** prove that `MessageDispatcher` selects the right handler, JAXB parses the XML, validation/WS-Security interceptors execute, or wire-level SOAP Faults match the contract.

At least three complementary test layers are needed.

### 12.1. Unit Testing Endpoint Orchestration

Mock `OrderQueryService` and use either a real or mocked `OrderSoapMapper` depending on the test goal:

~~~java
@Test
void mapsSoapRequestToApplicationQuery() {
    GetOrderRequest request = new GetOrderRequest();
    request.setOrderId("ORD-42");

    when(orderQueryService.getVisibleOrder(
        new GetOrderQuery("ORD-42")))
        .thenReturn(new OrderSnapshot("ORD-42", OrderState.CREATED));

    GetOrderResponse response = ordersEndpoint.getOrder(request);

    assertEquals("ORD-42", response.getOrderId());
    assertEquals(OrderStateType.CREATED, response.getState());
    verify(orderQueryService)
        .getVisibleOrder(new GetOrderQuery("ORD-42"));
}
~~~

The snippet above is an **illustrative test** assuming JUnit/Mockito are configured; `GetOrderQuery` is a Java record, so equality is value-based. This test verifies Java orchestration/mapping, not that WSDL/XSD/SOAP work end-to-end.

### 12.2. Testing Spring-WS Dispatching and XML Payloads

Use `MockWebServiceClient` to send requests through Spring-WS infrastructure:

~~~java
// Assumes applicationContext and XML fixtures are prepared.
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

client.sendRequest(
        withPayload(new StringSource(getOrderRequestPayloadXml)))
      .andExpect(
        payload(new StringSource(expectedResponsePayloadXml)));
~~~

The static factories `withPayload` and `payload` belong to Spring-WS Test, while `StringSource` is Spring's XML utility. `getOrderRequestPayloadXml` here is the **root request element content**, not the full SOAP Envelope when using `withPayload(...)`.

When running tests with a stubbed/mocked service, ensure the application context includes the proper mappings, adapters, JAXB bindings, and interceptors. Testing this way exercises far more layers than calling Java methods directly.

### 12.3. Intentional Test Matrix

| Scenario | Expectation | Verified Behavior |
| --- | --- | --- |
| Request root QName `GetOrderRequest` v1, `orderId=ORD-42` | Selects correct endpoint and returns XSD-valid response | Mapping + adapter + JAXB |
| XML prefix changes, URI unchanged | Same endpoint receives the request | QName matching, prefix-independent |
| Namespace changes `v1` → `v2` | v1 endpoint does not accept it by mistake | Versioning and mapping |
| Wrong root local name | Does not enter v1 handler | `@PayloadRoot` |
| Missing `orderId` | Rejected when XSD validation is enabled | Schema interceptor |
| `orderId` contains invalid pattern characters | Rejected when validation is enabled | XSD restriction |
| Well-formed `orderId` that does not exist | Contract-compliant business SOAP Fault | Application service + fault resolver |
| Caller lacks permission to view order | Rejected per policy without leaking order data | Authorization |
| Response missing `state` | Test catches XSD-invalid response | Response mapper + validation |
| JAXB produces wrong root QName | Caught by client/XML test | Marshalling |
| Invalid WS-Security signature or expired timestamp | Rejected before business logic per policy | Security interceptor |
| Untrusted TLS certificate | Rejected at transport without invoking endpoint | TLS/mTLS |
| .NET client generated from published WSDL | Sends/receives payloads with expected names/types | Interoperability |
| SOAP Fault 1.1/1.2 | Fault code/structure matches active SOAP version | SOAP fault handling |
| Multiple handlers share the same QName | Detects configuration conflict, avoids ambiguous routing | EndpointMapping |

On the SOAP client side, `MockWebServiceServer` can simulate the server to verify `WebServiceTemplate` sends contract-compliant XML and handles responses/faults properly. For cross-platform partners, test **actual wire XML and the published WSDL** rather than sharing only Java classes.

## 13. Endpoint Designs to Avoid

| Anti-pattern | Consequence | Better Approach |
| --- | --- | --- |
| Endpoint contains SQL, transactions, and extensive business rules | Hard to test, domain coupled to SOAP, bloated code | Move use cases into application/domain services |
| Service accepts JAXB requests directly | Business logic locked to one XML version | Translate into separate commands/queries |
| Mapper decides whether an order can be cancelled | Translation boundary mixed with business rules | Move rules into the service |
| Endpoint builds SOAP Envelopes via string concatenation | Error-prone namespaces, SOAP versions, encoding | Let the framework build messages |
| Using `@PayloadRoot` with only localPart and omitting namespace when contract has one | May misroute versions/names or fail to match | Use the full QName |
| Catching all exceptions and returning `success=false` | Loses SOAP Fault semantics, complicates client retries | Use fault resolvers and a fault contract |
| Skipping validation because JAXB "already knows XSD" | Invalid data can slip through | Enable XSD validation and business validation |
| Trusting `buyerId`/`role` in the Body for authorization | Risk of identity spoofing | Rely on the authenticated principal |
| Checking signatures manually via XPath or substrings | Easy to select wrong nodes or bypass XML Signature | Use a proper WS-Security library |
| Comparing raw XML text and requiring fixed prefixes | Tests break when serializers change valid prefixes | Compare QNames/schemas and data |
| Duplicate handlers with identical `@PayloadRoot` | Ambiguous mapping or startup/test failure | Map each request QName unambiguously |
| Returning `null` when WSDL expects a response | May fail to produce a contract response | Return a complete JAXB response or raise a fault |

### 13.1. Review Checklist for a New Endpoint

Before finalizing an endpoint, verify:

1. XSD/WSDL defines global elements for request/response with clear namespaces and data types.
2. Java JAXB bindings align with the contract (root annotations or `JAXBElement`).
3. `@Endpoint` and `@PayloadRoot` specify the exact namespace/localPart.
4. `@RequestPayload`/`@ResponsePayload` use types supported by the adapter.
5. The method only orchestrates and translates; the application service owns business logic/transactions/authorization.
6. Requests/responses undergo XSD validation at the appropriate layer; errors map to SOAP Faults.
7. Security interceptors and TLS/mTLS are configured independently; untrusted caller data is never trusted as identity.
8. Unit tests cover mapping, dispatch tests, fault tests, and at least one integration test verifies XML/wire contract compliance.
9. Responses never expose sensitive data beyond what the partner is authorized to see.
10. Contract version changes are reviewed for compatibility and clients/endpoints are regenerated when needed.

## 14. Practice Exercises

**Exercise 1 — Endpoint Responsibilities.** A 400-line `@Endpoint` handler contains SQL queries and builds SOAP XML via string concatenation. Split it into a mapper, application service, repository, and error-handling layer; explain what stays inside the endpoint.

**Exercise 2 — QName.** A client sends `<GetOrderRequest xmlns="urn:example:orders:v2">` while the server maps the v1 namespace. Why is the Java method not selected? Should you modify `@PayloadRoot` to accept every version?

**Exercise 3 — JAXBElement.** A schema uses a global element `GetOrderRequest` pointing to a named type `GetOrderRequestType`. Why might the Java code need `ObjectFactory.createGetOrderRequest(...)`? Does the endpoint response need a similar wrapper?

**Exercise 4 — Validation.** A request omits `orderId`, yet a unit test calling the Java method directly still passes. Which testing layer must be enabled to accurately exercise real SOAP requests? Why is `@XmlElement(required=true)` insufficient?

**Exercise 5 — Business Errors.** `OrderQueryService` throws `OrderNotFoundException`. How would you design the fault code/detail and resolver so clients handle errors reliably? Why should you avoid returning an `ERROR` status outside the `GetOrderResponse` enum?

**Exercise 6 — Access Control.** Caller `A` requests order `ORD-42` belonging to user `B`. The XSD is valid and JAXB unmarshals successfully. Which component must reject the request? Where must the trusted identity come from?

**Exercise 7 — Interoperability.** A Java client works, but a .NET client fails when unmarshalling the response. In what order would you inspect the WSDL/XSD, root QName, `xs:sequence`, enums, SOAPAction, and SOAP version?

### Suggested Direction

- For Exercise 1, keep only the SOAP boundary, mapping, and service call in the endpoint; domain and persistence stay out of the handler.
- For Exercise 2, the namespace URI is part of the QName; version changes require an explicit versioning/migration strategy.
- For Exercise 3, a named type does not define a global root element on its own; `JAXBElement` attaches the QName.
- For Exercise 4, integration tests must run through the Spring-WS dispatcher/interceptors and XSD validation.
- For Exercise 5, contract errors need meaningful SOAP Faults rather than schema-invalid success responses.
- For Exercise 6, the service/security policy must rely on the authenticated identity and resource permissions.
- For Exercise 7, inspect the **wire XML** alongside the published contract, not just Java objects.

**Key takeaway:** `@Endpoint` is the **translation gateway between a SOAP contract and an application use case**. `@PayloadRoot` selects handlers by QName; `@RequestPayload`/`@ResponsePayload` pass data through the adapter/JAXB; the endpoint calls the service and returns an XSD/WSDL-compliant response. Schema validation, SOAP Faults, XML/WS-Security, certificates, and interoperability testing belong to complementary mechanisms with their own responsibilities—connected to the endpoint, not crammed into it.
