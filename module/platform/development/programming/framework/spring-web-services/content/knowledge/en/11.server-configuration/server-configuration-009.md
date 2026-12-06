# Sharing an Application with Spring MVC and Avoiding Servlet Mapping Conflicts

## 1. The problem: running REST and SOAP together in one Spring application

An enterprise has an order management system. Newer web/mobile apps call a JSON **REST API** at `/api/orders/**`, while a legacy accounting system needs a contract-first **SOAP service** at `/ws` per an XSD/WSDL. The development team wants to share one Spring Boot application, business services, database, and logging system, while keeping the two external contracts independent.

If servlet mappings are misconfigured, puzzling symptoms can appear: hitting the WSDL URL returns 404 even though the WSDL bean exists; a SOAP POST gets handled by Spring MVC as REST; a REST controller never receives requests; or the SOAP endpoint is never invoked despite valid XML.

**Architectural principle:** Spring MVC and Spring Web Services (Spring-WS) are **two distinct request dispatching mechanisms** inside the same application. They can share service/repository beans, yet each mechanism needs a clear HTTP entry point.

Within the **SPRING_WEB_SERVICES** module, this connects directly to **contract-first** SOAP, XSD/WSDL, JAXB, `@Endpoint`, `WebServiceTemplate`, SOAP Faults, interceptors, WS-Security, certificates, and interoperability testing. Before hunting for bugs in XML or SOAP Faults, prove that the HTTP request reached the **right servlet**.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish Spring MVC's `DispatcherServlet` from Spring-WS's `MessageDispatcherServlet`.
2. Explain how the Servlet container selects a servlet by URL mapping.
3. Configure REST `/api/**` and SOAP `/ws/**` inside the same Spring Boot application.
4. Understand why `@RequestMapping` does not replace servlet mapping and `@PayloadRoot` is not a REST route.
5. Avoid conflicts with auto-configuration, security filters, WSDL locations, and reverse proxies.
6. Diagnose 404/405/415, no-endpoint-found, JAXB, and SOAP Fault errors at the right layer.
7. Write independent tests for MVC, SOAP endpoints, and integrated HTTP servlet routing.

## 2. Two dispatchers with distinct roles

```mermaid
flowchart TD
    C["HTTP client / API gateway"] --> H["Servlet container"]
    H -->|"GET /api/orders/ORD-100"| MVC["Spring MVC DispatcherServlet"]
    H -->|"POST /ws"| WS["Spring-WS MessageDispatcherServlet"]
    H -->|"GET /ws/orders.wsdl"| WSDL["Spring-WS WSDL publishing"]
    MVC --> CTRL["@RestController, @GetMapping"]
    WS --> MD["MessageDispatcher"]
    MD --> M["EndpointMapping, EndpointInterceptor, EndpointAdapter"]
    M --> EP["@Endpoint, @PayloadRoot"]
    CTRL --> SVC["OrderService (shared business bean)"]
    EP --> SVC
    WSDL --> DEF["Wsdl11Definition bean"]
```

| Characteristic | Spring MVC | Spring Web Services |
| --- | --- | --- |
| Typical entry servlet | `org.springframework.web.servlet.DispatcherServlet` | `org.springframework.ws.transport.http.MessageDispatcherServlet` |
| Business handler component | `@Controller` / `@RestController` | `@Endpoint` |
| Method mapping | `@RequestMapping`, `@GetMapping`, `@PostMapping`, and MVC conditions | `@PayloadRoot`, `@SoapAction`, or other endpoint mappings |
| Input data | JSON, form, path/query, request body… | SOAP Envelope and XML payload per contract |
| Typical output content | JSON, HTML, HTTP responses | SOAP Envelope containing payload or SOAP Fault |
| Typical API docs | OpenAPI (if integrated) | WSDL/XSD |
| Interceptor mechanism | MVC `HandlerInterceptor` | Spring-WS `EndpointInterceptor` |
| Internal coordinator | MVC handler mappings/adapters | Spring-WS `MessageDispatcher` and endpoint mappings/adapters |

Normally, SOAP requests are received by `MessageDispatcherServlet`, turned into a `WebServiceMessage`, and passed to `MessageDispatcher`; REST requests are routed by MVC `DispatcherServlet` to the corresponding controller. **One servlet does not automatically forward a failing request to the other servlet.**

### 2.1. Do not confuse the two coordinators named "Dispatcher"

`DispatcherServlet` (MVC) and `MessageDispatcherServlet` (WS) are **two servlets** at the HTTP layer. Inside Spring-WS, `MessageDispatcher` is the **message processing component**, not a servlet container mapping.

Typical SOAP flow:

```text
HTTP POST /ws
  -> Servlet container selects MessageDispatcherServlet
  -> WebServiceMessageFactory reads SOAP Envelope
  -> MessageDispatcher
  -> EndpointMapping finds matching @PayloadRoot
  -> EndpointInterceptor(s) if configured
  -> EndpointAdapter/JAXB
  -> @Endpoint calls OrderService
  -> SOAP response or SOAP Fault
  -> HTTP response
```

Typical REST flow:

```text
HTTP GET /api/orders/ORD-100
  -> Servlet container selects DispatcherServlet
  -> MVC HandlerMapping finds @GetMapping("/{id}")
  -> MVC HandlerAdapter
  -> @RestController calls OrderService
  -> JSON response via HTTP message converter
```

Sharing `OrderService` makes sense; sharing the mapping mechanism between the two frameworks does not.

## 3. Servlet mapping is decided before handler mapping

When multiple servlets exist in one application, the **Servlet container** chooses the servlet according to registered URL patterns. Only **after** a servlet is selected does Spring MVC or Spring-WS perform internal mapping to locate a controller or endpoint.

Common servlet patterns:

| Pattern kind | Example | Meaning |
| --- | --- | --- |
| **Exact mapping** | `/status` | Matches that exact path |
| **Path-prefix mapping** | `/ws/*` | Matches paths starting with `/ws`; includes `/ws` and paths beneath it per Servlet rules |
| **Extension mapping** | `*.svc` | Matches URLs with that extension, if supported by the servlet container config |
| **Default mapping** | `/` | Fallback servlet for requests without a more specific mapping |

The Servlet specification's selection rules prioritize **exact match**, then **longest path-prefix match**, then extension match, and finally the default servlet mapping. Never confuse the default mapping `/` with the path-prefix mapping `/*`: they have very different precedence behavior.

### 3.1. Clear partitioning configuration

Suppose:

```text
Spring MVC DispatcherServlet           -> /
Spring-WS MessageDispatcherServlet     -> /ws/*
```

Assuming no other servlet has a more specific mapping:

| Request | Selected servlet | Who handles it next? |
| --- | --- | --- |
| `GET /api/orders/ORD-100` | Default MVC `DispatcherServlet` | MVC finds `@GetMapping` |
| `POST /api/orders` | MVC `DispatcherServlet` | MVC finds `@PostMapping` |
| `POST /ws` | Spring-WS `MessageDispatcherServlet` | Spring-WS parses SOAP and dispatches endpoint |
| `POST /ws/` | Spring-WS `MessageDispatcherServlet` | Spring-WS handles SOAP if endpoint/mapping matches |
| `GET /ws/orders.wsdl` | Spring-WS `MessageDispatcherServlet` | WSDL definition named `orders` (if configured) |
| `GET /ws/unknown` | Spring-WS `MessageDispatcherServlet` | Usually no matching WSDL/handler; does **not** fall back to REST |
| `GET /api/unknown` | MVC `DispatcherServlet` | MVC handles 404 or corresponding fallback route |

Key point: MVC mapped at `/` can serve `/api/**` and ordinary URLs, yet **`/ws/*` is a more specific path-prefix**, so it receives SOAP requests. Once the Spring-WS servlet is selected, an MVC controller with `@RequestMapping("/ws/anything")` will **not receive** that request.

### 3.2. Dangerous mapping patterns

**Example A — both servlets attempt to claim the same path:**

```text
MVC DispatcherServlet        -> /ws/*
Spring-WS MessageDispatcherServlet -> /ws/*
```

This is a servlet registration conflict. The Servlet container or framework may reject duplicate mappings, fail startup, or exhibit config-dependent behavior; **never** expect requests to split automatically between the two servlets based on `Content-Type`.

**Example B — SOAP servlet captures the entire prefix:**

```text
MVC DispatcherServlet        -> /
Spring-WS MessageDispatcherServlet -> /*
```

The `/*` path-prefix covers nearly every URL and has higher precedence than default `/`, so many REST requests will be captured mistakenly by Spring-WS. This is not the recommended way to "expose SOAP globally."

**Example C — assuming `@RequestMapping` chooses the servlet:**

```java
@RestController
@RequestMapping("/ws")
public class AccidentalWsController {
    @GetMapping("/health")
    public String health() { return "ok"; }
}
```

If `MessageDispatcherServlet` owns `/ws/*`, `GET /ws/health` will not automatically reach the controller above, even though the MVC mapping is syntactically valid. For a REST health endpoint, place it outside the SOAP prefix—such as `/api/health` or an intentional management path.

### 3.3. Servlet mapping is not based on media type

Do not assume the container sends `Content-Type: text/xml` requests to SOAP and `application/json` requests to MVC. The first routing decision relies on URL servlet mapping, **not `SOAPAction` or JSON/XML**.

If a client sends JSON to `/ws`, Spring-WS still receives the HTTP request first and rejects it due to media type/format. If a client sends SOAP XML to `/api/orders`, MVC still receives the request first and returns an error because no matching controller or converter exists.

## 4. Designing URLs with clear boundaries

Example of an easy-to-operate convention:

| Traffic type | Illustrative public URL | Processing mechanism |
| --- | --- | --- |
| REST read | `GET https://api.example.org/api/orders/ORD-100` | MVC `@RestController` |
| REST create | `POST https://api.example.org/api/orders`, JSON | MVC |
| SOAP request | `POST https://api.example.org/ws`, SOAP Envelope | Spring-WS `@Endpoint` |
| SOAP WSDL | `GET https://api.example.org/ws/orders.wsdl` | Spring-WS WSDL definition |
| SOAP XSD | `GET https://api.example.org/ws/orders.xsd`, if schema bean is published | Spring-WS schema publishing |
| Health/metrics | Separate management endpoint per policy | Appropriate management/Actuator config |

`example.org` URLs are illustrative only and do not represent live services. Full paths may also include a **context path** like `/myapp` or be altered by a reverse proxy.

### 4.1. An XSD namespace is not an HTTP servlet path

An XSD may declare:

```xml
targetNamespace="urn:example:orders:v1"
```

In the WSDL:

```xml
<soap:address location="https://api.example.org/ws"/>
```

In Spring-WS:

```java
@PayloadRoot(namespace = "urn:example:orders:v1",
             localPart = "GetOrderRequest")
```

These three pieces have **separate responsibilities**:

- `urn:example:orders:v1` identifies the XML element/type QName.
- `https://api.example.org/ws` is the transport URL SOAP clients connect to.
- `@PayloadRoot` selects the endpoint **after** the Spring-WS servlet receives the SOAP message.

Changing the public path `/ws` to `/services/soap` may **not require changing the XSD namespace**. Conversely, changing `targetNamespace` alters the contract's QName and can break compatibility even if the URL stays identical.

### 4.2. A SOAP operation is not a REST route

SOAP `GetOrder` can be invoked with:

```text
POST /ws
SOAPAction: "urn:example:orders:v1:GetOrder"
Body root: {urn:example:orders:v1}GetOrderRequest
```

There does not need to be a `POST /ws/GetOrder` path. If you want multiple SOAP endpoints at distinct paths, publish corresponding WSDL `soap:address` entries and configure servlet/message routing explicitly; do not infer routes automatically from operation names.

## 5. A simple XSD as the SOAP endpoint contract

