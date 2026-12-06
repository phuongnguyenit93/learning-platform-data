# Initializing with Spring Boot or Standalone Spring Configuration

## 1. The Problem of Initializing a Spring Web Services Service

**Spring Web Services (Spring-WS)** is a framework for building and consuming **SOAP** services on top of Spring. In **contract-first** development, we design the **XSD/WSDL** first, then create Java endpoints, JAXB mappings, SOAP clients, and error/security controls. Project initialization needs to prepare both the runtime application and contract publication so external systems can read the WSDL and send compliant SOAP XML.

There are two common initialization paths:

1. **Spring Boot:** packages the application with an embedded server, uses Boot's dependency management and auto-configuration, and can run as a standalone process.
2. **Standalone Spring (without Boot):** manually configures the Spring context, `MessageDispatcherServlet`, and deployment to a Servlet container, typically as a WAR.

Both **use Spring-WS** to process SOAP messages. They differ primarily in how bootstrapping, dependency management, servlet registration, and operations are handled. Spring Boot is not the only way to do contract-first, nor does standalone Spring require building SOAP manually.

### Outcomes After This Lesson

After studying and practicing, you will be able to:

- Choose between Boot and standalone Spring configuration based on deployment requirements.
- Create a shared XSD and expose a WSDL via `DefaultWsdl11Definition`.
- Register `MessageDispatcherServlet` to receive SOAP requests.
- Write an `@Endpoint` and understand how `@PayloadRoot` maps to the root element of the SOAP Body.
- Verify the WSDL URL, actual SOAP address, and XML response.
- Know how to add JAXB, XSD validation, SOAP Faults, and WS-Security without changing the initialization foundation.

The running example is an **OrderService** with a `GetOrder` operation that receives `orderId` and returns status `FOUND`. This is a minimal example to verify configuration, without a database or real business processing.

## 2. Comparing Spring Boot and Standalone Spring

| Criterion | Spring Boot | Spring Without Boot |
| --- | --- | --- |
| Typical packaging/run | Executable JAR with embedded Servlet container | WAR on a separately managed Servlet container |
| Context initialization | `@SpringBootApplication` and Boot startup | `WebApplicationInitializer` or `web.xml` and Spring context |
| SOAP servlet registration | Boot can auto-configure; can also register explicitly for mapping control | Must register `MessageDispatcherServlet` |
| Dependency version management | Boot BOM/starters provide a compatible set | Manage BOM and Spring/WS versions yourself |
| WSDL and SOAP URLs | Defined via servlet mapping + WSDL bean | Defined via servlet mapping + WSDL bean |
| SOAP Endpoints | `@Endpoint`, `@PayloadRoot` | Still uses `@Endpoint`, `@PayloadRoot` |
| XSD/JAXB/WS-Security | Shares Spring-WS/JAXB technology | Shares Spring-WS/JAXB technology |
| Deployment and config | Easy integration with Boot properties, health, metrics | Flexible for existing application platforms |
| Best suited for | New services, container/cloud deployments, teams wanting minimal bootstrap config | Integrating into legacy Spring web apps or requiring WAR/external Servlet containers |

**Choose Spring Boot** when starting a new SOAP service free of legacy deployment constraints. **Choose standalone Spring** when embedding into a traditional Spring web application, deploying onto an existing application server, or needing direct control over the Servlet context lifecycle. This is an operational and architectural choice, not a measure of SOAP contract quality.

### 2.1. Choosing a Compatible Version Set

Spring Boot, Spring Framework, Spring-WS, Servlet API, and JAXB have interdependent generations. Before initializing, select a **mutually supported version set** per your project's version documentation:

| Component | What to Verify |
| --- | --- |
| Java | JDK compatible with the chosen Spring Boot/Spring Framework version |
| Spring-WS | Version compatible with the application's Spring Framework |
| Servlet API | Deployment Servlet container supports the required API namespace |
| JAXB | Versions using `javax.xml.bind.*` and `jakarta.xml.bind.*` belong to different generations |
| XSD codegen plugin | Generates JAXB sources matching the runtime and API namespace |
| Maven/Gradle | Build tool and plugin versions compatible with the JDK |

