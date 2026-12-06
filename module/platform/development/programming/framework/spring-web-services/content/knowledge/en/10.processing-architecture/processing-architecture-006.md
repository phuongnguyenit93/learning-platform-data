# MessageDispatcher and Endpoint Discovery and Invocation Strategies

In **Spring Web Services (Spring-WS)**, a SOAP request does not automatically turn into a Java method call simply because the project contains a class annotated with `@Endpoint`. The infrastructure must **receive the message**, **identify the matching endpoint**, **select an invocation mechanism**, run **interceptors**, and **produce a response or SOAP Fault**. The central coordinator of that process is `MessageDispatcher`.

This lesson belongs to the **Processing Architecture** chapter of the `SPRING_WEB_SERVICES` module, supporting **contract-first** SOAP development with XSD/WSDL, JAXB, endpoints, and SOAP clients. Understanding the processing route pinpoints why a "valid XML" request still never enters an endpoint, why `@SoapAction` behaves differently from `@PayloadRoot`, and which components handle validation, XML security, WS-Security, certificates, errors, and interoperability testing.

Examples use Spring-WS 4.x with Java/Jakarta JAXB as context. Properties and mapping types are explained per Spring-WS APIs; concrete setups may vary by version, starter, and application, so always verify actual runtime behavior.

## Learning Objectives

After this lesson, you can:

1. Describe the path **HTTP → `MessageDispatcherServlet` → `MessageDispatcher` → `EndpointMapping` → `EndpointAdapter` → endpoint → SOAP response**.
2. Distinguish `WebServiceMessage`, `MessageContext`, `EndpointInvocationChain`, `EndpointMapping`, `EndpointAdapter`, `EndpointInterceptor`, and `EndpointExceptionResolver`.
3. Select a routing strategy based on **payload root QName**, **SOAPAction**, or **WS-Addressing Action** per contract.
4. Analyze mapping selection order and what happens when no matching endpoint or adapter is found.
5. Understand pre/post-endpoint interceptor callbacks, fault paths, and the difference between XML structural validation and SOAP security.
6. Design test cases verifying the selected endpoint, decoded JAXB payload, contract-compliant response/fault, and interoperability requirements.

## 1. Running Scenario: Order Lookup

A partner application needs to call the `GetOrder` operation. The XSD contract has two global elements:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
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
        <xs:element name="state" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

Example HTTP + SOAP 1.1 request:

~~~http
POST /ws HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
~~~

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soap:Header/>
  <soap:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-42</o:orderId>
    </o:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

There are at least **two pieces of information usable for routing**:

- QName of the root element inside the SOAP Body: `{urn:example:orders:v1}GetOrderRequest`.
- SOAPAction value at the SOAP/HTTP layer: `urn:example:orders:v1:GetOrder`.

These two items are **not the same thing**. The payload element is defined by XSD; SOAPAction is protocol metadata optionally declared in the WSDL binding. An application can route by either mechanism depending on registered annotations and mappings.

Contract-compliant success response:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soap:Body>
    <o:GetOrderResponse>
      <o:orderId>ORD-42</o:orderId>
      <o:state>CREATED</o:state>
    </o:GetOrderResponse>
  </soap:Body>
</soap:Envelope>
~~~

`MessageDispatcher` does not decide whether `CREATED` is valid: business logic determines content; the dispatcher is responsible for **delivering the request to a capable handler and transporting the response via the SOAP infrastructure**.

## 2. Map of Processing Components

Distinguish the layers right from the start.

| Component | Responsibility | Key Takeaway |
| --- | --- | --- |
| `MessageDispatcherServlet` | Receives HTTP in servlet apps, integrates Spring-WS infrastructure, forwards SOAP requests to message receiver/dispatcher | URL `/ws` is not an operation name |
| `WebServiceMessage` | Abstraction for a web service message, with payload and protocol parts | Can represent a SOAP message |
| `MessageContext` | Holds request, response, and associated state during one processing cycle | Passed across dispatcher/interceptors |
| **`MessageDispatcher`** | Coordinates endpoint lookup, adapters, interceptors, and exception handling | Contains no order business logic |
| `EndpointMapping` | Inspects request to determine the endpoint | Can use QName, SOAPAction, WS-Addressing |
| `EndpointInvocationChain` | Wraps the chosen endpoint and list of interceptors attached to that route | Returned by mapping |
| `EndpointInterceptor` | Pre/post-endpoint processing, fault hooks, and lifecycle cleanup | Validation, logging, WS-Security can integrate here |
| `EndpointAdapter` | Knows how to invoke the selected endpoint object/method | Reads arguments and writes results via matching resolvers |
| `@Endpoint` and handler method | Orchestrates business logic, creates response/fault per contract | Should not directly drive HTTP servlet |
| `EndpointExceptionResolver` | Converts certain exceptions into error responses | Can produce SOAP Faults per configuration |

