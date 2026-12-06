# Distinguishing JAXB Data Classes from JAX-WS Service Proxies

In a **contract-first** **Spring Web Services (Spring-WS)** SOAP project, developers often see classes generated from XSD/WSDL and assume all of them are "SOAP clients." In reality, **JAXB data classes** and **JAX-WS service proxies** perform two distinct jobs: one describes **XML data shapes**, while the other provides a **network API to invoke SOAP operations**.

Distinguishing them properly helps you pick the right code generation tool, avoid package/API mismatches, design endpoints and SOAP clients faithful to the contract, and troubleshoot at the right layer when encountering SOAP Faults, wrong QNames, marshalling errors, or WS-Security issues. This lesson belongs to the **JAXB Code Generation** chapter, focusing on that distinction and how the components fit into the Spring-WS ecosystem. Class and operation names in the examples are illustrative; actual Java names depend on the XSD, WSDL, and generator configuration.

## 1. Two Different Questions: What Is the XML Data vs. How Is the Service Called?

A SOAP contract typically pairs an **XSD** (describing elements and complex types) with a **WSDL 1.1** (describing messages, operations, bindings, and services/ports). From these, different artifacts can be generated:

| Question | JAXB Data Classes | JAX-WS Service Proxy |
| --- | --- | --- |
| What are they generated from? | Primarily **XSD**; also produced indirectly when a tool reads a WSDL embedding or referencing XSDs. | **WSDL** definitions including messages, portTypes, bindings, and services. |
| Primary responsibility | Represent XML data as Java objects plus marshalling/unmarshalling rules. | Invoke SOAP operations against an endpoint; manage invocation, transport, SOAP messages, and response/fault mapping via runtime. |
| Common classes | `CreateOrderRequestType`, `CreateOrderResponseType`, `ObjectFactory`, `package-info.java`, `JAXBElement`. | `OrdersService` class with `@WebServiceClient`, port interface with `@WebService`, `@WebMethod` methods, and wrapper/fault classes. |
| Built-in HTTP/SOAP client? | **No**: JAXB objects are pure data and cannot send HTTP requests. | **Yes via JAX-WS runtime**: caller uses service/port proxies to execute calls. |
| Usable inside Spring-WS? | **Yes**: commonly used with `Jaxb2Marshaller`, `WebServiceTemplate`, and endpoints. | Can act as a **separate JAX-WS client** calling a Spring-WS endpoint if binding/WSDL match, though Spring-WS does not require JAX-WS proxies. |
| Validates all XSD facets by default? | Never assume so; enable validation explicitly when enforcing facets. | Never assume so merely from calling a port; depends on runtime and validation config. |
| Impact of changing WSDL endpoint | JAXB DTOs can stay unchanged if the XSD is unchanged. | Proxies may need WSDL/address/binding updates if transport or operation contracts shift. |

Examine the flow from contract to service invocation:

~~~mermaid
flowchart TD
    A["orders.xsd: elements/types"] --> B["XJC / JAXB binding compiler"]
    B --> C["JAXB model: request, response, ObjectFactory"]
    W["orders.wsdl: message/portType/binding/service"] --> D["wsimport / JAX-WS tooling"]
    A --> D
    D --> E["JAX-WS Service + port interface"]
    D --> F["JAXB value types"]
    C --> G["Spring-WS Jaxb2Marshaller"]
    G --> H["WebServiceTemplate or @Endpoint"]
    E --> I["JAX-WS runtime proxy"]
    I --> J["SOAP HTTP request/response"]
    H --> J
~~~

The diagram shows two common client paths: **Spring-WS with `WebServiceTemplate` + JAXB**, or **JAX-WS with `Service` + port proxy**. Both can exchange SOAP messages conforming to the same WSDL/XSD, yet code organization, interceptor configuration, and error handling differ.

## 2. Sample Contract: XSD Defines Data, WSDL Defines Calls

Suppose a provider implements the `CreateOrder` operation in business namespace `urn:example:orders:v1`. A concise, structurally complete `orders.xsd` looks like:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

  <xs:complexType name="CreateOrderRequestType">
    <xs:sequence>
      <xs:element name="clientOrderId" type="xs:string"/>
      <xs:element name="amount" type="xs:decimal"/>
    </xs:sequence>
  </xs:complexType>

  <xs:complexType name="CreateOrderResponseType">
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
      <xs:element name="status" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="CreateOrderRequest"
              type="ord:CreateOrderRequestType"/>
  <xs:element name="CreateOrderResponse"
              type="ord:CreateOrderResponseType"/>
</xs:schema>
~~~

The two `complexType` definitions describe **data types**. The two global `xs:element` declarations define the **root elements** when XML appears inside the SOAP Body. Because the types are named explicitly, JAXB tooling can generate `CreateOrderRequestType` and `CreateOrderResponseType` along with `ObjectFactory` methods creating `JAXBElement` instances for the global elements.

A corresponding conceptual WSDL 1.1 excerpt:

~~~xml
<!-- These snippets sit inside a WSDL that has already declared
     matching wsdl, soap, tns, and schema prefixes. -->
<wsdl:message name="CreateOrderRequestMessage">
  <wsdl:part name="parameters" element="tns:CreateOrderRequest"/>
</wsdl:message>

<wsdl:message name="CreateOrderResponseMessage">
  <wsdl:part name="parameters" element="tns:CreateOrderResponse"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
  <wsdl:operation name="CreateOrder">
    <wsdl:input message="tns:CreateOrderRequestMessage"/>
    <wsdl:output message="tns:CreateOrderResponseMessage"/>
  </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType">
  <soap:binding style="document"
                transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="CreateOrder">
    <soap:operation soapAction="urn:example:orders:v1/CreateOrder"/>
    <wsdl:input><soap:body use="literal"/></wsdl:input>
    <wsdl:output><soap:body use="literal"/></wsdl:output>
  </wsdl:operation>
