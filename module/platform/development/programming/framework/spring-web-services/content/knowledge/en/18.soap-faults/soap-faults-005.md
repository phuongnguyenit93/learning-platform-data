# `EndpointExceptionResolver` and the Endpoint Exception-Handling Boundary

## Learning Objectives

In the **SOAP Fault** chapter of the **SPRING_WEB_SERVICES** module, this lesson examines how Spring Web Services (Spring-WS) converts certain exceptions thrown during SOAP endpoint processing into contract-compliant error responses. The material sits in a **contract-first** context: XSD/WSDL defines data and operations, JAXB maps XML to Java, `MessageDispatcher` coordinates endpoints, interceptors enforce cross-cutting policies, and SOAP clients expect deterministic, decodable responses or Faults.

After this lesson, you will be able to:

1. Explain where `EndpointExceptionResolver` sits in the `MessageDispatcher` lifecycle and how it differs from `EndpointMapping`, `EndpointAdapter`, and `EndpointInterceptor`.
2. Understand the `resolveException(MessageContext, Object, Exception)` signature and the semantics **`true` = handled**, **`false` = not handled**.
3. Recognize the built-in resolvers: `SoapFaultMappingExceptionResolver`, `SoapFaultAnnotationExceptionResolver`, `SimpleSoapExceptionResolver`, and how ordering/chaining works.
4. Distinguish **SOAP 1.1** and **SOAP 1.2** Faults, especially `Client/Server` vs. `Sender/Receiver`, `Code/Reason` structure, and `detail`.
5. Design protocol-independent business exceptions, map them to safe Fault codes/reasons, and append XSD/WSDL-compliant **typed fault detail** when required.
6. Identify resolver boundaries: HTTP/TLS, XML parsing, oversized requests, missing endpoint mappings, security interceptors, and errors that bypass standard dispatch.
7. Prevent leaking exception messages, stack traces, SQL, tokens, keys/certificates, or unauthorized resource details via SOAP Faults.
8. Configure resolver ordering so specialized mappings precede fallbacks, and distinguish a created Fault from an unresolved exception.
9. Write unit tests, SOAP dispatcher tests via `MockWebServiceClient`, and integration tests through real HTTPS/gateways/clients; evaluate Fault compatibility across WSDL versions.

## 1. Why Does a SOAP Endpoint Need an Exception-Handling Boundary?

Consider a `GetOrder` SOAP operation. The client sends an order ID; the server might:

- Return `GetOrderResponse` when the request is valid and access is authorized.
- Detect an XSD-invalid order ID before invoking the endpoint.
- Call the application service and receive `OrderNotFoundException`.
- Encounter a database timeout or an error from a downstream SOAP client.
- Reject the request because a WS-Security signature is invalid or a certificate is untrusted.
- Hit an oversized HTTP request rejected by the gateway before Spring-WS ever sees a SOAP message.

Handling all of these via `catch (Exception)` inside each `@Endpoint` method brings serious drawbacks: code duplication, internal data leaks, inconsistent SOAP Fault details, and fragile WSDL contract maintenance.

**`EndpointExceptionResolver` addresses a specific scope:** when an exception enters Spring-WS dispatcher exception handling, the resolver gets the opportunity to **translate the exception into a policy-compliant SOAP response/Fault**. It is not a global HTTP filter and does not replace security, the XML parser, or the gateway.

### 1.1. Three Responsibilities to Distinguish

| Question | Primary component | Example |
| --- | --- | --- |
| "Which operation does this message invoke?" | `EndpointMapping` | QName `{urn:example:orders:v1}GetOrderRequest` selects `getOrder(...)`. |
| "How is that method invoked?" | `EndpointAdapter`, JAXB/argument resolvers | Converts XML to `GetOrderRequest`, runs method, builds response. |
| "What response becomes of an exception handled by the dispatcher?" | **`EndpointExceptionResolver`** | `OrderNotFoundException` → SOAP Fault with contracted code, reason, and detail. |

**`EndpointInterceptor`** enforces policies before/after endpoint invocation, including validation, tracing, WS-Security, or observing SOAP Faults. It can halt the chain or produce a Fault on its own. Having an exception resolver therefore **does not guarantee** every interceptor error flows through the resolver.

## 2. Conceptual Flow from SOAP Request to Fault

```mermaid
flowchart TD
    C["SOAP client"] --> T["TLS / gateway / HTTP transport"]
    T --> P["XML/SOAP message parsing"]
    P --> D["MessageDispatcher + MessageContext"]
    D --> M["EndpointMapping"]
    M -->|Matched| CH["EndpointInvocationChain"]
    M -->|No match| NM["Routing error or separate handling path"]
    CH --> I["EndpointInterceptor.handleRequest"]
    I -->|Proceed| A["EndpointAdapter + JAXB"]
    I -->|Block / create Fault| IF["Interceptor outcome; does not default through resolver"]
    A --> E["@Endpoint → application service"]
    E -->|Success| S["SOAP response"]
    E -->|Exception| X["EndpointExceptionResolver chain"]
    X -->|Resolver returns true| F["SOAP Fault/response handled"]
    X -->|No resolver handled| U["Remaining exception reaches another error layer"]
    F --> H["Interceptor handleFault when applicable"]
    S --> R["Interceptor handleResponse when applicable"]
    H --> O["Transport sends message if possible"]
    R --> O
    IF --> O
```

This diagram is a **responsibility model**, not a promise that every error passes through every box. When a request is rejected at TLS, a proxy, or the XML parser before `MessageContext` exists, you cannot rely on `EndpointExceptionResolver` to create a SOAP Fault.

### 2.1. What Is an Error at the "Endpoint Boundary"?

In this lesson, the "endpoint boundary" encompasses the dispatcher coordinating mappings, interceptors, adapters, and endpoint invocation during a SOAP exchange. Spring-WS defines `EndpointExceptionResolver` to resolve exceptions during endpoint execution; the `endpoint` parameter may even be `null` if no endpoint had been selected when the error occurred.

However, **having `endpoint=null` in the API signature does not prove every mapping or parsing error goes through the resolver automatically**. When investigating an incident, observe where the exception actually arises and how your Spring-WS/transport version behaves.

### 2.2. Business Errors Should Cross a Clean Boundary

Suppose the application service throws `OrderNotFoundException`; the endpoint should not build SOAP XML by string concatenation. Let the SOAP adapter/resolver decide which Fault fits the contract. That way, the same use case can be reused for REST, batch jobs, or message consumers without depending on `SoapMessage`.

## 3. API Contract of `EndpointExceptionResolver`

The interface lives at:

```java
package org.springframework.ws.server;

import org.springframework.ws.context.MessageContext;

public interface EndpointExceptionResolver {

    boolean resolveException(
            MessageContext messageContext,
            Object endpoint,
            Exception ex);
}
```

This is the abbreviated signature for study, not an interface you declare yourself in your project.

Meaning of each parameter:

- **`messageContext`**: request/response and properties of the Web Services exchange handled by the dispatcher.
- **`endpoint`**: selected/executed endpoint; **may be `null`** when no endpoint existed at the time of the exception.
- **`ex`**: exception to resolve.

