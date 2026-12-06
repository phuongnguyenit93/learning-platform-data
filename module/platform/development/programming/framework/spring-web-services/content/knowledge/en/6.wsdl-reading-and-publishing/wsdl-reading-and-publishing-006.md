# SimpleWsdl11Definition and Using Approved Contracts

## 1. Context: When WSDL Is an Approved Contract

In enterprise SOAP integration projects, **WSDL** (*Web Services Description Language*) is the official interface telling partners how to call a service: which operations are provided, what XML structure messages have, which SOAP version the binding uses, where the service lives, and how errors are declared. With **Spring Web Services (Spring-WS)**'s **contract-first** approach, teams design and agree on the contract **before** implementing JAXB models, endpoints, and SOAP clients.

Two very different WSDL publishing scenarios exist:

1. **Contract generated from XSD**: the team actively designs the schema and configures Spring-WS to generate the WSDL, for example with `DefaultWsdl11Definition`. The published contract still requires verification and versioning.
2. **Approved WSDL contract**: a WSDL signed off by a partner, architecture group, or integration governance board; operation, message, binding, namespace, and fault names and structures must remain exact. In this case, `SimpleWsdl11Definition` lets Spring-WS **publish the exact static WSDL file** under version control.

The topic of this lesson is the second scenario: **reading, storing, publishing, and verifying an approved WSDL 1.1 using `SimpleWsdl11Definition`**, ensuring Java code serves the existing interface faithfully. This is also the foundation for handling compatibility, SOAP Faults, interceptors, XML/WS-Security, certificates, and stable enterprise integration testing.

### What Should You Achieve?

After this lesson, you will be able to:

- Read all parts of a WSDL 1.1 accurately, identifying the binding and operations used by clients.
- Explain why `SimpleWsdl11Definition` is needed when a WSDL is pre-approved, and how it differs from `DefaultWsdl11Definition`.
- Configure Spring-WS to publish a static WSDL file via `MessageDispatcherServlet`.
- Handle `soap:address`, schema imports, relative paths, and reverse proxies in a controlled manner.
- Map payload QNames from XSD/WSDL into JAXB, `@Endpoint`, and SOAP clients.
- Set up tests to detect contract drift before partners run into integration failures.

Running example: an `OrdersService` with operation `GetOrder`, request `GetOrderRequest`, and response `GetOrderResponse` in namespace `https://example.org/orders/v1`. All hostnames, business URIs, and orders here are illustrative and must be replaced per your real contract.

## 2. What Components Must Remain Fixed When "Approved"?

Do not treat a WSDL merely as an XML page displayed at a URL. A WSDL 1.1 describes multiple interface layers:

| Contract Layer | WSDL 1.1 Component | Impact on Clients |
|---|---|---|
| Data types | `types` with embedded XSD or `xs:import`/`xs:include` | Clients generate or validate request/response types |
| Messages | `message` and `part` | Specifies the XML element/type carried in the operation |
| Abstract interface | `portType`, `operation`, `input`, `output`, `fault` | Clients learn operations and messages to send/receive |
| Concrete protocol | `binding`, `soap:binding`, `soap:operation`, `soap:body`, `soap:fault` | SOAP version, document/literal, SOAPAction, and fault binding |
| Access point | `service`, `port`, `soap:address` | Clients determine the service URL |

Values requiring close tracking include the **QName** (*namespace URI + local name*) of XML elements, operation names, SOAPAction, data order/structure, SOAP version, address, and SOAP Fault declarations. Changing any of these can break clients that generated code from an older WSDL.

An approved contract usually comprises a **bundle of artifacts**, not just a single WSDL file:

```text
orders-contract-v1/
  orders.wsdl
  orders.xsd               (if WSDL imports external XSD)
  common-types.xsd         (if needed)
  request-samples/
  response-samples/
  fault-samples/
  security-profile.md      (if TLS/WS-Security policies apply)
  checksums.txt            (evidence of the locked version)
```

This illustrates a **delivery package**, not a requirement to create extra files in this lesson. When using a partner's real WSDL, preserve its provenance and version identifier; any change must go through re-approval per project governance.

### Why Not Regenerate the WSDL Arbitrarily?

Suppose the partner already uses `wsdl:operation name="GetOrder"` with SOAPAction `urn:example:orders:GetOrder`. If you change Java code and auto-generate a WSDL where the operation becomes `FetchOrder` or SOAPAction changes, Java may still compile cleanly while existing clients fail to call it. **The approved contract is the source of truth for correctness**, not a byproduct of Java method naming.

## 3. Reading a Static WSDL 1.1: Complete Example

