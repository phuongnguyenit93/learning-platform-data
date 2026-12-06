# Customizing Resolvers and Precedence Order Across Multiple Resolvers

## 1. The Problem to Solve in a SOAP Server

In a **contract-first** **Spring Web Services (Spring-WS)** service, XSD/WSDL is the contract between the SOAP provider and consumers. Java endpoints can encounter many error types: invalid order-cancellation rules, missing orders, partner timeouts, or internal failures. The server must translate errors into **SOAP Faults** matching the right SOAP version, stable over time, and leaking zero sensitive details.

An application may simultaneously register:

- `SoapFaultMappingExceptionResolver` to map exception classes to SOAP Fault codes and reasons.
- `SoapFaultAnnotationExceptionResolver` to read `@SoapFault` metadata.
- A custom resolver to build a `detail` element with an XSD/WSDL-compliant QName and structure.
- A fallback resolver to return a generic server fault for unclassified exceptions.

**When multiple resolvers can handle the same exception, their execution order decides the outcome.** Placing a catch-all fallback first prevents business or annotation resolvers from ever running; clients receive a generic fault and lose the published error code.

This lesson shows how to design a clearly ordered resolver set, customize Fault Detail, and test precedence. The running example is the `CancelOrder` operation in XML namespace `https://example.org/orders/v1`. That URI illustrates a contract QName, **not a live HTTP endpoint**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish Java exceptions, SOAP Faults, HTTP statuses, and WSDL typed Fault Details.
2. Understand the `EndpointExceptionResolver.resolveException(...)` contract and sequential `Ordered` processing.
3. Combine `SoapFaultMappingExceptionResolver`, `SoapFaultAnnotationExceptionResolver`, and custom resolvers deliberately.
4. Customize SOAP Fault codes/reasons/details without leaking internal exception messages.
5. Place specialized resolvers first and fallbacks last, avoiding overlapping mappings.
6. Distinguish SOAP 1.1 `Client/Server` from SOAP 1.2 `Sender/Receiver`.
7. Recognize that parsing, XSD, or WS-Security failures may **not** pass through the endpoint exception resolver chain.
8. Write tests for precedence, JAXB/XML detail, SOAP Faults, and independent-client interoperability.

## 2. A SOAP Fault Is a Standardized XML Structure, Not a Stack Trace

Java exceptions represent failures inside the JVM. A SOAP Fault is an on-the-wire message conforming to the agreed SOAP version.

### 2.1. SOAP 1.1 Example

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Order cancellation was rejected</faultstring>
      <detail>
        <ord:BusinessFault>ORDER_ALREADY_CANCELLED</ord:BusinessFault>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

| SOAP 1.1 Part | Role |
|---|---|
| `faultcode` | Protocol error classification such as `Client`, `Server`, `VersionMismatch`, `MustUnderstand` |
| `faultstring` | Safe error description for consumers; never a stack trace |
| `faultactor` | Identifies the faulting actor where applicable |
| `detail` | Structured application information; can be bound to XSD/WSDL |

In the example, `ORDER_ALREADY_CANCELLED` is a stable **business error code**. It should never be replaced with raw Java messages or SQL text.

### 2.2. SOAP 1.2 Example

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="https://example.org/orders/v1">
  <env:Body>
    <env:Fault>
      <env:Code><env:Value>env:Sender</env:Value></env:Code>
      <env:Reason>
        <env:Text xml:lang="en">
          Order cancellation was rejected
        </env:Text>
      </env:Reason>
      <env:Detail>
        <ord:BusinessFault>ORDER_ALREADY_CANCELLED</ord:BusinessFault>
      </env:Detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
```

SOAP 1.2 uses `Code/Value`, `Reason/Text`, and `Detail`; `Sender`/`Receiver` replace `Client`/`Server`. SOAP 1.1 and 1.2 differ by more than one word in the fault code: Envelope namespaces, media types, HTTP bindings, SOAP actions, and fault structures must all align with the WSDL.

**Never concatenate SOAP 1.1 XML manually and emit it from a SOAP 1.2 service.** Use Spring-WS's `SoapMessage` and `SoapFault` APIs so the framework builds messages for the active SOAP version.

### 2.3. HTTP Status Alone Is Not Enough to Classify Faults

In SOAP over HTTP, a SOAP processing fault commonly pairs with HTTP 500, yet never invert that to assume **every** HTTP 500 is a SOAP Fault: a reverse proxy may emit HTML, upstream may drop connections, or TLS handshakes may fail prior to HTTP.

Likewise, never invent a rule like "every business fault must return HTTP 400" without checking SOAP version and binding rules. Clients must inspect SOAP Fault codes and Details while handling HTTP transport errors **separately**.

## 3. Where Does `EndpointExceptionResolver` Sit in the Pipeline?

Conceptual flow:

```mermaid
flowchart TD
    A["HTTP SOAP request"] --> B["MessageDispatcherServlet"]
    B --> C["MessageDispatcher"]
    C --> D["EndpointMapping locates handler"]
    D --> E["EndpointInterceptor / EndpointAdapter"]
    E --> F["Java @Endpoint method"]
    F --> G{"Exception thrown?"}
    G -->|No| S["SOAP response"]
    G -->|Yes| R1["EndpointExceptionResolver #1"]
    R1 --> Q1{"Handled?"}
    Q1 -->|Yes| FA["SOAP Fault response"]
    Q1 -->|No| R2["EndpointExceptionResolver #2"]
    R2 --> Q2{"Handled?"}
    Q2 -->|Yes| FA
    Q2 -->|No| RN["Next resolver / unhandled"]
