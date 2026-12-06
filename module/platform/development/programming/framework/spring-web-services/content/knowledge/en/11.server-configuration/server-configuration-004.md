# Customizing Configuration with WsConfigurer in Spring Web Services

## 1. The problem: adjusting how the SOAP server processes messages

An enterprise SOAP service does not just receive XML and invoke a Java method. Before business logic runs, the server typically has to **validate the schema**, **verify security**, **record a trace ID**, and **select the right endpoint**. After processing, it must produce a response or a **SOAP Fault** matching the contract. As the number of endpoints grows, copying shared processing steps into every `@Endpoint` class causes code duplication, makes ordering hard to control, and risks missing policies.

In **Spring Web Services (Spring-WS)**, `@EnableWs` enables SOAP processing infrastructure under the Java configuration model. The **`WsConfigurer`** interface lets you extend that shared configuration through callbacks for:

- The **`EndpointInterceptor`** chain before and after endpoint invocation.
- **`MethodArgumentResolver`** implementations converting custom endpoint parameters into Java values.
- **`MethodReturnValueHandler`** implementations converting custom endpoint return values into appropriate response content.

This lesson belongs to the **Server Configuration** chapter in the `SPRING_WEB_SERVICES` module. The knowledge connects directly to the **contract-first** SOAP workflow (XSD/WSDL → JAXB → `@Endpoint`), SOAP Fault handling, interceptors, XML security, WS-Security, certificates, and interoperability testing across enterprise systems.

> `WsConfigurer` is an extension point for **SOAP server endpoint-processing configuration**. It is not the place to modify XML Schemas, does not generate WSDLs on its own, does not replace the HTTP transport servlet, does not secure TLS connections on its own, and is not the configuration for a SOAP client's `WebServiceTemplate`.

### Learning objectives

After this lesson, you will be able to:

1. Explain the relationship among `@EnableWs`, `DelegatingWsConfiguration`, `WsConfigurer`, endpoint mappings, and endpoint adapters.
2. Register `EndpointInterceptor` instances using `addInterceptors` with a clearly defined order.
3. Understand how to add `MethodArgumentResolver` and `MethodReturnValueHandler` when endpoints use custom parameter or return types.
4. Design an illustrative complete Java configuration: servlet mapping, XSD/WSDL publication, schema validation, and interceptors.
5. Distinguish the server `WsConfigurer` scope from transport security, WS-Security, SOAP clients, and Spring MVC configuration.
6. Diagnose configuration errors, test SOAP requests/responses/Faults, and ensure contract compatibility.

## 2. Processing flow: where does WsConfigurer sit?

Suppose a SOAP client sends `GetOrderRequest` under namespace `https://example.com/orders/v1`. The conceptual flow is as follows:

```mermaid
flowchart TD
    A["SOAP client / HTTPS"] --> B["MessageDispatcherServlet"]
    B --> C["SOAP MessageDispatcher"]
    C --> D["EndpointMapping finds @PayloadRoot"]
    D --> E["EndpointInterceptor chain"]
    E --> F["DefaultMethodEndpointAdapter"]
    F --> G["MethodArgumentResolver + JAXB/payload binding"]
    G --> H["@Endpoint calls application service"]
    H --> I["MethodReturnValueHandler + marshal payload"]
    I --> J["Interceptors handle response or Fault"]
    J --> K["SOAP response / HTTP"]

    L["WsConfigurer"] -. "Adds interceptors" .-> E
    L -. "Adds argument resolvers" .-> G
    L -. "Adds return handlers" .-> I
```

This is a **responsibility diagram**, not a guarantee that every runtime invokes each step in the exact order drawn. For example, an interceptor may short-circuit a request before reaching the endpoint, an exception resolver may produce a Fault, and security/validation steps depend on the actual configuration. Callback ordering and error branches must be verified with integration tests.

| Component | Role | Configured via WsConfigurer? |
| --- | --- | --- |
| `@EnableWs` | Imports SOAP server configuration infrastructure into the Spring context. | Required so `WsConfigurer` callbacks are applied through the standard mechanism. |
| `MessageDispatcherServlet` | Receives HTTP requests, dispatches SOAP messages, and can publish WSDL/XSD. | **Not directly**; configured via a separate servlet/bean. |
| `EndpointMapping` | Selects an endpoint based on Body QName, SOAPAction, or another mapping. | Interceptors are added to the mapping infrastructure; advanced mapping properties need other configuration. |
| `EndpointInterceptor` | Processes requests, responses, Faults, and cleanup before/after the endpoint. | **Yes**, via `addInterceptors`. |
| `DefaultMethodEndpointAdapter` | Invokes `@Endpoint` methods and selects parameter/return-value handling strategies. | **Yes**, adds resolvers and handlers via callbacks. |
| `XsdSchema` / `DefaultWsdl11Definition` | Describes payloads and publishes WSDL. | **Not directly**; register contract beans separately. |
| `WebServiceTemplate` | Sends SOAP requests from the client side. | **No**; separate client configuration. |
| TLS, mTLS, proxy/gateway | Protects transport, certificates, and access paths. | **Not directly**; belongs to web container/network/security stack. |

## 3. The three callbacks of WsConfigurer

The standard `org.springframework.ws.config.annotation.WsConfigurer` API has three primary callbacks:

```java
import java.util.List;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;

// Illustrating callback signatures, not redeclaring the library interface.
void addInterceptors(List<EndpointInterceptor> interceptors);
void addArgumentResolvers(List<MethodArgumentResolver> argumentResolvers);
void addReturnValueHandlers(List<MethodReturnValueHandler> returnValueHandlers);
```

| Callback | Called to do what? | Example use cases |
| --- | --- | --- |
| `addInterceptors` | Add shared interceptors to endpoint mapping configuration. | XSD validation, WS-Security checks, tracing, required metadata. |
| `addArgumentResolvers` | Supply resolvers for custom endpoint method parameters. | A `@CorrelationId String` parameter extracted from request context. |
| `addReturnValueHandlers` | Supply handlers for custom return types when default JAXB/XML handlers are insufficient. | An application result type that must be transformed into a contract-compliant XML payload. |

**Important Spring-WS version differences:**