The Java examples below use the **Jakarta Servlet API family** (`jakarta.servlet.*`), matching Spring Framework 6/Spring-WS 4 and corresponding Boot versions. If maintaining a legacy application using `javax.servlet.*` and `javax.xml.bind.*`, do not directly mix imports across the two generations. This lesson avoids locking onto a single version number so it does not present incompatible versions for a project using a different BOM.

## 3. Designing the Shared XSD Before Writing Configuration

A contract-first service should have a concrete XSD before opening an endpoint. Create the file:

`src/main/resources/xsd/orders.xsd`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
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
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

From this XSD:

- The global request element is `{urn:example:orders:v1}GetOrderRequest`.
- The global response element is `{urn:example:orders:v1}GetOrderResponse`.
- Both child elements `orderId` and `status` belong to the same namespace because `elementFormDefault="qualified"`.
- The XSD defines payload shape; it does not prescribe the endpoint URL, HTTP action, or order lookup logic.

The `Request` and `Response` suffixes are intentional. When using `DefaultWsdl11Definition` with default conventions, Spring-WS can derive the `GetOrder` operation from these element pairs. Actual generated names must always be verified by reading the exposed WSDL.

## 4. Initializing with Spring Boot

### 4.1. Creating the Project and Selecting Dependencies

You can use **Spring Initializr** to generate a Java/Maven or Gradle project with the **Web Services** dependency. With Maven, the relevant dependencies can be managed as follows (assuming the POM uses a suitable Spring Boot parent or BOM):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

`spring-boot-starter-web-services` brings Spring-WS components along with the required Spring web infrastructure. `spring-boot-starter-test` supports standard testing; if specialized SOAP mocking is needed, also check Spring-WS test libraries and how they fit into your dependency set.

Avoid manually pinning individual versions on Spring-WS dependencies when already using Boot's BOM, unless required and verified compatible. If JAXB code generation is needed, add an XSD codegen plugin separately; declaring the starter alone **does not auto-generate Java classes from XSD**.

An illustrative directory structure:

~~~text
order-soap-service/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── example/orders/ws/
    │   │       ├── OrderSoapApplication.java
    │   │       ├── SoapServletConfig.java
    │   │       ├── WsContractConfig.java
    │   │       └── OrderEndpoint.java
    │   └── resources/
    │       ├── application.properties
    │       └── xsd/orders.xsd
    └── test/
        └── java/...
~~~

### 4.2. Spring Boot Entry Point

~~~java
package example.orders.ws;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderSoapApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderSoapApplication.class, args);
    }
}
~~~

`@SpringBootApplication` enables Boot configuration and component scanning within the current package and subpackages. In this example, configuration classes and `@Endpoint` are placed under `example.orders.ws` so Spring discovers them.

### 4.3. Registering `MessageDispatcherServlet`

`MessageDispatcherServlet` receives HTTP requests and dispatches SOAP messages to the Spring-WS message dispatcher. The example below registers the servlet **explicitly** for a predictable path:

~~~java
package example.orders.ws;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class SoapServletConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {

        MessageDispatcherServlet servlet =
                new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
~~~

Meaning:

| Configuration Line | Effect |
| --- | --- |
| `new MessageDispatcherServlet()` | Creates the servlet handling SOAP requests and exposing WSDLs |
| `setApplicationContext(context)` | Connects the servlet to the Spring context containing endpoint/WSDL beans |
| `setTransformWsdlLocations(true)` | Allows rewriting exposed WSDL addresses based on the incoming request |
| `new ServletRegistrationBean<>(..., "/ws/*")` | Maps URLs starting with `/ws/` to this servlet |

Some Boot setups auto-register `MessageDispatcherServlet` via auto-configuration. **Use only one consistent servlet registration strategy**: if the project already has a Boot-provided servlet mapping meeting your needs, do not add a second servlet competing for the same URL; if you need explicit control, define a custom bean and verify the actual startup mappings.

`setTransformWsdlLocations(true)` helps update the exposed address, **it does not create HTTP routes on a gateway**. Behind a reverse proxy, verify the domain, HTTPS scheme, forwarded headers, and context path in the live WSDL.

## 5. Shared WSDL/XSD Configuration for Both Initialization Approaches

Create the `WsContractConfig` class:

~~~java
package example.orders.ws;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
@ComponentScan(basePackages = "example.orders.ws")
public class WsContractConfig {

    private static final String NAMESPACE =
            "urn:example:orders:v1";

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd")
        );
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();

        definition.setPortTypeName("OrdersPort");
        definition.setServiceName("OrderService");
        definition.setTargetNamespace(NAMESPACE);
        definition.setLocationUri("/ws/orders");
        definition.setSchema(ordersSchema);
        definition.setCreateSoap11Binding(true);
        definition.setCreateSoap12Binding(false);

        return definition;
    }
}
~~~