```

This is an intent diagram. Some exceptions arise while the framework handles an endpoint, while others occur **before any endpoint is chosen**. Never assume parser errors or TLS errors travel down this exact path.

### 3.1. Resolver Contract

Spring-WS's API looks like:

```java
boolean resolveException(
    MessageContext messageContext,
    Object endpoint,
    Exception exception
);
```

- Returns `true`: the resolver handled this exception; trailing resolvers **do not receive** it.
- Returns `false`: the resolver did not handle it; the dispatcher may try the next resolver.
- Resolver throws while building a Fault: fault creation itself failed; do not assume a fallback can magically fix everything.

**Ordering matters most when two resolvers match overlapping conditions.** The first resolver to return handled determines the Fault response.

### 3.2. `Ordered`: Smaller Numbers Run First

Resolvers extending `AbstractEndpointExceptionResolver` support order configuration, e.g.:

```java
resolver.setOrder(100);
```

Convention:

```text
order=0                    Business resolver
order=100                  Annotation resolver
order=200                  Integration resolver
order=LOWEST_PRECEDENCE    Safe fallback
```

**Smaller** numbers are evaluated **first**. Never leave two resolvers with identical order relying on component-scan or bean-name order—that is not a reliable way to protect a WSDL fault contract. In your actual app, confirm resolver beans are loaded and ordered by the dispatcher on your Spring-WS version.

You may see `@Order` or `Ordered` across Spring; when a resolver offers `setOrder(...)`, calling the explicit setter makes configuration easy to audit and test.

### 3.3. What Does Having a `defaultFault` Mean?

A mapping resolver that does not recognize an exception and has **no** fallback lets subsequent resolvers inspect it. By contrast, a resolver with `defaultFault` handles exceptions outside its explicit mapping table as well.

Bad example:

```text
order=0:    MappingResolver + defaultFault=SERVER
order=100:  AnnotationResolver
order=200:  PartnerResolver
```

Because the resolver at order 0 applies its default Fault to unmapped exceptions, the two later resolvers may **never be consulted**. Therefore, **always put catch-alls last**.

## 4. Classify Errors Before Setting Precedence

Clean design begins with an error taxonomy, not resolver code.

| Category | Example exception | Desired Fault | Who owns it? |
|---|---|---|---|
| Known business error | `OrderRuleViolation` | Sender/Client + typed `BusinessFault` | Domain → SOAP adapter |
| Intentional API contract rejection | `UnsupportedContractVersionException` | Sender/Client with public reason | SOAP boundary |
| Upstream partner unavailable | `PartnerUnavailableException` | Generic Receiver/Server, URL hidden | Integration adapter |
| Unknown internal error | `IllegalStateException`, `NullPointerException` | Generic Receiver/Server | Safe fallback |
| Malformed XML | Parser/message factory | Protocol/transport error | XML ingestion layer |
| XSD-invalid SOAP Body | `PayloadValidatingInterceptor` | Schema fault per config | Validation layer |
| Invalid WS-Security | `Wss4jSecurityInterceptor` | Security fault/rejection per policy | Security layer |
| Insufficient permissions | Authorization policy | Policy-defined Fault or transport rejection | Security/domain |

A clear split of responsibilities:

1. **Business resolver:** handles only coded business exceptions.
2. **Annotation resolver:** handles specialized `@SoapFault` exceptions.
3. **Integration resolver:** handles timeouts/connectivity errors wrapped into meaningful exceptions.
4. **Fallback resolver:** catches unclassified exceptions and emits a safe generic message.

Not every project needs all four beans. Simpler apps can combine them, yet you must always know **which resolver owns which errors** and what happens to everything else.

### 4.1. Why Not Echo Exception Messages to Clients?

An exception might say:

```text
"Partner call to https://internal-host:8443/orders failed;
 X509 path validation failed for alias ...; order=..."
```

That does not belong to the SOAP contract and leaks topology, certificate details, or PII. Public Faults should contain only approved error codes, generic reasons, and safe metadata like correlation IDs if contracted.

## 5. Designing Fault Detail with XSD/WSDL

In contract-first design, clients integrate reliably thanks to **published** fault schemas, not by parsing ad hoc server exception strings.

### 5.1. Error Global Element in XSD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.org/orders/v1"
           targetNamespace="https://example.org/orders/v1"
           elementFormDefault="qualified">

  <xs:simpleType name="OrderFaultCodeType">
    <xs:restriction base="xs:token">
      <xs:enumeration value="ORDER_NOT_FOUND"/>
      <xs:enumeration value="ORDER_ALREADY_CANCELLED"/>
      <xs:enumeration value="CANCELLATION_WINDOW_CLOSED"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="BusinessFault" type="ord:OrderFaultCodeType"/>
</xs:schema>
```

Error payload:

```xml
<ord:BusinessFault xmlns:ord="https://example.org/orders/v1">
  ORDER_ALREADY_CANCELLED
</ord:BusinessFault>
```

The QName must be `{https://example.org/orders/v1}BusinessFault`. Here the element has **simple content** (just the error code), so never swap it casually for a complex element carrying `code` and `message` unless the XSD defines it.

### 5.2. WSDL 1.1 Fragment

```xml
<!-- Inside wsdl:definitions, with matching xmlns declarations -->
<wsdl:message name="BusinessFaultMessage">
  <wsdl:part name="fault" element="ord:BusinessFault"/>
</wsdl:message>

<!-- Inside wsdl:portType/wsdl:operation name="CancelOrder" -->
<wsdl:fault name="BusinessFault"
            message="tns:BusinessFaultMessage"/>

<!-- Inside wsdl:binding/wsdl:operation name="CancelOrder" -->
<wsdl:fault name="BusinessFault">
  <soap:fault name="BusinessFault" use="literal"/>
</wsdl:fault>
```

These are **illustrative fragments**, not a complete WSDL. A real WSDL needs `wsdl:definitions`, namespace bindings, operation/input/output, SOAP binding, `service/port`, and `soap:address`. Published documents must be verified with external clients.

If a project uses a partner-signed WSDL, adding a typed fault is a **contract change**, not just a resolver tweak. Version it and assess client compatibility.

### 5.3. Benefits and Limits of Error Code Enums

Error code `ORDER_ALREADY_CANCELLED` is far more stable than Vietnamese or English prose. Still, adding a new enum value can affect clients that generate static enums from XSD. Whenever modifying error codes, test existing client tooling and follow release governance.

Every resolver must write Fault Detail with **the right QName and schema**, never building raw XML via string concatenation from user messages.