- In **Spring-WS 4.0.x** and many earlier versions, all three `WsConfigurer` methods are **abstract**. When using `implements WsConfigurer`, the implementation class must declare all three methods, even if two have empty bodies. An option in that version line is extending `WsConfigurerAdapter`, which provides empty implementations.
- Starting in **Spring-WS 4.1**, `WsConfigurer` provides **default methods**, so you can `implements WsConfigurer` and override only the callbacks you need. `WsConfigurerAdapter` was **deprecated in 4.1**; for new projects, implement the interface directly.
- Starting in **Spring-WS 4.1**, the lists passed to `addArgumentResolvers` and `addReturnValueHandlers` may already contain **default resolvers/handlers**, allowing you to consider relative ordering against them. On 4.0.x, custom lists start empty; do not rely on assuming every version passes lists in the same initial state.

This version difference is especially important when copying old `WsConfigurerAdapter` examples into a new project: the code may still run on some versions, yet emit deprecation warnings or produce unexpected resolver ordering.

### 3.1. Simplest configuration entry point

An example compatible with both **Spring-WS 4.0.x and 4.1.x**, implementing all three callbacks:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;

@Configuration
public class SoapCustomization implements WsConfigurer {
    private final EndpointInterceptor correlationInterceptor;

    public SoapCustomization(EndpointInterceptor correlationInterceptor) {
        this.correlationInterceptor = correlationInterceptor;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(correlationInterceptor);
    }

    @Override
    public void addArgumentResolvers(
            List<MethodArgumentResolver> argumentResolvers) {
        // No custom parameter types added in this example.
    }

    @Override
    public void addReturnValueHandlers(
            List<MethodReturnValueHandler> returnValueHandlers) {
        // Keep Spring-WS default handlers.
    }
}
```

The snippet assumes a suitable `EndpointInterceptor` bean is injected via the constructor; `@EnableWs` must be configured on **one infrastructure configuration class** in the same Spring context as shown later. If multiple `EndpointInterceptor` beans exist, use `@Qualifier` to select the exact one; do not inject by the general interface type if it causes ambiguous injection errors.

Note: the snippet uses `implements WsConfigurer` rather than extending `WsConfigurerAdapter`. Defining all callbacks preserves compatibility with the 4.0.x interface. Once the project is strictly on 4.1+, unused methods can be omitted.

### 3.2. Why is @EnableWs needed, and why only one enabling config?

`@EnableWs` imports `DelegatingWsConfiguration`, which builds on `WsConfigurationSupport` to set up SOAP server components. The delegating mechanism discovers beans of type `WsConfigurer` in the context and invokes their callbacks to customize the infrastructure.

An application **should have only one `@EnableWs` configuration** to avoid importing the same infrastructure configuration multiple times. However, there can be **multiple `WsConfigurer` beans** across different `@Configuration` classes to separate concerns—for example, separate validation configuration and tracing configuration.

Do not merely create a class implementing `WsConfigurer` while forgetting `@EnableWs` or placing it outside Spring component scanning; the callbacks will not be applied even though the class compiles.

## 4. Illustrative complete SOAP server configuration

This section uses **Spring Boot 3 + Jakarta Servlet-compatible Spring-WS** as an illustrative context. XML inputs follow a SOAP 1.1 contract; TLS, WS-Security, and repositories would be added separately.

### 4.1. XML contract: GetOrderRequest and GetOrderResponse

Suppose the XSD is stored at `src/main/resources/xsd/orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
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
```

This XSD focuses on the configuration flow. A real contract should constrain `orderId`, statuses, data types, faults, and namespaces according to business requirements; `status` is `xs:string` here for brevity, which does not mean an unconstrained string is the best design.

### 4.2. Enabling Spring-WS, registering the servlet, and publishing the WSDL

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class SoapInfrastructureConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {

        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setTargetNamespace("https://example.com/orders/v1");
        wsdl.setLocationUri("/ws");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
```

In the example configuration:

1. `@EnableWs` enables default components to discover and invoke `@Endpoint` beans.
2. `MessageDispatcherServlet` is registered for URL pattern `/ws/*`, acting as the entry point for SOAP HTTP requests.
3. The `XsdSchema` bean exposes the underlying schema for business messages.
4. The `DefaultWsdl11Definition` bean named `orders` can be published by the servlet at a path such as `/ws/orders.wsdl` per the mapping configuration.
5. `setTransformWsdlLocations(true)` helps adjust the address published in the WSDL based on the request URL; when running behind a reverse proxy, verify forwarded headers configuration, public host/scheme, and proxy trust policy rather than assuming the WSDL always gets the right public URL.

`DefaultWsdl11Definition` can infer operations from elements with `Request`/`Response` suffixes in the XSD. **This is the WSDL generation step, not the `WsConfigurer` registration step.** For WSDLs already committed to partners, inspect the generated WSDL or publish a static WSDL to avoid unintended changes after dependency upgrades.

### 4.3. Registering the XSD validation interceptor bean

The validation configuration is separated from the `@EnableWs` configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapValidationConfiguration {

    @Bean
    public PayloadValidatingInterceptor payloadValidatingInterceptor(
            XsdSchema ordersSchema) {

        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(false);
        return interceptor;
    }
}
```

On the **SOAP server**, `PayloadValidatingInterceptor` uses the schema to validate the **XML payload**, not the entire HTTP request or SOAP Headers. By default it validates requests and not responses; the example states that intent explicitly. If you set `setValidateResponse(true)`, thoroughly test valid responses, validation error handling, and Fault flows.

**Key point:** the `PayloadValidatingInterceptor` bean **is not attached to the chain merely by declaring `@Bean`**. It must be registered via `WsConfigurer.addInterceptors` as shown below.

### 4.4. Customizing the interceptor chain with WsConfigurer

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
public class SoapValidationConfigurer implements WsConfigurer {
    private final PayloadValidatingInterceptor validator;

    public SoapValidationConfigurer(PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }

    // The two methods below are required for WsConfigurer 4.0.x;
    // on 4.1+ they can be omitted because the interface provides default methods.
    @Override
    public void addArgumentResolvers(
            List<MethodArgumentResolver> argumentResolvers) {
    }

    @Override
    public void addReturnValueHandlers(
            List<MethodReturnValueHandler> returnValueHandlers) {
    }
}
```

