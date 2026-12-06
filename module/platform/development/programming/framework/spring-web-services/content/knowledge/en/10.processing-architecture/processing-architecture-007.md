# EndpointMapping, EndpointAdapter, and EndpointExceptionResolver

## Learning Objectives

In the **Processing Architecture** chapter of the **SPRING_WEB_SERVICES** module, this lesson explains the three core mechanisms that route a SOAP message to the right business logic and produce an appropriate response or SOAP Fault. They form the foundation of **contract-first** Spring Web Services (Spring-WS) services: designing XSD/WSDL, JAXB mapping, writing endpoints, SOAP clients, interceptors, and security configuration.

Upon completion, you can:

1. Describe the path of a SOAP request through `MessageDispatcherServlet`, `MessageDispatcher`, `EndpointMapping`, `EndpointAdapter`, interceptors, and `EndpointExceptionResolver`.
2. Distinguish accurately between three questions: **which endpoint to call**, **how to call that endpoint**, and **how to handle exceptions**.
3. Explain `EndpointInvocationChain`, `MessageContext`, and how interceptors are applied.
4. Use `@Endpoint` and `@PayloadRoot` to map payload QNames to methods, while understanding the roles of `@SoapAction` and WS-Addressing `@Action`.
5. Understand how `DefaultMethodEndpointAdapter` resolves arguments and return values via JAXB or XML payloads, as well as why unsupported-adapter errors occur.
6. Define SOAP Faults for business exceptions using `@SoapFault` or `SoapFaultMappingExceptionResolver`; distinguish contract errors, business errors, and security errors.
7. Design interceptors for schema validation, WS-Security, and tracing with clearly separated responsibilities.
8. Test the full dispatch path with `MockWebServiceClient`, including mapping misses, JAXB errors, Faults, and SOAP client interoperability.

## 1. Why Does Spring-WS Need Three Separate Mechanisms?

Consider an order-lookup SOAP service. The client sends a `GetOrderRequest` element in the SOAP Body:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

The server must answer three distinct questions:

- **Where to route the request?** Does element `{urn:example:orders:v1}GetOrderRequest` correspond to handler method `getOrder(...)` or `cancelOrder(...)`? This is the responsibility of **`EndpointMapping`**.
- **How to invoke that method?** How to extract XML from `MessageContext`, unmarshal it into `GetOrderRequest`, and write `GetOrderResponse` back into the SOAP Body? This is the responsibility of **`EndpointAdapter`** and its argument/return-value handlers.
- **What to do if processing fails?** When the order is not found or an exception occurs, what SOAP Fault code should be returned, and should it include XSD/WSDL error details? This is the responsibility of **`EndpointExceptionResolver`** and related Fault-handling logic.

These three mechanisms support building applications by **separating selection, invocation, and error handling**. Endpoints focus on business logic; WSDL/XSD defines the contract between parties; the dispatcher coordinates message-processing components.

### 1.1. Quick Comparison

| Component | Conceptual Input | Output | Primary Question |
| --- | --- | --- | --- |
| `EndpointMapping` | `MessageContext` containing request | `EndpointInvocationChain` or not found | **Which endpoint?** |
| `EndpointAdapter` | Selected endpoint plus `MessageContext` | Invokes endpoint, writes response if applicable | **How to invoke endpoint?** |
| `EndpointExceptionResolver` | `MessageContext`, endpoint, and `Exception` | Exception handled / unhandled; may create SOAP Fault | **How are errors represented?** |
| `EndpointInterceptor` | Request/response/fault plus endpoint in chain | Proceed, block, or alter processing | **Any shared steps before/after endpoint?** |
| `MessageDispatcher` | Message turned into `MessageContext` by transport | Coordinates all components above | **Orchestrates full message lifecycle** |

`EndpointInterceptor` is closely tied to this flow, yet does not replace the three mechanisms named in the title.

## 2. Overall Architecture from HTTP SOAP Request to Response

For SOAP over HTTP, the processing flow can be visualized as follows:

```mermaid
flowchart TD
    A["SOAP client sends HTTP request"] --> B["Servlet container + MessageDispatcherServlet"]
    B --> C["MessageDispatcher receives MessageContext"]
    C --> D["EndpointMapping selects endpoint"]
    D -->|Endpoint found| E["EndpointInvocationChain: endpoint + interceptors"]
    D -->|No endpoint| N["No matching mapping: error handling per stack"]
    E --> F["EndpointInterceptor.handleRequest"]
    F -->|Allow| G["Select EndpointAdapter supporting endpoint"]
    F -->|Halt| Q["Interceptor decides response / halts chain"]
    G --> H["EndpointAdapter.invoke"]
    H --> I["Business endpoint + JAXB / XML"]
    I -->|Success| J["Response XML + handleResponse"]
    I -->|Exception| K["EndpointExceptionResolver"]
    K -->|Handled| L["SOAP Fault + handleFault when applicable"]
    K -->|Unhandled| M["Unresolved error: stack error mechanism"]
    J --> R["Send response via transport"]
    L --> R
    Q --> R
```

This diagram illustrates **responsibilities and conceptual order**. How responses are created, whether interceptors run on error branches, and HTTP behavior when no endpoint is found depend on the scenario and actual configuration. Do not assume every failure produces a full SOAP Fault.

### 2.1. Participating Objects

- **`MessageDispatcherServlet`**: the bridge between servlet/HTTP and Spring-WS. It receives requests arriving at the servlet URL mapping and forwards them to SOAP processing infrastructure. This is the **Web Services servlet**, not the `DispatcherServlet` used for REST `@RestController`.
- **`MessageDispatcher`**: the central coordinator of Spring-WS, operating on the `MessageContext` abstraction rather than coupling tightly to HTTP.
- **`MessageContext`**: the context holding the request message, response message, and associated properties during one execution.
- **`EndpointInvocationChain`**: an object containing the matched endpoint and its associated interceptors.
- **Business endpoint**: the method or object receiving the contract payload, e.g., `OrderEndpoint.getOrder(...)`.

### 2.2. A Complete SOAP Request

SOAP 1.1 example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

When mapping by payload root, the dispatcher relies not on the Java method name, but on the **QName** of the direct child element inside the SOAP Body: `{urn:example:orders:v1}GetOrderRequest`.