## 6. Creating Domain Exceptions with Explicit Public Codes

Rather than letting the SOAP layer parse exception strings, define an error type carrying a controlled code:

```java
package org.example.orders.domain;

public enum OrderErrorCode {
    ORDER_NOT_FOUND,
    ORDER_ALREADY_CANCELLED,
    CANCELLATION_WINDOW_CLOSED
}
```

```java
package org.example.orders.domain;

public final class OrderRuleViolation extends RuntimeException {
    private final OrderErrorCode code;

    public OrderRuleViolation(
            OrderErrorCode code, String internalExplanation) {
        super(internalExplanation);
        this.code = code;
    }

    public OrderErrorCode code() {
        return code;
    }
}
```

Throwing from the service:

```java
if (order.isCancelled()) {
    throw new OrderRuleViolation(
        OrderErrorCode.ORDER_ALREADY_CANCELLED,
        "Cancellation rejected: already cancelled");
}
```

`internalExplanation` is strictly for controlled internal diagnostics. SOAP Fault Detail uses `code().name()` from the enum, never `getMessage()`.

Keeping domain exceptions independent of SOAP lets the same service power REST, batch jobs, or message consumers.

## 7. `SoapFaultMappingExceptionResolver`: Mapping Classes to Faults

This resolver fits when an exception class maps to a fixed SOAP Fault code and reason.

### 7.1. Simple Example

```java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class OrderFaultConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver businessMappingResolver() {
        SoapFaultMappingExceptionResolver resolver =
            new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();
        mappings.setProperty(
            "org.example.orders.domain.OrderRuleViolation",
            "CLIENT,Order cancellation was rejected");

        resolver.setExceptionMappings(mappings);
        resolver.setOrder(0);
        return resolver;
    }
}
```

How to read this:

- Key is the exception class name; use the exact FQCN.
- Value declares the Fault code and string/reason in Spring-WS's mapping format.
- `setOrder(0)` puts the business resolver first.
- **Do not attach `defaultFault` here** if trailing annotation/integration resolvers are expected to handle other exceptions.

When subclasses or exception wrapping exist, test mapping rules on your specific Spring-WS version. Never assume the framework unwraps deeply nested causes inside a `RuntimeException`.

### 7.2. Limitation: No Typed Fault Detail Yet

A plain mapping resolver sets code and reason, yet XSD Fault Details like `BusinessFault` require custom handling. Never register a second resolver with the exact same exception mapping just to write detail: the first resolver handles the exception and prevents the second from running.

The clean solution is to **subclass the mapping resolver and customize the fault right inside that resolver**.

## 8. Subclassing `SoapFaultMappingExceptionResolver` to Write Fault Detail

### 8.1. Custom Resolver

```java
package org.example.orders.soap.fault;

import javax.xml.namespace.QName;
import org.example.orders.domain.OrderRuleViolation;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapFaultDetail;
import org.springframework.ws.soap.SoapFaultDetailElement;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

public final class BusinessFaultResolver
        extends SoapFaultMappingExceptionResolver {

    private static final String NS =
        "https://example.org/orders/v1";

    @Override
    protected void customizeFault(
            Object endpoint, Exception ex, SoapFault fault) {

        if (!(ex instanceof OrderRuleViolation rule)) {
            return;
        }

        SoapFaultDetail detail = fault.addFaultDetail();
        SoapFaultDetailElement entry =
            detail.addFaultDetailElement(new QName(NS, "BusinessFault"));

        // Publish only XSD-approved enum codes.
        entry.addText(rule.code().name());
    }
}
```

`customizeFault(...)` is an extension hook on the `AbstractSoapFaultDefinitionExceptionResolver` family. Spring-WS builds the SOAP Fault per message version/config, and this class appends the application detail.

**This hook only fires when this resolver actually handles the error.** Faults created directly by validation or WS-Security interceptors do not pass through it.

### 8.2. Bean Replacing Section 7's Mapping Resolver

```java
@Bean
public BusinessFaultResolver businessFaultResolver() {
    BusinessFaultResolver resolver = new BusinessFaultResolver();

    Properties mappings = new Properties();
    mappings.setProperty(
        OrderRuleViolation.class.getName(),
        "CLIENT,Order cancellation was rejected");

    resolver.setExceptionMappings(mappings);
    resolver.setOrder(0);
    return resolver;
}
```

This is an **alternative replacement**, not a second bean to register alongside section 7's `businessMappingResolver()`. A project should have one primary resolver owning `OrderRuleViolation`.

### 8.3. Detail Formatting Depends on the Contract

For a simple-type `BusinessFault`, `entry.addText(...)` fits. However, if the real schema specifies:

```xml
<ord:BusinessFault>
  <ord:code>ORDER_ALREADY_CANCELLED</ord:code>
  <ord:correlationId>...</ord:correlationId>
</ord:BusinessFault>
```

you must use an XML writer or JAXB matching the complex type; **do not** keep the simple class above and assume the Fault Detail is valid. Schema-validate details from real responses before handing off to partners.

### 8.4. Never Turn the Resolver Into Business Logic

A resolver should never query databases, check inventory, retry partners, or mutate order state. It receives an **already-classified** exception, maps it quickly to a Fault, and finishes. Keeping resolvers simple reduces the risk of failing while building an error.

## 9. `SoapFaultAnnotationExceptionResolver`: Reading Metadata from Exceptions

For exceptions belonging purely to the SOAP boundary, you can declare Fault metadata via annotation:

```java
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Unsupported contract version")
public final class UnsupportedContractVersionException
        extends RuntimeException {
}
```

Registering the resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.server.endpoint.SoapFaultAnnotationExceptionResolver;

