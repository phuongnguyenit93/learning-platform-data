# Registering MessageDispatcherServlet and Defining the SOAP Receiving URL

In Spring Web Services (Spring-WS), a SOAP endpoint can receive messages from other systems only when the application has a component that receives HTTP requests, creates a SOAP message, and dispatches the message to the appropriate endpoint. The component responsible for that role in the servlet model is **`MessageDispatcherServlet`**.

This lesson belongs to the **Server Configuration** chapter, focusing on registering `MessageDispatcherServlet`, designing the SOAP receiving URL, distinguishing between the service invocation URL and the WSDL download URL, and tracing the request path from HTTP to `@Endpoint`. This is the foundation for implementing **contract-first** SOAP services with XSD/WSDL, JAXB classes, SOAP clients, interceptors, SOAP Fault handling, and enterprise integration security requirements.

## 1. Why is having `@Endpoint` still not enough?

Suppose you have written a class:

```java
@Endpoint
public class OrdersEndpoint {
    // SOAP payload handler methods will be declared here.
}
```

The `@Endpoint` annotation marks a bean that processes SOAP messages on the server side. However, it **does not open an HTTP port on its own** or create a public URL. You need an HTTP/Servlet server, a Spring-WS servlet registration, and URL mappings so that matching requests are routed to the Spring-WS dispatcher system.

In an application using the Servlet API, the conceptual flow is as follows:

```mermaid
flowchart TD
    A["SOAP client"] -->|"HTTP POST /ws"| B["Web server / Servlet container"]
    B -->|"Servlet URL mapping /ws/*"| C["MessageDispatcherServlet"]
    C --> D["SOAP message factory / MessageDispatcher"]
    D --> E["EndpointMapping: QName of SOAP Body"]
    E --> F["@Endpoint + @PayloadRoot"]
    F --> G["Application service"]
    G --> H["Response or SOAP Fault"]
    H --> C
    C -->|"HTTP response"| A
```

Roles to distinguish:

| Component | Responsibility |
| --- | --- |
| Servlet container (Tomcat/Jetty/...) | Accepts HTTP connections, applies context path, filters, and servlet mappings |
| `MessageDispatcherServlet` | Bridge from HTTP Servlet to the Spring-WS message processing system; can serve configured WSDL/XSD documents |
| `MessageDispatcher` | Dispatches SOAP messages to endpoint mappings, adapters, and related processing mechanisms |
| `EndpointMapping` | Selects an endpoint from message information, typically the QName of the root element in the SOAP Body |
| `@Endpoint` / `@PayloadRoot` | Marks and maps SOAP payload handler methods |
| JAXB/OXM | Maps XML ↔ Java when configured appropriately |
| Interceptor / exception resolver | Performs schema validation, security, error handling, or cross-cutting concerns |

**Key point:** servlet mapping determines *which HTTP requests enter Spring-WS*; endpoint mapping determines *which operation/handler processes the SOAP Body*. These two mechanisms operate at two different layers and cannot substitute for each other.

## 2. Three types of URLs to name correctly

In a Spring-WS service, three addresses are commonly seen:

| Address type | Example | Method / meaning |
| --- | --- | --- |
| **SOAP endpoint URL** | `https://api.example.com/ws` | Client sends an HTTP `POST` carrying a SOAP Envelope |
| **WSDL document URL** | `https://api.example.com/ws/orders.wsdl` | Client or integration tool uses HTTP `GET` to download the WSDL contract |
| **XSD document URL** (if published separately) | `https://api.example.com/ws/xsd/orders.xsd` | Tools download schemas referenced by the WSDL/XSD |

The addresses in the table are illustrative examples only. Exact paths must be verified from the actual application's **servlet registration**, **context path**, **WSDL configuration**, and **resource publishing setup**.

For SOAP, the `/ws` URL **does not necessarily carry the business operation name `GetOrder`**. When using `@PayloadRoot`, different operations can all be POSTed to `/ws`; Spring-WS reads the payload's QName to select the handler.

Conversely, `/ws/orders.wsdl` is an address for **retrieving the contract document**. Do not use the WSDL download URL as the destination for SOAP POSTs just because it contains the name `orders`; `/ws/orders.wsdl` is typically used for WSDL `GET` requests.

### Relationship between hostname, context path, and servlet mapping