Conceptual diagram:

~~~mermaid
flowchart TD
    A["HTTP POST /ws"] --> B["MessageDispatcherServlet<br/>Reads SOAP from transport"]
    B --> C["MessageContext<br/>request / response"]
    C --> D["MessageDispatcher"]
    D --> E["EndpointMapping<br/>finds endpoint"]
    E --> F{"Mapping found?"}
    F -- "No" --> X["No endpoint found<br/>enters error branch"]
    F -- "Yes" --> G["EndpointInvocationChain<br/>endpoint + interceptors"]
    G --> H["handleRequest"]
    H --> I{"Allow to proceed?"}
    I -- "No" --> Z["Stop chain, handle response/fault per config"]
    I -- "Yes" --> J["EndpointAdapter<br/>resolve args / invoke method"]
    J --> K["Endpoint + business service"]
    K --> L["Response XML or Exception"]
    L --> M["handleResponse / handleFault<br/>afterCompletion"]
    M --> N["SOAP response over transport"]
    X --> N
    Z --> N
~~~

This is a **directional diagram**, not a guarantee that every error branch always produces a SOAP Fault or shares the same HTTP status. Exact behavior depends on exception resolvers, SOAP version, adapters, servlet configuration, and interceptors.

### 2.1. Servlet and Dispatcher Are Not the Same Layer

`MessageDispatcherServlet` is the standard entry point in servlet applications. It connects HTTP transport to message-processing infrastructure and can also serve WSDL/XSD documents via configured beans.

`MessageDispatcher` performs **message dispatching**: it receives `MessageContext`, iterates over mappings, selects an adapter, and coordinates endpoint execution. By design, business routing should not depend directly on REST-style URLs. For instance, `GET /ws/orders.wsdl` fetches the contract document, while `POST /ws` sends SOAP requests potentially carrying many distinct operations.

In a Spring Boot application, the servlet may be auto-configured or explicitly registered. Check how your current application creates the servlet to prevent duplicate/conflicting path mappings.

## 3. How Does `MessageDispatcher` Coordinate Processing?

Spring-WS allows registering multiple implementations of three primary strategy interfaces:

1. **`EndpointMapping`**: infers the matching endpoint from `MessageContext`.
2. **`EndpointAdapter`**: given the selected endpoint, finds a mechanism that can **invoke** it.
3. **`EndpointExceptionResolver`**: if processing throws an exception, attempts to convert it into an error response.

### 3.1. Step 1: Finding the Endpoint with `EndpointMapping`

`MessageDispatcher` tries registered mappings **in order** until one returns an `EndpointInvocationChain`. This chain may contain interceptors and an endpoint object, where the endpoint may represent the selected method.

If no mapping matches, the dispatcher cannot deduce a Java method merely from the service name in a WSDL. In Spring-WS APIs, dispatch can yield `NoEndpointFoundException`. The actual client-visible response depends on error-handling/transport config; do not assume it is always a standard SOAP Fault with a specific detail element.

**Important security note:** most interceptors attached to an `EndpointInvocationChain` execute **only after a mapping has been found**. If no endpoint is found, you cannot assume every interceptor ran. Policies meant to guard all HTTP traffic or reject requests prior to mapping belong in gateways, servlet filters, or other appropriate boundary components.

### 3.2. Step 2: Selecting an `EndpointAdapter`

Once an endpoint is found, the dispatcher needs an adapter that knows **how to invoke that endpoint**. Spring-WS supports multiple endpoint styles: method-annotated, payload-oriented, message-oriented, and custom adapters. An adapter checks whether it supports the endpoint object and then performs the invocation.

For `@Endpoint` methods with `@RequestPayload` / `@ResponsePayload`, standard support goes through `DefaultMethodEndpointAdapter` along with appropriate **method argument resolvers** and **method return value handlers**. They can support XML `Source`, DOM, JAXB types, `JAXBElement`, and other representations depending on configuration/binding.

Distinctions to keep clear:

- Mapping answers **"which method to call?"**.
- Adapter answers **"how to pass arguments and receive results from that method?"**.
- JAXB/OXM answers **"how to parse XML into Java objects and generate XML from objects?"**.
- Business service answers **"does this order exist and what is its state?"**.

A request can **find the right endpoint** yet still **fail to invoke the method** if its parameter/return signature is unsupported by active adapters and resolvers. Conversely, JAXB marshalling an object successfully does not prove its payload QName matches the mapping.

### 3.3. Step 3: Interceptors, Responses, and Errors

A mapping normally returns an invocation chain containing interceptors. Matching interceptors can check schemas, metadata, message security, logging/tracing, or transform messages per policy.

If the endpoint succeeds, the adapter converts the result into a response payload and the dispatcher coordinates response handling. If an exception is thrown, the system consults registered `EndpointExceptionResolver` beans; when applicable, they convert the error into a SOAP Fault. Not every Java exception automatically maps to your desired business fault.