This is a **minimal yet structurally complete WSDL 1.1** for SOAP 1.1 document/literal. The example **embeds XSD directly inside `wsdl:types`** to avoid import-path dependencies while learning WSDL publication. In real projects, schemas may reside in separate XSD files managed alongside the contract.

File `src/main/resources/wsdl/orders.wsdl`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="https://example.org/orders/v1"
    targetNamespace="https://example.org/orders/v1"
    name="OrdersService">

  <wsdl:types>
    <xs:schema
        targetNamespace="https://example.org/orders/v1"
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
  </wsdl:types>

  <wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="tns:GetOrderRequest"/>
  </wsdl:message>
  <wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="tns:GetOrderResponse"/>
  </wsdl:message>

  <wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
      <wsdl:input message="tns:GetOrderInput"/>
      <wsdl:output message="tns:GetOrderOutput"/>
    </wsdl:operation>
  </wsdl:portType>

  <wsdl:binding name="OrdersSoap11Binding" type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
      <soap:operation
          soapAction="urn:example:orders:GetOrder"
          style="document"/>
      <wsdl:input>
        <soap:body use="literal"/>
      </wsdl:input>
      <wsdl:output>
        <soap:body use="literal"/>
      </wsdl:output>
    </wsdl:operation>
  </wsdl:binding>

  <wsdl:service name="OrdersService">
    <wsdl:port
        name="OrdersSoap11Port"
        binding="tns:OrdersSoap11Binding">
      <soap:address location="https://api.example.org/ws"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
```

### 3.1. Tracing an Operation from WSDL to XML

To read `GetOrder` accurately, follow this reference chain:

```mermaid
flowchart TD
    A["service/port: OrdersSoap11Port"] --> B["binding: OrdersSoap11Binding"]
    B --> C["portType: OrdersPortType"]
    C --> D["operation: GetOrder"]
    D --> E["message: GetOrderInput / GetOrderOutput"]
    E --> F["XSD element: GetOrderRequest / GetOrderResponse"]
    B --> G["SOAP 1.1 + document/literal + SOAPAction"]
    A --> H["soap:address: https://api.example.org/ws"]
```

In the WSDL above:

1. `service/port` selects binding `OrdersSoap11Binding` and publishes `soap:address`.
2. `binding@type` points to `OrdersPortType`; operation `GetOrder` is bound with SOAP 1.1 document/literal.
3. `soap:operation@soapAction` specifies the value clients send in the HTTP `SOAPAction` header for this operation.
4. `wsdl:input` and `wsdl:output` point to the two `message`s.
5. Each `message/part@element` points to an **XSD global element**. This is the basis for JAXB producing the right payload QName.

**Distinguish three addresses/identifiers:**

| Value | Meaning |
|---|---|
| `https://api.example.org/ws` | **HTTP endpoint** to which clients POST requests |
| `urn:example:orders:GetOrder` | **SOAPAction** indicating intent, not a URL to connect to |
| `{https://example.org/orders/v1}GetOrderRequest` | **QName** of the XML element inside the SOAP Body |

Do not edit `soap:address` by replacing it with SOAPAction, and do not infer the XML QName solely from a Java method name. The three values belong to separate layers of the contract.

### 3.2. Request and Response Matching the WSDL

SOAP 1.1 request sent to the example endpoint:

```http
POST /ws HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
```

```xml
<env:Envelope
    xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-001</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Illustrative response:

```xml
<env:Envelope
    xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <env:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-001</ord:orderId>
      <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
  </env:Body>
</env:Envelope>
```

Because the example WSDL declares `status` as `xs:string`, XSD only verifies it is a string, **not** restricting it to `CONFIRMED`/`NEW`/`CANCELLED`. If the enterprise contract requires an enum, define an `xs:simpleType` with `xs:enumeration` and pass it through the approval workflow; do not add this constraint solely in Java code and claim the WSDL is unchanged.

**Note:** The WSDL above only illustrates the happy path and **does not yet declare typed SOAP Faults**. If the real contract has `wsdl:fault`, `soap:fault`, fault details, or WS-Security policies, preserve and test all of those declarations. Never strip out faults or policies when re-implementing a service.

## 4. How Does `SimpleWsdl11Definition` Work?

`SimpleWsdl11Definition` is an implementation of Spring-WS's `Wsdl11Definition` interface. It takes a **pre-existing WSDL 1.1 resource** and feeds that WSDL to Spring-WS's publishing mechanism. It does not design business schemas, does not auto-generate operations, and does not turn Java method names into a new contract.

Publishing flow:

```mermaid
flowchart LR
    A["Approved WSDL on classpath"] --> B["SimpleWsdl11Definition bean: orders"]
    B --> C["MessageDispatcherServlet"]
    D["GET /ws/orders.wsdl"] --> C
    C --> E["WSDL returned to client"]
    F["POST /ws SOAP request"] --> C
    C --> G["@Endpoint and endpoint mappings"]