In this configuration:

1. `@EnableWs` enables configuration needed for annotation-driven Spring-WS endpoints.
2. `@ComponentScan` ensures endpoints are discovered even when this configuration runs in a standalone Spring application. Under Boot, scanning may already be covered by `@SpringBootApplication`.
3. `SimpleXsdSchema` loads `xsd/orders.xsd` from the classpath. If the path is wrong or the file is missing from packaging, app/WSDL bean initialization may fail.
4. The bean named **`orders`** exposes the WSDL generated from the XSD. With servlet mapping `/ws/*`, the typical WSDL URL is **`/ws/orders.wsdl`** (plus host, port, and context path).
5. `setLocationUri("/ws/orders")` sets the SOAP endpoint address written in the WSDL; it must align with the servlet mapping.
6. `setCreateSoap11Binding(true)` and `setCreateSoap12Binding(false)` expose a SOAP 1.1 binding in this example. If enabling SOAP 1.2, configure the message factory and test the version actually accepted by the endpoint.

`DefaultWsdl11Definition` does not generate Java DTOs, execute business logic, or implement SOAP endpoints by itself. It produces a **WSDL 1.1 description** from those settings and the corresponding XSD. For WSDLs requiring special structures, multiple operations/faults/parts, or complex policies, managing a **static WSDL** provides tighter contract control.

### 5.1. Dynamic WSDL vs. Static WSDL

| Publication Approach | Advantages | Things to Note |
| --- | --- | --- |
| `DefaultWsdl11Definition` from XSD | Fast, minimal manual WSDL authoring | Relies on operation naming conventions; must inspect generated WSDL output |
| Static WSDL managed in source | Full control over `binding`, `message`, `fault`, policies | Must keep URLs and XSD imports synchronized |

In a contract-first workflow, **the WSDL exposed to partners is the actual contract**. Whether dynamic or static, changes can break code-generated clients. Maintain comparison checks or snapshots of WSDL/XSD across new releases.

## 6. Creating a Minimal `@Endpoint`

To smoke-test before setting up JAXB code generation, you can accept payloads as DOM `Element` and return `Source`. This lets you focus on verifying that the servlet receives SOAP requests and `@PayloadRoot` routes to the endpoint.

~~~java
package example.orders.ws;

import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.transform.StringSource;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

@Endpoint
public class OrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Element request) {
        NodeList orderIds = request.getElementsByTagNameNS(
                NS, "orderId");

        if (orderIds.getLength() != 1
                || orderIds.item(0).getTextContent().isBlank()) {
            throw new IllegalArgumentException(
                    "Expected one nonempty orderId");
        }

        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>FOUND</o:status>" +
                "</o:GetOrderResponse>"
        );
    }
}
~~~

On Java 11+, `String.isBlank()` checks for whitespace-only strings. Imports from `javax.xml.transform` and `org.w3c.dom` still belong to standard Java XML APIs; they are **not** a bug mixing `javax.servlet` with `jakarta.servlet`.

**This example is strictly a Spring-WS infrastructure smoke test**:

- `@Endpoint` declares a SOAP handler.
- `@PayloadRoot` maps the root QName `{urn:example:orders:v1}GetOrderRequest`.
- `@RequestPayload Element` receives the root element of the SOAP Body.
- `@ResponsePayload Source` returns the response XML element for Spring-WS to wrap in a SOAP Body.
- The method reads `orderId` to illustrate input checks, yet always returns `FOUND`. There is no database query or real order lookup.

