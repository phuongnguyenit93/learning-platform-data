# Static WSDL vs. WSDL Generated from XSD

## 1. Why Are There Two Ways to Publish WSDL?

An order management SOAP service has a `GetOrder` operation. To integrate, partners need to know the request/response messages, XSD structure, SOAP binding, action, endpoint address, and compatibility rules. That information is described by **WSDL** (*Web Services Description Language*).

In **Spring Web Services (Spring-WS)** developed using a **contract-first** approach, there are two common ways to publish WSDL 1.1:

1. **Static WSDL**: the development team maintains a `.wsdl` file, and Spring-WS publishes that resource using `SimpleWsdl11Definition`.
2. **WSDL generated from XSD**: the development team keeps the XSD as the data contract, while `DefaultWsdl11Definition` creates the WSDL based on global elements and Spring-WS configuration.

Both approaches still require a real Java endpoint, request mapping, JAXB, SOAP client configuration, and testing. The main difference is **who defines and controls the structure of the published WSDL**.

This lesson sits in the **Reading and Publishing WSDL** chapter of module `SPRING_WEB_SERVICES`. The knowledge also connects to XSD/WSDL design, JAXB mapping, `@PayloadRoot`, SOAP Faults, interceptors, XML security, WS-Security, certificates, and inter-enterprise compatibility testing. Those runtime components must match the contract that partners actually download.

### Objectives

- Accurately read the roles of `types`, `message`, `portType`, `binding`, and `service` in WSDL 1.1.
- Distinguish the contract source of a static WSDL vs. a WSDL generated from XSD by Spring-WS.
- Configure `SimpleWsdl11Definition`, `DefaultWsdl11Definition`, and `MessageDispatcherServlet`.
- Distinguish the WSDL document download URL from the SOAP request submission URL.
- Detect drift between XSD, the published WSDL, and the running SOAP endpoint.
- Choose a strategy suited to versioning and interoperability requirements.

## 2. Reading WSDL 1.1 Across Five Components

```mermaid
flowchart TD
    X["XSD and business data"] --> T["wsdl:types"]
    T --> M["wsdl:message"]
    M --> P["wsdl:portType: logical operations"]
    P --> B["wsdl:binding: SOAP + transport"]
    B --> S["wsdl:service / port: endpoint address"]
    S --> C["SOAP client sends request"]
```

| Component | Description | Order Example |
| --- | --- | --- |
| `wsdl:types` | Message data types, typically XML Schema | Global elements `GetOrderRequest` / `GetOrderResponse` |
| `wsdl:message` | Collection of parts for input/output/fault messages | `GetOrderInput` referencing the request element |
| `wsdl:portType` | Abstract operations | `GetOrder` with input and output |
| `wsdl:binding` | Attaches portType to protocol/transport and encoding | SOAP 1.1 document/literal over HTTP |
| `wsdl:service` / `wsdl:port` | Access address for a binding | `http://localhost:8080/ws` |

WSDL is a **contract description**, not a SOAP message sent over the network. An actual SOAP message has `Envelope`, `Body`, and XML payload; WSDL merely tells clients how to construct and send them.

### 2.1. Very Easily Confused URIs

| URI | Role |
| --- | --- |
| `http://schemas.xmlsoap.org/wsdl/` | WSDL 1.1 namespace such as `wsdl:definitions` |
| `http://schemas.xmlsoap.org/wsdl/soap/` | SOAP 1.1 extension namespace inside WSDL such as `soap:binding` |
| `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 Envelope namespace during communication |
| `http://schemas.xmlsoap.org/soap/http` | SOAP 1.1 HTTP transport binding identifier |
| `urn:example:orders:v1` | Business namespace of the order contract |
| `http://localhost:8080/ws` | Endpoint HTTP URL in local examples |

The value `transport="http://schemas.xmlsoap.org/soap/http"` is **not** the URL for sending SOAP requests. The endpoint URL is declared via `soap:address location="..."` and may also be overridden on the client at runtime.

## 3. Shared XSD for Both Static and Generated WSDL

To compare, both approaches will expose the same `GetOrder` operation with:

- Request: `{urn:example:orders:v1}GetOrderRequest`, containing field `orderId`.
- Response: `{urn:example:orders:v1}GetOrderResponse`, containing `orderId` and `status`.
- Example SOAP binding: SOAP 1.1, document/literal, HTTP.

Suppose the XSD is stored at `src/main/resources/xsd/orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="CREATED"/>
            <xs:enumeration value="SHIPPED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="status" type="tns:OrderStatusType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="tns:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="tns:GetOrderResponseType"/>
</xs:schema>
```

The two `xs:element` declarations at the end are **global elements**. They define the QNames of payload roots, while `GetOrderRequestType` and `GetOrderResponseType` describe content structure. A document/literal WSDL using `wsdl:part element="tns:GetOrderRequest"` references the **element**, not the type name `GetOrderRequestType`.

Examples of schema-valid XML instances:

```xml
<GetOrderRequest xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

```xml
<GetOrderResponse xmlns="urn:example:orders:v1">
    <orderId>ORD-100</orderId>
    <status>CREATED</status>