**QName = namespace URI + local name**. Prefix `ord` is merely an XML alias and can change to `o` under the same namespace; both messages still represent the same QName.

## 3. `EndpointMapping`: Finding the Right Endpoint

The `org.springframework.ws.server.EndpointMapping` interface defines the conceptual method:

```java
EndpointInvocationChain getEndpoint(MessageContext messageContext)
        throws Exception;
```

An implementation may inspect the **payload QName**, **SOAPAction**, **WS-Addressing Action**, or other routing criteria. If there is no match, it returns `null` so the dispatcher can try remaining mappings. When matched, `EndpointInvocationChain` holds the endpoint and optionally interceptors.

### 3.1. Mapping with `@PayloadRoot`

This is the natural approach for **contract-first** Spring-WS:

```java
package com.example.orders.endpoint;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {

    public static final String NS = "urn:example:orders:v1";

    private final OrderService service;

    public OrderEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        Order order = service.findById(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setStatus(order.status());
        return response;
    }
}
```

This is an **application skeleton**: assuming `GetOrderRequest`/`GetOrderResponse` are XSD-generated JAXB classes and `OrderService`/`Order` are application-defined business types. This lesson does not build a complete standalone compilable project.

`PayloadRootAnnotationMethodEndpointMapping` detects methods annotated with `@PayloadRoot`. Upon receiving a matching QName, it returns an endpoint representing that **specific method**, rather than merely selecting the `OrderEndpoint` class broadly.

Extended example:

```java
@PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
@ResponsePayload
public CancelOrderResponse cancelOrder(
        @RequestPayload CancelOrderRequest request) {
    // ...
}
```

Two methods can live inside the same `@Endpoint` class yet be selected by **two different payload QNames**.

### 3.2. Mapping by SOAPAction

With SOAP 1.1 over HTTP, the WSDL binding can declare `soapAction`. Spring-WS supports `SoapActionAnnotationMethodEndpointMapping` paired with `@SoapAction`:

```java
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@SoapAction("urn:example:orders:v1/GetOrder")
@ResponsePayload
public GetOrderResponse getOrderByAction(
        @RequestPayload GetOrderRequest request) {
    // ...
}
```

A matching SOAP client sends the HTTP header:

```http
SOAPAction: "urn:example:orders:v1/GetOrder"
```

**SOAPAction is binding/HTTP metadata, whereas payload QName is XML/XSD metadata.** They can be used by different mappings and need not match as identical strings.

Do not simultaneously register multiple methods or mappings competing for the same request without explicit intent. If both `@SoapAction` and `@PayloadRoot` are used, the **order and precedence** of `EndpointMapping` beans determine which method wins. Do not assume a `@SoapAction` method always wins simply because a SOAPAction value is present.

### 3.3. WS-Addressing `@Action`

For services using **WS-Addressing**, the Action resides inside the SOAP Header and drives message-level routing, distinct from HTTP `SOAPAction`. Spring-WS provides the corresponding `@Action` mapping/annotation.

Three mechanisms easily confused:

| Mechanism | Data Inspected | Characteristics |
| --- | --- | --- |
| `@PayloadRoot` | QName of payload element in SOAP Body | Suits XSD contracts and document/literal style. |
| `@SoapAction` | SOAPAction per SOAP binding/transport | Useful when integrating WSDL-generated clients or legacy systems. |
| WS-Addressing `@Action` | Action header per WS-Addressing | For systems enforcing WS-Addressing policies. |

Pick **one primary routing strategy** matching your contract, and test both the SOAP Body and relevant headers.

### 3.4. `EndpointInvocationChain` and Precedence

`EndpointInvocationChain` can be visualized as:

```text
EndpointInvocationChain
  endpoint     = MethodEndpoint(OrderEndpoint.getOrder)
  interceptors = [SchemaValidation, Security, CorrelationLogging]
```

The interceptor list is illustrative; actual attached interceptors and order depend on configuration.

When the dispatcher holds multiple `EndpointMapping` beans, they can use `Ordered`/`@Order` or configuration order to decide which mapping is tried first. Once the first mapping returns a chain, subsequent mappings get no chance to select a different endpoint for that dispatch.

**Be careful with `defaultEndpoint`:** some mappings allow a fallback endpoint when nothing matches. If a default is too broad, requests with wrong QNames or unsupported operations can be routed into an unintended endpoint. For contract-first SOAP, prefer explicit mappings and clear error responses for invalid payloads.

### 3.5. When Is a Custom `EndpointMapping` Needed?

Normally **it is not needed** because Spring-WS already covers payload, SOAPAction, and WS-Addressing mapping. A custom mapping makes sense only when routing depends on specialized rules, such as:

- A contract header specifying a processing version alongside the namespace.
- Multiple legacy versions coexisting, requiring routing based on verified metadata.
- An internal SOAP gateway selecting handlers from normalized metadata.

If routing relies on a token/tenant in a header, **never treat unverified header data as trustworthy**. Selecting an endpoint does not replace authentication/authorization. Consider security interceptors and trust boundaries before using such data to route.

## 4. `EndpointAdapter`: Invoking the Selected Endpoint

After picking an endpoint, the dispatcher must know **how to execute that endpoint object**. The `org.springframework.ws.server.EndpointAdapter` interface has two methods:

```java
boolean supports(Object endpoint);

void invoke(MessageContext messageContext, Object endpoint)
        throws Exception;
```

- `supports(endpoint)` answers "can this adapter handle the endpoint type returned by the mapping?"
- `invoke(...)` invokes the endpoint and coordinates with `MessageContext` to read the request or write a response.

This boundary is critical: **`EndpointMapping` selects the target object, while `EndpointAdapter` knows how to invoke that object**.

### 4.1. Common Adapters

| Adapter | Endpoint Kind | When Encountered |
| --- | --- | --- |
| `DefaultMethodEndpointAdapter` | `@Endpoint` methods with annotations and supported argument/return types | Standard in modern Spring-WS. |
| `MessageEndpointAdapter` | Endpoints implementing `MessageEndpoint` | Suits endpoints interacting directly with `MessageContext`. |
| `PayloadEndpointAdapter` | Endpoints implementing `PayloadEndpoint` | For lower-level payload-oriented endpoints. |
| Custom adapter | Project-specific endpoint model | Consider only when built-in adapters or custom argument resolvers cannot cover it. |