@Bean
public SoapFaultAnnotationExceptionResolver annotationFaultResolver() {
    SoapFaultAnnotationExceptionResolver resolver =
        new SoapFaultAnnotationExceptionResolver();
    resolver.setOrder(100);
    return resolver;
}
```

Points to remember:

- Annotating an exception does not guarantee the resolver is loaded in the SOAP dispatcher's context.
- If a lower-order resolver already handled the exception, the annotation resolver never runs.
- Annotations fit fixed codes/reasons; errors needing typed details or multi-field logic belong in mapping/custom resolvers.
- Domain exceptions shared across multiple interfaces should avoid depending on `@SoapFault`; mapping at the SOAP adapter keeps layers decoupled.

### 9.1. When Two Resolvers Both Target One Exception

Suppose `OrderRuleViolation` has `@SoapFault` and is also mapped in the business resolver:

```text
businessFaultResolver   order=0      matches OrderRuleViolation
annotationFaultResolver order=100    sees @SoapFault
```

The business resolver runs first; once it handles the exception, the annotation resolver is never consulted. That is **intentional precedence**, not accidental fallback. Still, avoid maintaining two conflicting fault policy sources unless deliberate and covered by regression tests.

## 10. Resolver for Partner Integration Failures

A timeout calling a partner SOAP service is not a syntax error in the consumer's request. Wrap transport errors into a meaningful exception inside the integration adapter:

```java
package org.example.orders.integration;

public final class PartnerUnavailableException
        extends RuntimeException {
    public PartnerUnavailableException(Throwable cause) {
        super("External dependency unavailable", cause);
    }
}
```

Mapping:

```java
@Bean
public SoapFaultMappingExceptionResolver integrationFaultResolver() {
    SoapFaultMappingExceptionResolver resolver =
        new SoapFaultMappingExceptionResolver();

    Properties mappings = new Properties();
    mappings.setProperty(
        PartnerUnavailableException.class.getName(),
        "SERVER,Service temporarily unavailable");

    resolver.setExceptionMappings(mappings);
    resolver.setOrder(200);
    return resolver;
}
```

This normally belongs to **Server/Receiver**, unlike `Client/Sender` business faults. Never include hostnames, internal URLs, certificates, usernames, or root cause strings in the SOAP Fault. If a partner timed out during a transaction that may have committed upstream, retries must obey idempotency and recovery workflows rather than retrying infinitely on the fault code.

SOAP 1.2 must emit a receiver fault following the message factory's structure/version. Test both versions if the WSDL exposes both bindings.

## 11. Safe Fallback Resolver Must Come Last

Unknown exceptions (bugs, `IllegalStateException`, unclassified DB errors) require a generic response leaking zero internals.

### 11.1. Fallback Configuration

```java
import org.springframework.core.Ordered;
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Bean
public SoapFaultMappingExceptionResolver safeFallbackFaultResolver() {
    SoapFaultMappingExceptionResolver resolver =
        new SoapFaultMappingExceptionResolver();

    SoapFaultDefinition defaultFault =
        new SoapFaultDefinition();
    defaultFault.setFaultCode(SoapFaultDefinition.SERVER);
    defaultFault.setFaultStringOrReason("Internal processing error");

    resolver.setDefaultFault(defaultFault);
    resolver.setOrder(Ordered.LOWEST_PRECEDENCE);
    return resolver;
}
```

This resolver **declares no specific `exceptionMappings`**; it uses `defaultFault` to catch any exception not handled by earlier resolvers during exception resolution.

Why use `LOWEST_PRECEDENCE`?

- Business resolver gets first chance to write detail.
- Annotation resolver gets a chance to apply `@SoapFault` reasons.
- Integration resolver gets a chance to classify upstream errors.
- Fallback catches only whatever remains.

### 11.2. Never Put `exception.getMessage()` in the Fallback

Dangerous design:

```java
defaultFault.setFaultStringOrReason(exception.getMessage());
```

This is an **illustrative anti-pattern** (no `exception` variable exists inside bean configuration). Raw exception messages can contain stack trace details, SQL, file paths, internal URLs, PII, or certificate metadata.

Reasons must be safe, stable text. You can expose a sanitized correlation ID if permitted by contract, recording underlying causes in access-controlled logs/traces.

### 11.3. Fallback Does Not Replace Transport Error Handling

Unparseable SOAP Envelopes, failed TLS handshakes, or proxy HTML errors never reach `EndpointExceptionResolver`. Thus a fallback secures **endpoint-processing exceptions** without guaranteeing every network error becomes SOAP XML.

## 12. Combined Configuration of All Four Resolvers

To avoid registering duplicate beans from scattered snippets, use **one** unified configuration like below, pairing it with section 8's custom `BusinessFaultResolver`:

```java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;
import org.springframework.ws.soap.server.endpoint.SoapFaultAnnotationExceptionResolver;
import org.example.orders.domain.OrderRuleViolation;
import org.example.orders.integration.PartnerUnavailableException;
import org.example.orders.soap.fault.BusinessFaultResolver;

@Configuration
public class SoapFaultResolversConfiguration {

    @Bean
    public BusinessFaultResolver businessFaultResolver() {
        BusinessFaultResolver resolver = new BusinessFaultResolver();
        Properties mappings = new Properties();
        mappings.setProperty(
            OrderRuleViolation.class.getName(),
            "CLIENT,Order cancellation was rejected");
        resolver.setExceptionMappings(mappings);
        resolver.setOrder(0);
        return resolver;
    }

    @Bean
    public SoapFaultAnnotationExceptionResolver annotationFaultResolver() {
        SoapFaultAnnotationExceptionResolver resolver =
            new SoapFaultAnnotationExceptionResolver();
        resolver.setOrder(100);
        return resolver;
    }

    @Bean
    public SoapFaultMappingExceptionResolver integrationFaultResolver() {
        SoapFaultMappingExceptionResolver resolver =
            new SoapFaultMappingExceptionResolver();
        Properties mappings = new Properties();
        mappings.setProperty(
            PartnerUnavailableException.class.getName(),
            "SERVER,Service temporarily unavailable");
        resolver.setExceptionMappings(mappings);
        resolver.setOrder(200);
        return resolver;
    }