## 4. Strategy 1: Routing by Payload Root QName

This is usually the clearest strategy for **document/literal contract-first** SOAP.

`PayloadRootAnnotationMethodEndpointMapping` uses the `@PayloadRoot(namespace, localPart)` annotation to match a method to the **QName of the root element inside the SOAP Body**.

### 4.1. Illustrative Endpoint

Suppose XJC generated `GetOrderRequest` and `GetOrderResponse`, both configured as JAXB root types on the marshaller:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public OrdersEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        OrderRecord record = service.requireById(request.getOrderId());
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(record.id());
        response.setState(record.state());
        return response;
    }
}
~~~

`OrderService` and `OrderRecord` are application-defined business types. The Java snippet assumes the JAXB generator created root objects; if the XSD separates global elements from named types, `JAXBElement<T>` via `ObjectFactory` or a different signature may be required. Never alter the QName in `@PayloadRoot` just to fit a Java class name if doing so breaks the XSD contract.

### 4.2. Why Is Namespace Mandatory?

These two Bodies look similar yet have **different QNames**:

~~~xml
<!-- Matches annotation: right namespace URI. -->
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-42</ord:orderId>
</ord:GetOrderRequest>
~~~

~~~xml
<!-- Does not match annotation NS=v1: URI is v2. -->
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v2">
  <ord:orderId>ORD-42</ord:orderId>
</ord:GetOrderRequest>
~~~

Conversely, replacing prefix `ord` with `x` while still pointing to `urn:example:orders:v1` **does not change the QName**. The same rule applies when XML uses a default namespace.

Never use broad `local-name()` lookups to ignore namespaces as a quick routing fix. Ignoring namespaces can misroute elements from a different contract version, which is especially dangerous when messages use digital signatures.

### 4.3. When Should Payload Root Be Used?

Suitable when:

- XSD/WSDL clearly specifies a distinct root element per request message.
- The contract must interoperate across Java, .NET, and other platforms.
- The team wants routing independent of how clients populate the SOAPAction transport header.
- Root XML elements carry explicit namespaces/versions.

Remember as well: a method matched by QName **does not automatically guarantee** the entire payload is XSD-valid. Required fields, `xs:sequence` order, and other constraints must be verified via validation if required by policy.

## 5. Strategy 2: Routing by SOAPAction

With SOAP 1.1 over HTTP, a request may carry a `SOAPAction` header. In Spring-WS, `SoapActionAnnotationMethodEndpointMapping` uses `@SoapAction` on methods to map an action to an endpoint.

Example **alternative approach** for handling the same `GetOrder` request:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@Endpoint
public class OrderActionEndpoint {

    private final OrderService service;

    public OrderActionEndpoint(OrderService service) {
        this.service = service;
    }

    @SoapAction("urn:example:orders:v1:GetOrder")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        OrderRecord record = service.requireById(request.getOrderId());
        GetOrderResponse result = new GetOrderResponse();
        result.setOrderId(record.id());
        result.setState(record.state());
        return result;
    }
}
~~~

This is a **variant for learning mapping**: do not register it simultaneously alongside the endpoint in section 4 for the same operation without explicitly deciding mapping order and routing policy. Even when `@SoapAction` selects the method, the adapter/JAXB must still unmarshal `GetOrderRequest`, and XSD validation must still verify data structure.

### 5.1. WSDL Binding and SOAPAction

WSDL 1.1 can declare an action on the binding:

~~~xml
<wsdl:operation name="GetOrder">
  <soap:operation
      soapAction="urn:example:orders:v1:GetOrder"/>
  <wsdl:input>
    <soap:body use="literal"/>
  </wsdl:input>
  <wsdl:output>
    <soap:body use="literal"/>
  </wsdl:output>
</wsdl:operation>
~~~

This is an **abbreviated snippet**, assuming valid `wsdl` and `soap` namespaces plus the remaining WSDL definitions. Declaring `soapAction` informs the client of the binding action; it **does not auto-generate `@SoapAction`** on the server. Routing by action requires configuring the matching mapping and annotation/setup.

### 5.2. When Does SOAPAction Have Pros and Cons?

| Advantages | Points to Control |
| --- | --- |
| Fits partners requiring fixed SOAPActions | Clients/gateways may omit or send a different action |
| Can distinguish operations sharing similar payload structures | Action must align across WSDL, client, and server |
| Avoids relying solely on QName to select the method | Payload still requires schema and security checks |
| Aids protocol-level binding/action testing | SOAP 1.1/1.2 represent actions in HTTP differently |

**SOAPAction is not authentication proof.** Clients can set the header freely; a matching action never allows bypassing access control, WS-Security signatures, or payload validation.

## 6. Strategy 3: WS-Addressing Action

