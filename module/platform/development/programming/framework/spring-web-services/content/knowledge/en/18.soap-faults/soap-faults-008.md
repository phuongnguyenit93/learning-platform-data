# `@SoapFault` and `SoapFaultAnnotationExceptionResolver`

In Spring Web Services (Spring-WS), a SOAP endpoint can work properly for valid requests yet still fail interoperability with partners when errors occur. The reason is that **Java exceptions**, **on-the-wire SOAP Faults**, and **WSDL-published faults** are three distinct concepts. For example, `OrderNotFoundException` is an exception thrown in Java; partners only see a `soap:Fault` containing a fault code, a fault reason, and optionally an XSD-compliant XML `detail`.

This lesson belongs to the **SOAP Fault** chapter of the **SPRING_WEB_SERVICES** module and focuses on two components:

- **`@SoapFault`**: an annotation placed on a Java exception class providing metadata to construct a SOAP Fault.
- **`SoapFaultAnnotationExceptionResolver`**: a Spring-WS `EndpointExceptionResolver` that reads `@SoapFault` metadata when an endpoint exception needs to be mapped into a SOAP Fault.

These two mechanisms are particularly handy in **contract-first** SOAP development, where XSD/WSDL defines elements, error structures, and integration interfaces before writing Java endpoints. However, annotations **do not handle everything automatically**: they do not generate `wsdl:fault`, do not automatically guarantee XSD-compliant XML `detail`, do not catch TLS/parser/interceptor failures, and do not replace XML security, WS-Security, or data disclosure policies.

This lesson builds an order-status lookup example covering SOAP 1.1/1.2, resolver ordering, custom Fault details, errors from multiple layers, and a test suite verifying clients receive contract-compliant results.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Java exceptions from SOAP Faults and faults declared in WSDL 1.1.
2. Explain the SOAP Fault components in SOAP 1.1 and SOAP 1.2, especially fault code, reason, and detail.
3. Use `@SoapFault` to map a business exception into a SOAP fault with a stable code and message.
4. Explain the role, scope, and ordering of `SoapFaultAnnotationExceptionResolver` in the Spring-WS resolver chain.
5. Recognize the limits of `@SoapFault`: static reasons, custom XML details, pre-endpoint errors, and error code compatibility.
6. Design WSDL/XSD declarations for structured faults and handle JAXB/QNames accurately.
7. Separate client/sender, server/receiver, schema validation, SOAP protocol, WS-Security, and transport failures.
8. Test SOAP Faults directly with `MockWebServiceClient`, over real HTTP, and from a SOAP client.
9. Establish an error-messaging policy that leaks no stack traces, internal info, or sensitive data.

## 2. Big Picture: Exception → Resolver → SOAP Fault

Once Spring-WS receives a protocol-valid SOAP request and resolves a matching endpoint, business execution may throw an exception.

```mermaid
flowchart TD
    A["SOAP client"] --> B["MessageDispatcherServlet / transport"]
    B --> C["MessageDispatcher and endpoint mapping"]
    C --> D["Interceptors / endpoint adapter / JAXB"]
    D --> E["@Endpoint -> business service"]
    E -- "success" --> F["SOAP Body response"]
    E -- "exception" --> G["EndpointExceptionResolver chain"]
    G --> H{"@SoapFault recognized?"}
    H -- "Yes, matching resolver" --> I["SOAP Fault code + reason"]
    H -- "No" --> J["Another resolver or unresolved error"]
    I --> K["Optional Fault detail per contract"]
    K --> L["SOAP response over HTTP"]
    F --> L
    J --> L
```

This is a **functional** diagram, not a guarantee that every error invokes the exact same callbacks. For malformed Envelopes, non-well-formed XML, TLS handshake failures, unmapped endpoints, or HTTP security rejections, execution may halt **before** `SoapFaultAnnotationExceptionResolver` ever sees anything.

Keep these layers distinct:

| Layer | Function | Example |
|---|---|---|
| **Java exception** | Represents an error in server code | `OrderNotFoundException` |
| **Exception resolver** | Decides how to convert exceptions into SOAP Faults | `SoapFaultAnnotationExceptionResolver` |
| **SOAP Fault** | On-the-wire SOAP error message | `soap:Client`, `faultstring`, `detail` |
| **XSD fault element** | Business XML type inside `detail` | `ord:OrderNotFoundFault` |
| **WSDL fault declaration** | Publishes an operation's fault | `wsdl:fault name="OrderNotFound"` |
| **HTTP status** | HTTP transport outcome | Often an HTTP error status for SOAP Faults, depending on binding |
| **SOAP client exception** | How a Java client represents a received Fault | `SoapFaultClientException` |

**Crucial rule:** Publishing a fault in WSDL does not make Spring auto-emit the right Fault detail; conversely, Spring can produce a SOAP Fault for an exception WSDL never declared explicitly. A contract-first system must verify **both actual wire messages and the contract**.

## 3. SOAP 1.1 Fault Structure

SOAP 1.1 Envelope namespace:

```text
http://schemas.xmlsoap.org/soap/envelope/
```

Example of a request referencing a nonexistent order:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Requested order was not found</faultstring>
            <detail>
                <ord:OrderNotFoundFault>
                    <ord:code>ORDER_NOT_FOUND</ord:code>
                    <ord:orderId>ORD-404</ord:orderId>
                </ord:OrderNotFoundFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Main components:

| Component | Meaning | What to check |
|---|---|---|
| `soap:Fault` | SOAP Fault element inside Body | Belongs to SOAP 1.1 namespace |
| `faultcode` | QName indicating error category | E.g., `soap:Client` or `soap:Server` |
| `faultstring` | Description for humans/apps | Never return stack traces, SQL, or tokens |
| `faultactor` | Faulting node if supplied per SOAP 1.1 | Not a business field |
| `detail` | XML details for Body-related errors when appropriate | Must match XSD/WSDL if published in contract |
| `ord:OrderNotFoundFault` | Business error element inside `detail` | QName from XSD; not auto-generated by annotation |

**Do not confuse** the protocol `soap:Fault` element with the business element `ord:OrderNotFoundFault`. Even though both contain the word "Fault", they carry different namespaces and responsibilities.

### 3.1. SOAP 1.1 Fault Codes

Common standard codes:

- `VersionMismatch`: received SOAP Envelope namespace is unrecognized or unsupported.
- `MustUnderstand`: processing node did not understand a mandatory header directed to it.
- `Client`: sender's message was invalid/unsuitable for processing under SOAP 1.1's error model.
- `Server`: receiver could not process due to server-side issues or errors outside the `Client` category.