### 3.1. `true` and `false` Do Not Mean "Business Success/Failure"

| Return | Meaning from resolver | Consequence |
| --- | --- | --- |
| `true` | "I **handled** this exception." | Dispatcher does not try subsequent resolvers for this exception. Resolver usually created a SOAP Fault. |
| `false` | "I **did not handle** this exception." | Dispatcher can try the next resolver. |
| No resolver handles it | Exception remains at dispatcher/transport level. | Response behavior depends on the stack's error handling; no SOAP Fault is guaranteed. |
| Resolver itself throws | Error handling itself failed. | Risks losing the expected Fault or surfacing an infra error; test fallback and logging. |

**Important:** `true` does not mean the client received bytes on the network, nor does it guarantee the Fault is WSDL-valid if detail-writing code violates the schema. It is strictly **the outcome of exception resolution inside the pipeline**.

### 3.2. Do Not Invoke Resolvers Manually Inside Every Endpoint

Anti-pattern:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    try {
        return mapper.toResponse(
                service.findById(request.getOrderId()));
    } catch (Exception ex) {
        resolver.resolveException(messageContext, this, ex);
        return new GetOrderResponse(); // Wrong response semantics.
    }
}
```

This snippet is **intentionally wrong**: `messageContext` is not naturally in scope in the method, an empty response may violate XSD, and exception handling gets duplicated per endpoint. In Spring-WS, let `MessageDispatcher` drive resolvers while endpoints simply invoke use cases.

## 4. Structure of SOAP 1.1 and SOAP 1.2 Faults

A SOAP Fault is an error element inside the **SOAP Envelope**, distinct from HTTP statuses and from a business response containing `status="FAILED"`.

### 4.1. SOAP 1.1

Example when a client sends an invalid order ID:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid order request</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Components:

- `faultcode`: SOAP error classification, e.g., `Client` or `Server`.
- `faultstring`: human-readable explanation; **never** used to carry stack traces or secrets.
- `faultactor`: optional, indicates the actor causing the Fault.
- `detail`: optional depending on situation, carries structured application error info.

SOAP 1.1 defines standard Fault codes such as `VersionMismatch`, `MustUnderstand`, `Client`, and `Server`.

### 4.2. SOAP 1.2

An equivalent Fault in meaning, yet with a **different structure**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:xml="http://www.w3.org/XML/1998/namespace">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Invalid order request</env:Text>
            </env:Reason>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

SOAP 1.2 uses `Code/Value`, optional `Subcode`, `Reason/Text`, `Node`, `Role`, and `Detail`. The codes corresponding to SOAP 1.1 are typically **`Sender`** and **`Receiver`**.

### 4.3. Rules for Choosing a Fault Code

| Nature of error | Usually considered in SOAP 1.1 | Usually considered in SOAP 1.2 | Notes |
| --- | --- | --- | --- |
| Message problem caused by sender | `Client` | `Sender` | E.g., data violates contract. |
| Server processing/resource error | `Server` | `Receiver` | E.g., external system timeout. |
| Mandatory SOAP header not understood | `MustUnderstand` | `MustUnderstand` | Per header/role rules. |
| Wrong SOAP version | `VersionMismatch` | `VersionMismatch` | May be caught before endpoint. |
| Business error like "order not found" | **Depends on contract** | **Depends on contract** | Do not assume every `NotFound` must use `Client/Sender`. |

**Do not treat this table as an absolute rule for every domain exception.** Partners may require specific fault details or profiles. What is mandatory is a **stable convention verified by WSDL/profile and integration tests**.

### 4.4. Why Do Clients Easily Break When Switching SOAP Versions?

A SOAP 1.1 client may query `faultcode` and `faultstring`; if the server switches to SOAP 1.2 while the client keeps parsing with those XPath queries, the client will fail to read the Fault. Changing SOAP versions also changes Envelope namespaces, Content-Type, and bindings—not just renaming two XML tags.

## 5. Classify Errors by Layer—Do Not Funnel Everything into One Resolver

The table below helps pinpoint the **handling boundary** before writing code.

| Error source | Typical detection point | Role of `EndpointExceptionResolver` |
| --- | --- | --- |
| HTTP request body exceeds proxy limit | API gateway/Servlet/HTTP server | Usually **does not run**; may return HTTP 413. |
| TLS/mTLS handshake fails | TLS stack/gateway | **No SOAP MessageContext**; cannot expect a SOAP Fault. |
| Malformed SOAP Envelope | XML parser/message factory | May fail **before** dispatcher/endpoint. |
| Envelope namespace wrong SOAP version | SOAP parser/protocol | Stack may emit `VersionMismatch`; not a domain resolver concern. |
| Payload QName has no matching endpoint | `EndpointMapping`/dispatcher | No guarantee business resolvers are called. |
| SOAPAction, WS-A Action violates policy | Mapping/protocol/interceptor | Handled per routing/header policy; not automatically by domain resolver. |
| Well-formed request violates XSD | `PayloadValidatingInterceptor` if enabled | Interceptor may emit/block Fault before method; usually skips domain resolver. |
| Invalid WS-Security token/signature/timestamp | WSS4J/security interceptor | May emit dedicated security Fault or block at transport. |
| Adapter cannot handle JAXB method type | `EndpointAdapter`/argument resolver | Exception may surface during dispatch; verify version/path. |
| Application service cannot find order | `@Endpoint` calling service | **Clearest case** for a domain resolver. |
| Business rule forbids canceling order | Domain/application service | Resolver can map to a business Fault. |
| Database or downstream SOAP timeout | Infrastructure/service | Resolver can map to a safe Fault when exception reaches dispatcher. |
| Mapper returns XSD-invalid response | Return handling/response validation | Depends on stage/interceptor handling; domain resolver may not run. |
| Client loses network after server builds response | HTTP/network delivery | Resolver cannot detect or fix client non-receipt. |

**Takeaway:** when asking "Why didn't `EndpointExceptionResolver` catch this?", check whether the exception occurred **before, during, or after** an endpoint invocation and whether the dispatcher actually routed it into the resolver chain.

## 6. Contract-First Design for Business Errors

Let's build a `GetOrder` example with three global elements: `GetOrderRequest`, `GetOrderResponse`, and `OrderNotFoundFault`.

### 6.1. Source XSD

**`src/main/resources/xsd/orders-v1.xsd`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{6}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderIdType"/>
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

`OrderNotFoundFault` is a **global element** intended for `detail`. This example intentionally avoids returning database names, tenant IDs, or sensitive order values inside the Fault.

### 6.2. WSDL Section Declaring the Typed Fault

WSDL 1.1 can declare:

```xml
<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="tns:GetOrderRequest"/>
</wsdl:message>

<wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="tns:GetOrderResponse"/>
</wsdl:message>

<wsdl:message name="OrderNotFoundMessage">
    <wsdl:part name="fault" element="tns:OrderNotFoundFault"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
        <wsdl:fault name="OrderNotFound"
                    message="tns:OrderNotFoundMessage"/>
    </wsdl:operation>
