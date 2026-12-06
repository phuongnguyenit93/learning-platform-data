# Enabling Configuration with @EnableWs

In a **Spring Web Services (Spring-WS)** project, merely having SOAP libraries on the classpath does not guarantee the server knows how to process a SOAP message. Spring needs the infrastructure to receive messages, locate endpoints, invoke annotated methods, and place the result back into the SOAP Body. The **`@EnableWs`** annotation is an important starting point to activate SOAP processing infrastructure via Java configuration.

This lesson belongs to the **Server Configuration** chapter in the **SPRING_WEB_SERVICES** module. The recurring context is **contract-first** SOAP development: XSD/WSDL is the contract, JAXB maps XML to Java, `@Endpoint` handles business logic, clients send SOAP over HTTP, and the system must control SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing.

The most important takeaway is not only knowing where to place `@EnableWs`, but also understanding **what it activates, what it does not activate on its own**, and how to wire the components together so a service can actually accept external requests.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the role of `@EnableWs` in annotation-based Spring Web Services configuration.
- Distinguish SOAP dispatch infrastructure from `MessageDispatcherServlet`, `@Endpoint`, JAXB configuration, XSD/WSDL, and security.
- Create a SOAP server configuration with `@EnableWs`, servlet mapping, XSD, and WSDL beans.
- Explain why `@PayloadRoot` routes by **payload element QName** rather than Java method name.
- Extend configuration using `WsConfigurer` to register an XSD validation interceptor and prepare for WS-Security.
- Recognize errors caused by a missing servlet, wrong namespace, wrong WSDL path, or XML not matching the schema.
- Build tests verifying endpoints, SOAP Faults, and the real path over HTTP/TLS.

## 2. Where `@EnableWs` sits in the Spring-WS architecture

A SOAP service involves multiple components and lifecycles:

```mermaid
flowchart TD
    C["SOAP client"] --> H["HTTP/TLS"]
    H --> S["MessageDispatcherServlet"]
    S --> D["MessageDispatcher"]
    D --> M["Endpoint mappings / adapters"]
    M --> E["@Endpoint / @PayloadRoot"]
    E --> B["Business service"]
    D --> I["EndpointInterceptor"]
    I --> V["XSD validation / WS-Security"]
    E --> R["SOAP response or Fault"]
    R --> S
    W["Published XSD / WSDL"] -. "defines QName, messages, and binding" .-> C
    W -. "implementation contract" .-> E
```

In this flow:

1. **`MessageDispatcherServlet`** receives HTTP requests mapped to the SOAP URL.
2. **`MessageDispatcher`** processes the SOAP message and coordinates finding the endpoint, running interceptors, invoking the endpoint adapter, and creating the response.
3. **Endpoint mapping** inspects the SOAP request and locates the matching method, typically via `@PayloadRoot`.
4. **Endpoint adapter / argument resolver / return value handler** converts the payload into Java parameters and writes the result into the response.
5. **`@Endpoint`** provides the logic coordinating calls to the business service.
6. **Interceptors** can validate payloads, log, verify WS-Security, or perform additional SOAP-related processing.
7. **XSD/WSDL** defines the message contract; it does not execute business logic on its own.

`@EnableWs` activates annotation-based SOAP processing infrastructure configuration in the Spring application context. However, **the annotation does not automatically replace all remaining components**. In particular, distinguish configuring Spring-WS from exposing an HTTP servlet accessible from external networks.

## 3. What does `@EnableWs` actually do?

The annotation used in Java configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;