`DefaultMethodEndpointAdapter` is normally registered when enabling `@EnableWs` configuration and handles annotated methods. Other adapters may exist depending on beans and application config. Do not assume every adapter is auto-registered in all setups.

### 4.2. Argument Resolvers and Return Value Handlers

Suppose we have:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // ...
}
```

`DefaultMethodEndpointAdapter` must:

1. Confirm the endpoint method is supported.
2. Select a **`MethodArgumentResolver`** matching `@RequestPayload` and type `GetOrderRequest`.
3. Read XML from the request payload and convert it to a Java object using the supported and configured JAXB/OXM mechanism.
4. Invoke the endpoint method.
5. Select a **`MethodReturnValueHandler`** matching `@ResponsePayload` and `GetOrderResponse`.
6. Write the response XML into `MessageContext` so the SOAP stack creates the outbound message.

`@RequestPayload` **is not full XSD validation**. Successful JAXB unmarshalling does not mean facets like `xs:pattern`, `maxLength`, or `minOccurs` were verified against the contract. If strict validation is needed, configure a schema validation mechanism.

Supported parameter/response types in Spring-WS can include XML `Source`, DOM elements, JAXB objects, or certain SOAP header/context types depending on the adapter and classpath libraries. The exact list depends on the Spring-WS version and registered resolvers.

### 4.3. Role of JAXB Inside the Adapter

JAXB is the **XML ↔ Java bridge**. Given XSD:

```xml
<xs:element name="GetOrderRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="orderId" type="xs:long"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
```

XJC can generate Java class `GetOrderRequest` with `getOrderId()`. At runtime, upon receiving:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

the adapter/resolver uses the matching JAXB mapping to turn the payload into a Java object. Ensure:

- Generated classes belong to **Jakarta JAXB** (`jakarta.xml.bind.*`) if using the corresponding Spring-WS/Jakarta generation.
- Matching namespaces appear in `@XmlSchema`, `@XmlRootElement`, or `ObjectFactory`.
- Both the JAXB runtime provider and resolvers are on the classpath.
- The method has a signature supported by the adapter; if XJC generates `JAXBElement<T>`, handle the wrapper properly.
- Output XML remains XSD-valid, especially for responses.

Never alter the schema/WSDL just to work around a missing JAXB runtime or unsupported method signature.

### 4.4. Error: "Endpoint Mapped, Yet No Adapter Supports It"

If the dispatcher selects a `MethodEndpoint` yet no adapter returns `true` from `supports(...)`, execution fails with a configuration/unsupported error; this error is **distinct** from not finding an endpoint.

Possible causes:

- Annotation-driven config or `@EnableWs` was not enabled.
- Using parameter or return types unsupported by `DefaultMethodEndpointAdapter`.
- Missing JAXB runtime/OXM or malformed generated classes.
- Custom mapping returning an object lacking a matching adapter.
- Spring-WS dependency version mismatch across BOM overrides breaking adapter or resolver compatibility.

**Verification flow:** log payload QName → verify which method mapping picked → verify `DefaultMethodEndpointAdapter` bean and `supports` → verify argument resolvers/return value handlers → only then inspect JAXB/XSD.

### 4.5. Should You Write a Custom `EndpointAdapter`?

Very rarely needed for standard contract-first SOAP. If a specialized parameter is unsupported, first check whether **`WsConfigurer.addArgumentResolvers(...)`** or `addReturnValueHandlers(...)` solves it. Those hooks extend `DefaultMethodEndpointAdapter` without rewriting dispatch.

A custom adapter is justified only for a **completely different endpoint model**: for instance, an internal handler framework with its own interface needing standardized response creation. Adding a custom adapter must include tests verifying `supports` does not collide with built-in adapters.

## 5. `EndpointExceptionResolver`: Turning Exceptions into Controlled Responses

When an endpoint (or related processing step) throws an exception, the dispatcher consults registered `EndpointExceptionResolver` beans. Interface:

```java
boolean resolveException(
        MessageContext messageContext,
        Object endpoint,
        Exception ex);
```

Meaning of the return value:

- **`true`:** the resolver claims it handled the exception, typically creating an appropriate SOAP Fault or response.
- **`false`:** the resolver did not handle the exception, allowing subsequent resolvers to try.

The `endpoint` parameter may be `null` if the exception occurred before an endpoint was selected.

Do not assume every HTTP/TLS/parser error goes through `EndpointExceptionResolver`. Errors can happen **before `MessageDispatcher` has a valid SOAP `MessageContext`**, or be handled by a gateway, message factory, security interceptor, or transport.

### 5.1. Three Common Resolvers

| Resolver | How It Works | Best Fit |
| --- | --- | --- |
| `SoapFaultAnnotationExceptionResolver` | Reads `@SoapFault` annotation on exception classes. | Business errors with simple, fixed Fault rules. |
| `SoapFaultMappingExceptionResolver` | Maps exception classes/names to `SoapFaultDefinition` config. | Centralizing many exceptions without modifying exception classes. |
| `SimpleSoapExceptionResolver` | Creates a default Server/Receiver Fault, often copying exception message. | Fallback for unmapped exceptions; restrict internal info leakage. |

Spring-WS may register default resolvers under annotation-driven configuration. When declaring custom resolvers, verify **`Ordered` precedence** so specific resolvers run before overly broad fallbacks.

### 5.2. Approach 1: `@SoapFault` Annotation

Example error for an invalid order ID request:

```java
package com.example.orders.fault;

import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid order ID",
    locale = "en")
public class InvalidOrderIdException extends RuntimeException {

    public InvalidOrderIdException() {
        super("Invalid order ID");
    }
}
```

Inside endpoint/domain logic:

```java
if (request.getOrderId() == null || request.getOrderId().signum() <= 0) {
    throw new InvalidOrderIdException();
}
```

When `SoapFaultAnnotationExceptionResolver` is registered and handles the exception, it constructs a SOAP Fault per the annotation.

**Version note:** `FaultCode.CLIENT` maps to client-side error semantics in SOAP 1.1; in SOAP 1.2, the standard term is **Sender**. Spring-WS provides matching abstractions, yet always inspect wire Faults under your chosen SOAP version.

**Contract note:** `@SoapFault` specifies the SOAP Fault code/reason. It **does not automatically generate an XSD `detail` element** just because the WSDL declares a `wsdl:fault`. If the contract requires `<ord:InvalidOrderFault>...`, configure appropriate fault-detail generation.

### 5.3. Approach 2: `SoapFaultMappingExceptionResolver`

When you want configuration outside exception classes:

```java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
class SoapFaultConfig {

