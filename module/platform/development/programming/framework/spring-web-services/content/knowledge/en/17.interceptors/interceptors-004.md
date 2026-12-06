# Registering Interceptors via WsConfigurer and XML Configuration

## 1. Problem Statement: Interceptors Must Be Placed in the Right Processing Chain

In **Spring Web Services (Spring-WS)**, SOAP services built **contract-first** typically rely on XSD/WSDL to define XML exchanges, JAXB to map data types, and `@Endpoint` to execute business logic. Alongside endpoint code, applications need shared cross-cutting tasks: XSD payload validation, WS-Security verification, timing measurement, SOAP Fault control, and observing partner communication.

**`EndpointInterceptor`** is the **SOAP server-side** extension point for those tasks. However, writing a class implementing `EndpointInterceptor` or declaring an interceptor bean **is not enough**: the bean must be **registered into Spring-WS's interceptor chain**. Two common configuration styles are:

1. **Java configuration:** implementing `WsConfigurer`, overriding `addInterceptors(...)`, and using `@EnableWs`.
2. **Spring XML configuration:** using the `sws` namespace with `<sws:annotation-driven/>` and `<sws:interceptors>`.

This lesson belongs to the **Interceptors** chapter and presents both registration approaches, when to choose each, interceptor lifecycle and execution order, attaching XSD validation, connections to SOAP clients, WS-Security, SOAP Faults, and tests needed for reliable enterprise integration.

**Immediate takeaway:** a server interceptor belongs to the **SOAP message processing flow after infrastructure receives the message**; it is not equivalent to a Servlet Filter, Spring MVC `HandlerInterceptor`, or client-side `ClientInterceptor`.

## 2. Position of Interceptors in Spring-WS Architecture

~~~mermaid
flowchart TD
    A["SOAP client / HTTP(S)"] --> B["Reverse proxy / Servlet container"]
    B --> C["MessageDispatcherServlet"]
    C --> D["WebServiceMessageFactory"]
    D --> E["MessageDispatcher + EndpointMapping"]
    E --> F["EndpointInterceptor chain"]
    F --> G{"Allow processing?"}
    G -- "Yes" --> H["EndpointAdapter"]
    H --> I["@Endpoint / business logic"]
    I --> J["Create SOAP response"]
    J --> K["Interceptors handle response / fault"]
    K --> L["Send message to client"]
    G -- "No" --> M["Stop chain; respond per configuration"]
    M --> L
~~~

This is an overview diagram, **not a guarantee that every callback runs in every failure case**. Whether an interceptor is invoked depends on whether an endpoint was mapped successfully, the interceptor's position in the chain, and how the dispatcher/resolver completes processing.

| Component | Responsibility | Example |
| --- | --- | --- |
| `MessageDispatcherServlet` | Spring-WS HTTP entry point | Servlet mapped to `/ws/*` |
| `EndpointMapping` | Selects endpoint by message content or action | `@PayloadRoot`, `@SoapAction` |
| **`EndpointInterceptor`** | Cross-cutting processing before/after endpoint and on Faults | Validation, tracing, policy checks |
| `EndpointAdapter` | Invokes the matching endpoint method | `@RequestPayload` → Java method |
| `EndpointExceptionResolver` | Converts certain exceptions to appropriate replies | SOAP Fault mapping |
| `ClientInterceptor` | SOAP client interception on `WebServiceTemplate` | Adding headers, inspecting partner responses |

**Finding the right endpoint does not mean interceptors were attached.** The `EndpointInterceptor` object must participate in the endpoint mapping configuration of the right Spring application context.

### 2.1. HTTP URLs and SOAP Mapping Are Different

For instance, a request arrives at `http://localhost:8080/ws/orders`, while Spring-WS selects the method by root QName `{urn:example:orders:v1}GetOrderRequest`. If the HTTP URL is wrong, the request may be blocked at the Servlet container **before any EndpointInterceptor runs**. If the root QName matches no endpoint, there may be no endpoint-bound interceptor chain to execute.

Therefore, **never rely solely on endpoint interceptors** to defend against HTTP-layer errors, bound request sizes, or protect XML parsers from XXE before parsing. HTTP/TLS/parser protections must be configured separately.

## 3. Four Callbacks of `EndpointInterceptor`

The `org.springframework.ws.server.EndpointInterceptor` interface has four core callbacks:

| Callback | Timing and Purpose | Return Value |
| --- | --- | --- |
| `handleRequest(MessageContext, Object)` | Processes request after endpoint is resolved | `true` to continue processing; `false` to stop |
| `handleResponse(MessageContext, Object)` | Processes response on the corresponding success path | `true` to continue processing; `false` to stop |
| `handleFault(MessageContext, Object)` | Processes SOAP Fault response when processing produces a Fault | `true` or `false` |
| `afterCompletion(MessageContext, Object, Exception)` | Cleans up resources and observes completion per dispatcher rules | `void` |

