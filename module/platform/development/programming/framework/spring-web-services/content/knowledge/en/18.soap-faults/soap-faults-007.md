# `SoapFaultMappingExceptionResolver` and Exception Class Mapping

## 1. Context: Bridging Java Exceptions to Interoperable SOAP Faults

In a **contract-first** **Spring Web Services (Spring-WS)** application, clients exchange XML messages governed by XSD/WSDL, while the server implements endpoints and business logic in Java. When an error occurs, these two worlds must be bridged in a controlled way:

- Java has exception classes such as `InvalidOrderRequestException`, `OrderNotFoundException`, or `PartnerServiceUnavailableException`.
- SOAP has a standard error structure—**SOAP Fault**—inside the Body, with a fault code, description, and optional *detail*.
- WSDL/XSD can publish a **business error contract** so Java, .NET, or other clients handle failures consistently.

A Java stack trace is not a SOAP contract. If the server puts raw Java class names, file paths, or database details into a SOAP Fault, clients become coupled to internal implementation and sensitive information can leak.

Spring-WS's **`SoapFaultMappingExceptionResolver`** helps **map a Java exception to a SOAP Fault definition**. You configure a mapping table between **exception classes** and **Fault type/message**, and the resolver participates when an endpoint throws a matching exception.

This lesson belongs to the **SOAP Fault** chapter, focusing on:

1. How SOAP Faults differ from Java exceptions and HTTP errors.
2. Configuring `SoapFaultMappingExceptionResolver` with `exceptionMappings`, `defaultFault`, and `order`.
3. How mappings are selected by exception class, inheritance, and the resolver chain.
4. Limitations of simple mapping, especially **SOAP Fault detail** and WSDL typed faults.
5. Integrating with XSD validation, JAXB, interceptors, WS-Security, and SOAP clients.
6. Contract testing and handling security, transport, and retry failure scenarios.

**Goal:** errors are clearly classified, leak no implementation details, are never confused with timeouts/TLS/HTTP failures, and wire behavior is verifiable by partner clients.

## 2. What Is a SOAP Fault?

A SOAP Fault is the error structure inside the **SOAP Body**. It represents a SOAP message processing error, not every failure that can occur during an HTTP call.

### 2.1. SOAP 1.1 Example

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid order request</faultstring>
            <detail>
                <err:OrderError xmlns:err="urn:example:orders:fault:v1">
                    <err:code>ORDER_ID_INVALID</err:code>
                </err:OrderError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

Components:

| SOAP 1.1 Component | Role |
| --- | --- |
| `soap:Fault` | Element representing the fault inside `soap:Body` |
| `faultcode` | SOAP-level error classification, e.g., `Client` or `Server` |
| `faultstring` | Description for diagnostics/display per contract |
| `faultactor` | Optional, indicates the relevant actor in SOAP 1.1 |
| `detail` | Optional; carries XML application error data |

The `err:OrderError` example is a **custom error contract design**. Merely declaring `SoapFaultMappingExceptionResolver` **does not auto-generate `err:OrderError`**. Obtaining a stable detail requires additional configuration/customization and an XML definition in the contract.

### 2.2. SOAP 1.2 Example

~~~xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Invalid order request</env:Text>
            </env:Reason>
            <env:Detail>
                <err:OrderError xmlns:err="urn:example:orders:fault:v1">
                    <err:code>ORDER_ID_INVALID</err:code>
                </err:OrderError>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
~~~

SOAP 1.2 has a `Code`/`Reason`/`Detail` structure distinct from SOAP 1.1, and supports `Subcode`. `Sender` aligns closely with SOAP 1.1's `Client`; `Receiver` aligns with `Server`. Never mix SOAP 1.1 `faultcode`/`faultstring` tags into a SOAP 1.2 Envelope.

### 2.3. SOAP Fault Differs from HTTP Status

| Scenario | Guaranteed SOAP Fault? | How to interpret |
| --- | --- | --- |
| SOAP 1.1 processes error and returns Fault over HTTP | Usually has SOAP Envelope/Fault, HTTP 500 per SOAP 1.1 HTTP binding | Read Fault code and detail |
| SOAP 1.2 Fault over HTTP | Present when SOAP processor emits Fault; HTTP status follows SOAP 1.2 binding and fault type | Do not mechanically apply SOAP 1.1 rules |
| Gateway returns HTTP 502 with HTML | **No** | Upstream/gateway error |
| HTTP 404 due to wrong URL | **Not** guaranteed | HTTP routing error |
| TLS handshake failed | **No** | No HTTP/SOAP session established |
| Read timeout after sending request | No complete response to conclude from | Business outcome may be undetermined |

**HTTP 500 is not enough to prove a SOAP Fault.** Inspect `Content-Type`, a valid Envelope, and Fault structure. Conversely, a SOAP Fault is a structured message; clients handle it separately from successful JAXB responses.

## 3. Where `SoapFaultMappingExceptionResolver` Sits in Spring-WS

A typical flow:

~~~mermaid
flowchart TD
    A["HTTP(S) SOAP request"] --> B["MessageDispatcherServlet"]
    B --> C["MessageDispatcher / EndpointMapping"]
    C --> D["Interceptor chain / EndpointAdapter"]
    D --> E["@Endpoint calls business logic"]
    E --> F{"Throws exception?"}
    F -- "No" --> G["Build normal SOAP response"]
    F -- "Yes" --> H["EndpointExceptionResolver chain"]
    H --> I["SoapFaultMappingExceptionResolver"]
    I --> J{"Matching mapping or defaultFault found?"}
    J -- "Yes" --> K["Create SOAP Fault per definition"]
    J -- "No" --> L["Next resolver / remaining exception handling"]
    K --> M["Serialize SOAP response"]
    G --> M
~~~

This diagram is conceptual. Some errors are intercepted right at the parser, servlet, security interceptor, or validation interceptor; **not every error reaches the endpoint method and this resolver**.