@EnableWs
@Configuration
public class SoapConfiguration {
}
```

When Spring processes the configuration class, `@EnableWs` imports the Spring-WS configuration infrastructure needed for annotation-based endpoint declarations. In modern Spring-WS versions, this infrastructure provides default strategies for **message dispatch**, including endpoint mappings/adapters suited for `@Endpoint` and common payload annotations; it also supports extension points via `WsConfigurer`.

Put concisely:

**`@EnableWs` teaches Spring how to invoke declared SOAP endpoints**, while whether an external request actually reaches that system also depends on the servlet/transport and web configuration.

### What does `@EnableWs` NOT do automatically?

| Common misconception | What is actually needed additionally |
|---|---|
| "Adding `@EnableWs` automatically creates `/ws`." | Requires `MessageDispatcherServlet` or an appropriate servlet auto-configuration/mapping mechanism. |
| "Adding the annotation makes the WSDL appear." | Requires a WSDL definition bean or contract publishing mechanism. |
| "Having a WSDL means the endpoint works." | Requires `@Endpoint` discovered by Spring and mapped to the right QName. |
| "JAXB automatically works with any class." | Requires JAXB classes matching the XSD, runtime support, and marshalling/adapter configuration for the types used. |
| "Requests are validated against XSD by default." | Requires explicitly configuring validation if the contract demands it. |
| "SOAP Faults automatically include XSD-compliant business detail." | Requires appropriate exception/Fault mapping rules. |
| "SOAP Headers automatically get WS-Security auth." | Requires WS-Security libraries, interceptors, and crypto/policy configuration. |
| "The SOAP API is already HTTPS-protected." | Requires separate TLS, certificate, network, and HTTP security configuration. |
| "The service is ready for partners." | Requires publishing WSDL/XSD, testing with real clients, and verifying public URLs. |

Do not place `@EnableWs` on multiple classes just "to be sure it's enabled." In one Spring application context, a single explicit enabling configuration is normally sufficient; other configuration classes should focus on endpoints, schemas, security, and dependencies.

## 4. Relationship between Spring Boot and `@EnableWs`

When using Spring Boot, dependencies typically start with:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web-services</artifactId>
</dependency>
```

The starter supplies the necessary Spring-WS integration with versions managed by Spring Boot. Spring Boot can also auto-configure **`MessageDispatcherServlet`** and servlet mappings depending on the version and project configuration. Therefore, avoid registering a duplicate servlet if Boot already provides a suitable one.

A server configuration can follow either:

- **Option A:** rely on Boot's web services auto-configuration to provide the servlet and use `@EnableWs`/Spring-WS configuration compatible with the active version.
- **Option B:** explicitly declare `MessageDispatcherServlet`, WSDL beans, XSDs, and interceptors for explicit control over URLs, behavior, and publishing policy.

This lesson uses **Option B** as a complete example because it clearly shows each component's responsibility. If the project already has a Boot-provided servlet, pick one clear strategy and inspect the active servlet mappings at runtime.

### Distinguishing `@EnableWs` and `@EnableWebMvc`

- `@EnableWs` enables **Spring Web Services** configuration for SOAP endpoints.
- `@EnableWebMvc` enables **Spring MVC** configuration for HTTP/MVC controllers via its own mechanism.
- REST controllers using `@RestController` and SOAP endpoints using `@Endpoint` are not the same routing model.
- You do not need to add `@EnableWebMvc` to serve SOAP. In a Spring Boot application, manually enabling `@EnableWebMvc` can alter or disable expected MVC auto-configuration, so use it only intentionally.

SOAP and REST can coexist in one application if servlet/filter paths are cleanly designed—for example, `/ws/*` for SOAP and `/api/*` for REST.

## 5. Complete configuration example: `@EnableWs`, servlet, and WSDL

Suppose the contract is published under the name `orders`. The application serves SOAP at `/ws` and the WSDL is expected at `/ws/orders.wsdl`. The following example targets **Spring Boot with a servlet stack, Spring-WS, and compatible dependencies**.

```java
package org.example.soap.config;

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

@EnableWs
@Configuration
public class WebServiceConfiguration {

    private static final String ORDER_NS =
        "https://example.org/contracts/order/v1";

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(
            servlet,
            "/ws/*"
        );
    }

    @Bean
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
        definition.setLocationUri("/ws");
        definition.setTargetNamespace(ORDER_NS);
        definition.setSchema(ordersSchema);

        return definition;
    }
}
```

The code illustrates four independent responsibilities:

1. **`@EnableWs`** activates Spring-WS annotation endpoint processing configuration.
2. **`MessageDispatcherServlet`** receives requests matching the `/ws/*` servlet mapping.
3. **`XsdSchema`** loads the business XSD from the classpath.
4. **`DefaultWsdl11Definition`** uses the schema and naming conventions to build WSDL 1.1.