Because `SoapValidationConfigurer` is a `@Configuration` bean discovered by Spring, the `@EnableWs` configuration in `SoapInfrastructureConfiguration` can pass this callback into the mapping infrastructure. Splitting classes this way also prevents circular dependencies when a `@Configuration` class injects via constructor a bean defined by `@Bean` in that same class.

### 4.5. Business endpoint still follows the contract

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "https://example.com/orders/v1";
    private final OrderQueryService orderQueryService;

    public OrderEndpoint(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        return orderQueryService.findAsContractResponse(
            request.getOrderId());
    }
}
```

`GetOrderRequest` and `GetOrderResponse` in the example are **JAXB types generated from the XSD**; `OrderQueryService` is an application-implemented service and still needs authorization checks. Compatible JAXB/OXM dependencies and endpoint adapters/processors are required; this snippet alone is not a runnable standalone project.

When a request traverses the server, routing is based on the **QName `{https://example.com/orders/v1}GetOrderRequest`** in the SOAP Body, not on the method name `getOrder` or the class name `SoapValidationConfigurer`.

## 5. addInterceptors: ordered cross-cutting processing

`EndpointInterceptor` provides hooks for requests, responses, Faults, and cycle completion. Interceptors apply shared rules across multiple endpoints instead of repeating them in business code.

| EndpointInterceptor callback | Meaning | What to avoid |
| --- | --- | --- |
| `handleRequest(context, endpoint)` | Processes the request before invoking the endpoint. Return `true` to continue or `false` to stop the chain per dispatcher rules. | Returning `false` without setting an appropriate response or SOAP Fault when the client expects a reply. |
| `handleResponse(context, endpoint)` | Processes a normal response. | Modifying the payload after it has been signed without accounting for XML Signature. |
| `handleFault(context, endpoint)` | Processes the case where the response is a SOAP Fault. | Logging secrets, stack traces, or customer data. |
| `afterCompletion(context, endpoint, exception)` | Cleans up per-lifecycle state/resources of interceptors. | Forgetting to clean up per-request resources or assuming the callback always runs for errors outside the dispatcher. |

### 5.1. Tracing and timing interceptor example

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.interceptor.EndpointInterceptorAdapter;

public final class RequestTimingInterceptor
        extends EndpointInterceptorAdapter {

    private static final Logger log =
        LoggerFactory.getLogger(RequestTimingInterceptor.class);
    private static final String START_KEY =
        RequestTimingInterceptor.class.getName() + ".startedAt";

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        context.setProperty(START_KEY, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        Object start = context.getProperty(START_KEY);
        if (start instanceof Long started) {
            long durationMillis =
                (System.nanoTime() - started) / 1_000_000L;

            log.info("SOAP endpoint finished in {} ms; failed={}",
                durationMillis, ex != null);
        }
        context.removeProperty(START_KEY);
    }
}
```

`MessageContext` stores properties scoped to **a single message** lifecycle, so the example avoids using a mutable field on the singleton interceptor to hold the start time; this prevents mixing data across concurrent requests. `System.nanoTime()` is suitable for measuring elapsed duration, not for representing business timestamps.

The code is a minimal metrics example; in production, use a metrics/tracing framework, include safe identifiers where permitted, and do not log full SOAP Envelopes or tokens. Errors occurring before the dispatcher selects an endpoint do not pass through these hooks, so servlet/gateway telemetry is needed for anything outside interceptor scope.

Registering it via `WsConfigurer`:

```java
@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    interceptors.add(requestTimingInterceptor);
    interceptors.add(payloadValidatingInterceptor);
}
```

The snippet above **illustrates replacing** the body of the earlier `addInterceptors` method; it assumes both interceptors are injected as beans. Do not copy multiple methods with the same signature into one class. **The insertion order in the list matters** for the request path and response/Fault callbacks; maintain an intentional order, test the branches, and do not casually rely on ordering across multiple independent `WsConfigurer` beans.

### 5.2. Interceptor order is part of the policy

Suppose a system enforces three rules:

1. Verify message security data using a configured WS-Security interceptor.
2. Validate the request payload against the XSD.
3. Record trace/metric data containing no sensitive information.

Choosing the order depends on the trust model, signatures, logging rules, and processing cost. An **illustrative** configuration might look like:

```java
@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    interceptors.add(wss4jSecurityInterceptor);
    interceptors.add(payloadValidatingInterceptor);
    interceptors.add(requestTimingInterceptor);
}
```

This is an **illustrative method body**, not complete code: the beans must be injected, and `wss4jSecurityInterceptor` must actually be configured with security actions, signatures, timestamps, certificates/truststore, callback handler, and policy. **Merely adding an interceptor object named "security" to the chain does not automatically provide security.**

The order above is only a design example; requirements to log/trace from the start of a request may put tracing before validation, while still forbidding logging sensitive payloads before protection policies apply. When using multiple `WsConfigurer` beans, do not assume they are invoked in Java file order or component-scan order; consolidate order-dependent parts into a single explicit configuration and test it.

### 5.3. What does returning false mean?

When `handleRequest` returns `false`, the dispatcher assumes the interceptor handled the situation and **stops invoking subsequent interceptors or the target endpoint**. This is not a way of "throwing an exception" that automatically generates a standard SOAP Fault.

For example, if an interceptor rejects a request by only returning:

```java
@Override
public boolean handleRequest(MessageContext context, Object endpoint) {
    if (requestIsRejected(context)) {
        return false; // Does not show any SOAP response/Fault being created.
    }
    return true;
}
```

then this example is **not a complete rejection mechanism**. In real integrations, use an interceptor or exception-resolver mechanism that builds an error response matching the SOAP version and contract, or set a response via the appropriate SOAP API before halting the chain. Avoid leaving the client waiting for an ambiguous reply.

For `handleResponse` and `handleFault`, returning `false` can also halt sending the response per the dispatcher's rules; do not use it carelessly without understanding the full callback lifecycle.

### 5.4. Do not confuse endpoint interceptors with other interceptors

| Type | Which side? | Primary effect |
| --- | --- | --- |
| **`EndpointInterceptor`** | SOAP server | Hooks before/after the server invokes an endpoint via endpoint mapping. |
| **`ClientInterceptor`** | SOAP client (`WebServiceTemplate`) | Hooks when the client sends requests or receives responses/Faults. |
| **Spring MVC `HandlerInterceptor`** | Servlet MVC HTTP controllers | Intercepts MVC handler invocations; does not automatically intercept SOAP `MessageDispatcherServlet`. |
| **Servlet Filter** | HTTP transport/container | Applies to HTTP URL patterns, e.g., headers, logging, security chains. |
| **Security / WS-Security interceptor** | Server or client depending on type | Verifies/applies tokens, signatures, and SOAP message policies as configured. |

A project may need **both HTTP filters and `EndpointInterceptor`**, with each component assigned a specific role. Do not try to use `WsConfigurer.addInterceptors` to replace every feature of servlet security or client transport.

## 6. addArgumentResolvers: adding parameter types for @Endpoint

Spring-WS has built-in ways to bind endpoint parameters: `@RequestPayload` for XML/JAXB payloads, `MessageContext`, XML Source/DOM types, and header types depending on the adapter. When you need a domain-specific parameter type, you can write a `MethodArgumentResolver` and register it via `WsConfigurer`.

### 6.1. Scenario: passing a request trace ID into the endpoint

Suppose an upstream interceptor has normalized a trace ID into `MessageContext` under the key `trace.id`. We want to declare:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request,
        @RequestTraceId String traceId) {

    return service.getOrder(request.getOrderId(), traceId);
}
```

