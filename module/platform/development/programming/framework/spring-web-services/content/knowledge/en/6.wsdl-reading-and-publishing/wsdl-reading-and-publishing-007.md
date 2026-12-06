# DefaultWsdl11Definition and Request/Response Recognition Conventions

In the **SPRING_WEB_SERVICES** module, a SOAP service is developed **contract-first**: defining XML elements with XSD, publishing the invocation interface with WSDL, mapping data with JAXB, and only then building endpoints and SOAP clients. In the **Reading and Publishing WSDL** chapter, `DefaultWsdl11Definition` is the Spring Web Services (Spring-WS) component that **generates WSDL 1.1 from XSD using naming conventions**. Understanding accurately how it recognizes `Request` and `Response` prevents the "XSD exists, yet WSDL has no operations" issue while ensuring the published WSDL reflects the enterprise integration contract.

This lesson focuses on **WSDL generation rules** and how to verify results, including relationships with `MessageDispatcherServlet`, `@PayloadRoot`, JAXB, SOAP clients, SOAP Faults, interceptors, XML/WS-Security, and compatibility testing. Examples use Spring-WS 4.x and SOAP 1.1 as context; when using other framework versions, inspect the actual API and emitted WSDL.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how `DefaultWsdl11Definition` creates `wsdl:message`, `wsdl:portType`, `wsdl:binding`, and `wsdl:service` from XSD elements by convention.
2. Infer the `GetOrder` operation from the global element pair `GetOrderRequest` and `GetOrderResponse`.
3. Distinguish **WSDL bean name**, **operation name**, **portType**, **service**, **SOAP address**, and **payload element QName**.
4. Configure `setSchema`, `setPortTypeName`, `setTargetNamespace`, `setLocationUri`, `setRequestSuffix`, and `setResponseSuffix`.
5. Diagnose suffix mismatches, wrong namespaces, missing messages, or WSDLs pointing to the wrong endpoint.
6. Decide when to publish a static WSDL, run contract tests, and protect integrations against version changes.

## 1. What Responsibilities Do XSD, WSDL, and SOAP Messages Have?

Let us begin with three distinct questions:

| Component | Question Answered | Example |
| --- | --- | --- |
| **XSD (XML Schema)** | What elements, types, ordering, and constraints make up the XML payload? | `GetOrderRequest`, `GetOrderResponse` |
| **WSDL 1.1** | What operations does the service have, what messages are used, what SOAP binding and address? | Operation `GetOrder`, port `OrdersPort` |
| **SOAP Envelope** | What data does a single live call actually send/receive? | HTTP POST containing Body with `GetOrderRequest` |

`DefaultWsdl11Definition` operates at the **contract publication layer**. It reads element declarations from XSD and generates a WSDL by convention. It **does not** generate Java endpoints, implement business logic, or automatically guarantee live requests/responses conform to the XSD.

Overall model:

~~~mermaid
flowchart LR
    X["orders.xsd<br/>Global elements"] --> D["DefaultWsdl11Definition"]
    D --> W["orders.wsdl<br/>messages / operations / binding / service"]
    W --> C["SOAP client<br/>reads or generates stub from WSDL"]
    X --> J["JAXB / XJC<br/>Java types"]
    C --> R["SOAP request"]
    R --> E["Spring-WS endpoint<br/>routes by payload QName"]
    J --> E
    E --> S["SOAP response or SOAP Fault"]
~~~

The diagram illustrates the conceptual dependency and exchange flow. Whether the client generates stubs from WSDL or uses `WebServiceTemplate` is an implementation choice; it does not mean the WSDL is sent inside each SOAP message.

## 2. Default Conventions: `Request` and `Response`

`DefaultWsdl11Definition` uses internal components dedicated to handling schemas, messages, portTypes, and SOAP bindings. By default convention, **global element names in XSD ending with `Request` are recognized as inputs**, and names ending with **`Response` are outputs**. Sharing the same stem forms the operation name once the suffix is stripped.