`MessageContext` holds request/response messages and per-exchange properties. It **is not a SOAP Envelope**. You can obtain `context.getRequest()` and check `instanceof SoapMessage` when needing SOAP-specific actions or headers.

### 3.1. Meaning of `true` and `false`

In `handleRequest`, returning `true` normally lets the dispatcher continue to remaining steps. Returning `false` prevents the endpoint from being invoked. However, **returning `false` does not guarantee a contract-compliant SOAP Fault was created**. An interceptor wishing to block a request must have a clear response mechanism; never leave the client with an incomplete response or unexplained silence.

Similarly, `handleResponse`/`handleFault` can affect chain continuation, so test when customizing. Do not abuse `return false` inside pure timing or logging interceptors.

### 3.2. Never Assume Every Callback Always Runs

A few examples:

- DNS or TLS failure occurs before HTTP: server interceptors do not run.
- HTTP URL does not reach the SOAP servlet: interceptors do not run.
- Severely malformed SOAP XML prevents the message factory from reading it: endpoint selection may not occur.
- Endpoint mapping finds no handler: endpoint-bound interceptors may not run.
- An earlier interceptor returns `false`: downstream interceptors and the endpoint do not necessarily run.
- Endpoint generates a SOAP Fault: `handleFault` may participate depending on dispatcher handling.

If something **must always run for every HTTP request**, including requests unmapped to any SOAP endpoint, use HTTP-layer mechanisms such as filters/gateways rather than assuming `EndpointInterceptor` covers everything.

## 4. End-to-End Example: OrderService Contract

