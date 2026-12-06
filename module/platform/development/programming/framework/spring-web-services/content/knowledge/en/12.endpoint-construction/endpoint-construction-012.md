# "No Adapter for Endpoint" Errors for Method Signatures

## 1. Context: Endpoint Matched, Yet Cannot Be Invoked

When building **contract-first** SOAP services with **Spring Web Services (Spring-WS)**, the XSD/WSDL contract defines message shapes while `@Endpoint` Java classes implement handler delegation. Spring-WS performs at least two **distinct** steps:

1. **Locate an endpoint** matching the SOAP request—for example, from the QName of the first element inside the SOAP Body.
2. **Locate an *EndpointAdapter*** capable of invoking that selected endpoint, resolving its parameters, and handling its Java return type.

A common error at the second step looks like:

```text
java.lang.IllegalStateException:
No adapter for endpoint [public ... OrdersEndpoint.getOrder(...) ]:
Is your endpoint annotated with @Endpoint,
or does it implement a supported interface like MessageHandler
or PayloadEndpoint?
```

The exact wording varies by Spring-WS version and endpoint style. **The key takeaway is not one fixed log string**, but the meaning: *the framework already selected an endpoint object, yet found no adapter supporting that object or method signature.*

For example, the WSDL expects `GetOrderRequest`, the endpoint has `@PayloadRoot`, yet the method accepts `org.springframework.http.HttpEntity<GetOrderRequest>` or returns `ResponseEntity<GetOrderResponse>` as in Spring MVC. That is not a standard annotation-based SOAP endpoint signature. Spring-WS may fail to find a matching `MethodArgumentResolver` or `MethodReturnValueHandler`.

In enterprise systems, distinguish adapter failures from errors in JAXB, SOAP Faults, interceptors, XML validation, WS-Security, or certificates. Fixing the wrong layer only makes root causes harder to find.

### Learning Objectives

After this lesson, you will be able to:

- Explain the full chain **SOAP request → `EndpointMapping` → `EndpointAdapter` → argument/return-value processing → endpoint method**.
- Recognize method signatures supported by `DefaultMethodEndpointAdapter` versus invalid signatures.
- Distinguish `No endpoint mapping found` from `No adapter for endpoint`, marshalling errors, and business SOAP Faults.
- Choose appropriate request/response representations via XSD/JAXB, `JAXBElement`, DOM, or `Source`.
- Configure `@EnableWs`, `@Endpoint`, `@PayloadRoot`, and beans/`ApplicationContext` in the right scope.
- Write automated tests catching adapter errors pre-deploy, extending resolvers/adapters only when genuinely justified.

The running example uses SOAP operation `GetOrder`, namespace `https://example.org/orders/v1`, action `urn:example:orders:GetOrder`, and sample endpoint `/ws`. Namespaces and hostnames are illustrative identifiers, not live service URLs.

## 2. How Does Spring-WS Route and Invoke Endpoints?

Conceptual processing flow of a SOAP request:

```mermaid
flowchart TD
    A["HTTP POST /ws: SOAP Envelope"] --> B["MessageDispatcherServlet"]
    B --> C["MessageDispatcher"]
    C --> D{"EndpointMapping selects endpoint?"}
    D -->|No| E["No endpoint mapping found"]
    D -->|Yes| F["MethodEndpoint or endpoint object"]
    F --> G{"Which EndpointAdapter supports it?"}
    G -->|None| H["No adapter for endpoint"]
    G -->|Found| I["Resolve arguments: request payload / headers / context"]
    I --> J{"XML conversion succeeds?"}
    J -->|No| K["JAXB / parser / conversion error"]
    J -->|Yes| L["Invoke Java endpoint method"]
    L --> M["Handle return value into SOAP response"]
    M --> N["Interceptors / response / SOAP Fault"]
```

Exact steps vary across pipelines, interceptors, and versions, yet the separation between **mapping** and **adapter** is fundamental.

| Component | Decision | Question Answered |
|---|---|---|
| `MessageDispatcherServlet` | Receives HTTP and prepares SOAP message | Did the request reach the right Spring-WS servlet? |
| `EndpointMapping` | Selects endpoint or method | Which handler matches the SOAP Body QName/action? |
| `EndpointAdapter` | Selects invocation mechanism | Does this method/object have a signature the framework understands? |
| `MethodArgumentResolver` | Produces parameter value from request | Can `@RequestPayload GetOrderRequest` be resolved? |
| `MethodReturnValueHandler` | Writes return value to SOAP response | Can `@ResponsePayload GetOrderResponse` be written to XML? |
| JAXB/OXM | Maps XML ↔ Java | Do root QName, class, `JAXBElement`, and types align? |
| Interceptors / resolvers | Validation, security, faults | Do request/response comply with XSD/policies? |

**Do not lump these errors together:** a method matched by mapping yet lacking adapter support differs completely from a method invoked by an adapter that fails to unmarshal XML.

### 2.1. What Is `MethodEndpoint`?

In the annotation-based model, Spring-WS typically wraps the target as a `MethodEndpoint`: an endpoint bean paired with a specific Java method—for instance, `OrdersEndpoint#getOrder(GetOrderRequest)` selected by `@PayloadRoot`.

`DefaultMethodEndpointAdapter` can handle a `MethodEndpoint` when **every parameter** and the **return type** have matching processors (within the active version/configuration). A method can be matched accurately by mapping and still be judged *unsupported* by the adapter because one parameter or return type is incompatible.