</wsdl:binding>

<wsdl:service name="OrdersService">
  <wsdl:port name="OrdersSoap11Port"
             binding="tns:OrdersSoap11Binding">
    <soap:address location="https://api.example.test/ws"/>
  </wsdl:port>
</wsdl:service>
~~~

This is an **illustrative WSDL excerpt**, not a standalone WSDL document: `wsdl:definitions`, `wsdl:types` (or XSD imports), namespace declarations, and other definitions are still needed in a real file. The XSD/WSDL pair splits responsibilities as follows:

- `xs:complexType` and `xs:element`: what shape data must take and which namespace it belongs to.
- `wsdl:message` and `wsdl:portType`: which messages an operation receives and returns.
- `wsdl:binding`: which SOAP version, transport, style/use, and action to use.
- `wsdl:service/wsdl:port/soap:address`: the published service endpoint URL for clients.

Therefore, **reading the XSD alone is not enough to know which URL to HTTP POST to, and having JAXB DTOs alone is not enough to invoke an operation**.

## 3. What Does XJC Generate from XSD?

**XJC** is the standard name for the JAXB schema compiler: it takes an XSD and generates Java sources representing XML. In modern environments, the tool resides in the matching JAXB tooling/plugin distribution; it is not bundled by default in modern JDKs.

An illustrative command once a compatible `xjc` binary, output directory, and XSD file are present:

~~~text
xjc -d target/generated-sources/jaxb \
    -p com.example.orders.xml \
    src/main/resources/xsd/orders.xsd
~~~

The `\` symbol indicates line continuation for readability; exact line-continuation syntax depends on your shell. In automated builds, use a Maven/Gradle plugin to keep JAXB versions, packages, and output directories consistent rather than requiring every developer to run commands manually across machines.

Generated files may include:

~~~text
target/generated-sources/jaxb/
└── com/example/orders/xml/
    ├── CreateOrderRequestType.java
    ├── CreateOrderResponseType.java
    ├── ObjectFactory.java
    └── package-info.java
~~~

Depending on the XSD style, binding customizations, and generator version, classes may have different names or include additional annotations, enums, or adapters. Do not treat the file list above as a rigid rule for every schema.

### 3.1. A JAXB DTO Represents Data, Not a Service

Abbreviated code illustrating the role (not verbatim output of a specific XJC version):

~~~java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlType;
import java.math.BigDecimal;

@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(
    name = "CreateOrderRequestType",
    propOrder = {"clientOrderId", "amount"}
)
public class CreateOrderRequestType {
    protected String clientOrderId;
    protected BigDecimal amount;

    public String getClientOrderId() {
        return clientOrderId;
    }
    public void setClientOrderId(String value) {
        this.clientOrderId = value;
    }
    public BigDecimal getAmount() {
        return amount;
    }
    public void setAmount(BigDecimal value) {
        this.amount = value;
    }
}
~~~

- `@XmlType` describes the **XML type** and child element order per schema.
- `@XmlAccessorType(XmlAccessType.FIELD)` tells JAXB how to access data for marshalling/unmarshalling.
- `BigDecimal` fits `xs:decimal`; exact types depend on mappings and custom bindings.
- The class **has no network-calling `createOrder()` method**, knows nothing about `https://api.example.test/ws`, and does not build SOAP Envelopes.

Using DTOs as system *domain entities* also warrants caution. DTOs reflect a partner contract and can carry schema-imposed field names, namespaces, and numeric types. Domain models may need immutability, business invariants, or different state models; place a translation layer between JAXB DTOs and domain models to avoid coupling business code to external contracts.

### 3.2. `ObjectFactory` and `JAXBElement` for Representing Root Elements

With a named `xs:complexType` `CreateOrderRequestType` and global `xs:element` `CreateOrderRequest`, JAXB generators typically produce a factory and an element declaration representing the QName. Illustrative usage:

~~~java
import java.math.BigDecimal;
import jakarta.xml.bind.JAXBElement;

ObjectFactory factory = new ObjectFactory();

CreateOrderRequestType request =
        factory.createCreateOrderRequestType();
request.setClientOrderId("WEB-20261127-0042");
request.setAmount(new BigDecimal("1250000.00"));

JAXBElement<CreateOrderRequestType> root =
        factory.createCreateOrderRequest(request);
~~~

`request` holds the **data values**, while `root` adds the **XML element name** `{urn:example:orders:v1}CreateOrderRequest`. When marshalling a class without `@XmlRootElement`, you often need `JAXBElement` to identify the root element. Not every generated class has `@XmlRootElement`; inspect the exact generated classes and `ObjectFactory`.

`package-info.java` typically contains `@XmlSchema` declaring the package namespace and `elementFormDefault`. A class with accurate fields wrapped under the wrong QName will still violate the SOAP client or endpoint contract.

## 4. What Does `wsimport` Generate from WSDL?

**`wsimport`** is the familiar JAX-WS ecosystem tool that reads WSDLs and generates Java client code. It processes the **service contract** in WSDL while invoking JAXB bindings to generate data classes from XSDs embedded in or referenced by the WSDL. Depending on Jakarta XML Web Services or legacy JAX-WS versions, tooling may be a standalone CLI or a build plugin.

Conceptual example once a compatible tool, output folder, and reachable WSDL 1.1 are ready:

~~~text
wsimport -keep \
    -s target/generated-sources/jaxws \
    -p com.example.orders.soap \
    https://api.example.test/ws/orders.wsdl