For production services, use JAXB DTOs generated from XSD, validate full payloads against XSD, and map business exceptions to contract-defined SOAP Faults. Avoid manual XML string concatenation when embedding user input into responses: unescaped interpolation can produce malformed XML or data security vulnerabilities.

### 6.1. Why Might You Not See a Friendly SOAP Fault Yet?

A Java `IllegalArgumentException` in this example does not automatically translate into a typed SOAP Fault per WSDL. When building the full contract, use Spring-WS exception resolution mechanisms such as `SoapFaultMappingExceptionResolver` or `SoapFaultAnnotationExceptionResolver`, and define a structured `detail` element. The setup here only proves the app receives and returns SOAP messages for valid requests.

## 7. Running and Testing the Spring Boot Application

A starter configuration:

~~~properties
# src/main/resources/application.properties
server.port=8080
~~~

With Maven configured with the Spring Boot plugin, run:

~~~bash
mvn spring-boot:run
~~~

Or after packaging an executable JAR:

~~~bash
java -jar target/order-soap-service.jar
~~~

The JAR filename depends on `artifactId`, `version`, and Maven configuration. These two commands are practice instructions, not commands executed while authoring this document.

### 7.1. Checking the WSDL

Locally with no context path, try accessing:

~~~text
http://localhost:8080/ws/orders.wsdl
~~~

The WSDL should contain `wsdl:service`, `wsdl:port`, `wsdl:binding`, `wsdl:portType`, and corresponding XSD elements. Check `soap:address/@location`: this must be the SOAP request target URL appropriate for the running environment.

Using a REST client or terminal, send an HTTP GET:

~~~bash
curl -i http://localhost:8080/ws/orders.wsdl
~~~

In Windows PowerShell, `curl` may be aliased depending on your environment; to invoke standard cURL directly, call `curl.exe`.

### 7.2. Sending a SOAP 1.1 Request

Message content:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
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

If saved in `request.xml`, send:

~~~bash
curl -i -X POST http://localhost:8080/ws/orders \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: ""' \
  --data-binary @request.xml
~~~

The WSDL configuration example in section 5 **did not set a custom SOAPAction**; `SOAPAction: ""` is used for the illustrative SOAP 1.1 request. If the contract publishes a specific action, clients must send that exact action or follow binding/partner requirements.

The expected SOAP 1.1 response looks like:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
    <soap:Body>
        <o:GetOrderResponse>
            <o:status>FOUND</o:status>
        </o:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
~~~

Actual prefixes and XML formatting may vary, as SOAP serializers are free to choose prefixes. Compare using **namespace URI + local name**, rather than requiring the literal `soap` or `o` prefixes.

### 7.3. How to Verify an Application Is Initialized Correctly

At minimum, confirm:

1. The application starts with no Spring bean or Servlet mapping errors.
2. GET WSDL returns a valid document; request/response QNames point to the correct XSD.
3. `soap:address` in the WSDL points to the URL actually accepting POST requests.
4. POSTing a valid SOAP request returns a SOAP Envelope containing `GetOrderResponse`.
5. Root QNames and namespaces outside the contract are not mistakenly routed to the `GetOrder` operation.

Until these pass, adding security or JAXB may mask foundational initialization bugs; verify contract exposure and routing first.

## 8. Initializing with Standalone Spring, Without Spring Boot

Spring-WS can run inside a standard Spring web application. The example here uses **Java configuration + `WebApplicationInitializer`** on a **Jakarta-compatible Servlet container**. No `@SpringBootApplication`, executable JAR, or Spring Boot starters are needed.

### 8.1. Required Dependencies

For Maven, the application needs:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-context</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-web</artifactId>
    </dependency>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <scope>provided</scope>
    </dependency>
</dependencies>
~~~

This is an **illustrative dependency snippet**, not a standalone buildable POM: a non-Boot project must declare compatible versions via `dependencyManagement`/BOM and configure `war` packaging, compiler, and WAR plugin settings for the target container. `jakarta.servlet-api` is marked `provided` when the external Servlet container supplies that API.

Some needed libraries are pulled in transitively; to pin versions, use a compatible BOM rather than picking individual versions arbitrarily. For traditional apps based on `javax.servlet.*`, use a compatible Java EE/Servlet container version set instead of substituting the Jakarta snippet above directly.

