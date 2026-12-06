# Servlet ApplicationContext and Parent Application Context

## 1. Why does the ApplicationContext affect SOAP endpoints?

In **Spring Web Services (Spring-WS)**, `MessageDispatcherServlet` receives HTTP requests containing a SOAP Envelope, dispatches the message to an endpoint, and then produces a SOAP response or SOAP Fault. The servlet works properly only if beans such as `@Endpoint`, `EndpointMapping`, `EndpointAdapter`, WSDL definitions, and interceptors are registered in a **Spring ApplicationContext that the servlet uses or can access**.

This is an important point in **contract-first SOAP** development: having XSD/WSDL accurately describe requests/responses and having JAXB generate the right Java classes is still not enough. If an endpoint lives in a different Spring context that the servlet cannot see, the request may fail to route; if the WSDL bean is in the wrong context, `GET /ws/orders.wsdl` may return 404; if interceptor configuration sits outside the SOAP pipeline, authentication/signature or validation requirements may not be enforced as expected.

This lesson focuses on two server configuration models:

- **A single shared ApplicationContext in Spring Boot:** a web application typically uses one context holding services, endpoints, WSDLs, and SOAP configuration.
- **Parent (root) context and child (servlet) context:** commonly encountered in traditional WAR deployments or when intentionally separating SOAP and MVC into independent servlets.

After this lesson, you should be able to distinguish `ServletContext` from `ApplicationContext`, explain bean visibility between parent and child contexts, configure servlets without creating duplicate beans, verify that endpoints/WSDLs exist in the right context, and test the entire path from SOAP client to endpoint.

Running example: `OrdersService` provides the `GetOrder` operation. The contract establishes the namespace `https://example.org/orders/v1`, request QName `{https://example.org/orders/v1}GetOrderRequest`, and response `GetOrderResponse`. The paths `/ws`, `/ws/orders.wsdl`, and domain names are illustrative examples, not real service addresses.

## 2. Three distinct context concepts

| Component | Belongs to API | Role |
|---|---|---|
| `jakarta.servlet.ServletContext` | Jakarta Servlet | Manages web application scope in the servlet container: registrations, init parameters, resources, and attributes |
| `org.springframework.context.ApplicationContext` | Spring Core | IoC container managing beans, dependency injection, configuration, events, and resources |
| `org.springframework.web.context.WebApplicationContext` | Spring Web | ApplicationContext integrated with the web environment and `ServletContext` |

**`ServletContext` is not a Spring `ApplicationContext`.** Tomcat/Jetty creates the servlet web app scope; Spring creates one or more IoC containers. `WebApplicationContext` is the type of Spring context serving a web app and can be attached to `ServletContext`.

In a Spring Boot servlet web application, the underlying context is typically `ServletWebServerApplicationContext`. In a traditional WAR, `ContextLoaderListener` usually creates a root `WebApplicationContext`; `MessageDispatcherServlet` or `DispatcherServlet` can create its own child `WebApplicationContext`. The single-context Boot model does not require a child context like a traditional WAR.

```mermaid
flowchart TB
    T["Tomcat/Jetty: servlet container"] --> S["ServletContext"]
    S --> M["MessageDispatcherServlet"]
    M --> W["Servlet's Spring WebApplicationContext"]
    W --> E["Endpoint mappings, adapter, @Endpoint, WSDL/XSD beans"]
    W -.-> P["Parent ApplicationContext (if present)"]
    P --> D["Service, repository, shared infrastructure"]
```

Common misconception: a compiled Java file present in the JAR does not prove that Spring has instantiated a bean of that class. `@Endpoint` becomes a bean only when component-scanned or registered in an ApplicationContext. Nor should `ServletContext.setAttribute(...)` be treated as a way to automatically register a Spring bean.

## 3. Root parent and servlet child model

A structured architecture:

```text
Root WebApplicationContext
  ├── OrdersService
  ├── OrdersRepository
  ├── DataSource / transaction infrastructure
  └── Shared authentication/business configuration
          |
          +--- SOAP WebApplicationContext (child)
          |      ├── @EnableWs / annotation infrastructure
          |      ├── OrdersEndpoint
          |      ├── EndpointMapping / EndpointAdapter
          |      ├── SOAP interceptors / fault resolver
          |      └── Wsdl11Definition / XsdSchema
          |
          +--- MVC WebApplicationContext (child)
                 ├── MVC controllers
                 └── MVC mappings/views
```

