# PayloadRootAnnotationMethodEndpointMapping and Matching Conditions

## 1. Why must a SOAP server route by message content?

When multiple business operations are published at a single SOAP address, such as `https://api.example.com/ws`, the server must know whether a request asks to **look up an order**, **create an order**, or **cancel an order**. It cannot rely solely on the HTTP URL because all three operations can pass through the same `MessageDispatcherServlet` and the same path. Spring Web Services (Spring-WS) solves this problem via **endpoint mapping**: inspecting properties of the SOAP message and selecting the right `@Endpoint` method.

In **contract-first** programming, the XML elements of the SOAP Body are declared in **XSD**, while **WSDL** links them to operations, bindings, and the service address. A very common routing choice is **`PayloadRootAnnotationMethodEndpointMapping`**, which uses the **QName of the root element inside the SOAP Body** to locate the Java method annotated with `@PayloadRoot`.

For example, two messages sent to `POST /ws`:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-2026-001</ord:orderId>
</ord:GetOrderRequest>
```

and:

```xml
<ord:CancelOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-2026-001</ord:orderId>
</ord:CancelOrderRequest>
```

Because their root elements differ, Spring-WS can select two separate endpoint methods without adding REST-style URLs or manually parsing business parameters.

**Lesson objectives** in the **Message Routing** chapter of the `SPRING_WEB_SERVICES` module:

1. Explain the responsibilities of `PayloadRootAnnotationMethodEndpointMapping`, `@Endpoint`, and `@PayloadRoot`.
2. Precisely identify the conditions for a SOAP request to match an endpoint: bean, QName, namespace URI, local part, payload root, and mapping infrastructure.
3. Distinguish routing by **SOAP Body QName** from `SOAPAction`, HTTP path, SOAP Headers, and WS-Addressing `Action`.
4. Design a contract-first example with XSD/WSDL, JAXB, endpoints, and Java configuration.
5. Diagnose missing-endpoint errors, duplicate mappings, or client/server namespace mismatches.
6. Test routing, schema validation, SOAP Faults, and integration security using real XML.

> **Core point:** `@PayloadRoot` maps an **XML QName** to a method. It does **not** validate the full request structure against XSD, perform JAXB unmarshalling by itself, authorize the caller, or replace SOAP Header processing policies.

## 2. Architecture overview: where does endpoint mapping sit?

A SOAP request passes through several layers before the application service executes:

```mermaid
flowchart TD
    A["SOAP client"] --> B["HTTPS / HTTP POST"]
    B --> C["MessageDispatcherServlet"]
    C --> D["SOAP message / MessageDispatcher"]
    D --> E["PayloadRootAnnotationMethodEndpointMapping"]
    E --> F{"Does Body root QName match @PayloadRoot?"}
    F -->|Yes| G["Select MethodEndpoint"]
    F -->|No| H["No matching mapping / error handling"]
    G --> I["EndpointInterceptor chain"]
    I --> J["Endpoint adapter + JAXB/OXM"]
    J --> K["@Endpoint method"]
    K --> L["Application service / domain"]
    L --> M["Marshal response or SOAP Fault"]
```

In the diagram:

- **`MessageDispatcherServlet`** is the servlet transport entry point for SOAP; whether a request reaches the servlet depends on URL mapping and container configuration.
- **`MessageDispatcher`** finds an `EndpointMapping` capable of handling the request.
- **`PayloadRootAnnotationMethodEndpointMapping`** extracts the QName from the payload root and matches it against the `@PayloadRoot` metadata of registered methods.
- **Endpoint adapter** invokes the selected method, applying mechanisms to read `@RequestPayload` and write `@ResponsePayload`; JAXB/OXM may convert XML to Java objects and vice versa.
- **Interceptors** can perform security checks, schema validation, tracing, and Fault handling before/after the endpoint according to the configured chain.

This diagram is conceptual; some errors such as malformed XML, wrong SOAP version, or HTTP/TLS failures can happen **before reaching mapping/interceptors**. A request with no matching endpoint may also bypass an `EndpointInterceptor` attached to that mapping.

### 2.1. EndpointMapping is not EndpointAdapter

Two easily confused names:

| Component | Question It Answers | Example |
| --- | --- | --- |
| **EndpointMapping** | "Which endpoint does this SOAP message belong to?" | `PayloadRootAnnotationMethodEndpointMapping` compares QName against `@PayloadRoot`. |
| **EndpointAdapter** | "How is the selected endpoint method invoked with its parameters/return value?" | `DefaultMethodEndpointAdapter` supports Spring-WS parameter and return types. |
| **Marshaller/Unmarshaller** | "How is the XML payload converted to a Java object and back?" | JAXB, `Jaxb2Marshaller`, appropriate JAXB processors. |
| **EndpointInterceptor** | "Which cross-cutting rules must be checked/enforced before or after the endpoint?" | XSD validation, signature verification, controlled logging. |

If the mapping found the right endpoint but JAXB reports an unexpected element error, that is **not necessarily** a `PayloadRootAnnotationMethodEndpointMapping` bug. Likewise, a SOAP Body with the right QName does not prove the data passed validation or the caller is authorized.

## 3. QName: the decisive matching condition

The **QName (qualified name)** of an XML element is the pair:

```text
QName = {namespace URI}localName
```

Example:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-2026-001</ord:orderId>
</ord:GetOrderRequest>
```

The QName of the root element is:

```text
{https://example.com/orders/v1}GetOrderRequest
```

In Java code, the corresponding metadata is:

```java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest"
)
```

**Both values must match exactly** what the dispatcher reads from the payload:

1. **`namespace`**: the full namespace URI string.
2. **`localPart`**: the element name without prefix, case-sensitive.

### 3.1. Prefixes are not part of routing conditions

These two elements have the **same QName**:

```xml
<ord:GetOrderRequest
    xmlns:ord="https://example.com/orders/v1"/>
```

```xml
<o:GetOrderRequest
    xmlns:o="https://example.com/orders/v1"/>
```

The prefixes `ord` and `o` are purely XML syntax. If the namespace URI and local name match, both payloads route to the same endpoint. When debugging, **do not compare prefix strings**.

### 3.2. Default namespaces produce the same QName

```xml
<GetOrderRequest xmlns="https://example.com/orders/v1">
    <orderId>ORD-2026-001</orderId>
</GetOrderRequest>
```

This root element still has the QName `{https://example.com/orders/v1}GetOrderRequest`. Having no prefix **does not mean having no namespace** when a default namespace is declared.

Conversely:

```xml
<GetOrderRequest>
    <orderId>ORD-2026-001</orderId>
</GetOrderRequest>
```

declares no namespace. With such a SOAP Body root, the QName is `{}GetOrderRequest`, which **does not match** a mapping requiring `https://example.com/orders/v1`.

### 3.3. Similar names are not enough

| Actual Payload Root | Mapping `{https://example.com/orders/v1}GetOrderRequest` | Reason |
| --- | --- | --- |
| `{https://example.com/orders/v1}GetOrderRequest` | **Match** | Both URI and local name match. |
| Same QName with prefix `p` instead of `ord` | **Match** | Prefix is not part of the QName. |
| `{https://example.com/orders/v1/}GetOrderRequest` | **No** | URI differs by a trailing `/`. |
| `{http://example.com/orders/v1}GetOrderRequest` | **No** | `http` and `https` are different URIs. |
| `{https://example.com/orders/v2}GetOrderRequest` | **No** | Different namespace version. |
| `{https://example.com/orders/v1}getOrderRequest` | **No** | Local name is case-sensitive. |
| `{}GetOrderRequest` | **No** | Missing namespace. |
| `{https://example.com/orders/v1}GetOrderResponse` | **No** | Response element is not the registered request root. |

A namespace URI is an **identifier**, not an address Spring-WS must download. The server does not make HTTP calls to that URI during mapping comparison.

### 3.4. Matching checks the payload root, not a child element

Example that violates expectations:

```xml
<ord:ProcessMessage xmlns:ord="https://example.com/orders/v1">
    <ord:GetOrderRequest>
        <ord:orderId>ORD-2026-001</ord:orderId>
    </ord:GetOrderRequest>
</ord:ProcessMessage>
```

The payload root element is `ProcessMessage`, whereas `GetOrderRequest` is only an **inner** element. The mapping for `GetOrderRequest` is not selected just because the XML contains a node with that name deeper down.

In typical document/literal wrapped SOAP, the payload root is often a wrapper named after the operation. However, the **actual XSD/WSDL** determines the root, not guesswork from the operation name.

## 4. Prerequisites for @PayloadRoot to actually be registered

Matching the QName is the core condition at **request time**, but for the mapping to exist, the application must register the endpoint first:

| Condition | Meaning | If Missing |
| --- | --- | --- |
| Endpoint bean created by Spring | The class holding the method must live in the proper Spring application context. | No methods are found by the mapping. |
| Class annotated with `@Endpoint` | Annotation method mapping infrastructure recognizes the bean as a SOAP endpoint. | A plain `@Component` does not substitute for `@Endpoint` metadata in the standard mechanism. |
| Method has `@PayloadRoot` | Declares the request QName handled by the method. | The mapping has no QName key for that method. |
| `@EnableWs` or equivalent config | Enables SOAP server components, including annotation endpoint mapping. | The mapping may not be configured as expected. |
| SOAP request reaches `MessageDispatcherServlet` | URL, HTTP method, servlet mapping, and transport are correct. | Never reaches the endpoint mapping step. |
| SOAP Body has payload root with matching QName | Mapping compares the root element's namespace and local part. | No method is found for that QName key. |
| No unresolved mapping conflicts | One request QName should have one clearly defined handler. | Mapping initialization may fail on duplicates or exhibit unacceptable behavior. |

In the standard model, `PayloadRootAnnotationMethodEndpointMapping` scans **matching methods inside `@Endpoint` beans**, rather than scanning every Java method on the classpath. Make sure component scanning, endpoint packages, and application contexts are accurate.

### 4.1. @Endpoint is not @Controller

Valid Spring-WS example:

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
        return orderQueryService.findOrder(request.getOrderId());
    }
}
```

`GetOrderRequest` and `GetOrderResponse` are assumed to be **JAXB contract classes** generated from XSD. `OrderQueryService` is a business component built by the project. Compatible endpoint adapter/JAXB bindings, schema validation, security, and exception resolvers are needed for a complete deployment.

The annotations here have **distinct roles**:

- `@Endpoint`: marks the bean as a Spring-WS SOAP handler.
- `@PayloadRoot`: declares the QName key used to **select the method**.
- `@RequestPayload`: indicates the parameter receiving payload data, handled by the endpoint adapter/binding.
- `@ResponsePayload`: indicates the return value must be converted into a response payload.

`@PayloadRoot` **does not deserialize request data into a Java object**; that happens after the method is selected, via the adapter and corresponding message converter/JAXB binding.

### 4.2. One class can hold multiple routed methods

```java
@Endpoint
public class OrderEndpoint {
    private static final String NS = "https://example.com/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse get(
            @RequestPayload GetOrderRequest request) {
        // Call service and build JAXB response.
        throw new UnsupportedOperationException("Signature illustration");
    }

    @PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
    @ResponsePayload
    public CancelOrderResponse cancel(
            @RequestPayload CancelOrderRequest request) {
        // Call cancel-order use case with authorization.
        throw new UnsupportedOperationException("Signature illustration");
    }
}
```

The snippet above **only illustrates mapping**, not a production endpoint: the methods intentionally lack business implementations, and `CancelOrderRequest`/`CancelOrderResponse` must be declared in the XSD and code-generated. Even though both methods live in the same Java class and share the same HTTP URL, `GetOrderRequest` and `CancelOrderRequest` have different QNames and route separately.

You do not have to put one operation per endpoint class; class organization should serve maintainability without **altering the public XML contract**.

## 5. Contract-first example: XSD, WSDL, and endpoint mapping

### 5.1. A minimal XSD with request/response elements

Example `src/main/resources/xsd/orders-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="40"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

The two global elements have QNames:

```text
Request:  {https://example.com/orders/v1}GetOrderRequest
Response: {https://example.com/orders/v1}GetOrderResponse
```

The Java method must map the **request root**, not the response root. Renaming `GetOrderRequest` to `FetchOrderRequest` in the XSD is a wire contract change: you must update the mapping and evaluate impact on released clients.

### 5.2. Enabling Spring-WS infrastructure and publishing WSDL