WS-Addressing puts routing metadata inside the **SOAP Header**, such as `wsa:Action`, `wsa:To`, `wsa:MessageID`, and `wsa:ReplyTo`. This is a different information layer from HTTP SOAPAction.

Spring-WS provides `AnnotationActionEndpointMapping` with the `@Action` annotation from the WS-Addressing package to map methods:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.addressing.server.annotation.Action;

@Endpoint
public class AddressedOrdersEndpoint {

    private final OrderService service;

    public AddressedOrdersEndpoint(OrderService service) {
        this.service = service;
    }

    @Action("urn:example:orders:v1:GetOrder")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        OrderRecord record = service.requireById(request.getOrderId());
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(record.id());
        response.setState(record.state());
        return response;
    }
}
~~~

This is likewise an **alternative routing option** for `GetOrder`. To run in practice, enable/configure compatible WS-Addressing support and verify partners pass Headers adhering to the agreed version/policy.

SOAP Header example:

~~~xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Action>urn:example:orders:v1:GetOrder</wsa:Action>
  <wsa:MessageID>urn:uuid:12345678-1234-1234-1234-1234567890ab</wsa:MessageID>
</soap:Header>
~~~

This is a **fragment**, not a full message. WS-Addressing carries additional requirements/semantics beyond the two illustrated headers; configuration and interoperability tests must follow the specification version shared by both parties.

**Do not confuse:**

- `@PayloadRoot` uses the root element QName inside **Body**.
- `@SoapAction` uses **SOAPAction** from SOAP binding/transport.
- `@Action` uses **WS-Addressing Action** inside SOAP Header.

All three merely locate the handler. None of them automatically verifies digital signatures, certificates, or business authorization.

## 7. Multiple Mappings Coexisting: Which Order Wins?

A Spring-WS application can register multiple `EndpointMapping` beans. `MessageDispatcher` evaluates them **in order** and uses the first mapping that returns an endpoint; therefore, configuration order is part of runtime behavior.

With `@EnableWs` under annotation configuration in Spring-WS 4.x, `WsConfigurationSupport` registers common mappings such as:

| Mapping | Data Used for Decision | Default Bean Order Documented by API |
| --- | --- | --- |
| `PayloadRootAnnotationMethodEndpointMapping` | Payload root QName | 0 |
| `SoapActionAnnotationMethodEndpointMapping` | SOAPAction | 1 |
| `AnnotationActionEndpointMapping` | WS-Addressing Action | 2 |

The values above describe default `WsConfigurationSupport` setup in the referenced Spring-WS 4.x branch. Applications may define custom mappings, other `Ordered` beans, or overrides; **never treat this table as an immutable law**.

### 7.1. Example of Conflict Between Action and Payload

Suppose the SOAP Body carries:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-42</ord:orderId>
</ord:GetOrderRequest>
~~~

while SOAPAction is:

~~~text
urn:example:orders:v1:CancelOrder
~~~

If payload-root mapping comes first and has a `GetOrderRequest` method, it can select the `GetOrder` endpoint. If the application uses action mapping or changed the order, the outcome can differ. **Never rely on such mismatches for authorization or anti-spoofing.**

Deployment rule: the contract specifies consistent action, payload QName, and operation; validation/security can reject conflicting requests per policy. Test this case explicitly because some WSDL-generated clients handle SOAPAction differently.

### 7.2. Is `defaultEndpoint` a Cure-All for Errors?

Implementations extending `AbstractEndpointMapping` can allow configuring a `defaultEndpoint` used when no specific mapping matches. This is a fallback mechanism useful in specialized cases, yet it carries consequences:

- Requests with wrong QNames may be routed to a generic endpoint, masking contract errors.
- A catch-all endpoint may unintentionally process unexpected messages.
- The fallback must enforce validation, authorization, and explicit SOAP Fault policies.

For contract-first services with a fixed set of operations, it is generally better for **unmatched requests to be rejected explicitly** rather than letting arbitrary requests fall into a default endpoint.

### 7.3. Custom Mapping

Spring-WS lets you write a custom `EndpointMapping` when endpoints must be chosen by specialized metadata (such as a verified business Header). In that case, define:

1. Structure and trustworthiness of the header used for routing.
2. Order of this mapping relative to built-in mappings.
3. Whether the returned endpoint object and interceptor chain are valid.
4. Whether an adapter supports that endpoint type.
5. How to respond on missing mapping, conflicts, or spoofed messages.

Build custom mappings only when the contract truly requires them. A naive custom mapping using a loose XPath like `//*[local-name()='GetOrderRequest']` can pick the wrong element, wrong namespace, or be exploited in XML signature wrapping attacks.

## 8. `EndpointAdapter`: The Step Often Overlooked When Debugging

Two endpoint methods sharing the same routing annotation yet differing in parameters may require different resolvers/adapters:

~~~java
// Example 1: Spring-WS + matching JAXB binding.
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse handle(
        @RequestPayload GetOrderRequest request) {
    // ...
}
~~~

~~~java
// Example 2: working directly with XML Source.
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public Source handleRaw(@RequestPayload Source payload) {
    // ...
}
~~~

**Do not declare both methods simultaneously** for the same QName within one mapping setup, as that creates a routing conflict. They illustrate two different signature styles.

`DefaultMethodEndpointAdapter` combines **argument resolvers** and **return value handlers**. When matching resolvers exist, it converts XML payloads to Java parameters like `Source`, DOM, or JAXB; when none match, invocation cannot proceed as expected.

In contract-first development:

- If the XSD declares a **global element with an anonymous complex type**, XJC may generate a class with `@XmlRootElement` usable directly.
- If the XSD defines a **named complex type** referenced by a global element, JAXB may use `JAXBElement<T>` via `ObjectFactory`; method signatures must match.
- `Jaxb2Marshaller` can be used in clients/OXM. The server-side method adapter and active converters/resolvers must support the chosen model; do not assume merely declaring a marshaller bean automatically resolves every endpoint signature in every configuration.

### 8.1. Argument Resolution and Response Writing Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant Client as SOAP client
    participant Servlet as MessageDispatcherServlet
    participant Disp as MessageDispatcher
    participant Mapping as EndpointMapping
    participant Int as Interceptors
    participant Adapter as EndpointAdapter
    participant Endpoint as GetOrderEndpoint
    participant Svc as OrderService

    Client->>Servlet: HTTP POST SOAP Envelope
    Servlet->>Disp: MessageContext
    Disp->>Mapping: Find endpoint
    Mapping-->>Disp: InvocationChain
    Disp->>Int: handleRequest
    Int-->>Disp: Proceed
    Disp->>Adapter: Select adapter and invoke endpoint
    Adapter->>Adapter: Read payload / resolve Java argument
    Adapter->>Endpoint: getOrder(request)
    Endpoint->>Svc: requireById("ORD-42")
    Svc-->>Endpoint: OrderRecord
    Endpoint-->>Adapter: GetOrderResponse
    Adapter->>Adapter: Convert return value to XML payload
    Adapter-->>Disp: Response created
    Disp->>Int: handleResponse, afterCompletion
    Disp-->>Servlet: MessageContext with response
    Servlet-->>Client: HTTP SOAP response
~~~

This sequence shows a **typical success flow**. Exceptions, an interceptor returning `false`, or SOAP Faults follow different branches.

## 9. `EndpointInterceptor` Lifecycle

`EndpointInterceptor` defines four core callbacks:

| Callback | Timing | Common Purpose |
| --- | --- | --- |
| `handleRequest(context, endpoint)` | After mapping finds endpoint, before adapter invokes it | XSD validation, SOAP header inspection, WS-Security verification |
| `handleResponse(context, endpoint)` | After endpoint runs and produces a normal response | Logging/tracing, adding valid headers |
| `handleFault(context, endpoint)` | SOAP Fault response branch | Observing error codes, handling fault metadata |
| `afterCompletion(context, endpoint, ex)` | After the processing cycle for interceptors that completed `handleRequest` | Cleanup/resources/closing trace |

**Boolean return values matter:** returning `true` from `handleRequest(...)` continues execution, while `false` halts invoking the endpoint along the invocation chain. Similarly, response/fault callbacks can stop their respective chains. Response/cleanup interceptors typically execute in **reverse order** relative to the request chain; only interceptors that completed `handleRequest` properly are called in later phases per the API contract.

### 9.1. Example Metadata-Tracing Interceptor

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.interceptor.EndpointInterceptorAdapter;

// Illustrates timing/trace capture; logger/metrics omitted.
public class TraceInterceptor extends EndpointInterceptorAdapter {

    @Override
    public boolean handleRequest(
            MessageContext messageContext, Object endpoint) {
        // Extract trusted correlation ID per application policy.
        // Do not log tokens or sensitive full payloads.
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext messageContext, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext messageContext, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext messageContext,
            Object endpoint, Exception ex) {
        // Record completion metrics/trace per policy.
    }
}
~~~

The bean can be registered via `WsConfigurer.addInterceptors(...)`:

~~~java
@Configuration
@EnableWs
public class SoapInterceptorsConfig implements WsConfigurer {

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(new TraceInterceptor());
    }
}
~~~

This snippet illustrates wiring interceptors in annotation configuration; add imports for `WsConfigurer`/`EnableWs`/`Configuration`/`List` if placed in a standalone file. In real projects, consider managing interceptors as Spring beans for dependency injection.

### 9.2. Where Do Validation and Security Live?

