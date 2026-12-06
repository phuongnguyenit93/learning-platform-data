# Coordinating Spring Boot Auto-Configuration with Application-Declared Beans

## 1. The problem: how much auto-configuration, how much explicit declaration?

When building **Spring Web Services (Spring-WS)** services, Spring Boot helps set up the runtime environment, manage dependencies, and auto-register certain infrastructure components when conditions match. Meanwhile, the development team still has to define the service's own **XSD/WSDL, endpoints, message processing policies, validation, and security**.

For example, an application includes the `spring-boot-starter-web-services` dependency and is asked to provide the `GetOrder` SOAP operation:

- Spring Boot can prepare the registration of `MessageDispatcherServlet` on a URL path when the corresponding auto-configuration applies.
- The application declares `XsdSchema`, `DefaultWsdl11Definition`, and `@Endpoint` to define **the concrete contract and business logic**.
- The application may additionally declare `SoapMessageFactory`, `EndpointInterceptor`, `Jaxb2Marshaller`, and `WebServiceTemplate` when it needs control over SOAP version, schema validation, WS-Security, or outbound client integration.

The tricky part is deciding **which beans Boot should supply, which beans to declare yourself, and when a custom bean causes auto-configuration to back off**. Poor coordination can lead to two servlets on one mapping, two beans with the same name, mismatched SOAP 1.1/1.2 settings, or publishing a WSDL at one URL while the endpoint accepts POSTs at another.

Within the **Server Configuration** chapter, this lesson focuses on coordinating those two configuration sources for **contract-first** SOAP services. The principles also apply when implementing SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

## 2. Division of responsibilities between Spring Boot and Spring-WS

| Component | Boot typically provides | Application must explicitly decide |
| --- | --- | --- |
| HTTP server | Starts embedded Servlet container, port, context path | Networking, TLS, proxies, authentication, production config |
| `MessageDispatcherServlet` | Can auto-register when starter and conditions match | URL mapping, servlet customizations not exposed via properties |
| Spring application context | Bean creation/registration, DI, lifecycle | Bean names, package scanning, avoiding duplicate config |
| `@EnableWs` / endpoint mechanism | Libraries and integration support | Enabling annotation config and declaring `@Endpoint` properly |
| XSD/WSDL | Support for beans publishing WSDLs | XSD, `Wsdl11Definition`, namespace, location, and version |
| JAXB | Integration components per dependencies | Code generation from XSD, marshaller/unmarshaller mapping |
| SOAP message factory | May provide a default via Spring-WS infrastructure | SOAP 1.1/1.2 and custom factory when needed |
| Interceptors / SOAP Faults | APIs and extension points | XSD validation, WS-Security, fault mapping, and ordering |
| SOAP client | `WebServiceTemplate` and related builders/configs depending on version | Partner endpoint, timeouts, action, truststore, marshaller |

**Spring Boot auto-configuration does not mean "auto-generate the entire SOAP contract."** Merely adding the starter does not generate XSDs, WSDLs, JAXB classes, or a working business operation. Similarly, creating an `@Endpoint` will not expose a public URL if the Servlet is not properly registered.

### 2.1. Dependencies across layers

~~~mermaid
flowchart TD
    A["Spring Boot application + dependencies"] --> B["Conditional auto-configuration"]
    A --> C["Application @Configuration / @Bean"]
    B --> D["Spring ApplicationContext"]
    C --> D
    D --> E["MessageDispatcherServlet + message factory"]
    D --> F["XSD / WSDL definition"]
    D --> G["@Endpoint / interceptor / Fault resolver"]
    E --> H["SOAP request over HTTP(S)"]
    H --> G
    G --> I["SOAP response or SOAP Fault"]
~~~

This is a relationship diagram, not an exact guarantee of bean creation timing. Actual initialization order depends on auto-configuration conditions, bean dependencies, Servlet container setup, and Spring Boot/Spring-WS versions.

## 3. How auto-configuration works: conditions and back-off

Spring Boot loads auto-configurations based on **conditions**, such as the running application type, classes present on the classpath, properties, and declared beans. In Boot's source code, annotations like `@ConditionalOnClass`, `@ConditionalOnWebApplication`, and `@ConditionalOnMissingBean` decide whether to register default beans.

Mental flow:

~~~mermaid
flowchart TD
    A["Is Spring-WS on classpath?"] -->|No| B["Do not activate related configuration"]
    A -->|Yes| C["Does app support Servlet web?"]
    C -->|No| D["Do not register SOAP HTTP servlet via Servlet branch"]
    C -->|Yes| E["Evaluate beans / properties / conditions"]
    E --> F{"Auto-config conditions met?"}
    F -->|Yes| G["Boot registers default component"]
    F -->|No| H["Keep app config or skip this branch"]