Examples:

| Global Element in XSD | Role by Suffix | Inferred Operation Name |
| --- | --- | --- |
| `GetOrderRequest` | Request | `GetOrder` |
| `GetOrderResponse` | Response | `GetOrder` |
| `CancelOrderRequest` | Request | `CancelOrder` |
| `CancelOrderResponse` | Response | `CancelOrder` |
| `OrderStatus` | Does not end with a suffix | Does not create operation `OrderStatus` |
| `FindOrderInput` | Does not match default suffix | Not recognized as request for `FindOrder` |

Pair:

~~~text
GetOrderRequest   ──strip Request──► GetOrder ──┐
                                                ├── operation GetOrder
GetOrderResponse  ─strip Response─► GetOrder ───┘
~~~

**Scope note:** the suffix-based mechanism infers operations in the WSDL. When Spring-WS receives a SOAP request, it typically routes endpoints by **the QName of the root element in the SOAP Body** (such as `@PayloadRoot`), not because the Java method is named `getOrder`. Both mechanisms relate to the same contract, yet do not replace each other.

### 2.1. What Is a `global element`?

An element directly inside `xs:schema` is a **global element**:

~~~xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

  <!-- This is a global element: can serve as payload root. -->
  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <!-- This is a local element: a field of the request. -->
        <xs:element name="orderId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

`GetOrderRequest` is a root element that the WSDL generator can use as a message. `orderId` is a child field inside the request's type: the name `orderId` does not create an operation. What matters is not merely containing the text `Request` or `Response`, but that **a global element must exist in the configured schema**.

### 2.2. Missing One Side of Request or Response

If an XSD only contains `PingRequest` without `PingResponse`, or has `PingResponse` without `PingRequest`, the WSDL generator still builds operations from the messages it recognizes. **Do not assume** it will synthesize the missing element or always infer a request-response operation as expected. For one-way operations, `portType`/binding style may differ; inspect the emitted WSDL and actual interaction requirements.

For a typical request-response operation, explicitly declare **both global elements** sharing the same base stem, then confirm in the WSDL that the operation has both `input` and `output`.

## 3. XSD Contract Example with Two Operations

We build an order lookup and cancellation contract. Illustrative file `src/main/resources/orders.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="OrderStateType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="CREATED"/>
      <xs:enumeration value="SHIPPED"/>
      <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
  </xs:simpleType>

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
        <xs:element name="state" type="ord:OrderStateType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="reason" type="xs:string" minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="state" type="ord:OrderStateType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

From the XSD above, the root elements have QNames:

~~~text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v1}GetOrderResponse
{urn:example:orders:v1}CancelOrderRequest
{urn:example:orders:v1}CancelOrderResponse
~~~

Because `elementFormDefault="qualified"`, child elements like `orderId`, `state`, and `reason` also belong to the contract namespace. XML prefixes like `ord` are just aliases: changing to `o` keeps the same QName if the URI stays unchanged.

From these two suffix pairs, the WSDL is expected to expose two logical operations: **`GetOrder`** and **`CancelOrder`**. An order state of `SHIPPED` might be a business reason to reject cancellation; XSD does not validate that business rule on its own.

## 4. Configuring `DefaultWsdl11Definition` in Spring-WS

In a Spring Boot application with the appropriate Spring Web Services dependencies, `MessageDispatcherServlet` and the WSDL bean can be declared as follows. Snippet illustrated per Spring-WS 4.x API:

~~~java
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
public class OrderSoapConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
    messageDispatcherServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl =
            new DefaultWsdl11Definition();

        wsdl.setPortTypeName("OrdersPort");
        wsdl.setServiceName("OrdersService");
        wsdl.setTargetNamespace("urn:example:orders:v1");
        wsdl.setLocationUri("/ws");
        wsdl.setSchema(ordersSchema);

        // Explicitly specify defaults to show the mechanism.
        wsdl.setRequestSuffix("Request");
        wsdl.setResponseSuffix("Response");

        // SOAP 1.1 is the default binding.
        wsdl.setCreateSoap11Binding(true);
        wsdl.setCreateSoap12Binding(false);
        return wsdl;
    }
}
~~~

Assuming the application runs at `http://localhost:8080` with an empty servlet context path:

- `GET http://localhost:8080/ws/orders.wsdl` fetches the WSDL document.
- `POST http://localhost:8080/ws` is the business SOAP invocation in the example.
- `orders.xsd` must exist on the classpath.
- Path `/ws` is passed to `setLocationUri` to construct the SOAP address; when `setTransformWsdlLocations(true)` is enabled, Spring-WS can rewrite the address to match the WSDL GET request URL.

Host, port, context path, and advertised address can change across environments. When deployed behind a reverse proxy/gateway, **open the WSDL from the exact access route used by external clients** to verify `soap:address`, HTTPS scheme, path, and forwarded-header/proxy policies. Enabling `transformWsdlLocations` does not automatically resolve every proxy misconfiguration.

### 4.1. Each Configuration Property Has a Distinct Role

| Setting | Role | Example |
| --- | --- | --- |
| `@Bean(name="orders")` | Determines the WSDL resource name published by the servlet | `orders.wsdl` |
| `setSchema(...)` | Supplies the XSD for extracting element definitions | `orders.xsd` |
| `setSchemaCollection(...)` | Supplies multiple XSDs when the contract needs collection/import/include | Configured schema collection |
| `setPortTypeName(...)` | Sets the logical WSDL interface name | `OrdersPort` |
| `setServiceName(...)` | Sets `wsdl:service` name; if omitted, typically based on portType + `Service` | `OrdersService` |
| `setTargetNamespace(...)` | Namespace of WSDL definitions | `urn:example:orders:v1` |
| `setLocationUri(...)` | Address placed into `soap:address` | `/ws` |
| `setRequestSuffix(...)` | Recognizes input messages and operation names | `Request` |
| `setResponseSuffix(...)` | Recognizes output messages and operation names | `Response` |
| `setFaultSuffix(...)` | Naming rule for fault messages, when applicable | `Fault` |
| `setCreateSoap11Binding(...)` | Generates SOAP 1.1 binding | `true` |
| `setCreateSoap12Binding(...)` | Generates SOAP 1.2 binding | `false` |

Per Spring-WS 4.x API, SOAP 1.1 binding is enabled by default and SOAP 1.2 binding is disabled by default; `setTransportUri` defaults to HTTP transport. If enabling SOAP 1.2, also check media types, Envelope namespaces, Faults, and message factory/client configuration—not just a boolean toggle.

**Distinguish `portTypeName` and bean name:** `OrdersPort` is the logical interface name inside the WSDL, while `orders` in `@Bean(name="orders")` determines the `orders.wsdl` URL path. These two names serve different purposes. Changing the bean name can change the WSDL download URL without changing operation QNames; changing `portTypeName` can affect client stubs generated from WSDL.

### 4.2. Note on `soapAction`

For SOAP 1.1 over HTTP, some partners require a specific `SOAPAction`. `DefaultWsdl11Definition` supports `setSoapActions(Properties)`, where keys are **operation names in the binding** and values are SOAP Action URIs:

~~~java
Properties actions = new Properties();
actions.setProperty("GetOrder", "urn:example:orders:v1:GetOrder");
actions.setProperty("CancelOrder", "urn:example:orders:v1:CancelOrder");

wsdl.setSoapActions(actions);
~~~

This is an illustrative addition placed **before `return wsdl;`** inside the bean above, not a standalone program. If clients send `SOAPAction`, check both the HTTP header and endpoint annotations/mappings if the app routes via `@SoapAction`. Having **WSDL declare a SOAPAction** does not imply the endpoint is routed by SOAPAction; the server might use `@PayloadRoot`.