Do not classify every `RuntimeException` as `Client` simply because a client sent the request. Database failures, internal timeouts, or bugs should never be blamed on the caller. Conversely, `OrderNotFound` is a business error that may be modeled as a Client/Sender Fault or a normal business response depending on the agreed contract.

### 3.2. Fault Code Is Not Equivalent to Business Error Code

In the example:

```text
SOAP faultcode:          soap:Client
Business fault code:     ORDER_NOT_FOUND
Business detail QName:   {urn:example:orders:v1}OrderNotFoundFault
```

`soap:Client` identifies **the SOAP-level error category**; `ORDER_NOT_FOUND` is **the stable business integration code**. Never force clients to infer business codes from free-form `faultstring` prose.

## 4. SOAP 1.2 Fault Structure

SOAP 1.2 uses Envelope namespace:

```text
http://www.w3.org/2003/05/soap-envelope
```

For an equivalent error, the Fault structure **differs** from SOAP 1.1:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Requested order was not found</env:Text>
            </env:Reason>
            <env:Detail>
                <ord:OrderNotFoundFault>
                    <ord:code>ORDER_NOT_FOUND</ord:code>
                    <ord:orderId>ORD-404</ord:orderId>
                </ord:OrderNotFoundFault>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

Comparison:

| Meaning | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Sender-side error | `Client` | `Sender` |
| Receiver-side error | `Server` | `Receiver` |
| Fault code | `faultcode` | `Code/Value`, optional `Subcode` |
| Explanation | `faultstring` | `Reason/Text` with `xml:lang` |
| Details | `detail` | `Detail` |
| Common HTTP Content-Type | `text/xml` | `application/soap+xml` |

`@SoapFault` does not let you "switch SOAP 1.1 to SOAP 1.2" merely by changing an annotation enum value. SOAP version is determined by the **message factory, binding, and transport**. Emitted Fault structures must match the message version, and clients must support that version.

## 5. XSD Contract for Operations and Structured Faults

Consider an order status lookup service using business namespace `urn:example:orders:v1`. A minimal XSD covering request, response, and fault elements:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:token">
            <xs:minLength value="1"/>
            <xs:maxLength value="64"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderStatusRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderStatusResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="OrderNotFoundFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="xs:string"/>
                <xs:element name="orderId" type="ord:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Important expanded QNames:

```text
Request: {urn:example:orders:v1}GetOrderStatusRequest
Response:{urn:example:orders:v1}GetOrderStatusResponse
Detail:  {urn:example:orders:v1}OrderNotFoundFault
```

Whitespace and the `ord` prefix in XML are purely presentation. When JAXB marshals a Fault detail, the prefix may vary, yet namespace URI, local name, and child structure must match the XSD.

### 5.1. XSD Declares the Detail, Not Yet the SOAP Fault

XSD alone does not declare which operation may emit `OrderNotFoundFault`. WSDL must bind the element into a `wsdl:message` referenced by `wsdl:fault`. If you annotate Java code with `@SoapFault` while skipping WSDL, partners generating clients from WSDL may not recognize the typed fault.

### 5.2. Why Use a Business Code Instead of Exception Messages?

A client can evaluate:

```text
code == ORDER_NOT_FOUND
```

far more reliably than:

```text
faultstring == "Requested order was not found"
```

Reason text can vary by language, security policy, or server version. Partners should rely on published codes/error types and exact `detail` QNames rather than free-form text.

## 6. WSDL 1.1 Declaring Operation Faults

WSDL 1.1 connects requests/responses and business faults to schemas. The snippet below shows the relevant `wsdl:message`, `wsdl:portType`, and `wsdl:binding`:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:tns="urn:example:orders:wsdl:v1"
    targetNamespace="urn:example:orders:wsdl:v1">

    <!-- In a complete WSDL, wsdl:types imports the corresponding XSD. -->

    <wsdl:message name="GetOrderStatusInput">
        <wsdl:part name="parameters"
                   element="ord:GetOrderStatusRequest"/>
    </wsdl:message>

    <wsdl:message name="GetOrderStatusOutput">
        <wsdl:part name="parameters"
                   element="ord:GetOrderStatusResponse"/>
    </wsdl:message>

    <wsdl:message name="OrderNotFoundMessage">
        <wsdl:part name="fault"
                   element="ord:OrderNotFoundFault"/>
    </wsdl:message>

    <wsdl:portType name="OrdersPortType">
        <wsdl:operation name="GetOrderStatus">
            <wsdl:input message="tns:GetOrderStatusInput"/>
            <wsdl:output message="tns:GetOrderStatusOutput"/>
            <wsdl:fault name="OrderNotFound"
                        message="tns:OrderNotFoundMessage"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="OrdersSoapBinding"
                  type="tns:OrdersPortType">
        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>

        <wsdl:operation name="GetOrderStatus">
            <soap:operation
                soapAction="urn:example:orders:GetOrderStatus"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
            <wsdl:fault name="OrderNotFound">
                <soap:fault name="OrderNotFound" use="literal"/>
            </wsdl:fault>
        </wsdl:operation>
    </wsdl:binding>
</wsdl:definitions>
```

This is a **WSDL excerpt**, omitting complete `wsdl:types`, `wsdl:service`, `wsdl:port`, and `soap:address`. Publish complete WSDLs/XSDs with valid imports and real URLs.

Binding table:

| WSDL component | Reference | Meaning |
|---|---|---|
| `wsdl:operation GetOrderStatus` | Input/Output/Fault | Contract of an operation |
| `wsdl:input` | `GetOrderStatusInput` | SOAP Body request |
| `wsdl:output` | `GetOrderStatusOutput` | Normal SOAP Body response |
| `wsdl:fault OrderNotFound` | `OrderNotFoundMessage` | Published fault of the operation |
| `wsdl:part element="ord:OrderNotFoundFault"` | Global XSD element | Business detail payload inside SOAP Fault |
| `soap:fault use="literal"` | SOAP 1.1 binding | How the Fault is bound on the wire |

**Runtime faults not declared in WSDL** can still happen (such as internal server errors). However, never turn random exceptions into Fault details with improvised QNames; public typed faults must be intentionally designed and versioned.

## 7. What Is `@SoapFault`?

`@SoapFault` is a Spring-WS annotation placed on a **Java exception class** to declare metadata used when that exception becomes a SOAP Fault.

Declaration example:

```java
package org.example.orders.fault;

import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Requested order was not found",
    locale = "en"
)
public class OrderNotFoundException extends RuntimeException {

    private final String orderId;

    public OrderNotFoundException(String orderId) {
        super("Order not found");
        this.orderId = orderId;
    }