`SoapFaultMappingExceptionResolver` belongs to the server-side **`EndpointExceptionResolver`** mechanism, typically discovered by the Spring-WS dispatcher in the application context per configuration. It is NOT:

- Spring MVC's `@ControllerAdvice`/`@ExceptionHandler`.
- A Servlet `Filter` handling every HTTP exception.
- A `WebServiceTemplate` `ClientInterceptor`.
- A global HTTP status handler on a reverse proxy.
- A magic library turning every Java exception into a WSDL typed fault.

Key design point: **routing to the endpoint happens before the resolver handles endpoint exceptions**, so if a request fails to map to a handler, diagnose the mapping failure separately. Never assume mapping `OrderNotFoundException` handles DNS, TLS, or gateway HTTP 404 errors.

## 4. Core API Concepts

| API | Role |
| --- | --- |
| `SoapFaultMappingExceptionResolver` | Selects a Fault definition based on exception class/mapping |
| `SoapFaultDefinition` | Describes Fault type, fault string/reason, and locale at the framework level |
| `setExceptionMappings(Properties)` | Registers a table mapping exception class names → text-based Fault definitions |
| `setDefaultFault(SoapFaultDefinition)` | Defines a fallback Fault when the resolver finds no specific mapping |
| `setOrder(int)` | Prioritizes a resolver among multiple `EndpointExceptionResolver`s |
| `SoapFaultAnnotationExceptionResolver` | Alternative resolver reading `@SoapFault` annotations on exception classes |
| `EndpointExceptionResolver` | Server-side exception resolution contract |
| `SoapFault` / `SoapBody` | APIs for accessing/creating Faults on a `SoapMessage` |

A resolver maps **error types** by Java class, not by parsing exception message strings by default to pick a Fault code. Defining a clear exception hierarchy therefore matters more than parsing free-form messages:

~~~text
RuntimeException
├── InvalidOrderRequestException        (input error)
├── OrderNotFoundException             (business domain error)
├── OrderStateConflictException        (operation precondition unmet)
└── PartnerServiceUnavailableException (system dependency failure)
~~~

These class names are **application examples**, not built-in Spring-WS exceptions.

## 5. Design Error Classification Before Writing the Mapping Table

Define your error policy around **contract semantics**, not Java's internal preferences.

| Application exception | Scenario | Reference Fault code | Public fault string |
| --- | --- | --- | --- |
| `InvalidOrderRequestException` | Request data fails input requirements | `Client` / `Sender` | `Invalid order request` |
| `OrderNotFoundException` | Order not found when contract expects an error | May use request-side fault depending on contract | `Order not found` |
| `OrderStateConflictException` | Order not in a cancellable state | May be a request/precondition error | `Order cannot be cancelled` |
| `PartnerServiceUnavailableException` | Downstream dependency failing | `Server` / `Receiver` | `Service temporarily unavailable` |
| Unexpected internal exception | Software/config bug | `Server` / `Receiver` | `Internal service error` |

These are **classification suggestions**, not rigid rules. For instance, `GetOrder` could specify returning a normal response with `status=NOT_FOUND` instead of a SOAP Fault. In that case, **do not throw `OrderNotFoundException` to turn it into a SOAP Fault** for normal missing records. The XSD/WSDL contract dictates the proper response shape.

Never classify "every `RuntimeException` as `Client`" just for convenience. Software bugs, database errors, or dependency outages cannot be fixed by changing the payload; they should be reported safely as server errors.

### 5.1. Creating Application Exceptions with Internal Context

~~~java
package example.orders.domain;

public class InvalidOrderRequestException extends RuntimeException {
    public InvalidOrderRequestException(String message) {
        super(message);
    }
}
~~~

~~~java
package example.orders.domain;

public class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(String orderId) {
        super("Order not found: " + orderId);
    }
}
~~~

~~~java
package example.orders.domain;

public class PartnerServiceUnavailableException extends RuntimeException {
    public PartnerServiceUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

An exception's `getMessage()` might carry order IDs, internal URLs, or technical descriptions. **Never use arbitrary `ex.getMessage()` values directly as public `faultstring`s.** Keep message/cause for internal diagnostics, while SOAP faults returned to clients use approved messages or dedicated detail contracts.

## 6. Configuring the Resolver with Java and `@Bean`

Suppose a Spring Boot app uses `spring-boot-starter-web-services`, with `@EnableWs`, the SOAP servlet, and `@Endpoint` properly component-scanned. We register the resolver:

~~~java
package example.orders.ws;

import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;
import example.orders.domain.InvalidOrderRequestException;
import example.orders.domain.OrderNotFoundException;
import example.orders.domain.PartnerServiceUnavailableException;

@Configuration
public class OrderSoapFaultConfig {