</wsdl:portType>
```

This is an **excerpt** for use inside a complete `wsdl:definitions` document where `wsdl` and `tns` are declared; it also requires SOAP bindings for the operation and matching `wsdl:fault`, plus `wsdl:service/port`. Having `wsdl:fault` in `portType` **does not automatically make** Spring-WS emit that Fault detail. The runtime must explicitly write the element with that QName and XSD structure.

### 6.3. Fault XML with Typed Detail

SOAP 1.1 example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order not available</faultstring>
            <detail>
                <ord:OrderNotFoundFault>
                    <ord:code>ORDER_NOT_FOUND</ord:code>
                    <ord:message>Order not available</ord:message>
                </ord:OrderNotFoundFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

When a client generates stubs/proxies from the WSDL, it may expect the **typed fault detail** to map into a client-side exception. If the service emits only `faultcode/faultstring` and omits `OrderNotFoundFault`, the client still receives a SOAP Fault but **cannot decode the published business error type**.

**Distinction:** the **outer SOAP Fault envelope** (code/reason) and the **application error detail** (QName, fields, XSD types) are two parts of the contract that must be tested separately.

## 7. Keep Domain Exceptions Independent of SOAP

### 7.1. Domain Model

```java
package com.example.orders.domain;

public final class OrderNotFoundException extends RuntimeException {

    public OrderNotFoundException() {
        super("Order was not found");
    }
}
```

Do not annotate domain classes with `@SoapFault` in this design. The domain only expresses an exceptional use-case outcome; **the SOAP adapter** decides how to respond to SOAP clients. If the application also exposes a REST endpoint, a REST adapter can map this same exception to HTTP conventions without pulling Spring-WS into the domain.

Another exception:

```java
package com.example.orders.domain;

public final class InvalidOrderStateException
        extends RuntimeException {

    public InvalidOrderStateException() {
        super("Invalid order state");
    }
}
```

The messages above are written **fixed and safe** in this example. Still, never rely on `ex.getMessage()` as public Fault text for arbitrary exceptions, since future messages might carry sensitive details.

### 7.2. Application Service

**`OrderLookupService.java`:**

```java
package com.example.orders.application;

public interface OrderLookupService {
    String getStatus(String orderId);
}
```

**`DefaultOrderLookupService.java`:**

```java
package com.example.orders.application;

import com.example.orders.domain.OrderNotFoundException;

public final class DefaultOrderLookupService
        implements OrderLookupService {

    private final OrderRepository repository;

    public DefaultOrderLookupService(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public String getStatus(String orderId) {
        return repository.findStatus(orderId)
                .orElseThrow(OrderNotFoundException::new);
    }
}
```

This is an architectural example assuming `OrderRepository` has a `findStatus(String)` method returning `Optional<String>`. Real implementations may be Spring `@Service` beans with DI, transactions, and authorization. The domain/application layer **never constructs SOAP Faults**.

### 7.3. Lean Endpoint

Assuming JAXB/XJC generates the request/response classes:

```java
package com.example.orders.soap;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

import com.example.orders.application.OrderLookupService;
import com.example.orders.contract.GetOrderRequest;
import com.example.orders.contract.GetOrderResponse;

@Endpoint
public final class OrderEndpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderLookupService service;

    public OrderEndpoint(OrderLookupService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        String status = service.getStatus(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(status);
        return response;
    }
}
```

The endpoint does not `catch` business exceptions. `MessageDispatcher` coordinates resolvers, while application code enforces order rules. JAXB/adapters translate XML payloads to Java per the XSD.

**Example scope limitation:** generated classes, `OrderRepository`, bean registration, WSDL publication, and SOAP transport are not fully implemented in this lesson. In real usage, verify packages/`@XmlRootElement`/`ObjectFactory` on your generated JAXB classes.

## 8. Configuring `SoapFaultMappingExceptionResolver`

This resolver is useful when mapping **exception classes** to fault codes/reasons without forcing domain exceptions to carry Spring-WS annotations.

### 8.1. Domain Mapping Bean

```java
package com.example.orders.soap.fault;

import java.util.Properties;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

import com.example.orders.domain.OrderNotFoundException;
import com.example.orders.domain.InvalidOrderStateException;

@Configuration
public class DomainFaultConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver domainFaultResolver() {
        Properties mappings = new Properties();

        mappings.setProperty(
                OrderNotFoundException.class.getName(),
                "CLIENT,Order not available,en");

        mappings.setProperty(
                InvalidOrderStateException.class.getName(),
                "CLIENT,Invalid order state,en");

        SoapFaultMappingExceptionResolver resolver =
                new SoapFaultMappingExceptionResolver();
        resolver.setExceptionMappings(mappings);
        resolver.setOrder(0);
        return resolver;
    }
}
```

In SOAP 1.1, `CLIENT` maps to `Client`; in SOAP 1.2, Spring-WS translates it to the corresponding `Sender` semantics via the Fault abstraction. Verify actual responses under your message factory's SOAP version.

**Mapping format:** `faultCode,faultString,locale`. Only `faultCode` is required, yet **in production always specify a stable public reason** so it does not fall back to potentially sensitive exception messages.

**Scope note:** This bean declares only explicit exception mappings and sets no `defaultFault`. It should leave unhandled exceptions alone so specialized resolvers or the fallback can run.

### 8.2. Why Use Fully Qualified Exception Class Names

`SoapFaultMappingExceptionResolver` accepts class names or matching substrings and selects mappings by inheritance depth. Using `OrderNotFoundException.class.getName()` pinpoints the exact exception class, avoiding overly broad matches from ambiguous keys.

Never configure `Exception=CLIENT,...` to catch all system errors as input errors. If a DB timeout gets translated to Client/Sender, clients will fruitlessly tweak valid requests while the real issue sits on the server.

### 8.3. Note on Choosing the Fault Code for "NotFound"

This lesson uses `Client/Sender` as an **example convention**: the receiver cannot satisfy the requested lookup. Another contract might choose a different Fault code, a domain-specific Fault detail, or a `found=false` response. Never alter behavior ad hoc: **the WSDL and partner integration spec** dictate how clients handle this case.

## 9. Configuring a Fallback Without Leaking Internal Errors

`SimpleSoapExceptionResolver` is a simple resolver that generates a server-side Fault and defaults to using the **exception message** as the Fault reason. This is handy while learning or debugging, but can leak `SQLException`s, hostnames, SQL statements, tokens, or internal file paths.

### 9.1. Fallback with a Fixed Safe Reason

A fallback resolver can use `SoapFaultDefinition`:

```java
package com.example.orders.soap.fault;