Example for a modern Spring Boot/Jakarta Servlet project compatible with Spring-WS:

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
public class SoapServerConfiguration {
    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            soapServlet(ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v1.xsd"));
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

In this model, `MessageDispatcherServlet` receives requests at `/ws/*` and the `orders` bean can publish the WSDL at `/ws/orders.wsdl`. `@EnableWs` enables SOAP endpoint infrastructure, including appropriate annotation-based mappings. `DefaultWsdl11Definition` supports generating WSDL 1.1 from XSD, typically based on `Request` and `Response` suffix conventions.

**Do not confuse three separate tasks:**

1. `MessageDispatcherServlet` receives HTTP/SOAP requests at the registered **path**.
2. `DefaultWsdl11Definition` publishes the **contract** description.
3. `PayloadRootAnnotationMethodEndpointMapping` selects the **endpoint method** by the request payload's QName.

Production systems also require configuring the JAXB runtime, business services, approved XSD/WSDL, error handling, TLS/certificates, SOAP security, and any HTTP proxies. Behind a reverse proxy, verify the published WSDL `soap:address` has the right public URL rather than relying solely on `setTransformWsdlLocations(true)`.

### 5.3. Complete SOAP request

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2026-001</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

For mapping, the key is taken from the **payload root element inside the Body**: `{https://example.com/orders/v1}GetOrderRequest`. `soap:Envelope` and `soap:Body` belong to the SOAP protocol namespace, so they are **not** the QName compared against `@PayloadRoot`. `soap:Header` is not a source condition for this mapping either.

If the contract payload is `GetOrderRequest`, child fields such as `orderId` must be checked later by schema/business logic; `PayloadRootAnnotationMethodEndpointMapping` does not inspect the value `ORD-2026-001` to choose a method.

### 5.4. Response, QName, and JAXB classes

A valid response may look like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-2026-001</ord:orderId>
            <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

Marshalling `GetOrderResponse` is the responsibility of the **endpoint adapter/JAXB binding** after the service succeeds. Request mapping **does not inspect the response QName** to pick a method. Still, the response must conform to the XSD/WSDL and unmarshal properly on the client.

In modern Spring-WS, JAXB annotations reside in `jakarta.xml.bind.annotation.*`, while older JAXB 2.x code may use `javax.xml.bind.annotation.*`. Match XJC, JAXB API, and runtime to your Spring Framework/Spring-WS version; **using the wrong JAXB generation breaks binding, not `@PayloadRoot` matching conditions**.

## 6. How does PayloadRootAnnotationMethodEndpointMapping perform matching?

Look back at the request:

```xml
<soap:Body xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <m:GetOrderRequest xmlns:m="https://example.com/orders/v1">
        <m:orderId>ORD-2026-001</m:orderId>
    </m:GetOrderRequest>
</soap:Body>
```

Matching can be understood in **two distinct phases**.

### 6.1. Initialization phase: building the lookup table

1. Spring-WS infrastructure finds beans annotated with `@Endpoint` in the application context.
2. The mapping inspects methods annotated with `@PayloadRoot`.
3. For each method, the mapping constructs a QName key from `namespace` and `localPart`.
4. An internal lookup table links each QName to its corresponding endpoint method.
5. If two methods compete for the same QName key within the same mapping scope, resolve the duplicate design; never rely on "whichever method appears first" at random.

Conceptual example of the lookup table:

| Registered QName Key | Java Method |
| --- | --- |
| `{https://example.com/orders/v1}GetOrderRequest` | `OrderEndpoint#getOrder(...)` |
| `{https://example.com/orders/v1}CancelOrderRequest` | `OrderEndpoint#cancelOrder(...)` |
| `{https://example.com/customers/v1}FindCustomerRequest` | `CustomerEndpoint#findCustomer(...)` |

Consistency of the QName key matters more than Java class names. Renaming `getOrder` to `fetchOrder` can be a harmless internal refactor if `@PayloadRoot` and the wire contract remain intact.

### 6.2. Runtime phase: finding the endpoint by payload root

1. The servlet passes the received SOAP message into the dispatcher infrastructure.
2. The mapping reads the QName of the **root payload element inside the SOAP Body**.
3. The mapping looks up the matching QName key among registered methods.
4. If found, the result is an endpoint method for the adapter to invoke.
5. Interceptors/adapters perform subsequent steps, including validation and unmarshalling per configuration.

```mermaid
flowchart TD
    A["First Body payload element"] --> B["Extract QName {namespace}localPart"]
    B --> C{"Matching key for @PayloadRoot?"}
    C -->|Yes| D["MethodEndpoint selected"]
    C -->|No| E["No matching mapping in this component"]
    D --> F["Interceptors + adapter + endpoint logic"]
    E --> G["Dispatcher may check other mappings / handle endpoint not found"]
```

**Note:** If this mapping finds no endpoint, the dispatcher may still consult other configured `EndpointMapping` beans. The final HTTP/SOAP response when no mapping matches at all depends on the stack and error handling; never claim every case produces a single fixed HTTP status or SOAP Fault.

### 6.3. Mapping does not examine child data or Java types to decide

Two requests:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-001</ord:orderId>
</ord:GetOrderRequest>
```

and:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>UNKNOWN-ID</ord:orderId>
</ord:GetOrderRequest>
```

both reach the **same endpoint method** when general conditions hold. The `orderId` value does not affect the routing key; the service can return data or a business error after mapping completes.

Similarly, this request:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:unexpected>value</ord:unexpected>
</ord:GetOrderRequest>
```

has the **right root QName**, so it can still route to `getOrder`. However, the inner payload violates the XSD, and if schema validation or strict unmarshalling is enabled, it may be rejected **after endpoint selection**. **Matching a mapping does not mean the XML is valid against the contract.**

### 6.4. Requests with no payload root

An empty SOAP Body:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body/>
</soap:Envelope>
```

contains no business root element to match `@PayloadRoot`. A SOAP message with multiple direct child elements in the Body must also be evaluated against the binding/contract: this mechanism extracts the payload root as defined by the infrastructure, **not by searching for an arbitrary element at an arbitrary position**. With standard document/literal wrapped style, a single wrapper root per message body is the consistent design.

## 7. How is payload-root routing different from SOAPAction?

A common source of confusion is that one SOAP request can carry all of:

- The `<ord:GetOrderRequest>` element inside the **SOAP Body**.
- The HTTP `SOAPAction` header (common in SOAP 1.1).
- Potentially a `wsa:Action` header from **WS-Addressing**.

These are **not one single value**.

### 7.1. Comparing four mechanisms

| Data / Mechanism | Location | Who Uses It for Routing? | Notes |
| --- | --- | --- | --- |
| **Payload root QName** | Root element in SOAP Body | **`PayloadRootAnnotationMethodEndpointMapping`** | Key is `{namespace URI}localPart`. |
| **HTTP SOAPAction** | SOAP 1.1 HTTP header | Can be used by `SoapActionAnnotationMethodEndpointMapping` with `@SoapAction`. | Not a criterion of `@PayloadRoot`. |
| **WS-Addressing Action** | `wsa:Action` SOAP Header | Separate WS-Addressing endpoint mapping or policy handler if configured. | Does not automatically equal HTTP SOAPAction. |
| **Servlet URL path** | URL/HTTP routing | Servlet container selects `MessageDispatcherServlet`. | Multiple SOAP operations typically share one path. |

For SOAP 1.2, the action in the HTTP binding usually appears as a parameter on `Content-Type: application/soap+xml`, unlike SOAP 1.1's `SOAPAction` header. That **does not change `PayloadRootAnnotationMethodEndpointMapping`'s Body QName matching rule**.

### 7.2. SOAP 1.1 example with SOAPAction

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.com/orders/GetOrder"
```

Request Body:

```xml
<soap:Body xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
           xmlns:ord="https://example.com/orders/v1">
    <ord:GetOrderRequest>
        <ord:orderId>ORD-2026-001</ord:orderId>
    </ord:GetOrderRequest>
</soap:Body>
```

With **payload-root mapping**, the HTTP `SOAPAction` is not the matching key; the key is `{https://example.com/orders/v1}GetOrderRequest`.

If the `SOAPAction` sent is wrong while the Body root is right, payload-root mapping **can still find the endpoint**. That **does not prove the whole request is valid**: SOAP infrastructure, intermediaries, security policies, or another mapping may require a `SOAPAction` matching the WSDL/binding.

### 7.3. SoapActionAnnotationMethodEndpointMapping is a different mechanism

Spring-WS can also map by `SOAPAction` using the corresponding annotation:

```java
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@SoapAction("https://example.com/orders/GetOrder")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // Business logic and contract mapping.
    throw new UnsupportedOperationException("Routing example");
}
```

This is a **`@SoapAction` syntax example**, not a complete production method. A server may have multiple `EndpointMapping` strategies, so check their **priority order/configuration** if one SOAP message could match multiple mappings.

Do not assume:

- Changing `SOAPAction` automatically replaces `@PayloadRoot`.
- `@PayloadRoot` requires a `SOAPAction` with a matching name.
- Two different mapping types combine as a logical **AND** just because both exist.

In `MessageDispatcher`, endpoint mappings are alternative endpoint lookup strategies; which strategy wins and in what order depends on configuration, without automatically creating an "AND" between Body QName and `SOAPAction`. If a protocol requires **both values to agree**, enforce a policy/contract check explicitly rather than just registering two mappings.

### 7.4. When two operations share the same payload root

Suppose a WSDL has two operations that share the global element `ord:OrderCommand` and differ only by `SOAPAction`:

```text
Operation A: SOAPAction = /approve
Operation B: SOAPAction = /reject
Body root for both = {https://example.com/orders/v1}OrderCommand
```

**`PayloadRootAnnotationMethodEndpointMapping` lacks enough information** to distinguish A and B because both have the same QName key. You can:

1. Design **two distinct request roots** in document/literal wrapped style, e.g., `ApproveOrderRequest` and `RejectOrderRequest`; this is cleanest when you control the XSD.
2. Use mapping **by `SOAPAction`** or another appropriate mechanism, while verifying WSDL and message binding compatibility.
3. Create one endpoint for the shared root and branch in business logic based on a well-defined, validated command field, if that is the intentional contract.

Never place two `@PayloadRoot` methods with the **same QName** expecting the dispatcher to distinguish them by a `commandType` field inside the Body.

## 8. Duplicate QNames, multiple endpoints, and mapping order

### 8.1. Duplicate @PayloadRoot across two methods

Anti-pattern example:

```java
@Endpoint
public class FirstOrderEndpoint {
    @PayloadRoot(
        namespace = "https://example.com/orders/v1",
        localPart = "GetOrderRequest")
    public GetOrderResponse find(@RequestPayload GetOrderRequest request) {
        // ...
        return null;
    }
}

@Endpoint
public class SecondOrderEndpoint {
    @PayloadRoot(
        namespace = "https://example.com/orders/v1",
        localPart = "GetOrderRequest")
    public GetOrderResponse get(@RequestPayload GetOrderRequest request) {
        // ...
        return null;
    }
}
```

Both methods accept the same **QName** in the same mapping domain. This is a **configuration conflict**, not load balancing. Depending on implementation/version, registration may detect and fail on duplicate mappings. The right design is **one clear owner per QName** within a mapping strategy, delegating to other internal services as needed.

If the application has v1 and v2, use **different namespaces**, not just different class names:

```java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest")
public GetOrderResponseV1 getV1(
        @RequestPayload GetOrderRequestV1 request) {
    // ...
    return null;
}

@PayloadRoot(
    namespace = "https://example.com/orders/v2",
    localPart = "GetOrderRequest")
public GetOrderResponseV2 getV2(
        @RequestPayload GetOrderRequestV2 request) {
    // ...
    return null;
}
```

These two keys differ in namespace and can coexist. Returning `null` in the example only illustrates signatures; real implementations must return a valid payload or Fault per contract.

### 8.2. Multiple EndpointMappings registered together

An application might use:

- `PayloadRootAnnotationMethodEndpointMapping` for `@PayloadRoot` methods.
- `SoapActionAnnotationMethodEndpointMapping` for `@SoapAction` methods.
- Custom or XPath/QName-based mappings per integration needs.

When a message can be handled by multiple mappings, **mapping order in the dispatcher matters**. Spring-WS provides ordering/prioritization for `EndpointMapping` beans, but you should not memorize one default number from a specific version and treat it as an immutable guarantee across all projects.

A configuration should verify:

1. **Which mapping beans are actually created** at application startup?
2. **What input** does each mapping inspect to identify a request?
3. How is priority order configured?
4. If two mappings both produce an endpoint, **which strategy actually wins**?
5. Are interceptors attached to the **mapping actually being used**?

In Spring-WS, `@EnableWs` already activates default annotation mappings; do not manually register another `PayloadRootAnnotationMethodEndpointMapping` just to "enable" `@PayloadRoot`. When customizing deeply, watch out for duplicate mappings or unintended differences in interceptor chains.

### 8.3. One method handling multiple QNames

In Spring-WS versions that support multiple `@PayloadRoot` declarations on one method (e.g., via the `@PayloadRoots` container annotation), this can handle different root payloads when they **genuinely share semantics and an adapter-supported input type**.

However:

- Do not assume a method accepting `GetOrderRequestV1` will automatically accept `GetOrderRequestV2` just because both are mapped.
- JAXB types, namespaces, and schemas for each version must be handled explicitly.
- When two contracts differ significantly, **two separate endpoint methods** are usually easier to test, maintain, and version.
- Verify annotation support in the specific Spring-WS version your project uses.

Adding another mapping only adds a **routing key**; it does not auto-generate a mapper from JAXB v1 to JAXB v2.

## 9. Role of WSDL/XSD in contract-first routing

**XSD** defines valid payload QNames; **WSDL** describes how messages carrying those QNames participate in an operation. However, `PayloadRootAnnotationMethodEndpointMapping` does not parse the WSDL on every SOAP request to select a method.

```text
Design/build-time:
XSD → global element QNames → JAXB/XJC
    → WSDL operation messages/binding
    → @PayloadRoot written using the published request QName

Runtime:
SOAP Body root QName → PayloadRootAnnotationMethodEndpointMapping
                     → endpoint method → adapter/JAXB → application service
```

### 9.1. WSDL operation name is not necessarily the root name

For example, a WSDL operation is named `getOrder`, while the body message root element is `ord:GetOrderRequest`. `@PayloadRoot` must use **`GetOrderRequest`**, not `getOrder`, unless the XSD truly declares the root as `getOrder`.

Do not infer the root from:

- Java method name.
- WSDL `portType` name.
- Spring bean name.
- Servlet URL.
- `SOAPAction` value.

In **document/literal bare** style especially, the global element name may differ from the operation name. Always take the QName from the **approved XSD/WSDL** and actual SOAP payloads.

### 9.2. XSD validation is not routing

`PayloadValidatingInterceptor` can validate the body after the endpoint is found:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapValidationConfiguration implements WsConfigurer {
    private final PayloadValidatingInterceptor validator;

    public SoapValidationConfiguration(
            PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Bean
    public static PayloadValidatingInterceptor payloadValidator(
            XsdSchema ordersSchema) {
        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(false);
        return interceptor;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }

    @Override
    public void addArgumentResolvers(
            List<MethodArgumentResolver> resolvers) {
        // No argument resolvers added in this example.
    }

    @Override
    public void addReturnValueHandlers(
            List<MethodReturnValueHandler> handlers) {
        // No return value handlers added in this example.
    }
}
```

**Version and lifecycle note:** this example reuses the `XsdSchema ordersSchema` bean declared in section 5, configures the validator via `setXsdSchema(...)`, and lets Spring manage bean initialization. The `@Bean` factory method is declared `static` to avoid circular initialization when the `@Configuration` class injects an interceptor it defines itself. The two unused callbacks have empty implementations for Spring-WS 4.0.x compatibility; from 4.1+ `WsConfigurer` provides default methods so they can be omitted. This only registers a schema validator; it does not enable SOAP Header checks or identity authentication.

**Order of responsibilities** to remember:

1. Mapping finds the endpoint by QName.
2. Registered interceptors can check XSD, security, and tracing before the endpoint.
3. Adapter/binding converts XML into parameter types and invokes the method.
4. Business service checks permissions and domain logic.

If the **root QName matches no endpoint**, an interceptor attached to that endpoint mapping may **not be invoked**, because no endpoint was selected. Keep early XML checks, transport protection, and monitoring of unmapped messages separate from the assumption that "every request passes through the validation interceptor."

### 9.3. WSDL and generated clients

When publishing a new namespace, do not only edit `@PayloadRoot`. Clients generated from the old WSDL/JAXB still send the old version's QName. For a safe transition:

- Keep the v1 endpoint running for a published support window.
- Publish v2 under a new namespace/QName when changes are breaking.
- Build separate v1/v2 mappers between wire models and the application/domain model.
- Keep old XML fixtures to detect unintended namespace or element-order changes.
- Test .NET, JAXB, and legacy WSDL clients before retiring v1.

**Stable routing does not mean a stable contract:** if the endpoint still matches the root while the server changes an enum or drops a required field, old clients can still fail when unmarshalling the response.

## 10. Routing, SOAP Faults, XML security, and access control

When exposing a SOAP service to partners, a request with the right QName may still be an **unauthorized request**, contain unsafe XML, or violate the contract. Those concerns belong to **different layers** from endpoint selection.

### 10.1. Routing is not authentication or authorization

Consider the request:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-PRIVATE-001</ord:orderId>
</ord:GetOrderRequest>
```

It has the same root QName as a valid request. Mapping can route it to `getOrder`, yet the application must still verify:

- Who is the caller, based on an **authenticated** identity?
- Is the caller allowed to view order `ORD-PRIVATE-001`?
- Is the order ID valid against the XSD and business rules?
- Does the request satisfy signature, timestamp, and SOAP Header security policies?
- Are rate, size, and XML depth limits enforced to prevent denial of service?

Never treat a `clientId` header or an `ownerAccountId` field in the Body as proof of access rights. `@PayloadRoot` provides zero tenant isolation.

### 10.2. Separation of protection responsibilities

| Control | Appropriate Layer | Relation to Payload-Root Mapping |
| --- | --- | --- |
| TLS, server certificates, mTLS | HTTP container/gateway/proxy | Secures transport before mapping occurs. |
| Payload limits and XML parser | Transport and XML parsing | Can reject requests before QName extraction. |
| WS-Security tokens, signatures, timestamps | Appropriate security processing/interceptor | Enforces SOAP Header policy; mapping neither reads nor trusts these values. |
| XSD validation | Schema validator/`PayloadValidatingInterceptor` | Root is routed first; field constraints are checked separately. |
| Resource authorization | Identity-aware application service/repository | Runs after endpoint selection; never infer permissions from QName. |
| Public SOAP Faults | Exception/fault resolvers and security policy | Distinguishes mapping, request, security, and server errors. |
| Auditing, tracing, logging | Interceptors, application services, gateway | Log only necessary metadata; avoid exposing tokens or PII. |

WS-Security is commonly integrated with WSS4J-backed interceptors configured with certificates, tokens, and trust stores. **Registering an interceptor alone does not prove security is active**; explicitly test rejection of bad signatures, expired timestamps, and unauthorized identities.

### 10.3. SOAP Faults vs. "no endpoint mapping"

The following situations have different outcomes:

| Failure | Can Mapping Match? | Expected Handling |
| --- | --- | --- |
| Wrong root namespace | **No** for current `@PayloadRoot`. | Dispatcher may try other mappings; if none match, reports no endpoint found per config. |
| Right root, missing `orderId` | **Yes**. | Validation/binding or business logic handles the error; may return SOAP Fault per policy. |
| Right root, order does not exist | **Yes**. | Application service decides between published Fault or business response. |
| Right root, invalid WS-Security signature | Endpoint may be selected, then blocked by security. | Rejected per policy before business logic runs; leaks no secrets. |
| Unrecognized mandatory SOAP Header | May fail at SOAP layer before/after routing per policy. | SOAP `MustUnderstand` Fault per protocol. |
| Wrong SOAP Envelope version | May fail before payload root extraction. | SOAP `VersionMismatch` Fault or protocol error. |
| Malformed XML | May fail before endpoint mapping. | Parser/protocol error, not "missing `@PayloadRoot`." |

Do not assert that **one** HTTP status or SOAP Fault is produced for **every** unmatched request. Exact behavior depends on Spring-WS version, message factory, resolvers, transport, and other mappings. Integration tests should verify the error contract clients actually observe.

### 10.4. Interceptors only run within their attached scope

An `EndpointInterceptor` added to `PayloadRootAnnotationMethodEndpointMapping` handles messages dispatched through that mapping chain. If a request matches no QName, do not rely on that interceptor to enforce logging, quotas, or authentication for **all HTTP requests**.

Controls that must apply before routing (TLS, size limits, parser hardening, and sometimes HTTP auth) belong at the **appropriate outer layer**. SOAP message-level security must be verified wherever protected data is accepted; never treat a valid QName as a signal that a request is trusted.

## 11. Testing PayloadRootAnnotationMethodEndpointMapping

An endpoint can pass plain Java unit tests while failing against real XML requests. You must test **SOAP Body QNames** rather than only calling `orderEndpoint.getOrder(request)` directly.

### 11.1. Matching test matrix

Suppose the endpoint declares:

```java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest")
```

Test cases:

| Case | Request Body Root | Expected Outcome |
| --- | --- | --- |
| A | `<ord:GetOrderRequest>` with right namespace | Selects `getOrder`. |
| B | `<x:GetOrderRequest>` with different prefix, right namespace | Still selects `getOrder`. |
| C | `<GetOrderRequest xmlns="https://example.com/orders/v1">` | Still selects `getOrder`. |
| D | `<GetOrderRequest>` with no namespace declared | Does not match `v1` mapping. |
| E | `<ord:getOrderRequest>` wrong casing | Does not match mapping. |
| F | `<ord:GetOrderRequest>` with URI `.../v1/` instead of `.../v1` | Does not match mapping. |
| G | Root `ProcessMessage`, containing `GetOrderRequest` inside | Does not match `GetOrderRequest`. |
| H | `GetOrderRequest` right root but missing `orderId` | Routing may match; validation must fail if enabled. |
| I | `CancelOrderRequest` right namespace | Selects cancel method if registered. |
| J | Body has no payload element | No QName to match. |
| K | `SOAPAction` changes while Body root stays the same | Payload-root mapping still uses Body QName; another policy may reject. |
| L | `GetOrderRequest` in `v2` namespace | Matches only if a separate `v2` mapping exists. |

Also test **a request with different namespaces on child elements**: child namespaces do not alter the root namespace. For instance, `orderId` with a different prefix may still route because the root matches, while Body schema validation may reject it.

### 11.2. MockWebServiceClient testing mapping and response

Spring-WS provides `MockWebServiceClient` to send payloads directly through the dispatcher infrastructure in a Spring test context. Assuming the context already has `@EnableWs`, `@Endpoint` beans, JAXB adapters, and a mocked `OrderQueryService`:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

// Example body of an integration test, not a complete JUnit class.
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

This is **illustrative test code** that needs to live inside a JUnit class with properly initialized `ApplicationContext`/mock services, return data, and binding beans. It runs without a real HTTP server, verifying mappings, interceptors, and adapters in context, but does not prove servlet URLs, TLS, or proxies work.

### 11.3. Testing right QName with invalid content

Send the request:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1"/>
```

`orderId` is required in the XSD from section 5. When `PayloadValidatingInterceptor` is properly enabled and registered, this request must be **rejected for schema violation** before the lookup service runs.

Verify specifically:

1. The root QName **still matches** `@PayloadRoot`.
2. Validation actually executes, rather than an XSD file merely sitting in the project.
3. The application service is **never invoked** when schema/security blocks the request.
4. The SOAP Fault or error observed by the client follows policy and leaks no internal details.

A test that only checks "was an endpoint found" without checking XSD does not prove the contract is enforced.

### 11.4. Testing wrong namespace

Try:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v2">
    <ord:orderId>ORD-2026-001</ord:orderId>
</ord:GetOrderRequest>
```

Suppose the server only has the v1 mapping. Verify that **`getOrder` v1 is not called**, and check how the server reports the error when no mapping matches. Do not modify the v1 XSD to silently accept the v2 namespace as an undocumented variant.

### 11.5. Testing multiple mappings and SOAPAction

When an application registers both `@SoapAction` and `@PayloadRoot`, test all four combinations:

| Body QName | SOAPAction | Goal |
| --- | --- | --- |
| Valid | Valid | Confirm expected endpoint and response. |
| Valid | Invalid | Determine whether mapping order/policy rejects it. |
| Invalid | Valid | Determine whether `SoapActionAnnotationMethodEndpointMapping` picks another endpoint. |
| Invalid | Invalid | Confirm no unintended business logic executes. |

If both Body QName and `SOAPAction` are used for **security or mandatory business rules**, add an explicit consistency check rather than assuming Spring-WS combines both annotations as an AND condition.

### 11.6. HTTP and WSDL tests beyond MockWebServiceClient

A production test suite needs additional checks over real HTTP:

- Does `GET /ws/orders.wsdl` return a WSDL with the right namespaces, elements/messages, and service location?
- Does `POST /ws` reach `MessageDispatcherServlet` with SOAP 1.1/1.2 requests per contract?
- Are HTTP `Content-Type`, `SOAPAction`, and SOAP Envelope compatible with the WSDL/binding?
- Are TLS/mTLS, reverse proxy, truststores, hostname verification, and forwarded headers working?
- Do clients generated from the older WSDL emit the same QName the server currently accepts?
- Do schema validation, WS-Security, and SOAP Faults work on real wire requests?

In particular, keep **XML fixtures** of released versions to catch Java refactors or JAXB/Spring-WS upgrades that change payload namespaces.

## 12. Diagnosing "No endpoint mapping found" errors

This is the most common error category when learning `PayloadRootAnnotationMethodEndpointMapping`. Separate causes across **HTTP transport**, **SOAP parsing**, **annotation registration**, **QName matching**, and **JAXB binding**.

### 12.1. Troubleshooting table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| HTTP 404 right at `/ws` | Wrong servlet mapping or proxy forwarding wrong URL. | Inspect `MessageDispatcherServlet` and URL pattern before checking `@PayloadRoot`. |
| WSDL loads but POST does not reach endpoint | WSDL URL differs from SOAP servlet path/config, wrong SOAP version, or bad HTTP request. | Check actual POST URL, HTTP method, content type, and Envelope. |
| "No endpoint mapping found" | Root QName matches no mapping or endpoint is not registered. | Inspect full payload root QName and actual `@Endpoint` beans. |
| Request has `GetOrderRequest` yet skips `getOrder` | Different namespace URI, different wrapper root, or wrong casing. | Log QName safely as `{URI}localName`. |
| Method has `@PayloadRoot` but is ignored | Class lacks `@Endpoint`, outside component scan, missing `@EnableWs`, or bean not created. | Inspect Spring context and SOAP infrastructure setup. |
| Endpoint runs but JAXB fails | Mapping matched, but schema/JAXB context, `@XmlRootElement`, or `JAXBElement` is wrong. | Inspect endpoint adapter and root JAXB classes. |
| Right root with invalid field types still enters service | Schema validation disabled or not attached to chain. | Register `PayloadValidatingInterceptor` and test schema-invalid XML. |
| Two endpoints claim one QName | Duplicate `@PayloadRoot` metadata or multiple mappings. | Maintain one clear mapping per QName; avoid relying on accidental order. |
| `SOAPAction` right but endpoint does not match | Using payload-root mapping while Body QName is wrong. | Distinguish `SOAPAction`-based mapping from Body-based mapping. |
| Occurs only after client upgrades | v1/v2 XSD/WSDL namespaces diverged or client generated code from different schema. | Compare wire request XML against the published contract. |
| SOAP Fault occurs before endpoint logs | Parser, SOAP version, WS-Security, or middleware blocked before business method. | Diagnose the right layer; do not tweak `@PayloadRoot` to fix security errors. |
| HTTP request with right `SOAPAction` gets 401/403 | TLS/HTTP auth/policy requirements unmet. | Check gateway/container/security; QName mapping does not grant permissions. |

### 12.2. Root-cause diagnostic flow

```mermaid
flowchart TD
    A["SOAP request does not reach expected method"] --> B{"Reaches MessageDispatcherServlet?"}
    B -->|No| C["Fix URL, proxy, servlet mapping, HTTP/TLS"]
    B -->|Yes| D{"Envelope/Body parses cleanly?"}
    D -->|No| E["Check XML, SOAP 1.1/1.2, parser, security"]
    D -->|Yes| F["Extract Body root QName"]
    F --> G{"Matching @Endpoint / @PayloadRoot registered?"}
    G -->|No| H["Check @EnableWs, component scan, beans, annotations"]
    G -->|Yes| I{"Namespace URI + localPart match?"}
    I -->|No| J["Fix client XML or mapping per XSD/WSDL"]
    I -->|Yes| K{"Interceptor blocks or adapter fails?"}
    K -->|Yes| L["Check XSD validation, JAXB, WS-Security, Faults"]
    K -->|No| M["Check application service and response"]
```

### 12.3. Logging QNames properly

When debugging, inspect the **namespace URI + localPart** of the payload root, e.g.:

```text
Expected: {https://example.com/orders/v1}GetOrderRequest
Actual:   {https://example.com/orders/v2}GetOrderRequest
```

This single line can pinpoint the cause without logging the entire SOAP message. Logging enough metadata—QName, endpoint mapping name, mapping outcome, trace ID, and public error code—is far safer than dumping full XML containing personal data or WS-Security tokens.

Never allow user-supplied strings of unbounded length directly into metric labels or log fields; enforce size limits and sanitization on observability data.

## 13. Integration scenario: two clients call GetOrder, one fails

An enterprise publishes the `GetOrder` SOAP operation to two partners. Both share the endpoint `https://api.example.com/ws`.

Partner A sends:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-001</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Partner B sends:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="https://example.com/orders/v1/">
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-001</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Partner B insists they "only changed the prefix from `ord` to `o`," but in reality the URI also changed from `.../v1` to `.../v1/`. The two URI strings differ, producing two different QNames:

```text
Partner A: {https://example.com/orders/v1}GetOrderRequest
Partner B: {https://example.com/orders/v1/}GetOrderRequest
```

### 13.1. Root-cause analysis

`PayloadRootAnnotationMethodEndpointMapping` registers the method:

```java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest")
```

It matches Partner A and **does not match Partner B**. Changing the `ord`/`o` prefix does not matter, whereas the trailing slash in the namespace does.

### 13.2. The proper fix

If the published XSD/WSDL specifies the namespace **without a trailing `/`**, Partner B must fix how they generate/send XML to follow the contract. The server team **must not change `@PayloadRoot` to the wrong URI** just to fix one client, as that would break Partner A.

If the business intentionally wants to support both namespaces during a migration window, make a deliberate compatibility decision:

- Assess impact on the public XSD/WSDL and other clients.
- If genuinely supporting both QNames, register two clearly owned mappings; account for mappers/JAXB bindings and schema validation per namespace.
- If the new namespace represents a v2 contract, define a separate v2 operation/endpoint instead of silently treating both namespaces as identical.
- Maintain tests for both A and B, especially legacy systems not yet upgraded.

**Do not use `SOAPAction` to mask namespace bugs:** Partner B might send a valid HTTP `SOAPAction` while their Body root violates the contract; payload-QName routing still cannot match it.

## 14. Common misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "`@PayloadRoot` checks the Java method name." | It maps by the QName of the SOAP Body's root element. |
| "The XML prefix must match the prefix in the XSD." | Prefixes are arbitrary; namespace URI + local name determine the QName. |
| "Matching the local name alone is enough." | The namespace must also match exactly, including `http`/`https` and trailing `/`. |
| "A valid `SOAPAction` guarantees the `@PayloadRoot` method runs." | `SOAPAction` is separate data; this mapping uses the Body root. |
| "The SOAP Header holds the operation code, so `@PayloadRoot` routes by Header." | This mapping does not use Headers as keys. |
| "HTTP URL `/ws/getOrder` determines the method." | With this mapping, the servlet URL only selects the entry point; the method is chosen by QName. |
| "A request with `GetOrderRequest` anywhere inside matches." | It must be the payload root inside the Body, not a nested child node. |
| "`@Endpoint` means every method is a SOAP operation." | Methods must have the proper annotation/mapping to be registered. |
| "`@PayloadRoot` automatically configures JAXB and XSD validation." | Those belong to adapters, bindings, and interceptors. |
| "If a request reaches the right method, the caller is authenticated." | A QName is no proof of identity or authorization. |
| "Two methods with the same `@PayloadRoot` are chosen by inner field values." | Duplicate QNames conflict; use one owner or a deliberate routing mechanism. |
| "Changing namespace v1 to v2 is like renaming a Java package." | Changing namespaces can break the XML wire contract and existing clients. |
| "Declaring `PayloadValidatingInterceptor` validates all XML." | It must be registered on the active chain; parser errors and unmapped messages can occur outside it. |
| "'No endpoint mapping found' always returns HTTP 404." | Final output depends on servlet/dispatcher/error handling; verify against real config. |
| "An endpoint passing Java unit tests has working SOAP routing." | Send real XML via `MockWebServiceClient` and test over HTTP before deploying. |

## 15. Endpoint mapping design and operations checklist

- [ ] The SOAP service has a **contract-first** XSD/WSDL with consistently published request global elements.
- [ ] `@Endpoint` beans are picked up by Spring component scan in the right context.
- [ ] `@EnableWs` or equivalent annotation endpoint mapping infrastructure is enabled once per architecture.
- [ ] `MessageDispatcherServlet` has the exact URL pattern and clients target the right HTTP endpoint.
- [ ] Every `@PayloadRoot` method's **namespace URI and localPart** match the SOAP Body root QName exactly.
- [ ] Requests are not matched by XML prefix, Java method name, URL path, or `SOAPAction` when using payload-root mapping.
- [ ] No two methods claim the same QName within the same mapping without an explicit resolution mechanism.
- [ ] Clear rules govern priority order and overlap when multiple `EndpointMapping` beans coexist.
- [ ] XSD validation is configured and tested separately; a matching root QName does not mask invalid payloads.
- [ ] JAXB/XJC, endpoint adapters, and `@RequestPayload`/`@ResponsePayload` support all generated types.
- [ ] SOAP Headers/WS-Security, TLS/certificates, and access control are enforced at the proper layers, never inferred from QNames.
- [ ] SOAP Faults or error responses when no mapping matches are verified with real clients.
- [ ] Tests cover right/wrong namespaces, prefix changes, missing namespaces, wrong casing, Body root wrappers, and mismatched `SOAPAction`.
- [ ] Each contract version v1/v2 has explicit QNames, mappings, and compatibility policies.
- [ ] Legacy clients are tested whenever WSDL/XSD or mapping configs change.
- [ ] Diagnostic logs capture QName and trace IDs without dumping sensitive payloads or tokens.
- [ ] HTTP/TLS/proxy tests run alongside `MockWebServiceClient` before release.

## 16. Self-check questions

1. Which part of a SOAP message does `PayloadRootAnnotationMethodEndpointMapping` use to select an `@Endpoint` method?
2. How does `{https://example.com/orders/v1}GetOrderRequest` differ from `{https://example.com/orders/v1/}GetOrderRequest`?
3. When a client changes prefix `ord` to `x` while keeping the same namespace URI, does the selected method change? Why?
4. If a `GetOrderRequest` element sits inside a `ProcessMessage` root, will a method annotated with `@PayloadRoot(localPart="GetOrderRequest")` be invoked?
5. Distinguish `@Endpoint`, `@PayloadRoot`, `@RequestPayload`, and `@ResponsePayload`.
6. Why can a request route successfully yet fail during JAXB unmarshalling or XSD validation?
7. If `SOAPAction` says `GetOrder` while the SOAP Body root is `CancelOrderRequest`, which value does `PayloadRootAnnotationMethodEndpointMapping` rely on? What else must be checked regarding policy?
8. When two methods share `@PayloadRoot(namespace, localPart)`, why shouldn't they be treated as Java overloads chosen by parameter signature?
9. Does `PayloadValidatingInterceptor` attached to a mapping guarantee validation of requests lacking a valid root QName? Which controls belong before routing?
10. When a server migrates from namespace `.../v1` to `.../v2`, which client/server artifacts must be reviewed?
11. Why does a SOAP Fault from XSD validation differ from "no endpoint mapping found" and from a business authorization failure?
12. If a `MockWebServiceClient` test passes, what additional tests are needed to confirm WSDL URLs, HTTPS, and certificates work in a real environment?

## 17. Practice exercise

Design an order lookup and cancellation service with two operations:

```text
{https://example.com/orders/v1}GetOrderRequest
{https://example.com/orders/v1}CancelOrderRequest
```

**Implementation requirements:**

1. Write an XSD with all four global elements `GetOrderRequest`, `GetOrderResponse`, `CancelOrderRequest`, and `CancelOrderResponse`, using a reusable public ID simple type.
2. Generate JAXB classes with a pinned XJC tool version and organize `OrderEndpoint` with two separate `@PayloadRoot` methods.
3. Configure `@EnableWs`, the `/ws/*` servlet, `DefaultWsdl11Definition`, and the XSD bean.
4. Create `PayloadValidatingInterceptor` and register it via `WsConfigurer`, without skipping WS-Security if required by the contract.
5. Write `MockWebServiceClient` tests for both QNames and verify the right application service is called.
6. Test a request with a different prefix but the same namespace: verify it still routes.
7. Test a namespaceless root and a `v2` namespace root: ensure the `v1` endpoint is not mistakenly called.
8. Test a request with the right root but missing `orderId`: ensure validation fails before business processing.
9. Test an HTTP `SOAPAction` inconsistent with the Body QName and document which mapping/policy handles it.
10. Build a results table listing actual QName, selected endpoint, Fault/response outcome, and impact on legacy clients.

**Acceptance criteria:** One request QName maps clearly to one endpoint method; schema-invalid data and unauthorized access are blocked at the right layers; the server returns contract-compliant SOAP responses/Faults without accidentally breaking existing v1 clients.

**Key takeaway:** `PayloadRootAnnotationMethodEndpointMapping` is the bridge between the **SOAP Body's root XML element** and the **Java `@Endpoint` method** annotated with `@PayloadRoot`. The decisive matching condition is **QName = namespace URI + localPart**, not prefixes, `SOAPAction`, Headers, URLs, or method names. For a Spring Web Services service to run reliably, combine routing with contract-first XSD/WSDL, JAXB binding, interceptors, SOAP Faults, XML security, WS-Security, certificates, and compatibility testing using real XML messages.