```

These are **two separate flows**:

- **GET WSDL**: the servlet looks up the `Wsdl11Definition` bean by name and returns the contract document.
- **POST SOAP**: the servlet dispatches the SOAP Envelope to the matching endpoint via Spring-WS mappings and adapters.

Therefore, successfully publishing the WSDL **does not prove** the endpoint processes requests properly. Conversely, an endpoint passing a sample XML test **does not prove** the published WSDL matches the Java interface.

### 4.1. Comparison with `DefaultWsdl11Definition`

| Criterion | `SimpleWsdl11Definition` | `DefaultWsdl11Definition` |
|---|---|---|
| Contract source | Pre-existing **static WSDL** | **XSD** plus settings used to generate WSDL |
| Creating `portType`, `binding` | Serves exactly what the WSDL declares | Generates from request/response naming conventions and config |
| Controlling operation/soapAction | Pre-defined in the document | Depends on generation rules and generator settings |
| Best suited for | Partners requiring an approved WSDL, fixed interface | Teams controlling source XSD and accepting generated WSDL |
| Primary risk | Java implementation diverges from static WSDL contents | Generated WSDL changes unexpectedly when config or schema changes |
| Testing responsibility | Reconcile static WSDL against runtime behavior and bundled schemas | Snapshot/diff generated WSDL and verify with clients |

For example, `DefaultWsdl11Definition` typically configures `setSchema(...)`, `setPortTypeName(...)`, and `setLocationUri(...)`. When a WSDL is **already approved**, regenerating from XSD can lose details such as `message` names, `binding` configuration, specific `soapAction` values, or `wsdl:fault`. Use `SimpleWsdl11Definition` to keep the finalized document as the canonical source.

**Important note:** `SimpleWsdl11Definition` **does not validate** that the WSDL is business-accurate, XSD-valid, SOAP-version-aligned, or endpoint-accurate; those checks belong to builds, tests, and approval governance.

## 5. Configuring Spring-WS to Publish a Static WSDL

Suppose a Spring Boot project has Spring Web Services and the WSDL file at:

```text
src/main/resources/
  wsdl/
    orders.wsdl
```

When the application is packaged, the WSDL must be present on the corresponding classpath. Do not use absolute file paths existing only on a developer's machine to supply the runtime contract.

### 5.1. Registering `MessageDispatcherServlet` and the WSDL Bean

Java configuration example:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Configuration
@EnableWs
public class OrdersWsConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext applicationContext) {

        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);

        // Preserve soap:address from the approved WSDL.
        servlet.setTransformWsdlLocations(false);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        SimpleWsdl11Definition definition =
            new SimpleWsdl11Definition();
        definition.setWsdl(new ClassPathResource("wsdl/orders.wsdl"));
        return definition;
    }
}
```

With default context path and servlet mapping `/ws/*`:

- The WSDL is typically published at **`GET http://localhost:8080/ws/orders.wsdl`**.
- SOAP requests are sent to the URL advertised by `soap:address` or the deployment's endpoint URL, such as **`POST http://localhost:8080/ws`** when running locally.
- Bean name `orders` determines the published resource name **`orders.wsdl`** via `MessageDispatcherServlet`'s WSDL definition lookup mechanism.
- The classpath filename `wsdl/orders.wsdl` and bean name `orders` happen to look similar, but they are two separate settings.

The sample WSDL in section 3 advertises `https://api.example.org/ws`. Because the config example **disables location transformation**, a client reading the local WSDL will still see `https://api.example.org/ws`, not localhost. This is **intentional** when keeping the approved address fixed; for local testing, clients must **override the endpoint URL** via test configuration without modifying the locked contract.

### 5.2. Why Enabling or Disabling `transformWsdlLocations` Must Be Intentional

`MessageDispatcherServlet` supports `setTransformWsdlLocations(true)` to rewrite SOAP service addresses in the returned WSDL based on the incoming request. This helps when the app runs behind a reverse proxy or uses environment-specific hostnames.

However, if partners **approved the exact WSDL content and `soap:address`**, runtime rewriting can make the server's output **differ from the approved copy**. Decide explicitly:

| Policy | Implementation | What Must Be Verified |
|---|---|---|
| Service address is an **immutable** part of the contract | Keep `setTransformWsdlLocations(false)`; configure the right published URL | Clients can call the address written in the WSDL |
| Allow changing **only address per environment** | Enable transform per integration rules | Returned WSDL uses the right public host, scheme, port, and path |
| Each environment has its own approved WSDL | Package/deploy environment-specific artifacts | Each deployment matches its respective approved contract |