import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class FallbackFaultConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver safeFallbackResolver() {
        SoapFaultDefinition fallback = new SoapFaultDefinition();
        fallback.setFaultCode(SoapFaultDefinition.SERVER);
        fallback.setFaultStringOrReason("Internal service error");
        fallback.setLocale(Locale.ENGLISH);

        SoapFaultMappingExceptionResolver resolver =
                new SoapFaultMappingExceptionResolver();
        resolver.setDefaultFault(fallback);
        resolver.setOrder(100);
        return resolver;
    }
}
```

Here:

- `domainFaultResolver` has order `0`, tried **before** fallback `100`.
- `safeFallbackResolver` handles any remaining unresolved exception with a fixed reason.
- If you also register an annotation-based resolver, give it an explicit order so it runs before the fallback.
- Log real exceptions on a protected server channel rather than copying exception messages into public responses.

**Do not treat `fallback` as a catch-all for transport errors.** It only runs when an exception reaches `MessageDispatcher`'s resolver chain.

### 9.2. Risk of Placing `defaultFault` Too Early

If you attach `setDefaultFault(...)` to the very first resolver with `HIGHEST_PRECEDENCE`, it can swallow **every exception**, preventing `@SoapFault` resolvers, custom typed detail writers, or specialized resolvers from ever executing.

Preferred ordering:

```text
1. Specialized resolver for typed business faults.
2. @SoapFault-based resolver, if used.
3. Mapping resolver for other contracted errors.
4. Safe fallback for everything else.
```

Actual ordering depends on `Ordered`/`setOrder(...)` and bean registration. Spring-WS 4.1.x also provides `CompositeEndpointExceptionResolver`; whenever changing configuration, verify which beans the dispatcher picks up and in what order.

## 10. Alternative Approach: `@SoapFault` on Exceptions

If a project allows exception classes inside the **SOAP adapter module** to carry Fault metadata, you can use the annotation:

```java
package com.example.orders.soap.fault;

import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid order request",
    locale = "en")
public final class InvalidOrderSoapException
        extends RuntimeException {

    public InvalidOrderSoapException() {
        super("Invalid order request");
    }
}
```

For this annotation to take effect, `SoapFaultAnnotationExceptionResolver` must be present in the `ApplicationContext` per your Spring-WS configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.server.endpoint.SoapFaultAnnotationExceptionResolver;

@Bean
SoapFaultAnnotationExceptionResolver annotationFaultResolver() {
    SoapFaultAnnotationExceptionResolver resolver =
            new SoapFaultAnnotationExceptionResolver();
    resolver.setOrder(10); // After specialized resolver order 0, before fallback 100.
    return resolver;
}
```

### 10.1. When to Use Annotations?

- Small applications where exceptions live specifically in the SOAP adapter with simple Fault codes/reasons.
- No complex typed Fault detail is needed.
- The same exception does not need to be shared across multiple protocols.

### 10.2. When to Avoid?

- Domain exceptions shared across SOAP, REST, batch, and queues: `@SoapFault` couples the domain to Spring-WS.
- Fault reasons need caller-driven localization or complex contract rules.
- WSDL requires typed details; code/reason annotations **do not generate** `detail`.
- Mappings need changing at deploy time without modifying exception classes.

**Never attach both annotations and external mappings to the same exception and leave precedence to chance.** Pick one clear owner per fault type.

## 11. Creating Typed Fault Details with `customizeFault(...)`

When the WSDL declares `OrderNotFoundFault`, setting `CLIENT,Order not available,en` only fulfills **the outer SOAP Fault**, not the typed detail.

`AbstractSoapFaultDefinitionExceptionResolver` provides the hook:

```java
protected void customizeFault(
        Object endpoint, Exception ex, SoapFault fault);
```

`SoapFaultMappingExceptionResolver` inherits this hook. We can subclass it for business Faults.

### 11.1. Resolver Writing XSD-Compliant Detail

**`OrderFaultResolver.java`**:

```java
package com.example.orders.soap.fault;

import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;

import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapFaultDetail;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;
import org.springframework.xml.transform.StringSource;

import com.example.orders.domain.OrderNotFoundException;

public final class OrderFaultResolver
        extends SoapFaultMappingExceptionResolver {

    @Override
    protected void customizeFault(
            Object endpoint,
            Exception ex,
            SoapFault fault) {

        if (!(ex instanceof OrderNotFoundException)) {
            return;
        }

        // Fixed XML; NEVER concatenate data directly from exceptions.
        String xml = """
            <ord:OrderNotFoundFault
                xmlns:ord="urn:example:orders:v1">
                <ord:code>ORDER_NOT_FOUND</ord:code>
                <ord:message>Order not available</ord:message>
            </ord:OrderNotFoundFault>
            """;

        SoapFaultDetail detail = fault.addFaultDetail();

        try {
            TransformerFactory.newInstance()
                    .newTransformer()
                    .transform(
                            new StringSource(xml),
                            detail.getResult());
        } catch (TransformerException transformationError) {
            throw new IllegalStateException(
                    "Unable to create SOAP fault detail",
                    transformationError);
        }
    }
}
```

This example writes **fixed** detail for `OrderNotFoundException`. For dynamic fields, use **JAXB marshalling from XJC-generated fault classes** into `detail.getResult()`, or construct XML via APIs with safe escaping. Never concatenate user/exception strings into XML tags manually.

An `OrderFaultResolver` bean is configured with `setExceptionMappings(...)` just like section 8, swapping only the instantiated resolver class and keeping order `0`. Do not register two domain resolvers for **the exact same exception** unintentionally; **replace** section 8's mapping bean with the detail-writing resolver.

### 11.2. Why Not Just Call `fault.addFaultDetail()`?

That method only creates the empty `detail` container. To satisfy the WSDL:

1. Create the `{urn:example:orders:v1}OrderNotFoundFault` element.
2. Include `code` and `message` with the right namespace, element order, and XSD types per `xs:sequence`.
3. Ensure no sensitive data leaks into the Fault detail.
4. Verify the response via XPath/schema and WSDL-generated clients.
5. Ensure SOAP version and WSDL binding compatibility.

A Fault with an empty `<detail/>` **is not equivalent** to a valid typed fault.

### 11.3. Exceptions Thrown While Creating a Fault

If `Transformer` or the JAXB marshaller fails, you are already inside **the error path of another error**. Avoid an infinite "resolver throws → try building another Fault" loop:

- Keep detail creation simple, deterministic, and thoroughly tested.
- Configure a sensible fallback, without assuming it catches every failure inside an earlier resolver.
- Measure/log internal failures safely.
- Avoid feeding untrusted data into parsers, `TransformerFactory`, or remote XML schemas.
- Harden XML parsers against XXE/external entities when handling untrusted documents; the example above uses **fixed application-defined XML**, not user-supplied XML.

## 12. Distinguishing `SoapFaultMappingExceptionResolver` and `SimpleSoapExceptionResolver` When Customizing Detail

Both can create SOAP Faults, yet their **override hook signatures differ**:

| Base class | Appropriate hook | Notes |
| --- | --- | --- |
| `AbstractSoapFaultDefinitionExceptionResolver` / `SoapFaultMappingExceptionResolver` | `customizeFault(Object endpoint, Exception ex, SoapFault fault)` | `MessageContext` is not passed to this hook. |
| `SimpleSoapExceptionResolver` | `customizeFault(MessageContext context, Object endpoint, Exception ex, SoapFault fault)` | Receives `MessageContext`; default reason uses exception message. |