`@RequestTraceId` is a **project-defined custom annotation**, not a built-in Spring-WS annotation. A resolver is needed to support that parameter type.

### 6.2. Creating the annotation and MethodArgumentResolver

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
public @interface RequestTraceId {
}
```

```java
import org.springframework.core.MethodParameter;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;

public final class RequestTraceIdResolver
        implements MethodArgumentResolver {

    @Override
    public boolean supportsParameter(MethodParameter parameter) {
        return parameter.hasParameterAnnotation(RequestTraceId.class)
            && String.class.equals(parameter.getParameterType());
    }

    @Override
    public Object resolveArgument(
            MessageContext context, MethodParameter parameter) {

        Object traceId = context.getProperty("trace.id");
        if (traceId instanceof String text && !text.isBlank()) {
            return text;
        }
        throw new IllegalStateException(
            "Trace ID has not been normalized before invoking endpoint");
    }
}
```

This clearly illustrates two responsibilities:

- `supportsParameter` checks both the annotation and the Java type; never return `true` for every `String`, or it will hijack other parameters.
- `resolveArgument` retrieves data **already normalized and validated per policy** from `MessageContext`, rather than directly trusting an arbitrary value in the SOAP Header/Body.

`IllegalStateException` here illustrates a configuration error when the system has not populated the trace ID into the context; a real application must ensure the interceptor supplies the value and errors are mapped appropriately without leaking internal messages into SOAP Faults. A trace ID is **observability metadata**, not proof of authentication or authorization.

To make the example work, provide an interceptor that safely initializes a per-request trace ID:

```java
import java.util.UUID;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.interceptor.EndpointInterceptorAdapter;

public final class TraceIdInitializer
        extends EndpointInterceptorAdapter {

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        context.setProperty("trace.id", UUID.randomUUID().toString());
        return true;
    }
}
```

This is a **server-generated trace ID** example. If accepting a partner-supplied correlation ID via a SOAP Header or HTTP header, validate its format, length, trusted source, spoofing risk, and logging rules. Never use the example's self-generated UUID as a caller identity.

### 6.3. Registering the resolver via WsConfigurer

```java
@Override
public void addArgumentResolvers(
        List<MethodArgumentResolver> argumentResolvers) {
    argumentResolvers.add(requestTraceIdResolver);
}

@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    interceptors.add(traceIdInitializer);
    interceptors.add(payloadValidatingInterceptor);
}
```

These are snippets of a `WsConfigurer` with injected beans, **not a complete class**. Ensure the interceptor sets the property before the resolver reads it and `@RequestTraceId` is placed on the right parameter.

**Important limitation:** this callback **adds** custom argument resolvers to the appropriate infrastructure. It does not change the XML contract; `@RequestTraceId` is only a mechanism to pass already-normalized Java data into the endpoint. If no custom annotation is needed, reading `MessageContext` or handling it in an application service is sometimes simpler.

### 6.4. Resolver ordering differences between Spring-WS 4.0 and 4.1

- In **4.0.x**, the list received by `addArgumentResolvers` is initially for **custom resolvers** and is normally empty; built-in resolvers are combined by the adapter's internal mechanism.
- In **4.1+**, the list provided to the callback may already contain **default resolvers**; appending `requestTraceIdResolver` to the end gives it lower precedence than built-ins, whereas inserting at the beginning evaluates the custom resolver before defaults.

Therefore, never call `argumentResolvers.clear()` as a generic "starting boilerplate": on Spring-WS 4.1+, this can **wipe out the default resolvers themselves**, breaking `@RequestPayload` and previously working parameter types. When a custom resolver has a narrow `supportsParameter`, appending to the list is least intrusive; if you truly intend to replace built-in behavior, understand your version's API and test the impact scope.

## 7. addReturnValueHandlers: when the return type is not supported by default

For a typical contract-first endpoint:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    return mapper.toResponse(service.getOrder(request.getOrderId()));
}
```

JAXB/XML return types are supported by Spring-WS depending on the type and adapter configuration. **Do not build a custom handler simply because you saw `addReturnValueHandlers` in the interface.**

A `MethodReturnValueHandler` is useful only when the application intentionally returns a **special Java type** and wants to transform it into a contract-compliant SOAP response, rather than mapping to a JAXB DTO before returning.

The interface has two core methods:

```java
import org.springframework.core.MethodParameter;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;

// Signature illustration; not a complete implementation class.
boolean supportsReturnType(MethodParameter returnType);

void handleReturnValue(
    MessageContext context,
    MethodParameter returnType,
    Object returnValue) throws Exception;
```

When implementing:

1. `supportsReturnType` must identify **precisely** the type/annotation supported by the handler.
2. `handleReturnValue` must produce a payload with the **right QName, namespace, and XSD/WSDL structure** in the SOAP response; never serialize an arbitrary XML string from untrusted data.
3. If using JAXB, prefer an appropriate mapper/JAXB marshaller over unsafe hand-crafted XML.
4. Handle errors using an appropriate SOAP Fault strategy; do not overwrite an already-created Fault without checking policy.
5. Test handler ordering if a return type could simultaneously be supported by a default handler.

Registration takes the form:

```java
@Override
public void addReturnValueHandlers(
        List<MethodReturnValueHandler> returnValueHandlers) {
    returnValueHandlers.add(customOrderReturnValueHandler);
}
```

This assumes `customOrderReturnValueHandler` is a custom bean implementing both methods and emitting valid XML; it is not a built-in Spring-WS class. In most **contract-first** SOAP services, the easiest pattern to maintain remains **application result → mapper → JAXB response type → `@ResponsePayload`**.

### 7.1. Do not alter default handlers unintentionally

Like argument resolvers, starting in Spring-WS **4.1** the return handlers list in the callback may already contain default handlers, so calling `clear()` or reordering can cause broad behavioral changes. On some earlier versions, the callback receives an initially empty custom list that is merged later. Identify your exact version, add only what is needed, and maintain tests for existing return value types.

If you need deeper control than `WsConfigurer` provides, you may need to customize `WsConfigurationSupport` / `DelegatingWsConfiguration` or `DefaultMethodEndpointAdapter` according to your version. That is an infrastructure architecture change, not a reason to clear all built-in handlers from a callback.

## 8. Security, schema, and SOAP Fault boundaries when using WsConfigurer

Adjusting the interceptor chain helps enforce cross-cutting rules, but not every concern should be stuffed into the same callback. Layer responsibilities properly.

| Concern | Appropriate component | Why not rely solely on WsConfigurer? |
| --- | --- | --- |
| **HTTPS/TLS** | Web container, gateway, message sender, and certificate configuration. | `WsConfigurer` does not open TLS sockets or configure truststores for connections. |
| **mTLS** | Container/proxy and client certificate verification policy. | Part of transport protection before the message is routed to the SOAP endpoint. |
| **WS-Security** | Appropriate security interceptor with policy, WSS4J, tokens, timestamps, and trust config. | `addInterceptors` only *registers* the interceptor; it does not fully configure signature/certificate verification. |
| **Validate SOAP Body against XSD** | Server-side `PayloadValidatingInterceptor` or appropriate validation mechanism. | Enabled via callback, yet requires a valid XSD, initialized bean, error policy, and tests. |
| **SOAP Header `mustUnderstand`** | SOAP processing layer and components supporting the corresponding header block. | A dedicated SOAP protocol rule; reading a field alone does not mean compliance. |
| **Business authorization** | Security context + application service + resource-specific checks. | Schema validity or token presence does not prove the caller may view a given order. |
| **SOAP Fault** | Exception resolvers/fault handlers, security interceptors, and schema error handling. | Not every error should have its Fault manually crafted by an interceptor. |
| **XML parser hardening** | Parser/transformer/schema resolver, infrastructure limits, patched dependencies. | Interceptors may execute only after the XML message has already been parsed. |

### 8.1. A SOAP Fault is not a raw Java exception sent verbatim

For example, if a request contains an invalid `orderId`, the schema validator can intercept it before the endpoint and generate a sender-side SOAP Fault according to configuration. If the order does not exist, the application service can throw a dedicated exception, and a resolver converts it into a Fault with stable QName/code/reason/detail.

These cases are **distinct**:

1. **Wrong SOAP Envelope version:** can trigger `VersionMismatch` before the endpoint runs.
2. **Unsupported `mustUnderstand` header:** can trigger `MustUnderstand` at the SOAP processing layer.
3. **Body violates XSD:** can produce a validation error per Spring-WS policy.
4. **Schema-valid request that is unauthorized or missing data:** business/security error requiring its own Fault rules.
5. **System error:** must not leak connection strings, stack traces, table names, secrets, or token contents in `detail`.

When a SOAP client uses `WebServiceTemplate`, Faults are received and processed via **client-side fault handling**, not through the server's `WsConfigurer`.

### 8.2. Be careful with logging and XML signatures

An interceptor logging the entire SOAP Envelope can write WS-Security tokens, personal data, and signatures into logs. Beyond sensitive-data exposure, modifying XML nodes after verification or signing can cause the application to consume **different data than what was cryptographically protected**.

Safe implementation guidelines:

- Prefer logging the QName, normalized trace ID, duration, overall outcome, and public error code.
- Log payloads only for approved diagnostic needs, filtering/redacting sensitive fields.
- Ensure WS-Security signature verification applies to the **exact node consumed by business logic**.
- Never execute untrusted attributes or content from SOAP Headers/Body, even when an interceptor can read them.
- Enforce byte limits, XML depth limits, element counts, processing timeouts, and policies preventing unintended external entity/schema access.

### 8.3. Server and client have two separate interceptor chains by default

Suppose the server registers a `PayloadValidatingInterceptor` in `WsConfigurer`. That **does not mean** a SOAP client in the same application automatically validates its requests/responses. The client needs independent configuration, such as a `WebServiceTemplate` with an appropriate marshaller and `ClientInterceptor`. Sharing the word "interceptor" does not create a shared lifecycle or hook.

## 9. Multiple WsConfigurers and advanced configuration needs

Spring-WS allows multiple `WsConfigurer` beans to split configuration. However, there are design limits you should manage intentionally.

### 9.1. Using multiple beans does not guarantee desired ordering

Suppose a project has:

```text
SoapInfrastructureConfiguration   → @EnableWs (only one place)
SchemaValidationConfigurer        → implements WsConfigurer
SecurityConfigurer                → implements WsConfigurer
TracingConfigurer                 → implements WsConfigurer
```

The Spring context discovers the configurers and invokes their callbacks. However, for policies requiring strict order—such as security before payload processing—do not rely on class names, filenames, or component-scan order. **When order is a business/security requirement, centralize interceptor registration in one callback with explicit ordering**, or verify the exact ordering mechanism of your specific version/component and lock it down with tests.

### 9.2. Distinguishing infrastructure changes from contract changes