    @Bean
    public SoapFaultMappingExceptionResolver safeFallbackFaultResolver() {
        SoapFaultMappingExceptionResolver resolver =
            new SoapFaultMappingExceptionResolver();
        SoapFaultDefinition defaultFault =
            new SoapFaultDefinition();
        defaultFault.setFaultCode(SoapFaultDefinition.SERVER);
        defaultFault.setFaultStringOrReason(
            "Internal processing error");
        resolver.setDefaultFault(defaultFault);
        resolver.setOrder(Ordered.LOWEST_PRECEDENCE);
        return resolver;
    }
}
```

This is a grouped configuration requiring the defined exception classes and `BusinessFaultResolver`. **Do not copy all standalone `@Bean` definitions from sections 7–11 into the same context**, or you will create competing resolvers for the same exceptions.

### 12.1. Expected Precedence Matrix

| Bean | Order | Default fault? | Error group |
|---|---:|---|---|
| `businessFaultResolver` | 0 | No | `OrderRuleViolation` |
| `annotationFaultResolver` | 100 | No | `@SoapFault` exceptions |
| `integrationFaultResolver` | 200 | No | `PartnerUnavailableException` |
| `safeFallbackFaultResolver` | LOWEST | Yes | Unclassified errors |

Extra resolver beans added by frameworks/modules can affect ordering. Never verify only the config class; inspect **the runtime `ApplicationContext` used by the SOAP servlet** and assert behavior with targeted error tests.

### 12.2. Avoid Equal Orders

When multiple resolvers share an `order`, execution order can depend on environment/registration quirks. Never rely on Spring component-scan order for business precedence. Leave wide gaps (`0`, `100`, `200`, `LOWEST`) so future resolvers fit cleanly.

## 13. Resolver Beans and Interceptor Beans Are Registered Differently

Two Spring-WS extension points are frequently confused:

- `EndpointInterceptor`: provides `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion` callbacks attached to endpoint mappings.
- `EndpointExceptionResolver`: invoked by the dispatcher to **resolve exceptions** on the endpoint execution path.

Thus:

```java
@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    interceptors.add(payloadValidatingInterceptor);
}
```

registers interceptors, **not** `SoapFaultMappingExceptionResolver`. Resolvers belong to the dispatcher's exception-resolution mechanism; having a bean in one `ApplicationContext` does not guarantee a servlet in another context sees it.

### 13.1. Spring Boot Single Context

A typical Boot application runs `@EnableWs`, `MessageDispatcherServlet`, endpoints, and resolver beans in the same Spring web application context.

```java
@Configuration
@EnableWs
public class SoapServerConfig {
    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext context) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(false);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

This shows **manual servlet registration**. If a Spring Boot starter already auto-registers `MessageDispatcherServlet`, avoid registering a second overlapping servlet. Check bootstrap behavior on your Boot version.

### 13.2. WAR Root/Child Contexts

In traditional WAR deployments:

```text
Root ApplicationContext:
  OrdersService, repository, shared infrastructure

SOAP child WebApplicationContext:
  @Endpoint, @EnableWs / mapping / adapter
  EndpointExceptionResolver beans
  EndpointInterceptor beans
  Wsdl11Definition / XsdSchema
```

A resolver living in a sibling MVC child context does not become a resolver for the SOAP servlet. Across parent/child contexts, understand bean visibility and how the dispatcher discovers resolvers. Placing SOAP-specific configuration inside the SOAP context keeps behavior predictable.

### 13.3. WSDL Publication Does Not Control Resolver Precedence

`SimpleWsdl11Definition` serves a static WSDL; `DefaultWsdl11Definition` generates WSDL from schemas. Neither creates nor orders exception resolvers. A valid WSDL never proves runtime typed Fault Details work—send fault-triggering requests and inspect the actual SOAP Faults.

## 14. Overlapping Exception Mappings and Four Common Traps

### 14.1. Catch-All Running Ahead of Specialized Exceptions

**Wrong:**

```text
order=0:   fallback defaultFault=SERVER
order=100: business exception mapping
order=200: partner integration mapping
```

When domain throws `OrderRuleViolation`, the fallback emits generic `Internal processing error` first. Clients lose the detailed `BusinessFault`.

**Fix:** put the fallback strictly last and write mandatory tests checking the typed fault's QName and code.

### 14.2. Mapping and Annotation Claiming the Same Exception

If an exception is both mapped to `CLIENT,Order rejected` and annotated with `@SoapFault(faultCode=SERVER)`, the outcome depends on resolver order. Avoid two conflicting definitions unless intentional; prefer a single policy owner.

### 14.3. Subclasses and Wrapper Exceptions

Example:

```text
OrderRuleViolation
  -> subclass CancellationWindowViolation
PartnerUnavailableException
  -> wrapped by RuntimeException in another layer
```

Subclasses may match superclass mappings depending on resolver matching rules; wrappers, however, are **different exception types**. If the framework receives an outer `RuntimeException`, a mapping for a deeply nested `PartnerUnavailableException` cause may not trigger.

Handle this by inspecting **the actual exception type reaching the resolver**, defining explicit unwrapping policies where appropriate, and testing both cases. Never blindly unwrap causes and convert a server failure into a Client Fault simply because a domain exception appears somewhere in the cause chain.

### 14.4. Exceptions Thrown While Writing Fault Detail

If `customizeFault(...)` throws due to a bad QName, missing JAXB class, or broken writer, the SOAP Fault may fail to serialize cleanly. Never rely on a fallback to rescue an exception thrown inside a resolver already constructing a response.

Prevent this by:

- Keeping custom detail writers minimal.
- Verifying QNames and XSD via isolated unit tests.
- Never calling databases or networks inside a fault writer.
- Logging/metering Fault serialization failures safely.
- Never emitting raw exceptions during double-fault handling.

## 15. Which Errors Never Reach `EndpointExceptionResolver`?

This is the most important boundary outside precedence.

### 15.1. Malformed XML Before Mapping

If request XML lacks a closing tag or the SOAP Envelope cannot be parsed, failure occurs right in the message factory. The app may **not have resolved an endpoint yet**, so `EndpointExceptionResolver` cannot be assumed to run.

Handle malformed requests at the transport/parser layer and test them separately.

### 15.2. `PayloadValidatingInterceptor`

`PayloadValidatingInterceptor` can generate SOAP Faults for XSD-invalid requests without throwing domain exceptions. In that case, a business resolver mapping only `OrderRuleViolation` will not run—and that is expected.