A common coding error is copying `SimpleSoapExceptionResolver`'s hook signature into a `SoapFaultMappingExceptionResolver` subclass with `@Override`: the code **fails to compile** due to the signature mismatch.

If you need `MessageContext` when writing custom fault detail, pick the matching base class/hook or build a dedicated `EndpointExceptionResolver`. Avoid grabbing `MessageContext` from uncontrolled static holders or thread-locals.

## 13. Distinguishing HTTP Status, SOAP Fault, and Business Response

SOAP/HTTP has **two response layers**:

1. **HTTP:** status code, headers, and transport body.
2. **SOAP:** Envelope, Body, Fault, or response payload.

A request can receive HTTP 500 with a SOAP 1.1 Fault; an mTLS handshake failure may leave zero SOAP Envelope on the client. A gateway rejecting oversized requests may return HTTP 413 per configuration.

### 13.1. Do Not "Fix" Every Error with HTTP 200

Anti-pattern:

```java
try {
    return getOrderResponse(request);
} catch (Exception ex) {
    httpResponse.setStatus(200);
    return new GetOrderResponse(); // Empty, violates contract and hides errors!
}
```

In contract-first SOAP, if the WSDL promises a SOAP Fault, returning an empty `GetOrderResponse` is not equivalent. Clients may misinterpret it as success or hit JAXB unmarshalling errors.

### 13.2. Do Not Hardcode HTTP Status Alone to Detect Faults

A SOAP client should inspect **the SOAP message and SOAP Fault** via the proper stack, rather than relying solely on `status==500` or `status==200`. Exact HTTP behavior depends on SOAP version, binding, message sender, and gateway.

For errors **before** SOAP parsing (TLS, HTTP body size, proxy), clients must also handle **transport exceptions** separately.

### 13.3. How Does `SOAPAction` Affect Things?

SOAP 1.1's `SOAPAction` lives in the HTTP binding and may help route to an operation, yet it **does not prove identity** and does not decide business Faults on its own. If `SOAPAction` conflicts with the payload QName, enforce routing/conformance rules; domain `OrderNotFoundException` is not the place to handle protocol conflicts.

## 14. Boundaries with Interceptors and `EndpointAdapter`

### 14.1. Validation Interceptor

`PayloadValidatingInterceptor` can reject XSD-invalid XML **before the endpoint is called**. In our example, `ORD-42` does not match `ORD-[0-9]{6}`.

If you test `OrderNotFoundException` by sending `ORD-42` with validation active, you will get a **schema validation Fault** instead of the business Fault. To test the domain resolver, send an order ID that is **XSD-valid yet nonexistent**, such as `ORD-999999`.

### 14.2. Security Interceptor

`Wss4jSecurityInterceptor` can verify WS-Security tokens, timestamps, signatures, and certificates per policy. Security errors can be converted into Faults/rejections directly by the security stack.

**Do not** map all WS-Security failures to `OrderNotFoundException`, as that masks security root causes and hinders attack detection. Keep authentication, authorization, schema, and domain errors cleanly separated.

### 14.3. `EndpointAdapter`/JAXB

`DefaultMethodEndpointAdapter` and argument/return-value handlers work with JAXB/XML. If the JAXB runtime is missing, classes lack root mappings, or method parameter types are unsupported, errors can arise **before business code runs**.

Do not mask JAXB bugs by mapping every exception to `Client,Invalid order`. Inspect `@RequestPayload`, `@ResponsePayload`, `ObjectFactory`, namespaces, and Jakarta dependencies first.

### 14.4. `EndpointInterceptor.handleFault`

`handleFault` is a callback for **observing/processing an already-created SOAP Fault** in the applicable chain. It is not synonymous with `resolveException`:

- Resolvers turn exceptions into responses/Faults.
- Interceptor `handleFault` can record metrics, attach safe correlation metadata, or apply cross-cutting processing.
- If an error occurs before an endpoint chain exists, the callback may not execute.
- If an interceptor creates a Fault and short-circuits early, it may skip exception resolvers unlike business exceptions.

## 15. Security and Information-Disclosure Policy in SOAP Faults

An enterprise system must decide **how much clients are allowed to learn** on failure.

### 15.1. Safe to Disclose

- **Stable, agreed** Fault codes/reasons.
- Business error codes such as `ORDER_NOT_FOUND` if the contract permits.
- Server-generated Correlation ID, if needed so partners can report incidents.
- Only the data genuinely required for clients to decide on retries, fix requests, or contact support.

### 15.2. Never Disclose

- Stack traces, internal class names, packages, or file paths.
- SQL queries, table names, database hostnames, or internal service URLs.
- WS-Security UsernameTokens, password digests, nonces, access tokens, private keys, or keystore passwords.
- Unnecessary certificate details or detailed truststore rejection reasons.
- Whether an order belonging to another tenant exists.
- Sensitive data from XML payloads, SOAP Headers, or attachments.

### 15.3. Authentication Is Not Authorization

A client may sign a SOAP message validly yet send a `tenantId`/`orderId` outside its permissions. Application services must verify **authenticated principal + operation + tenant + resource** before returning data.

When a caller lacks permission, Faults should be designed to **disclose neither data nor resource existence**. A client-facing "not found" response may intentionally mask unauthorized resources per policy to prevent enumeration, while the server logs the true error category on a protected channel.

### 15.4. Fault Details May Also Need Signing

If the WS-Security contract mandates **response signatures**, Faults (including `detail`) may need protection under the security profile. Do not let an arbitrary interceptor mutate signed parts after signing.

For XML security, ensure parsers are hardened against XXE/entity expansion and that signature verification covers the exact SOAP Body/Header elements consumed by the application. Fault resolvers **do not replace** these checks.

## 16. Logging, Metrics, and Correlation on the Fault Path

Errors must not vanish silently just because a resolver handled them successfully.

### 16.1. Controlled Internal Logging

An operational log pattern:

```text
requestId      = 83c9...
operation      = GetOrder
outcome        = SOAP_FAULT
publicCode     = ORDER_NOT_FOUND
exceptionType  = OrderNotFoundException
durationMs     = 27
```

There is no need to log entire SOAP Envelopes. If server logs record exception stack traces, enforce retention, masking, access control, and appropriate sampling policies.

### 16.2. Metric Classification

| Metric | Appropriate source | Mis-measurement risk |
| --- | --- | --- |
| Business SOAP Fault | Resolver + `handleFault` when applicable | Counting only unhandled exceptions misses Faults handled by resolvers. |
| XSD-invalid request | Validation interceptor | Endpoint/service may never have been called. |
| WS-Security invalid | Security interceptor/stack | May be blocked before business resolvers run. |
| HTTP 413, TLS failure, gateway timeout | Gateway/transport | Endpoint `handleFault` cannot observe these. |
| System exception | Server logging/metrics | Never expose raw exception messages to clients. |
| Operation latency | Dispatcher/interceptor/HTTP metrics | Completion callback does not prove the client received the response. |

### 16.3. Correlation ID

If returning `X-Request-ID` in HTTP headers or SOAP Headers, distinguish **server-generated IDs** from client-provided correlation IDs. Never use client-supplied IDs as authentication or replay protection.