### 2.2. Different Endpoint Styles Are Not Always Interchangeable

Spring-WS has historically supported multiple interface-based and annotation-based endpoint styles. This lesson focuses on the modern annotation model:

```java
@Endpoint
public class OrdersEndpoint {

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        // ...
    }
}
```

This style requires an endpoint adapter supporting annotated methods—typically `DefaultMethodEndpointAdapter`. Using legacy interface endpoints or custom adapters is a separate architectural path; never mix two patterns just to mask an error.

## 3. SOAP Method Signatures Must Align with XML Bindings

### 3.1. Four Common Annotations

| Annotation | Role | Placement |
|---|---|---|
| `@Endpoint` | Registers SOAP handler class as a Spring bean | On class |
| `@PayloadRoot` | Selects method when SOAP Body root matches QName | On method |
| `@RequestPayload` | Binds parameter from SOAP Body | On method parameter |
| `@ResponsePayload` | Marks return value as SOAP Body response | On method |

A well-aligned example:

```java
@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        // Translate request, invoke business logic, return response.
        return createResponse(request);
    }
}
```

**`@PayloadRoot` does not dictate the Java type.** It only identifies the expected XML root element in the payload; `@RequestPayload` together with a resolver determines how that request becomes Java data.

### 3.2. Signatures Must Be Supported in Both Directions

In standard annotation-driven configurations, Spring-WS includes processors for typical data representations:

- JAXB-bound classes annotated for the JAXB generation Spring-WS supports.
- `JAXBElement<T>` when root elements use JAXB element declarations and a supporting processor is active.
- Certain XML tree/stream types such as `org.w3c.dom.Element` and `javax.xml.transform.Source`.
- Special parameters such as SOAP headers or `MessageContext` via resolvers registered in your Spring-WS version.

Never assume **any Java class** automatically serializes into a SOAP Body. An `OrderDto` carrying only Lombok `@Data` or a plain Java record lacking XML metadata is unlikely to be recognized by default processors. Nor does adapter acceptance of a signature imply XML conforms to the XSD.

### 3.3. How to Verify Both Directions

For any endpoint, check:

1. **Input parameters:** does `DefaultMethodEndpointAdapter` have a resolver matching each exact Java parameter type and annotation?
2. **Return type:** does a return-value handler support the return type and annotation?
3. **XML binding:** does the JAXB context know the classes and global root elements?
4. **Contract:** do XML requests/responses obey the XSD and WSDL, including namespaces, `nillable`, and element order?
5. **Runtime:** are those adapter processors registered in the exact `ApplicationContext` used by the SOAP servlet?

Only when all five hold can you confirm the endpoint handles requests properly.

## 4. Contract-First XSD for the `GetOrder` Example

Start from a simple XSD instead of writing Java methods first and trying to infer XML afterward.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           xmlns:tns="https://example.org/orders/v1"
           elementFormDefault="qualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:pattern value="ORD-[0-9]{6}"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="tns:OrderIdType"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
```

From global elements `GetOrderRequest` and `GetOrderResponse`, JAXB/XJC can generate Java models with `@XmlRootElement` when types are declared inline as above. **This is common behavior, not a guarantee for all XSD structures and binding customizations.** Always inspect actual generated classes.

| XSD / WSDL | Required Java Signature Alignment |
|---|---|
| Global element `GetOrderRequest` | Java parameter matching a valid JAXB root |
| Global element `GetOrderResponse` | Java return value matching a valid JAXB root |
| Namespace `https://example.org/orders/v1` | `@PayloadRoot(namespace=...)` matches QName |
| `orderId` pattern `ORD-[0-9]{6}` | XSD validator rejects requests violating the pattern |
| SOAP operation `GetOrder` | Matching WSDL/transport/action, not inferred from Java method name |

### 4.1. Sample SOAP 1.1 Request

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Header/>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Endpoint mapping via `@PayloadRoot` sees QName **`{https://example.org/orders/v1}GetOrderRequest`**, rather than inferring method names from the HTTP endpoint URL.

### 4.2. Matching Response

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-000123</ord:orderId>
      <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
  </soap:Body>
</soap:Envelope>
```

In this sample XSD, `status` is `xs:string`, not an enum. If a real contract restricts valid statuses, define an enum `simpleType` and manage compatibility across WSDL/XSD versions.

## 5. Building a Java Endpoint with a Valid Signature

Assume a Spring Boot 3.x / Spring-WS 4.x project has generated `jakarta.xml.bind` JAXB models from the XSD, producing `GetOrderRequest` and `GetOrderResponse` with matching root elements.

### 5.1. Separating Business Service from Endpoint

```java
public record Order(String id, String status) {}

@Service
public class OrdersService {
    public Order findById(String orderId) {
        // Stub for lesson purposes; production uses repository/domain service.
        return new Order(orderId, "CONFIRMED");
    }
}
```

In real code, place Java types in their own files and import `org.springframework.stereotype.Service`. The service knows nothing about SOAP Envelopes, `JAXBElement`, or HTTP routes, letting business logic be reused across adapters.

### 5.2. Endpoint Implementing the XML Contract

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    private final OrdersService service;

    public OrdersEndpoint(OrdersService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        Order order = service.findById(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setStatus(order.status());

        return response;
    }
}
```

Key points:

- `@Endpoint` makes the class a component-scanned bean.
- `@PayloadRoot` selects the method by request root QName.
- `@RequestPayload` instructs the framework to convert the SOAP Body into `GetOrderRequest`.
- `@ResponsePayload` instructs the framework to build the SOAP Body from `GetOrderResponse`.
- The classes' JAXB metadata/bindings must match the Spring-WS processor version in use.

**Not every "No adapter" error is caused by missing annotations.** Even with all annotations present, unsupported request/response types or mismatched `javax`/`jakarta` JAXB packages can still cause the adapter to reject the method.

### 5.3. Avoid Spring MVC Wrappers

Do **not** write an annotation-driven SOAP endpoint like this:

```java
@Endpoint
public class BrokenOrdersEndpoint {

    @PayloadRoot(
        namespace = "https://example.org/orders/v1",
        localPart = "GetOrderRequest")
    public ResponseEntity<GetOrderResponse> getOrder(
            @RequestBody GetOrderRequest request) {

        return ResponseEntity.ok(new GetOrderResponse());
    }
}
```

`@RequestBody` and `ResponseEntity` here belong to Spring MVC / HTTP REST. `DefaultMethodEndpointAdapter` has no default resolver or return handler treating them as SOAP payloads. Once mapping selects this method, the unsupported signature can trigger **No adapter for endpoint**.

Spring-WS fix: use `@RequestPayload`, `@ResponsePayload`, and supported JAXB/XML types. Never substitute `@RestController`, `@PostMapping`, or `@ResponseBody` when building a SOAP server.

## 6. When XJC Generates `JAXBElement` Instead of `@XmlRootElement`

In an XSD, a global element can reference a **named complexType**:

```xml
<xs:complexType name="GetOrderRequestType">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
  </xs:sequence>
</xs:complexType>

<xs:element name="GetOrderRequest"
            type="tns:GetOrderRequestType"/>
```

Under many XJC configurations, `GetOrderRequestType` represents the type, while `ObjectFactory` creates the root element:

```java
GetOrderRequestType request = new GetOrderRequestType();
request.setOrderId("ORD-000123");

JAXBElement<GetOrderRequestType> root =
    new ObjectFactory().createGetOrderRequest(request);
```

In Spring-WS, use the `JAXBElement<T>` processor when your Spring-WS version supports this signature and the JAXB context knows the root declarations. Reference signature:

```java
@PayloadRoot(
    namespace = "https://example.org/orders/v1",
    localPart = "GetOrderRequest")
@ResponsePayload
public JAXBElement<GetOrderResponseType> getOrder(
        @RequestPayload JAXBElement<GetOrderRequestType> request) {

    String orderId = request.getValue().getOrderId();
    GetOrderResponseType response = new GetOrderResponseType();
    response.setOrderId(orderId);
    response.setStatus("CONFIRMED");

    return new ObjectFactory().createGetOrderResponse(response);
}
```

This assumes one `ObjectFactory` defines both `createGetOrderRequest` and `createGetOrderResponse`; if XJC emits them in different packages/factories, use the actual generated factories. Verify this signature in tests on your **actual Spring-WS/JAXB versions** rather than guessing from generated class names.

### Two Easily Confused Errors

1. **Adapter does not support the method:** missing resolver/handler for the Java type or annotation; error occurs **before** the method runs.
2. **JAXB knows the type but not the element:** adapter accepts the signature, yet marshal/unmarshal fails with `missing @XmlRootElement` or `unexpected element` due to root QName/`ObjectFactory` issues.

When the failure is a missing JAXB root declaration, you do not necessarily need a new adapter. Check which package initializes the JAXB context, whether `ObjectFactory`/`jaxb.index` exists, and whether `JAXBElement` is used properly.

## 7. Using `Source` or DOM When JAXB Objects Are Not Needed

Some SOAP endpoints handle raw XML directly, such as `javax.xml.transform.Source` or `org.w3c.dom.Element`. This works well for heterogeneous XML or XML-level control, provided the chosen type is supported in your Spring-WS version.

Illustrative `Source` example:

```java
import javax.xml.transform.Source;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class RawXmlOrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Source request) {
        // Static example solely illustrating Source support.
        // Never parse untrusted raw XML without validation.
        return new StringSource(
            "<ord:GetOrderResponse " +
            "xmlns:ord='https://example.org/orders/v1'>" +
              "<ord:orderId>ORD-000123</ord:orderId>" +
              "<ord:status>CONFIRMED</ord:status>" +
            "</ord:GetOrderResponse>");
    }
}
```

**Do not register concurrently** `RawXmlOrdersEndpoint` and `OrdersEndpoint` in the same context with identical `@PayloadRoot` QNames without explicit precedence/mapping rules: one operation should have one clear handler. This snippet is an **alternative** to the JAXB endpoint in section 5.

`javax.xml.transform.Source` stays in `javax.xml.transform` (the Java XML Transformation API) even when JAXB migrates to `jakarta.xml.bind`. Never change it to `jakarta.xml.transform.Source` (which does not exist in standard Java). Conversely, JAXB annotations in Spring Boot 3 use `jakarta.xml.bind.annotation.*`, not `javax.xml.bind.annotation.*`.

In production, validate XML against schemas and harden parsers against DTDs/external entities, XXE, oversized payloads, and excessive XML depth. Hand-written XML strings easily produce invalid payloads and are rarely preferred for stable contracts.