### 8.2. WAR Project Structure

An illustrative layout:

~~~text
order-soap-war/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── example/orders/ws/
        │       ├── WsInitializer.java
        │       ├── WsContractConfig.java
        │       └── OrderEndpoint.java
        ├── resources/
        │   └── xsd/orders.xsd
        └── webapp/
            └── WEB-INF/
~~~

Reuse **the exact same `WsContractConfig`, `OrderEndpoint`, and `orders.xsd`** from sections 3, 5, and 6. Because those classes depend only on Spring-WS/Spring Framework (not `SpringApplication`), they run unmodified in standalone Spring.

### 8.3. Registering the Servlet via `WebApplicationInitializer`

~~~java
package example.orders.ws;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRegistration;
import org.springframework.web.WebApplicationInitializer;
import org.springframework.web.context.support.AnnotationConfigWebApplicationContext;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

public class WsInitializer implements WebApplicationInitializer {

    @Override
    public void onStartup(ServletContext servletContext)
            throws ServletException {

        AnnotationConfigWebApplicationContext context =
                new AnnotationConfigWebApplicationContext();
        context.register(WsContractConfig.class);

        MessageDispatcherServlet servlet =
                new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);

        ServletRegistration.Dynamic registration =
                servletContext.addServlet("spring-ws", servlet);
        registration.setLoadOnStartup(1);
        registration.addMapping("/ws/*");
    }
}
~~~

Key concepts:

- The Servlet container discovers `WebApplicationInitializer` through Spring Web's startup infrastructure.
- `AnnotationConfigWebApplicationContext` loads `WsContractConfig`, picking up `@EnableWs`, WSDL/XSD beans, and endpoint scanning.
- `MessageDispatcherServlet` serves requests under `/ws/*`, just like Boot's servlet registration in section 4.
- No Boot auto-configuration is required; the web application lifecycle is managed by the Servlet container and Spring Web context.

With a WAR named `order-soap-war.war`, the container context path may be `/order-soap-war`. The WSDL URL is then typically:

~~~text
http://localhost:8080/order-soap-war/ws/orders.wsdl
~~~

Corresponding SOAP endpoint:

~~~text
http://localhost:8080/order-soap-war/ws/orders
~~~

**The context path depends on the WAR filename and actual deployment configuration.** Never assume a WAR always runs at root `/`; nor infer the endpoint URL from the WSDL name if servlet mapping or `locationUri` changed.

### 8.4. Traditional Spring XML Option

A legacy system may register `MessageDispatcherServlet` in `web.xml` and use an XML context file instead of Java configuration. For example, a servlet snippet in `web.xml`:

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

This is a **fragment inside `web-app`**, not a complete `web.xml` file. `spring-ws.xml` must declare the Spring-WS beans equivalent to `@EnableWs`, schemas, WSDL definitions, and endpoints. You can use the Spring-WS XML namespace configuration matching your deployed version.

Do not simultaneously declare the servlet in `web.xml` **and** use `WebApplicationInitializer` to create another servlet on the same `/ws/*`; the Servlet container may report duplicate mappings or behave unpredictably. Within one WAR, choose a single bootstrap mechanism and verify the resulting mappings.

## 9. Comparing the Startup Flows of Both Approaches

~~~mermaid
flowchart TB
    subgraph BOOT["Spring Boot"]
        BA["@SpringBootApplication"]
        BB["Boot ApplicationContext"]
        BC["ServletRegistrationBean"]
        BA --> BB --> BC
    end
    subgraph STANDALONE["Standalone Spring"]
        SA["Servlet container deploys WAR"]
        SB["WebApplicationInitializer"]
        SC["AnnotationConfigWebApplicationContext"]
        SA --> SB --> SC
    end
    BC --> D["MessageDispatcherServlet /ws/*"]
    SC --> D
    D --> E["@Endpoint + @PayloadRoot"]
    D --> F["WSDL bean orders + XSD"]
~~~

Both approaches converge at:

`MessageDispatcherServlet → Spring-WS endpoint mapping → SOAP request/response processing`

The difference lies in **who creates and wires the Spring context and servlet**. Thus, when migrating a project between Boot and a traditional Spring application, you typically do not need to rewrite XSDs/WSDLs or business rules, though you must adapt bootstrapping, packaging, environment config, and dependencies.