| Requirement | Where to change? |
| --- | --- |
| Add a tracing step for all SOAP endpoints | `WsConfigurer.addInterceptors`. |
| Endpoint needs a custom parameter annotation | `addArgumentResolvers`. |
| Endpoint returns a Java type existing handlers do not support | `addReturnValueHandlers`, when genuinely needed. |
| Change `/ws/*` URI or servlet configuration | `MessageDispatcherServlet` / servlet registration. |
| Publish an additional `CancelOrder` operation | XSD/WSDL + endpoint `@PayloadRoot` / mapping. |
| Change SOAP payload namespace or XML fields | XSD/WSDL and JAXB mapping; potentially a breaking change. |
| Choose SOAP 1.1 or SOAP 1.2 | SOAP message factory, binding/transport, and corresponding policy. |
| Rotate certificates or enable mTLS | Transport/container/gateway/security config. |
| Add a JPA column to the orders table | Domain/persistence + mapper; do not automatically alter the SOAP contract. |

If a change appears to require modifying `WsConfigurer`, WSDL, schema, and the SOAP client all at once, identify the **true root reason** for each change. Do not use arbitrary interceptors to mask a QName mismatch between requests and the contract.

### 9.3. When is WsConfigurationSupport needed?

`WsConfigurer` intentionally provides **three main extension points**, rather than exposing every detail of infrastructure beans. If you need deeper control over default endpoint mappings, adapters, or exception resolvers, Spring-WS offers `WsConfigurationSupport` and related configuration classes.

An advanced approach—**chosen as an alternative to `@EnableWs`**, never placed alongside another default enabling import—looks like:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurationSupport;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
public class AdvancedWsConfiguration extends WsConfigurationSupport {

    @Override
    protected void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(customEndpointInterceptor());
    }

    private EndpointInterceptor customEndpointInterceptor() {
        // Return a properly configured interceptor, e.g., from a bean.
        throw new UnsupportedOperationException("Conceptual example");
    }
}
```

This is an **illustrative skeleton**, intentionally not runnable configuration: `customEndpointInterceptor()` must be replaced by a real bean, managing lifecycle and other components. Notably, **do not put `@EnableWs` on this class** when directly extending the base configuration class. This advanced approach requires reading and verifying the exact version's API; it is rarely needed if you are only adding validation or tracing.

> For typical needs, prefer `@EnableWs` + `WsConfigurer` over copying/overriding all infrastructure beans. Deep customization without tests can easily break default endpoint mappings or disrupt processing order.

## 10. Testing WsConfigurer configurations

A callback may be invoked properly in Java and still fail to apply to real SOAP requests. Your test suite should separate **interceptor/resolver unit tests**, **server integration tests**, and **HTTP/deployment tests**.

### 10.1. Testing an individual interceptor's behavior

For `RequestTimingInterceptor`, unit tests should verify:

- `handleRequest` stores the start property in `MessageContext` and returns `true`.
- `afterCompletion` does not throw when the property is absent.
- No mutable instance field holds per-request state.
- Sensitive payloads/tokens are not logged.

For data-checking or policy interceptors, test both **accept** and **reject** branches, verifying the exact SOAP Fault or contract-compliant response—not just a boolean return value.

### 10.2. Testing endpoints with MockWebServiceClient

Spring-WS provides `MockWebServiceClient` to dispatch requests into the server's `MessageDispatcher` infrastructure in tests. Example test logic with an `ApplicationContext` containing configuration, interceptors, and a mocked service:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource request = new StringSource("""
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-2026-001</ord:orderId>
    </ord:GetOrderRequest>
    """);

StringSource expected = new StringSource("""
    <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-2026-001</ord:orderId>
      <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
    """);

client.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(payload(expected));
```

This is a **test body snippet**, excluding the JUnit class, `ApplicationContext` setup, and service mocking needed to produce the expected response. It is useful for verifying that mappings, adapters, resolvers, and interceptors work **within the test context**.