    public String getOrderId() {
        return orderId;
    }
}
```

Here:

- `@SoapFault` sits on the **exception type**, not on `@Endpoint` methods like `@PayloadRoot`.
- `faultCode` specifies the protocol-level SOAP fault category.
- `faultStringOrReason` provides a stable explanation rather than raw `Exception.getMessage()` from internal systems.
- `locale` sets the reason's language when represented appropriately; wire representation differs by SOAP version.
- `orderId` is retained on the exception for internal/custom logic; **the annotation alone does not serialize `orderId` into Fault detail**.
- Having `getOrderId()` does not mean JAXB knows how to marshal the exception; a Java exception is not an XML data contract.

**Version note:** this example uses Spring-WS annotation APIs from modern stacks. When applying in a project, verify the `FaultCode` package and annotation attributes against the Spring-WS version resolved by Maven/Gradle, never mixing incompatible `javax`/`jakarta` generations.

### 7.1. Why Should Reasons Be Fixed and Safe?

Avoid:

```java
throw new RuntimeException(
    "SQL error for user=" + customerEmail
        + " password=" + secret
);
```

and pushing the raw message into a SOAP Fault. Exception messages may carry emails, SQL, paths, internal hosts, or prohibited data.

`faultStringOrReason` on the annotation suits a **fixed, vetted description** for the error type. If dynamic language-dependent reasons or business codes/IDs are required, build a **custom resolver** or explicit error-mapping layer—never concatenate raw data arbitrarily into fault reasons.

### 7.2. `@SoapFault` Is Not `@ResponseStatus` or `@ExceptionHandler`

| Mechanism | Typical location | Purpose |
|---|---|---|
| `@SoapFault` | Exception class for Spring-WS | Metadata to create a SOAP Fault |
| `SoapFaultAnnotationExceptionResolver` | Spring-WS server infrastructure | Maps annotated exceptions to SOAP Faults |
| `@ExceptionHandler` | Spring MVC controller advice/model | Handles HTTP/MVC exceptions; not automatically a SOAP Fault |
| `@ResponseStatus` | Spring MVC/HTTP | HTTP status; does not generate SOAP Fault XML |
| `@PayloadRoot` | Spring-WS endpoint method | Routes SOAP Body payloads by QName |

An application exposing both REST and SOAP needs **two separate exception-handling layers**. Never expect REST `@ControllerAdvice` to handle exceptions from `@Endpoint`.

## 8. `SoapFaultAnnotationExceptionResolver`: Responsibilities and Scope

`SoapFaultAnnotationExceptionResolver` is a Spring-WS resolver that inspects `@SoapFault` metadata on matching exception types to create SOAP Faults.

Overview flow:

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant E as @Endpoint
    participant R as SoapFaultAnnotationExceptionResolver
    participant S as SoapMessage
    E->>E: service.findOrder(orderId)
    E-->>R: throw OrderNotFoundException
    R->>R: read @SoapFault
    R->>S: create Fault code + reason
    Note over S: custom detail requires extra handling
    S-->>C: SOAP Fault per message version
```

It does NOT do any of the following automatically just because an exception has the annotation:

- Generate `wsdl:fault` or alter published XSD/WSDL.
- Build `ord:OrderNotFoundFault` populated with `code` and `orderId` from exception getters.
- Infer a contracted business code if that code has not been configured.
- Guarantee identical HTTP statuses or reason strings across SOAP versions.
- Validate XML Signatures or UsernameTokens on requests.
- Catch failures occurring before TLS connections are established.
- Replace `PayloadValidatingInterceptor` for enforcing XSD constraints.

Specifically, `@SoapFault` requires a matching resolver inside the **Spring application context**; annotating an exception alone achieves nothing if no resolver is registered or if an earlier resolver intercepts it first.

## 9. Configuring the Resolver in Spring-WS

Suppose the application uses `@EnableWs`, `MessageDispatcherServlet`, or compatible auto-configuration with `@Endpoint`s registered.

An explicit configuration can declare:

```java
package org.example.orders.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultAnnotationExceptionResolver;

@Configuration
public class SoapFaultConfiguration {

    @Bean
    public SoapFaultAnnotationExceptionResolver
            soapFaultAnnotationExceptionResolver() {

        SoapFaultAnnotationExceptionResolver resolver =
            new SoapFaultAnnotationExceptionResolver();

        resolver.setOrder(1);
        return resolver;
    }
}
```

`setOrder(1)` merely illustrates ordering. **No single number fits every application**: you must know what other resolvers live in the context and their priority order. If your Spring-WS stack already auto-registers a suitable `SoapFaultAnnotationExceptionResolver`, **do not register a duplicate**; verify the active config and adjust via the framework's recommended mechanism.

### 9.1. Do Not Confuse `@EnableWs` with Every Fault Resolver Bean

`@EnableWs` sets up annotation-driven Spring-WS infrastructure. How far resolvers/strategies are auto-registered depends on version and setup. Therefore, when an exception fails to emit the expected SOAP Fault:

1. Confirm the `@Endpoint` method was actually invoked.
2. Confirm the exception propagated to dispatch rather than being caught and converted by business code.
3. Confirm the right resolver exists in the context.
4. Check whether another resolver intercepted the exception first and emitted a different Fault.
5. Check whether the actual thrown exception class carries `@SoapFault` with valid metadata.
6. Check the SOAP version and message factory.
7. Test real SOAP XML, not just throwing an exception in a Java unit test.

Never solve issues by piling up extra `@Bean SoapFaultAnnotationExceptionResolver` beans; that introduces unpredictable precedence.

### 9.2. Scope of the Resolver

Resolvers are normally shared Spring singleton beans, so custom extensions **must never hold `currentRequest`/`currentFault`/`currentException` in mutable instance fields**. Request-handling methods must produce details, correlation IDs, and state locally per invocation.

## 10. Resolver Order and Interaction with Other Resolvers

Spring-WS can host multiple `EndpointExceptionResolver`s; a single error might match more than one resolver.

Common mechanisms:

| Resolver | How it determines the Fault | Use case |
|---|---|---|
| `SoapFaultAnnotationExceptionResolver` | Reads `@SoapFault` on the exception type | Simple business errors with static fault code/reason |
| `SoapFaultMappingExceptionResolver` | Maps exception → `FaultDefinition` via config | Centralized fault config without annotating every class |
| `SimpleSoapExceptionResolver` | Fallback turning exceptions into server Faults | Errors lacking dedicated business mappings |
| Custom `EndpointExceptionResolver` | Custom logic using exception/context | Typed Fault details, specialized business codes/metadata |

Illustrative resolver chain:

```text
Exception from endpoint
    |
    v
Specialized business resolver (if present)
    |
    +-- handled --> SOAP Fault with XSD-compliant detail
    |
    v
SoapFaultAnnotationExceptionResolver
    |
    +-- sees @SoapFault --> Fault code/reason
    |
    v
Fallback resolver
    |
    +-- server error --> Generic Fault, zero internal leaks
```

