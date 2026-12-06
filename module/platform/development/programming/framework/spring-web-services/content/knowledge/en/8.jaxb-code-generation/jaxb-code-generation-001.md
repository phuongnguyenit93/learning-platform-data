# The Role of JAXB and the XJC Tool in Contract-First Design

## 1. Placing JAXB and XJC in the Right Position in Spring Web Services

When developing SOAP services with **Spring Web Services (Spring-WS)** following a **contract-first** approach, the integration team agrees on the XML structure before building Java code. **XML Schema (XSD)** defines element names, namespaces, data types, and constraints; **WSDL** describes operations, messages, and how to access the service. The application then needs to convert between the XML exchanged over the wire and Java objects serving the endpoint or SOAP client.

Two technologies handle two related yet **distinct** responsibilities:

- **JAXB (Java Architecture for XML Binding; now part of Jakarta XML Binding)** is the **Java object ↔ XML mapping** mechanism. At runtime, the marshaller creates XML from objects, while the unmarshaller reads XML into objects. JAXB uses metadata, annotations, or appropriate binding configurations.
- **XJC (XML-to-Java Compiler)** is a **tool for generating Java code from XSD**. It converts part of a schema definition into classes, enums, factories, and JAXB annotations to reduce manual mapping work.

XJC is not a SOAP server, does not send HTTP requests itself, does not create a SOAP Envelope, does not handle SOAP Faults, and is not a runtime XML conversion engine. **XJC runs during the code generation step; JAXB runs when the application marshals/unmarshals.**

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Diagram the **XSD → XJC → JAXB classes → Spring-WS endpoint/client** flow and explain where WSDL fits.
2. Distinguish what XJC does at build time from what JAXB does at runtime.
3. Recognize common generated classes such as `GetOrderRequest`, `GetOrderResponse`, enums, `ObjectFactory`, and `package-info.java`.
4. Explain the impact of namespaces, global elements, named complex types, `JAXBElement`, `minOccurs`, `nillable`, enumerations, and date/money types.
5. Organize a reproducible code generation step, avoid editing generated files, and avoid confusing the `javax.xml.bind` and `jakarta.xml.bind` APIs.
6. Apply JAXB at the boundary of Spring-WS while maintaining schema validation, security, SOAP Faults, and contract compatibility.

### 1.2. Overall Flow

```mermaid
flowchart TD
    A["Integration requirements"] --> B["XSD: XML elements and types"]
    A --> C["WSDL: operations, binding, service"]
    B --> C
    B --> D["XJC: generate Java sources from XSD"]
    D --> E["JAXB-annotated classes"]
    E --> F["JAXB marshal / unmarshal"]
    C --> G["Published SOAP contract for clients"]
    G --> H["SOAP message: Header + Body"]
    H <--> I["Spring-WS endpoint or WebServiceTemplate"]
    F <--> I
    I <--> J["Service / domain model / persistence"]
```

A summary of the relationships:

| Component | Input | Output / Responsibility | Timing |
| --- | --- | --- | --- |
| **XSD** | Business requirements, XML rules | Payload elements, types, namespaces, and constraints | Contract design |
| **WSDL** | Service interface and XSD | Describes operations, messages, bindings, port/address | Contract design and publishing |
| **XJC** | One or more XSDs, optional binding customizations | Java code annotated with JAXB metadata | Generate-sources/build |
| **JAXB runtime** | Java objects or XML along with binding metadata | Marshals/unmarshals XML and Java objects | Application runtime |
| **Spring-WS** | SOAP messages and endpoint/client configuration | Routes, processes, and sends/receives SOAP | Application runtime |

**Note:** XJC can be invoked directly on an XSD, whereas a tool like **JAX-WS `wsimport`** typically starts from WSDL and may generate additional client artifacts. These are different tools. In the Spring-WS contract-first model, you do not need to write a JAX-WS interface just to obtain JAXB classes for the payload.

## 2. Starting from the XML Contract, Not from a Java Entity

Suppose the `GetOrder` SOAP service has a request taking an order ID and a response returning the status and total amount. The public namespace is `https://example.com/orders/v1`.

Example file `src/main/resources/xsd/orders.xsd`:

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

    <xs:simpleType name="PublicOrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="CONFIRMED"/>
            <xs:enumeration value="SHIPPED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="MoneyType">
        <xs:restriction base="xs:decimal">
            <xs:minInclusive value="0"/>
            <xs:fractionDigits value="2"/>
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
                <xs:element name="status" type="ord:PublicOrderStatusType"/>
                <xs:element name="totalAmount" type="ord:MoneyType"/>
                <xs:element name="updatedAt"
                            type="xs:dateTime"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Choices that matter to clients:

- **`targetNamespace`** identifies the QName of global types/elements; changing the URI can prevent legacy clients from recognizing messages.
- **`elementFormDefault="qualified"`** requires local elements such as `orderId` to carry the business namespace.
- **`xs:sequence`** enforces the ordering of elements.
- **`minOccurs="0"`** on `updatedAt` means the element may be absent; it does not mean the element can contain `xsi:nil="true"` unless `nillable="true"` is also set.
- **`PublicOrderStatusType`** has a closed set of values; adding an enum value can break JAXB clients generated from an older schema.
- **`MoneyType`** enforces two fractional digits in the sample schema; that does not replace rounding rules, taxes, or currency unit definitions in business logic.

At this stage, you do not need to know whether the data resides in an `orders` table or which domain object holds it. The contract describes what the two systems **commit to exchanging**; the JPA model and business model can be mapped separately.

## 3. How Does XJC Transform XSD into Java Code?

### 3.1. The Generate Sources Step

XJC reads the XSD, resolves type definitions, elements, namespaces, and binding customizations; it then generates Java code carrying JAXB metadata. A conceptual workflow:

```text
src/main/resources/xsd/orders.xsd
                   │
                   ▼
             XJC (build-time)
                   │
                   ▼
target/generated-sources/jaxb/
  com/example/orders/contract/
      GetOrderRequest.java
      GetOrderResponse.java
      PublicOrderStatusType.java
      ObjectFactory.java
      package-info.java
                   │
                   ▼
          Java compile + application
```

These are **illustrative filenames**: the number and names of classes may vary depending on the XJC version, XSD style, binding files, and package configuration. For example, XJC may generate additional classes for named complex types or map global elements using `JAXBElement` in `ObjectFactory`.

If using an XJC distribution that provides the `xjc` command in `PATH`, an example direct invocation is:

```bash
# Prepare the output directory before calling XJC.
mkdir -p target/generated-sources/jaxb

xjc -d target/generated-sources/jaxb \
    -p com.example.orders.contract \
    src/main/resources/xsd/orders.xsd
```

The path syntax above suits Unix-like shells; on Windows, you can use the corresponding directory creation tool or configure a build plugin to avoid shell dependencies. Detailed syntax and option choices may vary with the XJC version in use. `-d` specifies where sources are generated, `-p` sets the Java package; forcing all schemas into a single package can cause collisions when multiple namespaces share element or type names.

**Modern JDKs do not ship XJC as a built-in command.** Specifically, since Java 11, the Java EE/JAXB modules previously bundled with the JDK were removed; you must add the XJC tool and matching JAXB API/runtime as dependencies or in separate build configurations.

### 3.2. Maven or Gradle Should Manage Code Generation

For multi-developer projects, invoking `xjc` manually is not a sustainable workflow. Configure a plugin/task compatible with the JAXB version in Maven or Gradle to:

1. Explicitly declare the locations of XSD files and binding customization files, if any.
2. Pin the versions of the XJC tool, XJC dependencies, JAXB API/runtime, and Java target.
3. Choose a dedicated **generated sources** directory, such as `target/generated-sources/jaxb` or `build/generated/sources/xjc`.
4. Run in a pre-compile phase (for example, Maven's `generate-sources` or a Gradle task wired into `compileJava`).
5. Register the generated directory in the Java source set so application code can import the newly generated classes.
6. Handle multiple namespaces, multiple XSD imports/includes, and class name collisions according to the contract design.
7. When the schema is invalid or code generation fails, **fail the build** rather than reusing stale sources and masking the error.

Example workflow of a Maven project with the generation plugin configured in the appropriate phase:

```bash
mvn generate-sources
mvn test
```

Without a plugin, `mvn generate-sources` **does not run XJC automatically**. In practice, Maven/Gradle plugins come in several families and versions; configuration parameters must match the chosen plugin—avoid mixing XML snippets from two incompatible plugins. For modern Jakarta ecosystems, select an XJC version that supports `jakarta.xml.bind.*` annotations if the application uses that API generation.

### 3.3. XJC Is Not the JAXB Runtime

After XJC generates the classes and the Java compiler compiles them, the application needs a **JAXB runtime** to marshal and unmarshal XML. Including only the code generator in the build does not mean a runtime provider is present. Conversely, adding only the JAXB runtime does not automatically generate classes from XSD.

| Missing Component | Typical Symptom |
| --- | --- |
| Missing or unexecuted XJC | `GetOrderRequest`/`GetOrderResponse` are missing; import errors or class-not-found at compile time. |
| Using XJC from the wrong API generation | Generated code imports `javax.xml.bind.annotation.*` while the application expects `jakarta.xml.bind.annotation.*`, or vice versa. |
| Missing JAXB runtime implementation | Creating a JAXB context/marshaller fails at runtime even though compilation against the API succeeded. |
| Generated sources not registered in source set | Java files exist on disk, but the compiler cannot see them. |
| Incorrect XSD import/schemaLocation | XJC cannot resolve referenced types or namespaces. |

## 4. Reading XJC-Generated Code: Classes, Annotations, Factories, and Namespaces

### 4.1. Generated Request/Response Java Classes Represent XML, Not Domain Entities

With the schema above, XJC can typically generate a `GetOrderRequest` class with an `orderId` property, a `GetOrderResponse` class with `orderId`, `status`, `totalAmount`, `updatedAt`, and the corresponding enum.

A **simplified sketch** of a generated class might look like this (exact annotations vary by schema/toolchain):

```java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;
import java.math.BigDecimal;
import javax.xml.datatype.XMLGregorianCalendar;

@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(name = "", propOrder = {
    "orderId", "status", "totalAmount", "updatedAt"
})
@XmlRootElement(name = "GetOrderResponse")
public class GetOrderResponse {
    @XmlElement(required = true)
    protected String orderId;

    @XmlElement(required = true)
    protected PublicOrderStatusType status;

    @XmlElement(required = true)
    protected BigDecimal totalAmount;

    protected XMLGregorianCalendar updatedAt;

    // Getters and setters are generated by XJC; do not hand-code them here.
}
```

The class above **only illustrates** the role of annotations; do not copy it over the real class generated by XJC. The class's namespace is typically defined in `package-info.java` or annotations depending on tool choices; annotations and types can change when the schema or customizations change.

| Java Element | JAXB Meaning |
| --- | --- |
| `@XmlRootElement` | Allows the class to be used as a root XML element in corresponding cases. |
| `@XmlType(propOrder=...)` | Expresses the order of elements in the XML type. |
| `@XmlElement` | Describes the XML element corresponding to a field/property, optionally carrying name, namespace, and other metadata. |
| `@XmlAccessorType` | Selects how JAXB accesses fields/properties during binding. |
| `@XmlSchema` in `package-info.java` | Associates a Java package with an XML namespace and element qualification rules. |
| Enum with `@XmlEnum`/`@XmlEnumValue` | Maps XSD enumeration values ↔ Java enum constants. |

`@XmlElement(required=true)` expresses binding metadata; **it does not guarantee that every unmarshal operation enables and enforces full XSD validation**. Likewise, having a Java enum does not replace schema and business validation of the entire XML.

### 4.2. Common Data Type Mappings

| XSD Type | Common JAXB Java Type | Key Considerations |
| --- | --- | --- |
| `xs:string` | `String` | `minLength`, `maxLength`, and pattern still require validation if enforcement is mandatory. |
| `xs:int`, `xs:long` | `int`/`Integer`, `long`/`Long` depending on requiredness | `minOccurs=0` can affect wrapper types and nullability. |
| `xs:boolean` | `boolean`/`Boolean` | Must distinguish Java default values from an absent element. |
| `xs:decimal` | `BigDecimal` | Avoid converting monetary amounts to `double`, which introduces precision errors. |
| `xs:date`, `xs:dateTime` | `XMLGregorianCalendar` by default in many bindings | Requires timezone conventions and conversion to internal `LocalDate`/`Instant`. |
| `xs:base64Binary` | `byte[]` or other types when customized | Requires payload size limits and consideration of MTOM when appropriate. |
| `xs:enumeration` | Java enum or alternative binding | Adding new enum values can affect clients with previously generated code. |
| `maxOccurs>1` or `unbounded` | `List<T>` | Generated list getters often return a live list with no setter. |

**Package note:** even when using **Jakarta XML Binding 3/4** with `jakarta.xml.bind.annotation.*` annotations, `XMLGregorianCalendar` still resides in **`javax.xml.datatype`** within the JDK. Do not assume every `javax`-prefixed package must be changed to `jakarta`.

### 4.3. ObjectFactory and JAXBElement

`ObjectFactory` is typically generated by XJC to provide instance creation methods and/or factory methods creating `JAXBElement<T>` with a specific QName:

```java
// Conceptual illustration; actual signature depends on XSD and XJC.
private static final QName GET_ORDER_RESPONSE_QNAME =
    new QName("https://example.com/orders/v1", "GetOrderResponse");

public JAXBElement<GetOrderResponseType> createGetOrderResponse(
        GetOrderResponseType value) {
    return new JAXBElement<>(
        GET_ORDER_RESPONSE_QNAME, GetOrderResponseType.class, null, value);
}
```

Why is `JAXBElement` needed? Because an **XML global element** and an **XML complex type** are not the same concept. One named complex type can be reused by multiple global elements; a Java class representing the type alone does not necessarily carry **root element name** information. `JAXBElement` wraps the Java value together with the element QName so the marshaller knows which element to produce. For global elements using anonymous complex types as in the example, XJC can usually generate a class directly with `@XmlRootElement`.

If the runtime reports an error like “unable to marshal ... missing `@XmlRootElement`”, inspect the XSD/binding structure and generated factory—**do not manually add annotations to generated code**. Where appropriate, marshal a `JAXBElement` provided by `ObjectFactory` or adjust the binding in line with contract decisions.

### 4.4. package-info.java and QName

A typical package metadata file:

```java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "https://example.com/orders/v1",
    elementFormDefault = jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package com.example.orders.contract;
```

An XML QName is determined by **namespace URI + local name**. Whether a client sends `<o:GetOrderRequest>` or `<ord:GetOrderRequest>`, it is still the same QName if both prefixes point to `https://example.com/orders/v1`. Renaming the Java package should not alter the public XML; however, an incorrect XJC configuration can inadvertently produce a different namespace/binding, so always inspect the actual XML output.

## 5. Marshalling and Unmarshalling at Runtime

Once the JAXB classes exist, the application uses the JAXB runtime:

- **Marshal:** Java object → XML element according to JAXB metadata.
- **Unmarshal:** XML → Java object (or `JAXBElement<T>` depending on element/binding style).

Example using the Jakarta XML Binding API to marshal a **payload**:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Marshaller;
import java.math.BigDecimal;

GetOrderResponse response = new GetOrderResponse();
response.setOrderId("ORD-2026-001");
response.setStatus(PublicOrderStatusType.CONFIRMED);
response.setTotalAmount(new BigDecimal("129.50"));

JAXBContext context = JAXBContext.newInstance(GetOrderResponse.class);
Marshaller marshaller = context.createMarshaller();
marshaller.setProperty(Marshaller.JAXB_FORMATTED_OUTPUT, Boolean.TRUE);
marshaller.marshal(response, System.out);
```

This example assumes the generated `GetOrderResponse` class has `@XmlRootElement` and the setters/enum shown in the sample XSD. If the generated type uses `JAXBElement` as the root, you must marshal the wrapper produced by `ObjectFactory` rather than the object directly.

The expected XML payload looks similar to:

```xml
<GetOrderResponse xmlns="https://example.com/orders/v1">
    <orderId>ORD-2026-001</orderId>
    <status>CONFIRMED</status>
    <totalAmount>129.50</totalAmount>
</GetOrderResponse>
```

**JAXB does not create a SOAP Envelope in the example above.** The generated XML is only the payload element; **Spring-WS / the SOAP message factory** is responsible for placing the payload inside the `SOAP Body` and handling the rest of the SOAP message.

### 5.1. Unmarshalling Does Not Mean the XML Has Been Validated Against XSD

Minimal example:

```java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Unmarshaller;
import java.io.StringReader;

String xml = """
    <GetOrderRequest xmlns="https://example.com/orders/v1">
      <orderId>ORD-2026-001</orderId>
    </GetOrderRequest>
    """;

JAXBContext context = JAXBContext.newInstance(GetOrderRequest.class);
Unmarshaller unmarshaller = context.createUnmarshaller();
GetOrderRequest request = (GetOrderRequest)
    unmarshaller.unmarshal(new StringReader(xml));
```

This example uses a Java text block and assumes the request class has `@XmlRootElement`. Depending on the binding, the result may be a `JAXBElement<?>`, in which case you need to call `getValue()` and verify the exact type.

The key takeaway: simply **parsing/unmarshalling successfully** does not mean constraints like `minLength`, `fractionDigits`, `pattern`, `xs:sequence`, access permissions, or business state have been checked. To validate against XSD, you must configure and run the appropriate validator; JAXB supports attaching a `Schema` to the unmarshaller/marshaller, while Spring-WS can use validation interceptors for payloads.

### 5.2. Absent, Null, and Nil States Are Not Identical

`minOccurs="0"` allows an element to be omitted; `nillable="true"` allows an element to appear with `xsi:nil="true"`. These two mechanisms can carry different meanings in SOAP:

```xml
<!-- Without updatedAt: the element is absent. -->
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-2026-001</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
    <ord:totalAmount>129.50</ord:totalAmount>
</ord:GetOrderResponse>
```

When distinguishing multiple states is necessary, XJC may generate `JAXBElement` or additional metadata to preserve the difference between absent, nil, and present with a value. Do not assume a `null` Java field always expresses every case in the XML contract; inspect the actual schema and generated code.

### 5.3. Generated Lists Can Be Live Lists

For `maxOccurs="unbounded"`, JAXB typically generates a getter like:

```java
// Example shape of generated getter (not code to edit).
public List<OrderItemType> getItems() {
    if (items == null) {
        items = new ArrayList<>();
    }
    return this.items;
}
```

There may be no `setItems(...)`; to add elements, callers use `getItems().add(item)`. This is a **mutable live list**—it should not be shared across requests/threads or treated as an immutable domain aggregate.

## 6. Using JAXB Classes in a Spring-WS Endpoint

Spring-WS is message-focused. An endpoint can accept JAXB types generated from XSD and return JAXB types when an appropriate JAXB/endpoint adapter is configured:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "https://example.com/orders/v1";
    private final OrderQueryService queryService;
    private final OrderContractMapper mapper;

    public OrderEndpoint(
            OrderQueryService queryService,
            OrderContractMapper mapper) {
        this.queryService = queryService;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        OrderSummary summary = queryService.findById(request.getOrderId());
        return mapper.toGetOrderResponse(summary);
    }
}
```

`OrderQueryService`, `OrderSummary`, and `OrderContractMapper` are business/adapter components implemented by the project itself. They are not generated by XJC. This example omits Spring-WS servlet registration, exception resolvers, authorization mechanisms, persistence, and full runtime dependencies.

Roles of the annotations:

- `@Endpoint` marks a Spring-WS message-handling bean.
- `@PayloadRoot(namespace=..., localPart=...)` routes by the **QName of the root element in the SOAP Body**, not by the Java class name.
- `@RequestPayload` instructs Spring-WS to bind the payload to the parameter; JAXB type support depends on the adapter/binding configuration.
- `@ResponsePayload` indicates that the return value should be converted into the SOAP response payload.

A SOAP request might look like this:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2026-001</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Spring-WS selects the endpoint via the QName `{https://example.com/orders/v1}GetOrderRequest`, processes the Body using the appropriate binding, and emits the SOAP response. The SOAP Header carries metadata such as routing, tracing, and WS-Security; **XJC generating classes for the payload XSD does not automatically implement Header handling logic**.

### 6.1. WSDL Is Still Governed Independently

Spring-WS can generate WSDL 1.1 from XSD via `DefaultWsdl11Definition`; conceptual configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class OrderWsConfig {
    @Bean
    public XsdSchema orderSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition orderWsdl(XsdSchema orderSchema) {
        var wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setTargetNamespace("https://example.com/orders/v1");
        wsdl.setLocationUri("/ws");
        wsdl.setSchema(orderSchema);
        return wsdl;
    }
}
```

This example requires configuring `MessageDispatcherServlet` with an appropriate mapping (commonly `/ws/*`), along with the right Spring-WS dependencies and runtime version to function fully. `DefaultWsdl11Definition` can infer operations based on `Request`/`Response` suffix conventions, but it **does not generate Java classes and is not an XJC tool**. For WSDL contracts already finalized with partners, publishing a static WSDL or strictly verifying the generated WSDL is worth considering to prevent drift after library upgrades.

## 7. JAXB on the SOAP Client Side with WebServiceTemplate

On the caller side, Spring-WS `WebServiceTemplate` supports exchanging SOAP messages and can use a `Jaxb2Marshaller` to convert Java payloads into XML and XML responses back into objects.

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

Jaxb2Marshaller oxm = new Jaxb2Marshaller();
oxm.setContextPath("com.example.orders.contract");
oxm.afterPropertiesSet();

WebServiceTemplate template = new WebServiceTemplate();
template.setMarshaller(oxm);
template.setUnmarshaller(oxm);

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-2026-001");

GetOrderResponse response = (GetOrderResponse)
    template.marshalSendAndReceive(
        "https://api.example.com/ws", request);
```

The illustrative snippet assumes the request/response classes have appropriate JAXB root definitions and were generated in `com.example.orders.contract`. When XJC generates `JAXBElement` for roots, you must pass the exact type supported by the marshaller/unmarshaller. In a real application, you must also configure HTTP transport, TLS/certificates, timeouts, `SOAPAction` when required by the binding, SOAP Fault resolvers, and WS-Security if mandated by the contract.

### 7.1. Runtime Mapping and Contract Must Match

A client can compile successfully yet still fail at runtime if:

- JAXB code was generated from a different XSD version than the WSDL published by the server.
- Request/response namespaces do not match the QName expected by the Spring-WS endpoint.
- JAXB types belong to the `javax` generation while the runtime expects `jakarta`, or vice versa.
- The WSDL specifies a different `SOAPAction`, endpoint URL, SOAP version, or mandatory Header than the client configuration.
- The JAXB context is not aware of all packages/classes needed for marshalling/unmarshalling.

That is why the client should manage the **specific WSDL/XSD snapshot used for generation**, rather than unconditionally regenerating from the server's latest live WSDL URL on every build.

### 7.2. Separating the JAXB Contract Model from the Client Domain

The generated `GetOrderResponse` class carries XML structure and JAXB annotations. It should not become the central business data type of the entire application. Create a data translation adapter:

```text
SOAP XML
   ↓
JAXB GetOrderResponse (wire/contract model)
   ↓
OrderIntegrationMapper
   ↓
OrderView or calling application's domain model
```

As a result, when a partner adds an optional field or releases a v2 namespace, only the connector and mapper need to adapt if application semantics remain unchanged. Persistence or domain models should not carry JAXB annotations merely to serve an external API.

## 8. javax.xml.bind vs. jakarta.xml.bind: Compatibility Boundaries

A common mistake when combining Spring-WS and JAXB is using a code generator targeting one API generation while the application uses the other.

| Environment | Typical APIs | What to Check |
| --- | --- | --- |
| JAXB 2.x or legacy Java EE projects | `javax.xml.bind.*`, `javax.xml.bind.annotation.*` | Compatibility with the JAXB 2.x runtime and the Spring/framework version in use. |
| Jakarta XML Binding 3.x/4.x projects, common with Spring Framework 6 / Spring Boot 3+ | `jakarta.xml.bind.*`, `jakarta.xml.bind.annotation.*` | Choose XJC, API, and runtime from the same Jakarta generation and a supported version. |
| JDK XML date/time types | `javax.xml.datatype.XMLGregorianCalendar` | This package remains `javax.xml.datatype`; do not arbitrarily change it to `jakarta`. |
| JAXB provider/runtime | Implementation library included on the runtime classpath | Having only the API is insufficient to create and run a JAXB context in many environments. |

Example of two import sets that **cannot be swapped arbitrarily**:

```java
// Legacy JAXB generation:
import javax.xml.bind.JAXBContext;
import javax.xml.bind.annotation.XmlRootElement;
```

```java
// Modern Jakarta generation:
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.annotation.XmlRootElement;
```

Do not replace the text `javax` with `jakarta` across the generated sources folder to "fix" build errors. Instead, choose a **compatible XJC version**, regenerate code from the approved XSD, and inspect the dependency tree. Mixing APIs and implementations across generations can cause compile errors, missing-class errors, JAXB context failures, or incompatible method/annotation errors.

Beyond Java namespaces, align the Java version, Maven/Gradle plugin, JAXB provider, Spring-WS/Spring Framework, and XML APIs; do not infer runtime compatibility solely from identical class names.

## 9. XJC Helps Enforce the Contract, But Does Not Guarantee Contract Quality

### 9.1. Generated Code Is an Output of XSD, Not the Source of Truth

In contract-first development, the **governed XSD/WSDL** is the source of truth for the wire format. JAXB code is merely **one Java representation** of that contract. If the team edits `GetOrderResponse.java` generated by XJC directly, the next generation pass can overwrite the changes and cause drift from the XSD.

Responsibilities should be divided as follows:

| Layer | Who Changes It? | Example |
| --- | --- | --- |
| XSD/WSDL | Contract governance team, reviewed with integration partners | Add `estimatedDelivery` and decide on `minOccurs=0`. |
| Generated JAXB source | Regenerated by XJC/plugin from the same schema | `GetOrderResponse` gains a new field after generation. |
| Mapper/adapter | Application development team | Convert `XMLGregorianCalendar` to `Instant` using UTC rules. |
| Domain/application service | Business logic team | Rules determining delivery time or authorization checks. |
| Persistence entity | Data/storage team | Change tables/columns or queries without altering public XML. |

In particular, never return a JPA `@Entity` directly via JAXB, as doing so risks exposing internal details, cyclic relationships, lazy loading issues, and breaking the contract whenever the database schema changes.

### 9.2. Binding Customizations When Default Mappings Do Not Fit

XJC supports **binding customizations** to control certain schema-to-Java mappings, such as package/class naming, resolving name collisions, or type conversions supported by the toolchain. Binding files are typically versioned alongside XSDs and fed into the generation step; never modify the generated output directly.

However:

- Do not use customizations to silently alter the public XML structure once partners have signed off on the contract.
- Business-oriented conversions—such as timezones, payment statuses, or currencies—usually belong in a mapper/domain layer rather than inside generated JAXB classes.
- The binding file's syntax, namespace, and plugin extensions must match the JAXB/XJC version in use. Older JAXB 2.x examples may not apply verbatim to modern Jakarta XJC.

### 9.3. XJC Does Not Replace Schema Review

If an XSD uses `xs:string` for every field, XJC will still generate Java classes; that does not guarantee fields have length bounds, patterns, valid states, or clear semantics. XSD quality depends on design decisions:

- Define clear global elements and namespaces.
- Use appropriate data types instead of making every value a `String`.
- Specify `minOccurs`/`maxOccurs` cardinality, `nillable`, and `xs:sequence` ordering.
- Place data constraints that the schema can verify, while recognizing where business validation is required.
- Define versioning strategies and backward compatibility handling for legacy clients when adding fields or enum values.
- Plan for SOAP Faults and security rather than limiting documentation to Java types.

## 10. Compatibility: What Happens to JAXB Code When the Schema Changes?

| XSD Change | What XJC May Change | Risk to Clients |
| --- | --- | --- |
| Add optional element `minOccurs=0` | Adds field/getter/setter or metadata. | New XML responses may still break legacy generated clients; test empirically. |
| Add required element | Generated code includes a new field with required metadata. | Legacy clients omitting the field may be rejected during validation. |
| Rename namespace or global element | QName, annotations, factory, and root lookup change. | Endpoint mapping or client unmarshalling may fail to recognize the XML. |
| Change `xs:sequence` order | `propOrder`/mapping may change. | XSD validators or legacy clients may reject the new order. |
| Add `xs:enumeration` value | Java enum gains a new constant. | Legacy clients do not recognize the new value; may fail binding or misbehave. |
| Change `xs:decimal` to `xs:double` | Java `BigDecimal` may become `double`/`Double`. | Risk of precision loss and altered wire format/semantics. |
| Change `minOccurs` or `nillable` | Wrapper/null/`JAXBElement` usage may change. | Loss of absent/nil distinction, binding errors, or altered update semantics. |

**Backward compatibility is not just whether new code compiles.** Partners may be running JAXB/.NET code generated from an earlier released XSD. When modifying a contract, test legacy clients against new XML, validate legacy XML fixtures against the new schema, and verify business behavior when an optional field is absent.

### 10.1. Governance Process to Prevent Contract Drift

```mermaid
flowchart TD
    A["Propose XML contract change"] --> B["Review XSD/WSDL and compatibility"]
    B --> C["Update approved schema"]
    C --> D["Run XJC with version-pinned toolchain"]
    D --> E["Build Java and inspect mappings"]
    E --> F["Schema/endpoint/client compatibility tests"]
    F --> G{"Do existing clients still work?"}
    G -->|Yes| H["Controlled release"]
    G -->|No| I["Revise design or publish contract v2"]
    I --> B
```

To prevent unexpected regenerations, version XSD/WSDL files, publish approved artifacts, lock toolchain configurations, and diff XML outputs in CI. Do not blindly regenerate clients from the server's latest dynamic WSDL on every build, as server changes can silently alter client types.

## 11. Testing XJC, JAXB, and Spring-WS Layer by Layer

A comprehensive test suite for contract-first work should include:

| Test Type | Question Answered | Example |
| --- | --- | --- |
| **XSD compilation / code generation** | Does XJC resolve all `include`/`import` directives and generate code cleanly? | Run the generate task on a clean build and verify generated sources compile. |
| **Marshalling** | Do Java objects produce the right namespace, elements, and order? | Marshal `GetOrderResponse` and validate XML against `orders.xsd`. |
| **Unmarshalling** | Does valid XML produce the expected objects and data types? | Unmarshal a request with `orderId`, enum, and decimal/date values. |
| **Schema validation negative cases** | Are missing fields, invalid enums, invalid lengths, or wrong element orders rejected? | `orderId=""`, `status=UNKNOWN`, `totalAmount=-1`. |
| **Spring-WS endpoint** | Does `@PayloadRoot` match the XML QName and return the expected payload? | `MockWebServiceClient` with a real SOAP request. |
| **SOAP client** | Does `WebServiceTemplate` send/receive using the right WSDL, `SOAPAction`, and SOAP version? | Test request/response against a real server or compatible mock. |
| **Compatibility** | Can legacy clients read responses after XSD/XJC changes? | Clients generated from released schemas and old/new XML fixtures. |
| **SOAP Fault** | Are schema errors, order-not-found, and server errors represented properly? | Verify Fault code, reason, and public detail. |
| **Security** | Do parser/JAXB settings, WS-Security, certificates, and authorization protect data properly? | Missing signature, invalid token, unauthorized principal, oversized XML, or external entity. |

### 11.1. Round-Trip Test Example

Concept of a small test:

```text
Create GetOrderResponse:
  orderId = "ORD-2026-001"
  status = CONFIRMED
  totalAmount = 129.50
        ↓ JAXB marshal
Verify XML QName, namespace, element order, values
        ↓ XSD validate
        ↓ JAXB unmarshal
Verify business values remain intact
```

Round-trip tests catch mapping defects, but **they do not replace testing with cross-platform clients**. Using the same JAXB runtime on both sides can sometimes mask compatibility issues that a .NET client or a client generated from an older WSDL would encounter.

### 11.2. Error Tests Must Distinguish Schema Errors from Business Errors

If `orderId` is empty, the schema can reject it when validation is enabled. If `orderId` has valid syntax but the order does not exist, that is a business issue. If the SOAP Envelope has the wrong namespace or a mandatory Header is not understood, that may be a protocol error.

Spring-WS provides mechanisms to translate exceptions into SOAP Faults, but **XJC does not generate business Fault rules from a simple payload schema**. Publish error codes, reasons, and details according to the contract, and never expose stack traces, SQL, or secrets in responses.

### 11.3. Generated Code Does Not Mean the Parser Is Safe

When processing untrusted XML, configure the XML parser and schema resolver to prevent XXE, external resource access, and resource exhaustion. For SOAP with WS-Security, verify signatures over the exact nodes used by the application, and manage certificate trust and caller authorization. JAXB only maps data based on metadata; the presence of JAXB annotations or an XSD **does not authenticate the sender**.

SOAP Headers may contain WS-Security tokens, timestamps, and signatures; those components require appropriate interceptors and a security stack. `@RequestPayload` on a JAXB class does not automatically read or validate Headers.

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `xjc: command not found` | Current JDK does not bundle XJC, or the tool is not installed/configured. | Configure XJC explicitly via Maven/Gradle or a compatible distribution. |
| Java compile reports missing `javax.xml.bind.annotation` | Code was generated for JAXB 2.x while runtime/build uses Jakarta or lacks legacy APIs. | Select matching XJC/API/runtime for your Spring stack and regenerate. |
| Missing `jakarta.xml.bind` error | Project uses Jakarta binding but lacks API/runtime dependencies or has classpath issues. | Declare the proper dependencies and inspect the dependency tree. |
| Cannot create JAXB context | Missing provider, mixed API generations, wrong package, or binding class mismatch. | Verify provider, versions, `contextPath`, and generated code. |
| Marshal reports missing `@XmlRootElement` | Java type represents a complex type rather than a global element. | Use `ObjectFactory`/`JAXBElement` with the right QName or a valid binding. |
| `@PayloadRoot` does not match | Body namespace URI or local name differs from the endpoint mapping. | Inspect the actual SOAP XML, QName, endpoint configuration, and WSDL. |
| XML parses despite violating XSD | Schema validation is not enabled or uses the wrong schema version. | Configure `PayloadValidatingInterceptor`/JAXB `Schema` or a suitable validator. |
| Unknown enum value on client | Server returns a new value absent from the legacy XSD enum. | Analyze compatibility, version the contract/mapping, and test legacy clients. |
| Date/time values shifted | `XMLGregorianCalendar` ↔ `Instant`/`LocalDateTime` mapping lacks timezone rules. | Define explicit UTC/offset rules and test boundary cases. |
| Returning a JPA entity directly | Wire model coupled to persistence; risks leaking fields, lazy proxies, or cyclic references. | Separate JAXB contract types and use an application mapper. |

## 13. Hands-On Exercise

Suppose the team is extending `GetOrderResponse` to include a three-letter uppercase `currency` code without changing how data is stored internally.

Exercise requirements:

1. Add a `CurrencyCodeType` to the XSD with the three-letter pattern `[A-Z]{3}`; add the `currency` element to the response at the agreed position and decide whether it is required or optional.
2. Re-run XJC through the build and inspect the new field, getter/setter, and annotations in `GetOrderResponse`.
3. Update `OrderContractMapper` to map the currency from the application model to the JAXB type; do not edit generated code directly.
4. Marshal a response containing `USD`, verify the namespace and element order, and validate the XML against the updated XSD.
5. Test `usd` and a four-character string to confirm schema validation catches the violations when enabled.
6. Test a client generated from the previous XSD version; document whether it accepts or rejects the response containing `currency`, then decide whether a v2 contract is needed.
7. Verify that persistence fields such as `internalRiskScore` are not exposed and that SOAP Faults and security behavior remain unchanged outside the agreed scope.

**Completion criteria:** Sources regenerate reproducibly from XSD; application code never modifies generated classes; XML response passes validation; legacy client compatibility is evaluated empirically; authorization boundaries and public data remain clearly separated.

## 14. Self-Check Questions

1. How do XJC and the JAXB runtime differ in **execution timing**, inputs, and responsibilities?
2. Why must XSD/WSDL be treated as the source of truth in contract-first design, even when generated Java classes have complete annotations?
3. Does the generated `GetOrderResponse` Java class always have `@XmlRootElement`? When is `JAXBElement` required?
4. What are the purposes of `ObjectFactory` and `package-info.java` in generated JAXB code?
5. Does a successful JAXB unmarshal prove that `minLength` or `fractionDigits` were checked? Why or why not?
6. Why does `XMLGregorianCalendar` stay in `javax.xml.datatype` when JAXB annotations are in `jakarta.xml.bind`?
7. If a Spring-WS endpoint fails to match `@PayloadRoot`, which QName in the SOAP message should you inspect?
8. Does adding a new enum value to an XSD and regenerating Java classes guarantee compatibility with legacy clients?
9. Why should you not return a JPA entity directly from a SOAP endpoint even if JAXB can marshal it?
10. Which testing layers must pass before releasing a new schema to Java/.NET partners?

**Key takeaway:** **XJC** transforms a **reviewed XSD** into Java classes carrying binding metadata; the **JAXB runtime** marshals/unmarshals those classes to and from XML; **Spring-WS** routes and exchanges SOAP messages. These three roles connect together without replacing one another. By governing code generation tools, namespaces, schema validation, domain mapping, SOAP Faults, WS-Security, certificates, and compatibility test suites as parts of a single public contract, teams can evolve SOAP services reliably even as internal Java code and databases change.