## 10. Adding Contract-First JAXB

Once the SOAP pipeline is confirmed working with `Element`/`Source`, the next step is usually using **JAXB** to map request/response XML into Java classes.

Recommended workflow:

1. Finalize the operation XSD, including namespaces, data types, element ordering, and optional/nillable constraints.
2. Configure **XJC/JAXB code generation** compatible with your Java/Spring generation (Jakarta or javax).
3. Generate Java classes and `ObjectFactory` from the XSD; do not redefine QNames differently from the contract.
4. Use generated classes in endpoints, or configure `Jaxb2Marshaller` when explicit marshalling/unmarshalling is needed (especially for SOAP clients).
5. Validate JAXB-marshalled XML against the schema, checking namespaces, empty/nil elements, and SOAP version.

Example endpoint after generating `GetOrderRequest` and `GetOrderResponse`:

~~~java
@Endpoint
public class JaxbOrderEndpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public JaxbOrderEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        GetOrderResponse response = new GetOrderResponse();
        response.setStatus(
                service.findStatus(request.getOrderId())
        );
        return response;
    }
}
~~~

This is an **illustrative variant meant to replace** the earlier DOM endpoint; do not register it concurrently with `OrderEndpoint` for the same root QName. `OrderService` and the JAXB classes are application components to implement/generate from XSD. Whether an endpoint can accept/return DTOs directly also depends on the generated JAXB type (whether it has `@XmlRootElement` or uses `JAXBElement`) and the configured argument resolvers/return value handlers.

A client using `WebServiceTemplate` can configure `Jaxb2Marshaller`:

~~~java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("example.orders.ws.schema");
marshaller.afterPropertiesSet();

WebServiceTemplate template = new WebServiceTemplate();
template.setMarshaller(marshaller);
template.setUnmarshaller(marshaller);
~~~

The snippet assumes `example.orders.ws.schema` is the actual package containing generated JAXB classes and valid context metadata. Match the generated package and the JAXB runtime on the classpath; this is not a universal value for every project. To send SOAP 1.1 with a specific action, you can use `SoapActionCallback` and the URL from `soap:address` in the WSDL; however, the minimal WSDL/endpoint example does not yet require a non-empty action.

Note: **merely adding `Jaxb2Marshaller` to the context does not guarantee every endpoint method converts JAXB types as expected**; check annotations, generated JAXB classes, and actual adapter configurations.

## 11. Components to Add When Moving from Example to Enterprise System

Getting the servlet and endpoint running is only step one. A resilient integrated SOAP service also needs invalid-data handling, security, connectivity hardening, and testing.

| Component | Purpose | When to Integrate |
| --- | --- | --- |
| `PayloadValidatingInterceptor` | Validate requests/responses against XSD | Once XSD and endpoints are stable |
| SOAP Fault resolver | Convert exceptions into contract-compliant SOAP Faults | When defining error cases and fault codes |
| JAXB/XJC | Typed XML ↔ Java mapping | Once the contract is stable enough for codegen |
| `WebServiceTemplate` | Build SOAP clients calling partner services | When the app needs outbound SOAP calls |
| WS-Security interceptor | Verify/attach signatures, timestamps, tokens per policy | When the contract requires message security |
| TLS / mTLS | Protect transport, authenticate server/client certificates | Before integrating secured environments |
| Timeout and retry policy | Prevent hanging requests, control retries | When network dependencies have side effects |
| Metrics, tracing, correlation ID | Debug issues across proxies and multiple services | Before production rollout |
| WSDL/XML compatibility tests | Catch breaking changes for clients | In CI and before every release |

### 11.1. XSD Validation

`@PayloadRoot` only selects a handler; **it does not replace full XSD validation**. If a request carries the expected root element with wrong data types or missing child elements, the DOM endpoint in the example can still be invoked.

Spring-WS provides `PayloadValidatingInterceptor` to enforce validation when registered in the interceptor chain. Decide whether to validate requests, responses, or both, along with the error policy for invalid data. Never assume the app validates payloads automatically just because `XsdSchema` is loaded for WSDL generation.

### 11.2. SOAP Faults and HTTP Status Codes