</GetOrderResponse>
```

In both publishing approaches, **XSD describes data, while WSDL adds operations, SOAP binding, and endpoint address**. XSD does not contain enough information to know which HTTP URL must be called.

## 4. Approach A: Static WSDL

### 4.1. Idea and Characteristics

With a **static WSDL**, the development team actively writes/reviews a `.wsdl` file, tracks it in source control, and uses Spring-WS to publish it. This fits when exact control over operation names, actions, bindings, port/service names, and partner-agreed artifacts is required.

Benefits: direct control over **every detail of the WSDL**, easy to review/diff and release an approved contract. Responsibility: keeping WSDL, XSD, and Java endpoint behavior synchronized manually or via automated testing.

### 4.2. Complete Static WSDL Example

Suppose `src/main/resources/wsdl/orders.wsdl` is stored. To keep the example self-contained, the schema is embedded directly inside `wsdl:types`. Its content matches the XSD in section 3.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="urn:example:orders:v1"
    name="OrdersService"
    targetNamespace="urn:example:orders:v1">

    <wsdl:types>
        <xs:schema
            xmlns:xs="http://www.w3.org/2001/XMLSchema"
            xmlns:tns="urn:example:orders:v1"
            targetNamespace="urn:example:orders:v1"
            elementFormDefault="qualified">

            <xs:simpleType name="OrderStatusType">
                <xs:restriction base="xs:string">
                    <xs:enumeration value="CREATED"/>
                    <xs:enumeration value="SHIPPED"/>
                    <xs:enumeration value="CANCELLED"/>
                </xs:restriction>
            </xs:simpleType>

            <xs:complexType name="GetOrderRequestType">
                <xs:sequence>
                    <xs:element name="orderId" type="xs:string"/>
                </xs:sequence>
            </xs:complexType>

            <xs:complexType name="GetOrderResponseType">
                <xs:sequence>
                    <xs:element name="orderId" type="xs:string"/>
                    <xs:element name="status"
                                type="tns:OrderStatusType"/>
                </xs:sequence>
            </xs:complexType>

            <xs:element name="GetOrderRequest"
                        type="tns:GetOrderRequestType"/>
            <xs:element name="GetOrderResponse"
                        type="tns:GetOrderResponseType"/>
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="GetOrderInput">
        <wsdl:part name="parameters"
                   element="tns:GetOrderRequest"/>
    </wsdl:message>

    <wsdl:message name="GetOrderOutput">
        <wsdl:part name="parameters"
                   element="tns:GetOrderResponse"/>
    </wsdl:message>

    <wsdl:portType name="OrdersPortType">
        <wsdl:operation name="GetOrder">
            <wsdl:input message="tns:GetOrderInput"/>
            <wsdl:output message="tns:GetOrderOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="OrdersSoap11Binding"
                  type="tns:OrdersPortType">
        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetOrder">
            <soap:operation
                soapAction="urn:example:orders:v1:GetOrder"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrdersService">
        <wsdl:port name="OrdersSoap11Port"
                   binding="tns:OrdersSoap11Binding">
            <soap:address location="http://localhost:8080/ws"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

| WSDL Configuration | Meaning |
| --- | --- |
| `wsdl:definitions/@targetNamespace` | Namespace of WSDL components |
| `xs:schema/@targetNamespace` | Namespace of XSD elements/types |
| `wsdl:part element="tns:GetOrderRequest"` | QName of the request payload element |
| `wsdl:operation name="GetOrder"` | Operation name on the abstract interface |
| `soap:binding style="document"` | SOAP body described by document schema |
| `soap:body use="literal"` | Body content per XML Schema, without SOAP encoding |
| `soap:operation/@soapAction` | Action declared for SOAP 1.1 HTTP binding |
| `soap:address/@location` | SOAP endpoint URL in the illustrative environment |

The WSDL above is **self-contained** because the XSD is embedded inline. If a real project also keeps a standalone `orders.xsd` file for JAXB generation, ensure the two schema copies do not drift apart.

### 4.3. Separating XSD from Static WSDL

To avoid duplicating the schema, a static WSDL can use `xs:import` inside `wsdl:types`:

```xml
<wsdl:types>
    <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
        <xs:import namespace="urn:example:orders:v1"
                   schemaLocation="orders.xsd"/>
    </xs:schema>
</wsdl:types>
```

This is a **replacement fragment for `wsdl:types`**, not a complete WSDL. In this setup, clients must also be able to download `orders.xsd` relative to the WSDL URL. Ensure the XSD is published and test imports; having `orders.xsd` on the classpath alone does not prove the XSD URL seen by clients works.

### 4.4. Publishing the File with `SimpleWsdl11Definition`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Configuration
public class StaticOrdersWsdlConfig {

    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        SimpleWsdl11Definition definition =
            new SimpleWsdl11Definition();
        definition.setWsdl(
            new ClassPathResource("wsdl/orders.wsdl")
        );
        return definition;
    }
}
```

When `MessageDispatcherServlet` is registered under `/ws/*`, the bean name `orders` publishes the WSDL at:

```text
GET http://localhost:8080/ws/orders.wsdl
```

Spring-WS only serves the WSDL resource; it **does not generate a `GetOrder` method** from the WSDL. Java endpoints, JAXB bindings, and business logic still need to be implemented.

## 5. Approach B: Generating WSDL from XSD

### 5.1. WSDL Generation Mechanism

`DefaultWsdl11Definition` takes an XSD and configuration parameters to build a corresponding WSDL 1.1. When global elements are named using suffixes, Spring-WS can infer operations:

```text
GetOrderRequest  --> Operation GetOrder: input
GetOrderResponse --> Operation GetOrder: output
```

This is a **naming convention**, not operation metadata inherently present in XSD. If an XSD only declares a `GetOrderRequestType` complex type without a global element `GetOrderRequest`, the generator lacks the expected request element to infer the operation.

```mermaid
flowchart TD
    X["XSD: GetOrderRequest / GetOrderResponse"] --> G["DefaultWsdl11Definition"]
    P["portTypeName, locationUri, targetNamespace, suffix"] --> G
    G --> W["WSDL 1.1 generated from XSD and config"]
    W --> U["GET /ws/orders.wsdl"]
```

The term **dynamic WSDL** in Spring-WS generally refers to **generating WSDL from XSD and application configuration**. It does not mean every HTTP GET re-reads and recompiles the XSD file; the WSDL definition is normally built when the Spring context starts. Modifying the source XSD usually requires rebuilding/redeploying or restarting the application for the output to update.

### 5.2. Java Configuration

Suppose the XSD is stored at `src/main/resources/xsd/orders.xsd` per section 3:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;