~~~

The command is wrapped for readability; replace `\` with your shell's line-continuation syntax. The example uses a placeholder `example.test` hostname and cannot call a live server. In enterprise integration, generate clients from **version-controlled WSDL/XSD files** or trusted contract URLs rather than depending on a live network endpoint on every build.

Generated artifacts may look like:

~~~text
com/example/orders/soap/
├── OrdersService.java            (JAX-WS service class)
├── OrdersPortType.java           (service endpoint interface)
├── CreateOrderRequestType.java   (JAXB request data)
├── CreateOrderResponseType.java  (JAXB response data)
├── ObjectFactory.java            (JAXB XML element factories)
├── package-info.java
└── ...                            (wrappers, exceptions, or metadata)
~~~

**There is no rule that `wsimport` must generate a class literally named `OrdersProxy`.** JAX-WS normally generates a `Service` class from the WSDL, and the runtime creates a **port proxy** when `get...Port()` is called. The proxy's concrete class is a runtime implementation; the port's Java interface is the programming contract used by the client.

### 4.1. `@WebServiceClient` and the Port Interface Form the Service Access Layer

Illustrative sketch of the `Service` class, omitting WSDL metadata and secondary constructors:

~~~java
import jakarta.xml.ws.Service;
import jakarta.xml.ws.WebServiceClient;
import javax.xml.namespace.QName;

@WebServiceClient(
    name = "OrdersService",
    targetNamespace = "urn:example:orders:v1"
)
public class OrdersService extends Service {
    // Constructors and WSDL metadata are supplied by the generator.

    public OrdersPortType getOrdersSoap11Port() {
        return super.getPort(
            new QName(
                "urn:example:orders:v1",
                "OrdersSoap11Port"
            ),
            OrdersPortType.class
        );
    }
}
~~~

This is only a **structural sketch**, not a standalone runnable class: in practice, `Service` needs constructors calling `super(wsdlLocation, serviceQName)` or equivalent metadata. Exact getter names and QNames depend on the WSDL file.

The port interface usually carries JAX-WS annotations such as:

~~~java
import jakarta.jws.WebMethod;
import jakarta.jws.WebService;
import jakarta.jws.soap.SOAPBinding;

@WebService(
    name = "OrdersPortType",
    targetNamespace = "urn:example:orders:v1"
)
@SOAPBinding(
    parameterStyle = SOAPBinding.ParameterStyle.BARE
)
public interface OrdersPortType {

    @WebMethod(
        operationName = "CreateOrder",
        action = "urn:example:orders:v1/CreateOrder"
    )
    CreateOrderResponseType createOrder(
            CreateOrderRequestType request);
}
~~~

This illustrates the **shape** of a service endpoint interface without claiming `wsimport` always generates that exact method signature. With `document/literal` and wrapper-style settings, the tool may choose `BARE`, `WRAPPED`, or another parameter signature, generating wrapper classes and `@WebParam`/`@WebResult` annotations; Java names also depend on binding customizations. Always read the **actual generated interface** before writing client code.

Key distinction from JAXB DTOs: `OrdersPortType` represents **callable operations**, whereas `CreateOrderRequestType` represents only an operation's **data parameter**.

### 4.2. How Does a JAX-WS Client Call Through the Proxy?

Example client using generated `Service` and port from WSDL:

~~~java
import jakarta.xml.ws.BindingProvider;
import java.math.BigDecimal;

// API names are illustrative; check actual wsimport output.
OrdersService service = new OrdersService();
OrdersPortType port = service.getOrdersSoap11Port();

BindingProvider binding = (BindingProvider) port;
binding.getRequestContext().put(
    BindingProvider.ENDPOINT_ADDRESS_PROPERTY,
    "https://api.example.test/ws"
);

CreateOrderRequestType request = new CreateOrderRequestType();
request.setClientOrderId("WEB-20261127-0042");
request.setAmount(new BigDecimal("1250000.00"));

CreateOrderResponseType response = port.createOrder(request);
System.out.println(response.getOrderId());
~~~

In this example:

1. `service` provides WSDL `service/port` metadata and proxy creation.
2. `port` is the JAX-WS interface for invoking operations.
3. `request`/`response` remain **JAXB data classes**.
4. `BindingProvider.ENDPOINT_ADDRESS_PROPERTY` overrides the SOAP target URL at runtime when the port supports `BindingProvider`.
5. The JAX-WS runtime builds the SOAP Envelope, sends HTTP(S), handles the response, and maps data to/from JAXB.

**Note:** default `OrdersService()` may look up the WSDL at a URL/resource baked in by the code generator; if that file is unreachable at runtime, proxy creation can fail. Overriding the client's endpoint address does not remove the need for valid WSDL metadata, bindings, and a runtime provider.

A JAX-WS proxy does not automatically handle all security requirements. TLS trust, client certificates, WS-Security policies, tokens, signatures, timeouts, HTTP proxies, and handler chains must be configured per your JAX-WS runtime/stack. A Spring-WS service can accept requests from a JAX-WS client as long as both agree on WSDL/binding, `SOAPAction`, envelope namespace, schema, and security policies.

## 5. Spring-WS Typically Chooses JAXB and `WebServiceTemplate`

Spring-WS lets you build SOAP clients **without using JAX-WS proxies**. Rather than calling Java methods on a `wsimport`-generated `@WebService` interface, you use `WebServiceTemplate` to transmit payloads and `Jaxb2Marshaller` to convert objects ↔ XML.

### 5.1. Configuring the JAXB Marshaller and Client Template

Spring Java config example assuming package `com.example.orders.xml` contains classes generated from XSD:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.xml");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri("https://api.example.test/ws");
        return template;
    }
}
~~~

`setContextPath(...)` points to the **JAXB package** holding matching metadata/factories—never to a WSDL URL or an XSD file path. `setDefaultUri(...)` sets the target address for SOAP requests. While a server may expose a WSDL bean to publish the contract, **`WebServiceTemplate` does not automatically fetch WSDLs on each call**: it relies on the configured URI and payloads marshalled per the contract.

When multiple JAXB packages are involved or a context path lacks sufficient metadata to initialize `JAXBContext`, configure `setClassesToBeBound(...)` or `setPackagesToScan(...)` per Spring OXM rules and verify with real tests.

### 5.2. Sending a JAXB Payload and Reading the Result

Assuming `ObjectFactory` was generated from Section 2's schema with matching factory methods:

~~~java
import java.math.BigDecimal;
import jakarta.xml.bind.JAXBElement;

ObjectFactory factory = new ObjectFactory();

CreateOrderRequestType payload =
        factory.createCreateOrderRequestType();
payload.setClientOrderId("WEB-20261127-0042");
payload.setAmount(new BigDecimal("1250000.00"));

JAXBElement<CreateOrderRequestType> root =
        factory.createCreateOrderRequest(payload);

Object rawResponse = ordersWebServiceTemplate
        .marshalSendAndReceive(root);

// Result may be a JAXBElement or direct root object,
// depending on JAXB mapping and configuration.
if (rawResponse instanceof JAXBElement<?> element) {
    Object value = element.getValue();
    if (value instanceof CreateOrderResponseType response) {
        System.out.println(response.getOrderId());
    }
}
~~~

This illustrates the **call snippet** inside a bean injected with `ordersWebServiceTemplate`; it omits surrounding class declarations, imports, and business logic. The returned object may be a `JAXBElement` or direct root object depending on schema/`@XmlRootElement`/marshaller setup. Never cast blindly without checking the generated classes and testing unmarshalling.

`marshalSendAndReceive` performs transport I/O via Spring-WS message factories/senders, while `Jaxb2Marshaller` handles only **XML content**. If the contract requires `SOAPAction`, attach a callback:

~~~java
import org.springframework.ws.soap.client.core.SoapActionCallback;

Object response = ordersWebServiceTemplate.marshalSendAndReceive(
    root,
    new SoapActionCallback("urn:example:orders:v1/CreateOrder")
);
~~~

Some services use an empty or different `SOAPAction`; always read the WSDL binding and partner requirements. HTTPS connections, timeouts, proxies, TLS credentials, and WS-Security are configured on message senders/interceptors per your stack—never handled by JAXB classes themselves.

### 5.3. On a Spring-WS Server, JAXB Requests Are Not JAX-WS Ports

An endpoint routes by the root element QName inside the SOAP Body:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponseType create(
            @RequestPayload CreateOrderRequestType request) {
        // Business logic and response creation.
        return new CreateOrderResponseType();
    }
}
~~~

This example **illustrates the roles** of `@Endpoint` and `@PayloadRoot`, not a complete runnable implementation for Section 2's schema. With a global element referencing `CreateOrderRequestType`, bindings typically require `JAXBElement` or matching JAXB endpoint configuration to resolve roots properly; never assume every `CreateOrderRequestType` carries `@XmlRootElement`. Parameter and return types may need to be `JAXBElement<CreateOrderRequestType>` and `JAXBElement<CreateOrderResponseType>` depending on your adapter/handler setup.

**Core takeaway:** Spring-WS servers use `@Endpoint`, handler mappings, and marshallers; they **do not require a JAX-WS `OrdersPortType` interface**. An external JAX-WS client can still call that server using the shared SOAP contract.

## 6. How to Identify Generated Files Quickly When Opening a Package

When handed a package containing dozens of generated files, **read the annotations and public API** before concluding what role a file plays.

| Clues | Common Classification | What to Inspect |
| --- | --- | --- |
| `@XmlType`, `@XmlAccessorType`, fields, and getters/setters | JAXB DTO | XML type name, namespace, element order, Java types, nullability. |
| `@XmlRootElement` | JAXB root value | Does the actual root QName match the SOAP Body/XSD? |
| `@XmlElementDecl` inside `ObjectFactory` | JAXB element factory | QName in annotation and returned `JAXBElement` type. |
| `@XmlSchema` in `package-info.java` | JAXB package metadata | Target namespace and element form default. |
| `@WebServiceClient`, class extending `jakarta.xml.ws.Service` | JAX-WS service class | WSDL location, `serviceQName`, `get...Port` methods. |
| `@WebService` interface with `@WebMethod` | Service endpoint interface (SEI) | Operations, actions, request/response wrappers, bindings. |
| `@WebFault` and generated exceptions | JAX-WS fault mapping | Fault name/namespace and detail type. |
| `BindingProvider`, `getRequestContext()` | Runtime JAX-WS client port | Endpoint overrides, timeouts, provider-specific settings. |
| `@Endpoint` + `@PayloadRoot` | Spring-WS server endpoint | Payload QName, adapters, handlers/interceptors. |
| `WebServiceTemplate` and `Jaxb2Marshaller` | Spring-WS client/serialization | SOAP URI, callbacks, marshalling, interceptors. |

**Do not rely solely on filenames.** `CreateOrderRequest.java` appears both in XJC output and in the JAXB portion generated by `wsimport`. Conversely, a JAX-WS service class named `OrdersService` contains very little logic itself: networking happens inside the **runtime proxy**.

A clear way to read the call chain:

~~~text
Client using Spring-WS:
  JAXB request → Jaxb2Marshaller → WebServiceTemplate
     → SOAP/HTTP → server @Endpoint
     → JAXB response → client

Client using JAX-WS:
  JAXB request → port.createOrder(...) on proxy
     → JAX-WS runtime → SOAP/HTTP → server
     → JAX-WS runtime → JAXB response
~~~

Both flows use JAXB DTOs. The difference lies in the **service-invocation API and SOAP management runtime**, not in one side "having XML" and the other "not having XML."

## 7. Common Errors When Confusing JAXB with JAX-WS

### 7.1. Running XJC and Trying to Call `createOrder()`

After running XJC on an XSD, the request class has only fields and getters/setters—no endpoint URL or operation methods. Code like this confuses responsibilities:

~~~java
// No SOAP network API exists on a plain JAXB DTO:
CreateOrderRequestType request = new CreateOrderRequestType();
// request.createOrder(); // does not exist
~~~

**Right approach:** if the project uses Spring-WS, configure `WebServiceTemplate`, a marshaller, and a URI; if using JAX-WS, generate/instantiate `Service` and obtain a port from the WSDL.

### 7.2. Seeing `OrdersService` and Mistaking It for a Server Business Class

A **client-side** generated JAX-WS `OrdersService` exists primarily to create proxies to an endpoint. It is neither an application order-management business service nor a replacement for Spring-WS `@Endpoint`.

Organize names and packages cleanly in your project, for example:

~~~text
com.example.contract.xml      → JAXB data model
com.example.integrations.soap → JAX-WS proxy client or WebServiceTemplate wrapper
com.example.orders.service    → business service
com.example.orders.endpoint   → Spring-WS @Endpoint
~~~

Package names are organizational suggestions; actual layout depends on your repo structure and generators. Never edit generated code manually, as subsequent regeneration passes overwrite changes.

### 7.3. JAXB Marshals XML Successfully, Yet the Server Returns a Fault

Successful marshalling proves only that the library can serialize an object to XML—**it does not prove the XML conforms to the schema or matches a valid SOAP operation**. Typical causes:

- Wrong JAXB root QName: the actual element is not `{urn:example:orders:v1}CreateOrderRequest`.
- Payload has valid data types yet violates XSD `enumeration`, `pattern`, `minOccurs`, or `xs:sequence` order.
- SOAP 1.1/1.2 mismatch with binding; HTTP `Content-Type`/`SOAPAction` does not match requirements.
- Endpoint URL differs from the intended `soap:address`.
- SOAP Header requires WS-Security, timestamps, or signatures omitted by the client.
- Validation/security interceptors block the request **before it reaches the endpoint**.

In a JAX-WS client, a SOAP Fault may surface as `jakarta.xml.ws.soap.SOAPFaultException` or a checked exception per WSDL fault mapping. In a Spring-WS client, a SOAP Fault normally surfaces via `SoapFaultClientException` or a configured fault resolver. HTTP transport errors (DNS, TLS, timeouts) raise exceptions at a different layer.

Never write a catch block trapping one broad exception type and treating every failure as a business error.

### 7.4. Wrong Assumptions About `@XmlRootElement`

With a schema using a **global element referencing a named complexType** as in Section 2, XJC may generate `CreateOrderRequestType` **without** `@XmlRootElement`. Calling:

~~~java
marshaller.marshal(request, outputStream);
~~~

on an object lacking root element metadata causes JAXB to fail marshalling it as a root element. Use the factory instead:

~~~java
JAXBElement<CreateOrderRequestType> root =
    new ObjectFactory().createCreateOrderRequest(request);

marshaller.marshal(root, outputStream);
~~~

Never manually add `@XmlRootElement` to generated files when `ObjectFactory` or a valid custom binding exists: manual edits break on the next build and risk emitting an off-contract QName.

## 8. Choosing Tools Based on Practical Goals

| Scenario | Recommended Path | Key Reminders |
| --- | --- | --- |
| Have only `orders.xsd` and want Java DTOs | Use **XJC / JAXB schema compiler**. | Generates XML models only; no SOAP network client. |
| Have WSDL and want to invoke `port.createOrder(...)` as a method | Use **JAX-WS tooling (`wsimport`)** + compatible runtime. | Generates service/SEI plus JAXB types; configure endpoint, security, and timeouts. |
| Implementing a SOAP client in a Spring-WS project | Use XSD-generated JAXB + **`WebServiceTemplate`/`Jaxb2Marshaller`**. | Configure `SOAPAction`, endpoint URI, transport, and interceptors separately. |
| Implementing a contract-first Spring-WS server | XSD → JAXB model, WSDL publication, `@Endpoint`. | Routes via `@PayloadRoot`; no JAX-WS proxy required. |
| WSDL has complex faults, WS-Addressing, or WS-Security policies | Pick a stack matching runtime capabilities, policies, and partner specs. | Code generators do not automatically enforce every policy. |
| Integrating multiple services in one application | Wrap generated APIs/templates in dedicated client adapters. | Isolate per-endpoint configs, model namespaces, and dependencies. |

One system can run a Spring-WS server while another runs a JAX-WS client because the shared wire protocol is **SOAP + WSDL/XSD**. Compatibility requires agreeing on operations/bindings, XML QNames, elements, SOAP Headers, and security policies—not sharing the same Java framework.

### 8.1. Why Not Run Both Generators into the Same Package?

Running both XJC and `wsimport` into the same package easily causes **duplicate classes** such as `ObjectFactory` or `CreateOrderRequestType`, or conflicting JAXB metadata. Never put both generated source trees onto the classpath if they produce identical fully qualified class names.

If a project genuinely needs both invocation styles, establish single ownership of **one contract JAXB model**, separate packages appropriately, and verify proxies reference those shared types. Tooling does not always make DTO reuse trivial; binding customizations and schema catalogs may be needed. Avoid generating two structurally identical DTO sets and casting between them—classes in different packages are distinct Java types.

### 8.2. Automating Code Generation in the Build

With Maven/Gradle, configure the plugin to:

1. Read **version-controlled XSD/WSDL files**.
2. Target the right `javax` or `jakarta` API and runtime generation.
3. Place output under `target/generated-sources/...` or `build/generated/...` per convention.
4. Register the generated directory as a compile source root via the plugin/build tool.
5. Regenerate when XSD/WSDL changes, inspect diffs, and check compatibility.
6. Run marshalling, XSD validation, and SOAP integration tests before release.

**Never edit generated classes directly.** To rename Java classes, packages, field lists, or type mappings, update the XSD/WSDL (if you own the contract) or use a tool-supported binding customization. For partner WSDLs, arbitrarily editing schemas on the client side alone causes wire messages to diverge from the contract.

## 9. `javax` vs. `jakarta`: Avoiding API Mix-ups Across Versions

This is a major source of errors during Spring-WS/JAXB upgrades or when generators and runtimes target different generations.

| API Group | Legacy Ecosystem | Modern Jakarta Ecosystem |
| --- | --- | --- |
| JAXB annotations | `javax.xml.bind.annotation.*` | `jakarta.xml.bind.annotation.*` |
| JAXB core | `javax.xml.bind.*` | `jakarta.xml.bind.*` |
| JAX-WS client | `javax.xml.ws.*` | `jakarta.xml.ws.*` |
| Related JAX-WS annotations | `javax.jws.*` | `jakarta.jws.*` |
| Core JDK XML | `javax.xml.namespace.QName`, `javax.xml.parsers.*` | Remains `javax.xml.*` for these Java SE APIs; do **not** blind-replace every `javax` with `jakarta`. |

From Java 11 onward, JAXB and JAX-WS are no longer bundled as Java EE modules in the standard JDK; you must supply matching dependencies and tooling. Many legacy systems still use `javax.xml.bind`/`javax.xml.ws`, whereas modern Jakarta runtimes use `jakarta.xml.bind`/`jakarta.xml.ws`.

For instance, a generated class importing `javax.xml.bind.annotation.XmlType` cannot usually run directly on a Jakarta 4.x JAXB runtime simply by swapping one POM dependency. You must regenerate sources with a newer XJC and update bindings and dependencies to match the framework. Conversely, `jakarta.xml.ws.Service` code will not work if the project only includes a legacy `javax` JAX-WS runtime.

**Special note:** `QName` is `javax.xml.namespace.QName` in Java SE and remains so even in modern Jakarta JAXB/JAX-WS applications. Never run a global find-and-replace from `javax` to `jakarta` across sources without checking package boundaries.

### 9.1. Common Classpath/Runtime Errors

| Symptom | What to Check |
| --- | --- |
| `ClassNotFoundException: jakarta.xml.bind.JAXBContext` | Missing Jakarta XML Binding API or inconsistent classpath. |
| `JAXBException: Implementation of Jakarta XML Binding-API has not been found` | API is present, yet compatible runtime implementation is missing. |
| `ClassNotFoundException: javax.xml.bind.JAXBContext` | Generated classes/runtime still expect `javax` while dependency is absent. |
| `Provider... not found` when using JAX-WS `Service` | Missing compatible JAX-WS runtime/provider despite having the API. |
| Build generates annotations different from app dependencies | Tool/plugin and runtime belong to different `javax`/`jakarta` generations. |
| `ClassCastException` between two request DTO sets | Structurally identical Java types loaded from different packages/classloaders. |

Exact error messages vary by JDK, implementation, and version. Read the stack trace, dependency tree, and imports in generated code to pinpoint the layer before making changes.

## 10. Where Do Validation, SOAP Faults, and Security Live?

For reliable integration, trace the flow layer by layer:

~~~mermaid
sequenceDiagram
    participant C as Client code
    participant B as JAXB binding
    participant T as SOAP runtime/template
    participant S as Server SOAP processor
    participant E as Business endpoint
    C->>B: Populate request data
    B->>T: Marshal XML payload
    T->>S: HTTP(S) + SOAP Envelope
    Note over S: SOAP headers, WS-Security, XSD validation
    S->>E: Dispatch payload if valid
    E-->>S: Response object or error
    S-->>T: SOAP response or Fault
    T->>B: Unmarshal payload
    B-->>C: Data object
~~~

**JAXB DTOs** represent data. **JAX-WS runtime or Spring-WS templates** transmit SOAP messages. **Server-side SOAP processors/interceptors** and application logic handle validation, security, and business rules per configuration.

- **XSD validation:** JAXB does not automatically enforce all `pattern`, `enumeration`, and `min/max` facets. Attach a `Schema` to the JAXB marshaller/unmarshaller or configure `PayloadValidatingInterceptor` in Spring-WS; error order and format depend on the pipeline.
- **SOAP Faults:** protocol structures reporting SOAP failures. A JAX-WS client maps faults to checked exceptions or `SOAPFaultException`; Spring-WS clients use fault resolvers and `SoapFaultClientException`. HTTP `500` and SOAP Faults relate via binding rules, yet not every network failure is a SOAP Fault.
- **XML security:** harden parsers/transformers against untrusted XML by restricting DTDs, external entities, entity expansion, and resource budgets. An `@XmlType` class itself does not protect a parser against XXE.
- **WS-Security:** configure security headers, tokens, timestamps, XML Signatures, trust, and certificates in the SOAP runtime/interceptors. `Jaxb2Marshaller` does not add digital signatures or UsernameTokens merely because DTOs have XML annotations.
- **TLS and certificates:** belong to transport/security configuration; never confuse them with XSD namespaces or `ObjectFactory` metadata. When debugging certificate errors, distinguish TLS handshake failures from WS-Security signature verification.

In Spring-WS, interceptors such as `Wss4jSecurityInterceptor` or custom business interceptors process SOAP Headers. In JAX-WS, WS-Security/WS-Policy support and handler configuration are runtime-specific capabilities; never assume every JAX-WS provider enables WSDL policies automatically.

## 11. Reading WSDLs to Pick the Right Tool and Verify Results

When receiving a WSDL 1.1 from a partner, follow this order:

1. Open `wsdl:definitions/wsdl:types` to inspect XSDs, `targetNamespace`, global elements, and any `xs:include`/`xs:import` dependencies to resolve.
2. Open `wsdl:message` and `wsdl:portType` to inspect operation inputs/outputs/faults; these drive JAX-WS SEI generation.
3. Open `wsdl:binding` to inspect SOAP 1.1/1.2, `document/literal` or other styles, `SOAPAction`, and binding specifics.
4. Open `wsdl:service/wsdl:port` and `soap:address` to inspect the endpoint URL, remembering runtimes can override URLs per environment.
5. If you want a Java **data model** for Spring-WS, prefer JAXB generation from XSD paired with `Jaxb2Marshaller`/`WebServiceTemplate`.
6. If you want **method proxies** calling SOAP via generated interfaces, choose JAX-WS tooling and runtime matching the WSDL.
7. Test actual sent/received XML payloads, namespaces, schemas, and SOAP Faults—never treat successful compilation of generated sources as sufficient proof.

WSDL/XSD may be published dynamically or statically from a Spring-WS server. The WSDL bean name governs the GET URL `orders.wsdl` under servlet mapping, while `soap:address` inside the WSDL gives the SOAP URL used by port proxies or templates. XJC cannot infer that address from a standalone XSD.

## 12. Hands-On Scenarios: Identifying Which Component Actually Sends SOAP

### 12.1. Scenario A: Generating Only the JAXB Model

A team writes `orders.xsd` as in Section 2 and runs XJC. Sources appear:

~~~text
CreateOrderRequestType.java
CreateOrderResponseType.java
ObjectFactory.java
package-info.java
~~~

Yet the following fails because the method does not exist:

~~~java
CreateOrderRequestType request = new CreateOrderRequestType();
// request.getOrdersSoap11Port(); // Error: DTO has no proxy API
~~~

**Question:** What is missing if the application needs to send a SOAP request?

**Answer:** A **SOAP client runtime / transport mechanism**. In Spring-WS, use `WebServiceTemplate`, `Jaxb2Marshaller`, a target URI, and contract-compliant callbacks/interceptors. In JAX-WS, generate and instantiate `Service`/port from the WSDL. You cannot turn a DTO into a network client by renaming classes.

### 12.2. Scenario B: Generating a JAX-WS Client from WSDL

`wsimport` generates:

~~~text
OrdersService.java
OrdersPortType.java
CreateOrderRequestType.java
CreateOrderResponseType.java
ObjectFactory.java
~~~

**Question:** When calling `port.createOrder(request)`, which component actually sends the SOAP HTTP request?

**Answer:** `port` is a **proxy provided by the JAX-WS runtime**, while `OrdersPortType` is the operation interface. The JAXB classes serve purely as data parameters and return values. If the runtime provider is missing from the classpath or TLS is misconfigured, the call fails even though every Java class compiles cleanly.

### 12.3. Scenario C: XSD Changes While the JAX-WS Proxy URL Stays the Same

A partner adds a mandatory `customerCode` element to `CreateOrderRequestType` while keeping the same WSDL service/port URL.

**Question:** Can you simply keep the old JAXB code because `OrdersService` still points to the right URL?

**Answer:** Never assume so. The payload contract changed; assess compatibility, regenerate DTOs/ports as needed, update business mappings, and test XSD validation in both send and receive directions. Connecting to the right server host does not ensure XML matches the new schema.

### 12.4. Scenario D: SOAP XML Marshals, Yet the Endpoint Rejects the Namespace

An `ObjectFactory` generated from an old XSD emits QName `{urn:example:orders:v0}CreateOrderRequest`, whereas the server's `@PayloadRoot` expects `urn:example:orders:v1`.

**Question:** Why can the serializer still produce XML while the server fails to match the endpoint?

**Answer:** JAXB is emitting XML **matching the old package's metadata**, not the v1 server contract. Compare the full QName inside `soap:Body`, the WSDL/XSD, and `@PayloadRoot`; regenerate from the right contract version rather than hand-patching XML prefixes.

### 12.5. Scenario E: SOAP Fault Due to WS-Security

A JAX-WS client invokes the port but receives a Fault requiring `wsse:Security`. The team considers adding `@XmlElement(name="Security")` to `CreateOrderRequestType`.

**Question:** Is that the right layer?

**Answer:** No. WS-Security belongs to the **SOAP Header** and message security stack; request DTOs belong to the **SOAP Body** per XSD. Configure WS-Security on the client runtime or via interceptors matching the partner's WSDL/policy. Adding a `Security` field inside the business payload does not create a valid SOAP Header and breaks the contract.

## 13. Which Tests Distinguish JAXB Bugs from Proxy Bugs?

Build two independent test groups, then combine them into integration tests.

| Test Level | Input | What Is Observed | Component Under Test |
| --- | --- | --- | --- |
| JAXB Marshal | Build `CreateOrderRequestType` + `JAXBElement` | XML root QName and child elements/values are right. | JAXB annotations, `ObjectFactory`, context path. |
| JAXB Unmarshal | Contract-valid XML | Java object has right types and values. | JAXB bindings, namespaces, data types. |
| XSD Validation | Sample XML payloads | Valid/invalid per facets, order, and required fields. | XSD/schema validator, not the network client. |
| JAX-WS Proxy Invocation | Port and SOAP test server | SOAP Envelope, HTTP headers, `SOAPAction`, response/fault. | JAX-WS runtime + service/port mapping. |
| Spring-WS Template Invocation | Template and SOAP test server | Payload, destination URI, headers, interceptors, response. | `WebServiceTemplate`/`Jaxb2Marshaller`/sender. |
| Integration Contract | Published WSDL/XSD + server + client | Operation succeeds or returns contract-compliant Fault. | Entire integration chain. |
| Security Compatibility | TLS/WS-Security test material | Headers, signatures, timestamps, and trust behave per agreement. | Client/server security stack, not DTOs. |

### 13.1. JAXB-Only Marshalling Test

Assuming classes were generated from Section 2's schema, a simple test:

~~~java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.Marshaller;
import java.io.StringWriter;
import java.math.BigDecimal;

ObjectFactory factory = new ObjectFactory();
CreateOrderRequestType request =
        factory.createCreateOrderRequestType();

request.setClientOrderId("WEB-20261127-0042");
request.setAmount(new BigDecimal("1250000.00"));

JAXBElement<CreateOrderRequestType> root =
        factory.createCreateOrderRequest(request);

JAXBContext context = JAXBContext.newInstance(
        "com.example.orders.xml"
);
Marshaller marshaller = context.createMarshaller();
marshaller.setProperty(Marshaller.JAXB_FORMATTED_OUTPUT, true);

StringWriter writer = new StringWriter();
marshaller.marshal(root, writer);
System.out.println(writer);
~~~

This snippet assumes the generated package contains `ObjectFactory` and matching bindings; it performs **no network calls**. To enforce XSD validation, attach a `Schema` via `marshaller.setSchema(...)` or validate XML separately via JAXP; plain marshalling does not verify all facets.

Because output goes to a `StringWriter`, the XML encoding declaration written by the marshaller does not represent actual UTF-8 bytes written to a stream. When writing over HTTP or to disk, keep transport/stream encoding and metadata aligned; `StringWriter` alone does not verify wire bytes.

### 13.2. Testing Proxy/Template Calls at the SOAP Level

In a trusted test environment, inspect the **raw SOAP Envelope** and HTTP metadata:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Verify: `Envelope` namespace (SOAP 1.1), payload QName, XML-escaped text, `Content-Type`, and `SOAPAction` against the WSDL, then inspect responses/Faults. A TLS handshake failure before the HTTP request is not a JAXB bug; an `Invalid XML character` failure during marshalling occurs before sending; a `MustUnderstand`/security SOAP Fault occurs after the server receives the request yet before the endpoint runs.

Never log raw production SOAP payloads containing PII, tokens, or signatures without proper controls; substitute synthetic data and sanitized metadata.

## 14. Checklist for Integrating Spring-WS with JAXB/JAX-WS Clients

| Question | Passing State |
| --- | --- |
| What is the primary contract source? | Versioned WSDL/XSD confirmed with partners. |
| Is this class a DTO? | Holds JAXB bindings (`@XmlType`, `ObjectFactory`, `JAXBElement`), never HTTP invocation. |
| Is this class a JAX-WS service/SEI? | Carries `@WebServiceClient`/`Service` or `@WebService`/`@WebMethod` describing operations. |
| Which client stack is used? | One explicit mechanism: Spring-WS template or JAX-WS port. |
| Are dependencies aligned? | JAXB and JAX-WS tooling/runtime consistently use `javax` or `jakarta` matching the app version. |
| Request/response QNames? | Namespace URI + local name match XSD/WSDL and `@PayloadRoot`. |
| How are JAXB roots marshalled? | Uses `@XmlRootElement` or `JAXBElement` matching generator output. |
| Is XSD checked? | Validation/contract tests enabled where required; never confuse JAXB unmarshalling with XSD validation. |
| Where do Port/Template send? | Exact `soap:address` or environment-specific URI override. |
| Right SOAP binding? | SOAP 1.1/1.2, `Content-Type`, `SOAPAction`, and request/response wrapping align. |
| Where are errors handled? | Distinguishes transport, marshal/unmarshal, schema validation, SOAP Fault, and business errors. |
| Is security configured separately? | TLS/trust, WS-Security interceptors/runtime, headers, timestamps, and signatures are tested. |
| How is generated code maintained? | Regenerated from contracts and binding customizations; never hand-edited in generated sources. |

### Key Takeaways

- **JAXB DTOs** are generated from XSD XML structures: they model data, types, and QNames, and are **not** HTTP/SOAP clients.
- **JAX-WS `Service` + port proxies** are generated from WSDL alongside JAXB classes: they provide an operation-calling API while the runtime manages SOAP/HTTP.
- With Spring-WS, you can pair **XJC-generated JAXB + `Jaxb2Marshaller` + `WebServiceTemplate`** to build SOAP clients without JAX-WS proxies; servers use `@Endpoint`/`@PayloadRoot`.
- **`ObjectFactory`/`JAXBElement`** normally supplies the root element when a JAXB class lacks `@XmlRootElement`. Always inspect actual generated output before marshalling or casting.
- **`javax` and `jakarta`** must stay consistent across tools, generated classes, and runtime; standard Java SE APIs such as `javax.xml.namespace.QName` keep their `javax` names.
- **SOAP Faults, schema validation, TLS, and WS-Security** reside at distinct layers; picking tools and diagnosing issues by layer keeps enterprise contract integrations reliable.