To illustrate both registration methods, we use the same XSD at `src/main/resources/xsd/orders.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{4,12}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId"
                            type="tns:OrderIdType"/>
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
~~~

Contract-compliant XML request:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>ORD-1001</o:orderId>
</o:GetOrderRequest>
~~~

A request with the **correct root QName but invalid schema**:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>INVALID</o:orderId>
</o:GetOrderRequest>
~~~

`INVALID` violates `xs:pattern`. This is an important test: because the root QName is right, endpoint mapping resolves the handler, and the validator proves structural validation is active.

### 4.1. Illustrative Endpoint

~~~java
package example.orders.ws;

import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.transform.StringSource;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Source request) {
        // Pipeline test example; real business logic not implemented yet.
        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>FOUND</o:status>" +
                "</o:GetOrderResponse>");
    }
}
~~~

`@PayloadRoot` selects the handler by root element QName inside the SOAP Body. The sample endpoint intentionally returns a fixed status to focus on **interceptor configuration**; do not treat it as proof that order existence, permissions, or business errors were checked.

## 5. A Custom Interceptor: Thread-Safe Processing Timing

Because interceptors are typically managed as Spring **singletons**, never store per-request data in shared mutable fields:

~~~java
// WRONG: field can be overwritten by concurrent requests.
private long startNanos;
~~~

Instead, store the timestamp in the per-exchange `MessageContext`:

~~~java
package example.orders.ws;

import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class RequestTimingInterceptor
        implements EndpointInterceptor {

    private static final Logger log =
            LoggerFactory.getLogger(RequestTimingInterceptor.class);

    private static final String START_NANOS =
            RequestTimingInterceptor.class.getName() + ".startNanos";

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        context.setProperty(START_NANOS, System.nanoTime());
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        Object value = context.getProperty(START_NANOS);
        if (value instanceof Long) {
            long elapsedNanos =
                    System.nanoTime() - ((Long) value).longValue();
            long elapsedMillis =
                    TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
            log.info(
                    "SOAP endpoint completion: elapsedMs={}, exception={}",
                    elapsedMillis,
                    ex != null);
        }
    }
}
~~~

This is a **singleton-stateless** implementation. Timing state lives in `MessageContext` and is never shared across requests. `System.nanoTime()` is suited for measuring elapsed time, not calendar timestamps.

Note: logging in `afterCompletion` covers only execution paths where that callback runs; it is **not** a metric for HTTP requests failing prior to endpoint mapping. For end-to-end HTTP metrics, add filter, metrics, or gateway instrumentation.

### 5.1. Why Not Dump the Entire SOAP Message?

SOAP Headers can contain WS-Security tokens, signatures, and timestamps; Bodies can contain PII, account numbers, or payment data. In production, prefer permitted metadata such as correlation ID, operation, outcome, duration, and Fault code. Never enable full request/response logging merely to prove an interceptor ran.

## 6. Approach A: Registering via `WsConfigurer` and Java Configuration

In Spring applications using Java configuration, `@EnableWs` activates annotation-driven Spring-WS infrastructure; `WsConfigurer` provides the `addInterceptors(...)` hook to register `EndpointInterceptor` instances.

Assuming the Spring Boot project includes `spring-boot-starter-web-services`, an active Servlet mapping, and component scanning over `example.orders.ws`, we separate configuration into:

1. XSD/WSDL beans and `@EnableWs`.
2. Interceptor beans.
3. `WsConfigurer` registering interceptors in an intentional order.

Splitting classes avoids circular initialization dependencies and clarifies the difference between **a bean existing** and **a bean being in the chain**.

### 6.1. XSD/WSDL Configuration

~~~java
package example.orders.ws;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class OrderContractConfig {

    @Bean("ordersSchema")
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(
            @Qualifier("ordersSchema") XsdSchema schema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setServiceName("OrderService");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setLocationUri("/ws/orders");
        definition.setSchema(schema);
        definition.setCreateSoap11Binding(true);
        definition.setCreateSoap12Binding(false);
        return definition;
    }
}
~~~

In a Spring Boot example with SOAP servlet mapping `/ws/*`, a WSDL bean named `orders` is typically published at `/ws/orders.wsdl`; SOAP requests POST to `/ws/orders`. Verify the actual mapping, especially behind a reverse proxy or context path.

**An XSD bean serves two distinct purposes:** generating WSDL and performing validation. Declaring `ordersSchema` or the WSDL **does not automatically turn on validation**.

### 6.2. Declaring Validator and Timing Interceptor Beans

~~~java
package example.orders.ws;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class InterceptorBeansConfig {

    @Bean("requestTimingInterceptor")
    public RequestTimingInterceptor requestTimingInterceptor() {
        return new RequestTimingInterceptor();
    }

    @Bean("ordersPayloadValidator")
    public PayloadValidatingInterceptor ordersPayloadValidator(
            @Qualifier("ordersSchema") XsdSchema schema) {
        PayloadValidatingInterceptor interceptor =
                new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(schema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(false);
        return interceptor;
    }
}
~~~

`PayloadValidatingInterceptor` validates payloads against XSD once registered in the chain. `setValidateRequest(true)` enables request validation; `setValidateResponse(false)` keeps response validation off initially to focus on requests. For complete contract enforcement, enable response validation once you have tested handling of schema-invalid responses.

### 6.3. Registering Interceptors in `WsConfigurer`

~~~java
package example.orders.ws;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
public class OrderWsInterceptorConfig implements WsConfigurer {

    private final RequestTimingInterceptor timing;
    private final PayloadValidatingInterceptor validator;

    public OrderWsInterceptorConfig(
            @Qualifier("requestTimingInterceptor")
            RequestTimingInterceptor timing,
            @Qualifier("ordersPayloadValidator")
            PayloadValidatingInterceptor validator) {
        this.timing = timing;
        this.validator = validator;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(timing);
        interceptors.add(validator);
    }
}
~~~

**The decisive lines are `interceptors.add(...)`.** Simply creating the two `@Bean`s in section 6.2 without adding them to the chain gives no basis to assume requests are timed or validated.

With this setup:

- `@EnableWs` activates mapping/adapter infrastructure and `WsConfigurer` integration in the context.
- `@Configuration` brings `OrderWsInterceptorConfig` into the Spring context via component scanning.
- Constructor injection selects the exact two beans via `@Qualifier`.
- `addInterceptors` registers interceptors in the written order.
- The same `ordersSchema` both publishes the WSDL and validates requests.

**Avoid duplicate configurations:** do not simultaneously register custom endpoint mappings manually with separate interceptor lists while expecting all requests to pass through the `WsConfigurer` list. When using custom `EndpointMapping` beans, check each mapping's actual interceptor mechanism.

## 7. Approach B: Registering with Spring XML Configuration

Traditional Spring applications, often packaged as WARs, may use Spring bean XML and the `sws` namespace instead of `@EnableWs` + `WsConfigurer`. Java endpoints can still use `@Endpoint` and `@PayloadRoot`.

Example `/WEB-INF/spring-ws.xml` (loaded by the Servlet context):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:context="http://www.springframework.org/schema/context"
       xmlns:sws="http://www.springframework.org/schema/web-services"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         http://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/context
         http://www.springframework.org/schema/context/spring-context.xsd
         http://www.springframework.org/schema/web-services
         http://www.springframework.org/schema/web-services/web-services.xsd">

    <context:component-scan base-package="example.orders.ws"/>

    <sws:annotation-driven/>

    <bean id="ordersSchema"
          class="org.springframework.xml.xsd.SimpleXsdSchema">
        <constructor-arg value="classpath:xsd/orders.xsd"/>
    </bean>

    <bean id="orders"
          class="org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition">
        <property name="portTypeName" value="OrdersPort"/>
        <property name="serviceName" value="OrderService"/>
        <property name="targetNamespace"
                  value="urn:example:orders:v1"/>
        <property name="locationUri" value="/ws/orders"/>
        <property name="schema" ref="ordersSchema"/>
        <property name="createSoap11Binding" value="true"/>
        <property name="createSoap12Binding" value="false"/>
    </bean>

    <bean id="requestTimingInterceptor"
          class="example.orders.ws.RequestTimingInterceptor"/>

    <bean id="ordersPayloadValidator"
          class="org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor">
        <property name="xsdSchema" ref="ordersSchema"/>
        <property name="validateRequest" value="true"/>
        <property name="validateResponse" value="false"/>
    </bean>

    <sws:interceptors>
        <ref bean="requestTimingInterceptor"/>
        <ref bean="ordersPayloadValidator"/>
    </sws:interceptors>
</beans>
~~~

This XML comprises three functional parts:

1. **`<sws:annotation-driven/>`**: enables annotation-based `@Endpoint` processing under Spring-WS XML configuration.
2. **`<bean ...>`**: defines XSD, WSDL, and interceptor beans via Spring dependency injection.
3. **`<sws:interceptors>`**: **registers** interceptor beans with the corresponding endpoint mapping mechanism.

**If `<sws:interceptors>` is omitted, `requestTimingInterceptor` and `ordersPayloadValidator` still exist as beans, yet are not guaranteed to be invoked during SOAP processing.** Inspect the active configuration and test an XSD-invalid request.

### 7.1. Registering the Servlet in Traditional XML Applications

When deploying a WAR with `web.xml`, a typical declaration:

~~~xml
<servlet>
    <servlet-name>spring-ws</servlet-name>
    <servlet-class>
        org.springframework.ws.transport.http.MessageDispatcherServlet
    </servlet-class>
    <init-param>
        <param-name>contextConfigLocation</param-name>
        <param-value>/WEB-INF/spring-ws.xml</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>spring-ws</servlet-name>
    <url-pattern>/ws/*</url-pattern>
</servlet-mapping>
~~~

This is a **snippet inside the `web-app` element**, not an entire `web.xml`. It tells `MessageDispatcherServlet` to load its application context from `spring-ws.xml`. Spring/Servlet versions using Jakarta vs. legacy Java EE using `javax.servlet` have different compatibility rules; select the right stack for your container.

If the WAR deploys under context path `/order-service`, URLs become `/order-service/ws/orders.wsdl` and `/order-service/ws/orders`. Behind an external reverse proxy, the public address may differ; verify against `soap:address` in the WSDL.

### 7.2. Why Not Combine Both Approaches Blindly?

**Java `@EnableWs` + `WsConfigurer`** and **XML `<sws:annotation-driven/>` + `<sws:interceptors>`** are two equivalent infrastructure configuration strategies, not two mandatory steps to use together.

In the same context, enabling both without controlling registration risks creating duplicate mapping/adapter beans, two different interceptor lists, or duplicate invocations. Bugs may stay hidden until runtime request testing or upgrading Spring-WS.

**Recommendation:** a single SOAP servlet/context should adopt one clear annotation-infrastructure configuration strategy. If a project must mix XML and Java config, clarify **which context owns endpoint mappings** and inspect the final interceptor chain instead of assuming "Spring will merge them."

## 8. Comparing Both Registration Approaches

| Criterion | `WsConfigurer` + Java | Spring XML Namespace |
| --- | --- | --- |
| Enable endpoint annotations | `@EnableWs` | `<sws:annotation-driven/>` |
| Where interceptors are added | `addInterceptors(List<EndpointInterceptor>)` | `<sws:interceptors> ... </sws:interceptors>` |
| Property configuration | Method setters on objects/beans | `<property name="..." .../>` |
| Injecting XSD dependencies | `@Bean`, `@Qualifier` injection | `<bean id=...>`, `ref` |
| Java refactoring support | Type/method names supported by IDE | Centralized config without editing Java |
| Best suited for | Spring Boot, modern Java-config apps | WAR or existing Spring XML apps |
| Typical pitfalls | Bean created but not added to chain; wrong component scan | Bean declared without `sws:interceptors`; wrong schema namespace |
| Shared verification rule | Send real SOAP requests through the interceptors | Send real SOAP requests through the interceptors |

Neither approach makes XSD, WSDL, JAXB, or WS-Security "correct" if the contract or configuration content is flawed. What matters is **alignment with your project stack and easy verification of the active chain**.

## 9. Interceptor Order and Stopping the Processing Chain

Suppose in Java configuration:

~~~java
interceptors.add(timing);
interceptors.add(validator);
interceptors.add(security);
~~~

the **registration** order is timing, validator, security. Along execution paths, the interceptor chain follows pre/post callback rules and can stop when a callback returns `false`; response/Fault/completion paths do not simply run every callback in the same forward direction as requests.

Do not rely on an imagined diagram to verify security behavior. Check your Spring-WS version's behavior and test combinations:

- Valid request: which interceptors run and in what order?
- Validator rejects: does security run? Does the endpoint run?
- Security rejects: has the validator already read the Body? Are validation details leaked to an unauthenticated client?
- Endpoint throws an exception: which interceptors see the Fault, and which receive completion?
- Unmapped handler: does the endpoint chain run?

### 9.1. Example Responsibility Boundaries

| Interceptor | Responsibility | Avoid Doing |
| --- | --- | --- |
| Timing/tracing | Attach correlation metadata, measure elapsed time | Logging full SOAP Headers/Bodies |
| `PayloadValidatingInterceptor` | Validate XML against XSD | Evaluating caller authorization |
| WS-Security interceptor | Verify tokens, timestamps, signatures, policy | Inferring XSD validity solely from a signature |
| Custom authorization | Verify operation and business resource permissions | Trusting only URL or client-set SOAPAction |
| Business endpoint | Execute controlled business logic | Manually parsing raw XML when safe contract/binding exists |

No single order fits every application. Some systems check authentication before returning detailed XSD errors to avoid leaking schema structure; others run lightweight structural checks early to avoid costly security processing. Design based on your **threat model**, SOAP stack capabilities, and thorough testing—not just swapping `add` lines.

### 9.2. When an Interceptor Returns `false`

An interceptor can actively block processing. However, **blocking does not automatically mean a valid SOAP Fault was returned**. For authorization or validation failures, prefer supported components with explicit Fault generation; if writing custom code, ensure the response includes code/reason/detail matching your SOAP version and contract.

SOAP 1.1 uses `faultcode`/`faultstring`/`detail`; SOAP 1.2 uses `Code`/`Reason`/`Detail`. Never convert a SOAP 1.1 Fault XML to SOAP 1.2 merely by swapping the Envelope namespace.

## 10. Which Application Context Manages the Interceptors?

In a simple Spring Boot setup, application config, endpoints, and the servlet may share a single `ApplicationContext`. In a traditional WAR, `MessageDispatcherServlet` may create a **child WebApplicationContext** loading its own XML, while the root context holds business services and shared beans.

Verify:

1. Which context holds `@Endpoint` and `EndpointMapping` beans?
2. Where is `@EnableWs` or `<sws:annotation-driven/>` enabled?
3. Are interceptor beans in the same context or visible via parent/child hierarchy?
4. Is `WsConfigurer` discovered and applied to the Spring-WS infrastructure handling requests?
5. Is there a second servlet or context handling the same path without these interceptors?

**Very common bug:** an interceptor bean appears when inspecting a Spring context, yet real requests hit a SOAP servlet backed by a different context. Always **verify by sending requests through the pipeline**, not just asserting bean existence.

### 10.1. Spring MVC and Spring-WS Do Not Share Interceptor Types

In an application with both REST and SOAP:

~~~text
HTTP requests
    ├── DispatcherServlet        → Spring MVC HandlerInterceptor
    └── MessageDispatcherServlet → Spring-WS EndpointInterceptor
~~~

`WebMvcConfigurer.addInterceptors(...)` registers interceptors for Spring MVC and **does not apply to Spring-WS SOAP endpoints**. Conversely, `WsConfigurer.addInterceptors(...)` does not intercept REST controllers. If a policy must span both, place it at an appropriate shared layer such as Servlet Filters or security integration, and test each stack.

## 11. Registering Interceptors per Service or Operation

One SOAP servlet may serve multiple contracts:

- `GetOrderRequest` in `urn:example:orders:v1`.
- `CreateInvoiceRequest` in `urn:example:invoices:v1`.

If a `PayloadValidatingInterceptor` configured with **only the orders XSD** is registered for every endpoint, invoice requests may be rejected even when valid against the invoices XSD.

Renaming WSDL URLs or Java classes will not solve this. Select **schemas and interceptor scoping** matching the served requests.

Strategies:

1. **A matching schema set:** configure multi-XSD/namespace support with a trusted resolver.
2. **Endpoint-group interceptors:** use conditional endpoint mapping/interceptor mechanisms supported by your Spring-WS version, ensuring predicates check exact QName/action.
3. **Separate SOAP servlets/contexts:** strongly distinct contracts can be isolated with dedicated chains and security policies.
4. **Custom schema-selecting interceptor:** only when necessary, accompanied by tests and ensuring input is never trusted blindly.

The example in section 7 shows **global interceptor registration**. Do not apply `ordersPayloadValidator` across different namespaces and treat it as proper validation.

### 11.1. `xs:include` and `xs:import`

When a service splits across multiple XSD files, distinguish:

- `xs:include`: combines schemas sharing the same target namespace (or compatible chameleon schemas).
- `xs:import`: references types/elements from a different namespace.

Configure proper resource resolvers and schema collections. Never enable unrestricted external URL fetching merely because an XSD contains `schemaLocation`. Package reviewed XSDs with the application or use a trusted internal schema repository, and test imports/includes in packaged JAR/WAR builds.

## 12. Server Interceptors vs. `ClientInterceptor`

Within the same application, the server can receive SOAP requests while using `WebServiceTemplate` to call partners. Distinguish both interfaces:

| Purpose | Server | Client |
| --- | --- | --- |
| Interface | `EndpointInterceptor` | `ClientInterceptor` |
| Position | `MessageDispatcher` request/response path | `WebServiceTemplate` send/receive path |
| Typical registration | `WsConfigurer` or `sws:interceptors` | `WebServiceTemplate.setInterceptors(...)` or builder/config |
| Examples | Request XSD validation, server security header checks | Adding client WS-Security headers, inspecting responses |
| Automatically applied by `WsConfigurer`? | Yes, within the right Spring-WS config | **No** |

Illustrative client-side configuration:

~~~java
WebServiceTemplate template = new WebServiceTemplate();
template.setMarshaller(marshaller);
template.setUnmarshaller(marshaller);
template.setInterceptors(new ClientInterceptor[] {
        auditClientInterceptor
});
~~~

`marshaller` and `auditClientInterceptor` are application-configured beans; this snippet omits SOAP message factory, endpoint URL, HTTP sender, timeouts, certificates, and policies. **Never force an `EndpointInterceptor` into `ClientInterceptor[]`** or expect it to run when the template sends requests.

## 13. XSD Validation, XML Security, and WS-Security Must Work Together

Registering interceptors is configuration, while **what each interceptor does** determines actual security:

### 13.1. XSD Validation

`PayloadValidatingInterceptor` can validate `GetOrderRequest` against the XSD, such as `orderId` patterns and element ordering. However:

- It does not validate SOAP Headers per security policy.
- It does not prove the caller is authorized to query an order.
- It does not automatically turn every exception into WSDL-defined Fault details.
- A request with the wrong root QName may fail mapping before the interceptor ever runs.

### 13.2. XML Parser Security

Incoming XML payloads must be read by a hardened parser/message factory: restricting external entities, external DTD/schema access, payload size, and processing resources. **XXE can trigger at parse time before an XSD interceptor inspects the message**, so never treat an interceptor as your sole XXE or SSRF defense.

### 13.3. WS-Security and Certificates

A WS-Security interceptor verifies digital signatures, username tokens, timestamps, or configured policies, typically operating on SOAP Headers. TLS/mTLS secures the transport channel and HTTP/TLS certificates; it does not automatically replace message-level signatures.

When configuring WS-Security:

- Use libraries/interceptors compatible with your Spring-WS and WSS4J versions.
- Protect and restrict access to keystores/truststores.
- Define signed parts, algorithms, clock skew, and replay policies per contract.
- Never alter signed XML in ways that break integrity.
- Never log tokens, passwords, private keys, or full signed payloads.

### 13.4. SOAP Faults

Blocking requests via validation or security must produce policy-compliant responses. SOAP Faults can originate from interceptors, SOAP processors, or `EndpointExceptionResolver`. **Never assume every `Exception` thrown from an interceptor automatically becomes a typed Fault with business `detail`**. Define an error contract and test real failure branches.

## 14. Testing Registration: How to Prove Interceptors Actually Run

Reading Java/XML code or inspecting bean lists **is not enough**. Tests must send messages through Spring-WS infrastructure with active interceptor mappings.

### 14.1. Positive Test: Valid Request

In Spring-WS you can use `MockWebServiceClient`:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

class OrderInterceptorIntegrationTest {

    @Autowired
    ApplicationContext context;

    @Test
    void acceptsValidOrder() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        String xml =
                "<o:GetOrderRequest " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:orderId>ORD-1001</o:orderId>" +
                "</o:GetOrderRequest>";

        client.sendRequest(
                withPayload(new StringSource(xml)))
              .andExpect(noFault());
    }
}
~~~

This test assumes the class runs in a real **Spring test context** containing `@EnableWs` or XML namespace configuration, endpoints, and interceptors (e.g., via `@SpringBootTest` or equivalent test setup). `@Autowired` alone does not boot a context. You also need compatible Spring-WS test dependencies, since not every test starter includes all SOAP test utilities.

**A `noFault()` test only shows this request succeeded; it does not prove the validator ran.** To verify interceptors, add negative tests and/or a controlled spy/counter interceptor.

### 14.2. Negative Test: Right Root, XSD-Invalid Data

Send:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>BAD-ID</o:orderId>
</o:GetOrderRequest>
~~~

The root QName still matches `@PayloadRoot`, while `orderId` violates `xs:pattern`. The test should verify:

1. The request is rejected by the validator rather than entering the endpoint as a success.
2. The response is a configured SOAP error, not a successful `GetOrderResponse`.
3. No stack traces, secrets, or internal resource details appear in the Fault.
4. Temporarily removing the validator in a **controlled test configuration** changes the negative test outcome; this strongly catches "bean exists but was not registered."

If the default implementation returns a Client/Sender SOAP Fault, use the corresponding Spring-WS response matcher. Still, verify exact Fault code/HTTP status/details against your active version, interceptor, and resolver rather than hardcoding an unobserved expectation.

### 14.3. Testing Order and Short-Circuiting

For custom interceptors, build a test implementation that records events:

~~~text
handleRequest: timing
handleRequest: validator
handleRequest: security
...
handleResponse / handleFault / afterCompletion:
  record callbacks that actually ran
~~~

Run at minimum: valid request, XSD-invalid request, security failure, endpoint exception, and unmapped endpoint. Compare **actual recorded events** without forcing every test to assert all callbacks; that is not the contract during early termination.

### 14.4. Testing XML Configuration Separately

If production uses XML `spring-ws.xml`, test loading that exact XML or deploy a test WAR. **Never run only a Java-config test and claim XML configuration works.** Faults to test:

- `<sws:interceptors>` removed.
- `ref bean="ordersPayloadValidator"` misspelled.
- `<sws:annotation-driven/>` missing.
- XSD resource missing from classpath.
- Servlet context fails to load `spring-ws.xml`.

## 15. SOAP, HTTP, and Security Test Matrix

| Test Case | Expectation and Layer to Inspect |
| --- | --- |
| XSD-valid `GetOrderRequest` | Endpoint invoked; non-Fault response |
| `orderId=BAD-ID` | XSD interceptor rejects; endpoint does not process successfully |
| Missing `orderId` | XSD validation catches missing required element |
| Root QName wrong namespace | May fail at `EndpointMapping` before interceptors |
| XML prefix changes with same URI | Same QName, unchanged behavior |
| `SOAPAction` differs from Body | Verify mapping strategy and consistent policy |
| SOAP 1.2 sent to SOAP 1.1-only factory | SOAP version/transport error, not an XSD error |
| Expired security token, XSD-valid Body | Security layer rejects per policy |
| XSD-valid, unauthorized caller | Authorization rejects; validation does not grant access |
| Interceptor returns `false` | Endpoint does not execute; response must be handled intentionally |
| Endpoint throws business error | Verify Fault/error resolver and callback chain |
| Response XML violates XSD, `validateResponse` enabled | Response error detected |
| Multiple namespaces with one validator | Validator must not falsely reject other contracts |
| XML with DTD/external entities | Parser/security policy blocks before side effects |
| Wrong Servlet URL | HTTP layer fails; endpoint interceptors may not run |
| Public WSDL behind reverse proxy | `soap:address` points to real URL clients can POST to |
| Ten/many concurrent requests | Interceptors do not mix per-request state |
| SOAP Fault involving sensitive data | Logging/masking does not leak tokens or PII |

### 15.1. Mocks and HTTP Integration Complement Each Other

`MockWebServiceClient` is ideal for verifying mappings, interceptors, payloads, responses, and SOAP Faults inside the Spring context. However, it **does not fully test** Servlet URL mappings, DNS, TLS/mTLS, reverse proxies, real HTTP statuses, or partner client truststores.

Over real HTTP(S), send a SOAP 1.1 request:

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
    <soap:Header/>
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

An empty SOAPAction is only an example for contracts without a specified action. In real systems, clients read bindings/WSDL and send the prescribed action. Then replace `ORD-1001` with `BAD-ID` and observe the difference when the validator interceptor is active.

## 16. Common Issues and Analysis

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Interceptor bean exists but logs nothing | Not added to `WsConfigurer`/`sws:interceptors` or wrong context | Inspect actual chain and run a test request |
| XSD-invalid requests still get processed | Validator not running or `validateRequest=false` | Check config; test valid root QName with invalid facet |
| `@Endpoint` not found | Wrong package scan or missing annotation-driven config | Check `@EnableWs`/`sws:annotation-driven` and context |
| Servlet 404 | Mismatched URL mapping/gateway | Check `MessageDispatcherServlet` and `soap:address` |
| XML config fails on namespace | `xmlns:sws`/schemaLocation mismatched with version | Verify XML namespaces and dependencies |
| Interceptor runs only on REST | Registered via `WebMvcConfigurer` instead of `WsConfigurer` | Use Spring-WS API |
| Interceptor runs twice | Overlapping Java and XML config, duplicate mappings | Pick one clear strategy; inspect beans/mappings |
| Multiple services rejected with wrong schema error | One service's XSD applied globally | Scope/configure schema collection per endpoint |
| Request with wrong QName shows no validator log | Endpoint mapping failed before the chain | Test mapping and schema validation separately |
| Response lacks a clear Fault on `return false` | Response/error contract not designed | Build controlled Faults and test blocking paths |
| Security passes yet payload is invalid | XSD validation is a separate responsibility | Check validator and policies |
| SOAP Fault differs from client expectations | SOAP version/resolver/detail out of sync with WSDL | Inspect Fault on the wire |
| Request A's data appears in log B | Singleton interceptor stores request state in field | Move state to `MessageContext` or local variables |
| Fails in production while mocks pass | Different HTTP/TLS/proxy/context | Add integration tests against public endpoint |

### 16.1. Systematic Verification Procedure

When suspecting an interceptor is not working, follow these steps in order:

1. Confirm the SOAP request actually reaches `MessageDispatcherServlet`.
2. Confirm the root QName and that `EndpointMapping` selects the expected endpoint.
3. Verify `@EnableWs` or `sws:annotation-driven` is loaded in the right context.
4. Confirm the interceptor bean exists and **was added to the chain**.
5. Send a request with the right root QName but violating **a single XSD constraint**.
6. Verify the endpoint does not execute the success path and error responses are controlled.
7. Check ordering relative to security interceptors/Fault resolvers if needed.
8. Repeat over real HTTP(S) to confirm Servlet mappings, proxies, and message factories.

Do not rush to change WSDLs or namespaces when the true fault is `WsConfigurer` not being picked up. Conversely, do not tweak interceptors if requests never even reach the servlet.

## 17. Case Study Exercise

An application exposes SOAP endpoints `CreatePaymentRequest` and `GetPaymentStatusRequest`. The development team registers:

~~~java
@Configuration
public class PaymentWsConfig implements WsConfigurer {
    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(new PayloadValidatingInterceptor());
    }
}
~~~

The application starts, valid requests sometimes succeed, yet XSD-invalid requests still reach business logic, and some SOAP requests leave no interceptor logs.

**Questions:**

1. Why is `new PayloadValidatingInterceptor()` insufficient configuration?
2. Why might some requests bypass interceptors even though the servlet received them?
3. If adding `@EnableWs`, what must be checked if the app already uses XML `<sws:annotation-driven/>`?
4. When enabling XSD validation, should the payment schema also be used for `GetPaymentStatus` in a different namespace?
5. If validation rejects a payment-creation request, how do you verify whether business logic executed?
6. In a singleton interceptor, should `currentPaymentId` be stored in an instance field for logging?

**Suggested Answers:**

1. The interceptor has no schema configured, and you must verify `WsConfigurer` is actually active. Assign the XSD, configure `validateRequest`/`Response` properly, and register it in the chain.
2. Endpoint mapping may fail before interceptors, or the active servlet/context may not have this configured chain.
3. **Do not blindly duplicate infrastructure configuration.** Choose one explicit annotation-driven mechanism or carefully manage registrations and contexts.
4. **No.** Use schema collections/scoping matching each operation and namespace.
5. Test using a counter/mock business service and trace the actual execution path rather than inferring from HTTP status alone.
6. **No.** A singleton serves concurrent requests; store per-request state in `MessageContext` or local variables.

### 17.1. Guided Hands-On Exercise

Implement two equivalent setups **in separate profiles/applications**:

- **Java config:** `@EnableWs` + `WsConfigurer` + `ordersSchema` + `RequestTimingInterceptor` + `PayloadValidatingInterceptor`.
- **XML config:** `sws:annotation-driven` + `sws:interceptors` referencing the same two interceptor types and schema.

In each setup:

1. Verify `orders.wsdl` and the actual SOAP endpoint address.
2. Send a valid `GetOrderRequest` and check `GetOrderResponse`.
3. Send `orderId=BAD-ID` and confirm the endpoint does not execute the success path.
4. Test a root QName with the wrong namespace; observe whether failure happens at mapping or validation.
5. Test an interceptor returning `false` in a controlled scenario and design the right response.
6. Test invalid SOAP Headers/security and inspect callback order.
7. Send concurrent requests; verify timing/log data never mixes across requests.
8. Run HTTP tests through a Servlet container/gateway, not mocks alone.

**Completion criteria:** both registration mechanisms build a verifiable interceptor chain; failures are categorized accurately; responses and security are unaffected by duplicate configuration or shared state.

## 18. Summary

- **`WsConfigurer.addInterceptors(...)`** is the Java way to register `EndpointInterceptor`s in Spring-WS infrastructure enabled by `@EnableWs`.
- **`<sws:interceptors>`** is the corresponding Spring XML way, typically paired with **`<sws:annotation-driven/>`**.
- **Bean existence is not enough:** an interceptor only takes effect when attached to the **right endpoint processing chain** inside the right application context.
- **`EndpointInterceptor` differs from `ClientInterceptor`, Servlet Filters, and Spring MVC `HandlerInterceptor`**; each operates at its own layer.
- The callbacks **`handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion`** have distinct lifecycles and invocation conditions; test short-circuit and Fault paths.
- **`PayloadValidatingInterceptor`** checks XML against XSD, but does not replace authentication, authorization, WS-Security, or parser XXE protections.
- **Never share mutable request state in singleton interceptors**; use `MessageContext` or local variables and protect sensitive logs.
- With multiple endpoints/namespaces, choose proper **schemas and interceptor scoping**; never apply a narrow validator across unrelated services.
- **Java and XML are two configuration strategies**, not layers to stack blindly. Inspect mappings/registrations before concluding the app works.
- For contract-first SOAP, always verify **XSD/WSDL, JAXB, endpoints, SOAP Faults, interceptor chains, TLS/WS-Security, and interoperability tests** for stable enterprise integration.