@Configuration
public class GeneratedOrdersWsdlConfig {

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

| Setter | Meaning |
| --- | --- |
| `setPortTypeName("OrdersPortType")` | Name of `wsdl:portType` created by the generator |
| `setLocationUri("/ws")` | Service address in generated WSDL; inspect actual output after rewriting |
| `setTargetNamespace("urn:example:orders:v1")` | Namespace of WSDL components created by the generator |
| `setSchema(ordersSchema)` | XSD source used to determine message elements |
| `@Bean(name="orders")` | WSDL URL published under the name `orders.wsdl` |

With default suffixes `Request` and `Response`, the tool normally infers operation `GetOrder` from the pair of global elements. If naming uses `GetOrderInput` and `GetOrderOutput`, you can change the suffixes with supported Spring-WS APIs, for example:

```java
definition.setRequestSuffix("Input");
definition.setResponseSuffix("Output");
```

In that case, **the XSD must contain global elements** with matching names. Changing suffixes in Java alone does not alter the QNames SOAP clients are sending.

**The two configurations `StaticOrdersWsdlConfig` and `GeneratedOrdersWsdlConfig` are alternatives** and must not be active simultaneously in the same Spring context because both declare a bean named `orders`. If parallel publication is needed, use distinct bean names and manage both contracts explicitly.

### 5.3. Limits of Auto-Generation

`DefaultWsdl11Definition` can create messages/operations/bindings/services from XSD and supported settings, but it **does not automatically create**:

- `@Endpoint`, order lookup logic, Java methods, or database access.
- JAXB marshaller/unmarshaller configuration and business clients.
- Application SOAP Fault rules and fault resolvers.
- HTTP authentication, HTTPS, certificates, WS-Security, or XML Signatures.
- A WSDL guaranteed to match a previously hand-written WSDL verbatim.

If you need a specific `soapAction`, particular binding/service names, or extensions beyond generator capabilities, inspect the **actual generated WSDL** and consider additional configuration or a static WSDL. Do not assume the generator's SOAPAction matches the action string written in manual examples.

## 6. Servlet Serving WSDL and SOAP Requests

`MessageDispatcherServlet` handles SOAP requests and serves WSDL/XSD beans per application configuration. Spring Boot Java configuration example:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class SoapWebConfig {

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
```

To have a runnable application, you also need appropriate Spring-WS/Spring Boot dependencies, one of the two WSDL setups, Java endpoints, and remaining application beans.

### 6.1. WSDL Download URL Differs from SOAP Execution URL

```text
GET  /ws/orders.wsdl  -> fetches the WSDL document
POST /ws              -> sends SOAP Envelope to the endpoint
```

Bean name `orders` maps to the `orders.wsdl` URL published by the servlet. A SOAP operation **does not automatically become a REST route `GET /ws/GetOrder`**. Clients must inspect WSDL binding/`soap:address`, then send SOAP payloads to the actual endpoint.

### 6.2. `transformWsdlLocations(true)` and Reverse Proxies

A static WSDL might store:

```xml
<soap:address location="http://localhost:8080/ws"/>
```

In production, partners may access it via:

```text
https://api.example.org/orders/ws
```

When serving WSDL, `setTransformWsdlLocations(true)` lets Spring-WS adjust the service address in the WSDL based on request details seen by the servlet. This helps when host/port/path vary by environment, **but does not guarantee the right public URL if proxies/forwarded headers are not properly configured**.

Therefore, inspect `soap:address` in the **WSDL fetched from the exact public URL**. If the WSDL returns an internal address, check reverse proxy config, forwarded header handling, context path, and public URL policy.

A static WSDL is still called "static" when Spring-WS rewrites `soap:address`: the contract source is a fixed file, even though the bytes returned over HTTP differ in the address attribute.

## 7. Comparing the Two Publishing Approaches

| Criterion | Static WSDL (`SimpleWsdl11Definition`) | Generated WSDL from XSD (`DefaultWsdl11Definition`) |
| --- | --- | --- |
| WSDL document source | `.wsdl` file managed by the team | XSD + configuration and generator conventions |
| Operation names | Declared directly in WSDL | Typically inferred from global element names and suffixes |
| Customizing binding/action/service | Direct control at the WSDL level | Depends on generator features and configuration |
| When XSD changes | Must ensure WSDL stays synchronized | WSDL can be regenerated from the loaded XSD |
| Primary risk | WSDL drifts from endpoint/XSD | Output changes due to element names, config, or generator |
| Strictly partner-approved contracts | Usually ideal for exact artifact control | Use only with output and compatibility verification |
| New services, simple document/literal contracts | Usable, though requires writing WSDL | Convenient when XSD has clear request/response names |
| SOAP endpoint readiness | Not guaranteed automatically | Not guaranteed automatically |
| HTTPS, Faults, WS-Security | Must be configured separately | Must be configured separately |

**Choose static WSDL** when partners require exact stability in operation, port, and binding names, SOAPAction, or custom extensions. **Choose XSD-generated WSDL** when the contract is straightforward document/literal, request/response naming follows conventions, and the team tests the generated WSDL.

Do not treat "auto-generated" as synonymous with "automatically compatible": any change that prevents existing clients from parsing the WSDL or causes them to send mismatched messages must be tested before release.

## 8. Inspecting the Actual WSDL Published by Spring-WS

Java configuration expresses **author intent**. The WSDL retrieved over HTTP is the **artifact SOAP clients actually consume**. With WSDL generated from XSD, inspecting the output is especially important because of convention-based generation of messages, operations, portTypes, bindings, and services.

Assuming the app runs at `http://localhost:8080`, visit:

```text
http://localhost:8080/ws/orders.wsdl
```

Check in order:

1. **`wsdl:definitions`**: does `targetNamespace` match the contract namespace?
2. **`wsdl:types`**: are global elements `GetOrderRequest` and `GetOrderResponse` present? If schemas are imported, are schema URLs reachable?
3. **`wsdl:message`**: do input and output `part`s reference the right element QNames, not type names?
4. **`wsdl:portType`**: is operation `GetOrder` present with the right input/output?
5. **`wsdl:binding`**: SOAP 1.1 or SOAP 1.2? What are `style` and `use`? What is SOAPAction?
6. **`wsdl:service`**: does `soap:address` point to an address external clients can invoke?

```text
Published WSDL
  |
  +-- definitions/targetNamespace
  +-- types / XSD (global elements)
  +-- message/part/@element
  +-- portType/operation
  +-- binding/soap:binding + soap:operation
  +-- service/port/soap:address
```

If `DefaultWsdl11Definition` is used with the `Request`/`Response` suffix pair, you expect to see operation `GetOrder`. Still, **message, binding, port, service names, and SOAPAction must be checked in the actual WSDL**, as they also depend on configuration and tool versions.

### 8.1. Do Not Arbitrarily Guess SOAPAction from Local Names

The static WSDL in section 4 advertises:

```xml
<soap:operation soapAction="urn:example:orders:v1:GetOrder"/>
```

When sending SOAP 1.1 over HTTP, clients can use:

```http
SOAPAction: "urn:example:orders:v1:GetOrder"
```

However, if `DefaultWsdl11Definition` generates a WSDL with a different or empty action, assuming the same value above can break compatibility with action-routing servers/clients. Always **read the action from the published WSDL**; if the contract requires a specific action, configure the generator accordingly or use a static WSDL.

SOAPAction is SOAP 1.1 HTTP binding metadata, **distinct** from the QName of payload element `GetOrderRequest`. Spring-WS can dispatch via `@PayloadRoot`; some integrations also enforce SOAPAction. Both rules must align with the contract.

### 8.2. A Successful WSDL GET Can Still Be the Wrong Version

A WSDL URL returning HTTP 200 does not prove it is the right release's WSDL:

- The deployed artifact may contain an outdated XSD or `.wsdl` file.
- A reverse proxy/CDN might be serving a cached pre-update WSDL/XSD.
- The client might accidentally be fetching staging WSDL instead of production.
- A static WSDL might embed an old inline schema even though the main XSD file changed.
- A generated WSDL might load a different schema name or classpath resource than expected.

To diagnose, fetch **the document from the exact URL partners use** and compare against the approved contract. When reproducing bugs, capture both the WSDL and all referenced XSD resources.

## 9. Published WSDL and Java Endpoints Are Two Responsibilities

WSDL describes operations; Spring-WS runtime needs an actual endpoint. Example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderService orderService;

    public OrdersEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return orderService.getOrder(request.getOrderId());
    }
}
```

This snippet is **illustrative**: `OrderService` and request/response classes must be defined or generated from XSD in the project. JAXB generators may represent root elements via `@XmlRootElement` or `JAXBElement`/`ObjectFactory`, so method signatures and marshallers must match generated code.

Three critical values must stay aligned:

```text
WSDL input element:   {urn:example:orders:v1}GetOrderRequest
Spring @PayloadRoot:  {urn:example:orders:v1}GetOrderRequest
SOAP Body root:       {urn:example:orders:v1}GetOrderRequest
```

Spring-WS `@PayloadRoot` inspects **the namespace URI and local name of the payload element**, not directly the `wsdl:operation` name. If the WSDL has operation `GetOrder` while the endpoint declares `localPart="FindOrderRequest"`, contract-valid requests may fail to reach the method.

### 9.1. SOAP 1.1 Request Matching the Sample Static WSDL

```http
POST /ws HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"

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