When business errors occur, define how **SOAP Faults** are represented (SOAP 1.1: `faultcode`/`faultstring`/`detail`; SOAP 1.2: `Code`/`Reason`/`Detail`). HTTP status codes depend on SOAP version/binding and infrastructure. For example, a SOAP 1.1 Fault over HTTP usually uses HTTP 500, whereas an HTML HTTP 500 page returned by a gateway is **not** a SOAP Fault.

Endpoints need clear exception handling so stack traces, connection strings, or sensitive data never leak inside SOAP Faults returned to clients.

### 11.3. XML Security, WS-Security, and Certificates

Spring-WS can be configured with interceptors for message-level security, such as WS-Security mechanisms backed by supporting libraries. Requirements for digital signatures, username tokens, timestamps, and certificate verification must follow the partner's policy/contract, not rely solely on HTTPS.

Avoid disabling TLS certificate verification to bypass connection errors in test environments and carrying that configuration into production. Also restrict external entities when parsing XML directly to prevent unintended external resource access.

## 12. Common Initialization Errors and How to Check Them

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| App fails to start due to missing class | Incompatible BOM/Spring-WS version, missing dependency | Dependency tree, Java/Jakarta APIs, Spring versions |
| WSDL URL returns HTTP 404 | Wrong WSDL bean name, wrong servlet mapping, or different context path | Bean `orders`, `/ws/*`, actual URL |
| WSDL downloads but SOAP POST fails | Wrong `soap:address`, POSTing to `.wsdl`, different proxy route | `setLocationUri`, POST URL, and gateway |
| HTTP 405 | Sending GET to a POST-only endpoint or wrong servlet route | HTTP method and endpoint URL |
| HTTP 415 | `Content-Type` does not match SOAP version | `text/xml` for SOAP 1.1, `application/soap+xml` for SOAP 1.2 |
| SOAP Fault `VersionMismatch` | SOAP Envelope namespace uses wrong version | Exposed binding and message factory |
| "No endpoint mapping found" | `@Endpoint` not scanned or root QName mismatches `@PayloadRoot` | Component scan, namespace/localPart |
| `orders.xsd` not found | Wrong resource path/classpath or file omitted from package | `src/main/resources/xsd/orders.xsd` and classpath |
| JAXB marshal/unmarshal fails | Classes generated in wrong package/namespace or missing JAXB runtime | XJC config, `@XmlRootElement`, `contextPath`, actual XML |
| WAR runs at unexpected URL | Servlet container context path changed | WAR name, container config, reverse proxy |
| WSDL exposes `http://localhost:...` | Service runs behind proxy without address rewriting | `transformWsdlLocations`, forwarded headers, public URL |
| TLS handshake failure | Truststore, certificate chain, hostname, mTLS | Inspect certificates/keystores per environment |

Do not tweak WSDLs or actions by guesswork when errors happen. Record the **actual URL**, HTTP status, Content-Type, SOAP version, Body root QName, and endpoint mapping logs. If there is only a DNS/TCP/TLS error, there is usually no SOAP response to analyze yet.

## 13. Testing Strategy Immediately After Initialization

Prioritize tests proving each layer is wired properly:

| Test Case | Spring Boot | Standalone Spring |
| --- | --- | --- |
| Spring context starts | `@SpringBootApplication` scans endpoint/config | `WebApplicationInitializer` loads context cleanly |
| Servlet receives requests | `/ws/*` mapping works | `/ws/*` mapping works on container |
| GET WSDL | `/ws/orders.wsdl` returns valid contract | `/<context-path>/ws/orders.wsdl` returns valid contract |
| XSD loaded | `ordersSchema` bean loads from classpath | Same bean loads from classpath |
| Valid SOAP POST | Matches `@PayloadRoot` and returns SOAP response | Same endpoint selection |
| Wrong root namespace | Not mistakenly routed to `GetOrder` | Same expectation |
| XSD-invalid payload | Caught when validating interceptor is enabled | Same expectation |
| SOAP 1.2 sent to SOAP 1.1 endpoint | Do not assume it will be accepted | Same expectation |
| Public WSDL behind proxy | Contains no unintended internal URLs | Same |
| HTTPS/mTLS connection | Verify runtime infrastructure | Verify container infrastructure |