**Priority order** can be decisive. In Spring's `Ordered` mechanism, lower values normally mean higher priority; inspect the actual strategy list in the context. An overly broad fallback running ahead of the annotation resolver can "swallow" every exception and make `@SoapFault` appear broken.

### 10.1. Map Specific Errors Ahead of Fallbacks

Separate these categories:

- **Business contract faults:** `OrderNotFoundException`, `InvalidOrderStateException` when WSDL publishes matching error types.
- **Validation/request faults:** payload violates XSD or data rules; often handled by interceptors.
- **Security faults:** invalid tokens/signatures/authorization; handled at security/transport layers per policy.
- **Unexpected server faults:** database timeouts, system errors, bugs; return generic message, log securely internally.

Never use a catch-all resolver to turn every exception into `soap:Client`/`env:Sender`. That misclassifies failures, breaks retry logic, and hides system outages.

### 10.2. If No Endpoint Was Matched, Which Resolver Runs?

If `@PayloadRoot` fails to match an endpoint due to a wrong namespace, the failure path may **not** be an exception thrown by an endpoint method. `EndpointExceptionResolver` targets endpoint dispatch exceptions and is not guaranteed to cover every earlier failure.

For "No endpoint mapping found", malformed XML, SOAP version mismatches, or TLS 401/403 errors, inspect logs/metrics at those respective layers rather than tweaking `@SoapFault`.

## 11. Building an Endpoint That Throws Business Errors

Example of a lookup service injected into a SOAP endpoint:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class OrderEndpoint {

    private static final String ORDER_NS =
        "urn:example:orders:v1";

    private final OrderQueryService service;

    public OrderEndpoint(OrderQueryService service) {
        this.service = service;
    }

    @PayloadRoot(
        namespace = ORDER_NS,
        localPart = "GetOrderStatusRequest"
    )
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request) {

        String orderId = request.getOrderId();

        return service.findStatus(orderId)
            .orElseThrow(
                () -> new OrderNotFoundException(orderId)
            );
    }
}
```

This illustrates **endpoint logic**, assuming:

- `OrderQueryService.findStatus(orderId)` returns `Optional<GetOrderStatusResponse>`.
- `GetOrderStatusRequest`/`GetOrderStatusResponse` are XSD-generated JAXB classes supported by the endpoint adapter.
- `OrderNotFoundException` is imported from section 7's business package.
- `@EnableWs`, servlet mapping, JAXB runtime, and resolvers are configured.

Key point: exceptions are thrown at **the business boundary**, not by returning a Java `Exception` object and hoping JAXB serializes it into a SOAP Fault.

### 11.1. Do Not Turn Every Error Into `OrderNotFoundException`

Avoid:

```java
try {
    return service.findStatus(orderId).orElseThrow();
} catch (Exception ex) {
    throw new OrderNotFoundException(orderId);
}
```

Catching too broadly disguises database errors, permission failures, bugs, and timeouts as "order not found". Clients may decide not to retry when the server is actually down. Only translate exceptions when you know **the exact root error semantics**.

### 11.2. Domain "Not Found" Can Be a Normal Response

Not every "not found" state must be a SOAP Fault. If the contract defines:

```xml
<ord:GetOrderStatusResponse>
    <ord:found>false</ord:found>
</ord:GetOrderStatusResponse>
```

that can be a **business response**, not a Fault. Follow the approved WSDL/XSD and semantics rather than projecting HTTP 404 assumptions onto SOAP without partner agreement.

## 12. `@SoapFault` Emits Fault Code/Reason; What About `detail`?

The biggest limitation is that `@SoapFault` describes Faults only at the code/reason level—it **does not automatically marshal exception fields into XML detail**.

If the WSDL declares:

```xml
<xs:element name="OrderNotFoundFault">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="code" type="xs:string"/>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
```

clients expect an entry inside `detail` shaped like:

```xml
<ord:OrderNotFoundFault xmlns:ord="urn:example:orders:v1">
    <ord:code>ORDER_NOT_FOUND</ord:code>
    <ord:orderId>ORD-404</ord:orderId>
</ord:OrderNotFoundFault>
```

Using only:

```java
@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Requested order was not found"
)
```

**is insufficient** to emit that entry. You need an appropriate custom resolver/extension point to write XML detail, or a dedicated SOAP Fault handler.

### 12.1. Two Valid Yet Distinct Designs

**Design A — Simple Fault without typed detail:** the contract relies only on standard Fault codes and generic reasons without structured business errors. `@SoapFault` fits well when all parties agree. Pros: minimal code; cons: clients struggle to distinguish business errors via stable codes without detail.

**Design B — WSDL-declared fault with typed detail:** the contract publishes global element `OrderNotFoundFault` and `wsdl:fault`; the server produces a detail with schema-accurate QName, order, and datatypes. Pros: stronger client error handling; trade-off: faults must be implemented, versioned, and tested as part of the API.

Never publish a Design B WSDL while implementing only Design A and claiming contract compliance.

### 12.2. Why Not Stuff JSON/XML Into `faultstring`?

Anti-pattern:

```text
faultstring = "{code:ORDER_NOT_FOUND,orderId:ORD-404}"
```

Reasons to avoid:

- `faultstring` is a **human reason text**, not an XSD-typed XML element.
- WSDL-generated clients lack typed fault classes to parse this structure.
- Characters, escaping, localization, and formatting easily drift.
- Can leak sensitive data if exception messages get concatenated.
- Violates contracted SOAP 1.1/1.2 fault detail semantics.

Whenever machine-readable fields are needed, place them inside `detail` with an explicit QName and XSD.

## 13. Customizing `SoapFaultAnnotationExceptionResolver` to Add Fault Detail

In supported Spring-WS versions, `SoapFaultAnnotationExceptionResolver` inherits extension hooks from `AbstractSoapFaultDefinitionExceptionResolver`, notably `customizeFault(Object endpoint, Exception ex, SoapFault fault)`.

An **illustrative skeleton**:

```java
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.server.endpoint.SoapFaultAnnotationExceptionResolver;