For Faults after endpoint processing, interceptors can inspect `MessageContext` to attach traces. For failures before the dispatcher, generate IDs earlier at the gateway/Servlet filter to observe that path as well.

## 17. Unit Testing: Business Exceptions Independent of SOAP

First test the application service without needing a server or SOAP Envelope.

Mockito/JUnit example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderLookupServiceTest {

    @Mock
    OrderRepository repository;

    @Test
    void throwsWhenOrderNotFound() {
        when(repository.findStatus("ORD-999999"))
                .thenReturn(Optional.empty());

        DefaultOrderLookupService service =
                new DefaultOrderLookupService(repository);

        assertThrows(
                OrderNotFoundException.class,
                () -> service.getStatus("ORD-999999"));
    }
}
```

This test assumes the application/domain classes from section 7 exist and are imported appropriately. It verifies business behavior, **not SOAP Fault codes/reasons/details**.

### 17.1. Direct Endpoint Unit Test

You can instantiate `OrderEndpoint` via constructor injection:

```java
OrderLookupService fakeService = orderId -> {
    throw new OrderNotFoundException();
};

OrderEndpoint endpoint = new OrderEndpoint(fakeService);
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-999999");

assertThrows(
        OrderNotFoundException.class,
        () -> endpoint.getOrder(request));
```

This confirms the endpoint **does not swallow exceptions**. Without `MessageDispatcher`, `EndpointExceptionResolver` has not run yet. To test SOAP Faults, move to Spring-WS integration tests.

## 18. Testing Faults with `MockWebServiceClient`

`MockWebServiceClient` feeds payloads into `MessageDispatcher` inside the Spring `ApplicationContext`, verifying configured mappings, adapters/JAXB, resolvers, and SOAP responses without opening a real HTTP socket.

### 18.1. Test Configuration

Example using Spring Test, JUnit 5, and Spring-WS Test:

```java
package com.example.orders.soap;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;
import static org.springframework.ws.test.server.ResponseMatchers.xpath;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import com.example.orders.application.OrderLookupService;
import com.example.orders.domain.OrderNotFoundException;

@SpringJUnitConfig(classes = OrderSoapFaultTest.Config.class)
class OrderSoapFaultTest {

    @Autowired
    ApplicationContext context;

    @Configuration
    @EnableWs
    @Import({OrderEndpoint.class, OrderFaultConfiguration.class})
    static class Config {

        @Bean
        OrderLookupService orderLookupService() {
            return id -> {
                throw new OrderNotFoundException();
            };
        }
    }

    @Test
    void createsTypedFaultForMissingOrder() {
        String payload = """
            <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-999999</ord:orderId>
            </ord:GetOrderRequest>
            """;

        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        client.sendRequest(
                withPayload(new StringSource(payload)))
              .andExpect(clientOrSenderFault("Order not available"))
              .andExpect(
                xpath(
                  "//*[local-name()='OrderNotFoundFault'" +
                  " and namespace-uri()='urn:example:orders:v1']" +
                  "/*[local-name()='code']/text()"
                ).evaluatesTo("ORDER_NOT_FOUND"));
    }
}
```

Here `OrderFaultConfiguration` is a **hypothetical** configuration bean creating `OrderFaultResolver` from section 11 with a mapping for `OrderNotFoundException` and appropriate order. It **replaces** `DomainFaultConfiguration` if both handle this exception; do not import both and rely on accidental ordering.

The example uses `local-name()/namespace-uri()` in XPath to avoid depending on a specific XML prefix, though production tests should verify namespaces **on child elements as well** per the XSD or use explicit namespace mappings. You can use `ResponseMatchers.xpath(String, Map<String,String>)` with `evaluatesTo(...)`.

### 18.2. Bean Configuration for the Typed Fault Test

To turn `OrderFaultConfiguration` in the test into real configuration, use:

```java
@Configuration
public class OrderFaultConfiguration {

    @Bean
    public OrderFaultResolver orderFaultResolver() {
        Properties mappings = new Properties();
        mappings.setProperty(
                OrderNotFoundException.class.getName(),
                "CLIENT,Order not available,en");

        OrderFaultResolver resolver = new OrderFaultResolver();
        resolver.setExceptionMappings(mappings);
        resolver.setOrder(0);
        return resolver;
    }
}
```

Imports for `Properties`, `Bean`, `Configuration`, `OrderNotFoundException`, and `OrderFaultResolver` follow the packages shown earlier. This bean **replaces** section 8's domain mapping when typed detail is required.

### 18.3. Negative Test Cases

Include at least these cases:

- Valid `ORD-000042` request where service returns status → **no SOAP Fault**.
- XSD-valid `ORD-999999` request not found by service → **typed `OrderNotFoundFault`**.
- XSD-invalid `ORD-42` request with schema validator enabled → **validation failure**, business service not called.
- Service throws unexpected system exception → **fallback Fault** with safe reason, no stack trace.
- Invalid WS-Security signature/timestamp → **security rejection** before business logic if policy requires.
- Payload QName does not match `@PayloadRoot` → verify mapping failure; do not assume domain resolver runs.
- Dedicated SOAP 1.2 tests → `Sender/Receiver`, `Code/Reason` match binding.
- With WSDL typed fault → client generated from WSDL decodes the Fault detail.

### 18.4. Mock Dispatcher Is Not an HTTP/TLS Test

`MockWebServiceClient` tests the Spring-WS pipeline inside the context, but cannot verify:

- TLS/mTLS handshakes and certificate trust.
- Servlet mappings, reverse proxies, actual Content-Type/SOAPAction, and binding HTTP status codes.
- Message size limits, timeouts, and network connectivity.
- WS-Security policies enforced at a gateway if interceptors are absent from the test context.
- Interoperability with partner SOAP clients (JAX-WS, .NET/WCF, or other stacks).

Therefore add **HTTPS integration tests** and tests with real WSDL-generated clients whenever enterprise interoperability is required.

## 19. Resolver Order, Transactions, and Post-Commit Errors

A SOAP Fault response can be produced after the application service has already persisted data changes. **A Fault does not automatically roll back transactions.**

### 19.1. Common Pitfall

```text
SubmitOrder() starts
  → saves order to DB, commits
  → calls downstream SOAP, times out
  → EndpointExceptionResolver emits Server Fault
  → client does not know the order was created
  → client retries, potentially creating a second order