`orders-v1.xsd` must actually exist on the classpath, e.g., `src/main/resources/xsd/orders-v1.xsd`. The `/ws` and `/ws/orders.wsdl` paths depend on context path, servlet mapping, and the WSDL publishing rules of the running version; do not hard-code public URLs in partner documentation before verifying the actually generated WSDL output.

### Role of the bean name `orders`

Spring-WS typically publishes a WSDL definition bean named `orders` at the corresponding `orders.wsdl` URL under the `MessageDispatcherServlet` mapping. The bean name is **not** the SOAP payload QName and not the WSDL operation name.

For example:

```text
Bean name:              orders
Expected WSDL URL:      /ws/orders.wsdl
Expected SOAP endpoint: /ws
Input XML element:      GetOrderStatusRequest
WSDL operation:         GetOrderStatus
```

These four names belong to four different configuration layers. You may name them similarly for manageability, but they do not automatically substitute for one another.

### What does `setTransformWsdlLocations(true)` do?

Depending on configuration, the servlet can transform the `soap:address` in the published WSDL to reflect the URL the incoming request used. This helps when deploying across multiple hosts, yet **does not solve all reverse proxy issues**: if the gateway does not forward the right scheme/host/port or forwarded-header handling is misconfigured, the WSDL can still contain an internal address, HTTP instead of HTTPS, or the wrong port.

Always inspect the WSDL via the **URL partners actually access**, not just `localhost`.

## 6. Contract-first XSD and operation generation convention

A concise schema matching the example above:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/contracts/order/v1"
    elementFormDefault="qualified">

    <xs:element name="GetOrderStatusRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderStatusResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

With `DefaultWsdl11Definition` and matching default input/output suffix conventions, Spring-WS can infer the `GetOrderStatus` operation from the `GetOrderStatusRequest` / `GetOrderStatusResponse` element pair. When a contract uses other conventions, you may need to configure suffixes or use a static WSDL.

Chain of relationships to grasp:

```text
XSD global element GetOrderStatusRequest
    ↓
WSDL input message / part
    ↓
WSDL portType operation GetOrderStatus
    ↓
SOAP binding and service address
    ↓
SOAP Body containing GetOrderStatusRequest
    ↓
Spring-WS @PayloadRoot localPart="GetOrderStatusRequest"
```

The **operation name `GetOrderStatus`** is not the same as the root element name `GetOrderStatusRequest`. When mapping `@PayloadRoot`, you must use the **QName of the first element in the SOAP Body**, not the Java method name, WSDL bean name, or endpoint URI.

### When to use a static WSDL?

`DefaultWsdl11Definition` is useful for learning and generating simple contracts from schemas, but it is not the only solution for every WSDL. If partners have signed off on a specific WSDL with custom `wsdl:fault`, SOAPAction, bindings, or operation names, using **`SimpleWsdl11Definition`** to publish a static WSDL may be more appropriate.

```java
@Bean(name = "orders")
public org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition
        ordersWsdl() {

    return new org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition(
        new ClassPathResource("wsdl/orders.wsdl")
    );
}
```

This is an **alternative option**; do not simultaneously define another `orders` bean of `DefaultWsdl11Definition` in the same context. With a static WSDL, the application must ensure `xs:import`, `wsdl:import`, and every `schemaLocation` are published and accessible from the client side. Spring-WS does not automatically ensure those auxiliary files are published just because the WSDL bean exists.

## 7. From `@EnableWs` to `@Endpoint` and `@PayloadRoot`

Now declare a SOAP endpoint that actually processes the input:

```java
package org.example.soap.endpoint;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {

    private static final String NAMESPACE =
        "https://example.org/contracts/order/v1";

    private final OrderQueryService service;

    public OrderEndpoint(OrderQueryService service) {
        this.service = service;
    }

    @PayloadRoot(
        namespace = NAMESPACE,
        localPart = "GetOrderStatusRequest"
    )
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request) {

        GetOrderStatusResponse response =
            new GetOrderStatusResponse();

        response.setOrderId(request.getOrderId());
        response.setStatus(
            service.findStatus(request.getOrderId())
        );

        return response;
    }
}
```

The example assumes:

- `GetOrderStatusRequest` and `GetOrderStatusResponse` are JAXB types generated from the XSD or compatibly mapped.
- `OrderQueryService` is the application's business service returning the status as a string; in a real project, that bean must be defined and registered.
- The code imports Spring-WS annotations; JAXB/generated model imports are omitted.
- The runtime includes a JAXB implementation compatible with the Spring/Spring-WS version, and endpoint adapter configuration supports the parameter/return types used.
- If the generator produces `JAXBElement<T>` or classes without `@XmlRootElement`, the endpoint signature and wrapper must match the actual binding.

The essence of `@EnableWs` is that it allows Spring-WS infrastructure to use these annotations to locate and invoke endpoints. However, **`@EnableWs` does not generate JAXB Java classes or business services on its own**.

### Does component scanning discover `@Endpoint`?

`@Endpoint` is a Spring stereotype. In a Spring Boot application, `@SpringBootApplication` typically triggers component scanning from the application's package downward. If the endpoint class sits outside scanned packages, Spring will not create the bean and all corresponding mappings will not exist.

Example package layout that scans cleanly:

```text
org.example.soap
├── SoapApplication.java          (@SpringBootApplication)
├── config
│   └── WebServiceConfiguration.java  (@EnableWs)
├── endpoint
│   └── OrderEndpoint.java         (@Endpoint)
├── service
│   └── OrderQueryService.java
└── contract
    └── [generated JAXB classes]
```

If configurations sit outside the scan path, you can use `@Import` or intentional component scan configuration. Do not conclude "`@EnableWs` is broken" when the real issue is **the `@Endpoint` bean was never created**.

## 8. How do SOAP requests and responses pass through the server?

A SOAP 1.1 request can be sent by a client to `/ws`:

```http
POST /ws HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:order:GetOrderStatus"

[SOAP Envelope]
```

Illustrative SOAP Envelope:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderStatusRequest>
            <ord:orderId>ORD-1024</ord:orderId>
        </ord:GetOrderStatusRequest>
    </soap:Body>
</soap:Envelope>
```

When `MessageDispatcherServlet` receives the request and mapping infrastructure is active, `@PayloadRoot` looks for:

```text
Namespace URI: https://example.org/contracts/order/v1
Local part:    GetOrderStatusRequest

