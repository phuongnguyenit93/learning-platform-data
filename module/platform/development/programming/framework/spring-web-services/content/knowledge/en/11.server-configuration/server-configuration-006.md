# Java Configuration and XML Configuration in Legacy Systems

## 1. Why understand both ways of configuring a Spring-WS server?

Spring Web Services (Spring-WS) builds SOAP services centered on the **XML contract**: XSD defines request/response structure, WSDL describes operations and SOAP bindings, and Spring-WS receives messages through `MessageDispatcherServlet` to dispatch them to `@Endpoint`. In modern applications, configuration is typically written in Java with `@Configuration`, `@Bean`, `@EnableWs`, and `WsConfigurer`. In many long-running enterprise systems, configuration may live in `web.xml`, Spring XML files, and separate servlet contexts.

Both approaches serve the same goal: **creating the right beans, wiring the right SOAP dispatcher, and publishing the right contract**. The major differences lie in where declarations live, how application contexts are structured, packaging/deployment mechanisms, and change-control practices.

This lesson belongs to the **Server Configuration** chapter of the **SPRING_WEB_SERVICES** module. The content adheres to the **contract-first** approach: using XSD/WSDL, JAXB/OXM, `@Endpoint`, interceptors, SOAP Faults, and compatibility testing. The goal is to understand how a Spring-WS server is actually assembled so you can configure new apps, maintain existing XML apps, or migrate incrementally without disrupting SOAP clients.

After this lesson, you will be able to:

- Explain the roles of `MessageDispatcherServlet`, `@EnableWs`, `WsConfigurer`, `XsdSchema`, `Wsdl11Definition`, and `@Endpoint`.
- Configure a minimal SOAP server using Java Config / Spring Boot.
- Read and maintain `web.xml` and `spring-ws-servlet.xml` configurations in legacy WAR applications.
- Connect schemas, WSDLs, SOAP versions, JAXB, and interceptors across both models.
- Identify duplicate-bean errors, duplicate servlets, wrong application contexts, incorrect metadata URLs, or SOAP bindings mismatched with runtime.
- Design tests to protect QNames, WSDL/XSD, SOAP Faults, and integration behavior when changing configuration.

## 2. Components that must align in both models

A typical Spring-WS SOAP service consists of:

| Component | Responsibility | What to check |
|---|---|---|
| `MessageDispatcherServlet` | Receives SOAP HTTP requests/responses and serves WSDL/XSD documents when configured | URL mapping, servlet context, published paths |
| SOAP message factory | Creates and parses SOAP messages | SOAP 1.1/1.2, Content-Type, Envelope namespace |
| `@Endpoint` | Processes payloads per the contract | `@PayloadRoot` QName, method signature, response |
| Annotation endpoint infrastructure | Discovers/routes `@Endpoint` methods | `@EnableWs` or equivalent XML configuration |
| `XsdSchema` | Reads/represents an XML Schema | Namespace, imports/includes, resource path |
| `DefaultWsdl11Definition` or static WSDL | Publishes WSDL | Operations, bindings, actions, endpoint address |
| JAXB/OXM | Maps Java objects and XML | Generated classes, `JAXBElement`, QName |
| `EndpointInterceptor` | Handles requests/responses/faults around endpoints | Ordering, validation, logging, security |
| Exception resolver | Translates exceptions into SOAP Faults | Fault code, reason/string, detail, and security |

A conceptual processing cycle:

~~~mermaid
flowchart TD
    A["HTTP SOAP client"] --> B["MessageDispatcherServlet"]
    B --> C["SOAP message factory"]
    C --> D["Headers and interceptors"]
    D --> E["Payload QName / @PayloadRoot"]
    E --> F["JAXB unmarshal or Source"]
    F --> G["Spring-WS @Endpoint"]
    G --> H["Application service"]
    H --> I["JAXB marshal response"]
    I --> J["SOAP response / SOAP Fault"]
    K["XSD + WSDL beans"] --> L["GET .xsd / .wsdl"]
    B --> L
~~~

The diagram illustrates responsibilities, rather than forcing every interceptor or unmarshalling path to execute in a single rigid sequence. The framework, adapters, bindings, and security config determine the exact pipeline.

**Key to contract-first:** Whether configured in Java or XML, requests reaching an endpoint must have a **root element QName in the SOAP Body** matching the XSD; responses must match the published WSDL and SOAP version.

## 3. A minimal shared XSD contract for the examples