To customize schema-validation fault formatting, extend the validation interceptor/framework hook rather than assuming mapping `SAXParseException` covers all schema failures.

### 15.3. `Wss4jSecurityInterceptor` and Security

WS-Security can reject requests for invalid X.509 signatures, expired timestamps, invalid tokens, or XML Signature Wrapping violations. These belong to the security pipeline; never turn them into `ORDER_NOT_FOUND` or ordinary business faults.

TLS/mTLS handshake failures occur **before** any SOAP message exists, leaving no SOAP Fault XML for resolvers to produce.

### 15.4. Interceptor Short-Circuiting

If an `EndpointInterceptor.handleRequest(...)` returns `false`, normal endpoint dispatch stops. Stopping does not throw a Java exception automatically. The interceptor must explicitly build a SOAP Fault or response if rejecting the request.

### 15.5. Committed SOAP Response

Once an HTTP response has already begun streaming, late failures cannot cleanly swap the body for a SOAP Fault. Minimize late side effects, test transport failure modes, and track errors in logs/metrics.

## 16. When Should You Write a Custom Resolver From the Base Class?

`SoapFaultMappingExceptionResolver` handles many use cases. Sometimes, however, classification depends on domain codes, endpoint metadata, WSDL versions, or client error profiles. Spring-WS provides `AbstractSoapFaultDefinitionExceptionResolver` for custom fault definitions.

Skeleton example:

```java
import org.springframework.ws.soap.server.endpoint.AbstractSoapFaultDefinitionExceptionResolver;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;

public class FineGrainedFaultResolver
        extends AbstractSoapFaultDefinitionExceptionResolver {

    @Override
    protected SoapFaultDefinition getFaultDefinition(
            Object endpoint, Exception exception) {

        if (!(exception instanceof OrderRuleViolation rule)) {
            return null; // Let other resolvers try.
        }

        SoapFaultDefinition definition = new SoapFaultDefinition();
        definition.setFaultCode(SoapFaultDefinition.CLIENT);
        definition.setFaultStringOrReason(
            "Order cancellation was rejected");
        return definition;
    }
}
```

Extend `customizeFault(...)` as well to write details. When using this approach, **do not register it alongside** another business mapping resolver covering the same scope unless you maintain an explicit internal fallback policy.

### 16.1. Filtering by the `endpoint` Object

Resolvers receive `Object endpoint`. For annotated endpoints, that may be a `MethodEndpoint`; for interface endpoints or early errors, it may differ or be `null`. If selecting fault contracts by endpoint:

```java
if (!(endpoint instanceof MethodEndpoint methodEndpoint)) {
    return null;
}
```

This is only a **scope-filtering fragment**; define explicitly how other endpoint styles are handled. Never perform unchecked casts that throw `ClassCastException` inside the resolver.

### 16.2. Do Not Pick Resolvers Using Untrusted Data

`SOAPAction`, HTTP headers, or caller-supplied fields do not prove identity or permissions. If Fault mapping depends on tenant/security context, read identity from the verified security context rather than raw headers.

### 16.3. When to Split Resolvers for v1/v2 Contracts?

If Fault detail QNames differ between v1 and v2, a resolver may inspect endpoint/version metadata to emit the matching XML. Still, anchor on one stable domain taxonomy mapped by version-specific adapters, and test v1/v2 clients. Never split dozens of resolvers just because Java method names differ.

## 17. SOAP Faults and Transactions/Idempotency

Fault mapping controls only **how errors are reported**, not **transaction state**.

Suppose `CancelOrder` calls a partner, upstream cancels successfully, and the connection drops before the response arrives. If the server throws `PartnerUnavailableException` → `SERVER` fault, a blind client retry could repeat the action. Use idempotency keys, transactions/outbox, optimistic locking, and status lookup APIs.

Even a business fault like `ORDER_ALREADY_CANCELLED` requires deciding whether to reject an invalid state transition or return a safe idempotent retry outcome. That is a business rule—resolvers cannot decide it for you.

**Never turn unknown system errors into Client Faults** solely to discourage retries; equally, never encourage blind infinite retries on Server Faults. Document retry semantics clearly in the API contract.

## 18. Testing Precedence with `MockWebServiceClient`

Testing should verify not merely "a SOAP Fault occurred", but that **the intended resolver produced a contract-compliant error**.

### 18.1. Error and Expected-Resolver Matrix

| Test case | Input / exception | Expected resolver | Primary assertion |
|---|---|---|---|
| Business violation | `OrderRuleViolation(ORDER_ALREADY_CANCELLED)` | Business `order=0` | Client/Sender + `BusinessFault` QName/code |
| Annotated exception | `UnsupportedContractVersionException` | Annotation `order=100` | Client/Sender + public reason |
| Partner timeout | `PartnerUnavailableException` | Integration `order=200` | Server/Receiver + host hidden |
| Unknown runtime exception | `IllegalStateException` | Final fallback | Generic Server/Receiver |
| Exception subclass | `CancellationWindowViolation` | Per mapping hierarchy | Expected domain code or fallback |
| Wrapped exception | `RuntimeException(cause=PartnerUnavailableException)` | Per unwrap policy | Not misclassified |
| Annotation + mapping overlap | Exception with both rules | Configured priority resolver | Not overridden by lower-priority rule |
| Fallback intentionally moved early | Business error | Fallback intercepts early | Negative test catches missing typed Detail |
| Malformed XML | XML parser | Not business resolver | Endpoint service not called |
| XSD-invalid payload | Schema validator | Not business resolver | Invalid request blocked |
| Invalid WS-Security | Security interceptor | Not domain resolver | Business method never reached |
| SOAP 1.2 | SOAP 1.2 message factory | Same policy resolvers | Accurate Code/Reason/Detail XML |
| Fault writer bad QName | Business resolver | Fault-building failure test | Never passes silently |
| Interoperability | Client generated from WSDL | Contract-specific | Client parses typed detail |

### 18.2. Test Skeleton

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