- **`PayloadValidatingInterceptor`** validates payloads against XSD on requests and/or responses. It detects missing fields, wrong types, wrong namespaces, or `xs:sequence` order violations per schema when validation is enabled.
- **`Wss4jSecurityInterceptor`** enforces WS-Security policies such as verifying signatures, timestamps/tokens, and securing messages.
- **TLS/mTLS** operates on the transport channel, usually managed by the container/gateway/HTTP stack; it is not an automatic feature of `EndpointAdapter`.
- **Authorization** must tie to authenticated identities and business rules; never trust an unverified `buyerId` or `role` supplied inside the SOAP Body.

A message with XSD-valid XML does not guarantee a valid signature. Conversely, a message passing WS-Security still requires validation and business checks. Depending on the signing policy, verify that the **exact element authenticated** is the same element the endpoint processes.

### 9.3. An Important Note About Ordering

Some security filters must run **before SOAP message processing**, whereas `EndpointInterceptor` runs after mapping. For example, if a request matches no endpoint, interceptors attached to that endpoint are not guaranteed to execute. Therefore:

- Use TLS/gateways/filters for policies at the HTTP/transport boundary.
- Use WS-Security interceptors to verify content per policy along routed SOAP paths.
- Never treat a single endpoint interceptor as protection for every URL, including WSDL/XSD resources and unmapped requests.

## 10. Exception Handling and SOAP Faults

`EndpointExceptionResolver` allows Spring-WS to turn exceptions into error responses, typically SOAP Faults. Implementations/configurations such as `SoapFaultMappingExceptionResolver` map exception types to appropriate fault codes/reasons.

For example, order-lookup business logic:

~~~java
public OrderRecord requireById(String orderId) {
    return repository.findById(orderId)
        .orElseThrow(() ->
            new OrderNotFoundException("Order not found"));
}
~~~

`repository` and `OrderNotFoundException` are illustrative business code. Without configuring fault mapping, **do not assume** this error automatically becomes a fault carrying the partner-agreed code.

Illustrative SOAP 1.1 Fault:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Order not found</faultstring>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
~~~

SOAP 1.2 Fault structure differs from SOAP 1.1 (and codes like `Sender`/`Receiver` differ from `Client`/`Server`). If partners require fault details with machine-readable error codes, define the matching schema/WSDL structure and implement the corresponding resolver/customization.

### 10.1. Error Branches to Distinguish

| Stage | Typical Error | Checkpoints |
| --- | --- | --- |
| Transport/parse | Wrong HTTP path, incompatible SOAP version/content type, non-well-formed XML | Servlet, message factory, transport |
| Mapping | Body root QName or SOAPAction mismatch | Endpoint mappings, order, annotations |
| Adapter | Unsupported method parameter/return type | Adapter and argument/return resolvers |
| Validation | XML violates XSD | `PayloadValidatingInterceptor` or validator |
| Security | Bad signature, expired timestamp, invalid token/certificate | WS-Security interceptor, TLS/gateway |
| Business | Order not found, unauthorized, state conflict | Service and exception resolver |
| Response serialization | Missing JAXB root, wrong namespace, XSD-invalid response | JAXB/OXM, response validation |

Do not lump everything into "SOAP returns 500": transport failures, SOAP Faults, and business errors can behave differently. Clients must distinguish **successful responses**, **SOAP Faults**, and **network/transport errors**.

## 11. Relationship to XSD, WSDL, JAXB, and Clients

A contract-first application may publish a WSDL for the `GetOrder` operation with input/output pointing to global elements `GetOrderRequest` and `GetOrderResponse`. This tells clients which XML to construct, yet **WSDL is not a runtime mapping table between XML and Java methods**.

| Component | Determines | Selects Endpoint Method? |
| --- | --- | --- |
| XSD | QNames, types, and payload structure | Indirectly: supplies QNames for mapping |
| WSDL | Operations, bindings, SOAPAction, and service address | Indirectly: serves as contract for clients |
| JAXB/XJC | XML ↔ Java objects | No; primarily handles parameters/results |
| `MessageDispatcherServlet` | Receives requests on HTTP path | Chooses entry servlet, not business operation by QName |
| `EndpointMapping` | Which endpoint matches the message | **Yes** |
| `EndpointAdapter` | Invokes the endpoint selected by mapping | Does not choose operation; executes call |
| `EndpointInterceptor` | Inspects/observes/modifies messages in chain | Can block processing, does not replace mapping |
| `EndpointExceptionResolver` | Converts exceptions into error responses | Does not initially select endpoint |

On the SOAP client side, `WebServiceTemplate` uses marshallers/unmarshallers to send/receive payloads, optionally with `SoapActionCallback` when a SOAP 1.1 contract requires an action. A client sending a schema-valid `GetOrderRequest` with the wrong namespace or a policy-violating action may fail routing or rejection.

WSDL is fetched via HTTP GET while business SOAP requests usually travel via HTTP POST; both may hit the same servlet path yet follow different handling flows.

## 12. Testing the Dispatching Architecture