## 5. What Shape Does the Generated WSDL Have?

WSDL 1.1 includes these standard parts:

| WSDL Section | Role When Reading the Contract | Link to Example |
| --- | --- | --- |
| `wsdl:types` | Contains/imports XSD | Four global elements from `orders.xsd` |
| `wsdl:message` | Binds message names to XML elements | `GetOrderRequest` and `GetOrderResponse` |
| `wsdl:portType` | Lists logical operations and input/output/fault | `GetOrder`, `CancelOrder` |
| `wsdl:binding` | Attaches portType to SOAP version/style/transport/action | Document/literal SOAP 1.1 |
| `wsdl:service` and `wsdl:port` | Exposes concrete access points | `OrdersService` and `soap:address` |

An **abbreviated WSDL 1.1 excerpt for learning how to read**, not verbatim output or a standalone complete document:

~~~xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1">

  <!-- wsdl:types contains the illustrative schema from section 3. -->

  <wsdl:message name="GetOrderRequest">
    <wsdl:part name="parameters"
               element="ord:GetOrderRequest"/>
  </wsdl:message>
  <wsdl:message name="GetOrderResponse">
    <wsdl:part name="parameters"
               element="ord:GetOrderResponse"/>
  </wsdl:message>

  <wsdl:portType name="OrdersPort">
    <wsdl:operation name="GetOrder">
      <wsdl:input message="ord:GetOrderRequest"/>
      <wsdl:output message="ord:GetOrderResponse"/>
    </wsdl:operation>
    <!-- CancelOrder operation similarly. -->
  </wsdl:portType>

  <wsdl:binding name="OrdersPortSoap11"
                type="ord:OrdersPort">
    <soap:binding style="document"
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
    <wsdl:port name="OrdersPortSoap11"
               binding="ord:OrdersPortSoap11">
      <soap:address location="http://localhost:8080/ws"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
~~~

The excerpt above is written to explain relationships between sections. **Exact binding/port names, ordering, and namespace prefixes generated by the tool may differ**; do not guess instead of checking real output. To know exactly what stubs a client will generate, download `orders.wsdl` from the live service and inspect it with WSDL/SoapUI or your target client generator.

### 5.1. In What Order Should You Read a WSDL?

For an operation `GetOrder`:

1. Find `wsdl:portType/wsdl:operation[@name='GetOrder']` to identify `input`, `output`, and fault if declared.
2. Look up the `message` QNames in `wsdl:input`/`wsdl:output` inside `wsdl:message`.
3. Follow `wsdl:part/@element` to the global element in `wsdl:types`/XSD: this is the XML shape in the SOAP Body.
4. Inspect `wsdl:binding` to determine SOAP version, document/literal, `soapAction`, and transport.
5. Inspect `wsdl:service/wsdl:port/soap:address` to find the real invocation URL.

Lookup flow:

~~~mermaid
flowchart TD
    O["wsdl:portType<br/>GetOrder operation"] --> I["wsdl:input / wsdl:output"]
    I --> M["wsdl:message<br/>GetOrderRequest / GetOrderResponse"]
    M --> P["wsdl:part/@element"]
    P --> X["Global XSD element<br/>QName + field structure"]
    O --> B["wsdl:binding<br/>SOAP version / action / style"]
    B --> S["wsdl:service / port<br/>soap:address"]
~~~

Names of `wsdl:message` and `wsdl:operation` in WSDL belong to the **WSDL definition namespace**; `wsdl:part/@element` points to an element whose QName lives in the **XSD data namespace**. In the example, both namespace URIs are set identical for simplicity, yet conceptually they remain two separate roles.

## 6. SOAP Request/Response Corresponding to the Operation

A live SOAP 1.1 call for `GetOrder`:

~~~http
POST /ws HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
~~~

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-42</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Response:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-42</ord:orderId>
      <ord:state>CREATED</ord:state>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