Key rules of the Spring context hierarchy:

1. **A child can look up beans in its parent.** Therefore `OrdersEndpoint` in the SOAP child can inject `OrdersService` belonging to the root.
2. **A parent does not automatically see beans that exist only in a child.** A root service should not depend directly on `OrdersEndpoint` created only in the SOAP child.
3. **Two sibling children do not automatically see each other's beans.** The MVC child does not automatically see `OrdersEndpoint` located in the SOAP child.
4. **A bean name in a child can shadow a name in the parent** when looked up from the child. Two beans with the same name but different types/scopes easily cause hard-to-spot bugs.
5. **A bean class scanned in both contexts can create two instances.** Depending on state, caching, transactions, and interceptors, duplicate creation can cause unexpected behavior.

Be sure to distinguish **bean visibility** from **how a specific Spring framework strategy discovers beans**. Some type-based lookup mechanisms search ancestor contexts as well; others inspect only beans in the current context. Therefore, do not rely on the assumption "if the parent has the bean, the servlet will surely auto-register all endpoint mappings." Place SOAP components in the designated context and test the actual pipeline.

### Sensible separation of responsibilities

| Root / parent | SOAP child |
|---|---|
| Repositories, domain services, transactions, shared infrastructure | `@Endpoint`, `@EnableWs`, SOAP endpoint mappings and adapters |
| Business services independent of SOAP | `PayloadValidatingInterceptor`, SOAP fault resolvers |
| Explicitly designed shared resources | WSDL/XSD definitions serving the servlet |
| Shared identity/security configuration, if organized as a shared service | SOAP message validation, WS-Security interceptors when needed |

In a **single-context** model, all of the beans above can reside in the same context; you should still separate packages/modules so responsibility boundaries remain clear.

## 4. MessageDispatcherServlet and the Spring-WS pipeline

`MessageDispatcherServlet` inherits Spring's servlet mechanism and serves as the HTTP entry point for Spring-WS. Data from the transport is handed to `MessageDispatcher`, after which the relevant components select an endpoint and process the request.

| Component | Job |
|---|---|
| `MessageDispatcherServlet` | Receives HTTP, handles WSDL/XSD document requests, passes SOAP messages to the dispatcher |
| `MessageDispatcher` | Coordinates endpoint mappings, adapters, and exception handling |
| `EndpointMapping` | Selects a handler by SOAP content, such as payload QName or SOAP action |
| `EndpointAdapter` | Invokes the endpoint method matching annotations/signatures |
| `@Endpoint`, `@PayloadRoot` | Registers the bean and defines the operation's payload QName |
| `EndpointInterceptor` | Validation, logging, WS-Security, and pre/post-endpoint processing |
| `Wsdl11Definition` | Published WSDL source |
| `XsdSchema` | Schema used to publish contracts or validate payloads |

`@EnableWs` is typically used to activate annotation configuration support in Java config; traditional XML WARs may use `<sws:annotation-driven/>`. If an endpoint bean is in the SOAP child but mappings/adapters are not properly enabled in the corresponding context, Spring may fail to find the handler method.

### Two independent paths

```mermaid
flowchart LR
  A["GET /ws/orders.wsdl"] --> S["MessageDispatcherServlet"]
  S --> W["Wsdl11Definition: orders"]
  W --> R["Published WSDL 1.1"]
  B["POST /ws SOAP Envelope"] --> S
  S --> M["EndpointMapping + EndpointAdapter"]
  M --> E["@Endpoint"]
  E --> D["Domain service"]
```

**Successfully publishing a WSDL does not prove the endpoint runs correctly.** A WSDL GET only confirms the document can be downloaded and the appropriate bean was found. A SOAP POST still has to pass through endpoint mapping, JAXB conversion, validation, error handling, and security.

## 5. Case 1: Spring Boot and a single shared ApplicationContext

This approach is usually sufficient for a Spring Boot application exposing a SOAP API.