@SpringBootTest
class BusinessFaultResolutionTest {

    @Autowired
    ApplicationContext context;

    @Test
    void alreadyCancelledOrderHasClientFault() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(context);

        String request = """
            <ord:CancelOrderRequest
              xmlns:ord="https://example.org/orders/v1">
              <ord:orderId>ORD-000123</ord:orderId>
            </ord:CancelOrderRequest>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
            .andExpect(clientOrSenderFault());
    }
}
```

**Conditions for a meaningful test:** the Spring context must load the right endpoint and resolver beans; the service fixture must actually throw `OrderRuleViolation(ORDER_ALREADY_CANCELLED)`; JAXB binding/XSD inputs must match. The snippet above checks Fault class only—**it does not yet verify Detail QName/code**.

### 18.3. Adding a SOAP Fault Detail Matcher

Use a custom response matcher:

```java
client.sendRequest(withPayload(new StringSource(request)))
    .andExpect(messageContext -> {
        SoapMessage response =
            (SoapMessage) messageContext.getResponse();

        SoapFault fault = response.getSoapBody().getFault();
        assertNotNull(fault);
        assertNotNull(fault.getFaultDetail());

        // Next, inspect Detail using a namespace-aware XML API:
        // QName must be {https://example.org/orders/v1}BusinessFault,
        // text must be ORDER_ALREADY_CANCELLED.
        // Verify safe reason and validate Detail against XSD.
    });
```

This requires imports for `org.springframework.ws.soap.SoapMessage`, `SoapFault`, JUnit assertions, and `request` from your fixture. It is an **assertion skeleton**, not a complete Detail test. Crucially, read the actual Fault Detail and compare QName/code rather than stopping at `assertNotNull`.

### 18.4. Testing Resolver Order via Negative Configuration

Create a test-only configuration intentionally moving the fallback to `order=0`. Business faults then get shadowed by the generic fallback. The regression test should fail due to missing `BusinessFault`, proving the test protects precedence.

Alternatively, spy on resolvers to verify trailing ones are **not invoked** once an earlier resolver handles the error, while keeping XML-level assertions to verify wire output.

### 18.5. Testing SOAP 1.1 and SOAP 1.2 Separately

SOAP 1.1 `faultcode/faultstring/detail` differs from SOAP 1.2 `Code/Reason/Detail`. If your product supports both, configure separate message factories/bindings in tests—never tweak one text assertion and assume both SOAP versions work.

## 19. HTTP Integration and Client Interoperability

For SOAP 1.1, save the request in `cancel-order-soap11.xml`:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Body>
    <ord:CancelOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
    </ord:CancelOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Illustrative POSIX shell command:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:example:orders:CancelOrder"' \
  --data-binary @cancel-order-soap11.xml
```

In real projects, `SOAPAction` must match `soap:operation@soapAction` in the WSDL, never guessed from Java method names. If the endpoint enforces WS-Security, unsigned/tokenless requests are rejected before domain code and cannot be used to test business resolvers.

Verify:

1. HTTP request reaches the intended `MessageDispatcherServlet`.
2. Operation mapping selects `@PayloadRoot`.
3. Domain throws the classified exception.
4. SOAP Fault matches the SOAP version for code, reason, and Detail.
5. WSDL/XSD accurately describes the typed fault received by clients.
6. Reverse proxy does not overwrite SOAP responses with HTML error pages.
7. TLS/mTLS/WS-Security and certificates operate per policy.
8. Body contains no internal exception messages or stack traces.
9. Consumers on other tech stacks can read the typed error code.
10. Retries and idempotency cause zero unintended side effects.

`MockWebServiceClient` tests the Spring-WS pipeline inside the context; it **does not replace** HTTP/TLS/gateway interoperability tests.

## 20. Troubleshooting Matrix for Multiple Resolvers

| Symptom | Common cause | Where to check |
|---|---|---|
| Every exception becomes generic Server Fault | Fallback catches everything too early | `setOrder`, `defaultFault` |
| Business Fault Detail missing | Plain mapping resolver runs ahead of custom resolver | Register one primary business resolver |
| `@SoapFault` ignored | Mapping or fallback resolver handled it first | Order and mapping overlap |
| Business Fault detail has wrong QName | Namespace/local name mismatches XSD | Namespace-aware XPath, XSD validation |
| Partner timeout becomes Client Fault | Wrong exception classification | Integration mapping and wrapper types |
| Unknown exception leaks internals | Fallback uses raw `getMessage()` | Fixed reasons, redacted logging |
| Invalid SOAP 1.2 Fault | Hardcoded SOAP 1.1 XML | Use `SoapFault` API, test message factory |
| No Fault emitted on malformed XML | Failed prior to endpoint processing | Parser/transport handling |
| Schema validation fault bypasses custom resolver | Interceptor builds Fault directly | Customize validation layer properly |
| Security fault bypasses domain resolver | WS-Security runs before endpoint | Test security pipeline separately |
| Adding a new resolver alters behavior | Duplicate order or default fallback | Runtime bean list + precedence tests |
| Client cannot read Detail error code | WSDL fault element differs from response XML | XSD/WSDL and client interoperability |
| Resolver bean exists yet never runs | Bean in wrong servlet `ApplicationContext` | Root/child contexts, dispatcher |
| Fault writer throws error | Invalid custom XML/JAXB | Test `customizeFault` and XSD |
| Fault emitted only after business commit | Broken transaction/outbox or late error mapping | Domain transactions and idempotency |
| HTTP 500 without SOAP XML | Proxy/servlet returned HTML or transport failed | HTTP response headers/body and gateway |

### Troubleshooting Procedure

1. Identify whether the failure occurred before endpoint mapping, inside the endpoint, in an interceptor, or after committing the response.
2. If it is a Java exception in the endpoint, record the redacted **actual exception type**.
3. List all resolvers active in the SOAP servlet context and inspect their `order`.
4. Check which resolvers define `defaultFault` and whether any shadow specialized resolvers.
5. Check for collisions among class mappings, `@SoapFault`, subclasses/wrappers, and policies.
6. Inspect SOAP Fault code, reason, Detail QName, and text.
7. Validate Detail against the approved XSD.
8. Test on both SOAP 1.1 and SOAP 1.2 if both are supported.
9. Add regression tests for precedence bugs and fault detail writers.

## 21. Practice Exercise

Suppose `OrdersService.cancel(orderId)` can succeed, report an already-cancelled order, or report an unavailable partner.

1. Design `BusinessFault` in XSD with an enum error code.
2. Add the typed fault to WSDL 1.1 following contract review.
3. Create `OrderRuleViolation` holding `OrderErrorCode`, keeping internal messages private.
4. Create `BusinessFaultResolver` extending `SoapFaultMappingExceptionResolver` and overriding `customizeFault(...)`.
5. Register the business resolver at `order=0` with no `defaultFault`.
6. Create a SOAP-boundary exception annotated with `@SoapFault`; register the annotation resolver at `order=100`.
7. Create `PartnerUnavailableException`; map to a safe `SERVER` reason at `order=200`.
8. Add a generic fallback with `defaultFault` and `LOWEST_PRECEDENCE`.
9. Send a request triggering the business exception; verify typed Detail has the exact enum.
10. Send a request triggering the annotated exception; verify the annotation resolver handles it.
11. Send a request triggering a partner timeout; verify the integration fault hides hosts/certs.
12. Send a request triggering an unknown exception; verify the generic fallback runs.
13. Temporarily move fallback to `order=0` in a test-only config and observe Detail disappearing.
14. Test both a wrapped exception and a subclass to confirm exception mapping behavior.
15. Send malformed XML, XSD-invalid requests, and WS-Security-invalid requests; confirm the proper layer responds.
16. Test SOAP 1.1/1.2, HTTP transport, and a non-Spring-WS client.
17. Put the error/precedence matrix into CI and monitor fault counts by error code.

### Self-Check Questions

1. Why does `resolveException(...)` returning `true` stop trailing resolvers from being consulted?
2. What risk does `defaultFault` on a resolver with `order=0` introduce?
3. Why should the fallback use `Ordered.LOWEST_PRECEDENCE`?
4. How does `@SoapFault` differ from `Properties`-based exception mapping?
5. When do you need to override `customizeFault(...)`?
6. Why must Fault Detail obey a QName and XSD/WSDL?
7. How do SOAP 1.1 `Client/Server` differ from SOAP 1.2 `Sender/Receiver`?
8. Why should `PartnerUnavailableException` normally not emit a Client Fault?
9. When the XML parser cannot construct a SOAP Envelope, is the business resolver guaranteed to be called?
10. Why is asserting only `clientOrSenderFault()` insufficient to prove precedence?
11. Does wrapping an exception inside `RuntimeException` always match the cause's mapping?
12. If an exception has both `@SoapFault` and an external mapping, which resolver wins?
13. Why should `ex.getMessage()` never be returned to consumers?
14. Can a resolver guarantee transaction rollback or idempotency?
15. If SOAP Fault Detail conforms to the XSD yet a new enum value is added, what can happen to older clients?

## 22. Definition of Done

- [ ] Errors are classified into business, contract, integration, internal, validation, security, and transport.
- [ ] Specialized resolvers accept only exceptions within their own scope.
- [ ] Resolvers declare explicit `order` values without relying on component-scan order.
- [ ] Any resolver with `defaultFault` runs strictly after all specialized resolvers.
- [ ] No accidental overlap exists between mappings and `@SoapFault`.
- [ ] Typed Fault Detail matches XSD/WSDL QName, enum values, and structure.
- [ ] Zero stack traces, raw exception messages, secrets, SQL, or partner internal URLs are emitted.
- [ ] SOAP 1.1/1.2 Fault codes and reasons conform to their bindings.
- [ ] Unknown exceptions are handled safely within endpoint resolution.
- [ ] XML parsing, XSD validation, and WS-Security errors are handled in their respective pipelines.
- [ ] Resolver beans reside in the Spring context used by `MessageDispatcherServlet`.
- [ ] Tests cover business, annotated, integration, fallback, overlap, subclass, and wrapper scenarios.
- [ ] HTTP integration and client interoperability tests exist alongside unit tests.
- [ ] Logging/metrics include safe correlation IDs without exposing sensitive data.
- [ ] Domain still enforces authorization, transactions, concurrency, and idempotency.

**Takeaway:** When multiple `EndpointExceptionResolver`s coexist, **the highest-priority capable resolver determines the SOAP Fault**, and safe fallbacks must sit last. Customizing `detail` is not just writing XML: it implements or alters part of **the XSD/WSDL contract**. Prove your setup with real error triggers and wire-level SOAP tests.

## 23. References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): SOAP Faults, endpoint exception resolvers, and contract-first SOAP.
- [Spring Web Services — EndpointExceptionResolver API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/server/EndpointExceptionResolver.html): `resolveException(...)` method.
- [Spring Web Services — AbstractEndpointExceptionResolver API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/server/endpoint/AbstractEndpointExceptionResolver.html): ordering and exception resolution template.
- [Spring Web Services — SoapFaultMappingExceptionResolver API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/server/endpoint/SoapFaultMappingExceptionResolver.html): `exceptionMappings` and `defaultFault`.
- [Spring Web Services — SoapFaultAnnotationExceptionResolver API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/server/endpoint/SoapFaultAnnotationExceptionResolver.html): `@SoapFault` metadata.
- [Spring Web Services — AbstractSoapFaultDefinitionExceptionResolver API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/server/endpoint/AbstractSoapFaultDefinitionExceptionResolver.html): extending `getFaultDefinition`/`customizeFault`.
- [Spring Web Services — SoapFault API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/SoapFault.html): Fault code, reason, and detail.
- [Spring Web Services — MockWebServiceClient API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/test/server/MockWebServiceClient.html): testing SOAP server pipelines.
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/) and [SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): Fault structure and semantics.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html) and [XML Schema Structures](https://www.w3.org/TR/xmlschema-1/): typed fault/detail contracts.
- [OWASP — Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html): preventing information disclosure and securing SOAP/web services.