public class ContractSoapFaultResolver
        extends SoapFaultAnnotationExceptionResolver {

    @Override
    protected void customizeFault(
            Object endpoint, Exception ex, SoapFault fault) {

        if (!(ex instanceof OrderNotFoundException orderEx)) {
            return;
        }

        // Build detail per OrderNotFoundFault XSD.
        // Never use exception.getMessage() as XML or raw log.
        writeOrderNotFoundDetail(fault, orderEx.getOrderId());
    }

    private void writeOrderNotFoundDetail(
            SoapFault fault, String orderId) {

        // Pseudocode: use SoapFaultDetail + JAXB
        // or a namespace-aware XML writer.
        // Wire target:
        // <ord:OrderNotFoundFault>
        //   <ord:code>ORDER_NOT_FOUND</ord:code>
        //   <ord:orderId>...</ord:orderId>
        // </ord:OrderNotFoundFault>
    }
}
```

**Note:** `writeOrderNotFoundDetail` in this example is an **intentional placeholder** for code tied to your JAXB/XSD model and live SOAP detail APIs; the snippet above is not a production-ready resolver yet. This extension step must be implemented and tested—it is not built into the annotation.

Relevant APIs you can use:

```java
org.springframework.ws.soap.SoapFault
org.springframework.ws.soap.SoapFaultDetail
org.springframework.ws.soap.SoapFaultDetailElement
jakarta.xml.bind.Marshaller
javax.xml.namespace.QName
```

Standard implementation checklist:

1. **Only add detail** for exceptions mapped to published business faults.
2. Create a `SoapFaultDetail` on the current response.
3. Create/marshal global element `OrderNotFoundFault` with exact QName `{urn:example:orders:v1}OrderNotFoundFault`.
4. Populate `code` and `orderId` via namespace-aware JAXB/DOM/StAX using sanitized data—never concatenating XML strings from untrusted inputs.
5. Ensure **one detail wrapper layer** matching XSD, with children ordered per `xs:sequence`.
6. Never append details to a `SoapFault` that already has detail in a way that emits unintended elements.
7. Test output using a namespace-aware XML parser and XSD rather than checking raw XML prefixes.
8. Never store current exception data in singleton fields like `lastOrderId`.

### 13.1. Do Not Build Detail at the Wrong Nesting Level

Contract violation if the client expects wrapper `ord:OrderNotFoundFault`:

```xml
<detail>
    <ord:code xmlns:ord="urn:example:orders:v1">
        ORDER_NOT_FOUND
    </ord:code>
    <ord:orderId xmlns:ord="urn:example:orders:v1">
        ORD-404
    </ord:orderId>
</detail>
```

That puts two direct entries under `detail` without the published `OrderNotFoundFault` wrapper element. Generated clients may fail to parse it into a typed fault.

Correct:

```xml
<detail>
    <ord:OrderNotFoundFault xmlns:ord="urn:example:orders:v1">
        <ord:code>ORDER_NOT_FOUND</ord:code>
        <ord:orderId>ORD-404</ord:orderId>
    </ord:OrderNotFoundFault>
</detail>
```

**Note:** `detail` belongs to SOAP 1.1; in SOAP 1.2 the equivalent is `env:Detail`. Let the SOAP API create the protocol wrapper while business code only supplies the XSD-compliant detail payload.

### 13.2. Configuring the Custom Resolver

To use `ContractSoapFaultResolver` above instead of the default annotation resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ContractFaultConfiguration {

    @Bean
    public ContractSoapFaultResolver contractSoapFaultResolver() {
        ContractSoapFaultResolver resolver =
            new ContractSoapFaultResolver();

        resolver.setOrder(1);
        return resolver;
    }
}
```

Choose **one clear resolver strategy**, avoiding registering a default resolver that runs ahead, handles the exception, and prevents the custom resolver's `customizeFault` from ever firing.

This skeleton only illustrates the extension point; in real code add detail-marshalling logic, injected dependencies/serializers, exception-mapping tests, and ordering relative to other resolvers. Never leave the helper method empty and claim typed faults are supported.

## 14. Multi-Layer Exceptions and Wrapped Errors

In enterprise systems, exceptions travel through services, transaction proxies, and endpoint adapters. For example:

```text
OrderEndpoint
    -> OrderService
       -> Repository
          -> DataAccessException
```

A lower-layer exception may get wrapped in a `RuntimeException` or cause chain, hiding the `@SoapFault`-annotated `OrderNotFoundException` type.

Do not assume the annotation resolver will **always walk the entire `getCause()` chain** to inspect annotations on root exceptions. Behavior can vary by implementation and version. Better practices:

- Preserve **specific domain exceptions** across service layers when the error is legitimately publishable.
- Define translation policies at service/endpoint boundaries while retaining internal causes for diagnostics.
- Test wrapped exception cases to verify which type the resolver receives.
- Never unwrap arbitrary exceptions and emit raw messages, especially database/security failures.
- Never use a `@SoapFault(faultCode=CLIENT)` exception as a generic wrapper for both business errors and server crashes.

Example:

```java
throw new OrderNotFoundException(orderId);
```

is right when the order does not exist. However:

```java
throw new IllegalStateException(
    "Cannot read database", repositoryFailure
);
```

should be handled as a server error by fallback/error policies, never turned into "Order not found".

## 15. Do XSD Validation and Interceptor Faults Go Through This Resolver?

A common misconception is thinking: "I annotated `InvalidPayloadException` with `@SoapFault`, so any schema-invalid XML will become that Fault." In reality, XML can be rejected **before the Java endpoint is ever invoked**.