## 8. Recognizing Common Signature Mistakes

| Mistake | Why It Causes Adapter Errors | Fix |
|---|---|---|
| Using Spring MVC `@RequestBody` | Not Spring-WS's SOAP payload annotation | Use `@RequestPayload` with a supported type |
| Returning `ResponseEntity<T>` | HTTP/MVC wrapper is not a default SOAP Body return type | Return JAXB root/`JAXBElement`/`Source` with `@ResponsePayload` |
| Arbitrary `Map<String,Object>` parameter | No default JAXB/XML processor for untyped maps | Create schema/JAXB DTO or an explicit custom resolver |
| Returning domain entity lacking XML binding | Unrecognized by return-value handlers or breaks XML contract | Map domain entity to a JAXB response DTO |
| Missing `@ResponsePayload` | SOAP response processor may not recognize the return value | Add annotation whenever the method builds a response body |
| Using `JAXBElement<T>` without `ObjectFactory` in context | JAXB fails despite adapter supporting the Java type | Include root declarations properly |
| Mixing `javax.xml.bind` and `jakarta.xml.bind` | Newer processors ignore legacy binding annotations | Regenerate JAXB with compatible generator/runtime |
| Adding custom parameter like `CurrentUser` | No resolver supports the new type | Pass identity via security context or write a tested custom resolver |
| Returning reactive types like `Mono<T>` as in MVC | Annotation SOAP adapter does not support reactive wrappers natively | Use standard synchronous SOAP handling or a dedicated adapter |
| Placing `ResponseEntity`/`HttpServletRequest` in signatures | Assumes Spring MVC argument resolvers work in Spring-WS | Use SOAP-adapter-supported types; keep HTTP at transport |

Not every row produces the exact same exception: mapping may miss the method, the adapter may reject it, or JAXB may fail later. Read logs in **pipeline order**.

### Missing `@RequestPayload` Example

```java
@Endpoint
class SuspiciousEndpoint {

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(GetOrderRequest request) {
        return new GetOrderResponse();
    }
}
```

Depending on registered resolvers, parameter types, and framework version, omitting the annotation can make the method unsupported or bind unexpectedly. Always declare **`@RequestPayload` explicitly** so readers and tests know the parameter comes from the SOAP Body.

### `void` Method Example

```java
@PayloadRoot(namespace = NS, localPart = "NotifyOrderRequest")
public void notifyOrder(@RequestPayload NotifyOrderRequest request) {
    service.acceptNotification(request.getOrderId());
}
```

A `void` signature fits **one-way** operations when WSDL/SOAP binding and adapter permit it. Never use `void` just to dodge a return-value handler error on a **request/response** operation where the WSDL declares `GetOrderResponse`. The contract determines whether a business response exists.

## 9. Configuring Spring-WS Annotation Infrastructure Properly