Suppose we create `src/main/resources/xsd/orders.xsd`. The XSD below serves the `GetOrder` operation in our example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="status" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="tns:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="tns:GetOrderResponseType"/>
</xs:schema>
```

`GetOrderRequest` and `GetOrderResponse` are **global elements**. They determine the payload root QName; `GetOrderRequestType` and `GetOrderResponseType` describe only the Java/XML structure, not endpoint names.

Corresponding SOAP 1.1 request:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Corresponding SOAP 1.1 response:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-100</ord:orderId>
            <ord:status>CREATED</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

**Note:** `xs:string` does not forbid empty or whitespace-only strings. If business rules require a formatted order ID, add XSD restrictions or business validation. Placing the XSD on the classpath also does not automatically enable validation for all SOAP requests.

## 6. Spring Boot configuration: two servlets with separate mappings

A clean configuration **registers `MessageDispatcherServlet` for `/ws/*`** and lets the MVC servlet serve REST routes via Spring Boot's auto-configuration.

### 6.1. Spring-WS servlet registration

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class SoapServerConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            soapMessageDispatcherServlet(ApplicationContext context) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(
            servlet, "/ws/*"
        );
    }
}
```

Here:

- `@EnableWs` enables Spring-WS annotation-based processing configuration as used by the project.
- `MessageDispatcherServlet` receives requests within `/ws/*`.
- `setApplicationContext(context)` gives the servlet access to WSDL, endpoint, and related config beans.
- `setTransformWsdlLocations(true)` allows transforming published WSDL addresses based on the URL seen by the app; **it does not replace proper reverse proxy configuration**.
- The Spring Boot-managed MVC `DispatcherServlet` is typically mapped as the default servlet at `/`, serving URLs not claimed by a more specific servlet mapping.

This is **one explicit registration approach**, not the only mandatory setup. **Do not** register an extra WS servlet manually if your Spring Boot app/version already creates one with the same mapping via auto-configuration. Choose one owner for servlet registration and inspect the registered servlets at startup.

### 6.2. Publishing a WSDL generated from XSD

Spring-WS provides `DefaultWsdl11Definition` to generate WSDL 1.1 from a schema and global element naming conventions:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;

@Configuration
public class OrdersWsdlConfiguration {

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
        definition.setPortTypeName("OrdersPortType");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
```

If the WS servlet is mapped at `/ws/*` and the definition bean is named `orders`, a typical published URL is:

```text
GET http://localhost:8080/ws/orders.wsdl
```

In this example, `setLocationUri("/ws")` specifies the declared SOAP service address; the actual absolute value in `soap:address` is also affected by WSDL transform policy, host/port, proxies, and context path.

With `GetOrderRequest` and `GetOrderResponse`, `DefaultWsdl11Definition` can infer the `GetOrder` operation from `Request`/`Response` suffixes. **Read the actually published WSDL** to verify bindings, operation names, and `SOAPAction` rather than inferring every field from Java source.

### 6.3. Another option: let Spring Boot auto-configure the WS servlet

In Spring Boot versions supporting Spring Web Services auto-configuration, you can configure the SOAP path via application properties instead of creating a `ServletRegistrationBean`. Common YAML example:

```yaml
spring:
  webservices:
    path: /ws
```

Verify the property and behavior with your **exact Spring Boot version** and starter. If choosing auto-configuration, **remove the manual registration method in section 6.1**, unless you have a specific reason to replace the default mechanism entirely. Never keep both and rely on servlet ordering "by luck."

The auto-configured path may differ from `/ws/*` in the Java API; inspect the **actual servlet mapping** in the running app rather than guessing from properties alone.

### 6.4. REST controller inside the MVC space

Assuming `OrderService` is a business bean shared between REST and SOAP, the REST controller can be written as:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrdersRestController {

    private final OrderService orderService;

    public OrdersRestController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderSummary> getOrder(
            @PathVariable String id) {
        OrderDetails details = orderService.getOrder(id);
        OrderSummary body = new OrderSummary(
            details.id(), details.status()
        );
        return ResponseEntity.ok(body);
    }

    public record OrderSummary(String orderId, String status) { }
}
```

In this example, `OrderService`/`OrderDetails` are assumed application types; `OrderDetails` has `id()` and `status()` accessors. The code uses a Java record so a compatible Java version is required. The controller returns JSON when the app has an appropriate HTTP message converter (such as Jackson in the Spring Boot web starter).

Notably, `@RequestMapping("/api/orders")` **does not register a new servlet**. It only declares a handler mapping **inside the MVC dispatcher servlet already chosen by the container**.

## 7. SOAP `@Endpoint` lives in the Spring-WS flow, not MVC

### 7.1. Endpoint using a JAXB-generated model

Suppose XJC generates from `orders.xsd` the classes `GetOrderRequestType`, `GetOrderResponseType`, and `ObjectFactory`, with factory methods producing `JAXBElement` for global elements. The endpoint can be written as:

```java
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersSoapEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderService orderService;
    private final ObjectFactory objectFactory = new ObjectFactory();

    public OrdersSoapEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public JAXBElement<GetOrderResponseType> getOrder(
            @RequestPayload JAXBElement<GetOrderRequestType> root) {

        GetOrderRequestType request = root.getValue();
        OrderDetails details =
            orderService.getOrder(request.getOrderId());

        GetOrderResponseType response =
            new GetOrderResponseType();
        response.setOrderId(details.id());
        response.setStatus(details.status());

        return objectFactory.createGetOrderResponse(response);
    }
}
```

This is **illustrative** code, not a complete project: `OrderService`/`OrderDetails` are application-defined; JAXB classes and `ObjectFactory` must be generated or declared per the schema, and the endpoint adapter/JAXB must support the actual root type. With other bindings, XJC may generate `@XmlRootElement` classes passed/returned directly rather than `JAXBElement`. In older Spring-WS/JAXB stacks, `javax.xml.bind.*` imports may be used instead of `jakarta.xml.bind.*`; dependencies must align consistently.

What triggers this method is not a `/ws/GetOrder` URL, but **after the request reaches the WS servlet**, endpoint mapping matching the payload root:

```text
{urn:example:orders:v1}GetOrderRequest
```

Even though the REST controller also has a method named `getOrder`, the two methods never collide if HTTP servlet routing and endpoint mappings are organized properly.

### 7.2. Sharing `OrderService` without merging contracts

Proper responsibility model:

```text
                  +----------------------+
GET /api/orders/* | OrdersRestController | --> JSON REST contract
                  +----------+-----------+
                             |
                             v
                        OrderService
                             ^
                             |
                  +----------+-----------+
POST /ws          | OrdersSoapEndpoint   | --> XSD/WSDL SOAP contract
                  +----------------------+
```

`OrderService` should implement business logic independently of HTTP or SOAP: looking up orders, computing statuses, enforcing application authorization, and returning a domain model. The REST controller converts the domain model into a JSON DTO; the SOAP endpoint converts it into a JAXB/XSD response. The two contracts can evolve separately without forcing changes to the business layer.

Avoid returning a shared JPA entity **directly** to both JSON and JAXB and expecting either schema to remain stable: JPA proxies, circular object references, lazy loading, and database changes can leak internal structure or break contracts.

### 7.3. `@Endpoint` and component scanning

`@Endpoint` is recognized by Spring-WS when the bean exists in the application context used by endpoint mappings. An annotated class outside `@ComponentScan` or excluded by profiles/conditional configuration will **not be registered**.

For instance, if a SOAP POST reaches `MessageDispatcherServlet` yet returns "no endpoint mapping found":

1. Confirm the HTTP request hit `/ws`.
2. Verify the SOAP Envelope parsed with the right version.
3. Inspect the root QName of `soap:Body`.
4. Verify the `OrdersSoapEndpoint` bean exists and its mapping annotation matches.
5. Check the endpoint adapter/JAXB after mapping succeeds.

Do not edit `@GetMapping` or Spring MVC routes when troubleshooting a **SOAP endpoint mapping** error.

## 8. Shared application context vs. separated contexts

A typical Spring Boot application has one application context containing MVC controllers, WS endpoints, and service beans. `MessageDispatcherServlet` can be configured to use the appropriate context to locate WS components. In traditional WAR deployments or setups with multiple servlet child contexts, pay attention to the **root/child context relationship**.

### 8.1. Shared root context

Simple architecture:

```text
Spring ApplicationContext
  ├── OrderService
  ├── OrdersRestController
  ├── OrdersSoapEndpoint
  ├── Wsdl11Definition
  └── endpoint adapter / mapping / interceptors

Servlet container
  ├── DispatcherServlet         -> /
  └── MessageDispatcherServlet  -> /ws/*
```

Here, sharing service beans is straightforward. Still, **sharing a context does not mean controllers will receive SOAP requests**: servlet mappings and Spring-WS mappings retain separate responsibilities.

### 8.2. Two child contexts in a traditional WAR

You can also structure it as:

```text
Root context
  └── OrderService, repository, shared infrastructure
       |
       +-- MVC servlet context
       |     └── OrdersRestController, MVC config
       |
       +-- SOAP servlet context
             └── OrdersSoapEndpoint, WSDL config, WS adapters
```

Normally child contexts can access beans from the parent; sibling child contexts **do not automatically see each other's beans**. Thus if `OrdersSoapEndpoint` exists only in the MVC child context, the WS servlet context will not necessarily find it.

When debugging "the bean exists yet endpoint mapping doesn't see it," check **which context owns the bean** and which context the servlet uses. Do not merely check that the application starts.

### 8.3. Alternative deployment options without manual servlet registration

In Spring Boot, the starter and auto-configuration can register the WS servlet automatically or let you set the path via properties. In a traditional WAR, servlets can be registered via `web.xml` or `ServletContextInitializer`. All of these mechanisms can be valid; **do not mix multiple mechanisms claiming ownership of the same URL pattern**.

| Environment | Typical configuration approach | What to verify |
| --- | --- | --- |
| Spring Boot with matching auto-configuration | WS path property and bean definitions | Which servlet is created, actual mapping |
| Spring Boot manual registration | `ServletRegistrationBean<MessageDispatcherServlet>` | No second servlet created by auto-config |
| WAR with traditional setup | `web.xml` or Java initializer | Servlet name, pattern, and child context |
| Multiple web modules in one app | Separate paths/contexts/ports | Context path, root mapping, proxy |

## 9. Common servlet mapping mistakes

### 9.1. Duplicate exact/path patterns

**Intentionally wrong:**

```java
// Illustrating a CONFLICTING configuration only; do not use.
new ServletRegistrationBean<>(mvcDispatcherServlet, "/ws/*");
new ServletRegistrationBean<>(soapDispatcherServlet, "/ws/*");
```

Two servlets attempt to register the same `/ws/*` pattern. The container may reject part or all of the mappings depending on the registration mechanism and throw errors. Never try to resolve this by "changing bean order" or "preferring SOAP when `Content-Type` is `text/xml`"—the right fix is partitioning URLs or keeping only one servlet owning that prefix.

### 9.2. SOAP servlet accidentally capturing every URL

**Wrong:**

```java
new ServletRegistrationBean<>(soapServlet, "/*");
```

`/*` is a broad path-prefix that can capture `/api/**` and many URLs the default MVC `/` servlet ought to serve. With REST on `/api/**` and SOAP on `/ws/**`, using `/ws/*` is the right pattern for SOAP.

### 9.3. Using only `@RequestMapping("/ws")` hoping to "create SOAP"

**Insufficient:**

```java
@Controller
@RequestMapping("/ws")
public class SoapLookingController { }
```

This is an MVC controller, not an `@Endpoint`. It does not initialize message factories, SOAP endpoint mappings, or WSDL publishing. An MVC controller could manually read XML, but that bypasses the standard Spring-WS pipeline and forces you to reimplement protocol details yourself.

### 9.4. Servlet path differs from WSDL `soap:address`

Suppose the Spring-WS servlet maps `/ws/*`, yet the WSDL publishes:

```xml
<soap:address location="https://api.example.org/legacy/soap"/>
```

Clients generated from the WSDL may call `/legacy/soap` instead of `/ws`. If the proxy/application does not route that path, clients get 404 even though `/ws/orders.wsdl` downloads fine.

Therefore verify the **URL published in the actual WSDL**, not just the Java servlet mapping.

### 9.5. Mismatch due to context path

Suppose:

```yaml
server:
  servlet:
    context-path: /order-service
```

Then if the SOAP servlet maps `/ws/*`, direct external paths into the app become:

```text
POST /order-service/ws
GET  /order-service/ws/orders.wsdl
```

The `/ws/*` mapping is interpreted **relative to the application's context path**. If a reverse proxy maps a public path to a different context, verify the rewrite rules. Never prepend the context path twice inside servlet mappings or `@PayloadRoot`.

## 10. Security filters run before servlet dispatch

Even when MVC and SOAP have independent servlet mappings, they can still pass through the **same Servlet Filter chain**, such as Spring Security, CORS filters, request logging, tracing, compression, or size limits.

```mermaid
flowchart TD
    C["HTTP client"] --> P["Reverse proxy / TLS"]
    P --> F["Servlet Filters / Spring Security"]
    F --> S{"Servlet container routing"}
    S -->|"/api/**"| MVC["DispatcherServlet"]
    S -->|"/ws/**"| WS["MessageDispatcherServlet"]
    MVC --> R["REST controller"]
    WS --> E["SOAP endpoint"]
```

Filters **do not belong exclusively to MVC** simply because MVC and SOAP share Spring Boot. A broadly registered `OncePerRequestFilter` can run on both paths. If a filter parses every request body as JSON, rejects `Content-Type: text/xml`, or consumes the request body without buffering it properly, the SOAP service can fail before the SOAP message factory ever reads the data.

### 10.1. Distinguishing transport authentication from WS-Security

| Scope | Location | Example |
| --- | --- | --- |
| HTTP authentication | Filter / proxy | Basic auth, bearer token |
| TLS/mTLS | Connection / TLS termination | Certificate chain, client certificate |
| SOAP message security | SOAP Header + SOAP interceptor/processor | `wsse:Security`, XML Signature |
| Business authorization | Domain/application service | Is caller allowed to view `ORD-100`? |

`HTTP Authorization` and `wsse:Security` are not the same field. When designing partner integrations, agree on which mechanism is actually used and handle errors per layer.

### 10.2. Match security paths accurately enough

Common rules:

- `GET /ws/orders.wsdl` may be public, or require authentication if partner policy mandates it.
- `POST /ws` and SOAP endpoints usually require transport-level or message-level authentication.
- REST `/api/**` may use bearer tokens and CORS rules different from SOAP.
- `/actuator/**` or management endpoints have their own policies.

Do not open all of `/ws/**` just so clients can download the WSDL. Publishing metadata and permitting SOAP operation execution are **two distinct security decisions**.

### 10.3. CSRF decisions must fit the authentication model

Spring Security can protect state-changing HTTP methods like POST with CSRF tokens. Because SOAP normally uses POST, default CSRF protection can return **HTTP 403** before a request reaches `MessageDispatcherServlet`.

Do not blindly say "SOAP always disables CSRF":

- If the SOAP endpoint is accessed using **browser session cookies**, CSRF is a real risk to evaluate.
- If it is a **stateless, machine-to-machine** SOAP API using mTLS/`Authorization` headers and never authenticating via cookies, you can consider **excluding CSRF only for SOAP routes** per your threat model.
- Do not disable CSRF application-wide if REST/web sessions still need protection.

**Example** intended solely for a stateless SOAP integration with CSRF evaluated; combine with proper authentication/authorization policies rather than copying verbatim into production:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain soapSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/ws", "/ws/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/ws/*.wsdl")
                .permitAll()
            .anyRequest().authenticated()
        )
        .httpBasic(Customizer.withDefaults())
        .csrf(csrf -> csrf
            .ignoringRequestMatchers("/ws", "/ws/**")
        );

    return http.build();
}
```

In modern Spring Security, matchers can depend on request-matcher type, servlet context, and library version. Verify behavior in the real app, especially when multiple servlets share URL patterns. The example also assumes **another security filter chain** covers REST/remaining URLs; otherwise routes outside this matcher might not be protected as intended. In real deployments where the WSDL also requires auth, remove `permitAll()`.

**Caution:** Basic auth is safe for credentials only over HTTPS with verified TLS and appropriate security policies. This snippet does not configure a user store, mTLS, or WS-Security.

### 10.4. CORS and Content-Type differ between the two APIs

REST browser clients may need CORS preflight `OPTIONS`, whereas machine-to-machine SOAP integrations typically do not run in browsers and may not need CORS. If a browser-based SOAP client exists, evaluate preflight separately.

A filter or API gateway allowing only `application/json` can block SOAP 1.1 `text/xml` or SOAP 1.2 `application/soap+xml`. That is an HTTP/security ingress error, not `@PayloadRoot`.

### 10.5. Filters reading the SOAP Body must not lose data

Logging filters often read `ServletInputStream` to record content. Reading the request body without a proper caching wrapper can leave `MessageDispatcherServlet` with an **empty stream**.

In production, do not log full SOAP payloads by default: XML can contain personal data, passwords, tokens, and `wsse:Security`. Prefer correlation IDs, payload root QNames, status, duration, and redacted fields.

## 11. Reverse proxies and WSDL publication

In real systems:

```text
Client
  -> https://services.example.org/integration/orders/ws
  -> API gateway / reverse proxy
  -> http://order-app:8080/ws
  -> MessageDispatcherServlet
```

The path clients see and the path the app receives may differ. The proxy must rewrite paths properly and enforce TLS policies; Spring-WS must publish a `soap:address` reachable by external clients.

### 11.1. Why can WSDL download succeed while SOAP POST still returns 404?

The WSDL is fetched via:

```text
https://services.example.org/integration/orders/ws/orders.wsdl
```

yet inside it contains:

```xml
<soap:address location="http://order-app:8080/ws"/>
```

Generated client stubs may send SOAP POSTs to the internal host unreachable by partners. Sometimes the WSDL URL works through the proxy while `soap:address` inside wasn't rewritten, causing clients to fail.

`MessageDispatcherServlet#setTransformWsdlLocations(true)` helps adjust the WSDL address based on the request information the app sees. However, if the proxy does not forward/apply forwarded headers properly or rewrites context paths in complex ways, the output may still be wrong.

**Verification flow:** download WSDL **via public URL** → read `soap:address` → send SOAP POST to the published address → inspect proxy/application access logs at both hops.

### 11.2. Do not blindly trust forwarded headers

HTTP headers such as `Forwarded` or `X-Forwarded-Proto` help the app reconstruct the public URL when set by a trusted proxy. Never trust header values sent arbitrarily by any Internet client: configure trusted proxies and handle forwarded headers per framework/infrastructure policy to prevent forged URLs.

### 11.3. Which configurations should not be tied to hostnames?

`targetNamespace="urn:example:orders:v1"` should remain stable per contract versioning policy, whereas `soap:address` typically changes by environment. Do not change the XML namespace simply because the server moved from `dev.example.org` to `prod.example.org`, unless part of an intentional versioning decision.

## 12. Verifying the HTTP path with real requests

To verify servlet mapping, do not inspect annotations alone. Send requests **to the running application on the same HTTP server** and observe the responses. Assume the service runs on `localhost:8080`, without a context path and without a security gate blocking the test environment.

### 12.1. REST request

```bash
curl -i -H "Accept: application/json" \
  "http://localhost:8080/api/orders/ORD-100"
```

If `OrdersRestController` is registered and `OrderService` finds the order, expected response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":"ORD-100","status":"CREATED"}
```

This is mock data. If security requires a token, pass appropriate credentials. HTTP `401` or `403` does not prove MVC routing is wrong; it may show the filter chain blocked the request before the controller ran.

### 12.2. Fetching the WSDL

```bash
curl -i "http://localhost:8080/ws/orders.wsdl"
```

A valid response must return **WSDL 1.1 XML**, not a JSON/HTML error. Check at least:

- Root element `wsdl:definitions`.
- Global elements `GetOrderRequest` and `GetOrderResponse` or valid schema references.
- Operation `GetOrder` if generated by convention.
- Actual SOAP binding, SOAP version, and `SOAPAction`.
- `soap:address` and endpoint URI clients must invoke.

If GET returns 404 while REST still works, check the `orders` bean, `/ws/*` servlet mapping, context path, and WSDL publishing configuration before editing the XSD.

### 12.3. SOAP request

Save the SOAP 1.1 XML from section 5 into `get-order.xml` and send:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order.xml
```

**`SOAPAction` here is an illustrative value** for a SOAP 1.1 contract defining that action; if using `DefaultWsdl11Definition`, first check the action actually published in the WSDL and adjust the call accordingly. The request XML must have the exact root QName `{urn:example:orders:v1}GetOrderRequest`.

For a fully deployed and configured app, a successful response will be a SOAP Envelope containing `GetOrderResponse`. If a SOAP Fault occurs, read its code/reason/detail along with HTTP status rather than glancing at a single log line.

Commands use Unix/Bash shell syntax for illustration; on Windows PowerShell, use `curl.exe` on a single line or adjust line-continuation characters.

### 12.4. Intentionally sending mismatched request types

```bash
# Send JSON to the SOAP path:
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: application/json" \
  --data '{"orderId":"ORD-100"}'

# Send SOAP XML to the REST path:
curl -i -X POST "http://localhost:8080/api/orders" \
  -H "Content-Type: text/xml" \
  --data-binary @get-order.xml
```

Expectation: neither request **should silently succeed via the other framework**. Exact HTTP status codes depend on endpoints, security filters, converters, and message factories; you may observe 400, 404, 405, 415, or other errors depending on configuration.

The goal of this test is confirming invalid formats do not "cross over" from REST to SOAP or vice versa. If the server returns an HTML error page when the client expects a SOAP Fault, first determine **whether the request reached the Spring-WS servlet**.

## 13. Error layering: servlet, mapping, payload, security, and business logic

A request can fail at multiple points:

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Proxy, TLS, security filter?"}
    B -->|"Blocked"| C["HTTP/transport error"]
    B -->|"Passed"| D{"Servlet URL mapping"}
    D -->|"MVC"| E["MVC HandlerMapping"]
    D -->|"Spring-WS"| F["SOAP message factory"]
    E --> G["REST controller or 404/405/415"]
    F -->|"Malformed XML / wrong version"| H["SOAP parse/version error"]
    F -->|"Valid"| I["MessageDispatcher + EndpointMapping"]
    I -->|"Not found"| J["SOAP endpoint mapping error"]
    I -->|"Found"| K["Interceptor / JAXB adapter"]
    K -->|"Blocked"| L["Validation/security/fault"]
    K -->|"Passed"| M["@Endpoint + business"]
    M --> N["SOAP response or SOAP Fault"]
```

| Symptom | First thing to check | Do not jump to concluding |
| --- | --- | --- |
| REST `/api/**` returns 404 after adding SOAP servlet | Did the SOAP servlet map `/*` or capture REST paths? | "The REST controller broke" |
| `GET /ws/orders.wsdl` returns 404 | WSDL bean, servlet mapping, context path | "The XSD is invalid" |
| `POST /ws` returns HTML 404 | Proxy/Servlet mapping and actual URL | "Spring-WS cannot find `@PayloadRoot`" |
| `POST /ws` returns 403 | Spring Security/CSRF/authorization | "Security SOAP Fault" |
| `POST /ws` returns 415 | HTTP media type, SOAP version, and gateway | "Business service couldn't find order" |
| SOAP Envelope parsed yet no endpoint found | Payload QName, `@Endpoint` scanning, `@PayloadRoot` | "Servlet mapping wrong" if it reached dispatcher |
| Mapping succeeds yet JAXB fails | Generated classes, root `JAXBElement`, namespace, adapter | "HTTP route didn't arrive" |
| SOAP Fault has business `detail` | Exception mapping / service logic | "Every HTTP 500 is a proxy error" |
| WSDL advertises internal hostname | `soap:address`, forwarded headers, proxy | "Just change XSD `targetNamespace`" |
| REST security works yet SOAP POST is open | Does security matcher/chain cover `/ws`? | "Both servlets always share security" |

### 13.1. 404 has many sources

An HTTP 404 can come from a proxy, servlet container, MVC, or a missing WSDL resource. Inspect:

1. Is the **response body** HTML, JSON, SOAP, or something else?
2. Do the **access logs** of the reverse proxy and application share the same correlation ID?
3. Which **servlet mapping** matched the request?
4. Did the request reach `MessageDispatcher`?

A "no endpoint found" error inside Spring-WS is **different** from a URL with no matching servlet. Never alter the SOAP JAXB model to fix a proxy path-rewrite bug.

### 13.2. 405 and 415 are HTTP-level, not necessarily contract root issues

`405 Method Not Allowed` occurs when a path/method is unsupported. For instance, sending `GET` to a runtime SOAP service URL without targeting a valid WSDL resource may be rejected.

`415 Unsupported Media Type` can happen when a client sends JSON to a SOAP endpoint or uses a `Content-Type` mismatched with the SOAP version. SOAP 1.1 over HTTP typically uses `text/xml`; SOAP 1.2 uses `application/soap+xml`. Never change `Content-Type` alone while leaving an incompatible SOAP Envelope namespace.

### 13.3. SOAP Faults differ from Spring MVC errors

Spring MVC may return JSON errors per HTTP/exception-handler configuration. Spring-WS handles SOAP Faults via message processing and SOAP endpoint exception resolvers when errors fall within its scope.

MVC's `@ControllerAdvice` **does not automatically handle** every error from Spring-WS `@Endpoint`. Conversely, `SoapFaultMappingExceptionResolver` does not resolve REST requests entering the MVC servlet.

A valid SOAP 1.1 Fault looks like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Server</faultcode>
            <faultstring>Unable to process request</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Per SOAP 1.1 HTTP binding, SOAP Faults usually carry HTTP `500`. Yet an HTTP `500` returning HTML/JSON is not a SOAP Fault. Check the actual `Content-Type` and SOAP Envelope.

## 14. Testing each layer properly

### 14.1. Testing MVC controllers with `MockMvc`

`MockMvc` is well-suited for testing MVC handler mappings/controllers without starting a full HTTP server:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersRestControllerTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readOrderReturnsJson() throws Exception {
        mvc.perform(get("/api/orders/ORD-100"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.orderId").value("ORD-100"));
    }
}
```

This is an **illustrative test**: it requires `OrderService` returning test data and matching security config. More importantly, `MockMvc` mainly exercises the **MVC `DispatcherServlet` pipeline**; it is **not** sufficient proof that the real servlet container routes `/ws/*` to `MessageDispatcherServlet`.

### 14.2. Testing Spring-WS endpoints with `MockWebServiceClient`

Spring-WS provides `MockWebServiceClient` to send requests into the message dispatch infrastructure, suited for testing SOAP endpoint mappings, interceptors, and XML responses:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

class OrdersSoapEndpointTest {

    @Autowired
    ApplicationContext context;

    @Test
    void getOrderReturnsSoapPayload() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(context);

        StringSource request = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        StringSource expected = new StringSource("""
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
```

This test skeleton assumes a configured Spring test context and `OrderService`, fixed test data, compatible JAXB/endpoint adapter, and `spring-ws-test` on the classpath. Text blocks require a supporting Java version.

**Limitation of this test:** message-level tests can pass even when `/ws/*` is misregistered at the servlet container or reverse proxy. To verify REST and SOAP share the HTTP server cleanly, add integration tests running over real networking.

### 14.3. Full HTTP integration testing

When running the embedded servlet container on a real port (e.g., random port in integration tests), verify at least:

| Request | Expectation |
| --- | --- |
| `GET /api/orders/ORD-100` | JSON response via MVC |
| `GET /ws/orders.wsdl` | WSDL XML published by Spring-WS |
| `POST /ws` with valid SOAP 1.1 | XSD-compliant SOAP Envelope response |
| `GET /ws/unknown` | Not silently handled as a `/ws/unknown` REST controller |
| `POST /api/orders` with SOAP XML | Does not route into a Spring-WS endpoint |
| Request missing credentials | HTTP or SOAP security behavior matches policy |
| SOAP payload root with wrong namespace | Endpoint does not treat as a valid request |
| Public WSDL through reverse proxy | Accurate `soap:address`, callable externally |

Combine `MockMvc`, `MockWebServiceClient`, and full HTTP integration tests to verify **both frameworks individually and the servlet mapping boundary between them**. Each test type catches a different class of defects.

### 14.4. Negative mapping conflict tests

Do not test only that "the right path works"—also verify that "the wrong path is not captured by the other framework":

- REST controllers must not receive `/ws/orders.wsdl`.
- The SOAP servlet must not receive `/api/orders/ORD-100`.
- Changing `Content-Type` does not change which servlet owns a URL.
- Renaming a SOAP operation does not create a `/ws/NewOperation` route.
- Changing context path or proxy prefix does not alter SOAP namespaces.

Negative tests are especially valuable when refactoring routing, adding a reverse proxy, or upgrading Spring Boot/Spring-WS versions.

## 15. Step-by-step REST and SOAP integration workflow

When adding SOAP to a running Spring MVC application, proceed in this order:

1. **Inventory existing URLs:** REST prefixes, static resources, Actuator, login/logout, custom servlets, and proxy mappings. Never assume `/ws` is free without checking.
2. **Reserve an explicit SOAP prefix:** e.g., `/ws/*`; review context path and public gateway URL design.
3. **Select a single servlet registration mechanism:** Boot auto-configuration or manual `ServletRegistrationBean`, never mixing unintentionally.
4. **Design XSD/WSDL:** global elements, namespaces, SOAP version, `soap:address`, and XSD import resources must be clear.
5. **Add the WSDL bean:** `DefaultWsdl11Definition` to generate from XSD or `SimpleWsdl11Definition` to publish an approved static WSDL.
6. **Add `@Endpoint`:** payload QName mappings, JAXB-generated classes, input validation, and contract-compliant fault resolvers.
7. **Keep business logic separate from transport:** REST controllers and SOAP endpoints invoke the shared service; do not reuse JSON DTOs as default JAXB models.
8. **Partition security cleanly:** API auth, CSRF, CORS, WS-Security, and TLS with clear trust boundaries.
9. **Re-test existing REST paths:** verify adding SOAP did not break `/api/**`, static resources, or health checks.
10. **Test SOAP:** GET WSDL, POST valid/invalid requests, SOAP Faults, and client interoperability.
11. **Test via public proxy:** verify `soap:address`, forwarding, hostnames/certificates, and rewritten routes.
12. **Observe in production:** ensure correlation IDs and logs distinguish REST/SOAP per layer without leaking sensitive data.

### 15.1. Where to inspect runtime servlet registrations?

Depending on version and deployment, inspect:

- Startup logs regarding servlet registrations/mappings.
- Configured `ServletRegistrationBean` beans and applied auto-configurations.
- Servlet container metadata/management diagnostics, if allowed by the environment.
- Real HTTP requests sent to representative paths of each servlet.

If both MVC and SOAP are registered across multiple places, reading a single config class does not reveal the final state. The safe rule is identifying **every servlet registration site** and the **effective mappings**.

### 15.2. Must MVC be mapped to `/api/*` instead of `/`?

Not required. Keeping MVC on default `/` and dedicating `/ws/*` to Spring-WS is valid, common, and requires few changes when adding REST endpoints.

Mapping MVC to `/api/*` makes sense only if the application intentionally partitions servlets by prefix and accounts for effects on other URLs. In Spring MVC, a servlet prefix mapping can also alter how the framework computes lookup paths and serves static/management endpoints; test against your actual setup.

**Never** switch both servlets to `/*` hoping the framework distinguishes JSON from SOAP by annotations. That is a very frequent cause of requests hitting the wrong dispatcher.

### 15.3. When should REST and SOAP be split into two applications?

Sharing one application saves operational overhead and reuses domain logic, yet is not the only choice. Splitting may be justified when:

- SOAP partners require mTLS/WS-Security or network isolation hard to share with REST.
- SOAP handles large XML payloads, runs slowly, or scales differently from REST.
- Partner-driven SOAP releases/versioning run on a different cadence from REST.
- Divergent dependency/JAXB/SOAP stack requirements increase shared runtime risk.
- Independent ownership, auditing, and incident response boundaries are needed.

Even when split into separate deployments, domain libraries can still be reused under clean architecture. **Never split deployments merely to hide a servlet mapping bug fixable with simple configuration**; weigh all technical and operational requirements.

## 16. Practice exercises with answers

### Exercise 1. Which servlet receives each request?

An application registers:

```text
DispatcherServlet        -> /
MessageDispatcherServlet -> /ws/*
```

Four requests arrive:

```text
A. GET  /api/orders/ORD-1
B. GET  /ws/orders.wsdl
C. POST /ws
D. GET  /ws/health
```

**Question:** Which servlet receives each request? Can a REST `@GetMapping("/ws/health")` handle D?

**Answer:** A goes to MVC `DispatcherServlet`; B, C, and D go to Spring-WS `MessageDispatcherServlet` because prefix `/ws/*` matches and outranks default `/`. A `@GetMapping("/ws/health")` on an MVC controller will not automatically receive D; move the health URL outside the SOAP prefix or explicitly redesign the mapping architecture.

### Exercise 2. Distinguishing `/` and `/*`

Two servlets are registered:

```text
MVC  -> /
SOAP -> /*
```

**Question:** Why might the REST API suddenly return errors after adding the SOAP servlet?

**Answer:** `/*` is a path-prefix mapping with higher precedence than default `/`. It can intercept REST URLs so MVC is never invoked. Narrow the SOAP servlet to a dedicated prefix like `/ws/*`.

### Exercise 3. Same method name is not a conflict

An application has:

```java
@RestController
@RequestMapping("/api/orders")
class OrdersRestController {
    @GetMapping("/{id}")
    public Object getOrder(@PathVariable String id) { return null; }
}
```

and:

```java
@Endpoint
class OrdersSoapEndpoint {
    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "GetOrderRequest"
    )
    public Object getOrder(/* payload */) { return null; }
}
```

**Question:** Do the two methods both named `getOrder` necessarily conflict?

**Answer:** No. MVC routes by HTTP URL and `@GetMapping` conditions inside the MVC servlet; Spring-WS routes by payload root QName after the SOAP servlet receives the request. Identical Java method names do not determine servlet ownership. This snippet illustrates the concept only and is incomplete.

### Exercise 4. SOAP WSDL downloads, yet requests hit the wrong hostname

`GET https://api.example.org/ws/orders.wsdl` succeeds, yet the WSDL contains:

```xml
<soap:address location="http://localhost:8080/ws"/>
```

**Question:** Why can external enterprise clients fail to call it?

**Answer:** Many client tools read the default endpoint from `soap:address`, so they send requests to `localhost` on the **client's own machine**, not the server. Fix the published WSDL address for the public URL, configure transform/proxy properly, and verify via the public URL. Do not change the XSD `targetNamespace` just to fix a hostname.

### Exercise 5. HTTP 403 before entering the SOAP endpoint

A SOAP client sends `POST /ws` with contract-valid XML, yet the server returns 403. Nothing is logged in `EndpointInterceptor` or `@Endpoint`.

**Question:** Where should you check first?

**Answer:** Inspect the Spring Security filter chain and CSRF/authorization rules, reverse proxy, or HTTP authentication. Filters can block requests **before** `MessageDispatcherServlet`. If SOAP uses session cookies, evaluate CSRF seriously; if stateless machine-to-machine, configure a **narrow CSRF exception for the SOAP endpoint** after risk review, without disabling CSRF globally.

### Exercise 6. Both REST and SOAP return HTTP 404—is the cause the same?

Case A: `GET /api/orders/unknown` returns a JSON 404 error. Case B: `GET /ws/orders.wsdl` returns an HTML 404.

**Answer:** Not necessarily. A may be a business 404 from an MVC controller or handler. B may be a missing WSDL definition bean, wrong servlet mapping, or proxy failing to route to Spring-WS. Inspect response bodies, access logs, servlet ownership, and configs; do not blame both errors on the same controller.