Do not enable transform by default merely because the app sits behind a proxy. If the reverse proxy does not pass proper forwarded headers and the app does not process them safely, the WSDL can advertise internal URLs, HTTP instead of HTTPS, wrong ports, or wrong context paths. When rewriting is enabled, test **against the actual public address** and inspect the exact `soap:address` returned.

### 5.3. Published URL Name and SOAP Endpoint Are Two Different Things

A client typically fetches `/ws/orders.wsdl` via HTTP GET to read the contract, then sends SOAP via HTTP POST to the `soap:address location` address. Never send SOAP POSTs to `*.wsdl` URLs unless an external system is designed unusually and explicitly specifies so.

Renaming the bean from `orders` to `ordersV1` changes the document path to `/ws/ordersV1.wsdl`. Even if the WSDL contents inside stay unchanged, **the contract download URL** used by partners can break. Therefore, include the WSDL publication URL in compatibility checks.

## 6. How Must Static WSDL with `xs:import` or `wsdl:import` Be Packaged?

Section 3's example embeds the entire XSD inside `wsdl:types`. In real enterprise contracts, splitting schemas across multiple files is common:

```xml
<wsdl:types
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:schema>
    <xs:import
        namespace="https://example.org/orders/v1"
        schemaLocation="ordersSchema.xsd"/>
  </xs:schema>
</wsdl:types>
```

This is an **illustrative fragment**, used when the imported schema's namespace differs from the importing schema's namespace. For multiple XSDs sharing the same namespace, `xs:include` can be used per XSD rules. `wsdl:import` at the WSDL level is for importing **other WSDL definitions**, distinct from `xs:import`.

### 6.1. Paths in WSDL Must Resolve from Where Clients Download It

Suppose the WSDL is downloaded from:

```text
https://api.example.org/ws/orders.wsdl
```

The relative reference `schemaLocation="ordersSchema.xsd"` is normally resolved by clients to:

```text
https://api.example.org/ws/ordersSchema.xsd
```

If the server returns 404 for this XSD, clients may **fail to generate code** even though the main WSDL downloads cleanly. When approving a contract, verify the **entire import/include tree**, including deeply nested imports, not just `orders.wsdl`.

### 6.2. Publishing XSD Through the Same Servlet

Spring-WS can publish XSDs from `XsdSchema` beans. For example, in the same Spring configuration, if you want the URL `ordersSchema.xsd`:

```java
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Bean(name = "ordersSchema")
public XsdSchema ordersSchema() {
    return new SimpleXsdSchema(
        new ClassPathResource("xsd/orders.xsd"));
}
```

With servlet mapping `/ws/*`, a bean named `ordersSchema` can be published at **`/ws/ordersSchema.xsd`** via `MessageDispatcherServlet`'s schema publishing mechanism. This name must match the path in the WSDL or be mapped via a stable route. When further schema imports/includes exist, ensure nested paths also resolve properly.

**Note:** the code block above is **optional for contracts with split XSD files**; section 3's WSDL already embeds the schema and needs no extra XSD bean. If the contract uses multiple schemas, you may need `XsdSchemaCollection` or an appropriate resource-serving setup and test every URL. Do not arbitrarily edit `schemaLocation` in an approved WSDL just to fit a casual classpath layout; define packaging and publishing conventions upfront.

### 6.3. Publishing WSDL Does Not Mean Clients Can Read Internal Resources

`ClassPathResource("xsd/orders.xsd")` only tells the **server application** where to read the resource. External browsers/clients cannot access resources inside a JAR directly; they can only fetch content via an HTTP endpoint exposed by the server or from a separate artifact package.

For clients generating code in **offline** CI builds, provide a WSDL + XSD bundle or XML catalog/resource resolver so imports resolve without hitting production URLs. This reduces build-time dependency on target service uptime.

## 7. From Approved WSDL to JAXB and Spring-WS Endpoints

A static contract only solves **interface publication**. The implementation team still needs to generate JAXB models from XSD and build endpoints to handle the declared elements.

```mermaid
flowchart LR
    A["Approved WSDL/XSD"] --> B["Generate JAXB / XML DTOs"]
    B --> C["Spring-WS @Endpoint"]
    C --> D["Domain service"]
    D --> C
    C --> E["SOAP response / fault"]
    A --> F["Contract tests"]
    E --> F
```

### 7.1. Generating JAXB from the Contract Schema