`SOAPAction` above only illustrates the `setSoapActions` config in section 4.2. If no corresponding SOAPAction is declared in WSDL, clients may handle the header differently depending on tooling. SOAP 1.2 uses a different Envelope namespace and HTTP media type.

### 6.1. Endpoint Mapping Still Relies on Payload Root

The following Spring-WS example uses `@PayloadRoot`:

~~~java
@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public OrdersEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        OrderData order = service.requireOrder(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setState(order.state());
        return response;
    }
}
~~~

`OrderService` and `OrderData` are illustrative business abstractions. The code assumes JAXB classes generated from XSD have getters/setters and a properly configured marshaller; depending on XSD/XJC, `JAXBElement` may be required instead of passing the root class directly. In Spring Boot 3+/Spring-WS 4.x, JAXB uses `jakarta.xml.bind`, while many older projects use `javax.xml.bind`.

**Key distinction to remember:** `DefaultWsdl11Definition` inspects **global element names** to generate **WSDL operations**; `@PayloadRoot` inspects **the namespace URI + local name** of the live payload root to select the **endpoint method**. If the WSDL defines `GetOrder` while the endpoint only listens for `LookupOrderRequest`, downloading the WSDL cleanly will not make `GetOrder` calls work.

## 7. Customizing `Request`/`Response` Conventions

Some partners use different suffixes, for example:

~~~xml
<xs:element name="FindOrderIn">
  <!-- request type ... -->
</xs:element>

<xs:element name="FindOrderOut">
  <!-- response type ... -->
</xs:element>
~~~

In this case, `DefaultWsdl11Definition` with default `Request`/`Response` suffixes **will not recognize** `FindOrderIn` as a request or `FindOrderOut` as a response. You can configure:

~~~java
wsdl.setRequestSuffix("In");
wsdl.setResponseSuffix("Out");
~~~

and inspect the WSDL to ensure operation `FindOrder` has both messages. When using `@PayloadRoot`, the endpoint must route `localPart="FindOrderIn"`, not `FindOrderRequest`.

Custom suffix settings must be treated as a **decision for the entire schema set used by that bean**. If a single schema mixes `GetOrderRequest` with `FindOrderIn` while the bean has only one suffix pair, operation recognition will be inconsistent. Standardize global element names before publishing WSDL; do not tweak suffixes as a quick patch for part of a schema while breaking other operations.

### 7.1. Should Requests Be Named `RequestGetOrder`?

Under default conventions, `RequestGetOrder` **does not end with** `Request`, so it is not recognized the way `GetOrderRequest` is. Similarly, `GetOrderReply` does not match the `Response` suffix. There are two options:

- **Standardize the XSD** to use `GetOrderRequest` / `GetOrderResponse`, especially while the contract is still under design.
- **Configure different suffixes** if the new naming set is consistent and truly ends with common suffixes, or use a static WSDL/custom design if the partner's contract is more complex than suffix rules.

`DefaultWsdl11Definition` does not guess from child fields whether an element "looks like a request". It recognizes elements strictly by the element names supplied in the schema.

## 8. Fault Cases: More Than Just a `Fault` Suffix

The `DefaultWsdl11Definition` API provides `setFaultSuffix(String)`. This supports fault message naming conventions during WSDL generation. However, **when a SOAP Fault occurs at runtime**, exception handling flows, fault resolvers, and proper fault detail contracts are also needed.

Example error scenarios for `GetOrder`:

| Scenario | Where Decided | What Is Needed |
| --- | --- | --- |
| Missing `orderId` or XML violates XSD | Schema validation/interceptor | Reject request, produce appropriate SOAP Fault |
| Order ID does not exist | `OrderService` | Map exception to fault code/detail |
| Caller lacks permission | Authentication/authorization | Skip business logic, return error per policy |
| Invalid WS-Security signature | Security component | Reject before trusting payload |
| Temporary database outage | Business/infrastructure | Server fault, clear retry policy |