```

This is a **consistency and idempotency** problem that cannot be solved by `SoapFaultMappingExceptionResolver` alone.

### 19.2. Safer Design

- Define transaction boundaries cleanly at the application service.
- Enforce idempotency keys for write operations, bound to authenticated principal/tenant and request scope.
- Review partner retry semantics and timeouts.
- For external side effects, consider outbox/saga patterns or state reconciliation.
- Design Fault codes/details stable enough for clients to distinguish "retryable", "do not retry", and "unknown state", **never letting exception messages drive decisions**.
- Never treat HTTP 500 or a `Server Fault` as proof that the transaction rolled back.

**Important:** A request may complete in the DB while the response is lost on the network. Resolvers only handle exceptions traveling through the pipeline; they do not provide exactly-once delivery.

## 20. Versioning and Compatibility of SOAP Faults

A small change in a Fault schema can break clients even when an operation's normal request/response remain unchanged.

### 20.1. High-Impact Changes

| Change | Risk |
| --- | --- |
| Changing namespace of `OrderNotFoundFault` | Clients generated from older WSDLs fail to recognize typed detail. |
| Reordering `code` and `message` in `xs:sequence` | Client XSD validation may reject the Fault. |
| Removing a required Fault field | Clients may fail to unmarshal. |
| Changing `code` enum values or retry semantics | Client logic may behave erroneously. |
| Switching SOAP 1.1 to SOAP 1.2 | Envelope namespace, Fault structure, and binding all change. |
| Renaming only the Java exception package | May affect internal Java code, though XML contract need not change. |
| Turning a Fault into a normal `"status=ERROR"` response | Breaks client control flow and WSDL semantics. |
| Enabling mandatory WS-Security on Fault responses | Older clients may fail to verify/decrypt if profiles differ. |

### 20.2. Compatibility Plan

1. Version XSD/WSDL together with Fault elements.
2. Maintain **golden SOAP Fault XML** fixtures for old and new versions.
3. Verify QNames, ordering, types, and namespaces via XSD validation.
4. Generate clients from the WSDL to verify typed fault handling.
5. Test new server → old client and new client → old server during parallel support.
6. For breaking changes, consider a new namespace/endpoint/WSDL version or a dual-support window.
7. Document clearly which errors are **contracted Faults** vs. out-of-band transport failures.

**Never treat "same Java exception name" as proof of contract compatibility.** The SOAP contract lives on the wire in XML/WSDL.

## 21. Troubleshooting Common Issues

| Symptom | Possible cause | Where to check |
| --- | --- | --- |
| Domain exception returns HTTP error with no Fault | Resolver unregistered, unmatched, or exception bypassed chain. | Inspect `ApplicationContext`, ordering, and dispatcher logs. |
| Fault is always `Server/Internal error` | Fallback catches everything before domain resolver. | Check `setOrder`, `setDefaultFault`, and mapping scope. |
| `@SoapFault` annotation has no effect | Missing `SoapFaultAnnotationExceptionResolver` or shadowed by earlier resolver. | Register bean/precedence; test specifically. |
| Fault has code/reason but lacks `detail` | Basic resolvers do not auto-generate typed detail. | Use `customizeFault`, XSD/WSDL, XPath tests. |
| Fault detail duplicates root element | Marshaller wrote XML to wrong Result/container. | Inspect `detail.getResult()` and actual wire XML. |
| Generated client fails to recognize Fault detail | QName/namespace/WSDL fault part mismatch. | Compare global XSD element, WSDL binding/fault, and response. |
| Invalid request bypasses domain resolver | XSD validator rejected it early. | Test validation layer and use-case layer separately. |
| Signature error bypasses domain resolver | WS-Security interceptor handles it independently. | Inspect WSS4J/security config and negative tests. |
| Malformed XML yields no SOAP Fault | Parser/message factory failed before endpoint. | Separate transport/parse errors from endpoint invocation. |
| SOAP 1.2 client cannot find `faultstring` | Client still parses SOAP 1.1 tags. | Check binding/namespace/`Code`/`Reason`. |
| Fault reason leaks SQL or tokens | Default exception message sent to client. | Use fixed reasons, safe fallback, inspect logs/responses. |
| Fault emitted yet order still saved | Transaction committed before exception. | Transaction boundaries, retry/idempotency/outbox. |
| Mutated Fault breaks signature | Interceptor/security signing order wrong. | Inspect signed parts and actual SOAP response. |
| Mockito tests pass yet HTTP client fails to decode Fault | Only Java methods tested, not WSDL/transport. | Add `MockWebServiceClient` and integration conformance tests. |

### 21.1. Systematic Investigation Flow

```text
SOAP client observes error
   ↓
HTTP/TLS/transport error or SOAP Envelope present?
   ↓
If SOAP: are Envelope version and Fault structure valid?
   ↓
Did Spring-WS match EndpointMapping/EndpointAdapter?
   ↓
Did failure occur in interceptor, JAXB, or business service?
   ↓
Did exception enter the EndpointExceptionResolver chain?
   ↓
Which resolver returned true? Which returned false?
   ↓
Do SOAP Fault code, reason, and detail match WSDL/XSD?
   ↓
Did a security interceptor or gateway alter/block the response?
   ↓