Suppose an order-lookup service publishes root elements `GetOrderRequest` and `GetOrderResponse` in namespace `urn:example:orders:v1`. XSD at `src/main/resources/xsd/orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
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
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

With the anonymous complex types in this example, JAXB/XJC can usually generate `GetOrderRequest` and `GetOrderResponse` classes annotated with `@XmlRootElement`. Exact output depends on the generator and binding configuration. If an XSD uses named complex types, XJC may generate `GetOrderRequestType` along with an `ObjectFactory` returning `JAXBElement<GetOrderRequestType>` instead of root classes as shown.

Corresponding SOAP 1.1 request:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1001</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

The QName Spring-WS uses for routing is:

~~~text
{urn:example:orders:v1}GetOrderRequest
~~~

The Java method name may be `getOrder`, `findOrder`, or `lookupOrder`; the method name itself does not replace the contract's QName.

## 4. Java configuration: common pattern with Spring Boot

A modern Spring Boot project can register the servlet, schema, WSDL, and interceptors using Java beans. You need Spring-WS server dependencies, JAXB API/runtime, and components compatible with your Spring Boot version. In a real application, part of the configuration may be auto-configured by Spring Boot; when manually registering beans as below, inspect carefully to avoid duplication or conflicts with auto-configuration.

### 4.1. Registering MessageDispatcherServlet

~~~java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapServletConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
    messageDispatcherServlet(ApplicationContext applicationContext) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();

        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
~~~

In this example, the servlet handles URLs under `/ws/*`. If the application has context path `/orders-app`, URLs served on the host include that context path prefix. Behind a gateway, external URLs may also include path segments routed by the reverse proxy.

**Distinguish servlet mapping from SOAP operation.** `/ws/*` determines which requests reach `MessageDispatcherServlet`; `@PayloadRoot` determines which method handles the request after the SOAP Body is read.

In an application using Spring MVC alongside SOAP, MVC's `DispatcherServlet` and Spring-WS's `MessageDispatcherServlet` serve two distinct purposes. Do not accidentally configure both to handle the same URLs.

### 4.2. Enabling annotation-based endpoints

A practical configuration uses `@EnableWs` and `WsConfigurer`:

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapEndpointConfiguration implements WsConfigurer {

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        // Register interceptors as needed in the next section.
    }
}
~~~

`@EnableWs` activates the infrastructure needed for Spring-WS annotation endpoints; `WsConfigurer` provides configuration hooks. This is the preferred style in new Java code instead of relying on older adapter classes that may be deprecated/removed in recent Spring-WS versions.

If configuration lacks `@EnableWs` or an equivalent mechanism, writing `@Endpoint` alone may not be enough for the framework to route to the desired method. Check the active endpoint adapters and mappings, especially when Spring Boot auto-configuration or internal libraries add configuration.

### 4.3. Publishing XSD and WSDL via Java @Bean

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrdersContractConfiguration {

    @Bean(name = "ordersSchema")
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(
            XsdSchema ordersSchema) {

        DefaultWsdl11Definition definition =
            new DefaultWsdl11Definition();

        definition.setPortTypeName("OrdersPort");
        definition.setServiceName("OrdersService");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(ordersSchema);

        return definition;
    }
}
~~~

The configuration above assumes there is only one `XsdSchema` bean; if multiple schemas exist in the application context, use `@Qualifier("ordersSchema")` on the `ordersWsdl` parameter.

When the servlet is properly configured and the beans sit in a discoverable context, typical URLs are:

~~~text
GET /ws/orders.wsdl
GET /ws/ordersSchema.xsd
~~~

URL conventions are determined by the WSDL/XSD bean names plus servlet mapping. The physical filename `orders-v1.xsd` on the classpath does not dictate the published URL when the bean is named `ordersSchema`.

**URL paths and namespaces are two different concepts.** The `/ws/ordersSchema.xsd` URL lets clients download the document. The `urn:example:orders:v1` namespace is the XML QName identifier; you do not change the namespace simply because the document URL or deployment environment changes.

`DefaultWsdl11Definition` typically infers operations from global element names ending in `Request` and `Response`. In this example, it can generate the `GetOrder` operation. This must be **verified on the actual WSDL**. If the contract requires specific bindings/faults/operations, publish a pre-written static WSDL instead of generating it dynamically.

### 4.4. Defining an @Endpoint

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class GetOrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderApplicationService orderService;

    public GetOrderEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(
            orderService.findStatus(request.getOrderId())
        );
        return response;
    }
}
~~~

This is illustrative code assuming XJC generated classes with matching `@XmlRootElement` annotations and compatible JAXB endpoint processors are configured. If the XSD uses named complex types producing `JAXBElement`, method signatures must adjust to the actual binding, such as `JAXBElement<GetOrderRequestType>` and `ObjectFactory.createGetOrderResponse(...)`.

Crucially, **XSD/WSDL does not depend on internal Java package or service names**. The endpoint should delegate from the SOAP binding layer to an application/domain service so internal changes do not inadvertently alter the partner XML contract.

### 4.5. Wiring JAXB/OXM at the endpoint layer

Spring-WS supports several payload styles: `Source`, DOM, JAXB/`JAXBElement`, or configured marshalling mechanisms. With XSD-generated bindings, you can use `Jaxb2Marshaller` to configure XML–Java conversion:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class SoapMarshallingConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
            "com.example.orders.contract.v1"
        );
        return marshaller;
    }
}
~~~

`Jaxb2Marshaller` is commonly used directly with `WebServiceTemplate`, marshalling endpoint adapters, or other OXM configurations. Having this bean **does not automatically force every endpoint to use it**; processor/adapter selection depends on Spring-WS configuration and method parameter types. For `@RequestPayload` parameters with proper JAXB annotations, annotation-based processors can use JAXB through the framework's built-in mechanism.

Do not expect a `Jaxb2Marshaller` bean to work automatically in every case without checking method signatures and the actual runtime.

## 5. Adding interceptors and validation via Java Config

A contract-first SOAP service usually validates XML requests/responses against the XSD. This is a separate responsibility from publishing the XSD. Example configuring `PayloadValidatingInterceptor`:

~~~java
import java.util.List;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class SoapValidationConfiguration implements WsConfigurer {

    private final XsdSchema ordersSchema;

    public SoapValidationConfiguration(
            @Qualifier("ordersSchema") XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setXsdSchema(ordersSchema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        interceptors.add(validator);
    }
}
~~~

In this Java Config example, **multiple classes implementing `WsConfigurer`** can contribute to configuration. As the project grows, organize interceptor order explicitly and verify each is added exactly once.

Keep in mind:

- If a schema describes only requests and not responses, enabling `validateResponse(true)` may reject valid responses. The sample XSD includes both.
- If the XSD contains multiple `xs:include`/`xs:import` statements, ensure the validator can resolve all dependencies.
- Schema validation does not verify whether a client is authorized to access an order, whether a WS-Security signature is valid, or whether a partner certificate is trusted.
- When validation fails, the application needs appropriate SOAP Fault behavior. HTTP/Fault codes depend on SOAP version, resolver configuration, and transport binding.

When WS-Security is used, verifying signatures, tokens, certificates, and XML encryption usually requires dedicated security interceptors or processors with appropriate ordering and policies. `PayloadValidatingInterceptor` cannot substitute for security.

## 6. XML configuration: common pattern in existing WAR applications

An older enterprise Java system may use a **Servlet container**, `web.xml`, and Spring XML instead of a Spring Boot executable JAR. Typical layout:

~~~text
legacy-order-service/
├── src/main/java/com/example/orders/soap/
│   └── GetOrderEndpoint.java
├── src/main/resources/xsd/
│   └── orders-v1.xsd
└── src/main/webapp/WEB-INF/
    ├── web.xml
    └── spring-ws-servlet.xml
~~~

`web.xml` registers the servlet and URL mappings. `spring-ws-servlet.xml` defines Spring beans: endpoint infrastructure, component scan, XSD, WSDL, and interceptors.

In a legacy application, there may also be an `applicationContext.xml` in the **root context** and multiple child XML files. When inspecting an existing system, determine which context owns each bean and which servlet serves requests.

### 6.1. Registering MessageDispatcherServlet in web.xml

Example using Jakarta Servlet 6 structure:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/jakartaee
        https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <servlet>
        <servlet-name>spring-ws</servlet-name>
        <servlet-class>
            org.springframework.ws.transport.http.MessageDispatcherServlet
        </servlet-class>

        <init-param>
            <param-name>transformWsdlLocations</param-name>
            <param-value>true</param-value>
        </init-param>

        <load-on-startup>1</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>spring-ws</servlet-name>
        <url-pattern>/ws/*</url-pattern>
    </servlet-mapping>
</web-app>
~~~

This is an **example for a modern Jakarta stack** running in a compatible Servlet container. Legacy Spring-WS/Servlet applications using `javax.servlet` require `web.xml` with older namespaces and Servlet versions along with matching Spring dependencies. Never edit the `web.xml` namespace from Java EE to Jakarta as a text change without upgrading the framework and container.

In traditional servlet configuration, given servlet name `spring-ws`, the servlet looks for its child configuration at a path like:

~~~text
/WEB-INF/spring-ws-servlet.xml
~~~

You can override the location or list of config files with `contextConfigLocation` if needed. Always inspect the actual value in `web.xml` before concluding which file defines a bean.

### 6.2. Spring XML configuring endpoints and contracts

Example `/WEB-INF/spring-ws-servlet.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<beans
    xmlns="http://www.springframework.org/schema/beans"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:context="http://www.springframework.org/schema/context"
    xmlns:sws="http://www.springframework.org/schema/web-services"
    xsi:schemaLocation="
        http://www.springframework.org/schema/beans
        https://www.springframework.org/schema/beans/spring-beans.xsd
        http://www.springframework.org/schema/context
        https://www.springframework.org/schema/context/spring-context.xsd
        http://www.springframework.org/schema/web-services
        https://www.springframework.org/schema/web-services/web-services.xsd">

    <context:component-scan
        base-package="com.example.orders.soap"/>

    <sws:annotation-driven/>

    <bean id="ordersSchema"
          class="org.springframework.xml.xsd.SimpleXsdSchema">
        <constructor-arg
            value="classpath:xsd/orders-v1.xsd"/>
    </bean>

    <bean id="orders"
          class="org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition">
        <property name="portTypeName" value="OrdersPort"/>
        <property name="serviceName" value="OrdersService"/>
        <property name="locationUri" value="/ws"/>
        <property name="targetNamespace"
                  value="urn:example:orders:v1"/>
        <property name="schema" ref="ordersSchema"/>
    </bean>

    <sws:interceptors>
        <bean
            class="org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor">
            <property name="xsdSchema" ref="ordersSchema"/>
            <property name="validateRequest" value="true"/>
            <property name="validateResponse" value="true"/>
        </bean>
    </sws:interceptors>
</beans>
~~~

Meaning of each section:

- `context:component-scan` discovers `@Endpoint` and components in the specified package.
- `sws:annotation-driven` enables annotation endpoint infrastructure via the Spring-WS XML namespace.
- The `ordersSchema` bean loads the XSD from the classpath.
- The `orders` bean uses the XSD to generate a WSDL whose URL derives from the bean name.
- `sws:interceptors` registers the interceptor to validate payloads against the XSD.

**Version note:** Spring XML namespaces and annotation endpoint configurations can change across Spring-WS lines. These examples illustrate typical configurations; before applying them to a production system, verify against the actual framework's API, dependencies, and XSD schemas.

### 6.3. How to diagnose XML configuration errors

An invalid XML file can prevent the application from starting; besides tag typos, check for:

- `sws` namespace pointing to the wrong URL or missing `xsi:schemaLocation` mapping.
- Outdated class FQCN after a Spring-WS upgrade.
- Constructor/property definitions in XML no longer matching the bean's API.
- `context:component-scan` missing the package containing `@Endpoint`.
- Spring application context loading a different XML file than the one you are editing.
- Duplicate bean names or types across root and child contexts.
- Another annotation-driven configuration also enabled via Java.

In long-lived systems, **reading servlet and application context startup logs** is often far more valuable than looking at a single XML file in isolation.

## 7. Comparing Java Config and Spring XML

| Factor | Java Config | Existing Spring XML |
|---|---|---|
| Where declared | `@Configuration`, `@Bean`, `@EnableWs` | `web.xml`, `<bean>`, `<sws:annotation-driven/>` |
| Servlet mapping | `ServletRegistrationBean` or Java Servlet config | `<servlet>` and `<servlet-mapping>` |
| Endpoint discovery | Component scan and Spring-WS annotation infrastructure | `context:component-scan` and Spring-WS XML namespace |
| XSD bean | Method returning `XsdSchema` | `SimpleXsdSchema` bean with resource constructor arg |
| WSDL bean | Method returning `DefaultWsdl11Definition` | `DefaultWsdl11Definition` bean with properties |
| Interceptors | `WsConfigurer.addInterceptors(...)` | `sws:interceptors` or corresponding mapping bean |
| Configuration checking | Java compile-time + runtime startup | XML parse/schema + bean binding + runtime startup |
| Typical context | New Spring Boot, Java-centric apps | Legacy WAR apps and older Spring platforms |
| Interoperability | Can `@ImportResource` when needed | Can import other XML or load Java beans from appropriate context |

Java Config provides compile-time type safety and easy IDE refactoring. XML is convenient when a system already has hundreds of beans, established deployment rules, and stable config files. **Syntax modernity does not determine SOAP contract quality**: what matters remains the WSDL/XSD, QNames, and runtime behavior.

## 8. Mapping equivalent configuration pieces

Comparing specific goals makes incremental migration easier:

| Purpose | Java | XML |
|---|---|---|
| Enable SOAP annotation infrastructure | `@EnableWs` | `<sws:annotation-driven/>` |
| Declare XSD | `@Bean XsdSchema` | `<bean class="...SimpleXsdSchema">` |
| Declare dynamic WSDL | `@Bean DefaultWsdl11Definition` | `<bean class="...DefaultWsdl11Definition">` |
| Register validation interceptor | `WsConfigurer.addInterceptors` | `<sws:interceptors>` |
| Scan `@Endpoint` | Component scan from `@SpringBootApplication` or `@ComponentScan` | `<context:component-scan>` |
| Register HTTP SOAP servlet | `ServletRegistrationBean<MessageDispatcherServlet>` | `web.xml` |
| Adjust SOAP address URL in WSDL | `setTransformWsdlLocations(true)` | Servlet init-param `transformWsdlLocations` |
| Select SOAP message factory | Java-configured `messageFactory` bean | `messageFactory` bean in Spring XML |

This is a **responsibility mapping**, not a claim that every property across two Spring-WS versions maps one-to-one at runtime.

## 9. Configuring SOAP 1.1/1.2 on the server

One change often overlooked when converting between Java Config and XML is **SOAP version**. SOAP 1.1 and SOAP 1.2 differ in Envelope namespace, HTTP `Content-Type`, and SOAP Fault structure.

| Property | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP media type | `text/xml` | `application/soap+xml` |
| HTTP action | `SOAPAction` header per 1.1 binding | Optional `action` parameter on media type |
| Primary Fault fields | `faultcode`, `faultstring` | `Code`, `Reason` |

### 9.1. Selecting version via SaajSoapMessageFactory

On a Spring-WS stack supporting `SaajSoapMessageFactory`, you can define a server bean named `messageFactory`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SoapVersionConfiguration {

    @Bean(name = "messageFactory")
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory =
            new SaajSoapMessageFactory();

        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
~~~

If you want SOAP 1.2, use `SoapVersion.SOAP_12` **on a compatibly configured server** and ensure WSDL bindings/clients also support SOAP 1.2. `MessageDispatcherServlet` must be wired to the `messageFactory` bean you configured.

In XML, a bean with the same role can be declared:

~~~xml
<bean id="messageFactory"
      class="org.springframework.ws.soap.saaj.SaajSoapMessageFactory">
    <property name="soapVersion">
        <util:constant
            static-field="org.springframework.ws.soap.SoapVersion.SOAP_11"/>
    </property>
</bean>
~~~

This XML snippet uses the `util` prefix, so if integrating into the file in section 6, declare namespace `http://www.springframework.org/schema/util` and its schema location; this is an illustrative excerpt, not a standalone XML file.

**Migration warning:** Changing the SOAP factory does not automatically update WSDL bindings or allow an endpoint to serve SOAP 1.1 and 1.2 simultaneously. Check actual SOAP Envelopes, media types, and published WSDLs.

### 9.2. If the server runs SOAP 1.1, do not force clients to send SOAP 1.2

A request with:

~~~http
Content-Type: application/soap+xml; charset=utf-8
~~~

and a SOAP 1.2 Envelope may be rejected by a SOAP 1.1-only server **before reaching `@Endpoint`**. When debugging, inspect the HTTP response/Content-Type, message factory logs, and SOAP Envelope QName.

Therefore, smoke tests must send **real SOAP requests**; merely verifying that the `@Endpoint` bean exists is not enough.

## 10. Application contexts in legacy systems: common error sources

A traditional Servlet application may look like:

~~~text
ServletContext
├── Root WebApplicationContext
│   ├── orderApplicationService
│   ├── dataSource
│   └── security-related beans
└── MessageDispatcherServlet child WebApplicationContext
    ├── SOAP endpoint mapping
    ├── XsdSchema
    ├── Wsdl11Definition
    └── EndpointInterceptor
~~~

Normally, a child context can look up beans from its parent, whereas beans in the child are not automatically visible to the parent. This leads to errors such as:

- `@Endpoint` resides in a package not scanned in the servlet child context.
- WSDL/XSD beans reside in a context where the servlet does not look as expected.
- `OrderApplicationService` is defined in another context and not wired to the endpoint.
- Two application contexts both instantiate `orderApplicationService` or `XsdSchema`, causing ambiguity, inconsistent state, or unexpected bean lifecycles.
- `@EnableWs` is in the root context while the SOAP servlet needs annotation mapping infrastructure in another context.

Example of a legacy app having both `ContextLoaderListener` and `MessageDispatcherServlet`:

~~~xml
<!-- web.xml excerpt illustrating root context -->
<context-param>
    <param-name>contextConfigLocation</param-name>
    <param-value>/WEB-INF/applicationContext.xml</param-value>
</context-param>

<listener>
    <listener-class>
        org.springframework.web.context.ContextLoaderListener
    </listener-class>
</listener>
~~~

In that application, `applicationContext.xml` typically holds shared business/infrastructure beans, while `spring-ws-servlet.xml` holds SOAP-specific beans. Place beans intentionally and verify actual dependency lookup.

When using Java Config in a Boot app, the layout differs: beans generally live in one broader ApplicationContext or Boot-managed contexts. **Do not carry WAR root/child context assumptions verbatim into Boot and assume beans will discover one another automatically.**

## 11. Combining XML and Java Config when full migration isn't feasible yet

A system built over many years can rarely replace every `<bean>` with `@Bean` in one step. Spring allows combining both forms within appropriate context boundaries.

### 11.1. Importing Spring XML from Java

Example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.ImportResource;

@Configuration
@ImportResource("classpath:/legacy/order-services.xml")
public class LegacyServicesImport {
}
~~~

When the Java configuration loads, beans in `order-services.xml` are imported into that context. This helps keep legacy application service beans while configuring the SOAP servlet, XSD, and WSDL in Java.

However, **do not import an XML file that also re-registers SOAP infrastructure and servlets if Java Config already registers them**. Check where and why every bean will be created.

### 11.2. Bringing Java @Configuration into an XML app

An XML application can scan a package containing `@Configuration` classes or register them via appropriate Spring mechanisms. XML example:

~~~xml
<context:component-scan base-package="com.example.orders.config"/>
~~~

If that context lacks the required annotation configuration, check how annotation processing is enabled. During migration, the main rule is **do not enable duplicate SOAP infrastructure**: having `<sws:annotation-driven/>`, `@EnableWs`, multiple endpoint mappings, or multiple adapters at once can alter processing order.

### 11.3. Incremental migration strategy

A low-risk progression:

1. **Freeze current baseline**: export the WSDL/XSD and save SOAP fixtures from active clients.
2. **Map the current configuration**: which servlet receives `/ws/*`, whether each bean comes from Java or XML, and which context owns it.
3. **Migrate one bean group at a time**: e.g., `XsdSchema`/WSDL beans first, then interceptors, keeping QNames, SOAP version, and endpoint URLs unchanged.
4. **Compare contract and runtime** after each step: XML fixtures, WSDL, XSD, SOAP Faults, response bodies.
5. **Remove replaced legacy config** to prevent duplicate beans or ambiguous mappings.
6. **Keep adapters and domain mappings separate** so changing configuration style does not alter business logic.

This is an example of controlled migration. If major changes are needed—such as Java EE `javax.*` to Jakarta `jakarta.*`—treat that as a dedicated migration track with binary compatibility, dependency, and container checks.

## 12. A real-world migration failure scenario

Suppose previously the WAR served:

~~~text
/legacy-order/ws/orders.wsdl
/legacy-order/ws
~~~

and SOAP clients sent requests with QName:

~~~text
{urn:example:orders:v1}GetOrderRequest
~~~

The team migrates to Spring Boot and declares:

~~~java
new ServletRegistrationBean<>(servlet, "/soap/*");
~~~

yet `DefaultWsdl11Definition` still uses:

~~~java
definition.setLocationUri("/ws");
~~~

Result: the WSDL may still advertise SOAP address `/ws` (or rewrite it unexpectedly depending on config) while the servlet listens on `/soap/*`. SOAP clients generated from the new WSDL may send requests to the wrong URL.

The fix is to align:

- Servlet mapping and actual endpoint URL.
- `setLocationUri(...)` and SOAP address rewrite policy.
- Application context path.
- Reverse proxy routes.
- URLs used by deployed clients, or a redirect/migration plan if changing the endpoint URL is unavoidable.

**Do not change the XSD namespace just to fix a URL error.** The SOAP endpoint path is a deployment address; the namespace is the identity of the XML contract. You can keep the `v1` QName while providing a compatible URL during infrastructure changes.

## 13. Publishing WSDL/XSD and testing reverse proxies

With either Java Config or XML, metadata must be downloadable **from the partner's environment**, not only from internal hosts.

For example:

~~~text
Internal server:
http://orders-service:8080/ws/orders.wsdl

Partner accesses:
https://soap.example.test/integration/ws/orders.wsdl
~~~

Common failures:

| Symptom | Likely areas to check |
|---|---|
| `GET orders.wsdl` returns 404 | Bean name, servlet mapping, context path |
| WSDL contains internal `soap:address` | `transformWsdlLocations`, forwarded headers, proxy |
| WSDL downloads, but XSD import returns 404 | Publishing dependent `XsdSchema` beans, relative `schemaLocation` |
| WSDL returns HTTP 200, yet body is HTML | Login/proxy/error page replacing metadata |
| Generated client cannot find type QName | Inconsistent namespaces/imports/includes |
| Client sends SOAP and receives 415 | Wrong `Content-Type` / SOAP version |
| Client sends SOAP and receives `No endpoint mapping` | Body QName does not match `@PayloadRoot` |
| Response fails after endpoint runs | JAXB binding, response XSD, exception resolver |

`setTransformWsdlLocations(true)` helps rewrite the SOAP service location in the WSDL based on the request, yet should not be assumed to handle every `xs:import`, `xs:include`, or proxy header automatically. When `schemaLocation` rewriting is needed, check what your current Spring-WS version supports.

## 14. SOAP Faults and exception resolvers in both configuration styles

Exceptions thrown inside endpoints can be mapped to SOAP Faults via `EndpointExceptionResolver` or matching annotations/resolvers.

Example business exception annotated with Spring-WS:

~~~java
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid order lookup request"
)
public class InvalidOrderRequestException extends RuntimeException {

    public InvalidOrderRequestException(String message) {
        super(message);
    }
}
~~~

For this annotation to be processed, `SoapFaultAnnotationExceptionResolver` or compatible exception-resolver infrastructure must be configured for your Spring-WS version. When the service uses SOAP 1.1, the sender-side fault code corresponds to `Client`; in SOAP 1.2, it is `Sender`. Fault structure and HTTP binding differ between the two versions.

In Java Config, resolvers can be registered as beans or via framework configuration; in XML, you can declare a resolver bean or use the namespace/adapter supported by the system. **Do not assume merely adding `@SoapFault` to an exception suffices in every legacy system.**

For XSD validation or WS-Security errors, the framework/interceptors can generate Faults through their own mechanisms. Verify behavior with real SOAP requests. Avoid exposing stack traces, access tokens, internal file paths, or sensitive certificate details in Fault Details.

## 15. Security and logging must live in the right layer

Operating an enterprise SOAP system involves multiple layers:

- **HTTP/TLS**: server/proxy handles HTTPS, truststore/keystore, and transport authentication policies.
- **SOAP WS-Security**: tokens, signatures, encryption, and certificate validation belong in the message security interceptor/pipeline.
- **XML parser security**: control DTDs, external entities, external schema resolution, and resource limits.
- **Schema validation**: check XML against XSD.
- **Domain authorization**: verify business access permissions after identifying the caller.

Interceptor execution order can affect behavior. For example, if requests must have signatures verified before logging sensitive payload info, configure loggers and security accordingly. There is no single universal order for all systems; define it from your threat model, WS-Security tooling, and fault policies, then test it.

In legacy XML systems, logging interceptors may have been registered in a separate file or context. When moving to Java Config, avoid **double registration** that logs SOAP payloads twice or accidentally logs security credentials that were previously masked.

## 16. Testing configuration with real SOAP

To know whether a configuration works, checking that the Spring context starts is not enough. You must verify metadata and request/response flows.

### 16.1. Checking WSDL/XSD over HTTP

Example checks:

~~~bash
curl -i "https://api.example.test/ws/orders.wsdl"
curl -i "https://api.example.test/ws/ordersSchema.xsd"
~~~

These are sample commands for learners to run in an appropriate environment; this lesson does not execute the example URLs. Inspect HTTP status, `Content-Type`, actual XML body, imports/includes, and published SOAP address.

### 16.2. Sending a valid SOAP 1.1 request

Example:

~~~bash
curl -i -X POST "https://api.example.test/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: ""' \
  --data-binary @get-order-soap11.xml
~~~

This example assumes the current WSDL/binding accepts SOAP 1.1 with an empty `SOAPAction`. **If the WSDL requires a specific action, you must pass that exact action.** The file `get-order-soap11.xml` is a test fixture prepared by the learner, not automatically created by the command.

Expectations:

- HTTP request hits the right servlet mapping.
- SOAP Envelope uses the SOAP 1.1 namespace.
- Body contains `{urn:example:orders:v1}GetOrderRequest`.
- `@Endpoint` is selected.
- JAXB maps request and response data accurately.
- Response SOAP Body contains `GetOrderResponse` conforming to the XSD.

### 16.3. Sending a schema-violating request

Example payload omitting `orderId`:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest/>
    </soap:Body>
</soap:Envelope>
~~~

With the XSD validation interceptor enabled, verify the request is properly rejected and the business service **never processes incomplete data**. Confirm SOAP Fault, HTTP status, error content, and logging per policy.

### 16.4. Testing endpoints without a real HTTP server

Spring-WS supports testing endpoints with `MockWebServiceClient` in the `spring-ws-test` library. Skeleton example:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import javax.xml.transform.Source;
import javax.xml.transform.stream.StreamSource;

import java.io.StringReader;

import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;

public class EndpointContractTest {

    private final MockWebServiceClient client;

    public EndpointContractTest(ApplicationContext context) {
        this.client = MockWebServiceClient.createClient(context);
    }

    public void verifiesGetOrder() {
        Source request = new StreamSource(
            new StringReader(
                "<ord:GetOrderRequest " +
                "xmlns:ord=\"urn:example:orders:v1\">" +
                "<ord:orderId>ORD-1001</ord:orderId>" +
                "</ord:GetOrderRequest>"
            )
        );

        Source expectedResponse = new StreamSource(
            new StringReader(
                "<ord:GetOrderResponse " +
                "xmlns:ord=\"urn:example:orders:v1\">" +
                "<ord:orderId>ORD-1001</ord:orderId>" +
                "<ord:status>PAID</ord:status>" +
                "</ord:GetOrderResponse>"
            )
        );

        client.sendRequest(withPayload(request))
            .andExpect(payload(expectedResponse));
    }
}
~~~

This is a skeleton illustrating the test DSL, **not a standalone runnable JUnit test**: the project needs ApplicationContext setup, `spring-ws-test` dependency, and stubbing/mocking `OrderApplicationService` to return `PAID`. The library provides additional matchers for checking SOAP Faults; choose matchers suited to the error being tested.

Testing with `MockWebServiceClient` verifies Spring-WS/endpoint infrastructure inside the application context without real HTTP transport. It **does not replace** verifying servlet mappings, proxies, `Content-Type`, and WSDL/XSD URLs from external clients.

### 16.5. Minimum regression suite before changing Java/XML config

| Case | Expectation |
|---|---|
| Application context startup | No missing beans, no ambiguous mappings |
| GET WSDL | Returns contract containing right operations/bindings |
| GET XSD | Document and imports/includes download |
| Valid SOAP request | Reaches right endpoint, response conforms to XSD |
| SOAP request missing required field | Validation/Fault works; business logic not invoked |
| SOAP request with wrong namespace | Not treated as a valid QName |
| Wrong SOAP version / media type | Rejected per configuration |
| Business error | Fault leaks no internal data |
| Independent JAXB/.NET client | Generates code and exchanges request-response per contract |
| Old vs new build | Committed WSDL/XSD/QNames and behavior remain unchanged |

## 17. A verification plan when migrating from XML to Java Config

When upgrading an existing WAR application, follow reviewable steps:

1. **Map current beans:** identify root/servlet contexts, `web.xml` location, XML files, message factories, endpoint mappings, interceptors, and exception resolvers.
2. **Capture the public contract:** download WSDL/XSD from current URLs, lock down namespaces, SOAP version, bindings, actions, and sample requests/responses.
3. **Choose migration scope:** migrate clear configuration groups—e.g., XSD/WSDL first, then interceptors, then servlet registration if changing deployment model.
4. **Preserve public behavior:** keep QNames, XSD constraints, operations, and Faults unchanged unless a separate managed contract change is planned.
5. **Run layered regression:** context startup, metadata GET, SOAP request/response, negative validation, independent clients.
6. **Verify real deployment:** context path, proxy, TLS, forwarded headers, auth, logs, and metrics.
7. **Remove replaced legacy beans/mappings:** avoid duplicate servlets, interceptors, or endpoint mappings.
8. **Prepare a real rollback:** retain pre-migration artifacts and configs to recover if enterprise clients break after deploy.

Never equate "builds and starts cleanly" with "SOAP configuration is compatible." Clients only see WSDL, SOAP Envelopes, URLs, responses, and Faults—those are what tests must protect.

## 18. Scenario analysis exercise

Suppose a legacy app has:

~~~text
web.xml:
    servlet-name = spring-ws
    url-pattern  = /ws/*

spring-ws-servlet.xml:
    orders WSDL bean
    ordersSchema XSD bean
    <sws:annotation-driven/>
    PayloadValidatingInterceptor
~~~

After migrating to Spring Boot, the team adds `@EnableWs`, registers `MessageDispatcherServlet` mapped to `/soap/*`, keeps `DefaultWsdl11Definition.locationUri="/ws"`, and moves the JAXB package. The app starts cleanly, yet clients receive 404, 415, or SOAP Faults.

Analyze layer by layer:

- **404:** Are clients POSTing/GETting the right public URL? Did servlet mapping and context path change?
- **415:** Do `Content-Type` and the SOAP message factory share the same SOAP version?
- **No endpoint mapping:** Does the request QName match `@PayloadRoot`?
- **Marshal/unmarshal error:** Does the JAXB binding match the namespace / `ObjectFactory` / `@XmlRootElement`?
- **Changed Fault/validation:** Which context holds the interceptors, exception resolvers, and XML schema?
- **Inconsistent WSDL:** Do `locationUri`, SOAP binding, and the WSDL generator advertise the same runtime behavior?

Then build a **before/after** comparison table covering URLs, QNames, SOAP version, actions, XSD, Faults, and security policy. Only declare the migration compatible once real test cases prove it.

## 19. Spring-WS server configuration checklist

- [ ] Exactly one servlet receiving SOAP requests and its URL mapping are verified.
- [ ] `@EnableWs` or `<sws:annotation-driven/>` is configured in the right context.
- [ ] `@Endpoint` is component-scanned and `@PayloadRoot` matches the XSD QName.
- [ ] XSD/WSDL beans are registered in a context visible to `MessageDispatcherServlet`.
- [ ] WSDL publishes the right operations, SOAP version, bindings, and endpoint address.
- [ ] JAXB bindings, `Jaxb2Marshaller`/endpoint processors, and schemas are aligned.
- [ ] `PayloadValidatingInterceptor` has the right request/response schema and dependencies.
- [ ] SOAP Faults and exception resolvers are tested for error payloads.
- [ ] Security interceptors, TLS, WS-Security, certificates, and parser security are configured per policy.
- [ ] No duplicate servlets, endpoint mappings, message factories, or interceptors exist from mixing Java and XML.
- [ ] Reverse proxy/HTTPS does not distort `soap:address`, XSD URLs, or schema imports.
- [ ] Tested with an independent SOAP client before releasing configuration changes to production.

## 20. Key takeaways

- **Java Config and Spring XML are two ways of declaring the same Spring-WS responsibilities**: servlet, XSD/WSDL, endpoints, JAXB, interceptors, and Fault resolvers.
- **`MessageDispatcherServlet` handles HTTP SOAP**, while **`@PayloadRoot` routes the SOAP Body by QName**.
- **`@EnableWs` and `<sws:annotation-driven/>` enable annotation endpoint infrastructure**, yet context placement must be checked to avoid duplicate activation.
- **XsdSchema/WSDL beans alone do not guarantee runtime contract compliance**; validation, SOAP integration tests, and interoperability tests are required.
- **In legacy WAR apps, root contexts and servlet child contexts are a frequent source of configuration errors.**
- **Migrating from XML to Java Config does not require changing QNames/WSDL/XSD** if only internal wiring changes. Changing SOAP version, namespaces, or public URLs requires partner impact assessment.

**Self-check question:** A legacy app using `web.xml` and `spring-ws-servlet.xml` worked normally. After migrating to Java Config, the WSDL still loads, yet `POST /ws` does not reach the endpoint and the validator does not run. In what order would you inspect servlet mapping, application context, `@EnableWs`, component scan, `@PayloadRoot`, and `WsConfigurer`? Explain how to verify each so you are not guessing from a single config file.