    @Bean
    public SoapFaultMappingExceptionResolver orderFaultResolver() {
        SoapFaultMappingExceptionResolver resolver =
                new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();
        mappings.setProperty(
                InvalidOrderRequestException.class.getName(),
                "CLIENT,Invalid order request,en");
        mappings.setProperty(
                OrderNotFoundException.class.getName(),
                "CLIENT,Order not found,en");
        mappings.setProperty(
                PartnerServiceUnavailableException.class.getName(),
                "SERVER,Service temporarily unavailable,en");

        resolver.setExceptionMappings(mappings);

        SoapFaultDefinition fallback = new SoapFaultDefinition();
        fallback.setFaultCode(SoapFaultDefinition.SERVER);
        fallback.setFaultStringOrReason("Internal service error");
        resolver.setDefaultFault(fallback);

        resolver.setOrder(1);
        return resolver;
    }
}
~~~

**Explanation:**

1. `@Configuration` and `@Bean` register the resolver into the Spring application context.
2. `exceptionMappings` uses **fully qualified Java class names** as keys. `Class.getName()` prevents package typos during refactoring.
3. Mapping values in this example use **`FAULT_CODE,fault string,locale`**, a syntax supported by `SoapFaultMappingExceptionResolver` when parsing Fault definitions—for example `CLIENT,Invalid order request,en`.
4. `setDefaultFault(...)` sets a fallback Fault when no specific mapping matches.
5. `setOrder(1)` sets relative priority in the resolver chain; lower numbers normally take higher priority.

**SOAP version note:** this example illustrates SOAP 1.1-style configuration with `CLIENT`/`SERVER`. If the endpoint uses SOAP 1.2, verify that your Spring-WS/runtime fault code mapping emits standard `Sender`/`Receiver`. Never swap only `Content-Type` and expect Fault codes/Envelopes to align automatically.

**Library version note:** package/API names and Fault definition formats must match your Spring-WS version. This lesson uses common Spring-WS APIs; when upgrading versions, verify with compile/runtime tests and inspect actual SOAP Faults.

### 6.1. Default Configuration Must Never Leak Internal Exceptions

When no mapping matches, `defaultFault` can return:

~~~xml
<faultcode>soap:Server</faultcode>
<faultstring>Internal service error</faultstring>
~~~

This is an **excerpt of a SOAP 1.1 Fault**, not a complete XML response. Clients must never see `NullPointerException`, SQL queries, passwords, private keys, or internal file paths.

Remember too that **a default fault can mask programming bugs if logs/monitoring fail to classify root causes**. Preserve controlled stack traces in internal observability systems linked by correlation IDs, and alert on server faults instead of relying on vague fault strings.

### 6.2. Why Not Map All `Exception`s to `CLIENT`?

Dangerous example:

~~~java
// DO NOT DO THIS: every exception is reported as a client-side error.
mappings.setProperty(
        Exception.class.getName(),
        "CLIENT,Invalid request,en");
~~~

Database disconnects or XML signing bugs will be misreported as payload errors. Clients might endlessly tweak requests without fixing the cause, while server error metrics become inaccurate.

To handle unexpected errors, use `defaultFault` with a safe public message and log internal causes. Only declare explicit mappings for exceptions requiring distinct business messages.

## 7. Placing the Resolver in the Right Spring-WS Application Context

`SoapFaultMappingExceptionResolver` participates only when **the `MessageDispatcher` serving the request sees it via resolver registration**.

In simple Spring Boot apps, `@Configuration` under the `@SpringBootApplication` package is scanned automatically. In traditional WAR deployments, `MessageDispatcherServlet` may use its own child `WebApplicationContext` separate from the root context. A bean sitting in a different context may never be picked up by the active dispatcher.

Check step by step:

1. Does the SOAP URL hit the intended `MessageDispatcherServlet`?
2. Does the request map to the intended `@Endpoint`?
3. Is the resolver bean inside the Spring context used by the SOAP dispatcher?
4. Did an earlier resolver already handle the exception?
5. Did the failure occur inside the endpoint or earlier (XML parser, WS-Security interceptor, servlet/gateway)?

**Registering the right bean in the wrong context is equivalent to having no resolver at all** on live traffic.

## 8. Configuring via Spring XML in Legacy Applications

If a project uses Spring XML, the equivalent resolver can be declared as:

~~~xml
<bean id="orderFaultResolver"
      class="org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver">

    <property name="order" value="1"/>