This example follows the **static WSDL in section 4**. When using a generated WSDL, check the actual `soapAction` and SOAP binding published by Spring-WS. If the server uses SOAP 1.2, HTTP media type and Envelope namespace must also change accordingly.

### 9.2. Loading WSDL Does Not Automatically Enable XSD Validation

Having WSDL/XSD in the Spring context **does not mean** every incoming message is validated automatically. The application must configure an appropriate validation mechanism (such as a payload-validating interceptor against XSD) and error handling.

When testing, send one valid request and one request with an invalid `status` or missing required field to confirm the live pipeline. Failures can happen at validation, JAXB unmarshalling, or dispatch depending on config; SOAP Faults, HTTP statuses, and logs need not be identical across systems.

### 9.3. WSDL Fault vs. Runtime Fault

WSDL can describe fault messages per operation. However, a Java exception only produces a SOAP Fault with the expected code, detail, and content when an exception handler/fault resolver is properly configured. Declaring a fault in WSDL **does not auto-generate** Java fault-handling code; nor does a runtime fault prove all error types are fully documented in the WSDL.

## 10. Publishing WSDL Across Multiple Environments and Partners

### 10.1. Public WSDL URL and SOAP Endpoint URL

A deployment may expose:

```text
GET  https://api.example.org/ws/orders.wsdl
POST https://api.example.org/ws
```

Even two different WSDLs may describe operations served at a single shared SOAP endpoint. That is a design choice, not a mandatory rule. Read `soap:address` in each WSDL to know the published address.

| Value | Actual Purpose |
| --- | --- |
| `/ws/orders.wsdl` | Path to download the WSDL document |
| `soap:address location="..."` | URL advertised by WSDL for SOAP clients to call |
| `/ws` | Example servlet path receiving SOAP POSTs |
| `urn:example:orders:v1` | Namespace identifying XML/QNames, not an endpoint URL |
| `soapAction="..."` | SOAP binding action/metadata, does not replace HTTP URL |

Changing the runtime URL from localhost to an HTTPS domain may not alter request QNames, but it can change TLS/certificates, proxies, authentication, and network policies.

### 10.2. Per-Environment Static WSDL

A static WSDL file containing a hardcoded local `soap:address` easily leaks an unusable address when deployed to production. Options include:

1. Publish environment-specific artifacts with controlled address rewriting.
2. Enable WSDL location transformation in Spring-WS and verify the detected host/scheme are right.
3. Use appropriate public base URL/forwarded-header policies behind proxies.
4. Provide clients with endpoint override capability if supported by the framework, while still keeping a sensible published WSDL.

Do not secretly change `targetNamespace` per environment hostname unless the contract is intentionally designed that way. **Business namespaces and deployment HTTP addresses serve two separate roles.**

### 10.3. Publishing Accompanying XSDs

If the WSDL contains:

```xml
<xs:import namespace="urn:example:orders:v1"
           schemaLocation="orders.xsd"/>
```

client tools may need to GET `orders.xsd` at a path relative to the WSDL URL. For multi-file schemas, also verify `xs:include` and `xs:import` inside XSDs.

Opening the WSDL in a browser successfully while failing to fetch the XSD will break client code generation tools. Placing `orders.xsd` in the resources folder is a packaging step, **not automatic confirmation of a valid public schema URL**.

## 11. WSDL Changes and Compatibility

### 11.1. Changes That Commonly Impact Clients

| Change | Risk |
| --- | --- |
| Change QName of `GetOrderRequest` | Old requests no longer match WSDL or `@PayloadRoot` |
| Change `GetOrder` operation | Client stubs, operation mappings, and API docs may need updates |
| Change SOAPAction | Action-dependent clients/servers may misroute |
| Change `soap:address` | Clients hit wrong host/path or encounter different cert config |
| Switch SOAP 1.1 to SOAP 1.2 | Envelope namespace, media type, Fault, and binding differ |
| Switch binding away from document/literal | Serialization and client codegen may become incompatible |
| Add required element to XSD | Existing messages may fail validation |
| Change `targetNamespace` | QNames of components/elements change |
| Rename WSDL bean | `orders.wsdl` URL may change even while endpoint keeps running |
| Upgrade Spring-WS/generator | Generated WSDL output may differ and require verification |