Expanded QName:
{https://example.org/contracts/order/v1}GetOrderStatusRequest
```

If the endpoint returns successfully, the response may look like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <ord:GetOrderStatusResponse>
            <ord:orderId>ORD-1024</ord:orderId>
            <ord:status>SHIPPED</ord:status>
        </ord:GetOrderStatusResponse>
    </soap:Body>
</soap:Envelope>
```

This is a conceptual document/literal request–response example. Actual output also depends on WSDL binding, JAXB serialization, SOAP version, and endpoint logic. Always validate the **SOAP Body payload** against the published XSD.

### Why is prefix less important than namespace?

For example:

```xml
<x:GetOrderStatusRequest
    xmlns:x="https://example.org/contracts/order/v1">
    <x:orderId>ORD-1024</x:orderId>
</x:GetOrderStatusRequest>
```

has the same QName as `ord:GetOrderStatusRequest` above. Endpoint mapping should not compare prefix strings like `ord` or `x`. Conversely, if the prefix remains `ord` while the URI changes to `https://example.org/contracts/order/v2`, the QName has changed and the `v1` mapping no longer matches.

## 9. Extending `@EnableWs` with `WsConfigurer`

Once SOAP infrastructure is enabled, an application often needs interceptors or handlers. Spring-WS provides `WsConfigurer` as an extension point for annotation-based configuration.

Example registering an **XSD payload validation interceptor** via `WsConfigurer`. The schema is injected into the configuration class, and the interceptor is created and registered when Spring-WS builds the interceptor list:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapValidationConfiguration implements WsConfigurer {

    private final XsdSchema ordersSchema;

    public SoapValidationConfiguration(XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();

        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);

        interceptors.add(interceptor);
    }
}
```

Register **an interceptor only once** on the SOAP flow to avoid duplicate checks or unpredictable error responses. This example uses the schema bean defined in `WebServiceConfiguration` in section 5.

### At which layer does validation happen?

`PayloadValidatingInterceptor` validates the **SOAP Body XML payload** against the configured XSD. It does not replace:

- XML parsing: malformed documents may be rejected before reaching the endpoint.
- SOAP protocol validation: Envelope version, headers, or SOAP structure have separate policies.
- Business rules: whether `orderId` exists or whether the caller is authorized to query it.
- Security: TLS, authentication, WS-Security signatures, and certificates.
- Schema versioning: a `/v2` request cannot automatically be accepted by a `/v1` endpoint.

Setting `setValidateResponse(true)` catches server-generated responses that violate the XSD, though it also adds overhead; evaluate latency impact and how failures convert into SOAP Faults. During contract-first development, validating both requests and responses is useful; production settings should follow agreed operational criteria.

### Interceptor ordering

When multiple interceptors exist, their order and invocation points affect validation, logging, security, and faults. A system using XML signatures must not arbitrarily modify the payload after signing. When adding WS-Security interceptors in `WsConfigurer`, explicitly determine the security policy and proper ordering for your framework version; do not merely append an interceptor to a list and assume the service is secured.

## 10. `@EnableWs` does not solve SOAP Faults automatically

A SOAP endpoint can encounter business errors: order not found, malformed caller ID, target service timeout, or insufficient permissions. Error messages may be **SOAP Faults**, but an appropriate exception-conversion strategy is needed.

SOAP 1.1 Fault example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order ID is invalid</faultstring>
            <detail>
                <ord:ValidationFault>
                    <ord:code>INVALID_ORDER_ID</ord:code>
                    <ord:message>Invalid order identifier</ord:message>
                </ord:ValidationFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

The `ord:ValidationFault` section inside `detail` is an example of a **custom error contract**, valid only if the actual XSD/WSDL declares it or defines a corresponding fault policy. The XSD in section 6 has not declared this element, so do not treat that Fault snippet as automatically generated by the sample schema.

To handle errors systematically, you can configure Spring-WS **exception resolvers**—for example, mapping exceptions to Fault code/reason; if a fixed business `detail` is desired, add detail-building logic and tests. Not every runtime exception automatically produces the exact `wsdl:fault` advertised.

Distinguish these cases:

| Situation | Error layer | Possible response |
|---|---|---|
| `orderId` does not exist | Business | Business response or SOAP Fault per contract. |
| Payload violates XSD | Validation | SOAP Fault or error per interceptor/configuration. |
| Undeclared namespace prefix | XML parser | Early failure, not necessarily reaching the endpoint. |
| Wrong SOAP Envelope version | SOAP protocol | Version mismatch/error per SOAP binding. |
| TLS certificate rejected | Transport/TLS | May fail before any SOAP Fault is formed. |
| Invalid WS-Security signature | SOAP security | Security error / WS-Security Fault per policy. |
| Database failure | Internal server | Appropriate Fault/HTTP error without leaking stack traces. |

In SOAP 1.2, the Envelope namespace and Fault structure (`Code`, `Reason`, `Detail`) differ from SOAP 1.1. `@EnableWs` does not automatically select the right SOAP version for every client; messages must match the configured binding/message factory.

## 11. SOAP version, message factory, and transport

Normally, the server uses a SOAP message factory compatible with the version required by partners. If you need to explicitly configure SOAP 1.1/1.2, you can use `SaajSoapMessageFactory` on a stack with a compatible Jakarta SOAP/SAAJ implementation.

Illustrative example of a **SOAP 1.1 message factory**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SoapMessageConfiguration {

    @Bean
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory =
            new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
```

This is an **optional configuration**, not mandatory in every Boot application: the starter may already provide a message factory via auto-configuration, and declaring your own bean must avoid conflicting with an existing bean. To switch to SOAP 1.2, do not merely change `SoapVersion.SOAP_12`—also ensure the WSDL binding, client Envelope, content type, and Faults align consistently with SOAP 1.2.

Key differences to remember:

| Factor | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP content type | `text/xml` | `application/soap+xml` |
| SOAP Fault | `faultcode`, `faultstring`, `detail` | `Code`, `Reason`, `Detail` |
| HTTP behavior | Per SOAP 1.1 HTTP binding | Per SOAP 1.2 HTTP binding |

SOAP 1.1's `SOAPAction` may be used by middleware, but `@PayloadRoot` still relies on payload QName. A request with the right `SOAPAction` and the wrong payload namespace will not necessarily reach the right endpoint.