For WSDLs with embedded XSDs, the build pipeline can **extract the approved schema** or use a compatible WSDL client generator. For WSDLs importing standalone XSDs, XJC/JAXB plugins can generate classes directly from those XSDs. Crucially, **do not hand-write an "approximately similar" XSD** to generate Java classes, because any difference in namespace, `xs:sequence` order, `nillable`, or attribute types can cause wire XML to violate the contract.

Example assuming the tool generates classes:

```text
org.example.orders.contract.GetOrderRequest
org.example.orders.contract.GetOrderResponse
org.example.orders.contract.ObjectFactory
```

Exact class names, `@XmlRootElement`, `JAXBElement`, and namespace metadata depend on the real schema/bindings. With Spring Boot 3 and Spring-WS 4, the JAXB API package is **`jakarta.xml.bind`**; older Spring apps may use `javax.xml.bind`. Choose a generator compatible with your Java/Spring version to avoid compile/runtime errors.

### 7.2. Endpoint Routing by Request QName

Example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NS = "https://example.org/orders/v1";
    private final OrdersService ordersService;

    public OrdersEndpoint(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        Order order = ordersService.findById(request.getOrderId());
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setStatus(order.status());
        return response;
    }
}
```

This is illustrative code: `OrdersService`, `Order`, and the JAXB model must be implemented/generated separately; the return type of `order.status()` must match the JAXB setter. When the generator uses `JAXBElement` for the root, handle wrapping via `ObjectFactory` instead of forcing the framework to accept a non-root class.

Key points to remember:

- `@Endpoint` marks a bean handling SOAP messages; distinct from `@RestController` in Spring MVC.
- `@PayloadRoot` uses the **namespace and local name** of the root element in the SOAP Body. In the example WSDL, this is `{https://example.org/orders/v1}GetOrderRequest`.
- The Java method name `getOrder` does not dictate the operation published in the **static WSDL**.
- JAXB maps XML data into objects, but does not enforce all **XSD facets** unless schema validation is enabled.
- A properly working endpoint must return a payload with the right QName `GetOrderResponse` and types/formats matching the signed-off WSDL/XSD.

### 7.3. Validation and SOAP Faults per Contract

Spring-WS provides `PayloadValidatingInterceptor` to validate requests/responses against the contract XSD. This is the structural validation layer: namespaces, types, element order, required fields, `minOccurs`, `nillable`, `enumeration`, and other facets.

Beyond validation, align on error handling:

| Error Type | Contract Alignment and Behavior |
|---|---|
| Payload violates XSD | Rejected before business logic; SOAP Fault per configuration |
| Order ID does not exist | Business SOAP Fault or error response type described by the contract |
| Server error | SOAP Fault matching SOAP version, without leaking stack traces or secrets |
| Wrong SOAPAction or SOAP version | Do not silently route to another operation; reject/investigate per binding |
| Auth/signature failure | Blocked per security policy, never reaching the business endpoint |

If the approved WSDL declares specific `wsdl:fault` and `soap:fault` definitions, Java must **produce fault details matching the XML type**; an arbitrary exception message or JSON response does not satisfy the contract. You can use `SoapFaultAnnotationExceptionResolver` or a custom resolver to map exceptions to SOAP Faults, and test the actual fault XML.

**Caution:** a static WSDL file does not automatically configure fault resolvers, validation interceptors, or WS-Security; those are separate runtime components that must be wired to enforce the contract.

## 8. SOAP Clients Consuming the Published Contract

Clients can be generated from WSDL using tooling suited to the partner's stack (such as Apache CXF, JAX-WS tooling, or .NET). A Spring-WS client can use `WebServiceTemplate` and JAXB models to invoke the same operation.

For the SOAP 1.1 WSDL in section 3, the basic HTTP metadata is:

```http
POST /ws HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
```

Illustrative Spring-WS client:

```java
String endpoint = "https://api.example.org/ws";
String action = "urn:example:orders:GetOrder";

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-001");

Object result = webServiceTemplate.marshalSendAndReceive(
    endpoint,
    request,
    new SoapActionCallback(action)
);

GetOrderResponse response = (GetOrderResponse) result;
```

`webServiceTemplate` needs a JAXB marshaller/unmarshaller and an appropriate SOAP message factory. `SoapActionCallback` sets the SOAP action; it does not convert SOAP 1.1 into SOAP 1.2. If JAXB generates roots via `JAXBElement`, wrap/unwrap via `ObjectFactory` and check the return type rather than casting blindly as in the snippet.

**Note:** `soapAction` differs from `soap:address`. A client can **override the endpoint URL** for test/staging while keeping the same SOAPAction, payload QName, and binding—provided overriding is permitted by integration policy.

In real systems, clients also need connection/read timeouts, SOAP Fault handling, TLS truststores, authentication, mTLS certificates, or WS-Security per contract. Retries should only be applied to operations with appropriate safety/idempotency; a state-mutating SOAP call is not automatically safe to repeat.

## 9. Protecting Approved Contracts Across the Release Lifecycle

Static WSDL stability comes from **artifact governance and testing processes**, not merely picking a Spring bean.

### 9.1. Intake, Locking, and Deployment Workflow

```mermaid
flowchart TD
    A["Receive WSDL, XSD, and security profile from partner"] --> B["Inspect structure, namespaces, imports, and binding"]
    B --> C["Approve: version + checksum + sample XMLs"]
    C --> D["Package into managed source/artifact"]
    D --> E["SimpleWsdl11Definition publishes WSDL"]
    E --> F["HTTP integration test + contract test + security test"]
    F --> G{"Matches contract and independent client?"}
    G -->|Yes| H["Controlled release"]
    G -->|No| I["Fix implementation/config or request contract change approval"]
    I --> F
```

A practical workflow:

1. **Intake:** obtain the exact versioned WSDL/XSD and security policy from an authorized source; verify package integrity.
2. **Version locking:** store in version control or a controlled artifact repository, recording version/tag, checksum, and approval record; do not manually edit approved documents during builds.
3. **Contract reading:** identify operations, inputs/outputs/faults, message QNames, SOAP version, SOAPAction, endpoint address, schema imports, and WS-Security policies if present.
4. **Implementation:** generate JAXB from the contract schema, build endpoints and resolvers; publish the static WSDL with `SimpleWsdl11Definition`.
5. **Verification:** fetch the WSDL via its public URL, download all imports, send real requests, verify responses/faults, and run consumer contract tests.
6. **Release:** link code version, WSDL/XSD version, and test results; maintain a rollback plan and keep old endpoints running if needed.

### 9.2. Change Control

| Change | Initial Assessment | Action |
|---|---|---|
| Change Java implementation only, XML unchanged | Likely non-breaking to contract | Run contract regression tests |
| Add a required field to request XSD | Usually breaks existing clients | Bump version or obtain compatibility approval |
| Rename `wsdl:operation` | Can break generated client code | Re-approve contract and test consumers |
| Change SOAPAction | May be rejected by gateways/clients | Verify binding and partner policies |
| Change `targetNamespace` or payload QName | Typically a breaking change | Version namespace/endpoint, plan migration |
| Change `soap:address` | Payload unchanged, can break connectivity/TLS/firewalls | Confirm per-environment endpoint configuration |
| Change `xs:import schemaLocation` | May prevent clients from fetching schema | Test import tree both online and offline |
| Switch SOAP 1.1 to SOAP 1.2 | Changes envelope, media type, fault, and action | Use matching binding and test thoroughly |
| Change signature/certificate policy | Can prevent clients from authenticating | Approve security profile and test cert rotation |

Do not conclude a change is guaranteed "compatible" just because an optional field was added; clients with static generated classes or strict validation may reject new elements. For long-lived integrations, test against real consumers or consumer-faithful environments.

### 9.3. Securing WSDL and XSD Content

WSDL/XSD are interface description documents. Publishing them over HTTP(S) is often intentional so partners can generate clients. Never accidentally embed:

- Internal addresses, admin hostnames, or non-public ports.
- Tokens, passwords, private keys, keystore/truststore contents, or real personal data.
- Untrusted or uncontrolled schema import URLs, causing external network dependencies during parsing.

Use HTTPS appropriately, apply access controls to document downloads if required by security policy, harden XML parsers against XXE/external entities, and enforce payload size limits. If contracts are digitally signed or checksummed in approval workflows, assess how any rewriting/re-publishing affects integrity verification.

## 10. Testing WSDL Publication and SOAP Execution

### 10.1. Minimal Check Suite Over Real HTTP

When the application runs locally or in a test environment, inspect the WSDL:

```bash
curl -i "http://localhost:8080/ws/orders.wsdl"
```

Checklist:

- HTTP succeeds and body contains a valid WSDL 1.1 document.
- `definitions@targetNamespace` matches the contract.
- `OrdersPortType/GetOrder`, `OrdersSoap11Binding`, and `soapAction="urn:example:orders:GetOrder"` are present.
- `soap:address@location` matches **the environment's publishing policy**; if transform is off, it must match the static WSDL file.
- `xs:import`, `xs:include`, and `wsdl:import` references are reachable by clients or resolvable via an offline bundle.

Send a real SOAP call using `get-order.xml` containing the request Envelope from section 3:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:example:orders:GetOrder"' \
  --data-binary @get-order.xml
```

A valid response must contain a SOAP 1.1 Envelope and `GetOrderResponse` conforming to the approved schema. You may need to configure/stub `OrdersService` to return deterministic test data. Different shells have different quoting rules; the command above uses POSIX-compatible shell syntax.

### 10.2. Required Test Layers

| Test Layer | Target | Expected Evidence |
|---|---|---|
| Structural XML/WSDL | WSDL 1.1 and dependent XSDs | Parses cleanly, QNames/refs exist, binding and schema are valid |
| Contract snapshot/diff | Approved file vs. packaged/published file | No unauthorized differences |
| Publication test | GET `/ws/orders.wsdl` and schema URLs | Succeeds over real HTTP(S), all imports complete |
| Endpoint test | SOAP Body sent to Spring-WS `@Endpoint` | Selects right handler, returns valid XML |
| JAXB test | Marshalling/unmarshalling | Exact root element, namespace, ordering, values, and attributes |
| Fault test | Malformed request, missing order, server error | SOAP Fault/code/detail comply with contract |
| Security test | TLS, mTLS, WS-Security if present | Valid requests succeed, bad signatures/tokens are blocked |
| Interoperability test | Cross-platform client | Generates code from WSDL and handles responses/faults |
| Proxy/staging test | URL from external network | No internal URLs leaked; right scheme/host/path/cert |

**Key takeaway:** direct unit tests on endpoint Java methods do not test WSDL publication. `MockWebServiceClient` tests the SOAP pipeline inside the Spring context, but does not replace HTTP GET metadata/HTTP POST tests through servlets and proxies. Both are needed when a contract is approved for external integration.

### 10.3. Designing Automatable Checks

A CI workflow can verify:

```text
1. Parse WSDL/XSD and resolve imports
2. Compare WSDL snapshot against approved baseline (allowlisting approved location transforms)
3. Trial-generate a client from the packaged WSDL
4. JAXB round-trip against sample XMLs
5. Start test application and GET WSDL/XSD
6. POST SOAP happy-path and negative cases
7. Schema-validate SOAP responses/faults
8. Verify HTTPS/proxy/security policies in integration environment
9. Archive results + WSDL version as CI artifacts
```

If policy allows `soap:address` to vary by environment, **separate logical content comparison from address comparison**: verify the only differences are in allowed fields and that the new address value is valid. If the contract requires byte-for-byte identity, keep rewriting off and record checksums of both the source file and live HTTP output to catch formatting/XML serialization drift.

## 11. Troubleshooting Common Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| `GET /ws/orders.wsdl` returns 404 | Wrong servlet mapping, wrong WSDL bean name, or context path | Inspect `orders` bean, `/ws/*`, application context |
| WSDL fetched from server has localhost address | `soap:address` not finalized or reverse proxy rewrite misconfigured | Fetch raw WSDL from public URL; check forwarded headers |
| WSDL works but imported `*.xsd` returns 404 | Schema not published or wrong `schemaLocation` | Fetch every import URL and dependency tree |
| Client generator reports "undefined message/element" | WSDL references wrong QName or import fails to resolve | Check `targetNamespace`, prefixes, and `wsdl:part@element` |
| SOAP POST reports "No endpoint mapping" | `@PayloadRoot` mismatches Body QName or endpoint bean unregistered | Inspect live XML, annotations, and Spring context |
| HTTP 415 or SOAP `VersionMismatch` | Media type / SOAP Envelope differs from published binding | Check SOAP 1.1 `text/xml` and Envelope namespace |
| Server returns fault even though WSDL is right | Runtime logic, validation, or security policy rejecting request | Read SOAP Fault safely, check logs with correlation ID |
| Client SOAPAction mismatch | Sent action differs from `soap:operation@soapAction` | Capture HTTP headers, compare with approved WSDL |
| Static WSDL is right but response violates XSD | JAXB model or endpoint diverges from contract | Enable response schema validation and test samples |
| External client fails, internal Spring client works | Both share the same deviation or use different profiles | Trial-generate independent client, check WS-I/WS-Security |
| Existing clients break after deployment | WSDL/XSD artifact, URL, or policy changed | Diff release, roll back, or serve versions in parallel |

A practical investigation sequence:

1. Fetch the **live WSDL from the exact URL clients use**, and compare against the approved copy.
2. Identify the binding selected by the client, SOAP version, operation, SOAPAction, input QName, and endpoint address.
3. Capture HTTP requests/responses at metadata and sanitized XML levels.
4. Check servlet routing, endpoint mapping, schema validation, fault resolvers, and security interceptors.
5. Use a second client or independent SOAP tool to separate client-specific issues from contract issues.
6. Add a regression test reproducing the bug before fixing it.

## 12. Practice Exercise: Publishing a Static Contract for `GetOrder`

Suppose the integration team approved the WSDL in section 3. Follow these steps in order:

1. **Store the contract:** place `orders.wsdl` in `src/main/resources/wsdl/`, recording version and hash per project process.
2. **Configure Spring-WS:** create a `SimpleWsdl11Definition` bean named `orders` and register `MessageDispatcherServlet` at `/ws/*`.
3. **Decide address policy:** keep `transformWsdlLocations=false` when the WSDL must remain fixed; configure an endpoint URL override for local tests.
4. **Generate JAXB:** use the XSD inside the WSDL to generate request/response types; verify QNames and element ordering.
5. **Implement endpoint:** create a handler receiving `GetOrderRequest` and returning `GetOrderResponse`; do not alter approved operations/schemas.
6. **Test GET:** fetch `/ws/orders.wsdl` and check binding, SOAPAction, and `soap:address`.
7. **Test POST:** send a SOAP 1.1 Envelope with `SOAPAction: "urn:example:orders:GetOrder"`, confirming the response matches.
8. **Negative tests:** wrong namespace, missing `orderId`, wrong SOAP version, order not found.
9. **Interoperability tests:** generate a cross-platform client from the WSDL fetched via the public URL; verify happy path and faults.
10. **Change test:** intentionally alter `soapAction` or QName in a trial branch and prove contract diff/tests catch it; restore the approved version before release.

### Self-Check Questions

1. Why are `SimpleWsdl11Definition` and a working WSDL URL not enough to prove the SOAP endpoint works?
2. How does renaming the `orders` bean affect the WSDL URL? Does it necessarily change operations inside the document?
3. Why are `soap:address location` and `soapAction` not interchangeable?
4. If an approved WSDL file has `xs:import schemaLocation="common.xsd"`, where will a client accessing the WSDL over the network look for the schema?
5. When should `setTransformWsdlLocations(true)` be enabled, and what approval conditions are needed?
6. If a client works with the server's JAXB classes while a .NET client fails, what details should you inspect?
7. When a WSDL is frozen, is adding a required field to the XML request in server code allowed? Why or why not?

## 13. Definition of Done for an Approved WSDL Contract

A Spring-WS service using `SimpleWsdl11Definition` should only be marked done when the following evidence is available:

- [ ] **Canonical source:** approved WSDL 1.1 and dependent XSDs exist, with documented version, provenance, checksum, and permitted change scope.
- [ ] **Publication:** `SimpleWsdl11Definition` reads the right resource; WSDL and XSD URLs download cleanly from the client's network.
- [ ] **Consistency:** namespaces, operations, messages, bindings, SOAPAction, faults, and `soap:address` match the agreed policy.
- [ ] **Implementation:** JAXB models and `@Endpoint` accurately execute contract XML inputs/outputs; payloads undergo schema validation.
- [ ] **Security:** HTTPS, WS-Security/X.509, XML parser hardening, and error messages are configured per integration requirements.
- [ ] **Compatibility:** tested with at least one independent client; responses, SOAP Faults, and invalid data cases behave properly.
- [ ] **Regression:** CI detects unintended WSDL/XSD changes and archives test evidence for every release.

**Conclusion:** `SimpleWsdl11Definition` is the right choice when **a WSDL is pre-approved and must be published verbatim from the source contract**. It handles **publishing the interface document**, whereas JAXB, endpoints, validation, SOAP Faults, and security handle **executing that interface**. A stable enterprise SOAP integration requires keeping both sides aligned and verifying them with reproducible tests.

## 14. References

- [Spring Web Services — SimpleWsdl11Definition API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/wsdl/wsdl11/SimpleWsdl11Definition.html): interface and how static WSDL files are served.
- [Spring Web Services — MessageDispatcherServlet API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/transport/http/MessageDispatcherServlet.html): SOAP servlet mechanism, WSDL/schema publication, and location transformation.
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): Spring-WS contract-first, WSDL, endpoints, JAXB, validation, and clients.
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/wsdl.html): semantics of `types`, `message`, `portType`, `binding`, `service`, and SOAP bindings.
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/) and [Part 2: Datatypes](https://www.w3.org/TR/xmlschema-2/): structures, data types, QNames, import/include, and validation constraints.
- [WS-I — Basic Profile 1.1](https://www.ws-i.org/Profiles/BasicProfile-1.1-2004-08-24.html): interoperability rules for exchanging SOAP 1.1/WSDL across heterogeneous platforms.