To know the system truly handles requests properly, test the **full dispatch path**, not just direct Java method calls.

### 12.1. Test Matrix

| Test Case | Expectation | What It Verifies |
| --- | --- | --- |
| `GetOrderRequest` with right namespace and structure | `@PayloadRoot` mapping selects `getOrder` | QName and annotation |
| Prefix `o` changed to `ord`, URI kept | Same endpoint still selected | QName is prefix-independent |
| Namespace changed from v1 to v2 | v1 mapping does not accept request | QName versioning |
| Wrong local name `GetOrdersRequest` | Does not match v1 payload mapping | LocalPart |
| Right payload, missing/wrong SOAPAction | Behavior follows configured mapping and policy | Payload vs. action distinction |
| `GetOrderRequest` payload with `CancelOrder` SOAPAction | Checked per policy; tests mapping order | Metadata conflict |
| Right SOAPAction, XSD-invalid payload | May match endpoint by action; validator must reject when enabled | Routing vs. validation |
| Right WS-Addressing `wsa:Action`, different SOAPAction | Behavior follows mapping order/policy | Distinguishing the two actions |
| Method uses JAXB type unsupported by resolver | Fails to invoke despite matching mapping | EndpointAdapter |
| Request missing `orderId` | Rejected when XSD validation enabled | Interceptor/schema |
| Invalid WS-Security signature | Rejected before business logic per policy | Security interceptor |
| Order absent from database | Business SOAP Fault with right code | Exception resolver |
| Response has wrong root QName | Caught by wire/schema test | Response serialization |
| No mapping finds an endpoint | Errors per policy, business service not called | NoEndpointFound/transport |
| Two mappings can both match | Deterministic outcome per explicit order | Mapping order |
| Invoked from .NET/other Java SOAP client | XML, SOAPAction/binding, faults interoperate | Interoperability |

### 12.2. Appropriate Testing Tools

- **`MockWebServiceClient`:** sends XML through Spring-WS test infrastructure to verify server-side dispatch/endpoints/interceptors/responses/faults.
- **`MockWebServiceServer`:** verifies `WebServiceTemplate` outbound requests, actions, and client-side response/fault handling.
- **XSD validation:** checks QNames, required fields, types, sequence, and cardinality per contract.
- **Live integration tests:** send SOAP to the real servlet URL, verifying content type, SOAP version, TLS, WSDL addresses, interceptors, and environment logging.

In unit tests calling `ordersEndpoint.getOrder(request)` directly, you test method logic **without testing `EndpointMapping`, adapters, interceptors, or SOAP Faults**. At least one integration test suite must exercise real dispatching.

### 12.3. Test Skeleton Example with `MockWebServiceClient`

Assuming Spring-WS beans and `OrdersEndpoint` are configured and XML request/response fixtures exist:

~~~java
// Illustrative skeleton; requires JUnit/Spring-WS Test imports and concrete fixtures.
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

Source request = new StreamSource(
    new StringReader(getOrderRequestXml));

Source response = new StreamSource(
    new StringReader(getOrderResponseXml));

client.sendRequest(withPayload(request))
      .andExpect(payload(response));
~~~

Static methods `withPayload` and `payload` come from Spring-WS Test's request/response creators/matchers. This test only asserts the expected payload; add assertions for fault paths, interceptors, namespaces, SOAP headers, and routing when your application enforces those policies.

## 13. Sequential Error Diagnosis

| Symptom | Suspected Point | Verification Action |
| --- | --- | --- |
| HTTP POST returns 404 before reaching SOAP | Wrong servlet mapping/path or gateway | Check `MessageDispatcherServlet` and URL |
| Endpoint never called despite operation in WSDL | QName or SOAPAction mismatch | Inspect Body root, namespace URI, action, annotations |
| Right QName yet wrong method invoked | Multiple mappings and priority order | List active mappings; review `Ordered` values |
| `@PayloadRoot` method fails on JAXB type | Adapter/resolver/JAXB root setup | Check signature, `@XmlRootElement`/`JAXBElement` |
| Valid XML triggers validation fault | Deployed XSD version mismatch, wrong field namespace/order | Validate XML against active runtime schema |
| Security interceptor skipped on odd requests | Endpoint chain not matched or different interceptor scope | Check mapping and security boundaries |
| WSDL SOAPAction differs from client header | Wrong binding/client callback | Compare `soap:operation/@soapAction` with HTTP wire |
| Client uses SOAP 1.2, server uses SOAP 1.1 | Envelope namespace and media type mismatch | Check SOAP factory/binding |
| Response XML produced yet client fails to parse | Wrong root QName, type, namespace, JAXB binding | Compare wire XML against XSD/WSDL |
| SOAP Fault missing business code | Exception resolver misaligned with contract | Check fault mapping/detail |
| Works in IDE, mapping fails when deployed | Component scanning, servlet context, or packaging diff | Inspect Spring context and packaged artifact |
| Certificate error, method never runs | TLS handshake failed prior to dispatch | Check truststore/hostname/mTLS |