## 12. XML security and WS-Security in server configuration

A SOAP server must distinguish **XML parser safety**, **HTTP/TLS security**, and **WS-Security** at the message level:

- **XML parser safety**: restrict DTDs, external entities, entity expansion, XML size/depth, and schema import paths to mitigate XXE/DoS.
- **TLS/HTTPS**: server certificate verification and encrypted transport; mutual TLS can be used to authenticate clients.
- **HTTP authentication/authorization**: e.g., a Spring Security filter chain protecting `/ws/*` and controlling who may access WSDL/XSD.
- **WS-Security**: processing SOAP Headers containing `UsernameToken`, `Timestamp`, XML Signature, XML Encryption, or other policies; typically requires the `spring-ws-security` module with compatible WSS4J/crypto configuration.

`@EnableWs` does not automatically enable any of the mechanisms above.

Example architectural requirement:

```text
Internet / partner
    |
    v
HTTPS / TLS / mTLS (gateway or server)
    |
    v
HTTP Security (if HTTP-level auth is needed)
    |
    v
MessageDispatcherServlet / SOAP message factory
    |
    v
WS-Security interceptor (signature, token, timestamp)
    |
    v
XSD validation and endpoint mapping
    |
    v
@Endpoint + business service
```

This is a **functional diagram**; actual ordering among SOAP processing, mapping, and interceptors depends on framework configuration. Do not assume a SOAP interceptor will run for requests blocked before an endpoint is resolved.

### Caution when generating Faults and logging

A SOAP Fault from XML validation may include path details or request snippets. Do not put stack traces, tokens, private keys, keystore passwords, or customer data into `faultstring`/`detail` or broad access logs.

When using WS-Security signatures, verify the signed content per policy before trusting the data. Modifying the payload after signing or failing to control canonicalization/headers can break signature verification between client and server.

### Distinguishing security from endpoint mapping

A request rejected with HTTP 401/403 may never have reached `MessageDispatcherServlet` or `@PayloadRoot`. Conversely, an HTTP-authenticated request can still fail to match an endpoint due to a wrong QName. Record these two error categories separately in observability and tests so you do not "fix" a namespace when the issue is a certificate.

## 13. Testing `@EnableWs` and the full processing path

### 13.1. Testing endpoints without a real HTTP server

Spring-WS provides `MockWebServiceClient` to send XML payloads to the application context's endpoint configuration and inspect responses. The example assumes server/endpoint config and XSD are loaded:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.validPayload;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

class OrderEndpointTest {

    @Autowired
    private ApplicationContext applicationContext;