### 11.2. Static WSDL Drift

Suppose the team renames the XSD request root to `GetOrderRequestV2` but forgets to update the existing static WSDL:

```xml
<wsdl:part name="parameters"
           element="tns:GetOrderRequest"/>
```

If the WSDL imports the modified schema, the part may reference a non-existent element and client generation tools will error out. If the WSDL embeds an older inline schema, clients may continue generating old requests while the server expects the new name. Both are **contract drift** that must be caught before deployment.

### 11.3. Changing Generated WSDL Conventions

Initial XSD:

```xml
<xs:element name="GetOrderRequest"
            type="tns:GetOrderRequestType"/>
<xs:element name="GetOrderResponse"
            type="tns:GetOrderResponseType"/>
```

Later changed to:

```xml
<xs:element name="GetOrderInput"
            type="tns:GetOrderRequestType"/>
<xs:element name="GetOrderOutput"
            type="tns:GetOrderResponseType"/>
```

If the generator still looks for `Request`/`Response` suffixes, the operation may fail to be inferred as expected. Even if you adjust suffixes to produce `GetOrder`, **the XML request and response QNames have still changed**, so existing clients are not guaranteed to stay compatible. Renaming XSD elements is not merely renaming a class.

### 11.4. Meaningful Comparison Testing

When evaluating changes between two WSDL versions, compare:

- Global element QNames of request/response, schema rules, and imports.
- `wsdl:message`, `portType/operation`, and input/output/fault.
- SOAP version, binding `style/use`, SOAPAction, service/port.
- Environment `soap:address`; accept host changes only when intentional.
- Generating client stubs and sending real messages from an older client version.

Do not treat differences in **XML prefixes, whitespace, or attribute order** as contract changes if QNames/semantics remain identical. Conversely, two WSDLs both having an operation named `GetOrder` is not enough to declare compatibility if bindings, namespaces, or SOAPAction differ.

## 12. Testing WSDL and SOAP Endpoints Along Two Separate Paths

### 12.1. Fetching WSDL with curl

For a local application:

```bash
curl -i "http://localhost:8080/ws/orders.wsdl"
```

Verify:

1. HTTP status succeeds and body is valid WSDL XML.
2. Root element is `wsdl:definitions`.
3. `types`, `message`, `portType`, `binding`, and `service` exist as expected.
4. `soap:address` reflects the actual URL where the service is invoked.
5. If WSDL imports XSDs, those XSD URLs download and validate properly.

Do not just grep for `<wsdl:definitions>` in the response: use a proper WSDL parser and XML Schema validation to detect broken QName/import references.

### 12.2. Sending a SOAP Request to the Endpoint

Save the following illustrative XML as `get-order.xml`:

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

With the action from the **static WSDL in section 4**, send SOAP 1.1:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order.xml
```

The command uses Bash syntax; PowerShell can use `curl.exe` with adjusted quoting/line continuation. The `localhost` URL and `get-order.xml` file are illustrative: both the service and file must exist for the command to run.

When using a **generated WSDL**, take the actual SOAPAction from the generated WSDL. A successful response should be a SOAP 1.1 Envelope containing `GetOrderResponse` with the right namespace and XSD structure. If a SOAP Fault is returned, read the fault code, `detail`, and logs rather than immediately concluding WSDL publishing failed.

### 12.3. Integration Testing Checklist

| Test | What to Confirm |
| --- | --- |
| WSDL GET | HTTP returns the exact expected WSDL release |
| WSDL parser | `definitions`, message/operation/binding QNames are valid |
| Imported schema | All referenced XSDs download and parse cleanly |
| Payload QName | Request/response roots match contract and `@PayloadRoot` |
| HTTP/SOAP binding | SOAP version, media type, and action are right |
| SOAP endpoint POST | Response is XSD-valid and business-accurate |
| Invalid input | XSD validation/Fault behaves as designed |
| Business Fault | Errors map to contract Fault when declared |
| Public endpoint | `soap:address` has the right HTTPS hostname/path |
| Client interoperability | An independent client can generate code/send requests from the public WSDL |
| Version compatibility | Older clients are tested against new WSDL/XSD artifacts |

### 12.4. Workflow for Migrating Static WSDL to Generated

1. Download the currently published static WSDL and all related schemas.
2. Configure `DefaultWsdl11Definition` with the right XSD, namespace, and naming conventions.
3. Run the application and download the **actual generated WSDL**.
4. Run a semantic diff: element QNames, operations, actions, bindings, services, and schemas.
5. Generate real SOAP clients from both WSDLs, send the same requests, and compare responses/Faults.
6. Release the replacement only when differences are confirmed intentional and meet partner compatibility procedures.

## 13. How Do Clients Consume WSDL?

SOAP clients can:

- **Generate code from WSDL** with stack-appropriate tooling: create classes/bindings/methods from the contract and invoke the service.
- **Use `WebServiceTemplate` and JAXB directly**: developers construct payloads with matching QNames and configure transport/response handling per contract.

Conceptual `WebServiceTemplate` example:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class OrdersSoapClient {

    private final WebServiceTemplate webServiceTemplate;

    public OrdersSoapClient(WebServiceTemplate webServiceTemplate) {
        this.webServiceTemplate = webServiceTemplate;
    }

    public Object getOrder(Object requestRoot) {
        return webServiceTemplate.marshalSendAndReceive(
            "https://api.example.org/ws",
            requestRoot,
            new SoapActionCallback("urn:example:orders:v1:GetOrder")
        );
    }
}
```