In Spring-WS, `PayloadValidatingInterceptor` validates Body payloads against XSD:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapValidationConfiguration implements WsConfigurer {

    private final XsdSchema schema;

    public SoapValidationConfiguration(XsdSchema schema) {
        this.schema = schema;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> list) {
        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setXsdSchema(schema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        list.add(validator);
    }
}
```

When a request has the right root QName but lacks `orderId` or uses a wrong child namespace, the interceptor creates a Fault per its own behavior **without throwing `OrderNotFoundException`**. Hence `@SoapFault` on a business exception does not govern validation error content.

Other cases:

| Case | First layer likely responsible | Guaranteed to reach `SoapFaultAnnotationExceptionResolver`? |
|---|---|---|
| `OrderNotFoundException` from endpoint method | Endpoint exception resolution | **Possibly**, if resolver applies and isn't handled earlier |
| XSD Body validation failure | Validation interceptor | **Not guaranteed**; may emit its own SOAP Fault |
| Unhandled `mustUnderstand` SOAP Header | SOAP processing/message factory | **Not guaranteed**; protocol Fault |
| Wrong SOAP Envelope version | SOAP parser/message factory | **Not guaranteed**; before endpoint |
| Wrong root QName, no endpoint match | Endpoint mapping | **Not guaranteed**; no endpoint to resolve |
| Invalid WS-Security Signature | Security interceptor | **Not guaranteed**; handled by security policy |
| HTTP 401/403 or mTLS failure | Transport/security filter | **No**; may lack any SOAP message |
| Backend timeout inside service | Endpoint exception resolution or fallback | Depends on error-handling chain |

**Do not force every error path through a single annotation resolver.** Design a unified **error taxonomy**, implement each category at its proper layer, and test wire Faults across every layer.

## 16. SOAP Header Errors, `MustUnderstand`, and WS-Security

SOAP Headers hold optional or mandatory blocks, such as `wsa:Action` and `wsse:Security`. A header with `mustUnderstand="1"` targeted at a node that cannot process it normally triggers a protocol-level **`MustUnderstand` Fault**.

SOAP 1.1 example:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:context:v1">
    <ctx:CriticalPolicy soap:mustUnderstand="1">
        <ctx:mode>strict</ctx:mode>
    </ctx:CriticalPolicy>
</soap:Header>
```

If the receiving node does not understand `ctx:CriticalPolicy` while being responsible for processing it, the proper response is not throwing an arbitrary `OrderNotFoundException`. Follow the SOAP processing model and emit `MustUnderstand`.

For WS-Security, keep these separate:

- **Token authentication:** UsernameToken, certificates, authentication callbacks.
- **Integrity:** XML Signature, signed parts, canonicalization, key/trust policies.
- **Freshness and replay:** Timestamps, nonces, clock skew, replay caches.
- **Business authorization:** whether the authenticated identity is allowed to access that order/tenant.

`@SoapFault` does not replace WS-Security interceptors/WSS4J and does not validate signatures. A request with valid XML/XSD but an invalid signature must still be blocked before any business side effects occur.

### 16.1. Do Not Leak Security Failure Details

For security failures, returning "private key alias X not loaded", "expected signature digest is Y", or raw incoming tokens aids attackers. Policies should normally return safe, high-level errors while protected internal logs capture error codes and correlation IDs for investigation.

Never reuse `OrderNotFoundException` to mask security failures: that misleads clients about state and suppresses critical security alerts.

## 17. `SoapFaultAnnotationExceptionResolver` and Concurrency

Resolvers are typically singleton beans invoked concurrently by multiple server threads. Extensions such as `ContractSoapFaultResolver` must never store **request state** in fields.

Wrong:

```java
public class UnsafeFaultResolver
        extends SoapFaultAnnotationExceptionResolver {

    private String lastOrderId;

    // Request A writes lastOrderId; Request B overwrites it.
    // Fault detail can leak another customer's ID.
}
```

Correct in principle:

```java
@Override
protected void customizeFault(
        Object endpoint, Exception ex, SoapFault fault) {

    if (ex instanceof OrderNotFoundException notFound) {
        String orderId = notFound.getOrderId();
        // Create a fresh detail element for the current fault,
        // using the local variable orderId.
    }
}
```

For helpers:

- JAXB `JAXBContext` metadata is thread-safe to share; JAXB `Marshaller`/`Unmarshaller` instances must not be shared concurrently.
- Spring `Jaxb2Marshaller` can be shared as a configured bean if its adapters/listeners are thread-safe.
- XML `Source`/`Result`, writers, buffers, and detail XML belong strictly to the current invocation.
- `ThreadLocal` values require thorough cleanup in thread pools and should not serve as long-lived request storage.
- Pass correlation IDs via the proper message/request context rather than storing `currentCorrelationId` on a singleton resolver.
- Never cache and reuse mutable `SoapFaultDetailElement` instances across responses.

A SOAP Fault carrying the wrong `orderId` is a **cross-customer data leak**, not an ordinary formatting bug.

## 18. Securing SOAP Fault Content: What to Return vs. What to Hide

A Fault helpful to partners supplies **enough information to act**, without exposing internal system details.

| Safe to return when contracted | Never return |
|---|---|
| Standard SOAP fault code | Java stack traces |
| Stable, safe reason | SQL queries, internal schemas |
| Business error code like `ORDER_NOT_FOUND` | Passwords, tokens, private keys |
| Normalized field/path if needed | Raw request bodies containing PII |
| Format-validated Correlation ID | Internal hosts, filesystem paths, exploit hints |
| XSD-compliant typed Fault detail | Arbitrary exception class names/chains |
| Policy-defined retryability code if published | Raw database exception messages |

### 18.1. Do Not Echo Full `ex.getMessage()`

Exception messages are usually written for internal debugging, not as API contracts. In production they can contain emails, another tenant's order ID, or raw database/library errors.

When a reason needs context, include only **intentionally vetted, disclosable data**; for machine processing, place fields in typed `detail` with proper access control.

### 18.2. Fault Logging Also Requires Governance

`PayloadLoggingInterceptor` or `SoapEnvelopeLoggingInterceptor` may log payloads/Envelopes at certain stages. SOAP Fault details can contain business data or invalid inputs. Never enable global raw Fault logging in production just for convenience.

Operations should log error codes, resolved operations/QNames, sanitized correlation IDs, duration, and failure stage (validation/business/security/server) rather than raw XML. For severe incidents, capture messages under controlled, time-bounded retention policies.

## 19. Testing `@SoapFault` and Resolvers at the Spring-WS Level

Unit testing a Java method proves only that an exception was thrown; it **does not prove** the SOAP Fault structure is right. Test through the Spring-WS dispatcher.

### 19.1. Checking Fault Codes with `MockWebServiceClient`

Suppose the Spring application context has:

- `@EnableWs` and `OrderEndpoint`.
- The annotation resolver or custom resolver.
- JAXB/OXM mappings for `GetOrderStatusRequest`.
- A service returning empty for `ORD-404`.

Conceptual test:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

class OrderFaultTest {

    @Autowired
    private ApplicationContext applicationContext;

    @Test
    void missingOrderBecomesClientOrSenderFault() {

        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        StringSource request = new StringSource("""
            <ord:GetOrderStatusRequest
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-404</ord:orderId>
            </ord:GetOrderStatusRequest>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(clientOrSenderFault());
    }
}
```

This illustrates **the core test method**; configure a Spring test context (such as `@SpringBootTest` or `@ContextConfiguration`), service beans, and required dependencies. `clientOrSenderFault()` verifies the sender-fault category across SOAP 1.1/1.2; match the exact API of your Spring-WS version.

**This assertion alone is insufficient** for typed Fault details. If the WSDL declares `OrderNotFoundFault`, also assert:

1. `soap:Fault` belongs to the version-accurate namespace.
2. `faultcode` or `Code/Value` matches the published category.
3. Reason complies with policy (contains no internal data).
4. `detail` holds **one root element with exact QName** `{urn:example:orders:v1}OrderNotFoundFault`.
5. Child elements `code`/`orderId` match QNames, ordering, and values.
6. `detail` validates against the corresponding XSD.
7. The business service wrote zero side effects on invalid requests.

### 19.2. Testing Faults for Server Failures

Write a test where the service throws an internal error and verify:

- It does not emit `OrderNotFoundFault` just because it is the same operation.
- It does not classify a genuine server error as `Client/Sender`.
- It leaks neither `ex.getMessage()` nor stack traces.
- The client receives a generic Fault/error response matching the binding.
- Metrics/logs classify the server error accurately for internal tracing.

You can use `serverOrReceiverFault()` if supported by your Spring-WS test library, while still verifying SOAP XML and fault reasons explicitly.

### 19.3. Recommended Test Matrix

| ID | Condition | Expectation |
|---|---|---|
| P01 | Order exists | Valid SOAP response, no Fault |
| P02 | Annotated `OrderNotFoundException` | Client/Sender SOAP Fault per config |
| P03 | Custom resolver adds typed detail | QName `OrderNotFoundFault` and fields conform to XSD |
| P04 | Prefix `ord` changed to `x`, URI unchanged | Client/parser still recognizes same QName |
| P05 | SOAP 1.2 client if service supports it | Fault Code/Reason/Detail match version |
| N01 | Unannotated exception | Not arbitrarily turned into `OrderNotFoundFault` |
| N02 | Fallback resolver runs ahead of annotation resolver | Test catches Fault being replaced by fallback |
| N03 | Wrapped `OrderNotFoundException` | Test actual behavior; do not assume cause lookup |
| N04 | XSD validation fails before endpoint | Verify validation path separately without forcing domain exception |
| N05 | Wrong Body QName, no endpoint matched | Verify mapping layer rather than assuming resolver runs |
| N06 | Invalid WS-Security Signature | Blocked by security policy; business service not called |
| N07 | TLS/mTLS fails | Do not assume a SOAP Fault exists on the wire |
| N08 | Database/internal server failure | Safe server Fault, no stack trace leaked |
| N09 | Fault detail wrong namespace/order | Contract test fails |
| N10 | Two concurrent fault requests with different orderIds | Fault details never mix data |
| N11 | HTTP 200 response whose Body is a Fault outside policy | Test HTTP/SOAP binding rather than status alone |
| N12 | Older client consuming fault WSDL | Verify client compatibility when schemas/Faults evolve |

Each case should verify **the owning layer** and prevented side effects. Never assert HTTP 500 alone, since an unhandled server bug can emit HTTP 500 without satisfying the SOAP contract.

## 20. Integration Testing with a Real SOAP Client

`WebServiceTemplate` detects SOAP Faults on service calls and typically surfaces them via `SoapFaultClientException` in Spring-WS clients.

Conceptual example:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.SoapFaultClientException;

public final class OrderSoapClient {

    private final WebServiceTemplate template;

    public OrderSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getStatus(Object request) {
        try {
            return template.marshalSendAndReceive(request);
        } catch (SoapFaultClientException fault) {
            // Read fault code/reason/detail per API and contract.
            // Never handle by searching "not found" in message text.
            throw fault;
        }
    }
}
```

This is a flow example, not a complete typed client: `WebServiceTemplate` requires a marshaller, unmarshaller, endpoint URI, message sender/TLS, and matching SOAP version; the request object must be a valid JAXB root.

Clients with WSDL-generated classes may have dedicated typed exception mechanisms. Either way, verify:

1. Can the client parse the SOAP Fault in the **right version**?
2. Does it extract the right fault code and reason?
3. Can it unmarshal `detail` into the XSD/WSDL typed fault?
4. Does it distinguish client/sender vs. server/receiver errors when deciding retries?
5. When transport errors lack a SOAP Fault, does the client report a distinct error type?
6. Does it avoid logging raw Faults containing PII/tokens?

Never treat `SoapFaultClientException.getMessage()` as a stable business API. Use codes/QNames inside Fault detail or a cleanly designed error-mapping abstraction.

## 21. Fault Versioning and Compatibility

Changing WSDL/XSD fault contracts can break older clients even when normal request/response payloads stay unchanged.

| Change | Impact |
|---|---|
| Renaming `OrderNotFoundFault` QName | Generated client fault bindings fail to recognize the new detail |
| Reordering children inside `xs:sequence` | XSD validation/typed unmarshalling may fail |
| Adding a required child to detail | Older clients/servers may violate the new contract |
| Changing business code `ORDER_NOT_FOUND` | Client error-branching logic breaks |
| Changing fault code Client/Sender to Server/Receiver | Retry/alerting behavior changes |
| Changing `faultStringOrReason` | Affects UI/logs; should never be a business key |
| Switching SOAP 1.1 to SOAP 1.2 | Changes Envelope/Fault structure and binding/Content-Type |
| Changing contract namespace `v1` → `v2` | Fault detail QName may change |
| Removing `wsdl:fault` while still emitting detail | Clients generated from new WSDL lose typed fault support |
| Adding a new business error | Older consumers need fallbacks for unknown faults |

Do not validate a new WSDL solely by checking that Java code compiles and call it compatible. Run **old client / new server** and **new client / old server** pairs when supported, alongside golden SOAP Fault fixtures and schema checks on `detail`.

If adding data without breaking older clients, use agreed versioning and XSD extension points; never stuff unexpected elements into Fault detail assuming clients will ignore them.

## 22. Troubleshooting When an Exception Has `@SoapFault` Yet Clients Don't See the Expected Fault

Start from observed reality, not assumptions that annotations suffice:

```mermaid
flowchart TD
    A["Client receives unexpected error"] --> B{"SOAP Fault on the wire?"}
    B -- "No" --> C["Check TLS/HTTP/parser/dispatcher"]
    B -- "Yes" --> D{"SOAP version and Fault code right?"}
    D -- "No" --> E["Check message factory, binding, resolvers"]
    D -- "Yes" --> F{"Fault detail matches XSD/WSDL?"}
    F -- "No" --> G["Check custom resolver/JAXB/QName"]
    F -- "Yes" --> H{"Client parses and behaves properly?"}
    H -- "No" --> I["Check generated client, error mapping, version"]
    H -- "Yes" --> J["Verify logs/metrics, concurrency, privacy"]
```

Step-by-step checklist:

1. **Transport:** HTTP status, `Content-Type`, TLS/mTLS, proxy, `SOAPAction`; was it actually a SOAP response?
2. **SOAP version:** inspect Fault Envelope namespace—SOAP 1.1 or SOAP 1.2?
3. **Endpoint routing:** does the request Body QName match `@PayloadRoot`, and is the endpoint bean scanned?
4. **Actual exception:** which exception class did the endpoint throw? Was it caught or wrapped?
5. **Resolver presence:** is `SoapFaultAnnotationExceptionResolver` in the context, or are there duplicate beans?
6. **Order:** did a fallback/custom resolver run first and swallow the exception?
7. **Annotation:** does the exception class have `@SoapFault` with valid `FaultCode`/reason?
8. **Fault code/reason:** does the wire response have the right category? Did SOAP version mismatch affect it?
9. **Fault detail:** wrapper/child QNames, namespaces, `xs:sequence`, XSD validation, declared `wsdl:fault`.
10. **Security:** did signature, token, or timestamp checks fail prior to the endpoint?
11. **Privacy:** does the Fault expose backend messages, SQL, tokens, or cross-tenant data?
12. **Compatibility:** can a real WSDL-generated SOAP client parse the error?

Suggested metadata log format:

```text
event=soap_fault_created
operation=GetOrderStatus
faultCategory=BUSINESS
faultCode=CLIENT_OR_SENDER
businessErrorCode=ORDER_NOT_FOUND
correlationId=corr-4e21
soapVersion=1.1
durationMs=18
```

This is an **illustrative application format**, not Spring-WS's default log output. Never log raw Fault details or unfiltered `Exception.toString()` in production.

## 23. Hands-On Exercise: Designing a Contract-Compliant Resolver

**Context:** a partner integrates the `GetOrderStatus` SOAP operation with the XSD/WSDL from sections 5–6. The service must return:

- Normal case: `GetOrderStatusResponse` with status.
- Order not found: SOAP Fault with `OrderNotFoundFault` detail carrying exact QName and business code `ORDER_NOT_FOUND`.
- XSD-invalid request: validation error, service not called.
- Database error: generic SOAP Server/Receiver Fault, zero internals leaked.
- Signature error: rejected at security layer, business service not called.
- Pre-SOAP TLS error: transport failure, no SOAP Fault promised.

### 23.1. Implementation Tasks

1. Generate JAXB classes from the XSD; verify global elements `GetOrderStatusRequest`, `GetOrderStatusResponse`, and `OrderNotFoundFault`.
2. Implement `OrderQueryService` returning results or clearly throwing `OrderNotFoundException`.
3. Annotate the domain exception with `@SoapFault(faultCode=FaultCode.CLIENT, faultStringOrReason=...)`.
4. Ensure `SoapFaultAnnotationExceptionResolver` is in the context and not shadowed by an earlier fallback resolver.
5. Write a custom resolver adding **typed Fault detail** instead of returning only code/reason.
6. Validate `detail` against XSD and assert exact QNames independent of the `ord` prefix.
7. Configure `PayloadValidatingInterceptor` for request/response Bodies, keeping validation error policy distinct.
8. Configure HTTP/TLS and WS-Security interceptors per policy so security failures never enter business logic.
9. Write `MockWebServiceClient` tests for happy path, business Fault, validation Fault, and server Fault.
10. Send requests from an independent WSDL-consuming SOAP client and verify the typed fault is decoded.
11. Confirm zero raw XML/stack traces/tokens appear in production logs or Faults.
12. Concurrently test two failing requests `ORD-404` and `ORD-405` and verify detail IDs never mix.

### 23.2. Self-Check Questions

1. Is `@SoapFault` placed on the endpoint class or the exception class?
2. Which metadata does `SoapFaultAnnotationExceptionResolver` use to choose fault code/reason?
3. Does adding `@SoapFault` alone automatically emit `ord:OrderNotFoundFault` inside `detail`?
4. Which layer of WSDL do `wsdl:fault` and `soap:fault` belong to?
5. Which SOAP 1.2 element corresponds to SOAP 1.1's `faultstring`?
6. When a database fails, why should it not be converted to `soap:Client`?
7. Why might XSD validation failures never go through `OrderNotFoundException`?
8. If `@PayloadRoot` fails to match a QName, is the annotation resolver guaranteed to run?
9. Why should `FaultCode.CLIENT` not be used to distinguish `ORDER_NOT_FOUND` from `INVALID_ORDER_STATE`?
10. Why should clients never parse `exception.getMessage()` or `faultstring` with regex?
11. What problem arises when two resolvers can both handle the same exception?
12. If typed detail XML places two direct child elements under `detail` instead of the XSD wrapper, is it compatible?
13. When a SOAP client uses SOAP 1.2, can the server return raw SOAP 1.1 Fault XML?
14. If a singleton resolver stores `lastOrderId`, what risk emerges under concurrent threads?
15. Must a request blocked at TLS before the servlet produce a SOAP Fault?

### 23.3. Reference Answers

1. On the **exception class**.
2. The exception type and `@SoapFault` annotation (alongside runtime resolver ordering/config).
3. **No**; dedicated detail-building logic is required.
4. `wsdl:fault` describes the fault at the interface/operation level; `soap:fault` describes the SOAP binding.
5. `env:Reason/env:Text`.
6. Wrong client/server classification that skews retry behavior; must return a safe server Fault.
7. The validation interceptor can reject XML before the Java endpoint executes.
8. **No**; mapping can fail earlier.
9. `FaultCode` classifies **protocol errors** only; business codes belong in typed detail.
10. Strings are not typed contracts, change easily, break under i18n, and may contain sensitive data.
11. The higher-priority resolver can consume the error and block the intended resolver from running.
12. **No**, if XSD/WSDL requires an `OrderNotFoundFault` wrapper.
13. **No**; SOAP versions differ in Envelope and Fault structures.
14. Customer A's Fault can contain Customer B's ID, causing data leakage.
15. No; transport has not yet formed a SOAP message.

### 23.4. Extension Challenge

Add `InvalidOrderStateException` with business code `INVALID_STATE` and decide whether to publish it in `wsdl:fault`. Then:

- Design either a dedicated detail XSD or a unified business fault type with a clear discriminator.
- Evaluate backward compatibility for existing clients when introducing the new fault.
- Test that a resolver handles only its intended exception type and falls back safely for unknown errors.
- Verify `faultStringOrReason` never embeds caller-supplied values.
- Test distinct retry behaviors between Client/Sender and Server/Receiver errors per policy.

## 24. Summary

**`@SoapFault`** is exception-type metadata telling Spring-WS which **fault code** and **fault reason** to emit in a SOAP Fault. **`SoapFaultAnnotationExceptionResolver`** reads that annotation during endpoint exception resolution. This pair fits business errors with stable classifications nicely, yet **does not automatically guarantee** typed Fault details, WSDL declarations, XML validation, SOAP version alignment, WS-Security, or transport error handling.

A reliable **contract-first** SOAP service starts from XSD/WSDL, defines published business faults explicitly, uses clean domain exceptions, sets intentional resolver ordering, adds Fault details with exact QNames and XML structure when required, and verifies everything via `MockWebServiceClient` plus real WSDL-consuming clients. Classifying errors early at parser/validation/security/transport layers, preventing leaks in Faults and logs, and ensuring thread safety and cross-version compatibility enable enterprise integrations to handle failures clearly, reliably, and securely.