With Spring-WS, `MockWebServiceClient` helps test endpoint handling at the SOAP message level; verifying HTTP statuses, TLS, servlet mappings, and reverse proxies usually requires an HTTP(S) integration environment. A test invoking Java methods directly does not prove WSDL, servlet, or JAXB wire XML is correct.

### 13.1. At Least One SOAP Content Test

Test thinking for the `GetOrder` operation:

~~~text
Given:
  - Spring-WS application/context is started.
  - SOAP Body contains {urn:example:orders:v1}GetOrderRequest.
  - Field orderId = "ORD-1001".
When:
  - Client sends request to the SOAP endpoint.
Then:
  - Response is a valid SOAP Envelope.
  - SOAP Body contains {urn:example:orders:v1}GetOrderResponse.
  - Field status = "FOUND".
  - No SOAP Fault is returned.
~~~

The next test should send a `GetOrderRequest` missing `orderId` and confirm the application handles it according to the configured **XSD validation and fault contract**; the minimal DOM example in section 6 does not yet represent a complete Fault policy.

## 14. Practice Exercise

You need to create a SOAP service providing a `CheckInventory` operation that accepts a product code and returns available stock quantity. Implement **one of the two initialization approaches**, then try deploying the other approach using the same XSD.

Suggested input:

~~~xml
<i:CheckInventoryRequest xmlns:i="urn:example:inventory:v1">
    <i:productCode>SKU-001</i:productCode>
</i:CheckInventoryRequest>
~~~

Suggested output:

~~~xml
<i:CheckInventoryResponse xmlns:i="urn:example:inventory:v1">
    <i:quantity>12</i:quantity>
</i:CheckInventoryResponse>
~~~

Practice requirements:

1. Create an XSD with global elements `CheckInventoryRequest`/`CheckInventoryResponse`, `elementFormDefault="qualified"`; declare `quantity` as `xs:int`.
2. Create a `DefaultWsdl11Definition` bean named `inventory`, with the right target namespace, SOAP 1.1 document/literal, and a clear location URI.
3. Register the servlet and an `@Endpoint` matching `{urn:example:inventory:v1}CheckInventoryRequest`.
4. Fetch the WSDL via HTTP GET and inspect `wsdl:portType`, `wsdl:binding`, and `soap:address`.
5. Send a SOAP request via POST and compare the response XML against the XSD.
6. Change prefix `i` to another prefix while keeping the URI; verify the endpoint still resolves the QName properly.
7. Send a request with a wrong root namespace; verify an appropriate mapping/validation error occurs without entering the wrong business handler.
8. Deploy under a URL with a context path or behind a reverse proxy; verify the exposed WSDL address matches the actual SOAP URL.

**Completion criteria:** the same XSD contract is served consistently across both bootstrap approaches; clients can read the WSDL and invoke the endpoint; tests prove namespaces, servlet mappings, and SOAP payloads conform to the contract.

## 15. Key Takeaways

- **Spring Boot** simplifies bootstrapping, dependencies, and operations; **standalone Spring** allows direct configuration of contexts and Servlet containers. Both share Spring-WS and support contract-first development.
- **XSD is designed first**, then `DefaultWsdl11Definition` can expose a WSDL from the XSD; the generated WSDL must be read and checked, especially operation names, bindings, namespaces, and addresses.
- **`MessageDispatcherServlet`** is the HTTP entry point for SOAP; servlet mapping, WSDL location, and POST target URL must align.
- **`@EnableWs`**, `@Endpoint`, and `@PayloadRoot` connect Spring-WS configuration to the SOAP Body's root QName; component scanning must be accurate.
- **JAXB code generation is a separate step**: adding Spring-WS starters or dependencies does not automatically generate DTOs from XSD. Pick the right Jakarta/javax generation to avoid classpath and marshal/unmarshal errors.
- **An accessible WSDL does not mean the SOAP endpoint works.** Send real requests, inspect SOAP Body/responses, and verify behind proxies, context paths, or TLS.
- After initialization, continue adding **XSD validation, SOAP Faults, interceptors, WS-Security, certificates, and compatibility tests** so enterprise services operate reliably.