Spring-WS requires strategy beans for annotation-driven endpoints. In Spring Boot, a common setup is:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class SoapServerConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext applicationContext) {

        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(false);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

- `@EnableWs` activates Spring-WS annotation-driven infrastructure in the right context.
- `MessageDispatcherServlet` handles HTTP requests mapped to `/ws/*`.
- `@Endpoint` must be a Spring bean in the context served by the servlet/pipeline.
- `DefaultMethodEndpointAdapter` or a compatible adapter must be registered per Spring-WS config.
- You do not need to declare a custom adapter when method signatures stick to built-in types.

**Never declare an empty `DefaultMethodEndpointAdapter` bean just to silence "No adapter".** Doing so can override or conflict with the framework-configured adapter, leaving you without argument resolvers or return-value handlers. Check `@EnableWs`, dependencies, application context, and method signatures first.

### 9.1. Spring Boot Auto-Configuration and Duplicate Servlet Registrations

Spring Boot starters can auto-register `MessageDispatcherServlet`. When using auto-configuration, manual servlet registration may be unnecessary. Inspect runtime servlet mappings before adding another `ServletRegistrationBean` with overlapping paths.

If a servlet uses a **child `WebApplicationContext`** in a traditional WAR, place `@EnableWs`/annotation infrastructure and endpoints in the right context. An `@Endpoint` bean in a sibling MVC context will not appear in the SOAP child context. Note that missing endpoints typically trigger **no endpoint mapping**, not unsupported method adapters; inspect the exact symptom.

### 9.2. Static vs. XSD-Generated WSDLs Do Not Fix Method Adapters

WSDLs can be exposed via `SimpleWsdl11Definition` or generated from schemas via `DefaultWsdl11Definition`. Both control metadata publication and **never fix Java method signatures**.

Static WSDL bean example:

```java
@Bean(name = "orders")
public SimpleWsdl11Definition ordersWsdl() {
    SimpleWsdl11Definition wsdl = new SimpleWsdl11Definition();
    wsdl.setWsdl(new ClassPathResource("wsdl/orders.wsdl"));
    return wsdl;
}
```

The WSDL bean serves `GET /ws/orders.wsdl` under the servlet mapping, while SOAP HTTP requests still target the URL configured in `soap:address`. Never confuse the WSDL download URL with the SOAP POST URL.

## 10. JAXB/OXM Does Not Replace `EndpointAdapter`

Three layers are often conflated:

1. **`EndpointAdapter`** accepts the Java method signature.
2. **JAXB/OXM binding** converts XML payloads to Java values and back.
3. **XSD validation** verifies XML data adheres to contract rules.

An adapter-supported method signature does not guarantee the JAXB context knows every type/root. Conversely, a `Jaxb2Marshaller` bean working in a SOAP client is not necessarily the marshaller used by the server endpoint adapter.

### 10.1. Inspecting Generated JAXB Models

With Spring Boot 3 / Spring-WS 4, use `jakarta.xml.bind.annotation`. Legacy stacks use `javax.xml.bind.annotation`. When upgrading, regenerate compatible models rather than mixing annotation generations.

For roots:

- Classes with `@XmlRootElement` usually marshal/unmarshal directly.
- Named complex types whose roots are declared via `@XmlElementDecl` on `ObjectFactory` may require `JAXBElement<T>`.
- `contextPath` packages must contain proper JAXB bootstrap artifacts (`ObjectFactory`/`jaxb.index`).
- `classesToBeBound` or `packagesToScan` must cover root declarations and all required subtypes—not just classes seen on the happy path.

### 10.2. Testing OXM Standalone Before Sending SOAP

```java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("org.example.orders.contract.v1");
marshaller.afterPropertiesSet();

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-000123");

StringResult result = new StringResult();
marshaller.marshal(request, result);
System.out.println(result);
```

This assumes the XJC-generated package includes proper JAXB bootstrap metadata and `GetOrderRequest` has `@XmlRootElement`. If the root uses `JAXBElement`, wrap the request via `ObjectFactory`.

**Diagnostic rule:** if standalone OXM marshalling fails, fix JAXB metadata/context first; if OXM succeeds yet the SOAP adapter rejects the method, go back and inspect the signature, resolvers, and return handlers.

### 10.3. XSD Validation Is a Separate Check

Spring-WS provides `PayloadValidatingInterceptor` for requests and responses; that is schema validation, not adapter selection. If `GetOrderRequest.orderId` violates `ORD-[0-9]{6}`, the normal result is a **validation failure** (and SOAP Fault per config), not "No adapter for endpoint."

## 11. When Endpoints Add SOAP Headers, `MessageContext`, or Security Principals

In enterprise apps, SOAP Headers may carry WS-Addressing, correlation IDs, or WS-Security. Never add arbitrary Java parameters to an endpoint assuming Spring-WS knows how to populate them.

Questionable example:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request,
        CurrentUser currentUser,
        CorrelationContext correlation) {
    // ...
}
```

If `CurrentUser` and `CorrelationContext` have no matching argument resolvers, the adapter can reject **the entire method** even though the first JAXB parameter is valid.

Better options:

- For XML in SOAP Headers, use Spring-WS SOAP Header annotations/processors and parse/validate with exact namespaces.
- For SOAP messages or transport contexts, use parameter types/APIs supported by your active adapter version (e.g., `MessageContext` where appropriate) instead of Spring MVC HTTP abstractions.
- For identity, enforce authentication/authorization in security interceptors or the system security context, then pass verified identity cleanly to services.
- When a custom parameter type is genuinely needed, write a custom `MethodArgumentResolver` and register it on the annotation adapter per Spring-WS APIs.

**Never treat `SOAPAction`, endpoint names, or self-declared HTTP headers as authentication proof.** When contracts mandate mTLS, WS-Security, X.509 signatures, or timestamps, configure dedicated verification components.

## 12. Reading Logs to Distinguish Similar Failures

When a request fails, inspect **redacted logs** and establish the exact failure stage.

| Symptom | Suspected Stage | How to Check |
|---|---|---|
| HTTP 404 before entering Spring-WS | Servlet mapping / reverse proxy | HTTP path, context path, routing |
| HTTP 415, `VersionMismatch` | SOAP version/media type | `Content-Type`, Envelope namespace, WSDL binding |
| `No endpoint mapping found` | Failed to select endpoint | `@PayloadRoot`, XML QName, bean scan, `SOAPAction` mapping |
| `No adapter for endpoint` | Endpoint matched, yet no suitable adapter | Method signature, annotations, processors, `@EnableWs` |
| `class ... is not known to this context` | JAXB context missing class | Context path, factory, classes bound |
| `unexpected element ... Expected elements are ...` | JAXB root QName/declaration | Namespace, local name, `ObjectFactory` |
| Schema validation SOAP Fault | XSD constraint violated | XML fixture, `minOccurs`, pattern, enum |
| Auth/signature SOAP Fault | WS-Security policy | Token/signature, timestamp, cert, interceptor |
| Endpoint runs yet response fails to marshal | Return-value handling or JAXB output | `@ResponsePayload`, return type, root element |
| Client on another stack fails | Contract/interop mismatch | WSDL/XSD, `SOAPAction`, faults, namespaces |

### 12.1. Never Rely on HTTP Status Alone

No single HTTP status maps universally to adapter errors. Depending on the servlet container, fault resolver, framework version, and gateway, you may observe HTTP 500, a SOAP Fault, or another error response. **An HTTP 500 does not prove a bad method signature**, nor does a SOAP Fault prove the adapter successfully invoked the method.

### 12.2. Diagnostic Summary Template

```text
operation: GetOrder
soapVersion: SOAP 1.1
payloadQName: {https://example.org/orders/v1}GetOrderRequest
mappedMethod: OrdersEndpoint#getOrder(...)
springWsConfig: annotation-driven enabled?
adapterSupport: supported / unsupported / unknown
requestStatus: failed at mapping / adapter / JAXB / service / response
correlationId: sanitized-id
```

Never log full payloads or WS-Security Headers in production if they contain sensitive data, signatures, tokens, or PII. Action values and QNames assist diagnostics while still adhering to enterprise logging policies.

## 13. Step-by-Step Troubleshooting Workflow

### Step 1 — Confirm Requests Reach the Right SOAP Servlet

Verify HTTP POST, endpoint URL, `/ws/*` servlet mapping, context path, and proxy config. SOAP 1.1 typically uses `text/xml` and a `SOAPAction` header; SOAP 1.2 uses `application/soap+xml` and an `action` parameter when required by the binding.

If requests never enter `MessageDispatcherServlet`, do not touch method adapters.

### Step 2 — Confirm Endpoint Mapping Selected the Method

Compare `@PayloadRoot(namespace, localPart)` against the SOAP Body root QName and verify `@Endpoint` is a bean inside the active `ApplicationContext`.

- **No endpoint matched:** fix URL/servlet context, scanning, or mapping/QName.
- **Endpoint matched yet no adapter found:** proceed to Step 3.

### Step 3 — Inspect the Entire Java Signature

Inspect **every parameter**, its annotations, and the **return type**. Look for REST/MVC types like `ResponseEntity`, `@RequestBody`, `@RequestParam`, `@PathVariable`, or `Principal` outside registered resolvers. Pay close attention to auxiliary parameters added after a method previously worked.

Test with a minimal method:

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    return createResponse(request);
}
```

If the minimal version works while adding a parameter breaks it, identify the exact missing resolver. Never delete validation or security just to get past an error.

### Step 4 — Confirm Annotation-Driven Adapter Registration

Verify `@EnableWs` or `<sws:annotation-driven/>`, dependencies, Spring-WS version, and servlet context. Never instantiate a blank adapter just to experiment.

If a Boot app has both an auto-configured servlet and a manual servlet, requests may enter a context lacking annotation infrastructure.

### Step 5 — Test JAXB in Isolation

Marshal and unmarshal XML fixtures matching XSD/WSDL. Check `@XmlRootElement`, `JAXBElement`, `ObjectFactory`, packages, `javax`/`jakarta`, enums, and type adapters. Fix contract bindings if Java models or root QNames are wrong.

### Step 6 — Check Schema Validation and SOAP Faults

Send XSD-invalid requests and confirm rejection prior to business logic. Send valid requests triggering domain errors and verify contract-compliant SOAP Faults. Distinguish errors **before**, **inside**, and **after** the method (response marshalling).

### Step 7 — Test Interoperability and Add to CI

Test over real HTTP through servlets/gateways, then with cross-platform clients. Pin regression tests on endpoint method signatures, XSDs, and SOAP bindings in CI to catch issues before deployment.

## 14. `MockWebServiceClient`: Testing Adapters Inside the Spring-WS Pipeline

Spring-WS provides `MockWebServiceClient` to send SOAP payloads through the pipeline without booting a full HTTP container. Such tests catch both mapping errors and adapter errors.

Assuming `@SpringBootTest` loads `@EnableWs` configuration and endpoints:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

@SpringBootTest
class OrdersEndpointTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void getOrderUsesSupportedMethodSignature() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        String request = """
            <ord:GetOrderRequest xmlns:ord="https://example.org/orders/v1">
              <ord:orderId>ORD-000123</ord:orderId>
            </ord:GetOrderRequest>
            """;

        String expectedResponse = """
            <ord:GetOrderResponse xmlns:ord="https://example.org/orders/v1">
              <ord:orderId>ORD-000123</ord:orderId>
              <ord:status>CONFIRMED</ord:status>
            </ord:GetOrderResponse>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
            .andExpect(payload(new StringSource(expectedResponse)));
    }
}
```

This assumes a test service returning `CONFIRMED`, XJC-generated JAXB classes, and properly configured adapters. It uses Java 17+ text blocks and `spring-ws-test`. XML payload matchers compare structure/values; if serialized output differs from your fixture, align assertions on QNames/content rather than brittle prefix assumptions.

**Important:** initialize `MockWebServiceClient` from **the exact `ApplicationContext` serving SOAP endpoints**. If production uses a separate child servlet context while tests load only a root context, tests may not reflect production wiring.

### 14.1. Negative Tests for Unsupported Methods

Never leave a broken method in production code. Create a test-only configuration/fixture declaring an `@Endpoint` with an unsupported return type. Send a request to it and assert the test catches the failure, proving the pipeline matches mapping yet fails at the adapter.

Keep this test fixture isolated from production configs so valid requests never route ambiguously between two endpoints sharing `@PayloadRoot`.

### 14.2. Direct JAXB Tests

Even when mock SOAP tests pass, maintain standalone marshal/unmarshal tests:

```java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-000123");

StringResult output = new StringResult();
ordersMarshaller.marshal(request, output);

assertTrue(output.toString().contains("GetOrderRequest"));
```

This is only a smoke-test illustration; for contract-first rigor, parse XML with namespace awareness and validate against the XSD rather than asserting fixed prefixes. If XJC generated `JAXBElement`, use `ObjectFactory`.

## 15. Real HTTP Testing with a SOAP Client

Save the Envelope from section 4 into `get-order-soap11.xml` and send:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:example:orders:GetOrder"' \
  --data-binary @get-order-soap11.xml
```

This command uses POSIX shell syntax. On PowerShell, adjust quoting and use `curl.exe` to avoid alias differences. Ensure the app runs with matching routes and test fixtures.

Verify:

1. Requests enter `MessageDispatcherServlet` rather than an MVC servlet.
2. SOAP Envelope namespace matches the WSDL binding (e.g., SOAP 1.1).
3. SOAP Body root QName matches `@PayloadRoot`.
4. The endpoint method actually executes (verified via redacted traces/logs).
5. Responses marshal validly against the schema; errors emit proper faults.
6. Validation and WS-Security execute per policy without being bypassed.
7. Reverse proxies, TLS/mTLS, timeouts, and WSDL `soap:address` work for external clients.

`MockWebServiceClient` **does not replace** HTTP testing through servlets/proxies. It does not exercise all servlet mappings, media types, network TLS, or endpoint URLs. Conversely, seeing HTTP 200 alone never proves the SOAP response obeys the XSD.

## 16. When Do You Need a Custom `MethodArgumentResolver` or `EndpointAdapter`?

When an endpoint genuinely needs a specialized object—such as `ValidatedTenant` extracted from security context—there are two paths:

- **Simpler, lower-risk path:** read it in an interceptor/security/service layer and pass explicit objects to domain services, keeping SOAP method signatures on standard built-in types.
- **Framework extension path:** build a dedicated `MethodArgumentResolver` or `MethodReturnValueHandler`, or a custom adapter if a completely different endpoint model is required.

Spring-WS provides extension hooks for annotation-method adapters, typically configured via `WsConfigurer`/`WsConfigurerAdapter` depending on your version:

```java
@EnableWs
@Configuration
public class SoapMethodCustomization extends WsConfigurerAdapter {

    @Override
    public void addArgumentResolvers(
            List<MethodArgumentResolver> resolvers) {
        resolvers.add(new ValidatedTenantArgumentResolver());
    }
}
```

This is an **architectural template**, not standalone compilable code: `ValidatedTenantArgumentResolver` must implement `MethodArgumentResolver` for your Spring-WS version, implement `supportsParameter(...)` and `resolveArgument(...)`, verify authenticated identity, and never trust self-declared client values. Import `java.util.List` and the exact Spring-WS classes, and confirm the added resolver attaches to the active runtime `DefaultMethodEndpointAdapter`.

If the issue lies on the return side, use the corresponding hook for `MethodReturnValueHandler`. Building a fully custom `EndpointAdapter` is an advanced choice requiring complete handling of serialization, fault mapping, validation, and security.

**Before writing a custom resolver**, check whether built-in `@RequestPayload` JAXB classes, `JAXBElement`, `Source`, or `MessageContext` already meet the need. Adding an extension for something handled by standard JAXB DTOs increases maintenance cost and compatibility risk.

## 17. Adapter Errors in Large Projects: Factors Outside Method Signatures

### 17.1. Multiple `@Endpoint`s Sharing a Mapping

If two methods declare identical `@PayloadRoot(namespace, localPart)` in the same pipeline, mapping can become ambiguous or configuration-dependent. Never add a "temporary" method with the same QName to dodge an adapter error; fix the chosen method's signature or establish an explicit mapping strategy.

### 17.2. Component Scanning and Parent/Child Contexts

In WAR deployments with a root context and a SOAP child context, `@Endpoint` might sit in the wrong child or solely in a sibling MVC context. Usually this causes missing-mapping errors, though splitting mapping and adapter beans across contexts can also result in matched methods lacking a supporting adapter.

Verify the **actual context used by the servlet**, not merely whether a root `@SpringBootTest` finds the bean.

### 17.3. Multiple Versions of JAXB Contracts

If v1 and v2 are generated in separate packages yet mixed into one JAXB context, XML bindings and adapters can encounter unexpected types. When contracts change namespaces or root QNames, isolate generated models/`Jaxb2Marshaller` beans or pipelines per version as needed.

Never "fix" adapter errors by scanning your entire application package tree into a JAXB context: overly broad scans cause XML type/element collisions and introduce new failures.

### 17.4. Upgrading `javax` to `jakarta`

After upgrading Spring Boot 2 → 3 or Spring-WS 3 → 4, JAXB classes still carrying `javax.xml.bind.annotation` will not be treated as JAXB-bound types by newer processors. Depending on where failure surfaces, the adapter may reject the method or the JAXB context may fail to initialize.

Fix: align the Spring BOM, JAXB API/runtime/XJC, and generated classes, then run integration tests. Never mix both JAXB annotation generations expecting one processor to understand both.

### 17.5. Message Safety and Exception Handling

An adapter error is a **server configuration/contract defect**, not a client business error. Never translate every exception into a business fault like "Order not found." Classify internal failures properly, return safe faults without stack traces, and track occurrences in observability.

TLS/WS-Security cannot fix a broken method signature, yet you must still verify invalid signatures/timestamps are rejected prior to business logic. After fixing an adapter error, ensure you did not accidentally disable security interceptors.

## 18. Signature Compatibility Test Matrix

| # | Scenario | Expectation |
|---|---|---|
| 1 | `@RequestPayload GetOrderRequest` and `@ResponsePayload GetOrderResponse` | Adapter handles cleanly; XSD-valid request/response |
| 2 | Request root QName differs from `@PayloadRoot` | Unmapped or QName error—**not** misdiagnosed as adapter error |
| 3 | Parameter changed to MVC `@RequestBody` | Test catches unsupported method or broken handling |
| 4 | Return type changed to `ResponseEntity<GetOrderResponse>` | Test catches missing SOAP return handler |
| 5 | Added `CurrentUser` parameter with no resolver | Test catches missing argument resolver |
| 6 | SOAP root uses `JAXBElement<T>` with `ObjectFactory` | Adapter and JAXB succeed on chosen framework version |
| 7 | `ObjectFactory` missing from JAXB context | OXM test catches missing root/element declaration |
| 8 | JAXB classes use `javax` on a `jakarta` runtime | Startup/integration test catches mismatch |
| 9 | SOAP 1.1 request sent to SOAP 1.2 binding | Caught as version/media-type error without mis-editing signature |
| 10 | JAXB response violates schema | Response validation catches it before reaching clients |
| 11 | Invalid WS-Security signature | Rejected by interceptor before business logic |
| 12 | Endpoint sits in sibling context | Context/HTTP test detects unmapped endpoint |
| 13 | Custom resolver added for extended parameter | Parameter resolves properly without bypassing security |
| 14 | WSDL consumed by client on another stack | Interoperability passes for both responses and faults |
| 15 | Signature altered during refactor | Regression tests catch breakage before deployment |

### Practice Exercises

Assume the `GetOrder` contract is finalized. Complete the following:

1. Generate JAXB request/response classes from the XSD and implement the standard endpoint from section 5.
2. Send a valid SOAP request with `MockWebServiceClient`; verify the XML response.
3. Replace `@RequestPayload` with `@RequestBody` in a **test fixture** and record the exact error.
4. Return `ResponseEntity<GetOrderResponse>` in a **test fixture** and distinguish the adapter error from a JAXB error.
5. Restore the standard signature; if XJC generated `JAXBElement`, adapt the endpoint to the generated model and test.
6. Add a custom `CurrentUser` parameter and pinpoint where the adapter lacks a resolver.
7. Decide whether to remove that parameter or add a resolver with security checks and unit tests.
8. Send wrong-namespace payloads, payloads missing `orderId`, and pattern-invalid XML; document each failure type.
9. Send requests over real HTTP and via a non-Spring-WS client.
10. Add method-signature and XML fixture cases to CI.

**Self-check questions:** How do endpoint mapping and endpoint adapter differ? Why can a method with `@PayloadRoot` still be rejected? Is `ResponseEntity` suitable as a default SOAP response type? When should `JAXBElement` be used? Why does a working `Jaxb2Marshaller` bean not prove the SOAP endpoint adapter supports your method?

## 19. Pre-Release Endpoint Checklist

- [ ] Contract-first WSDL/XSD defines valid global request, response, and fault elements.
- [ ] SOAP servlet and application context register `@Endpoint` and annotation infrastructure properly.
- [ ] `@PayloadRoot` matches the SOAP Body root QName with no unintended duplicate mappings.
- [ ] Every endpoint method parameter has a supporting argument resolver.
- [ ] Return type and `@ResponsePayload` have a supporting return-value handler.
- [ ] JAXB generated models and root declarations (`@XmlRootElement` / `ObjectFactory`) match the runtime generation.
- [ ] Namespaces, `javax`/`jakarta`, XSD facets, and `JAXBElement` are tested.
- [ ] Request/response validation, SOAP Faults, and security interceptors execute along real request paths.
- [ ] `MockWebServiceClient` covers happy paths, signature errors, invalid XML, and fault handling.
- [ ] HTTP integration tests verify SOAP version, media type, `SOAPAction`, TLS, and servlet routing.
- [ ] Consumer/interoperability tests run with at least one cross-stack client.
- [ ] Logging is safe, leaking zero user PII, certificates, or WS-Security secrets.

**Key takeaway:** "No adapter for endpoint" usually does not mean Spring-WS lost track of **where the endpoint is**. It typically means the framework found **the endpoint** yet does not know **how to invoke that Java method with its current parameters and return type**. Pinpoint whether the failure sits at mapping, adapter, XML binding, or validation before changing code, and keep the approved XSD/WSDL as your single source of truth.

## 20. References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): annotated endpoints, `@PayloadRoot`, `@RequestPayload`, `@ResponsePayload`, adapters, testing, and SOAP Faults.
- [Spring-WS — `DefaultMethodEndpointAdapter` API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/server/endpoint/adapter/DefaultMethodEndpointAdapter.html): endpoint method support logic, argument resolvers, and return-value handlers.
- [Spring-WS — `@Endpoint` API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/server/endpoint/annotation/Endpoint.html): endpoint bean stereotype annotation.
- [Spring-WS — `MockWebServiceClient`](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/test/server/MockWebServiceClient.html): testing SOAP endpoints inside a Spring context.
- [Spring Framework — JAXB OXM](https://docs.spring.io/spring-framework/reference/data-access/oxm.html): Java/XML binding and `Jaxb2Marshaller`.
- [Jakarta XML Binding Specification](https://jakarta.ee/specifications/xml-binding/): JAXB root elements, `JAXBElement`, type metadata, and marshalling.
- [W3C — XML Schema 1.0 Structures](https://www.w3.org/TR/xmlschema-1/) and [Datatypes](https://www.w3.org/TR/xmlschema-2/): SOAP payload schemas and validation.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html): messages, operations, bindings, `SOAPAction`, and contract constraints.