Can the partner client decode and handle it accurately?
```

Do not start by wrapping every exception in `RuntimeException` or catching everything in endpoints; locate **the first layer whose contract boundary diverged**.

## 22. Pre-Release Checklist for a SOAP Fault Contract

- [ ] Every major business error clearly specifies normal response vs. SOAP Fault.
- [ ] WSDL/XSD defines typed fault details when clients need strongly typed decoding.
- [ ] SOAP 1.1/1.2 bindings and Fault codes/reasons are tested per version.
- [ ] Domain exceptions remain SOAP-independent when multiple adapters/protocols exist.
- [ ] `EndpointExceptionResolver`s are registered in `ApplicationContext` with explicit ordering.
- [ ] Specialized resolvers are not shadowed by fallbacks; no overly broad `defaultFault` on the first resolver.
- [ ] Public reasons/details are stable and leak no exception messages/raw stack traces/SQL/tokens.
- [ ] Custom `customizeFault` emits accurate XML root QNames, fields, types, and XSD ordering.
- [ ] Detail-writing resolvers do not throw exceptions on normal error data.
- [ ] Invalid requests are handled cleanly by schema validation without masquerading as domain exceptions.
- [ ] WS-Security/TLS failures are classified separately rather than turned into arbitrary domain errors.
- [ ] Resolvers are not relied upon for HTTP 413, TLS handshakes, or pre-dispatcher parsing.
- [ ] Unit tests cover services and endpoints; `MockWebServiceClient` covers Fault code/reason/detail.
- [ ] Integration tests cover HTTPS/gateways/WSDL-generated clients.
- [ ] Negative tests verify no cross-tenant resource existence leaks.
- [ ] Metrics/logging track Faults, pre-mapping failures, and transport errors.
- [ ] Retry/idempotency/transaction policies cover write operations when Faults occur after side effects.
- [ ] When editing WSDL/XSD, backward/forward Fault compatibility is evaluated.
- [ ] Newly added endpoints sit under the proper security/validation interceptor scope.
- [ ] No `@Endpoint` builds raw SOAP XML inside catch blocks.

## 23. Practice Exercises and Answers

### Exercise 1 — Separating Responsibilities

A client sends a `GetOrderRequest` with a valid QName. `OrderLookupService` throws `OrderNotFoundException`. Which component selects the endpoint, which invokes the method, and which can turn the exception into a SOAP Fault?

**Answer:** `EndpointMapping` selects the endpoint, `EndpointAdapter` invokes the method and handles JAXB, and `EndpointExceptionResolver` resolves the exception once it enters the resolver chain. `EndpointMapping` does not generate business Faults itself.

### Exercise 2 — `true`/`false`

Resolver A returns `false` for `OrderNotFoundException`; Resolver B receives the same exception and creates a Fault. Can we say A handled the error?

**Answer:** No. `false` means A did not handle it, allowing the dispatcher to try the next resolver; B returns `true` after resolving the error. The boolean does not signify "business success".

### Exercise 3 — Missing Schema Validation

`orderId=ORD-42` violates the XSD pattern, yet JAXB still binds a Java `String`. Why?

**Answer:** JAXB unmarshalling does not automatically enforce every XSD facet unless validation is configured. Enable `PayloadValidatingInterceptor` or policy-aligned schema validation; invalid input can then be stopped before the endpoint without throwing `OrderNotFoundException`.

### Exercise 4 — Resolver Precedence

A fallback bean sets `setDefaultFault(SERVER)` with order `-100`. A domain resolver has order `0` but never sees any exception. Why?

**Answer:** The fallback runs first and consumes every exception via `defaultFault`. Always place specialized resolvers ahead of fallbacks and test precedence.

### Exercise 5 — Typed Detail

The WSDL declares `OrderNotFoundFault`, yet the response contains only `faultcode` and `faultstring`. Does that satisfy the contract?

**Answer:** No, if the WSDL/clients require typed fault detail. The resolver must write `<ord:OrderNotFoundFault>` per XSD and be verified for QName and child elements. `@SoapFault` does not generate this detail section on its own.

### Exercise 6 — SOAP 1.2

A SOAP 1.2 client runs an XPath search for `faultcode`/`faultstring` and finds nothing. Why?

**Answer:** SOAP 1.2 uses `env:Fault/env:Code/env:Value` and `env:Reason/env:Text`. Use the matching SOAP version, message factory, and client binding.

### Exercise 7 — TLS Failure

An mTLS handshake fails before any SOAP message is constructed. Can `EndpointExceptionResolver` reliably produce a SOAP Fault?

**Answer:** No. The failure sits at the TLS/transport boundary prior to `MessageContext`; the client may only observe a network/handshake failure. Test and handle this at the transport layer.

### Exercise 8 — Security Fault

WSS4J rejects an invalid signature; the application service never ran. Should we map this to `ORDER_NOT_FOUND` for simplicity?

**Answer:** No. Keep security/authorization boundaries separate from domain errors, leak no verification details, and confirm business logic produced zero side effects.

### Exercise 9 — Information Leakage

`SimpleSoapExceptionResolver` returns `faultstring="SQLException: connection to db-prod.internal failed"`. What is the risk and how do you fix it?

**Answer:** The Fault leaks internal infrastructure; switch to a fixed safe fallback reason and log detailed exceptions server-side under access control.

### Exercise 10 — Transactions

A client receives a `Server Fault` after the service already committed an order, then retries and creates a duplicate record. Does a Fault guarantee rollback?

**Answer:** No. Resolvers do not control committed transactions or network delivery. Use idempotency keys, clean transaction boundaries, outbox/saga patterns, or status lookups before retrying.

### Exercise 11 — Custom Hook

A subclass of `SoapFaultMappingExceptionResolver` writes `customizeFault(MessageContext, Object, Exception, SoapFault)` with `@Override`. Why does it fail to compile?

**Answer:** That signature belongs to `SimpleSoapExceptionResolver`'s hook; `SoapFaultMappingExceptionResolver` inherits `customizeFault(Object, Exception, SoapFault)` without `MessageContext`.

### Exercise 12 — Testing the Right Boundary

A unit test calls `new OrderEndpoint(fakeService).getOrder(request)` directly and observes `OrderNotFoundException`. Can we conclude the WSDL Fault is right?

**Answer:** No. Direct method calls bypass dispatcher, resolvers, and serialization. Use `MockWebServiceClient` to verify SOAP Fault code/reason/detail plus real HTTP/TLS client conformance.

## 24. Official References

APIs and concepts in this lesson align with Spring Web Services **4.1.4**. When working on another version (such as 5.x), check the Java/Jakarta baseline, packages, behavior, and migration notes before applying code.

1. [Spring-WS 4.1.4 Reference — Handling Exceptions](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#server-endpoint-exception-resolver) — exception handling lifecycle, mappings, annotations, and SOAP Faults.
2. [EndpointExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointExceptionResolver.html) — `resolveException` and boolean semantics.
3. [AbstractEndpointExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/AbstractEndpointExceptionResolver.html) — `setOrder`, `setMappedEndpoints`, resolver template.
4. [SoapFaultMappingExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/SoapFaultMappingExceptionResolver.html) — exception class name mapping.
5. [AbstractSoapFaultDefinitionExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/AbstractSoapFaultDefinitionExceptionResolver.html) — `setDefaultFault`, `customizeFault`.
6. [SoapFaultDefinition and SoapFaultDefinitionEditor](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/SoapFaultDefinitionEditor.html) — `faultCode,faultString,locale` format and standard codes.
7. [SoapFaultAnnotationExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/SoapFaultAnnotationExceptionResolver.html) — `@SoapFault`.
8. [SoapFault API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/SoapFault.html) and [SoapFaultDetail API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/SoapFaultDetail.html) — Fault code/reason/detail, `getResult()`.
9. [ResponseMatchers API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/ResponseMatchers.html) — `clientOrSenderFault`, `serverOrReceiverFault`, XPath/Envelope expectations.
10. [W3C SOAP 1.2 Part 1 — Messaging Framework](https://www.w3.org/TR/soap12-part1/) — Fault structure, Sender/Receiver, and Header processing.
11. [W3C WSDL 1.1](https://www.w3.org/TR/wsdl11/) — `message`, `portType`, `binding`, `fault`, and `service`.
12. [Spring-WS — Security](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#security) — WS-Security, certificates, tokens, timestamps, and security stack exception handling.

**Note on runnable examples:** Application/JAXB/Spring context snippets illustrate responsibility separation. This lesson does not scaffold a complete Spring Boot project or run Maven/JUnit in the workspace; you will need XSD-generated classes, matching imports/dependencies, and WSDL/Servlet/test configuration before deploying.

## Summary

**`EndpointExceptionResolver` is the boundary that converts exceptions along the endpoint execution path into SOAP responses/Faults once they reach the resolver chain.** `resolveException(...)` returns `true` when handled and `false` to yield to subsequent resolvers. Implementations such as `SoapFaultMappingExceptionResolver`, `SoapFaultAnnotationExceptionResolver`, and `SimpleSoapExceptionResolver` configure codes/reasons; **XSD/WSDL-compliant typed fault details must be written and tested explicitly**.

Never confuse this boundary with TLS, gateway, XML parser, XSD validation, WS-Security, or HTTP delivery failures. A resilient contract-first SOAP service needs **protocol-independent business exceptions**, **explicit resolver precedence**, **non-leaking safe Faults**, **SOAP 1.1/1.2 and typed detail testing**, and **transaction/idempotency design** so Faults never mask side effects. Then clients can reliably tell contract errors, business errors, and transport failures apart, while the server maintains secure enterprise interoperability.