### 5.1. Registering the servlet with Java config

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
@EnableWs
public class SoapServerConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();

        servlet.setApplicationContext(applicationContext);

        // Enable transform only when WSDL/proxy policy allows it.
        servlet.setTransformWsdlLocations(false);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

Here the servlet is configured to use **Spring Boot's existing ApplicationContext**, so beans declared and scanned in the application can reside in the same context as the SOAP configuration.

**Note on auto-configuration:** depending on the Spring Boot starter version, `MessageDispatcherServlet` may already be auto-configured/auto-registered. If you choose manual servlet configuration, check the automatic mechanism and avoid registering **two SOAP servlets with overlapping mappings**. Using auto-configuration properties versus manual registration is an architectural choice you must decide clearly—do not apply both mechanically.

### 5.2. Approved WSDL

If the static contract is located at `src/main/resources/wsdl/orders.wsdl`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Configuration
public class OrdersWsdlConfiguration {
    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        SimpleWsdl11Definition definition =
            new SimpleWsdl11Definition();
        definition.setWsdl(
            new ClassPathResource("wsdl/orders.wsdl"));
        return definition;
    }
}
```

With the `/ws/*` servlet mapping and default context path, a bean named `orders` is typically published at `GET /ws/orders.wsdl`. The bean name affects the contract download path. The **SOAP POST address**, however, comes from the WSDL's `soap:address location` or the endpoint URL provided to clients, such as `/ws`.

If the project uses `DefaultWsdl11Definition` to generate WSDL from XSD, that bean must also be placed in the context used by the servlet. For an approved contract, do not arbitrarily replace a static WSDL with a generated one: operation names, bindings, SOAPAction, and fault definitions may differ.

### 5.3. Endpoint receiving payloads by QName

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS =
        "https://example.org/orders/v1";

    private final OrdersService ordersService;

    public OrdersEndpoint(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        Order order = ordersService.findById(request.getOrderId());
        GetOrderResponse result = new GetOrderResponse();
        result.setOrderId(order.id());
        result.setStatus(order.status());
        return result;
    }
}
```

The example assumes `OrdersService`, `Order`, and the JAXB DTOs are defined/generated from the approved XSD; `order.status()` has a type compatible with the JAXB setter. If the JAXB generator produces root elements via `JAXBElement`/`ObjectFactory` instead of `@XmlRootElement`, endpoint mapping and marshalling must be adjusted to match the actual model.

`@PayloadRoot` matches the **namespace URI + local name** of the root element in the SOAP Body. Avoid confusing an XML namespace URI with an HTTP endpoint URL: a namespace may look like a URL, but it is not the destination for sending requests.

### 5.4. Component scanning is still a mandatory condition

For the example to work, `SoapServerConfiguration`, `OrdersWsdlConfiguration`, and `OrdersEndpoint` must be loaded/scanned by Spring, and `OrdersService` must also be registered as a bean. A class annotated with `@Endpoint` that lies outside the scan scope still does not exist in the context.

In Boot, default component scanning starts from the package of the `@SpringBootApplication` class. If configurations and endpoints live outside that package tree, you need `@Import` or an explicit `@ComponentScan` as appropriate. Do not broaden scanning indiscriminately to fix a missing bean error; verify which packages belong to the application's responsibility and eliminate duplicate beans.

## 6. Case 2: Traditional WAR with root and SOAP child

A WAR application on a servlet container can create a root context using `ContextLoaderListener`, then let `MessageDispatcherServlet` initialize its own child `WebApplicationContext`.

### 6.1. Declaring via `web.xml`

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

  <context-param>
    <param-name>contextConfigLocation</param-name>
    <param-value>/WEB-INF/root-context.xml</param-value>
  </context-param>

  <listener>
    <listener-class>
      org.springframework.web.context.ContextLoaderListener
    </listener-class>
  </listener>

  <servlet>
    <servlet-name>spring-ws</servlet-name>
    <servlet-class>
      org.springframework.ws.transport.http.MessageDispatcherServlet
    </servlet-class>
    <init-param>
      <param-name>contextConfigLocation</param-name>
      <param-value>/WEB-INF/spring-ws-servlet.xml</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
  </servlet>

  <servlet-mapping>
    <servlet-name>spring-ws</servlet-name>
    <url-pattern>/ws/*</url-pattern>
  </servlet-mapping>
</web-app>
```

The snippet above illustrates the layout with **Jakarta Servlet 6**; an actual deployment descriptor must match the container's schema/version. Older Spring/Servlet systems use `javax.servlet` and corresponding namespace/version configurations.

`ContextLoaderListener` creates the root context from `root-context.xml`; `MessageDispatcherServlet` uses the servlet context configured by `spring-ws-servlet.xml`. With Spring's root/child layout, the child can obtain services from the root, whereas the root does not automatically obtain endpoints located only in the child.

### 6.2. Root context registers only shared beans

Example `root-context.xml`:

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:context="http://www.springframework.org/schema/context"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/context
         https://www.springframework.org/schema/context/spring-context.xsd">

  <context:component-scan
      base-package="org.example.orders.domain,org.example.orders.persistence"/>
</beans>
```

SOAP child config in `spring-ws-servlet.xml`:

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:context="http://www.springframework.org/schema/context"
       xmlns:sws="http://www.springframework.org/schema/web-services"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/context
         https://www.springframework.org/schema/context/spring-context.xsd
         http://www.springframework.org/schema/web-services
         https://www.springframework.org/schema/web-services/web-services.xsd">

  <sws:annotation-driven/>

  <context:component-scan
      base-package="org.example.orders.soap.endpoint"/>

  <bean id="orders"
        class="org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition">
    <property name="wsdl" value="classpath:wsdl/orders.wsdl"/>
  </bean>
</beans>
```

These two XML examples are **only an approach for traditional WARs** and do not need to be added to a Spring Boot application already configured in Java. Every model must be verified against the project's Spring-WS/Spring Framework and servlet container versions.

### 6.3. When there is also a Spring MVC servlet

A WAR can serve both SOAP and MVC:

```text
Root WebApplicationContext
    |
    +-- SOAP child -> MessageDispatcherServlet (/ws/*)
    |
    +-- MVC child  -> DispatcherServlet (/app/*)
```

Both children share domain services in the parent. An MVC controller located in the MVC child does not automatically become a SOAP endpoint; nor does an `@Endpoint` in the SOAP child need to appear in the MVC child. Clear separation by package/context reduces the risk of scanners creating two instances of the same service.

## 7. When should you manually create a child context in Java?

Sometimes a Spring Boot application has multiple SOAP servlets with independent mappings and interceptors, or needs to isolate a SOAP module from MVC configuration. In such cases, you can configure a child `WebApplicationContext` with an explicit parent.

### 7.1. Registering a servlet with a child context

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.context.support.AnnotationConfigWebApplicationContext;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapChildRegistration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapChildServlet(
            ApplicationContext parentContext) {

        AnnotationConfigWebApplicationContext child =
            new AnnotationConfigWebApplicationContext();
        child.setParent(parentContext);
        child.register(SoapChildConfiguration.class);

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet(child);
        servlet.setTransformWsdlLocations(false);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

Example child configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@EnableWs
@Configuration
@ComponentScan(basePackages = "org.example.orders.soap.endpoint")
public class SoapChildConfiguration {
    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        SimpleWsdl11Definition definition =
            new SimpleWsdl11Definition();
        definition.setWsdl(new ClassPathResource("wsdl/orders.wsdl"));
        return definition;
    }
}
```

**Crucial requirement:** `SoapChildConfiguration` and endpoints belonging exclusively to the child must not be scanned/registered again into the parent. With `@SpringBootApplication`, default component scanning typically traverses all subpackages, so you must separate scanned packages or use explicit excludes/imports. If both parent and child scan the same SOAP endpoint, the isolation design is broken.

Additionally, avoid letting auto-configuration register a second servlet with overlapping mappings; confirm the child is initialized and closed properly in its lifecycle; and test the request path over real HTTP. This is an advanced option and should be chosen only when isolation between servlets genuinely outweighs the added complexity.

## 8. Misplacing beans in contexts: symptoms and fixes

### 8.1. `No endpoint mapping found`

Possible causes:

- `OrdersEndpoint` is not within the component scan scope of the SOAP servlet context.
- `@EnableWs` and endpoint mappings are not configured in the active SOAP pipeline scope.
- The request has a different QName than `@PayloadRoot` due to a wrong namespace or element name.
- The request was routed to a different servlet due to URL mapping/gateway rules.
- Beans with the same name or configurations are overridden/shadowed.

How to investigate: determine which servlet actually received the request, inspect the servlet's actual context, check endpoint/mapping beans, and compare the **QName of the XML in the SOAP Body** against the XSD.

### 8.2. Unable to inject service

Example message:

```text
No qualifying bean of type 'OrdersService' available
```

If `OrdersService` is properly placed in the parent, the SOAP child can inject it. If the service lives only in a **sibling child**, the SOAP child cannot see it. Other causes include profiles, conditional beans, missing packages in component scan, or ambiguity when multiple implementations exist.

Do not rush to create an extra `OrdersService` in the child just to silence the error. Clarify bean ownership, constructor injection, and the context hierarchy; creating duplicate beans can break shared state or transaction configuration.

### 8.3. WSDL returns 404

If `@Bean(name="orders")` is in the MVC child while the SOAP servlet serves `/ws/*`, `GET /ws/orders.wsdl` may fail to find the WSDL definition. Check the bean name, `Wsdl11Definition` type, SOAP servlet mapping, where the bean is registered, and the WSDL file on the runtime classpath.

Another mistake is having the right bean name but GETting the wrong context path—for example, the app is deployed at `/orders-app`, so the document URL is `/orders-app/ws/orders.wsdl`.

### 8.4. Bean exists, yet the SOAP interceptor does not run

Having a `PayloadValidatingInterceptor` or `Wss4jSecurityInterceptor` bean in the root does not guarantee it has been attached to the endpoint mappings used by the servlet. You must configure the appropriate registrar/`WsConfigurer` and **test with negative requests** to prove the interceptor actually executes.

Similarly, a fault resolver declared only in a different context does not automatically guarantee the SOAP dispatcher uses it. Test actual SOAP Faults when a request has invalid XML, a non-existent order, or an internal error.

### 8.5. Bean duplication or shadowing

If both child and parent have a bean named `ordersMarshaller`, lookup may pick the child bean while the parent bean has a different JAXB package configuration. XML namespace/`JAXBElement` errors may occur even when the right endpoint was found.

When multiple clients or contract versions exist, use clear names and `@Qualifier`:

```java
public OrdersClient(
        @Qualifier("ordersV1WebServiceTemplate")
        WebServiceTemplate template) {
    this.template = template;
}
```

The example requires an actual `ordersV1WebServiceTemplate` bean. If client and server use different JAXB configurations, verify which context/marshaller each processing path actually uses. Creating a `Jaxb2Marshaller` bean for a client **does not automatically force every server `@Endpoint` to use that bean**.

## 9. SOAP interceptors, JAXB, faults, and security in the hierarchy

| Bean / responsibility | Recommended location when root and SOAP child exist |
|---|---|
| Domain services, repositories, transactions | Root |
| SOAP `@Endpoint` and endpoint mapping/adapter | SOAP child |
| `PayloadValidatingInterceptor` | SOAP child and attached to the SOAP pipeline |
| SOAP Fault resolver | SOAP child |
| `Wsdl11Definition` / `XsdSchema` used for publication | Accessible to the SOAP servlet context |
| `Jaxb2Marshaller` for SOAP clients | Context owning the corresponding `WebServiceTemplate` |
| TLS/mTLS and HTTP connector | Servlet container, gateway, or HTTP transport |
| WS-Security interceptor/crypto | Protected SOAP pipeline, secrets in a trusted environment |

### 9.1. Validation interceptor example

```java
@EnableWs
@Configuration
public class SoapValidationConfiguration extends WsConfigurerAdapter {

    private final XsdSchema ordersSchema;

    public SoapValidationConfiguration(XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();
        validator.setXsdSchema(ordersSchema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        interceptors.add(validator);
    }
}
```

The example needs imports for `WsConfigurerAdapter`, `XsdSchema`, `EndpointInterceptor`, `PayloadValidatingInterceptor`, and `java.util.List`; `ordersSchema` must be a bean registered with the right schema. If using a child context, place this configuration in the **SOAP child** and avoid duplicate `@EnableWs`/registrations between parent and child.

Publishing an XSD via WSDL does not mean payloads are automatically validated. Successful JAXB unmarshalling also does not automatically prove all XSD facets are valid. During implementation, test requests with wrong namespaces, missing required elements, invalid enums, and responses that violate the schema.

### 9.2. WS-Security and XML security

Spring-WS can integrate WS-Security with `Wss4jSecurityInterceptor` to verify signatures, timestamps, X.509 certificates, or encryption according to policy. HTTPS/mTLS protects the transport layer. These controls must be configured properly **on the request pipeline used by the SOAP servlet**, not merely declared as arbitrary beans.

Minimum tests:

- Valid requests with trusted signatures/certificates are accepted.
- Invalid signatures, expired timestamps, and missing or invalid credentials are rejected before protected business logic runs.
- The XML parser disables DTD/external entities (XXE) and enforces resource limits.
- SOAP Faults and logs do not leak keys, tokens, sensitive data, or stack traces.

Context relationships determine bean visibility; **actual security testing** proves the controls are active.

## 10. Servlet URL, WSDL address, and reverse proxy are separate layers

Servlet mapping answers "which servlet receives the HTTP request?"; context hierarchy answers "which beans does that servlet see?"; WSDL answers "which interface should clients use to call the SOAP service?".

Example:

```text
Client GET  https://soap.example.org/ws/orders.wsdl
Client POST https://soap.example.org/ws
                   |
                   v
         HTTPS reverse proxy
                   |
                   v
         http://orders-service:8080/ws
                   |
                   v
         MessageDispatcherServlet
```

When a SOAP servlet runs behind a proxy:

- `setTransformWsdlLocations(false)` preserves the `soap:address` present in the published WSDL.
- `setTransformWsdlLocations(true)` allows transforming the address in the WSDL based on the request; appropriate only when the contract permits it.
- `Forwarded`/`X-Forwarded-Host`/`X-Forwarded-Proto` must be supplied by a **trusted proxy**. Do not trust host headers arbitrarily set by external clients.
- If the WSDL imports `orders.xsd` via a relative path, clients must be able to download the schema at the URL resolved from where the WSDL was fetched; classpath resources do not automatically become HTTP resources.

A WSDL GET succeeding while SOAP POST returns 404 may be caused by a wrong `soap:address`, reverse proxy path rewriting error, or wrong servlet mapping—not necessarily the Spring ApplicationContext.

## 11. Testing the servlet's ApplicationContext properly

### 11.1. Bean smoke test

```java
@SpringBootTest
class OrdersContextTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void ordersEndpointIsRegistered() {
        assertNotNull(applicationContext.getBean(OrdersEndpoint.class));
    }
}
```

This test only proves `OrdersEndpoint` belongs to the **test application context being injected**. If runtime uses a **child WebApplicationContext**, testing the root alone is insufficient to prove the servlet sees the right endpoint. You must inspect the exact context the servlet uses.

### 11.2. Parent–child visibility test

Assuming a test fixture has properly created `ApplicationContext parent` and `ConfigurableApplicationContext child`:

```java
assertSame(parent, child.getParent());
assertNotNull(child.getBean(OrdersService.class));

assertThrows(
    NoSuchBeanDefinitionException.class,
    () -> parent.getBean(OrdersEndpoint.class)
);
assertNotNull(child.getBean(OrdersEndpoint.class));
```

The example assumes `OrdersService` is registered in the parent while `OrdersEndpoint` exists **only** in the child, and the appropriate assertion/JUnit imports are present. Correct bean relationships still do not prove HTTP requests are reaching the servlet attached to this child.

### 11.3. Testing SOAP over HTTP

Illustrative SOAP 1.1 request:

```xml
<env:Envelope
    xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Send with a POSIX-compatible shell, where `get-order-soap11.xml` contains the Envelope above:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:example:orders:GetOrder"' \
  --data-binary @get-order-soap11.xml
```

The request must reach the right servlet, select the right `@PayloadRoot`, obtain the service from the appropriate context, return an XML response conforming to the XSD, and handle SOAP Faults per the contract.

A complete test suite covers these layers:

| Layer | Evidence needed |
|---|---|
| Context hierarchy | Parent relation and bean ownership are correct |
| Bean wiring | Endpoints, mappings, adapters, WSDL, interceptors, and services reside in the right scope |
| Spring-WS mock test | `MockWebServiceClient` uses the right Spring context and selects the handler |
| HTTP GET metadata | WSDL/XSD load over the real servlet path |
| HTTP POST SOAP | QName, SOAPAction, binding, and response/fault are correct |
| Proxy/transport | HTTPS, hostname, cert, forwarded headers, and SOAP path are correct |
| Security | Requests with invalid signatures, credentials, or schemas are rejected |
| Interoperability | Clients on other Java/non-Spring stacks can call according to the contract |

**`MockWebServiceClient` does not replace HTTP testing through the servlet/proxy.** It verifies Spring-WS dispatching inside the test context, but does not fully cover servlet registration, reverse proxies, or TLS.

## 12. Common fault diagnosis matrix

| Symptom | Likely context involvement | What to check |
|---|---|---|
| GET WSDL returns 404 | WSDL bean in wrong context or wrong name | Servlet mapping, `orders` bean, resource |
| POST SOAP returns 404 | Routed to wrong servlet or wrong context path | URL, servlet registrations, and proxy |
| `No endpoint mapping found` | Endpoint not scanned into the context serving SOAP | Endpoint bean, mapping, QName |
| `No qualifying bean of type OrdersService` | Service not in parent/child visible to endpoint | Component scan, context parent |
| Two domain service instances | Parent and child have overlapping scans | Bean ownership and package scope |
| Exception resolver not used | Resolver in another context or not wired to dispatcher | SOAP pipeline, resolver ordering |
| Validator does not run | Interceptor not registered with endpoint mapping | Test schema-invalid request |
| WS-Security bypassed | Security interceptor declared only, not attached to mapping | Test invalid signature/token |
| WSDL uses internal URL | Incorrect proxy forwarding or WSDL transform | GET via public URL, check `soap:address` |
| Client marshals but server fails JAXB | Two different JAXB contexts/adapters | Root QName, JAXB model, and endpoint adapter |
| Fails only after deploy | Different runtime profile/scan/autoconfig/classpath | Startup logs, bean registrations, actual artifact |
| HTTP 415 or VersionMismatch | SOAP version/media type differs from WSDL | `Content-Type`, Envelope namespace, and binding |

Investigation procedure:

1. Confirm the URL, method, servlet mapping, context path, and gateway actually receiving the request.
2. Determine whether the servlet uses a shared Spring context or a child; if a child, which context is its parent?
3. Check where endpoints/mappings/adapters/WSDLs/XSDs/interceptors/fault resolvers reside.
4. Compare payload QName, SOAP version, and SOAPAction against the approved WSDL/XSD.
5. Test each layer: GET WSDL, XSD imports, SOAP POST, SOAP Fault, negative validation, and security.
6. Fix at the right layer: scan/context if a bean is missing; servlet/proxy if routing is wrong; XML/contract if the QName is wrong.
7. Turn the failing request into a regression test.

## 13. Architecture decisions and change control

| Condition | Usually suitable model |
|---|---|
| One SOAP API on Spring Boot | One shared ApplicationContext |
| WAR with SOAP and MVC servlets | Shared root context and a separate child per servlet |
| Multiple SOAP endpoints needing independent mappings/security | Consider multiple SOAP child contexts |
| Multiple outbound SOAP clients only | Separate `WebServiceTemplate` beans; no need to split servlet contexts |
| Multiple WSDL/XSD versions | Partition JAXB/marshallers and endpoints by version; create children only if truly needed |
| Duplicate scan or bean shadowing issues | Clarify packages, naming, and visibility before adding contexts |

A useful design boundary:

```text
SOAP servlet / child:
  SOAP Envelope -> JAXB DTO -> OrdersEndpoint
                                |
                                v
Parent/domain:
                          OrdersService
                                |
                                v
                         OrdersRepository
                                |
                                v
SOAP servlet / child:
  Domain result -> JAXB response / SOAP Fault
```

The endpoint handles protocol details, JAXB, and SOAP fault mapping; the service handles business logic. Parent/child supports this dependency direction: **the SOAP child can use beans in the root**, whereas domain services do not need to depend on SOAP endpoints.

Upgrading Spring Boot/Spring-WS or switching bootstrap from WAR to Boot can alter context topology. Treat this as a **configuration change that affects the runtime contract**, verifying with WSDL/SOAP/Fault/Security tests rather than merely confirming application startup.

## 14. Hands-on exercise

Suppose a WAR has a root context containing `OrdersService` and `OrdersRepository`, a SOAP child serving `/ws/*` with `OrdersEndpoint`, a `Wsdl11Definition` named `orders`, endpoint mappings, and interceptors; and an MVC child serving `/app/*` with its own controllers. Carry out the following:

1. Draw the context hierarchy diagram, clearly noting where each bean is owned.
2. Prove the SOAP child can inject `OrdersService` from the parent; the root does not automatically see endpoints present only in the child.
3. Intentionally place `OrdersEndpoint` outside the SOAP child's component scan; send a SOAP request and record the error.
4. Move the endpoint back to the right context and verify `@PayloadRoot` matches the QName.
5. Intentionally place the `orders` WSDL bean in the MVC sibling; test `GET /ws/orders.wsdl`; move it back to the right context.
6. Let both root and child scan `OrdersService`, observe the instance count, and analyze the risks.
7. Register `PayloadValidatingInterceptor` in the SOAP child and send an XSD-invalid request; prove the validator runs.
8. Send a SOAP request triggering a business error; verify the fault resolver returns the code and detail per the contract.
9. Verify the WSDL over the public HTTPS URL, imported XSDs, and `soap:address` behind a reverse proxy.
10. Use an independent client generated from the WSDL to verify interoperability.

**Self-check questions:** Is a bean in the parent automatically an endpoint? Why can `GET WSDL 200` still result in `POST SOAP` failure? Why is `ServletContext` not an IoC container? When should you create a separate child instead of using Boot's shared context? Why do you need real HTTP tests instead of only testing `@Autowired OrdersEndpoint`?

## 15. Definition of Done

Before handing over a Spring-WS server configuration, have evidence for:

- [ ] `ServletContext`, the servlet's Spring `ApplicationContext`, and parent/child contexts (if any) are identified.
- [ ] Every bean has a clear scope, with no duplicate scanning of services/endpoints or overlapping servlet registrations.
- [ ] `@EnableWs`/annotation infrastructure, endpoint mappings, adapters, and `@Endpoint` belong to the pipeline used by the servlet.
- [ ] Endpoints inject domain services from the appropriate context without reversed dependencies.
- [ ] GET WSDL and XSD imports succeed over the real URL clients will use.
- [ ] SOAP POST reaches the right servlet, matches the appropriate QName, and returns responses/faults per XSD/WSDL.
- [ ] Validation, fault resolvers, and WS-Security interceptors are verified with both positive and negative tests.
- [ ] Reverse proxy, TLS, hostname, and `soap:address` are published per policy.
- [ ] Context tests, HTTP tests, XML schema validation, and interoperability tests are part of the regression suite.

A reliable Spring-WS server configuration allows the development team to answer precisely: **which servlet receives the request, which ApplicationContext does the servlet use, where are beans looked up, and which SOAP stages has the system verified?** This is the foundation for deploying contract-first SOAP services reliably across environments and release lifecycles.

## 16. References

- [Spring Framework — ApplicationContext](https://docs.spring.io/spring-framework/reference/core/beans/basics.html): bean container and dependency injection.
- [Spring Framework — WebApplicationContext](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/context/WebApplicationContext.html): Spring context for web applications.
- [Spring Framework — FrameworkServlet](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/FrameworkServlet.html): lifecycle and configuration of Spring servlet web application contexts.
- [Spring Framework — DispatcherServlet](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet.html): root/child contexts and web servlet strategy.
- [Spring Web Services — MessageDispatcherServlet API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/transport/http/MessageDispatcherServlet.html): servlet handling SOAP and metadata.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): endpoint configuration, annotation mapping, WSDL/XSD, interceptors, and SOAP Faults.
- [Spring Boot — Web Services](https://docs.spring.io/spring-boot/reference/io/webservices.html): Spring-WS mechanism in Spring Boot.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html): message, binding, operation, and SOAP address contracts.