Merely adding a `GetOrderFault` element to XSD or changing `faultSuffix` **does not automatically establish** how `OrderNotFoundException` becomes a contract-compliant SOAP Fault. If partners require explicit WSDL faults, inspect the **live WSDL** for proper message/fault/binding declarations and verify Spring-WS produces runtime faults as designed. For special constraints or signed-off WSDLs, static WSDL usually gives tighter contract control.

## 9. Dynamic WSDL Generation or Static WSDL Publication?

`DefaultWsdl11Definition` is convenient when starting contract-first implementation. Yet **WSDL is a public communication document** that partners may use to generate client code and store in their environments. A small change in a dynamically generated WSDL can alter generated client code.

| Option | Advantage | Risk/Usage |
| --- | --- | --- |
| **Dynamic WSDL**: `DefaultWsdl11Definition` | Easy to iterate on XSD and inspect inferred operations; avoids hand-writing WSDL | Depends on framework conventions and generation behavior; must check WSDL after every change |
| **Static WSDL**: `SimpleWsdl11Definition` | Direct control over the exact document delivered to partners; convenient for versioning and diff reviews | Must manage the file and ensure runtime endpoints/XML match the locked WSDL |

Official Spring-WS reference documentation recommends considering **generating the WSDL during development, then saving and publishing it statically** to avoid unexpected shifts during framework upgrades or config edits. A bean publishing a saved WSDL in `src/main/resources/orders.wsdl`:

~~~java
@Bean(name = "orders")
public SimpleWsdl11Definition ordersWsdl() {
    return new SimpleWsdl11Definition(
        new ClassPathResource("orders.wsdl"));
}
~~~

This is an **alternative to the `DefaultWsdl11Definition` bean with the same name**—do not declare two `orders` beans simultaneously. `SimpleWsdl11Definition` lives in `org.springframework.ws.wsdl.wsdl11`. When publishing a static WSDL with `xsd:import` or `wsdl:import`, ensure referenced URLs/resources are also accessible or packaged per contract policy.

### 9.1. Workflow for Locking Down a WSDL

1. Design and review the XSD: QNames, request/response, types, `minOccurs/maxOccurs`, error data.
2. Use `DefaultWsdl11Definition` to generate `orders.wsdl` in development.
3. Open the exact published WSDL URL and inspect `types`, `portType`, `binding`, `service`, `soap:address`, and SOAPAction.
4. Trial-generate SOAP clients for target platforms; run XML request/response tests against a sample server.
5. Once partners confirm the WSDL, save a fixed WSDL version and publish it under change control.
6. Every contract edit must include a diff, compatibility review, and cross-version testing of old clients against the new server if old versions remain supported.

Do not compare only the XSD file. A change to service name, portType, binding, or endpoint address—even with an unchanged XSD—can still impact clients.

## 10. Common Errors When WSDL Fails to Recognize Operations

| Symptom | Cause to Check | How to Verify |
| --- | --- | --- |
| `orders.wsdl` opens but `GetOrder` is missing | Global element names don't end with suffix, or configured schema lacks the elements | Read the XSD used by the bean; check `Request`/`Response` |
| `GetOrderRequest` exists, no output | Missing `GetOrderResponse` or mismatched base stem | Inspect the live `wsdl:portType` |
| `GET /ws/orders.wsdl` returns 404 | `orders` bean missing from servlet context, wrong mapping or URL | Check `MessageDispatcherServlet`, bean name, context path |
| WSDL has operation yet SOAP POST misses endpoint | Payload QName mismatches `@PayloadRoot`, wrong servlet mapping | Log localPart/namespace URI of SOAP Body |
| `soap:address` points to localhost when called externally | `locationUri` or proxy/forwarded headers misconfigured | Fetch WSDL via public route; check HTTPS/host/path |
| Client reports invalid binding/protocol | SOAP 1.1 vs. SOAP 1.2, action/transport mismatch | Inspect `wsdl:binding`, HTTP Content-Type, SOAP Envelope |
| Client generates stub from WSDL yet marshals wrong XML | Namespace, element order, JAXB binding, or schema version drift | Compare wire XML against XSD/WSDL |
| New WSDL breaks older clients | Operation, service/port, enum, namespace, or field changed | Diff WSDL/XSD and run compatibility tests |
| Published WSDL lacks supporting schema | XSD import/include or schema collection misconfigured | Inspect `types` and live import URLs |
| `OrderFault` exists yet returned errors violate contract | Exception resolver/WS-Security fault handling differs from WSDL | Send error requests and compare fault code/detail with contract |