This example is **incomplete at the model level**: `requestRoot` must be a JAXB object marshalled to the exact `GetOrderRequest` global element, possibly requiring a `JAXBElement` from `ObjectFactory`; `WebServiceTemplate` must be configured with a JAXB marshaller/unmarshaller, SOAP message factory, and message sender. The sample SOAPAction comes from the **static WSDL** above and must not be blindly assumed for every generated WSDL.

Clients do not necessarily download the WSDL on every request. Many clients use stubs/code generated from WSDL at development time and retain endpoint configuration at runtime. Therefore, **changing the server's WSDL does not automatically update already-deployed clients**; versioning and compatibility management are essential.

## 14. Securing WSDL and SOAP Endpoints

### 14.1. HTTPS, mTLS, and Address Publishing

When a service uses `https://api.example.org/ws`:

- The server's TLS certificate must be valid for the hostname clients call, with a CA chain trusted by clients.
- If using mTLS, both sides must agree on client CAs/certificates and authentication policies.
- `soap:address` must not accidentally expose internal addresses such as `http://internal-app:8080/ws`.
- TLS termination at a reverse proxy can affect the scheme/host seen by the app; check forwarded-header configuration.

A client that **downloads WSDL over HTTPS successfully** can still fail when calling the SOAP endpoint if `soap:address` uses a different host or certificate. Test both connection hops.

### 14.2. WS-Security Lives in the SOAP Message, Not Auto-Generated by XSD

WSDL helps describe the interface and may carry extensions/policies when required by architecture, but securing SOAP messages still requires configuration:

- `wsse:Security` SOAP Header per the agreed profile.
- Token validation and/or XML signatures, reference processing, and canonicalization.
- Content encryption when needed, key/keystore/truststore, and certificate management.
- Security interceptors/handlers on both server and client.

A static WSDL lets the team control published extensions/policies when requirements are clear. A WSDL **generated from XSD by default** should not be assumed to advertise all WS-Security policies automatically. XML security, SOAP Faults, and authorization must still be designed and tested independently.

### 14.3. Publishing WSDL Is an Operational Decision

A WSDL can reveal operation names, payload structures, namespaces, and internal hostnames if misconfigured. Organizations may publish publicly for partners or deliver over controlled channels depending on policy.

Blocking GET access to WSDL **does not** mean SOAP POST is authenticated. Conversely, making WSDL public does not mean anyone is authorized to execute operations. Both surfaces require appropriate security policies.

## 15. Common Pitfalls When Reading and Publishing WSDL

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `GET /ws/orders.wsdl` returns 404 | Wrong bean name, servlet mapping/context path, or config not loaded | Check `@Bean(name="orders")` and `MessageDispatcherServlet` |
| Generated WSDL lacks `GetOrder` | Missing global element pair or suffix mismatch | Check XSD element names and `Request`/`Response` convention |
| Client codegen cannot find `GetOrderRequest` | WSDL/XSD missing element declaration or broken import | Check `wsdl:part element`, `targetNamespace`, and XSD |
| Public WSDL points to localhost/internal host | `soap:address` not rewritten properly | Fetch WSDL via public URL, check proxy/forwarded headers |
| Request matches WSDL but misses endpoint | `@PayloadRoot` has wrong namespace/localPart or endpoint bean unregistered | Log payload root QName and compare against mapping |
| SOAPAction mismatch | WSDL and callback/client/server settings differ | Read action from the actually downloaded WSDL |
| SOAP version/content type error | Client sends SOAP 1.2 to SOAP 1.1 binding or vice versa | Compare Envelope namespace, media type, and binding |
| XSD changed but static WSDL did not | Contract drift | Test with WSDL parser and both old/new schemas |
| Generated WSDL changed after framework upgrade | Generator/configuration differences | Compare WSDL snapshots and test independent clients |
| GET WSDL returns 200, POST SOAP still fails | WSDL is only descriptive; runtime endpoint may be missing/wrong | Send real SOAP and isolate HTTP, SOAP Fault, and JAXB layers |
| WSDL loads but tool fails to generate client | Imported XSD URL is unreachable | Fetch all schema dependencies from the partner's URL |

## 16. Practice Exercises with Answers

### Exercise 1. Identify the WSDL Type

```java
@Bean(name = "orders")
public SimpleWsdl11Definition ordersWsdl() {
    SimpleWsdl11Definition definition =
        new SimpleWsdl11Definition();
    definition.setWsdl(new ClassPathResource("wsdl/orders.wsdl"));
    return definition;
}
```