    <property name="exceptionMappings">
        <props>
            <prop key="example.orders.domain.InvalidOrderRequestException">CLIENT,Invalid order request,en</prop>
            <prop key="example.orders.domain.OrderNotFoundException">CLIENT,Order not found,en</prop>
            <prop key="example.orders.domain.PartnerServiceUnavailableException">SERVER,Service temporarily unavailable,en</prop>
        </props>
    </property>
</bean>
~~~

This is a **fragment inside a complete Spring `<beans>` file**; application class package names must match the real project. Spring passes the `<prop>` entries as `Properties` for the resolver to parse. To match the Java config's fallback, configure an appropriate `defaultFault` or a clear trailing resolver.

Key distinctions:

- The XML `<bean>` creates a server-side resolver; it is **not** `<sws:interceptors>`.
- `EndpointExceptionResolver` and `EndpointInterceptor` are **two separate extension mechanisms**.
- When mixing Java configuration and XML in the same context, never accidentally register two resolvers with overlapping policies; verify ordering and runtime behavior.

### 8.1. Do Not Confuse `WsConfigurer.addInterceptors(...)` with Exception Resolvers

`WsConfigurer.addInterceptors(List<EndpointInterceptor>)` registers **interceptors** like `PayloadValidatingInterceptor` or tracing interceptors. Do not add `SoapFaultMappingExceptionResolver` to that list: it belongs to **`EndpointExceptionResolver`**, not `EndpointInterceptor`.

Normally, resolvers are wired into Spring-WS via bean lookup in the dispatcher context. If an application builds a custom `MessageDispatcher` or overrides infrastructure beans, confirm the active resolver list and ordering there.

## 9. Exception Class Mapping, Inheritance, and Mapping Collisions

One exception class can extend another. The snippet below is an **alternative variant** to section 5.1's `InvalidOrderRequestException`—do not declare two classes with the same name in the same project:

~~~java
public class OrderDomainException extends RuntimeException {
    public OrderDomainException(String message) {
        super(message);
    }
}

public class InvalidOrderRequestException extends OrderDomainException {
    public InvalidOrderRequestException(String message) {
        super(message);
    }
}
~~~

Suppose the mapping table contains:

~~~text
OrderDomainException          -> CLIENT,Order business error,en
InvalidOrderRequestException -> CLIENT,Invalid order request,en
~~~

An `InvalidOrderRequestException` matches both the subclass entry and the superclass entry under the resolver's matching logic. Spring-WS resolves mappings across exception class hierarchies; **how ties or multiple matching entries resolve must be verified on your version** rather than assuming `Properties` insertion order decides.

### 9.1. Hierarchy Design Practices

- Use **specific** classes for business errors needing distinct Fault strings/details.
- Use a parent class when errors genuinely share **the same public disclosure policy**.
- Avoid overly broad mappings like `RuntimeException` that disguise server bugs as client errors.
- Avoid deriving error codes by calling `contains("not found")` on exception messages; messages can change or be localized.
- Test subclasses that lack explicit mappings.
- Whenever moving packages or renaming exception classes, update the mapping table; `.class.getName()` in Java config refactors far more reliably than hardcoded XML strings.

**Note:** exception-class mapping is a **server-side** Java detail. SOAP partners never see those Java classes; they see Fault XML and contracted public error codes.

## 10. Multiple Active Resolvers and Priority Handling

An application may simultaneously run:

- `SoapFaultMappingExceptionResolver`: class-based mapping.
- `SoapFaultAnnotationExceptionResolver`: `@SoapFault` annotation-based mapping on exception classes.
- A custom resolver generating fault details or handling a specialized error group.
- Default resolvers or resolvers registered by integrated libraries.

When an exception occurs, Spring-WS walks the **resolver chain** according to configuration and priority order; once a resolver handles the exception, subsequent resolvers no longer run for it.

~~~mermaid
flowchart TD
    A["Endpoint throws Exception"] --> B["Resolver A: high priority"]
    B --> C{"Can A handle it?"}
    C -- "Yes" --> D["SOAP Fault / response per A"]
    C -- "No" --> E["Resolver B"]
    E --> F{"Can B handle it?"}
    F -- "Yes" --> G["SOAP Fault / response per B"]
    F -- "No" --> H["Fallback / default handling"]
~~~

`setOrder(...)` controls priority. **Lower numbers have higher priority** under standard Spring ordering. Yet ordering alone fails if a resolver defines an **overly broad `defaultFault`**:

~~~text
Resolver A:
  defaultFault = SERVER
  order = 0

Resolver B:
  specific mapping for InvalidOrderRequestException
  order = 10
~~~

If A handles every error via `defaultFault` first, B may **never see** `InvalidOrderRequestException`. Consequently, clients receive `Server` instead of the intended input fault.

**Rule:** place specialized mappings and detail-writing resolvers explicitly first; place fallbacks last or scope them carefully. Test unmapped exceptions to verify the fallback works without shadowing specialized errors.

### 10.1. When to Choose the `@SoapFault` Annotation?

Spring-WS supports annotating exception classes via `SoapFaultAnnotationExceptionResolver`:

~~~java
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
        faultCode = FaultCode.CLIENT,
        faultStringOrReason = "Invalid order request")
public class InvalidOrderRequestException extends RuntimeException {
    public InvalidOrderRequestException(String message) {
        super(message);
    }
}
~~~

This example presents **an alternative strategy**. If the same exception could be handled by both an annotation resolver and a mapping resolver, set clear precedence and policy ownership; never assume annotations automatically "win" over mapping tables.

| Need | Approach |
| --- | --- |
| Centralize all mappings in configuration | `SoapFaultMappingExceptionResolver` |
| Keep Fault policy right beside the exception class | `@SoapFault` + annotation resolver |
| Emit custom structured XML Fault details | Custom resolver or appropriate extension point |
| Safe fallback for unexpected failures | A trailing resolver or carefully scoped default fault |

Do not choose annotations or properties merely for fewer lines of code; weigh contract governance, versioning, and how operations teams audit error policies.

## 11. Connecting `@Endpoint` to the Resolver: An End-to-End Flow

Suppose XSD/WSDL publishes global element `GetOrderRequest`:

~~~xml
<xs:element name="GetOrderRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
~~~

The example schema assumes `targetNamespace="urn:example:orders:v1"` and `elementFormDefault="qualified"`. The client sends SOAP 1.1:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-9999</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

An illustrative endpoint:

~~~java
package example.orders.ws;

import javax.xml.transform.Source;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.transform.StringSource;
import example.orders.domain.OrderNotFoundException;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Element request) {
        NodeList nodes =
                request.getElementsByTagNameNS(NS, "orderId");
        if (nodes.getLength() != 1) {
            throw new IllegalArgumentException("Missing orderId");
        }

        String orderId = nodes.item(0).getTextContent();
        if ("ORD-9999".equals(orderId)) {
            throw new OrderNotFoundException(orderId);
        }

        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>FOUND</o:status>" +
                "</o:GetOrderResponse>");
    }
}
~~~

**Example limitations:** this code deliberately simulates `ORD-9999` missing, uses no database, does not implement full XSD/WSDL responses, omits authentication/authorization, and does not reflect production logic. In real apps, validate XML against XSD, bind data via JAXB or hardened parsers, and delegate to business services.

When the endpoint throws `OrderNotFoundException`, section 6's registered resolver picks:

~~~text
OrderNotFoundException
    ↓ exceptionMappings
CLIENT,Order not found,en
    ↓ SoapFaultDefinition
SOAP 1.1 Fault Client / "Order not found"
~~~

Partners **do not receive** a Java `OrderNotFoundException` object. They receive Fault XML. If the contract specifies returning `GetOrderResponse` with `NOT_FOUND` instead of a Fault, implement the endpoint to match that contract rather than throwing blindly.

### 11.1. Multiple Operations Behind One HTTP URL

Suppose `GetOrderRequest` and `CancelOrderRequest` both POST to `/ws/orders`. Spring-WS selects the method via `@PayloadRoot` or another registered strategy. Resolvers only run on the exception path after dispatch; **never use `SoapFaultMappingExceptionResolver` to replace `EndpointMapping`**.

If the namespace changes from `urn:example:orders:v1` to `...:v2` while the endpoint declares only v1, requests fail during mapping **before `OrderNotFoundException` logic can run**.

## 12. Limits of Simple Mapping: Structured SOAP Fault Details