An effective debugging flow:

~~~mermaid
flowchart TD
    A["Does HTTP request reach the right /ws servlet?"] --> B{"Yes?"}
    B -- "No" --> C["Fix URL, servlet mapping, gateway"]
    B -- "Yes" --> D["Are SOAP version and XML parse valid?"]
    D --> E{"Valid?"}
    E -- "No" --> F["Fix Envelope, content type, parser"]
    E -- "Yes" --> G["Inspect Body QName + SOAPAction + wsa:Action"]
    G --> H["Which mapping runs first and matches?"]
    H --> I{"Endpoint found?"}
    I -- "No" --> J["Fix contract/annotation/mapping order"]
    I -- "Yes" --> K["Can adapter/resolver invoke method?"]
    K --> L["Interceptors: validation / security"]
    L --> M["Business service"]
    M --> N["Response XML or SOAP Fault"]
    N --> O["Verify wire XML and client compatibility"]
~~~

This path does not lock internal interceptor order; it is a responsibility-based checklist by layer.

## 14. Design Checklist for Enterprise Integration

A Spring-WS endpoint is considered stable only once these decisions are clear:

1. **Contract:** XSD/WSDL aligns root QNames, operations, SOAPAction, WS-Addressing (if used), and namespace versions.
2. **Transport:** `MessageDispatcherServlet` accepts only intended URLs/schemes, with appropriate TLS/mTLS or gateway policies.
3. **Mapping:** primary routing strategy chosen; ambiguity avoided when multiple annotations/mappings could match; actual order verified.
4. **Adapter/JAXB:** endpoint signatures supported by resolvers; `@XmlRootElement`/`JAXBElement` match the XSD.
5. **Validation:** requests/responses schema-validated at an appropriate level; business logic handles rules beyond XSD.
6. **Security:** WS-Security verifies signatures/timestamps/tokens; authorization never relies on spoofable fields in the SOAP Body.
7. **Faults:** major error categories produce consistent responses and error codes without leaking stack traces or sensitive data.
8. **Testing:** covers mock dispatch tests, client tests, XSD/WSDL checks, SOAP Faults, and live partner compatibility tests.
9. **Observability:** logs operation/QName, correlation ID, error codes, and latency; masks credentials, keys, and sensitive data.

### Self-Check Questions

1. Why do `MessageDispatcherServlet` and `MessageDispatcher` not play the same role? Can an HTTP POST to `/ws` identify the Java method on its own?
2. How do `EndpointMapping` and `EndpointAdapter` differ? Why can an endpoint be found yet fail to invoke?
3. If `GetOrderRequest` in namespace v1 is sent with a different prefix, does it affect `@PayloadRoot`? What if the URI changes to v2?
4. When `SOAPAction=CancelOrder` yet the Body root is `GetOrderRequest`, what determines the outcome?
5. Do `@SoapAction` and `@Action` read the same metadata? Where does the second annotation read its value from?
6. If a request finds no matching endpoint, can you guarantee every `EndpointInterceptor` ran? Which security layers are still needed at the system boundary?
7. When an endpoint throws `OrderNotFoundException`, which component can produce a SOAP Fault? Does it automatically generate the contracted fault detail?
8. Which steps does a test calling `OrdersEndpoint.getOrder(...)` directly bypass? Why is `MockWebServiceClient` better for testing dispatching?
9. Why does successful routing not prove the XML is XSD-valid or has a valid WS-Security signature?
10. If the WSDL defines `GetOrder` yet the endpoint is never selected, in what order would you inspect QName, SOAPAction, servlet mapping, and adapters?

## References

- [Spring Web Services Reference — Endpoint mappings and WS-Addressing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — invocation chain concepts, `@PayloadRoot`, `@SoapAction`, and `@Action`.
- [Spring-WS API — MessageDispatcher](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/MessageDispatcher.html) — `EndpointMapping`, `EndpointAdapter`, and `EndpointExceptionResolver` strategies.
- [Spring-WS API — WsConfigurationSupport](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/config/annotation/WsConfigurationSupport.html) — annotation method mapping configuration and default ordering.
- [Spring-WS API — EndpointInterceptor](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html) — contract for request, response, fault, and `afterCompletion` callbacks.

**Takeaway:** `MessageDispatcher` is Spring-WS's central coordinator. **`EndpointMapping` selects where to handle**, **`EndpointAdapter` invokes it**, **interceptors** validate or observe the chain, and **exception resolvers** help craft error responses. For contract-first SOAP to run reliably, keep QNames, SOAPAction/WS-Addressing, XSD/WSDL, JAXB, security, and compatibility tests consistent across both success and SOAP Fault branches.