A URL can be formed from:

```text
scheme://host:port + context-path + servlet-path / path-info
```

For example:

- Host: `http://localhost:8080`.
- Context path: `/integration`.
- Servlet mapping: `/ws/*`.
- Configured SOAP endpoint: `/ws` inside the application.

In that case, the SOAP client calls `http://localhost:8080/integration/ws`. If the application publishes a WSDL bean named `orders`, the WSDL URL is typically `http://localhost:8080/integration/ws/orders.wsdl`.

**Do not append the context path twice.** Spring Boot's `server.servlet.context-path` is an application-level prefix; the `/ws/*` mapping is the part **inside the context path**.

## 3. Registering `MessageDispatcherServlet` in Spring Boot

A clear option when you want explicit control over paths is to register a `ServletRegistrationBean<MessageDispatcherServlet>` bean yourself. Assuming the project uses compatible versions of Spring Boot, Spring Web, and Spring-WS, the Java configuration can be written as:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class WebServiceServerConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
    messageDispatcherServlet(ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

Explanation of each key line:

1. **`@Configuration`** brings the bean registration into the Spring application context.
2. **`@EnableWs`** enables the annotation configuration components required to process Spring-WS endpoints.
3. **`MessageDispatcherServlet`** is the servlet that receives SOAP requests over HTTP.
4. **`setApplicationContext(applicationContext)`** provides the application context so the servlet can find Spring-WS components such as endpoints, endpoint mappings, and WSDL definitions.
5. **`ServletRegistrationBean<>(servlet, "/ws/*")`** registers the servlet with the URL pattern `/ws/*`.
6. **`setTransformWsdlLocations(true)`** instructs the servlet to adjust the SOAP service location in the returned WSDL according to the incoming request when appropriate. Publishing the correct URL behind a reverse proxy still requires inspecting and configuring the proxy.

With the `/ws/*` servlet mapping, requests to `/ws` or subpaths such as `/ws/orders.wsdl` can be routed to the servlet; internal handling depends on the HTTP method and the configured resources/contracts.

**Note on Spring Boot auto-configuration:** when using the Spring Web Services starter, Boot may already configure a `MessageDispatcherServlet` and a path property such as `spring.webservices.path` (depending on the version). If you choose the manual configuration above, you must check the active beans and servlet registrations to avoid duplicate registrations or misunderstanding the default path. Never guess the default URL solely from the starter name.

### Example configuration adding a context path

```properties
server.port=8080
server.servlet.context-path=/integration
```

When using these two properties together with the `/ws/*` servlet mapping, the example SOAP receiving URL is:

```text
http://localhost:8080/integration/ws
```

If the application runs behind an API gateway with a different public path, the URL partners use will depend on the gateway configuration and forwarded headers, not just these two property lines.

## 4. Publishing a WSDL and linking it to the SOAP endpoint

In contract-first design, the system should create the XSD first to define the request/response structure. The WSDL then describes operations, messages, bindings, and the service address.

Suppose there is a file `src/main/resources/xsd/orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.com/schema/orders/v1"
           targetNamespace="https://example.com/schema/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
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
```

You can use `DefaultWsdl11Definition` to generate a WSDL 1.1 from the schema. The following configuration can be placed **inside the same `WebServiceServerConfig` class from section 3** or in another scanned `@Configuration` class:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Bean
public XsdSchema ordersSchema() {
    return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
}

@Bean(name = "orders")
public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
    DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
    wsdl.setPortTypeName("OrdersPort");
    wsdl.setTargetNamespace("https://example.com/ws/orders/v1");
    wsdl.setLocationUri("/ws");
    wsdl.setSchema(ordersSchema);
    return wsdl;
}
```

The two methods above are **bean methods that must be placed inside a `@Configuration` class**, not two standalone methods outside a class. `@Bean(name = "orders")` is an important detail: with the `/ws/*` servlet mapping and corresponding default handling, Spring-WS typically serves the WSDL at **`/ws/orders.wsdl`**.

`DefaultWsdl11Definition` typically infers operations from XSD elements with `Request`/`Response` suffixes; for example, `GetOrderRequest` and `GetOrderResponse` can form the `GetOrder` operation. This is a **convention of the WSDL generator**, not a mandatory rule of the SOAP protocol.

`setLocationUri("/ws")` specifies the endpoint location in the generated WSDL. When using a context path and reverse proxy, always **GET the actual WSDL** to confirm that the `soap:address location="..."` value seen by the client matches the public address.

### Why is the WSDL URL different from the SOAP endpoint URL?

In WSDL 1.1, the `service/port` section may contain:

```xml
<wsdl:service name="OrdersService"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
    <wsdl:port name="OrdersPort" binding="tns:OrdersBinding">
        <soap:address location="https://api.example.com/ws"/>
    </wsdl:port>
</wsdl:service>
```

The XML snippet above only illustrates the `soap:address` field; a complete WSDL must declare the `tns` prefix and the corresponding `tns:OrdersBinding` binding. The **WSDL document URL** is the address to retrieve the contract, whereas **`soap:address`** describes where to invoke SOAP operations. They may reside on the same host, yet serve two different kinds of interactions.

If the system uses a static WSDL, `SimpleWsdl11Definition` can be used instead of a dynamically generated WSDL. In that case, you must actively keep the WSDL content, `soap:address`, and XSD imports consistent with the registered paths.

## 5. Routing operations by QName, not by path name

Spring-WS typically uses `@PayloadRoot` to map handler methods by the **QName** (*qualified name*) of the root element inside the SOAP Body:

```text
QName = {namespace URI}localPart
```

With the XSD in section 4, the request must carry the QName:

```text
{https://example.com/schema/orders/v1}GetOrderRequest
```

An illustrative endpoint using `GetOrderRequest` and `GetOrderResponse` classes generated from the XSD by JAXB/XJC:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS =
            "https://example.com/schema/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        GetOrderResponse response = new GetOrderResponse();
        // Minimal example: a business service should perform a real lookup.
        response.setStatus("PAID");
        return response;
    }
}
```

The code assumes the generated JAXB classes have the required getters/setters and annotations, along with an endpoint adapter that supports payload conversion according to the Spring-WS configuration. Depending on the XSD style and JAXB binding, global elements may require `JAXBElement`/`ObjectFactory` instead of marshalling the object directly; you must inspect the actually generated code.

If you write a client that POSTs to the **same `/ws` URL** with a `CancelOrderRequest` payload, Spring-WS can dispatch it to a **different handler** if the endpoint mapping has a `@PayloadRoot` matching that QName. **There is no automatic rule** that POST `/ws/GetOrder` selects `GetOrder` or POST `/ws/CancelOrder` selects `CancelOrder`.

### QName differs from Java package and HTTP SOAPAction

- The Java package generated by JAXB does not necessarily match the XML namespace.
- The SOAP payload QName is based on **namespace URI + localPart**, not on a specific prefix such as `ord`.
- The SOAP 1.1 HTTP header `SOAPAction` is binding-level metadata; when using `@PayloadRoot`, it is **not the default factor for selecting a handler**. Spring-WS can also use other mapping styles, such as `@SoapAction`, if the application configures them as needed.
- WS-Addressing `Action` in the SOAP Header is a different concept from HTTP `SOAPAction`.

Therefore, an "endpoint not found" error usually requires checking the actual received QName, `@PayloadRoot`, component scanning, and `@EnableWs` before changing the HTTP URL.

## 6. Sending a SOAP 1.1 request to the registered URL

With a local setup running at `localhost:8080` and **no context path** (or after removing the `/integration` example from section 3), suppose the file `request.xml` is:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/schema/orders/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Send an HTTP `POST` (example for systems with `curl`):

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: ""' \
  --data-binary @request.xml
```

In PowerShell, use `curl.exe` when you want to be sure you are invoking the curl binary. `Content-Type: text/xml` and the Envelope namespace above correspond to **SOAP 1.1**. The `SOAPAction` header should follow the WSDL binding value and the receiver's policy; the example leaves it empty because the sample endpoint routes by payload root. For SOAP 1.2, the media type and Envelope namespace differ, and the message factory/server must be configured compatibly.

Expected payload-level response (illustrative only):

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/schema/orders/v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:status>PAID</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

Prefixes like `soap` or `ord` may be changed to other prefixes by the serializer. When testing, compare **namespace URI and local name**, not character-for-character verbatim XML strings.

If you are using `server.servlet.context-path=/integration`, change the POST URL to `http://localhost:8080/integration/ws`; the path to the servlet does not automatically drop the context path.

## 7. Checking the WSDL with HTTP GET

Since a WSDL bean named `orders` was declared, test:

```bash
curl -i "http://localhost:8080/ws/orders.wsdl"
```

When using the context path from section 3:

```bash
curl -i "http://localhost:8080/integration/ws/orders.wsdl"
```

Do not look only at the HTTP status. Check that the body actually contains the appropriate WSDL element (typically `wsdl:definitions` for WSDL 1.1), namespace, `GetOrder` operation, SOAP binding, and `soap:address`.

If the WSDL contains `xs:import`/`xs:include`, you must download and verify **all dependent XSDs**, including nested ones. An XSD placed at `src/main/resources/xsd/orders.xsd` **does not automatically become an HTTP URL** `/ws/xsd/orders.xsd`; if the WSDL advertises that path, the application needs an appropriate resource mapping or schema publishing configuration.

A service may **POST SOAP successfully** yet fail to load its WSDL because a `WsdlDefinition` bean is missing; or the WSDL may load, yet have a wrong `soap:address` causing clients generated from the WSDL to call the wrong host. Therefore, you must test **GET WSDL** and **POST SOAP** independently.

## 8. How does servlet mapping `/ws/*` differ from `/ws` and `/*`?

The Servlet API supports different kinds of URL patterns. Choosing a pattern affects which requests the Spring-WS servlet receives.

| Pattern | Practical meaning | When to consider |
| --- | --- | --- |
| `/ws/*` | Prefix mapping: the servlet receives `/ws` and paths under `/ws/` per Servlet rules | Common choice when publishing SOAP and WSDL under one branch |
| `/soap/*` | Similar, except the public prefix is `/soap` | When you want an explicit URL for integration systems |
| `/ws` | Exact mapping for the `/ws` path | Use if you only want to match that exact path; subpaths like `/ws/orders.wsdl` need another mapping |
| `/*` | Very broad mapping that can capture unrelated URLs | Suitable only if the application handles only that request set and mappings are controlled |

If there are also REST controllers, static resources, or other servlets, a dedicated prefix `/ws/*` helps avoid capturing unrelated URLs. In particular, do not switch to `/*` to "fix" a 404 before determining whether the request is being blocked at the context path, servlet registration, or gateway.

Note the difference between the **URL pattern at the servlet container** and `setLocationUri` in the WSDL:

- `"/ws/*"`: rule for selecting the **servlet** for an HTTP request.
- `"/ws"`: intended **service** address described in the WSDL.

The values in the two places may be related, but they are not the same type of configuration. `setLocationUri("/ws")` does not register a servlet on its own, and `/ws/*` does not generate a WSDL on its own.

## 9. When deploying as a WAR with an external servlet container

If you do not use Spring Boot's manual servlet registration, a traditional WAR application can declare it directly in `WEB-INF/web.xml`. Example for a container compatible with the corresponding Servlet configuration:

```xml
<web-app xmlns="http://xmlns.jcp.org/xml/ns/javaee"
         version="3.1">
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

The `web.xml` example above reflects the **traditional WAR deployment style**, where the servlet reads Spring configuration from `/WEB-INF/spring-ws-servlet.xml`. In projects based on modern Jakarta Servlet and Spring Framework, the descriptor namespace/version must be chosen to match the actual container; avoid copying an old Servlet version without checking.

If the WAR is deployed with context path `/orders-service`, the endpoint may appear at `/orders-service/ws`. The WAR filename or deployment configuration can affect the context path in an external container.

**Choose one servlet registration mechanism suited to your architecture.** Do not both register the same servlet/mapping via `web.xml` and create a duplicate registration bean without controlling the outcome.

## 10. Reverse proxy, HTTPS, and externally published URLs

When running behind Nginx, an API gateway, a load balancer, or Kubernetes ingress, clients typically see a different URL than the internal application.

For example:

| Component | Illustrative URL |
| --- | --- |
| Internal application | `http://orders-service:8080/ws` |
| External path | `https://partner.example.com/orders/ws` |
| Expected public WSDL | `https://partner.example.com/orders/ws/orders.wsdl` |

If the proxy strips the `/orders` prefix before forwarding the request, the internal servlet can still map `/ws/*`. However, the client must call the **public path**, and the WSDL must describe a `soap:address` matching that address.

`setTransformWsdlLocations(true)` helps adjust the WSDL address according to the request when appropriate, but the result depends on the **scheme, host, port, and path** the application receives behind the proxy. If forwarded headers are not handled properly, the WSDL may contain `http://orders-service:8080/ws`, an address partners cannot reach.

In Spring Boot, the mechanism for accepting forwarded headers can be configured according to version and environment, for example via the property:

```properties
server.forward-headers-strategy=framework
```

This is an **illustrative configuration option**, not a mandatory value for every infrastructure. Trust forwarded headers only from a trusted proxy/gateway; configure the proxy to prevent clients from spoofing `X-Forwarded-Host` or `X-Forwarded-Proto`. Some systems handle `Forwarded`/`X-Forwarded-*` at the container level or use custom WSDL rewriting.

### Checklist behind a proxy

1. GET the WSDL via the **public hostname** and confirm the `https` scheme, host, port, and prefix are correct.
2. Inspect `soap:address` in the WSDL body rather than looking only at the URL in Java configuration.
3. Fetch every XSD imported/included by the WSDL from the partner's own network; avoid `localhost` URLs, internal service names, and paths that exist only on the classpath.
4. POST SOAP to the public URL and verify TLS, authentication, Content-Type, SOAP version, and response/Fault.
5. Check when running multiple instances: all instances publish the **same WSDL/XSD version** and the same endpoint address.

## 11. How should URLs be designed when an application has multiple SOAP services?

An application can serve multiple operations and multiple WSDL contracts. For example:

```text
GET  /ws/orders.wsdl
GET  /ws/customers.wsdl
POST /ws
```

The two WSDL beans `orders` and `customers` can both be served by one `MessageDispatcherServlet`; their corresponding SOAP payloads can both go through `/ws` and be routed by the dispatcher using QName.

If external requirements demand separate URLs `/orders` and `/customers`, you need to intentionally design the servlet mapping, context, and endpoint mapping. Do not assume Spring-WS will map each `@Endpoint` to an HTTP route matching its class name like Spring MVC `@RestController`.

| Design decision | Question to answer |
| --- | --- |
| Use one shared SOAP URL | Can clients route based on QName/SOAPAction and the corresponding WSDL? |
| Split services across multiple URLs | Are there different authorization, rate-limiting, gateway routing, or URL versioning requirements? |
| Publish multiple WSDLs | Are `WsdlDefinition` bean names clear and non-colliding? |
| Keep static WSDLs | Do `soap:address` and imports match the current deployment? |
| Upgrade version `v1`/`v2` | Do payload namespaces, schemas, clients, and URLs have a consistent compatibility policy? |

Splitting URLs by business domain can be helpful, but it does not replace managing **QName, namespace, and WSDL/XSD versions**. A request sent to the right URL with the wrong QName can still be rejected.

## 12. SOAP requests through the servlet: where are validation and WS-Security?

`MessageDispatcherServlet` provides the entry point to the Spring-WS message pipeline; it **does not automatically make every SOAP request valid or trustworthy**.

| Need | Typically involved component / configuration |
| --- | --- |
| Validate XML against XSD | `PayloadValidatingInterceptor` or JAXB/OXM validation |
| Map XML ↔ Java | JAXB/XJC-generated classes, `Jaxb2Marshaller`, endpoint adapter |
| SOAP Fault on business/validation errors | Exception resolver and service fault conventions |
| Verify XML signatures, timestamps, tokens | WS-Security interceptor, policies, and appropriate keystore/truststore |
| Transport protection | HTTPS/TLS at server, gateway, or proxy, certificate configuration |
| Monitoring and diagnostics | Correlation ID, redacted logging, HTTP/SOAP metrics |

Spring-WS provides a mechanism to register interceptors that run checks at the message boundary, such as `WsConfigurer#addInterceptors`. These must be configured explicitly as needed: having `@EnableWs` and a working servlet **does not enable by default** schema validation, WS-Security, replay protection, or client certificate verification.

A validly signed SOAP Envelope can still violate the schema; a schema-valid payload can still be unauthorized to perform the business operation. Especially when using XML Signature, ensure the data verified by the signature is the exact data processed by the endpoint; do not arbitrarily read/rewrite the SOAP Body after the security step.

If the servlet only accepts SOAP 1.1, a client sending SOAP 1.2 with `application/soap+xml` may encounter a protocol error. Supporting a SOAP version depends on `WebServiceMessageFactory` and its version configuration, not solely on the URL pattern.

## 13. Layered fault diagnosis

When a client reports "cannot call SOAP", determine **which layer the request reached**:

| Symptom | Layer to inspect | Common causes |
| --- | --- | --- |
| `Connection refused` or timeout | Network, port, TLS, gateway | Application not running, wrong port, firewall, or proxy |
| `404` when POSTing `/ws` | Context path, servlet registration, proxy | Missing prefix, wrong mapping, missing registration |
| `404` when GETting `/ws/orders.wsdl` | WSDL publication / servlet mapping | `orders` bean not created, servlet does not receive this URL |
| `405 Method Not Allowed` | HTTP method and servlet | Using GET to invoke SOAP instead of POST, or URL handled by another component |
| `401/403` | Filter, gateway, authentication/authorization | Missing credentials or insufficient permissions |
| `415 Unsupported Media Type` or protocol error | Content-Type / SOAP version | Inconsistent SOAP 1.1/1.2 Envelope |
| SOAP Fault "no endpoint mapping" | Payload QName, component scanning | Namespace/localPart does not match `@PayloadRoot`, or endpoint bean not discovered |
| Error "no adapter for endpoint" | Adapter and method signature | Payload binding / JAXB converter mismatch |
| Schema validation SOAP Fault | XSD, interceptor | Missing field, wrong order, wrong type, wrong namespace |
| WSDL contains `localhost` or internal HTTP | Proxy / forwarded headers, WSDL transform | Client receives an unreachable endpoint URL |
| SOAP client generation fails | WSDL/XSD publication | Wrong XSD import path or invalid document |
| Certificate or WS-Security error | TLS / security interceptor | Incorrect trust chain, signature, timestamp, or token |

A `404` is evidence of a routing failure at some layer, but **not enough to conclude the Java endpoint is missing**. Verify the URL, HTTP method, context path, and servlet registration first. Conversely, if the request reaches Spring-WS and produces a "No endpoint mapping found" error, then inspect the QName and `@PayloadRoot`.

### Short diagnostic procedure

1. Confirm the application is listening on the right host/port by checking the deployment environment.
2. GET the WSDL from the URL the client uses; inspect the response body and `soap:address`.
3. POST a valid SOAP Envelope to the endpoint URL in the WSDL.
4. If it does not reach the servlet, inspect the context path, servlet mapping, filters, and gateway.
5. If it reaches the servlet but no endpoint is found, inspect the Body QName and annotations.
6. If the endpoint is found but marshalling fails, inspect JAXB/XSD and how the root element is created.
7. If there is a SOAP Fault, read the fault code/detail appropriate to the SOAP version and check logs with sensitive data redacted.
8. After each fix, re-verify **both GET WSDL and POST SOAP** from an environment close to the partner's.

## 14. Automated testing for servlet configuration and URLs

For a contract-first module, there should be two layers of tests:

**Mock Spring-WS endpoint testing:** `MockWebServiceClient` allows testing endpoints, payloads, interceptors, and responses without starting an HTTP server. This is a good way to verify `@PayloadRoot` and SOAP logic.

**HTTP integration testing:** start the application with an embedded servlet container or staging environment, then execute GET WSDL and POST SOAP over real URLs. This test is necessary to catch incorrect `/ws/*` mappings, context paths, gateway prefixes, security filters, or `soap:address` values—things mock endpoint tests do not fully cover.

| Case | Condition | Expected result |
| --- | --- | --- |
| T01 | Boot app runs with `/ws/*` servlet mapping, no context path | POST `/ws` enters Spring-WS |
| T02 | Set `server.servlet.context-path=/integration` | POST `/integration/ws` enters Spring-WS |
| T03 | POST `/ws` when context path is `/integration` | Does not reach the expected endpoint URL |
| T04 | GET `/ws/orders.wsdl` | Downloads a valid WSDL if the `orders` bean is published |
| T05 | WSDL has XSD imports | All dependent XSDs resolve |
| T06 | POST SOAP 1.1 with `GetOrderRequest` and right namespace | Selects `OrdersEndpoint#getOrder` |
| T07 | Change root QName to another namespace | Does not route to the old handler |
| T08 | Send SOAP `GetOrderRequest` with invalid `orderId` type when XSD validation is enabled | Rejected by contract; business logic does not succeed |
| T09 | Send HTTP GET to SOAP URL `/ws` | Not processed as a successful SOAP POST |
| T10 | Send SOAP 1.2 to a server supporting only SOAP 1.1 | Receives appropriate SOAP version/protocol error |
| T11 | Server behind reverse proxy and TLS termination | WSDL publishes `soap:address` with the right public HTTPS URL |
| T12 | An XSD import is omitted from deployment | Contract verification fails early |
| T13 | Add another operation using its own QName, same `/ws` | Routes to the right endpoint by payload |
| T14 | Missing `@EnableWs` or endpoint bean not scanned in manual config | Test detects missing matching mapping/adapter |
| T15 | WS-Security required and token/signature is invalid | Request rejected before business logic per policy |

Do not assert only HTTP `200`. With SOAP, inspect the **Envelope/Body namespace, response element, SOAP Fault on error, and WSDL validity**. An HTTP response can contain a SOAP Fault even when the transport layer returns a status that an HTTP tool treats as success or failure.

## 15. Exercise: finding the right URL after changing deployment

Given a Spring Boot application with:

```properties
server.port=9090
server.servlet.context-path=/erp
```

The servlet is registered with `"/soap/*"`, the WSDL bean is named `inventory`, and `setLocationUri("/soap")` is set. The endpoint has:

```java
@PayloadRoot(
    namespace = "https://example.com/schema/inventory/v1",
    localPart = "CheckStockRequest"
)
```

**Question:** in a local environment (without a proxy), which URL is used to download the WSDL, which URL is used to POST SOAP, and which field determines the handler?

**Solution:**

- WSDL GET typically takes the form `http://localhost:9090/erp/soap/inventory.wsdl`.
- SOAP POST goes to `http://localhost:9090/erp/soap`.
- The handler is selected by the QName `{https://example.com/schema/inventory/v1}CheckStockRequest`, not the string `inventory` or the `/soap` suffix.
- If the client sends `<CheckStockRequest>` **without a namespace**, the QName does not match and this handler is not selected by `@PayloadRoot`.
- If later deployed behind `https://gateway.example.com/api/erp/soap`, you must verify the proxy rewrite rules and the published WSDL content; you cannot use the local path as the partner address.

## 16. Checklist before handing over a SOAP endpoint

1. **Know exactly what registers `MessageDispatcherServlet`**: manual configuration, Spring Boot auto-configuration, or WAR `web.xml`; do not accidentally create duplicate mappings.
2. **Clear servlet URL pattern**, e.g., `/ws/*`, not capturing unintended REST/static routes.
3. **Host, port, context path, and proxy prefix are correct**, verified from where the client will call.
4. **Distinguish between the WSDL GET URL and the SOAP POST URL**, never mistakenly using `/orders.wsdl` as the SOAP endpoint.
5. **WSDL bean and published URL work**, and `soap:address` points to the appropriate public endpoint.
6. **All XSD/WSDL imports load**, with correct namespaces and matching contract versions.
7. **`@EnableWs`, `@Endpoint`, `@PayloadRoot`, and component scanning** are sufficiently configured to select handlers.
8. **JAXB/OXM uses the right model generated from XSD**; know when `JAXBElement` or `ObjectFactory` is needed.
9. **SOAP version, Content-Type, and SOAPAction** are consistent with the WSDL/binding and message factory.
10. **Validation, Faults, and security interceptors** are enabled per policy, without relying on servlet mapping to validate data.
11. **Proxies and forwarded headers are trusted in a controlled manner**, so the WSDL does not leak internal hostnames.
12. **Two separate test suites exist**: Spring-WS endpoint mocks and HTTP integration tests against published URLs/WSDL.

**Conclusion:** `MessageDispatcherServlet` is the connection point between HTTP Servlets and the Spring Web Services message pipeline. Proper servlet registration establishes where SOAP requests are received; declaring the WSDL and `soap:address` tells clients where to call; and `@PayloadRoot` maps the SOAP Body to an operation. Clearly distinguishing the three layers—**HTTP URL, WSDL contract, and payload QName**—is essential for deploying reliable, easily integrable contract-first SOAP services.