~~~

For example, for a default bean guarded by `@ConditionalOnMissingBean`: when the application declares a matching bean itself, Boot typically **skips creating the default bean**. Even so:

- Not **every** auto-configuration uses identical back-off conditions; read the condition report or documentation for your exact version.
- Conditions may evaluate **bean type, bean name, or annotations**, not just a Java method name.
- `@Primary` affects bean selection only when dependency injection has multiple candidates; it **does not remove an already registered servlet** and does not resolve two conflicting URL mappings.
- Two beans with the same name are not a safe intentional setup; enabling bean-definition overriding to "fix" conflicts can mask broken configuration.
- Boot properties may stop taking effect for a component that the application has **created and registered manually**.

Therefore, never state "application-declared beans always beat all Boot defaults." Verify **exactly which beans were created, which auto-configurations backed off, and which servlet serves the URL**.

## 4. Shared example: contract-first SOAP OrderService

To compare relying on auto-configuration versus declaring beans manually, we use a small contract: `GetOrderRequest` takes an order ID; `GetOrderResponse` returns the order status.

File `src/main/resources/xsd/orders.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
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

Both global elements use namespace `urn:example:orders:v1`. Child elements `orderId` and `status` also belong to this namespace due to `elementFormDefault="qualified"`.

### 4.1. Dependencies

A dependencies snippet in `pom.xml` for a Spring Boot/Maven application:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>
    <dependency>
        <groupId>wsdl4j</groupId>
        <artifactId>wsdl4j</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is **not a complete POM**: the project also needs a Boot parent or BOM, appropriate Java/build plugin versions, and explicit versions for any dependency not managed by the BOM. The `wsdl4j` library is used in Spring-WS's WSDL 1.1 generation mechanism. Check your dependency tree and actual version-combination compatibility.

For modern Spring projects, consistently pick the **Jakarta Servlet/JAXB** generation; do not mix old `javax.servlet` APIs with a runtime expecting `jakarta.servlet`. Core Java XML APIs like `javax.xml.transform` retain the `javax` package and do **not** imply old JAXB/Servlet usage.

### 4.2. Boot entry point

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

Place configuration and endpoint classes under package `example.orders.ws` so component scanning finds them. This is the Spring Boot entry point; contract beans are described next.

## 5. Option A: keep the Boot auto-configured servlet

In many Spring Boot versions supporting Spring Web Services, Servlet auto-configuration can register `MessageDispatcherServlet` when the starter, environment, and conditions match. The path is adjusted via Boot properties:

~~~properties
server.port=8080
spring.webservices.path=/ws
~~~

In Boot versions supporting this property, `spring.webservices.path` sets the **root path of the SOAP servlet**. With this illustrative setup, a WSDL bean named `orders` is typically accessible at:

~~~text
http://localhost:8080/ws/orders.wsdl
~~~

and SOAP requests are sent to a URL matching the servlet mapping, for instance:

~~~text
http://localhost:8080/ws/orders
~~~

**Verify your actual Boot version and servlet mapping.** Property syntax and registration mechanics can vary across generations; when the app registers its own servlet manually, this property will not necessarily control the manual servlet.

### 5.1. Application declares XSD/WSDL contract

~~~java
package example.orders.ws;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class WsContractConfig {

    private static final String NS = "urn:example:orders:v1";

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(
            XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setServiceName("OrderService");
        definition.setTargetNamespace(NS);
        definition.setLocationUri("/ws/orders");
        definition.setSchema(ordersSchema);
        definition.setCreateSoap11Binding(true);
        definition.setCreateSoap12Binding(false);
        return definition;
    }
}
~~~

Component breakdown:

| Component | Role |
| --- | --- |
| `@EnableWs` | Enables annotation-based Spring-WS endpoint support in the context |
| `@Bean XsdSchema ordersSchema` | Loads the application's actual XSD into the context |
| `@Bean(name = "orders")` | WSDL definition bean name used to publish `orders.wsdl` per servlet convention |
| `setPortTypeName("OrdersPort")` | `portType` name generated in WSDL 1.1 |
| `setTargetNamespace(NS)` | Namespace of generated WSDL components |
| `setLocationUri("/ws/orders")` | SOAP address published in `soap:address` |
| `setCreateSoap11Binding(true)` | Generates a SOAP 1.1 binding in the example |

`DefaultWsdl11Definition` can infer the `GetOrder` operation from `Request`/`Response` suffixes per default convention. It **does not generate JAXB Java classes** or implement business logic. Inspect the published WSDL to verify inputs/outputs, bindings, actions, and addresses match expectations.

The key point of coordinating configuration: **Boot registers the servlet**, while **the application supplies the WSDL definition and schema**. Declaring `@Bean Wsdl11Definition` does not require Boot to drop its default servlet.

### 5.2. Declaring `@Endpoint` without creating a new servlet

To test SOAP payload mapping, use an endpoint accepting `Element` and returning `Source` (without generating JAXB classes first):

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

@Endpoint
public class OrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Element request) {
        NodeList ids = request.getElementsByTagNameNS(NS, "orderId");
        if (ids.getLength() != 1
                || ids.item(0).getTextContent().isBlank()) {
            throw new IllegalArgumentException(
                    "Exactly one nonempty orderId is required");
        }

        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>FOUND</o:status>" +
                "</o:GetOrderResponse>");
    }
}
~~~

This is a **configuration smoke test**, not a complete business endpoint. The response is static XML and error cases are not yet mapped to contract-compliant SOAP Faults. In real systems, use XSD-generated JAXB classes and validation before business processing.

Two things to distinguish:

1. `@PayloadRoot` selects an endpoint by the **QName of the first element in the SOAP Body**. It does not configure servlet URLs.
2. `@Endpoint` is a Spring stereotype discovered by Spring-WS in the context; it is **not equivalent to `@RestController`** and does not create a Spring MVC-style HTTP route.

If the WSDL loads yet POST returns "No endpoint mapping found", check package scanning, `@EnableWs`, and the root QName before changing the URL.

## 6. Option B: manually registering the servlet for advanced control

Some requirements exceed what Boot's property mapping offers, such as needing to:

- Enable `soap:address` transformation when publishing the WSDL behind a reverse proxy.
- Explicitly configure `MessageDispatcherServlet` initialization options.
- Integrate the SOAP servlet into an existing Servlet container setup.
- Use specialized URL mappings and control exact registration ordering.

In such cases, the application can register `MessageDispatcherServlet` via `ServletRegistrationBean`:

~~~java
package example.orders.ws;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@Configuration
public class ExplicitSoapServletConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            ordersSoapServlet(ApplicationContext context) {

        MessageDispatcherServlet servlet =
                new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);

        ServletRegistrationBean<MessageDispatcherServlet> registration =
                new ServletRegistrationBean<>(servlet, "/ws/*");
        registration.setName("orders-soap-servlet");
        return registration;
    }
}
~~~

This is an **alternative** to the automatic servlet setup in section 5, not code to drop into the same application without checking auto-configuration. Some Boot versions back off automatically when detecting a corresponding servlet registration bean; in other versions/configs, you may need to exclude that specific auto-configuration or adjust registration so **only one SOAP servlet serves the intended mapping**.

### 6.1. Avoiding two registrations fighting over the URL

Do not do this:

~~~text
Boot auto-config:
    MessageDispatcherServlet A -> /ws/*

Application @Bean:
    MessageDispatcherServlet B -> /ws/*

Result:
    mapping conflict, or requests route to a servlet/context
    different from what the team thinks is handling traffic.
~~~

Safe workflow:

1. Pick either **A (Boot manages registration)** or **B (application manages registration)** for the deployment environment.
2. If choosing B, inspect the condition report to confirm the automatic servlet registration backed off or was excluded using the right version's config.
3. Verify the Servlet container has **only one intended mapping** for `/ws/*`.
4. Test `GET /ws/orders.wsdl` and `POST /ws/orders`.
5. Ensure the `soap:address` URL matches the path served by the container/gateway.

Do not turn on `spring.main.allow-bean-definition-overriding=true` just to force one configuration to overwrite another. Bean overriding addresses **bean name** collisions; it does not guarantee **servlet mapping** collisions or previously created dependencies disappear.

### 6.2. Transforming WSDL locations behind a reverse proxy

Suppose the infrastructure is:

~~~text
SOAP client
  -> https://api.example.test/soap/orders
  -> gateway (public URL)
  -> http://orders:8080/ws/orders
  -> MessageDispatcherServlet
~~~

A WSDL served through the gateway can be wrong if it advertises an internal address:

~~~xml
<soap:address location="http://orders:8080/ws/orders"/>
~~~

`setTransformWsdlLocations(true)` can adjust the published address based on the request reaching the servlet. However, it **cannot automatically know** the public domain unless the reverse proxy forwards—and the app trusts and processes—metadata about host, scheme, port, and path.

If the gateway rewrites `/ws/orders` to `/soap/orders`, coordinate **location URI, servlet mapping, forwarded headers, and route rewriting**. Never assume simply enabling transform handles every case. Download the WSDL **through the real URL partners see** and compare `soap:address/@location` with the URL used for SOAP POSTs.

## 7. Infrastructure beans vs. contract beans: avoiding accidental overrides

Spring-WS-related beans can be grouped by responsibility:

| Group | Examples | Typically managed by |
| --- | --- | --- |
| Transport / bootstrap | Servlet registration, HTTP server | Boot or explicit app configuration |
| SOAP message infrastructure | `WebServiceMessageFactory` / `SoapMessageFactory` | Infrastructure default or custom bean |
| Contract | `XsdSchema`, `Wsdl11Definition` | Application |
| Endpoint | `@Endpoint`, mappings, adapters | Spring-WS support + application endpoints |
| Cross-cutting | `EndpointInterceptor`, Fault resolvers | Application |
| Client integration | `Jaxb2Marshaller`, `WebServiceTemplate` | Application or corresponding builder/config |

An application `XsdSchema` bean **does not override** a `SoapMessageFactory` because they are different types. Conversely, two beans of the same `XsdSchema` type can make a method or constructor parameter expecting `XsdSchema` ambiguous without `@Qualifier` or matching parameter names.

### 7.1. When an application has multiple XSDs

~~~java
@Bean("ordersSchema")
public XsdSchema ordersSchema() {
    return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
}

@Bean("customersSchema")
public XsdSchema customersSchema() {
    return new SimpleXsdSchema(
            new ClassPathResource("xsd/customers.xsd"));
}

@Bean(name = "orders")
public DefaultWsdl11Definition ordersWsdl(
        @Qualifier("ordersSchema") XsdSchema schema) {
    DefaultWsdl11Definition definition =
            new DefaultWsdl11Definition();
    definition.setPortTypeName("OrdersPort");
    definition.setTargetNamespace("urn:example:orders:v1");
    definition.setLocationUri("/ws/orders");
    definition.setSchema(schema);
    return definition;
}
~~~

This snippet is an **alternative variant**; do not add it alongside the same-named `ordersSchema` and `ordersWsdl` beans from section 5.2. It assumes imports for `@Bean`, `@Qualifier`, `ClassPathResource`, `XsdSchema`, `SimpleXsdSchema`, and `DefaultWsdl11Definition`. Using `@Qualifier` ensures the orders WSDL receives the **orders schema**, independent of bean creation order.

### 7.2. When multiple beans share the same interface

Rules:

- Where an exact bean is required, use **`@Qualifier`** or an explicit selection mechanism.
- `@Primary` can choose a default injection candidate, but does not distinguish published WSDLs by name.
- `Wsdl11Definition` beans are typically identified by **bean name** when serving `<bean-name>.wsdl`. Renaming the bean can change the public WSDL URL.
- If you define a bean using an infrastructure name used by Spring-WS convention, understand name-based lookup and potential bean collisions.

Never use a bean-selection mechanism to solve a problem in a different mechanism. For instance, `@Primary` cannot fix `/ws/*` being registered twice.

## 8. Customizing `SoapMessageFactory`: SOAP 1.1 and SOAP 1.2

Normally Spring-WS can build SOAP messages using a message factory like `SaajSoapMessageFactory`. If the contract uses only SOAP 1.1 and defaults are properly configured, you do not need to declare a factory manually.

When you need explicit control over the SOAP version, declare a bean looked up by the servlet/adapter according to your Spring-WS version's rules:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SoapFactoryConfig {

    @Bean(name = "messageFactory")
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory =
                new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
~~~

Spring manages bean lifecycle and invokes initialization callbacks; in example code, you do not need to call `afterPropertiesSet()` manually on a context-managed bean. Choosing this factory assumes an SAAJ dependency compatible with your Spring-WS version.

**Important note:** the name `messageFactory` is a meaningful convention in certain Spring-WS servlet/adapter mechanisms. Inspect the actual `MessageDispatcherServlet` configuration, bean-name lookup, and runtime classpath rather than seeing your bean in the context and assuming every SOAP flow uses it.

### 8.1. Switching to SOAP 1.2

If you change:

~~~java
factory.setSoapVersion(SoapVersion.SOAP_12);
~~~

then you must also synchronize:

1. **WSDL binding**: publish an actual SOAP 1.2 binding, not just SOAP 1.1.
2. **SOAP Envelope**: use namespace `http://www.w3.org/2003/05/soap-envelope`.
3. **HTTP Content-Type**: typically `application/soap+xml` instead of `text/xml`.
4. **Action**: handle per SOAP 1.2/HTTP binding rules rather than mechanically applying SOAP 1.1 `SOAPAction` headers.
5. **Clients, interceptors, and Faults**: verify compatibility with the new SOAP version.

Changing a message factory bean **does not automatically update static WSDLs or partner clients**. For systems supporting both SOAP 1.1 and SOAP 1.2, explicitly design bindings, ports, factories, and test each invocation path.

### 8.2. Server factory differs from client factory

A **client-side** `WebServiceTemplate` can have its own message factory configured. A message factory bean used by the server servlet will not necessarily be picked up automatically by every newly created `WebServiceTemplate`. When controlling a client's SOAP version, configure it explicitly on the template/builder and inspect the outbound HTTP message.

## 9. Coordinating `@EnableWs`, endpoint mappings, and interceptors

`@EnableWs` enables Spring-WS annotation-driven infrastructure in the context. `@Endpoint` beans are discovered by Spring via component scanning; endpoint mappings use annotations like `@PayloadRoot` or `@SoapAction` according to registered mechanisms.

Do not confuse three tasks:

- **Servlet mapping:** whether an HTTP request enters `MessageDispatcherServlet`.
- **Endpoint mapping:** which handler receives a SOAP request once inside the dispatcher.
- **Payload validation:** whether the request's XML structure conforms to the XSD.

An application can succeed at the first step yet fail at later ones: `POST /ws/orders` reaches the right servlet, yet `@PayloadRoot` fails to match due to a wrong namespace; or the endpoint is selected, yet `orderId` violates the XSD.

### 9.1. Adding XSD validation via `WsConfigurer`

Assuming the `XsdSchema ordersSchema` bean already exists, the application can register `PayloadValidatingInterceptor`:

~~~java
import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class WsValidationConfig implements WsConfigurer {

    private final XsdSchema ordersSchema;

    public WsValidationConfig(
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
        validator.setValidateResponse(false);
        interceptors.add(validator);
    }
}
~~~

This is **supplementary configuration** for a project that already enabled `@EnableWs` in `WsContractConfig` in section 5.1. You do not need to repeat `@EnableWs` on every interceptor config class. If the project uses another interceptor integration style, choose one clear registration approach.

With `setValidateRequest(true)`, request payloads are validated against the XSD before the endpoint executes business logic according to interceptor chain rules. The example sets `setValidateResponse(false)` to focus on validating requests; in a real application, response validation can be enabled after all responses/faults are defined and performance impact is checked.

**Do not treat the existence of `XsdSchema` in the context as proof that validation is active.** It might only be used to generate the WSDL. Conversely, adding a validator whose schema does not match the payload namespace can reject valid business requests.

### 9.2. SOAP Fault resolvers also require configuration

Spring-WS provides `EndpointExceptionResolver` mechanisms, such as `SoapFaultAnnotationExceptionResolver` and `SoapFaultMappingExceptionResolver`. When you want business exceptions translated into SOAP Faults with specific codes/details, the application must register resolvers and verify resolver ordering.

Nothing guarantees every `IllegalArgumentException` or interceptor error becomes a **typed SOAP Fault in the WSDL** simply because `@EnableWs` is present. Define fault XML in the XSD/WSDL when partners need a stable contract, and test actual SOAP Bodies.

## 10. SOAP client beans inside the same server application

A SOAP server application is sometimes also a SOAP client of another service. In that case, there are two related yet independent configurations:

| Role | Primary components |
| --- | --- |
| Server receiving SOAP | `MessageDispatcherServlet`, `@Endpoint`, `Wsdl11Definition` |
| Client sending SOAP | `WebServiceTemplate`, `Jaxb2Marshaller`, message sender, SOAP action/URL |

Example declaring a client manually:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class PartnerSoapClientConfig {

    @Bean("partnerMarshaller")
    public Jaxb2Marshaller partnerMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("example.orders.partner.schema");
        return marshaller;
    }

    @Bean("partnerWebServiceTemplate")
    public WebServiceTemplate partnerWebServiceTemplate(
            Jaxb2Marshaller partnerMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(partnerMarshaller);
        template.setUnmarshaller(partnerMarshaller);
        return template;
    }
}
~~~

`example.orders.partner.schema` is an **illustrative package** of JAXB classes generated from the partner's XSD. A compatible JAXB runtime is required; some global element classes may require `JAXBElement` from `ObjectFactory` when marshalling. In projects with multiple marshallers, use `@Qualifier("partnerMarshaller")` at injection sites to avoid picking the wrong mapping.

With SOAP 1.1, `SoapActionCallback` can be used when sending:

~~~java
Object response = partnerWebServiceTemplate.marshalSendAndReceive(
        "https://partner.example.test/soap/orders",
        request,
        new SoapActionCallback("urn:partner:GetOrder"));
~~~

`partnerWebServiceTemplate` and `request` are application-created objects; the URL/action are examples only. Configure timeouts, SOAP version, certificates/truststore, and WS-Security to match the contract. Even if Boot provides a client builder or configuration mechanism in some version, **a manually instantiated template will not automatically carry all desired transport/security settings**.

### 10.1. Do not turn every client into an ambiguous global bean

If the server integrates with multiple partners, name them distinctly:

~~~text
partnerAWebServiceTemplate
partnerBWebServiceTemplate
internalOrderWebServiceTemplate
~~~

Each client may have its own JAXB context, SOAP version, endpoint URL, certificate, and timeout. Do not create multiple unnamed `WebServiceTemplate` beans and inject by type without qualifiers; and do not share one truststore or key across all partners if security policy requires isolation.

## 11. Properties and beans: distinguishing two levels of customization

Spring Boot generally prefers providing **official properties** for common adjustments, such as HTTP port, context path, and SOAP servlet path. When behavior not covered by properties is needed, the application may use `@Bean` definitions or customizers at the proper extension points.

| Need | Usually start from |
| --- | --- |
| Change local HTTP port | `server.port` |
| Change app-wide context path | `server.servlet.context-path` |
| Change root SOAP path with Boot-managed servlet | `spring.webservices.path` if supported by version |
| Define request/response elements | Application-managed XSD |
| Publish WSDL for a service | Clearly named `Wsdl11Definition` bean |
| Transform `soap:address` per request | Corresponding `MessageDispatcherServlet` configuration |
| Validate XML payloads | `PayloadValidatingInterceptor` and XSD |
| Define business SOAP Faults | Exception resolver and fault contract |
| Authenticate WS-Security | Security interceptor/policy and certificates |
| Call partner SOAP services | `WebServiceTemplate` and transport/security config |

**Rule of thumb:** use properties to tune components that Boot **is managing**; use beans to add behavior or replace components intentionally. For application-registered components, do not expect all related Boot properties to apply automatically.

### 11.1. Example error from confusing property scope

Suppose:

~~~properties
spring.webservices.path=/services
~~~

yet the application still manually registers:

~~~java
return new ServletRegistrationBean<>(servlet, "/ws/*");
~~~

If the manual registration is the active one, SOAP requests go to **`/ws/*`** per its mapping; you cannot assume `spring.webservices.path=/services` updated that mapping. This is why you must verify the actually registered servlets rather than looking only at `application.properties`.

## 12. When auto-configuration and application-declared beans conflict

| Symptom | Possible cause | Direction to check |
| --- | --- | --- |
| Startup reports duplicate bean definition | Same bean name declared by two configs | Check bean names, imports; avoid blind overriding |
| Servlet mapping `/ws/*` conflicts | Both Boot and app register servlets, or overlap with another servlet | Auto-config conditions, registration beans, servlet mappings |
| WSDL loads, yet POST returns 404/405 | `soap:address` does not match request-receiving URL | WSDL URL, `setLocationUri`, servlet mapping, gateway |
| `No endpoint mapping found` | Wrong payload QName, scan missed `@Endpoint` | Namespace, local name, component scan, and `@EnableWs` |
| Two `XsdSchema` beans and injection fails | Spring cannot disambiguate schema | `@Qualifier` or explicit bean names |
| SOAP 1.2 client rejected | SOAP 1.1 factory, WSDL binding, or Content-Type mismatch | Envelope namespace, SOAP factory, WSDL binding |
| `SOAPAction` differs from expectations | Wrong client callback/action mapping | WSDL action and actual HTTP headers |
| Validator does not run | Interceptor not registered or mapping bypasses chain | `WsConfigurer`, endpoint interceptor configuration |
| Endpoint throws exception returning wrong Fault | Resolver/fault detail not configured | Resolver chain, SOAP version, XSD/WSDL fault |
| WSDL contains internal HTTP address | Reverse proxy / location transform misconfigured | Public URL, trusted forwarded headers, WSDL response |
| Client JAXB fails to marshal | Wrong JAXB context package, missing runtime, root needs wrapper | Generated classes, `ObjectFactory`, marshaller |
| TLS or WS-Security fails | Security configured separately from servlet/endpoint | Truststore, keystore, policy, security interceptors |

### 12.1. Reading the condition evaluation report

In development, you can run the Boot application in debug mode to inspect the auto-configuration condition report:

~~~bash
java -jar app.jar --debug
~~~

The name `app.jar` is illustrative. The report typically shows which configurations matched and which did not, along with reasons. Seeing a `@Bean` in source code alone is not enough to be sure Boot skipped an auto-configuration branch.

If the project includes Spring Boot Actuator, **conditions/beans** endpoints can be used per internal configuration and access controls to diagnose issues. Never expose these diagnostic endpoints to the public Internet; they can leak application configuration details.

### 12.2. Reading Spring-WS logs appropriately

In test environments, raising log levels for servlet/mapping and Spring-WS components helps identify root QNames, SOAP actions, and request routing. However, do not enable full SOAP Body/Header logging in production without masking, size limits, and retention policies.

Practical verification order:

1. Is there exactly one SOAP servlet serving the expected URL?
2. Is the WSDL bean accessible at `<bean-name>.wsdl`?
3. Does the `soap:address` URL actually route to the right servlet?
4. Does the SOAP Body root QName match `@PayloadRoot`?
5. Do interceptors, schemas, and the message factory agree on SOAP version and namespace?
6. Do responses/Faults conform to the WSDL and HTTP binding?

## 13. Testing with HTTP and XML

For the OrderService example running locally, GET the WSDL:

~~~bash
curl -i http://localhost:8080/ws/orders.wsdl
~~~

SOAP 1.1 request sent to `/ws/orders` (assuming servlet mapping, WSDL address, and SOAP version are verified):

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

Because the `DefaultWsdl11Definition` example did not declare a specific action, an empty header illustrates SOAP 1.1. If the runtime WSDL publishes a specific `soapAction`, clients must follow the published contract. A successful HTTP response typically has a SOAP Body like:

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

This is **structural illustrative XML**; do not require the serializer to preserve prefixes or whitespace. When using `PayloadValidatingInterceptor`, also send schema-invalid requests—such as omitting `orderId`—to confirm the validator actually participates in the chain.

### 13.1. Configuration test matrix

| Test | Expectation |
| --- | --- |
| Boot-managed SOAP servlet only | Single servlet mapping matching property |
| Explicit registration only | Single manual servlet mapping, no conflicting mapping |
| GET `/ws/orders.wsdl` | WSDL has right request/response elements, binding, and address |
| POST SOAP 1.1 with right QName | `@Endpoint` is invoked and returns SOAP response |
| POST with wrong namespace | Not accidentally mapped to a valid endpoint |
| POST missing `orderId` with XSD validation enabled | Validator catches the XSD violation |
| Add a second XSD | Corresponding WSDL gets the right schema via qualifier |
| Instantiate JAXB client | Marshals/unmarshals per schema and root element |
| Send SOAP 1.2 to SOAP 1.1-only config | Compatibility error is clearly identified |
| Enable custom factory | Runtime uses expected factory without unintended duplicate beans |
| Enable Fault resolver | Business exception becomes Fault with defined code/detail |
| Public WSDL via HTTPS gateway | `soap:address` points to the exact public endpoint URL |
| WS-Security sign/verify | Security interceptor runs in the right order and per policy |

`MockWebServiceClient` is useful for testing endpoints, payloads, and interceptors inside a Spring context; `MockWebServiceServer` supports testing clients. To verify **Servlet mapping, HTTP status, TLS, proxies, and public WSDL addresses**, integration tests over real HTTP(S) or an appropriate transport-simulating environment are needed.

**You do not need to test every implementation detail.** Focus on behaviors observable by users and partners: valid WSDL, right URLs, valid SOAP messages, properly categorized errors, and application-declared configurations not breaking automatic components.

## 14. Scaling strategy for enterprise environments

Once basic SOAP server configuration works, expand cohesively rather than adding scattered beans:

### 14.1. XSD/WSDL and JAXB

Design XSDs around business requirements, lock namespaces, and explicitly set `minOccurs`/`nillable` and data types. Generate JAXB with tools compatible with your Java/Jakarta generation. Inspect the WSDL after Boot/Spring-WS publishes it; using `DefaultWsdl11Definition` does not replace contract testing.

### 14.2. XSD validation and SOAP Faults

Register the validator in the interceptor chain and define request/response validation scope. For business errors, produce Faults matching the SOAP version and detail structure defined in the contract. Avoid leaking stack traces, credentials, and user data in Faults returned to partners.

### 14.3. XML parsers, WS-Security, and certificates

When the application parses XML itself or uses low-level parsers/transformers, control external entities, schema imports, and external resources. For WS-Security, interceptor ordering and policies verifying signatures, timestamps, and tokens must be explicit. HTTPS/TLS protects the connection; WS-Security covers distinct message-level protection requirements. Boot does not auto-generate truststores, keystores, or partner-specific policies.

### 14.4. Operational observability

Log correlation IDs, operation names, host/path URLs, SOAP version, HTTP status codes, and fault codes as needed. Do not log full SOAP Headers/Bodies by default. For requests with side effects—such as creating invoices or transferring funds—a timeout does not prove the server did not process it; retries must rely on idempotency or transaction state.

### 14.5. Multiple deployment environments

Local may use `http://localhost:8080/ws/orders`, staging an internal hostname, and production HTTPS via a gateway. **Do not hard-code production URLs inside Java endpoints**, yet ensure the public WSDL advertises the exact endpoint clients actually call. Clients generated from older WSDLs may keep older URLs; verify and version contracts during rollouts.

## 15. Configuration analysis exercise

A project has:

~~~properties
spring.webservices.path=/soap
~~~

and simultaneously declares:

~~~java
@Bean
ServletRegistrationBean<MessageDispatcherServlet> customSoapServlet(
        ApplicationContext context) {
    MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
    servlet.setApplicationContext(context);
    return new ServletRegistrationBean<>(servlet, "/ws/*");
}
~~~

In the same application there is also `@Bean(name="orders")` of type `DefaultWsdl11Definition` with `setLocationUri("/ws/orders")` and an `@Endpoint` accepting `GetOrderRequest`. Answer:

1. Can you conclude with certainty that both `/soap/orders` and `/ws/orders` serve SOAP?
2. Should you inspect the condition report before deciding to edit the property?
3. Does putting `@Primary` on the servlet bean guarantee there are no duplicate mappings?
4. If the WSDL publishes `/ws/orders` yet clients POST to `/soap/orders`, what must be reconciled?
5. Does adding `XsdSchema` alone enable XSD validation?

**Suggested answers:**

1. **No.** You must inspect which servlet registrations actually exist and which URL mappings are active. Boot properties do not necessarily govern manual registrations.
2. **Yes.** The condition report clarifies which auto-configurations matched, backed off, or were excluded.
3. **No.** `@Primary` affects dependency injection, not duplicate Servlet mappings.
4. Reconcile `soap:address`, the actual POST URL, Servlet container mappings, and gateway routes so they remain consistent.
5. **No.** You must register the corresponding interceptor/validation mechanism, then test with schema-invalid XML.

### 15.1. Practice choosing between approaches

Try both branches on **two separate runnable configurations**:

- **Branch A:** Boot-managed Servlet, tuning `spring.webservices.path` and supplying XSD/WSDL/endpoint beans.
- **Branch B:** Explicit `ServletRegistrationBean`, enabling WSDL location transformation and confirming Boot does not register a competing Servlet mapping.

In each branch, record the WSDL GET URL, SOAP POST URL, root QName, HTTP `Content-Type`, SOAP version, and actual response. The expected outcome is **the exact same SOAP contract working consistently**, differing only in how infrastructure is configured/registered.

## 16. Key takeaways

- **Spring Boot auto-configures conditionally.** Application beans can cause defaults to back off, yet conditions must be verified for your exact version; there is no rule that "application-declared beans always win."
- **The application still owns XSD/WSDL contracts and endpoints.** The Spring-WS starter does not automatically generate all operations, JAXB classes, or business Faults.
- **Pick one `MessageDispatcherServlet` registration strategy** for the target URLs: Boot-managed or explicit. Guard against duplicate servlet mappings.
- **Properties govern only components designed to read them**; for example, `spring.webservices.path` may have no effect on a manual registration.
- **`Wsdl11Definition` bean names, `@Qualifier`, and namespaces matter.** Do not use `@Primary` to misdiagnose URL/servlet errors.
- **`@EnableWs`, `@Endpoint`, `@PayloadRoot`, message factories, and interceptors** are parts of the SOAP processing chain with distinct responsibilities that must be configured consistently.
- **SOAP 1.1/1.2, XML validation, SOAP Faults, WS-Security, and TLS** do not align automatically from a single bean; verify WSDLs, wire messages, and actual policies.
- **Test over real HTTP(S)** to verify WSDL URLs, SOAP endpoint URLs, reverse proxies, certificates, errors, and compatibility with partner clients.