**Question:** When editing `xsd/orders.xsd`, will the WSDL above automatically regenerate its operations?

**Answer:** No. `SimpleWsdl11Definition` publishes a pre-existing WSDL file. Whether the WSDL inlines its schema or imports an external schema, the team must verify consistency across all artifacts; this Java configuration does not regenerate operations from XSD.

### Exercise 2. Predict the Operation in Generated WSDL

An XSD contains:

```xml
<xs:element name="CancelOrderRequest"
            type="tns:CancelOrderRequestType"/>
<xs:element name="CancelOrderResponse"
            type="tns:CancelOrderResponseType"/>
```

The definition uses `Request` and `Response` suffixes.

**Answer:** The generator is expected to create operation `CancelOrder` from the pair of global elements. After startup, still download the WSDL to verify the generated operation, input/output, and binding/action.

### Exercise 3. Choose the Right SOAP Endpoint URL

A client downloads the WSDL at:

```text
https://orders.example.org/ws/orders.wsdl
```

The WSDL contains:

```xml
<soap:address location="https://orders.example.org/ws"/>
```

**Answer:** The client sends SOAP POSTs to the published endpoint `https://orders.example.org/ws`. The path ending in `orders.wsdl` is only for fetching the contract. Runtime endpoint overrides are possible if the framework allows it, but must be intentional.

### Exercise 4. Fix a `wsdl:part` Error

The WSDL states:

```xml
<wsdl:part name="parameters"
           element="tns:GetOrderRequestType"/>
```

The XSD declares `GetOrderRequestType` as an `xs:complexType`, and also defines a global element `GetOrderRequest` using that type.

**Answer:** `wsdl:part element` must point to a **global element**, so fix it to `element="tns:GetOrderRequest"`. `GetOrderRequestType` is a type QName, not an element declaration.

### Exercise 5. WSDL Shows an Internal Address

A WSDL fetched from public URL `https://api.company.example/ws/orders.wsdl` returns:

```xml
<soap:address location="http://internal-app:8080/ws"/>
```

**Answer:** Inspect `soap:address` in the file/definition, `transformWsdlLocations`, public URL, reverse proxy, `Host`/`Forwarded`/`X-Forwarded-*`, and context path. After fixing, **re-download from the public URL** and verify the address for SOAP clients has the right HTTPS hostname/path.

### Exercise 6. Choose Static vs. Generated WSDL

A financial organization signed a contract requiring `portType`, `binding`, `operation` names, and SOAPAction to remain unchanged outside formal versioning; multiple partners generate client code from the approved WSDL file.

**Answer:** Static WSDL is typically suitable for exact artifact control, combined with contract tests and review workflows. Generated WSDL can still be used if output compatibility is guaranteed, but compare the actual WSDL and test clients before switching.

### Exercise 7. Valid WSDL Yet Runtime Reports No Endpoint Found

`GET /ws/orders.wsdl` returns 200 with operation `GetOrder`, yet a SOAP POST with `GetOrderRequest` fails to invoke the Java method.

**Answer:** Publishing a WSDL does not automatically create an `@Endpoint`. Verify the endpoint class is registered as a Spring bean, `@PayloadRoot(namespace, localPart)` matches the request QName, and marshaller/adapter and dispatch config are intact. Never conclude the service works based solely on GET WSDL.

### Exercise 8. Comparing Static and Generated WSDLs

Two WSDLs share operation `GetOrder` and global element `GetOrderRequest`. One uses SOAP 1.1 `text/xml`, while the other uses a SOAP 1.2 binding with `application/soap+xml`.

**Answer:** The two WSDLs cannot yet be considered compatible. SOAP Envelope namespace, HTTP media type, action, and Fault format differ. Compare actual bindings/transports and test version-matched clients.

## 17. WSDL Publishing Checklist for Enterprise Integration

1. **Establish the contract source:** a reviewed static WSDL file or version-controlled XSD + generator configuration.
2. **Verify QNames:** `wsdl:part element` must match global elements in XSD and `@PayloadRoot` in Spring-WS.
3. **Inspect the live WSDL:** run GET against the public URL and verify operations, bindings, SOAPAction, service, and `soap:address`.
4. **Verify schema dependencies:** all `xs:import`/`xs:include` paths must resolve with accurate namespaces.
5. **Verify runtime:** send real SOAP requests/responses via POST and test validation/Faults.
6. **Verify security:** HTTPS/mTLS, certificates, authentication/authorization, XML security, and WS-Security if required by contract.
7. **Validate with clients:** generate or run clients from the public WSDL, including invalid data and protocol error cases.
8. **Control changes:** keep WSDL/XSD snapshots, review semantic diffs, and publish new versions for breaking changes.

**Key takeaway:** Static WSDL provides direct control over the contract document; XSD-generated WSDL relies on schemas and Spring-WS generation conventions. Either way, **the WSDL/XSD that clients actually download must match the running SOAP endpoint**. Successfully publishing the document is only the first step toward a stable enterprise SOAP integration.

### References

- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [W3C — SOAP 1.1 Note](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