Try an additional payload missing `orderId`:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1"/>
```

With `PayloadValidatingInterceptor` registered and the XSD from section 4, this request must be treated as **invalid**. The test should verify a sender-side SOAP Fault is returned per the SOAP version/configuration, and **the application service is never invoked**.

Matchers such as `ResponseMatchers.clientOrSenderFault()`, `serverOrReceiverFault()`, and `mustUnderstandFault()` can help assert the SOAP Fault type in the appropriate context. If an exception resolver or security interceptor has custom policies, Fault expectations must follow the system's contract.

### 10.3. Testing argument resolver callbacks

For `@RequestTraceId`:

1. Send a request so `TraceIdInitializer` populates `trace.id`.
2. Use an endpoint test/mock to verify the `@RequestTraceId String` parameter was supplied.
3. Confirm a request missing the property—when exercising the resolver directly—triggers the expected configuration error.
4. Confirm the resolver does **not** bind unannotated `String` parameters.
5. Re-test when upgrading Spring-WS 4.0 → 4.1 to catch resolver ordering changes.

If adding a custom return value handler, verify the response element has the right QName/XSD and ensure default JAXB handlers still process other endpoints.

### 10.4. Testing HTTP, WSDL, and security outside MockWebServiceClient

`MockWebServiceClient` is useful at the dispatcher layer, yet **does not replace** real HTTP path verification:

- Does `GET /ws/orders.wsdl` publish the right WSDL? Does `soap:address` have the right public host, HTTPS scheme, and URL behind the reverse proxy?
- Does `POST /ws` or the actual binding URL accept SOAP requests with the right version, content type, and SOAPAction per the contract?
- Do TLS/mTLS certificates, truststores, reverse proxies, and forwarded headers work?
- Is a request missing or carrying an invalid WS-Security token/signature rejected?
- Does an unhandled `mustUnderstand` header produce the corresponding Fault?
- Are schema errors, business errors, and server errors returned with the right code/reason/detail for the SOAP version?
- Is sensitive data ever written to application logs, access logs, traces, or metric labels?

### 10.5. Configuration change test matrix

| Scenario | What to verify |
| --- | --- |
| `PayloadValidatingInterceptor` not registered | Test catches the missing validation rather than giving false confidence. |
| Interceptor registered properly | XSD-invalid request is rejected before reaching business logic. |
| Custom resolver added | Endpoint with custom annotation receives right data; default parameters still work. |
| Custom handler added | New return type works; existing JAXB responses remain valid. |
| Two order-dependent interceptors | Processing and Fault behavior remain stable on success and error paths. |
| `GetOrderRequest` namespace changed | Mapping/contract test detects QName mismatch. |
| Upgrade Spring-WS 4.0 → 4.1 | Built-in resolvers/handlers are not lost due to accidental list clearing. |
| Upgrade JAXB/Jakarta libraries | Java ↔ XML payload QNames do not change, and prefixes are not treated as identity. |
| Deploy behind reverse proxy | WSDL publishes the right public address and transport security works. |

## 11. Common errors when customizing WsConfigurer

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| `addInterceptors` callback does not run | Missing `@EnableWs`, configurer is not a Spring bean, or outside scanned context. | Verify there is exactly one `@EnableWs` config and the `WsConfigurer` bean is discovered. |
| Interceptor bean exists, yet requests go straight to endpoint | Bean not added to list in `addInterceptors`, or a different endpoint mapping/config is active. | Check callback, mappings, and invocation chain in tests. |
| Servlet does not receive SOAP requests | `MessageDispatcherServlet` not registered, or URL mapping differs from where clients call. | Check `ServletRegistrationBean`, servlet path, reverse proxy, HTTP POST. |
| `GET /ws/orders.wsdl` returns error | Wrong WSDL bean name, servlet mapping, or missing schema/resource. | Check `DefaultWsdl11Definition`, `orders.xsd`, and published URL. |
| `No endpoint mapping found` | Body QName does not match `@PayloadRoot`, or endpoint bean was not created. | Check namespace URI/localName, `@Endpoint`, and component scanning. |
| XSD-invalid request still enters endpoint | `PayloadValidatingInterceptor` not attached to chain or missing right schema. | Check bean, `addInterceptors`, `setXsdSchema`, and test invalid requests. |
| SOAP Fault `MustUnderstand` | Mandatory Header present but node does not understand/process it properly. | Configure SOAP/WS-Security Header processing and check roles and policies. |
| Missing `MethodArgumentResolver` error for custom type | Resolver not registered, or `supportsParameter` does not match annotation/type. | Check callback and endpoint method signature. |
| `@RequestPayload` suddenly stops working after upgrade | Custom config called `clear()` on a list containing built-in resolvers in 4.1+. | Do not clear defaults; only add resolvers with narrow `supportsParameter`. |
| Wrong return handler intercepts type | `supportsReturnType` is too broad or precedence order is wrong. | Narrow the condition, check ordering, and preserve default handlers. |
| Circular dependency error at startup | `@Configuration` constructor-injects a bean defined via `@Bean` in the same class. | Separate the configurer from the bean-providing class or break the cycle. |
| Security config works on client but not server | Using `ClientInterceptor` instead of `EndpointInterceptor` or vice versa. | Identify the right side and corresponding bean. |
| WSDL has wrong `soap:address` behind proxy | WSDL transform and forwarded headers/public scheme not configured properly. | Test WSDL publication via external URL and proxy trust policy. |
| SOAP client JAXB error never seen by interceptor | Parse, marshalling, or transport error occurs before or outside the endpoint interceptor chain. | Separate logs, schema, JAXB, and transport, and test each layer independently. |

### 11.1. Error-type diagnostic flow

```mermaid
flowchart TD
    A["SOAP request failed"] --> B{"Did request reach right HTTP URL?"}
    B -->|No| C["Check servlet mapping / proxy / TLS"]
    B -->|Yes| D{"Does SOAP Body have right QName?"}
    D -->|No| E["Check XML namespace and @PayloadRoot"]
    D -->|Yes| F{"Did EndpointInterceptor run?"}
    F -->|No| G["Check @EnableWs, WsConfigurer bean, mapping"]
    F -->|Yes| H{"Did validation/security produce Fault?"}
    H -->|Yes| I["Check XSD, Header, signature, auth, and Fault"]
    H -->|No| J{"Did resolver/handler match right types?"}
    J -->|No| K["Check supportsParameter / supportsReturnType"]
    J -->|Yes| L["Check application service and XML response"]