    @Bean
    SoapFaultMappingExceptionResolver domainFaultResolver() {
        Properties mappings = new Properties();

        mappings.setProperty(
            "com.example.orders.fault.OrderNotFoundException",
            "CLIENT,Order not found,en");

        SoapFaultMappingExceptionResolver resolver =
                new SoapFaultMappingExceptionResolver();

        resolver.setExceptionMappings(mappings);
        resolver.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return resolver;
    }
}
```

In this example, `OrderNotFoundException` is assumed to be an actual business exception class in the project. The mapping string uses the format **`faultCode,faultString,locale`**. When SOAP Fault details are needed, add detail-generation logic per contract.

**`@SoapFault` and exception-class mapping are two illustrative approaches.** You do not need to configure both for the same exception unless intentionally managing precedence.

Never set `defaultFault` on a very-high-precedence resolver and accidentally swallow every exception, starving `SoapFaultAnnotationExceptionResolver` or specialized resolvers. When using a fallback, place it last in the chain.

### 5.4. Approach 3: Custom Fault Detail Matching XSD Contract

In a contract-first WSDL, suppose `GetOrder` declares fault detail `OrderNotFoundFault`:

```xml
<ord:OrderNotFoundFault xmlns:ord="urn:example:orders:v1">
    <ord:code>ORDER_NOT_FOUND</ord:code>
    <ord:message>Order does not exist</ord:message>
</ord:OrderNotFoundFault>
```

This element must be defined as an **XSD global element** and referenced from `wsdl:message/wsdl:fault` under the matching binding.

An implementation approach can be:

1. Define the business exception carrying a safe error code and required fields.
2. Write a resolver extending `AbstractSoapFaultDefinitionExceptionResolver` or a suitable resolver, or use the application's SOAP Fault builder.
3. Choose fault code/reason and attach a **`SoapFaultDetail`** with XML matching the XSD QName, sequence, and types.
4. Never include stack traces, SQL, tokens, private keys, or server internals in client-facing faults.
5. Verify the `detail` structure and client decoding via SOAP contract tests.

Being able to emit a Fault **does not guarantee** the Fault complies with the WSDL. Test detail structure and SOAP version independently.

## 6. SOAP Faults: Business Errors vs. Infrastructure Errors Differ

SOAP 1.1 Fault example for an invalid order ID:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid order ID</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

In SOAP 1.2, the Fault structure uses `env:Fault/env:Code/env:Value` and `env:Fault/env:Reason`; corresponding codes are normally `Sender` and `Receiver`. Do not build a client parser that only reads `<faultcode>` if your contract uses SOAP 1.2.

### 6.1. Error Responsibility Classification Table

| Scenario | Appropriate Handling Layer | Notes |
| --- | --- | --- |
| Payload QName has no endpoint | Mapping/dispatcher | Usually a routing or contract error; exact response varies by config. |
| Endpoint exists yet method signature unsupported | Adapter/configuration | Inspect argument and return-type resolvers, not just `@PayloadRoot`. |
| Non-well-formed XML | XML parser/message factory | May fail before endpoint logic and business resolvers. |
| Well-formed XML violating XSD | Schema validation interceptor | Can yield a Client/Sender Fault per config; may never reach endpoint. |
| Order not found | Domain service + `EndpointExceptionResolver` | Produces business Fault with WSDL detail if contract requires. |
| Unexpected system exception | Fallback resolver + internal logging | Keep fault string safe; never leak stack traces. |
| Unrecognized mandatory SOAP Header | SOAP protocol/header processor | `MustUnderstand` Fault per role/actor; distinct from business errors. |
| Invalid signature, token, or certificate | WSS4J/TLS/security layer | Fault or HTTP/TLS failure per layer and security policy. |
| Request exceeds gateway size limit | HTTP gateway/transport | May return HTTP 413 before any SOAP Fault is created. |

No single universal `EndpointExceptionResolver` fixes every case in the table. Security and XML parsing require dedicated configuration.

## 7. How Does `EndpointInterceptor` Coordinate with the Three Mechanisms?

`EndpointInvocationChain` can attach one or more `EndpointInterceptor` beans. The interface supports:

```java
boolean handleRequest(MessageContext context, Object endpoint);
boolean handleResponse(MessageContext context, Object endpoint);
boolean handleFault(MessageContext context, Object endpoint);
void afterCompletion(
        MessageContext context, Object endpoint, Exception ex);
```

Signatures above omit `throws Exception` for readability.

**Basic lifecycle:**

1. **Mapping first:** the endpoint/chain must be identified before its attached interceptor list is known.
2. **`handleRequest`:** runs before the adapter invokes the endpoint. Returning `true` continues; `false` halts the rest of the chain. The interceptor can build its own response per its design.
3. **`handleResponse`:** processes normal responses after the adapter finishes, usually in **reverse order** relative to interceptors whose `handleRequest` succeeded.
4. **`handleFault`:** handles SOAP Faults created during the cycle when applicable, e.g., appending safe tracking metadata.
5. **`afterCompletion`:** cleans up context/resources for interceptors that completed `handleRequest` successfully; also typically runs in reverse order.

Never claim `handleFault` is invoked for **every** error: an exception may be blocked before a valid SOAP `MessageContext` exists, or a parser/gateway may bypass the normal chain.

### 7.1. What Belongs in an Interceptor?

| Need | Recommended Placement | Notes |
| --- | --- | --- |
| Validate payload against XSD | `PayloadValidatingInterceptor` | Verify schema, version, and request/response validation flags. |
| Check WS-Security | `Wss4jSecurityInterceptor` or supported security stack | Verify tokens, signatures, timestamps, certificates; never treat header presence as security. |
| Attach correlation ID and metrics | Custom `EndpointInterceptor` | Avoid logging full XML containing sensitive data. |
| Business authorization per order/tenant | Application service or suitable security layer | Never trust unverified SOAP Headers. |
| Convert business exceptions into SOAP Faults | `EndpointExceptionResolver` | Dedicated responsibility of resolvers. |
| Determine operation from payload QName | `EndpointMapping` | Do not reimplement routing inside every interceptor. |
| Convert XML into JAXB objects | `EndpointAdapter` / method argument resolvers | Interceptors should not manually unmarshal every request. |

Interceptors fit cross-cutting policies; never turn them into a second business endpoint.

### 7.2. Registering Interceptors via `WsConfigurer`

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
@EnableWs
public class WsConfig implements WsConfigurer {

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();

        validator.setSchema(
                new ClassPathResource("xsd/orders-v1.xsd"));
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
```