The core feature of `SoapFaultMappingExceptionResolver` is selecting a **Fault definition** from an exception: fault code, description string, locale, and fallback. Yet many integrations require an XML `detail` with a stable error code:

~~~xml
<detail>
    <err:OrderError xmlns:err="urn:example:orders:fault:v1">
        <err:code>ORDER_NOT_FOUND</err:code>
        <err:correlationId>REQ-2048</err:correlationId>
    </err:OrderError>
</detail>
~~~

Achieving that structure requires a **Fault detail customization mechanism** and a matching XML contract. A mapping string such as:

~~~properties
example.orders.domain.OrderNotFoundException=CLIENT,Order not found,en
~~~

**does not automatically create** `err:OrderError`, `err:code`, or `err:correlationId`. When clients generate code from WSDL and expect typed faults, `faultstring` alone is insufficient.

### 12.1. Example XSD Defining Fault Details

A dedicated error schema file with its own namespace, e.g., `xsd/order-fault.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:fault:v1"
           xmlns:err="urn:example:orders:fault:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderErrorCodeType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="ORDER_ID_INVALID"/>
            <xs:enumeration value="ORDER_NOT_FOUND"/>
            <xs:enumeration value="ORDER_STATE_CONFLICT"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="OrderError">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code"
                            type="err:OrderErrorCodeType"/>
                <xs:element name="correlationId"
                            type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Advantages:

- Clients handle `ORDER_NOT_FOUND` reliably instead of matching English fault strings.
- `correlationId` supports log tracing without exposing system internals.
- XSD locks down the detail namespace and data types.
- When adding error codes, impact on older clients can be assessed under versioning rules.

Yet this detail XML **is not auto-generated by `DefaultWsdl11Definition` or simple mapping resolvers**. For partners to generate typed fault exceptions from WSDL, publish the fault structure properly in WSDL and test with real client codegen tools.

### 12.2. WSDL 1.1 Fault Messages Are Not Just Java Exception Names

In WSDL 1.1, an operation can declare `wsdl:fault` linked to a `wsdl:message` for the fault; the matching SOAP binding typically requires `soap:fault`. An **incomplete** illustrative fragment:

~~~xml
<wsdl:message name="OrderNotFoundFaultMessage">
    <wsdl:part name="fault" element="err:OrderError"/>
</wsdl:message>

<wsdl:portType name="OrdersPort">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
        <wsdl:fault name="OrderNotFoundFault"
                    message="tns:OrderNotFoundFaultMessage"/>
    </wsdl:operation>
</wsdl:portType>
~~~

This fragment assumes `wsdl:definitions` declares `wsdl`, `tns`, and `err`, imports the fault XSD, and defines `GetOrderInput`/`GetOrderOutput` messages. The binding and `service/port` must also be declared completely.

**Key point:** Java `OrderNotFoundException` and `wsdl:fault name="OrderNotFoundFault"` do not link automatically simply by sharing intent. You must write/verify the mechanism creating `detail` with the right QName and structure the WSDL so clients recognize it as a structured fault.

### 12.3. Customizing Faults Instead of Returning Free-Form Messages

In supported Spring-WS versions, the SOAP resolver base class provides an extension point such as `customizeFault(Object endpoint, Exception ex, SoapFault fault)` to enrich the Fault after selecting the base definition.

**Conceptual sketch**, not a complete implementation:

~~~java
// Inside a custom resolver matching your Spring-WS version:
@Override
protected void customizeFault(
        Object endpoint, Exception ex, SoapFault fault) {

    if (ex instanceof OrderNotFoundException) {
        SoapFaultDetail detail = fault.addFaultDetail();

        // Build detail XML with QName
        // {urn:example:orders:fault:v1}OrderError,
        // containing err:code and correlationId.
        // Data must be escaped/serialized via safe XML APIs.
    }
}
~~~

This deliberately shows only **the extension point and data responsibilities**. Specific `SoapFaultDetail`/`SoapFaultDetailElement` APIs and detail XML writing must be implemented, imported, and tested against your Spring-WS version; do not treat the comments above as a runnable typed-fault generator.

When implementing:

1. Output only **published** error codes/fields.
2. Never inject untrusted exception messages as raw XML.
3. Build detail using namespace-aware XML APIs, JAXB, or safe transformations.
4. Verify QName and detail structure with XSD tests.
5. Test SOAP 1.1 and SOAP 1.2 separately if the service supports both.
6. Verify signed parts if WS-Security applies to error messages.

## 13. Do Validation and Interceptors Flow Automatically Into This Resolver?

This is a common misconception: `SoapFaultMappingExceptionResolver` resolves **exceptions passed by the dispatcher into the resolver chain**. Spring-WS has several error sources with different handling paths.

### 13.1. `PayloadValidatingInterceptor`

When registered, `PayloadValidatingInterceptor` checks payloads against XSD. On schema-invalid XML, it can **handle validation failures itself and emit a SOAP Fault per its configuration**, rather than throwing your mapped `InvalidOrderRequestException`.

Therefore **you cannot assume**:

~~~text
XSD invalid
  -> InvalidOrderRequestException
  -> SoapFaultMappingExceptionResolver
~~~

always happens. To apply the same error contract to validation errors, inspect and customize the validator/dispatcher error flow for your framework version.

### 13.2. Interceptors Halting Processing Intentionally

An `EndpointInterceptor.handleRequest(...)` can return `false` to prevent calling the endpoint. Returning `false` **does not mean an exception was thrown** or a Fault detail was created. If the interceptor builds a SOAP Fault itself, exception-class mapping resolvers may not participate at all.

Likewise, WS-Security errors may arise in the security interceptor, SOAP processor, or transport; inspect the policy and actual Fault mechanism. Never force token, certificate, or signature errors into `OrderNotFoundException` just to reuse a resolver.

### 13.3. JAXB and Marshal/Unmarshal Errors

JAXB failures while binding requests/responses can happen in the adapter, endpoint, or marshaller, throwing Spring OXM/JAXB exceptions. Some reach the resolver chain; others fail earlier or in another layer.

To map OXM errors into clean Faults:

- Identify the exact runtime exception classes.
- Never blame every JAXB failure on the client; **server response marshalling** failures are the server's responsibility.
- Never put full input XML or JAXB stack traces into Faults.
- Test malformed XML, XSD violations, unmarshalling, and response marshalling separately.

## 14. Relationship with SOAP Clients and `WebServiceTemplate`

On the client side, a SOAP Fault is handled differently from a normal JAXB response. Spring-WS clients typically use `WebServiceTemplate` to send requests and may throw **`SoapFaultClientException`** when the server returns a SOAP Fault.

~~~java
import org.springframework.ws.soap.client.SoapFaultClientException;

try {
    Object response =
            webServiceTemplate.marshalSendAndReceive(request);
    // Process successful business response.
} catch (SoapFaultClientException ex) {
    javax.xml.namespace.QName faultCode = ex.getFaultCode();
    String reason = ex.getFaultStringOrReason();

    // Classify using fault code and contracted detail when present.
    // Never show raw reasons directly to end users.
}
~~~

`webServiceTemplate` and `request` are application-configured objects. This illustrates SOAP fault handling on the client; a real setup also configures endpoint URL, JAXB marshaller/unmarshaller, SOAP version, timeouts, TLS, and WS-Security.

**Important:** `SoapFaultClientException` is a **client-side exception raised upon receiving a Fault**, not a domain exception the server must throw. The server may throw `OrderNotFoundException`, while the client only sees the contracted SOAP Fault.

### 14.1. Do Not Use `faultstring` as the Sole Machine-Readable API

Fault reasons may be localized, reworded, or redacted. Clients should rely on **structured error codes and detail QNames** if contracted, using Fault reasons only for bounded display/diagnostics.

Example client policy:

| Fault code / detail | Appropriate client action |
| --- | --- |
| `ORDER_ID_INVALID` | Report invalid input data; do not resend identical request |
| `ORDER_NOT_FOUND` | Display or update state per contract |
| `ORDER_STATE_CONFLICT` | Prompt state refresh; do not retry blindly |
| Transient server error | Consider bounded retries per policy |
| Unrecognized SOAP Fault | Log correlation ID, report compatibility error |

**A `Server` Fault code does not guarantee retries are safe.** For side-effecting operations, the server may have committed a transaction before failing to build the response. Clients need idempotency keys, reconciliation queries, or contracted retry rules.

### 14.2. Beware Non-SOAP HTTP Errors on the Client

~~~text
HTTP 502 + HTML response
     ≠ SOAP Fault

TLS handshake exception
     ≠ SOAP Fault

HTTP read timeout before receiving full body
     ≠ Verified SOAP Fault
~~~

Do not catch every exception from `WebServiceTemplate` and treat it as a SOAP `Server` code. Separate transport/I/O failures, HTTP/proxy errors, SOAP Faults, and unmarshalling errors.

## 15. Security Policy for SOAP Faults

Public errors are an **information-disclosure surface**: clients can deliberately send bad payloads to probe the backend. Exception-class mappings require an explicit security policy.

### 15.1. Do Not Disclose Implementation

Avoid Faults like:

~~~xml
<faultstring>
    java.sql.SQLException: password authentication failed
    at com.internal.payment.DatabaseClient:207
</faultstring>
~~~

This is an example of **unsafe content**. It reveals technologies, package names, and failure details; exception messages can also contain PII or access credentials.

Replace with:

~~~xml
<faultstring>Internal service error</faultstring>
~~~

and write the cause to access-restricted internal logs linked by correlation ID.

### 15.2. Do Not Trust Exception Messages or Request Data

If `OrderNotFoundException` builds `"Order not found: " + orderId`, never blindly echo arbitrary caller-supplied `orderId` values into Fault detail. Input may be oversized, contain special characters, or carry PII. Whenever echoing identifiers, escape properly, bound length, and check authorization to view that information.

### 15.3. WS-Security and SOAP Faults

In WS-Security deployments, policy may require signing or protecting parts of **SOAP responses and Faults**. Therefore:

- Never mutate a Fault after signing in a way that breaks integrity.
- Check whether security interceptors process the Fault path.
- Never disclose keys, tokens, internal certificates, or auth internals in `detail`.
- Verify WS-Security Headers and Faults separately per SOAP version.

TLS/mTLS protects the transport channel; it does not make Fault detail contracts, SOAP signatures, or business error codes correct on its own.

### 15.4. Limit Work Happening Before the Resolver

An unhardened XML parser can fetch external entities **before the endpoint ever throws an exception**. Thus XSD validation, XXE prevention, resource limits, and SOAP security are distinct defense layers. Resolvers are not a cure-all for malicious XML payloads.

## 16. Testing `SoapFaultMappingExceptionResolver`

To prove the resolver works, route messages through a real Spring-WS context containing `EndpointMapping`, `EndpointAdapter`, and the resolver—rather than calling Java methods directly.

### 16.1. Mandatory Test Cases

| Test case | What to verify |
| --- | --- |
| Valid request, business succeeds | XSD-valid response, no SOAP Fault |
| Endpoint throws `InvalidOrderRequestException` | Client/sender SOAP Fault with chosen reason |
| Endpoint throws `OrderNotFoundException` | Dedicated mapping applied; does not hit fallback |
| Endpoint throws `PartnerServiceUnavailableException` | Server/receiver SOAP Fault, partner endpoint hidden |
| Unmapped internal exception | Safe `defaultFault`; internal log has correlation ID |
| Subclass of mapped exception | Hierarchy mapping selects expected entry |
| Two resolvers with different orders | Fallback resolver never shadows specialized mappings |
| Wrong root QName | Distinguishes endpoint mapping error from domain exception |
| Invalid XSD, valid root | Validation interceptor fires; do not assume domain resolver runs |
| Interceptor returns `false` | Endpoint skipped; error response matches policy |
| Fault detail XML | QName, order, error code, namespace, and XSD match contract |
| SOAP 1.1 vs. SOAP 1.2 | Fault Code/Reason/Detail and HTTP binding accurate |
| `WebServiceTemplate` client | SOAP Fault branch handled separately from success response |
| HTTP 502/HTML or TLS failure | Not misclassified as domain SOAP Fault |
| Fault response containing sensitive data | No stack trace, key/token, or PII leaked |

### 16.2. Using `MockWebServiceClient` for SOAP Handlers

A Spring-WS mock test can send a QName-valid request causing the endpoint to throw `OrderNotFoundException`:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

class OrderSoapFaultTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void notFoundIsMappedToClientFault() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(applicationContext);

        String request =
                "<o:GetOrderRequest " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:orderId>ORD-9999</o:orderId>" +
                "</o:GetOrderRequest>";

        client.sendRequest(withPayload(new StringSource(request)))
              .andExpect(clientOrSenderFault());
    }
}
~~~

This is a **test template**, assuming the Spring test context is initialized with the endpoint and resolver; `@Autowired` alone does not boot the Spring test runner. With Spring Boot, configure `@SpringBootTest` and compatible Spring-WS test dependencies. Matchers can vary across versions; verify `ResponseMatchers` APIs when building.

For stricter tests, beyond checking Fault type, assert:

- **Exact** Fault reason per contract.
- Absence of `GetOrderResponse` in error cases.
- Fault detail if defined in the contract.
- Resolver precedence took effect; no unintended fallback ran.
- Zero stack traces or sensitive data inside the SOAP Envelope.

A test asserting only Fault category **does not prove** the right exception mapping was chosen when multiple exceptions yield `Client`. Write separate tests per exception asserting distinct reasons/details.

### 16.3. Branch Testing with a Stubbed Service

In tests, stub the business service to simulate scenarios:

~~~text
OrderService.findById("ORD-1001") → FOUND result
OrderService.findById("ORD-9999") → OrderNotFoundException
OrderService.findById("ORD-0000") → PartnerServiceUnavailableException
OrderService.findById("ORD-8888") → Internal RuntimeException
~~~

Crucially, inputs must still have an **XSD-valid SOAP Body**. If a test sends schema-invalid XML, the validation interceptor blocks it early and your domain exception resolver never runs.

### 16.4. Real HTTP(S) Testing Beyond Mocks

`MockWebServiceClient` tests Spring-WS handlers/resolvers in-context, yet does not fully verify Servlet mappings, gateways, TLS, `Content-Type`, or live HTTP status codes.

For SOAP 1.1, an HTTP request might look like:

~~~http
POST /ws/orders HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: ""
~~~

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-9999</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

This assumes the WSDL operation/binding allows an empty action; against real WSDLs, send the published action. Inspect the full HTTP response, `Content-Type`, Envelope namespace, Fault code/reason, detail, and correlation ID. For SOAP 1.2, repeat with the matching binding and media type—never just swap namespaces.

## 17. Troubleshooting Common Configuration Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Endpoint throws yet client sees default Fault | Resolver unregistered or shadowed by earlier resolver | Inspect context and full chain `order` |
| Class mapping does not fire | Wrong package name, different subclass, invalid `Properties` value | Verify runtime class and mapping config |
| Every exception becomes `SERVER` | Resolver with `defaultFault` has too high priority | Put specialized mappings first; test fallback |
| Database error reported as `Client` | Overly broad mapping like `Exception -> CLIENT` | Narrow mapping, keep server fallback |
| SOAP Fault lacks `err:OrderError` | Resolver sets only code/reason without detail customization | Design XSD/WSDL fault and detail writer |
| Java client misses typed fault exception | WSDL missing `wsdl:fault` or mismatched detail QName | Inspect WSDL, XSD, and actual XML |
| SOAP 1.2 Fault looks malformed | Mismatched `SoapMessageFactory`/binding/version | Check SOAP 1.2, HTTP media type, and Fault codes |
| XSD-invalid request skips domain resolver | Validator rejects prior to endpoint | Test validation interceptor separately |
| `@ControllerAdvice` error handler never runs | Running Spring-WS, not Spring MVC | Use `EndpointExceptionResolver` |
| Exception thrown by `ClientInterceptor` ignored by server resolver | Failure happened on client side or transport | Locate where exception originated |
| Fault contains SQL message/stack trace | Uncontrolled `ex.getMessage()` exposed | Map static public reasons; log internally |
| HTTP 500 from gateway with no SOAP Fault | Server/gateway returned HTML or non-SOAP body | Inspect `Content-Type` and HTTP response |
| Fault works in mock yet fails through proxy | Different SOAP servlet/version config or proxy rewrite | Run end-to-end transport tests |
| Client retries create duplicate records | Missing error classification and transaction state awareness | Domain idempotency/reconciliation |

### 17.1. Outside-In Debugging Workflow

1. **Verify URL:** does `soap:address` in WSDL point to the right Servlet/gateway?
2. **Verify SOAP version:** do Envelope and HTTP media type match the binding?
3. **Verify QName:** does the SOAP Body root map to an endpoint?
4. **Verify exception:** which exact Java class is thrown, and is it wrapped?
5. **Verify resolver chain:** which resolvers exist, in what order, and is there an overly broad fallback?
6. **Verify mapping value:** are the exception class name and Fault definition valid?
7. **Verify Fault XML:** do Code/Reason/Detail use the right namespaces and SOAP version?
8. **Verify security:** is any interceptor blocking requests or mutating Faults before sending?
9. **Verify client:** did the client actually receive a SOAP Fault or an HTTP/TLS error?
10. **Verify contract:** is the Fault detail defined in XSD/WSDL and generated properly by clients?

Never change URL, XSD, resolver order, and WS-Security policy all at once. Fix one input request and inspect layer by layer to isolate the root cause.

## 18. Case Study: Mis-Mapped Payment Errors

A payment system receives `CreatePaymentRequest` and calls a bank API. Exceptions:

~~~text
PaymentValidationException      → missing required data
InsufficientBalanceException    → insufficient balance
BankTimeoutException            → bank unresponsive
IllegalStateException           → programming bug or unexpected state
~~~

The dev team configures two resolvers:

~~~text
Resolver A (order=0):
  defaultFault = CLIENT,Invalid request

Resolver B (order=10):
  PaymentValidationException   -> CLIENT,Invalid payment
  InsufficientBalanceException -> CLIENT,Insufficient balance
  BankTimeoutException         -> SERVER,Service unavailable
~~~

Clients always see `Invalid request`, even when the bank times out.

**Questions:**

1. Why are the mappings in Resolver B never used?
2. Should `defaultFault=CLIENT` stay on Resolver A?
3. Does `BankTimeoutException` prove the transaction was never executed?
4. How can clients distinguish `InsufficientBalanceException` from validation errors without matching English strings?
5. If a WS-Security interceptor rejects a signature before the endpoint, should Resolver B be expected to handle business service exceptions?
6. If an unknown `IllegalStateException` occurs, what should the public Fault contain?

**Suggested Answers:**

1. Resolver A has higher priority and a broad fallback, terminating the chain before B ever sees exceptions.
2. **No**, never use a Client Fault as a catch-all fallback for system errors; put specialized mappings first and a safe Server fallback at the end.
3. **No.** The bank may have processed the payment before the response was lost; use idempotency keys and reconciliation queries.
4. Use structured error codes inside SOAP Fault detail published in XSD/WSDL, such as `INSUFFICIENT_BALANCE`.
5. **No.** Interceptor/security failures follow their own path before endpoints or business exceptions exist.
6. A generic public Fault such as `Internal service error` paired with a non-sensitive correlation ID; keep stack traces and causes in protected logs.

### 18.1. Hands-On Improvement Exercise

Redesign the setup with:

- A clear set of domain exceptions.
- A `SoapFaultMappingExceptionResolver` for known domain errors without a broad `Exception → CLIENT` mapping.
- A safe **server error** fallback at the right priority.
- A `PaymentError` XSD with `code`, `correlationId`, and a WSDL fault contract when clients expect typed faults.
- Tests for both SOAP 1.1 and SOAP 1.2 if both bindings are supported.
- Separate test paths for domain mappings, schema validation, security failures, timeouts, HTTP gateway errors, and retry/idempotency.

**Success criteria:** every known exception produces the policy-compliant public Fault, unknown errors leak zero data, resolvers never shadow specialized mappings, and clients never depend on Java exception names.

## 19. Production Readiness Checklist

Before publishing the SOAP service to partners, verify:

1. **Contract-first:** XSD/WSDL describes operations, payloads, and required fault details.
2. **Exception taxonomy:** separates bad inputs, business rules, system failures, and security errors.
3. **Resolver registration:** bean sits inside `MessageDispatcher`'s exact application context.
4. **Accurate mapping:** uses stable exception class names rather than parsing free-form error messages.
5. **Resolver ordering:** specialized mappings are never shadowed by broad default faults.
6. **Fault code:** SOAP 1.1 Client/Server and SOAP 1.2 Sender/Receiver tested per binding.
7. **Fault reason:** public messages are stable and leak zero stack traces or secrets.
8. **Fault detail:** QName, namespace, data types, and WSDL typed faults tested if used.
9. **XSD validation:** payload errors are not confused with endpoint domain exceptions.
10. **WS-Security/TLS:** signatures, headers, certificates, and transport errors handled at their proper layers.
11. **SOAP client:** distinguishes `SoapFaultClientException`, JAXB errors, HTTP/proxy failures, and timeouts.
12. **Retry policy:** retries only when allowed, with idempotency/reconciliation for writes.
13. **Observability:** correlation IDs, operation QNames, fault codes, and masked internal metrics.
14. **Compatibility:** tested with Java clients and at least one other implementation when contracted.
15. **Regression:** Fault tests re-run whenever exception hierarchies, mappings, XSD/WSDL, or Spring-WS versions change.

## 20. Takeaways

- **`SoapFaultMappingExceptionResolver`** maps **Java exception classes → SOAP Fault definitions** in Spring-WS servers; it is not a handler for all HTTP exceptions.
- **`setExceptionMappings(Properties)`** holds per-class rules; **`setDefaultFault(...)`** supplies a fallback without shadowing specialized mappings.
- **`setOrder(...)`** controls precedence among multiple `EndpointExceptionResolver`s; a broad fallback placed too early hijacks error handling.
- **SOAP 1.1** uses `faultcode`/`faultstring`/`detail`, whereas **SOAP 1.2** uses `Code`/`Reason`/`Detail`. Never mix structures or HTTP bindings between versions.
- **Simple mappings primarily set Fault code and reason**; **typed Fault details** require XSD/WSDL design plus contract-compliant XML detail generation.
- **`PayloadValidatingInterceptor`, WS-Security, XML parsers, and JAXB** have separate error paths; not every error flows through endpoint exception resolvers.
- **On the client side**, SOAP Faults surface via `SoapFaultClientException`, distinct from successful JAXB responses and HTTP/TLS/timeout errors.
- **Never return raw `ex.getMessage()` or stack traces** to partners; log internally under access control and emit stable error codes.
- **Never retry blindly** solely on Server Faults or timeouts; side-effecting operations require idempotency and reconciliation.
- **Test the entire SOAP contract**, including exception mappings, Fault XML, resolver order, XSD/WSDL, WS-Security, and cross-platform interoperability for reliable enterprise integration.