    void acceptsValidRequest() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        StringSource request = new StringSource("""
            <ord:GetOrderStatusRequest
                xmlns:ord="https://example.org/contracts/order/v1">
                <ord:orderId>ORD-1024</ord:orderId>
            </ord:GetOrderStatusRequest>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(noFault())
              .andExpect(validPayload(
                  new ClassPathResource("xsd/orders-v1.xsd")
              ));
    }
}
```

This example shows the **core test method**, not a complete test class: it needs JUnit `@Test`, proper Spring test context setup (such as `@SpringBootTest`), the `OrderQueryService` bean / JAXB runtime, and business assertions. Beyond `noFault()`, assert the specific `GetOrderStatusResponse` QName and `status` so tests do not pass when the endpoint returns wrong data that still satisfies the XSD.

**Mock tests do not exercise real HTTP:** they test endpoint/dispatcher processing, but do not confirm servlet URLs, WSDL publication, reverse proxies, TLS, or external HTTP statuses are right.

### 13.2. Testing the real servlet, WSDL, and XSD

An integration test suite should verify:

1. The application starts without missing Spring-WS/JAXB/SAAJ/WSDL runtime dependencies.
2. HTTP GET to the published `orders.wsdl` URL receives a valid WSDL and loads imported XSDs if any.
3. The WSDL has the right `soap:address` from the client's perspective through the proxy/ingress.
4. SOAP POST to the right servlet mapping reaches `@Endpoint` and returns an XSD-valid SOAP response.
5. Requests with a wrong namespace or missing `orderId` are handled per policy without unintended business side effects.
6. Requests with the wrong SOAP version are rejected or behave per the binding.
7. Security policies block invalid tokens/certificates/signatures and allow valid requests.
8. SOAP Faults do not leak sensitive data and carry the right fault code/detail when the contract declares errors.

If a real SOAP client is available, use `WebServiceTemplate` or an independent tool consuming the **actually published WSDL/XSD** to check interoperability. Relying only on internal XML mocks can miss a 404 `schemaLocation` or an unreachable SOAP address.

### 13.3. Changing prefixes while keeping the QName

In tests, change the prefix `ord` to `x` while keeping the URI `https://example.org/contracts/order/v1`. Mapping and validation results must be equivalent if content is unchanged. Conversely, changing the URI to `/v2` while keeping the element name changes the QName; the `v1` endpoint should not process it as a contract-compliant request.

This is a simple test that catches applications parsing SOAP by string/prefix instead of standard XML namespaces.

## 14. Diagnosing when `@EnableWs` is present yet SOAP still fails

| Symptom | Possible cause | How to check |
|---|---|---|
| HTTP POST returns 404 | Wrong servlet mapping/context path, or service not running. | Check actual URL, `MessageDispatcherServlet`, `/ws/*` path, and reverse proxy. |
| GET `/ws/orders.wsdl` returns 404 | Missing WSDL bean with right name, mismatched servlet mapping, or different publication setup. | Check `@Bean(name="orders")`, path, and Boot auto-config conditions. |
| WSDL loads, yet SOAP POST finds no endpoint | Only contract is published, `@Endpoint` missing, or QName mismatch. | Check component scanning and `@PayloadRoot`. |
| `@Endpoint` exists, yet bean is missing | Package lies outside component scan scope. | Check `@SpringBootApplication` package, `@ComponentScan`/`@Import`. |
| Endpoint mapping finds no method | Actual namespace URI / local name differs. | Read the QName of the first element in SOAP Body; do not compare prefixes. |
| Adapter or marshal/unmarshal error | Parameter/return type unsupported by adapter/JAXB or missing runtime. | Check `@RequestPayload`, `@ResponsePayload`, JAXB annotations/`ObjectFactory`. |
| Valid XML rejected by validator | Different XSD version, wrong `xs:sequence` order, or schema import issue. | Compare SOAP payload with XSD, `elementFormDefault`, and namespace. |
| Fault differs from WSDL | Resolver does not build the expected Fault detail, or error happens before business layer. | Check declared `wsdl:fault`, exception mappings, and parser/security errors. |
| Returns 401/403 before reaching endpoint | HTTP filter, mTLS, or gateway blocked it. | Check Spring Security, TLS, client certificates, and gateway logs. |
| SOAP 1.1 client cannot talk to SOAP 1.2 server | Message factory/binding versions differ. | Check Envelope URI, content type, WSDL binding, and SOAP Faults. |
| Public WSDL contains internal host | Proxy forwarding not configured or location transform does not reflect external URL. | Open WSDL from public host; check forwarded headers, gateway, and `soap:address`. |
| Interceptor does not run | Not registered via `WsConfigurer`, or message bypasses expected endpoint chain. | Check bean/configuration, endpoint mapping, and interceptor ordering. |
| Boot auto-config and manual servlet both enabled causing collision | Multiple servlets or overlapping mappings from configuration. | Pick one servlet registration strategy and inspect registered mappings. |

### Practical debugging sequence

If partners report "SOAP is not working" while the WSDL opens fine, inspect in order:

1. **Network/HTTP:** does the request reach the right host, port, context path, and servlet mapping?
2. **SOAP parser/message factory:** do the Envelope version and content type match?
3. **Endpoint discovery:** was the `@Endpoint` bean created?
4. **QName mapping:** do the payload's namespace URI / local part match `@PayloadRoot`?
5. **Adapter/JAXB:** are the endpoint method's parameter/return types supported?
6. **Interceptors:** do XSD validation, SOAP headers, or WS-Security reject the request?
7. **Business logic:** does the service throw an exception, time out, or commit data?
8. **Response/Fault:** do output QName, schema, SOAP version, and detail match the contract?

This is faster than adding/removing `@EnableWs` repeatedly without knowing which layer the request reached.

## 15. Practice lab: completing a contract-first SOAP server

**Problem:** build an order-status lookup service using the XSD contract in section 6. Clients call SOAP 1.1 and receive status `SHIPPED` when `orderId=ORD-1024`. The system must publish the WSDL, validate payloads, return appropriate Faults for invalid requests, and log safely.

### Requirements

1. Create a Spring Boot application with a compatible Spring Web Services dependency.
2. Declare `@EnableWs` on a `@Configuration` class and choose a single clear `MessageDispatcherServlet` setup.
3. Place the sample XSD on the classpath and create an `XsdSchema` bean.
4. Use `DefaultWsdl11Definition` or a static WSDL to publish the `orders` contract.
5. Create an `@Endpoint` handling `GetOrderStatusRequest` and returning `GetOrderStatusResponse`.
6. Use `WsConfigurer` to register `PayloadValidatingInterceptor`.
7. Send a SOAP request with the right namespace and verify the response has the right QName.
8. Send requests with a wrong namespace, missing `orderId`, and wrong SOAP version; record errors at each corresponding layer.
9. Check the WSDL/XSD via the public URL and verify `soap:address` contains no internal hostname.
10. Write tests preventing SOAP Faults/logs from leaking sensitive data; add TLS/WS-Security if partner contracts require it.

### Suggested test matrix

| ID | Input / state | Expected result |
|---|---|---|
| P01 | GET `orders.wsdl` URL | WSDL downloads, defines `GetOrderStatus`, and has right `soap:address`. |
| P02 | `GetOrderStatusRequest`, `orderId=ORD-1024` | SOAP output `GetOrderStatusResponse`, `status=SHIPPED`. |
| P03 | Change prefix `ord` to `x` while keeping URI | Endpoint still matches the right QName. |
| N01 | Change URI `/v1` to `/v2` | Does not route as a `v1` request; fails per policy. |
| N02 | Omit `orderId` | XSD validation rejects if the interceptor is configured. |
| N03 | Send SOAP 1.2 Envelope to a SOAP 1.1-only binding | Not processed as a valid SOAP 1.1 request. |
| N04 | Send with invalid HTTP credentials/certificate | Rejected at the security layer without entering business logic. |
| N05 | Service reports order not found | Response/Fault per the designed business contract. |
| N06 | WSDL loads but imported XSD does not exist | Publication test fails; path/resource must be fixed. |
| N07 | Endpoint bean lies outside component scan | No mapping found; confirm cause in configuration. |

### Self-check questions

1. Why does adding `@EnableWs` without a servlet mapping still prevent clients from calling SOAP?
2. Why does the `ordersWsdl` bean publish a WSDL without automatically creating a business endpoint?
3. Does `@PayloadRoot` compare Java method names, `SOAPAction`, or payload QName?
4. Does `@EnableWs` automatically enable schema validation and WS-Security?
5. When `@Endpoint` is not scanned, does adding `@EnableWs` a second time solve the problem?
6. Why might `/ws/orders.wsdl` be accessible while `/ws` returns an error?
7. If the SOAP response marshals without the `status` element, which test catches it?
8. When a client receives HTTP 401, which layer should be checked first?

**Answer hints:** (1) Servlet/transport is the HTTP entry point independent of dispatcher configuration; (2) WSDL only describes the contract; (3) SOAP Body payload QName; (4) no; (5) no, fix component scanning; (6) WSDL publication and POST handling are two separate responsibilities; (7) XSD response validation and endpoint integration tests; (8) HTTP filters/TLS/authentication before the SOAP endpoint.

## 16. Summary

`@EnableWs` is the annotation that **activates annotation-based Spring Web Services infrastructure** so `@Endpoint`, `@PayloadRoot`, and endpoint adapter mechanisms can participate in SOAP message processing. It is **not** a command that creates HTTP endpoints, generates WSDL/XSD, enables JAXB for every model, enforces XSD validation, or configures WS-Security on its own.

To build a reliable **contract-first** SOAP server, combine `@EnableWs` with `MessageDispatcherServlet`, schema/WSDL definitions, QName-accurate JAXB classes, business endpoints, `WsConfigurer`/interceptors, SOAP Fault policies, TLS/certificates, and real HTTP testing. This separation of responsibilities makes services easier to diagnose, avoids duplicate configuration, preserves contracts, and ensures stable integration across enterprise systems.