Assuming `xsd/orders-v1.xsd` is on the classpath and matches request/response payloads. This snippet illustrates registration via `@EnableWs`/`WsConfigurer`; the real application still needs Servlet, endpoint, JAXB, and schema configuration.

**Never let XSD checks substitute for WS-Security.** XSD checks data shape; WS-Security checks tokens/signatures/timestamps/certificates per policy.

## 8. Contract-First Example from XSD to Endpoint, Response, and Fault

Let us build the `GetOrder` contract to tie all three abstractions together.

### 8.1. Condensed XSD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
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
                <xs:element name="orderId" type="xs:positiveInteger"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="OrderNotFoundFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="xs:string"/>
                <xs:element name="message" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

`GetOrderRequest` and `GetOrderResponse` have global QNames used by mapping/JAXB. `OrderNotFoundFault` is the detail payload that can also be declared in WSDL; emitting the Fault detail requires a matching resolver.

### 8.2. Inbound Message

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

### 8.3. Checkpoints Through Each Abstraction

```text
1. MessageDispatcherServlet receives HTTP SOAP.
2. MessageDispatcher begins processing MessageContext.
3. PayloadRootAnnotationMethodEndpointMapping detects:
      {urn:example:orders:v1}GetOrderRequest.
4. Mapping returns EndpointInvocationChain for OrderEndpoint.getOrder(...).
5. EndpointInterceptor.handleRequest validates request/safety policies.
6. DefaultMethodEndpointAdapter checks supports(MethodEndpoint).
7. Adapter reads JAXB request, calls OrderEndpoint.getOrder(...).
8a. Success: JAXB response → handleResponse → SOAP Body response.
8b. OrderNotFoundException:
      EndpointExceptionResolver → SOAP Fault → handleFault when applicable.
9. Transport returns SOAP response or error response.
```

### 8.4. Success Response

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Body>
        <ord:GetOrderResponse>
            <ord:orderId>42</ord:orderId>
            <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

### 8.5. Failed Request Because Order Was Not Found

Suppose the domain throws `OrderNotFoundException` and a business resolver is configured. A SOAP 1.1 Fault might look like:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Order not found</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
```

If the WSDL requires fault detail `OrderNotFoundFault`, the resolver or fault-building component must attach a matching `detail`. Returning the right `faultcode` and `faultstring` alone is insufficient for clients to decode a WSDL-typed fault.

### 8.6. What Role Does WSDL Play?

In WSDL 1.1, `types` describes XSDs, `message` references elements, `portType` defines operations, `binding` defines SOAP actions/serialization, and `service` publishes endpoint URLs.

**`MessageDispatcher` does not choose Java endpoints by walking the full WSDL tree on every request.** Runtime routing relies on configured `EndpointMapping` beans, usually by payload QName or SOAPAction. Consequently, a **WSDL may publish an operation while the runtime endpoint lacks a matching mapping**. Conformance tests are needed to catch this.

## 9. Selection Order and Default Mechanisms

When using `@Configuration @EnableWs`, Spring-WS provides useful defaults:

- Mappings for `@PayloadRoot`, `@SoapAction`, and WS-Addressing `@Action`.
- `DefaultMethodEndpointAdapter` for annotated endpoint methods.
- Resolvers such as `SoapFaultAnnotationExceptionResolver` and `SimpleSoapExceptionResolver`.

The exact list, ordering, and extensibility depend on the Spring-WS version and how Boot/application context organizes beans. **Inspect the actual beans** in your application whenever upgrading major Spring versions.

### 9.1. When Multiple Mappings Match

Suppose method A has `@PayloadRoot`, method B has `@SoapAction`, and a SOAP request satisfies both QName and SOAPAction. The dispatcher chooses based on the **order** of registered mappings. Behavior can surprise teams that inspect only annotations without checking configuration.

How to prevent surprises:

1. Follow one routing convention clearly reflected in WSDL and development docs.
2. Avoid registering overlapping QNames, SOAPActions, or unintentional custom defaults.
3. When multiple mappings are required, explicitly set and test their order.
4. Write an integration test where SOAPAction conflicts with payload QName to verify behavior.

Never depend on accidental classpath or bean-scanning order.

### 9.2. When Multiple Resolvers Handle the Same Exception

If a specialized resolver builds the Fault first, the fallback does not need to run. If a fallback has too high precedence and catches everything, business resolvers can be bypassed.

Place **specific resolvers first** and fallbacks last; when writing custom resolvers, return `false` for exceptions outside their scope. Avoid a catch-all resolver that forces every failure into a generic SOAP Fault, blurring contract errors with infrastructure/security errors.

## 10. When to Extend Each Component?

| Scenario | First Extension Point to Inspect |
| --- | --- |
| New SOAP operation in current namespace | Add global XSD element, WSDL operation if needed, and `@PayloadRoot` method. |
| Must route by partner's SOAPAction | `@SoapAction` and matching mapping. |
| Must resolve custom Java argument type | `MethodArgumentResolver` via `WsConfigurer`. |
| Must write response as specialized XML | `MethodReturnValueHandler` or an adapter-supported return type. |
| Completely different legacy endpoint API | Inspect `MessageEndpoint`/`PayloadEndpoint` before considering a custom `EndpointAdapter`. |
| Need correlation IDs or metrics | `EndpointInterceptor`; avoid logging sensitive data. |
| Need XSD schema checks | `PayloadValidatingInterceptor`. |
| Need WS-Security signature verification | WSS4J security interceptor and matching policy. |
| Map domain exceptions to SOAP Faults | `@SoapFault` or `SoapFaultMappingExceptionResolver`. |
| Add WSDL-typed fault details | Custom SOAP fault resolver or detail-building component. |
| SOAP request matches no mapping | Inspect QName, SOAPAction, mapping config, and WSDL first. |

Choosing the right extension point minimizes coupling to dispatcher internals and eases Spring-WS upgrades.

## 11. SOAP Headers and Security Processing in This Architecture

A SOAP Header can carry correlation IDs, WS-Addressing, WS-Security, or gateway directives. These headers are **not part of the payload XSD by default**.

### 11.1. `mustUnderstand`, `actor`, and `role`

- SOAP 1.1 uses `soap:actor`; SOAP 1.2 uses `env:role` to target specific nodes.
- `mustUnderstand` requires the targeted node to understand/process mandatory headers, or emit a `MustUnderstand` SOAP Fault.
- This rule applies at **SOAP node/header processing**; never assume the business endpoint ran securely merely because `DefaultMethodEndpointAdapter` received a JAXB payload.

If a gateway processes security headers, document **which node is responsible** and how headers are forwarded. Endpoint runtime code cannot treat receiving `GetOrderRequest` alone as proof that a signature was valid.

### 11.2. WS-Security and Verification Errors

A Spring-WS application can use `Wss4jSecurityInterceptor` to verify WS-Security headers per policy: tokens, signatures, timestamps, encryption, and certificates. If verification fails, the security component can stop the chain or produce an appropriate SOAP Fault.

Never collapse all security failures into `OrderNotFoundException` or generic business Faults. Distinguish:

- **Unrecognized mandatory header** → `MustUnderstand` rules.
- **Understood header with bad signature/timestamp** → security verification failure.
- **Valid signature yet caller lacks access to order** → authorization failure.
- **Payload violates XSD** → schema validation failure.
- **Order does not exist** → domain error.

Each category carries distinct response and logging policies. Also configure parsers securely against **XXE**, external entities, entity expansion, XML Signature Wrapping, and resource size limits before data is fully processed.

## 12. Testing `MessageDispatcher` with `MockWebServiceClient`

Spring-WS Test provides `MockWebServiceClient` to dispatch requests through `MessageDispatcher` inside the `ApplicationContext`, exercising registered mappings/adapters/interceptors/resolvers. This kind of test is far more valuable than calling `endpoint.getOrder(...)` directly when verifying dispatch.

### 12.1. Testing Success Cases

Suppose the application configures:

- `OrderEndpoint` and `OrderService` beans.
- `@EnableWs` or auto-configuration registering mappings/adapters/resolvers.
- JAXB classes for request/response and valid XML schemas.
- Test configuration wiring the right `MessageDispatcher`.

Example using JUnit 5 and Spring-WS Test:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

class OrderSoapDispatchTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void routesGetOrderToEndpoint() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(applicationContext);

        String request = """
            <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
                <ord:orderId>42</ord:orderId>
            </ord:GetOrderRequest>
            """;

        String response = """
            <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
                <ord:orderId>42</ord:orderId>
                <ord:status>CONFIRMED</ord:status>
            </ord:GetOrderResponse>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
                .andExpect(noFault())
                .andExpect(payload(new StringSource(response)));
    }
}
```