### Exercise 7. Adding the SOAP servlet via two mechanisms

A Spring Boot application already auto-configures a WS servlet via properties, and the team also adds a `ServletRegistrationBean<MessageDispatcherServlet>` with the same `/ws/*` path.

**Question:** What is the risk?

**Answer:** It can cause conflicts or duplicate servlet registration, resulting in unexpected startup/routing behavior. Pick one mechanism to own the mapping, and verify auto-configuration beans and actual servlet registrations. Do not try fixing it by randomly tweaking `@Order` on controllers or interceptors.

### Exercise 8. HTTP URL is right, yet SOAP payload QName is wrong

`POST /ws` reaches `MessageDispatcherServlet` and XML parses cleanly. The endpoint has:

```java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
```

The client sends:

```xml
<GetOrderRequest>
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

**Answer:** The request root has no namespace (`{}GetOrderRequest`); the endpoint expects `{urn:example:orders:v1}GetOrderRequest`. This is a **SOAP message/endpoint mapping** error, not a servlet conflict. Marshal the right QName per the XSD.

### Exercise 9. Security chain protects REST yet misses SOAP

The team configures a security matcher for `/api/**` only and assumes all APIs in the app are protected.

**Question:** What must be verified?

**Answer:** Check which security filter chain matches `/ws` and `/ws/**`, the default rules for unmatched URLs, and what authentication/WS-Security actually applies. Both servlets can traverse filter chains while receiving different authorization rules. Never assume SOAP routes are protected merely because REST routes require a token.

### Exercise 10. MVC tests pass, yet SOAP fails in production

`MockMvc` tests for `/api/orders/ORD-100` pass. `MockWebServiceClient` tests for SOAP payloads also pass. Yet external clients calling `https://api.example.org/ws` get 404.

**Answer:** Framework-level unit/integration tests do not fully verify **HTTP servlet container mappings / reverse proxies**. Run full end-to-end HTTP tests over real ports and public URLs, verifying context path, ingress rewrites, servlet registrations, and `soap:address` in the WSDL. This is why all three test layers—MVC, Spring-WS message-level, and HTTP routing—are needed.

## 17. Pre-production configuration review checklist

| Group | Review question |
| --- | --- |
| URL ownership | Does MVC serve REST `/api/**` while the SOAP servlet exclusively owns `/ws/*`? |
| Servlet registration | Is there exactly one owner per servlet mapping, with no auto-config/manual overlap? |
| Application context | Are `@Endpoint` and WSDL beans in a context visible to the WS servlet? |
| WSDL/XSD | Are global element QNames, target namespaces, SOAP bindings, and `soap:address` consistent? |
| Endpoint/JAXB | Do `@PayloadRoot`, root `JAXBElement`/`@XmlRootElement`, and XML requests/responses match the contract? |
| Security filters | Do authentication, CSRF, CORS, and matchers separate REST/SOAP per the threat model? |
| Message security | Are WS-Security interceptors, XML signatures, and certificates/truststores configured properly? |
| Proxy/TLS | Do public paths, forwarded headers, context paths, and TLS hostnames match? |
| Error handling | Are proxy/MVC HTTP errors clearly distinguished from SOAP Faults? |
| Observability | Do logs/correlation IDs trace requests to the right servlet without leaking tokens/payloads? |
| Tests | Are there tests for MVC, SOAP endpoints, HTTP servlet routing, public WSDLs, faults, and client interoperability? |
| Release | Have URL/binding, WSDL/XSD changes, and existing client compatibility been reviewed? |

## 18. Summary

A single Spring Boot application can serve REST and SOAP concurrently using **two processing paths separated by servlet mapping**, while sharing business services:

- Spring MVC's `DispatcherServlet` typically serves REST routes, such as `/api/**`.
- Spring-WS's `MessageDispatcherServlet` receives SOAP/WSDL, such as `/ws/*`.
- **The Servlet container selects the servlet by URL first**, and only then does MVC or Spring-WS locate a handler/endpoint.
- Dedicating `/ws/*` to SOAP is usually safe when MVC uses default `/`; avoid `/*` for SOAP or duplicate mappings.
- `@RequestMapping`, `@PayloadRoot`, `SOAPAction`, XSD namespaces, and WSDL `soap:address` are **concepts at different layers**.
- Security filters/proxies can intercept requests before either servlet, so verify authentication, CSRF, TLS, and WS-Security by responsibility.
- `MockMvc` and `MockWebServiceClient` tests are helpful, yet **do not replace** end-to-end HTTP tests through the servlet container and reverse proxy.

**Practical rule:** when a request does not reach the expected destination, inspect in order: **public URL/proxy → context path → servlet mapping → MVC handler or Spring-WS endpoint mapping → JAXB/validation → business logic → response/Fault**. Never edit schemas or controllers when the actual bug lies in servlet registration.

### References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
- [Spring Framework — Spring Web MVC Reference](https://docs.spring.io/spring-framework/reference/web/webmvc.html).
- [Spring Boot — Reference Documentation](https://docs.spring.io/spring-boot/reference/).
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html).
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/).
- [W3C — SOAP Version 1.2](https://www.w3.org/TR/soap12-part1/).
- [W3C — WSDL 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