### 10.1. Distinguishing Four Easily Confused Items

- **WSDL download path:** GET URL typically ending in `.wsdl` and tied to the bean name.
- **SOAP invocation address:** POST URL in `soap:address`, such as `/ws`.
- **Operation name:** shared stem inferred from `GetOrderRequest` and `GetOrderResponse`, e.g., `GetOrder`.
- **On-the-wire XML element name:** actual root in SOAP Body, e.g., `{urn:example:orders:v1}GetOrderRequest`.

In Spring-WS, a clean WSDL paired with a wrong SOAP Body QName still fails to match an endpoint. Conversely, an endpoint might answer SOAP requests under some configs even if the published WSDL is missing the operation; that is not a trustworthy integration state.

## 11. Contract and Compatibility Test Matrix

| Test Case | Expected Result | Where Checked |
| --- | --- | --- |
| XSD has `GetOrderRequest` + `GetOrderResponse` | WSDL contains `GetOrder` with matching input/output | WSDL `portType` |
| XSD has `CancelOrderRequest` + `CancelOrderResponse` | WSDL contains `CancelOrder` | WSDL `portType` |
| Rename `GetOrderResponse` to `GetOrderReply` with default suffix | Operation no longer has expected output | WSDL diff; intentional test failure |
| Set suffix to `In`/`Out` for matching schema | Operation inferred with right base stem | WSDL `portType` |
| Change XML prefix `ord` while keeping URI | Payload still has the same QName | XSD and SOAP tests |
| Change namespace URI to `urn:example:orders:v2` | v1 endpoint/schema does not accept v2 automatically | Mapping + version tests |
| GET WSDL behind HTTPS reverse proxy | `soap:address` is a client-reachable URL | External WSDL inspection |
| POST XSD-valid `GetOrderRequest` | Reaches right endpoint, XSD-valid response | `MockWebServiceClient` |
| POST missing `orderId` | Rejected if XSD validation enabled | Interceptor + SOAP Fault |
| Order does not exist | Agreed business SOAP Fault | Exception resolver + client test |
| Client sends non-policy SOAPAction | Behavior consistent with configured binding/mapping | HTTP + endpoint test |
| Client generated from old WSDL calls new server | Only changes within committed compatibility bounds | Cross-version tests |
| WS-Security bad timestamp/signature | Rejected even when XML Body is XSD-valid | Security interceptor test |
| Untrusted TLS server certificate | Connection rejected per policy | Truststore/hostname test |

You can use `MockWebServiceClient` to test the server side and `MockWebServiceServer` to test SOAP clients using `WebServiceTemplate`; add XSD, SOAP Fault, and security tests in the integration environment. Tests checking only Java objects are insufficient: cross-language clients consume **WSDL and SOAP XML**, not Java classes.

### 11.1. Security Checks Accompanying WSDL

WSDL specifies bindings, addresses, and data structures; it does not verify the security of a message on its own. In enterprise environments:

- **HTTPS/TLS:** check CA, hostname, certificate expiration, and mTLS policies if used; the URL published in WSDL should match a valid connection path.
- **WS-Security:** use dedicated libraries/interceptors such as WSS4J to verify timestamps, tokens, XML signatures, or encryption per policy; never assume the presence of a `Security` header means it was verified.
- **XML security:** block XXE/external DTDs in parsers, and limit SOAP message size, XML depth, and processing resources.
- **Schema validation:** validate requests/responses against XSD while still enforcing authorization and business rules separately.
- **Fault/logging:** never expose tokens, sensitive cert info, private keys, stack traces, or sensitive payloads in WSDLs, SOAP Faults, or logs.

If a WSDL is auto-generated, schema or binding changes should be reviewed for both **attack surface** and **compatibility**, especially when adding side-effecting operations.

## 12. Practice Exercises

**Exercise 1 — Operation inference.** Given an XSD with global elements: `CreateInvoiceRequest`, `CreateInvoiceResponse`, `GetInvoiceRequest`, `GetInvoiceResult`, `InvoiceStatus`. With default suffixes, which operation has a complete input/output pair? What minimal change gives `GetInvoice` a convention-compliant response?

**Exercise 2 — Reading WSDL.** Given a `wsdl:portType` containing `GetOrder`, trace from `wsdl:input/@message` to `wsdl:message/wsdl:part/@element`, then determine the QName required in the SOAP Body. Why does the operation name not have to match the element name?

**Exercise 3 — Customizing suffixes.** A partner only publishes `QueryOrderIn` and `QueryOrderOut`. Write the two lines of Java changing the suffixes. Then state what needs to change on the endpoint if using `@PayloadRoot`.

**Exercise 4 — Deployment.** The app runs in an internal container at `http://orders:8080/ws`, while the public URL is `https://api.example.com/order-soap`. How do you verify external users can read the WSDL and call `soap:address`? Which settings are involved?

**Exercise 5 — Long-lived contracts.** Why can renaming `OrdersPort` to `OrdersPortV2` affect clients that generated stubs, even when request/response XSDs are unchanged? When should you switch from dynamic WSDL to static WSDL?

### Brief Answer Hints

1. `CreateInvoice` has a complete `Request`/`Response` pair; `GetInvoiceResult` must be renamed to `GetInvoiceResponse` if keeping default suffixes.
2. Operation is a WSDL action concept, whereas `part/@element` leads to the XML element with its QName in XSD.
3. `setRequestSuffix("In")` and `setResponseSuffix("Out")`; the endpoint must match `QueryOrderIn` with the same namespace.
4. Fetch the WSDL via the public URL, inspect HTTPS `soap:address` and real path; adjust `locationUri`, location transformation, reverse proxy, and forwarded headers.
5. The portType name is part of the WSDL API that client generators may use; static WSDL locks down the contract document once partners have approved it.

## References

- [Spring Web Services Reference — Publishing the WSDL](https://docs.spring.io/spring-ws/docs/4.0.17/reference/html/) — dynamic/static WSDL publishing mechanisms, servlet, and suffix conventions.
- [Spring-WS API — DefaultWsdl11Definition](https://docs.spring.io/spring-ws/docs/4.0.17/api/org/springframework/ws/wsdl/wsdl11/DefaultWsdl11Definition.html) — constructors and configuration setters.
- [Spring-WS API — SuffixBasedPortTypesProvider](https://docs.spring.io/spring-ws/docs/4.1.x-SNAPSHOT/api/org/springframework/ws/wsdl/wsdl11/provider/SuffixBasedPortTypesProvider.html) — recognizing input/output/fault messages by suffix.
- [Spring-WS API — SimpleWsdl11Definition](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/wsdl/wsdl11/SimpleWsdl11Definition.html) — publishing static WSDL.

**Key takeaway:** `DefaultWsdl11Definition` **infers WSDL operations from global element naming conventions in XSD**, most commonly `*Request` and `*Response`. For stable SOAP integrations, read the live published WSDL, verify operation → message → XSD QName → SOAP binding/address, and align with Spring-WS endpoints, JAXB/SOAP clients, SOAP Faults, and partner security requirements.