This snippet **assumes the test loads a Spring `ApplicationContext`** and the service holds consistent test data. In a real project, add appropriate test context annotations, mock/stub repositories, or seed data for order 42.

`MockWebServiceClient` does not open a real HTTP socket; it focuses on the Spring-WS pipeline **past transport**. To test TLS, reverse proxies, Content-Type, HTTP limits, and external clients, write integration tests over real networking.

### 12.2. Testing Faults

Given `InvalidOrderIdException` annotated with `@SoapFault` and actually thrown by the endpoint:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

// ... inside test:
String invalid = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>0</ord:orderId>
    </ord:GetOrderRequest>
    """;

client.sendRequest(withPayload(new StringSource(invalid)))
        .andExpect(clientOrSenderFault("Invalid order ID"));
```

**Test case design note:** the example XSD defines `orderId` as `xs:positiveInteger`. If `PayloadValidatingInterceptor` has `validateRequest=true`, a request with value `0` is **blocked by XSD validation before the endpoint**, so the test asserts a validation Fault rather than `InvalidOrderIdException`. To test the business resolver, send an **XSD-valid request that violates domain rules**, such as a non-existent positive order ID—or isolate a test with explicit resolver config, noting clearly which layer is under test.

Testing at the exact right layer separates schema bugs, domain bugs, and adapter bugs.

### 12.3. Minimum Test Case Suite

| Case | Data / Trigger | What to Assert |
| --- | --- | --- |
| Valid payload QName | `{urn:example:orders:v1}GetOrderRequest` | Mapping picks right endpoint; adapter handles request. |
| Wrong namespace | `{urn:example:wrong}GetOrderRequest` | Does not mis-map; explicit error behavior. |
| Wrong local name | `GetOrdersRequest` | Does not silently fall into wrong endpoint/default. |
| Wrong SOAPAction | Action header conflicts with WSDL | Mapping/transport behaves per chosen strategy; never runs wrong operation unexpectedly. |
| Unsupported JAXB signature | Method parameter type lacking resolver | Adapter/configuration error caught. |
| XSD invalid | Missing required element, wrong order, wrong type | Validation blocks request when enabled. |
| Domain exception | Valid request yet order missing | Resolver emits business SOAP Fault with right code/reason/detail. |
| System error | Repository throws unexpected exception | Safe fallback Fault with internal logging. |
| Invalid security | Missing/invalid signature, timestamp, token | Security layer rejects before business side effects. |
| Invalid response | Endpoint returns XSD-invalid XML | Caught by response validation when enabled. |
| `mustUnderstand` header | Mandatory header targeting node yet unsupported | `MustUnderstand` SOAP Fault when protocol requires. |
| SOAP 1.2 | Switch Envelope, binding, and compatible client | Fault codes/reasons and dispatch match SOAP 1.2. |

## 13. Diagnosing Errors by Pipeline Position

### 13.1. "No Endpoint Mapping Found" or Unhandled Requests

Check in order:

1. Is the SOAP Envelope the right version and well-formed XML?
2. What **QName** does the first element in Body carry? Read the namespace URI, not just the prefix.
3. Does the endpoint's `@PayloadRoot` specify the exact `namespace` and `localPart`?
4. Is the class annotated with `@Endpoint` and registered as a Spring bean via component scanning?
5. Is `PayloadRootAnnotationMethodEndpointMapping` present in the `ApplicationContext`?
6. Does another custom default/mapping take higher precedence?
7. If WSDL declares the operation, does the request element in `wsdl:message` match the runtime payload QName?

### 13.2. "No Adapter for Endpoint" or Errors Invoking the Method

Once you confirm the endpoint was mapped:

1. Is `DefaultMethodEndpointAdapter` in the context?
2. Does the method use supported signatures and annotations?
3. Does `@RequestPayload` use a JAXB root class, `JAXBElement<T>`, `Source`, or DOM? Is a matching resolver present?
4. Were JAXB classes generated for the right `jakarta.xml.bind`/`javax.xml.bind` generation?
5. Are JAXB runtime/providers resolved in the dependency tree?
6. Do the return type and `@ResponsePayload` have a compatible handler?
7. Are any Spring-WS libraries overridden out of alignment with the BOM?

### 13.3. Wrong Fault Returned or Internal Errors Exposed

Verify:

- **Where** did the exception actually originate: parser, interceptor, adapter, endpoint, or domain service?
- Which resolvers are registered and in what **`order`**?
- Was the exception handled by a specific resolver or the fallback?
- Is the SOAP version 1.1 or 1.2; do fault code/reason and detail match the contract?
- Did the Fault accidentally include internal exception messages, stack traces, SQL, tokens, or certificates?
- Do Fault tests via `MockWebServiceClient` match live integration client behavior?

### 13.4. "WSDL Exists Yet Endpoint Never Runs"

WSDL describes the **contract**; it is not proof a runtime method is registered. When this happens, trace:

```text
WSDL service/port
   → WSDL binding
      → WSDL portType operation
         → WSDL message/part
            → XSD global element QName
               → Spring-WS @PayloadRoot
                  → EndpointMapping
                     → EndpointAdapter
                        → Endpoint method
```

Find the first mismatch. For instance, if the WSDL uses `{urn:example:orders:v2}GetOrderRequest` while the endpoint still specifies namespace `v1`, valid v2 requests will never map to the v1 method.

## 14. Distinguishing Spring-WS `MessageDispatcher` from Spring MVC `DispatcherServlet`

Both stacks share a similar dispatching pattern, yet their **abstractions and routing criteria differ**:

| Spring Web Services | Spring MVC / REST |
| --- | --- |
| `MessageDispatcherServlet` + `MessageDispatcher` handle Web Services messages. | `DispatcherServlet` handles web/MVC requests. |
| `EndpointMapping` chooses endpoints by QName, SOAPAction, or WS-Addressing. | `HandlerMapping` typically chooses handlers by URL/HTTP method, headers, content negotiation. |
| `EndpointAdapter` invokes SOAP endpoint types. | `HandlerAdapter` invokes MVC controllers/handlers. |
| `EndpointExceptionResolver` handles exceptions in the SOAP pipeline. | `HandlerExceptionResolver` handles exceptions in MVC. |
| `@Endpoint`, `@PayloadRoot`, `@RequestPayload`, `@ResponsePayload`. | `@RestController`, `@RequestMapping`, `@GetMapping`, `@PostMapping`. |
| SOAP Faults per SOAP version/binding. | HTTP statuses and response bodies per REST design. |

**Do not** try to fix SOAP routing bugs by adding `@PostMapping("/ws")` onto an `@Endpoint` assuming Spring-WS will call that method. The servlet URL normally only routes requests to the dispatcher; the **payload QName** or action selects the business endpoint via SOAP mappings.

## 15. Production Design: Security, Logging, and Stability

In enterprise deployments, pair the three dispatch mechanisms with runtime safeguards:

### 15.1. Sufficient Observability Without Data Leaks

Safe items to log/emit as metrics:

- Detected SOAP version, payload QName, and action.
- Selected endpoint mapping/adapter at a level that exposes no secrets.
- Verified/normalized correlation ID.
- Processing duration, successful request counts, SOAP Fault counts by category.
- XML payload sizes, validation failures, WS-Security failures, and timeouts.

Avoid logging raw SOAP Headers when they carry password tokens, security tokens, signatures, private data, or sensitive fields. `PayloadLoggingInterceptor` and `SoapEnvelopeLoggingInterceptor` are helpful in development, yet require strict log-level, masking, and retention policies in production.

### 15.2. Protecting Parsers and Resources

A service with proper mappings and adapters can still run out of memory if XML is oversized or triggers entity expansion. Enforce:

- HTTP body size limits at the gateway/transport layer.
- Element count, depth, parse time, and post-decompression size limits where supported by the platform.
- Disabling DTDs/external entities when unneeded; using hardened XML parsers.
- Proper XSD validation plus signature/timestamp verification before business side effects.
- Connection/concurrency limits, timeouts, and per-client quotas.
- Never using Fault reasons to reveal implementation or security configuration details.

### 15.3. Managing Contract Versions

When bumping XSD/WSDL versions or upgrading Spring-WS:

1. Maintain old and new golden request/response/Fault fixtures.
2. Verify `@PayloadRoot` QNames match published schemas.
3. Verify adapter/JAXB serialization did not change unexpectedly.
4. Verify custom `EndpointExceptionResolver` beans still emit version-accurate Fault details.
5. Verify WS-Security headers, certificates, and policies remain compatible.
6. When running v1/v2 side by side, ensure no custom mapping or default route leaks v1 requests into v2 endpoints or vice versa.
7. Test through real clients/gateways alongside `MockWebServiceClient`.

## 16. Practice Exercises with Answers

### Exercise 1. Separating Responsibilities

A request carries payload `{urn:example:orders:v1}GetOrderRequest`. Which component chooses the method; which converts XML to objects; and which produces a SOAP Fault when the method throws a business exception?

**Answer:** `EndpointMapping` chooses the method; `EndpointAdapter` with method argument/return handlers invokes it and handles JAXB; `EndpointExceptionResolver` maps exceptions to Faults when configured.

### Exercise 2. Changing the XML Prefix

A client changes `<ord:GetOrderRequest>` to `<o:GetOrderRequest>` while both `ord` and `o` point to `urn:example:orders:v1`. Does `@PayloadRoot` matching change?

**Answer:** No. Mapping matches by QName consisting of **namespace URI and local name**, not XML prefix.

### Exercise 3. Wrong Namespace

WSDL v2 publishes `urn:example:orders:v2` while `@PayloadRoot` on the server still uses `urn:example:orders:v1`. Will changing `@SoapAction` to a new string guarantee the endpoint works?

**Answer:** No. If primary routing relies on `@PayloadRoot`, the QName remains mismatched. Align the WSDL/XSD/endpoint mapping, and check mapping order if multiple mechanisms coexist.

### Exercise 4. Adapter Error

Mapping selects `OrderEndpoint.getOrder(...)`, yet the method parameter is a custom class with no argument resolver. What should you fix?

**Answer:** Check whether a built-in JAXB/`Source` type can be used instead. If a custom type is genuinely required, register a matching `MethodArgumentResolver` via `WsConfigurer` and test it. Never write a custom `EndpointMapping` to fix an adapter error.

### Exercise 5. Two Competing Resolvers

A custom resolver has `setOrder(HIGHEST_PRECEDENCE)` and sets a default fault for every exception. `@SoapFault` on `InvalidOrderIdException` stops producing the expected output. Why?

**Answer:** The higher-precedence resolver handles the exception before `SoapFaultAnnotationExceptionResolver` runs. Adjust ordering/scope; specialized resolvers should only handle exceptions in their scope, leaving fallbacks last.

### Exercise 6. Validation and Domain Exceptions

The XSD requires `orderId` to be a positive integer, the request sends `0`, and the validation interceptor is enabled. Is a test expecting `InvalidOrderIdException` from the endpoint right?

**Answer:** Usually not. Validation blocks the request before the adapter calls the endpoint. To test the domain resolver, use an **XSD-valid request** that violates business logic, such as a non-existent positive ID.

### Exercise 7. WSDL-Typed Fault Detail

A service declares `OrderNotFoundFault` in its WSDL. The code only throws an exception annotated with `@SoapFault(faultCode=CLIENT)`. Will clients reliably receive the `OrderNotFoundFault` detail?

**Answer:** No. The annotation sets the Fault code/reason, yet does not automatically emit XSD-typed details. Implement detail mapping and test against real XML.

### Exercise 8. Security

A client sends a mandatory `wsse:Security` SOAP Header, yet the application only has `@PayloadRoot` and a JAXB adapter. Does that prove the signature was verified?

**Answer:** No. Mapping/adapter handle the payload; you must configure and execute a matching WS-Security stack/interceptor to verify signatures, tokens, timestamps, certificates, and authorization policies.

### Exercise 9. Choosing Testing Tools

If you only have unit tests calling `new OrderEndpoint(...).getOrder(...)`, have you tested `EndpointMapping`, `EndpointAdapter`, and `EndpointExceptionResolver`?

**Answer:** No. That unit test only verifies Java method logic. Use `MockWebServiceClient` to exercise `MessageDispatcher`, plus live transport integration tests for TLS, SOAPAction/Content-Type, reverse proxies, and partner compatibility.

## 17. Architectural Checklist Before Publishing a SOAP Endpoint

- [ ] XSD/WSDL defines clear QNames and operations/bindings; runtime endpoints match.
- [ ] `@Endpoint` is registered as a bean and `@PayloadRoot` maps the exact payload root QName.
- [ ] If using `@SoapAction` or WS-Addressing, mapping order rules exist and are tested.
- [ ] No `defaultEndpoint` or overlapping mapping allows unexpected requests to misroute.
- [ ] `DefaultMethodEndpointAdapter` supports every published method signature.
- [ ] JAXB generated classes and runtime match the right generation; no accidental `javax`/`jakarta` mixing.
- [ ] Schema validation for requests/responses is enabled per contract policy.
- [ ] Domain exceptions have dedicated resolvers; fallback faults never leak sensitive data.
- [ ] Fault code/reason/detail match the WSDL and SOAP version where applicable.
- [ ] Interceptors are registered in the right order; `handleRequest`/`handleResponse`/`handleFault` behavior is tested.
- [ ] WS-Security, TLS/mTLS, XML parser safety, and authorization are never skipped.
- [ ] No-mapping, no-adapter, invalid-XML, business-exception, and security-exception cases are tested individually.
- [ ] `MockWebServiceClient` verifies the server pipeline, while real HTTP/gateway tests verify transport and integrated security.
- [ ] Metrics/logging and a versioning plan exist for XSD/WSDL changes.

## 18. Official References

Resources to verify APIs against your exact Spring-WS version:

1. [Spring Web Services Reference — Endpoints, Mapping, and Exception Handling](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — dispatch process, `@PayloadRoot`, `@SoapAction`, interceptors, and Fault resolvers.
2. [EndpointMapping API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointMapping.html) — `getEndpoint(MessageContext)` and `EndpointInvocationChain`.
3. [EndpointInvocationChain API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointInvocationChain.html) — endpoint and interceptors in the chain.
4. [DefaultMethodEndpointAdapter API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/adapter/DefaultMethodEndpointAdapter.html) — argument resolvers and return value handlers.
5. [EndpointExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointExceptionResolver.html) — exception handling via `resolveException`.
6. [SoapFaultMappingExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/SoapFaultMappingExceptionResolver.html) — exception-class mappings.
7. [WsConfigurer API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/config/annotation/WsConfigurer.html) — interceptor registration and adapter customization.
8. [EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointInterceptor.html) — request, response, Fault, and completion callbacks.
9. [MockWebServiceClient API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/MockWebServiceClient.html) — testing `MessageDispatcher` without an HTTP socket.
10. [ResponseMatchers API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/ResponseMatchers.html) — asserting payloads and SOAP Faults.

API names in this lesson were verified against **Spring-WS 4.1.4**. Projects using Spring-WS 5.x or other releases must check migration notes, Java/Jakarta baselines, and configuration compatibility before applying examples verbatim.

## Takeaways

**`EndpointMapping` decides which endpoint to invoke; `EndpointAdapter` decides how to invoke it; `EndpointExceptionResolver` decides how to handle exceptions when requests fail.** `MessageDispatcher` coordinates these components, while `EndpointInterceptor` enforces pre/post-processing policies.

For **contract-first** Spring Web Services, a reliable dispatch pipeline is achieved only when **QNames from XSD/WSDL**, **JAXB mapping**, **SOAP bindings**, **Fault details**, **interceptors**, **XML security**, and **WS-Security** are configured consistently and tested with realistic SOAP messages.