```

A request can fail **before entering interceptors** due to parser errors, SOAP version mismatches, TLS failures, or servlet mapping; do not conclude an interceptor is broken simply because its callback logs did not appear.

## 12. Hands-on exercise: changing server policies

**Context:** The `GetOrder` service handles valid requests, yet occasionally receives requests missing `orderId`, lacking a trace ID, or carrying the wrong namespace. You are tasked with adding validation and tracing **without changing the XSD/WSDL**.

### Requirements

1. Create `SoapInfrastructureConfiguration` with `@EnableWs`, `MessageDispatcherServlet`, and `DefaultWsdl11Definition` as in section 4.
2. Put `orders.xsd` on the classpath and register `PayloadValidatingInterceptor`.
3. Create a `WsConfigurer` implementing `addInterceptors` to attach validation and a tracing interceptor in explicit order.
4. Write `@RequestTraceId` and `RequestTraceIdResolver` to pass the trace ID into the endpoint as a Java parameter without adding a field to the SOAP Body.
5. Use `MockWebServiceClient` to verify valid requests return `GetOrderResponse` in the right namespace.
6. Send a request missing `orderId`; ensure a Fault is returned and the application service does not run.
7. Send a request with namespace `.../orders/v2` while the endpoint remains on `.../v1`; observe the mapping error and explain why changing JAXB's `contextPath` does not fix it.
8. Check how the resolver callback list differs if upgrading Spring-WS from 4.0 to 4.1; do not call `clear()` and wipe default resolvers.
9. Finally, run HTTP/HTTPS, WSDL URL, SOAP Fault, log, and security policy checks matching the deployment environment.

### Acceptance criteria

The XML contract is unchanged; the server rejects XSD-invalid payloads and confirms interceptors/resolvers execute properly; sufficient tests exist for responses, Faults, QNames, and preserving default behavior. Framework upgrades must not alter wire formats or security policies without review.

## 13. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`WsConfigurer` is mandatory for every `@Endpoint`." | Many SOAP servers only need `@EnableWs` and default endpoint mappings; `WsConfigurer` is for customization when needed. |
| "Registering an interceptor only requires declaring `@Bean`." | It must be added to the appropriate chain via the callback or corresponding endpoint mapping. |
| "`@EnableWs` automatically registers the HTTP servlet and WSDL at every URL." | Servlet mapping, schema/WSDL beans, and deployment URLs must be configured and tested. |
| "`addInterceptors` is the same as Spring MVC interceptors." | These are Spring-WS server `EndpointInterceptor` instances. |
| "`EndpointInterceptor` is the same type as `ClientInterceptor`." | They belong to opposite sides and have different lifecycles. |
| "Returning `false` from `handleRequest` automatically creates a valid SOAP Fault." | The interceptor or another mechanism must explicitly build the appropriate response/Fault when halting processing. |
| "Using `WsConfigurer` means WS-Security is enabled." | You still must configure WSS4J, tokens, signatures, certificates, and authentication/authorization policies. |
| "`PayloadValidatingInterceptor` validates SOAP Headers too." | It primarily validates the XML payload; Headers have separate protocol/security handling. |
| "Adding a `MethodArgumentResolver` replaces all default resolvers." | The callback is for adding resolvers; from 4.1 onward the list may already include defaults. |
| "`WsConfigurerAdapter` is always the newest choice." | 4.1 deprecated the adapter; implement `WsConfigurer` directly when compatible. |
| "You can put `@EnableWs` in as many places as you want." | API docs guide toward a single enabling configuration, though multiple `WsConfigurer` beans are allowed. |
| "Renaming the Java endpoint method changes the SOAP operation." | SOAP dispatch primarily relies on payload QName or declared mappings, not Java method names. |

## 14. Pre-release checklist

- [ ] Both XSD/WSDL and JAXB code generation are managed under a **contract-first** workflow.
- [ ] The application has **exactly one `@EnableWs` location**, and `WsConfigurer` beans are discovered in the right context.
- [ ] `MessageDispatcherServlet` has the right URL mapping; WSDL/XSD are published at the right public addresses.
- [ ] `@PayloadRoot` matches the QName of the root element in the SOAP Body.
- [ ] `EndpointInterceptor` instances are explicitly registered with clear ordering and Fault policies.
- [ ] Schema validation uses the right XSD version; invalid requests are tested so they never reach business logic.
- [ ] WS-Security is **genuinely configured and verified**, not merely present as an interceptor bean.
- [ ] TLS, certificates/mTLS, reverse proxy, and trusted forwarded headers are verified separately.
- [ ] Custom resolvers have narrow `supportsParameter`; return handlers do not unintentionally override default XML types.
- [ ] Built-in resolvers/handlers are not cleared when upgrading Spring-WS 4.0 → 4.1.
- [ ] Endpoints are thread-safe beans; per-request state lives in `MessageContext` or an appropriate abstraction.
- [ ] SOAP Faults match the SOAP version and do not leak stack traces, tokens, or internal data.
- [ ] Unit tests exist for interceptors/resolvers, server tests via `MockWebServiceClient`, and real HTTP/security tests.
- [ ] Partner clients using older WSDLs/XSDs are tested for compatibility when updating server configuration.

## 15. Self-check questions

1. What infrastructure does `@EnableWs` import, and which extension points of that infrastructure does `WsConfigurer` affect?
2. What are the names, parameters, and responsibilities of the three primary callbacks in `WsConfigurer`?
3. Why does declaring `PayloadValidatingInterceptor` as a `@Bean` not guarantee it is invoked for every SOAP request?
4. If an interceptor returns `false` in `handleRequest`, what must you NOT assume about the reply sent to the SOAP client?
5. Why does `@RequestTraceId String` require a `MethodArgumentResolver` while `@RequestPayload GetOrderRequest` typically uses Spring-WS's built-in JAXB/payload mechanism?
6. Why can `argumentResolvers.clear()` cause failures specifically after upgrading Spring-WS from 4.0 to 4.1?
7. When should you use a `MethodReturnValueHandler` instead of simply returning a JAXB DTO from the endpoint?
8. Does `WsConfigurer` publish the WSDL at `/ws/orders.wsdl` or enable TLS/mTLS on its own?
9. Why is testing with `MockWebServiceClient` insufficient to prove the public WSDL URL and HTTPS certificates work?
10. A SOAP request contains `GetOrderRequest` with the right local name but wrong namespace: should you fix `@PayloadRoot`, the XSD, the client, or all of them? Analyze based on the published contract.
11. Why should per-request state like start time not be stored in a mutable field of a singleton interceptor?
12. If you need to modify default endpoint mapping beans directly in ways `WsConfigurer` does not support, which advanced configuration option should you consider and what are the corresponding risks?

## 16. API references and version verification

- Spring-WS `WsConfigurer` 4.0.x: [Javadoc interface](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/config/annotation/WsConfigurer.html).
- Spring-WS `WsConfigurer` 4.1.x: [Javadoc interface](https://docs.spring.io/spring-ws/docs/4.1.1/api/org/springframework/ws/config/annotation/WsConfigurer.html).
- `@EnableWs`: [Configuration Javadoc](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/config/annotation/EnableWs.html).
- `PayloadValidatingInterceptor`: [Server interceptor Javadoc](https://www.springframework.org/spring-ws/docs/4.0.x/api/org/springframework/ws/soap/server/endpoint/interceptor/PayloadValidatingInterceptor.html).
- `MockWebServiceClient`: [Server testing Javadoc](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/MockWebServiceClient.html).

These reference links identify **specific API versions** and do not imply your application runs those exact versions. In real implementations, verify the pinned dependency versions in your project and test against the exact Java/Spring Boot/Spring-WS/JAXB stack deployed.

**Key takeaway:** `WsConfigurer` is the way to **add behavior to the SOAP server infrastructure** activated by `@EnableWs` via the three callbacks `addInterceptors`, `addArgumentResolvers`, and `addReturnValueHandlers`. It keeps schema validation, tracing, and custom Java type handling separate from business endpoints, yet does not replace XSD/WSDL governance, SOAP Faults, XML security, WS-Security, certificates, HTTP transport, or compatibility testing. A correct configuration must be verified with **real SOAP messages**, especially on error paths and across framework upgrades.
