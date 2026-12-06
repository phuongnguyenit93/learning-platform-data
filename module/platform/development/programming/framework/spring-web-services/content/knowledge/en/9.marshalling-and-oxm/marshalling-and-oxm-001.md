# Marshalling, Unmarshalling, and the Role of Spring OXM

A SOAP service typically exchanges **XML**, while Java business code wants to work with strongly typed objects such as `LookupOrderRequest`, `LookupOrderResponse`, or `BigDecimal`. **Marshalling** converts a Java object into XML; **unmarshalling** reads XML and recreates the Java object. This serves as the bridge between the data contract on the wire and the processing model inside the application.

In the **SPRING_WEB_SERVICES** module, under the **Marshalling and OXM** chapter, these two operations play a central role when building **contract-first** SOAP services with Spring Web Services (Spring-WS). XSD/WSDL defines the messages, JAXB provides Java–XML mapping, Spring OXM provides a unified interface for conversion, and the endpoint and SOAP client coordinate sending and receiving payloads. For stable enterprise system integration, you also need to understand schema validation, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing.

The examples use Java with the **Jakarta XML Binding** API and the Jakarta-era Spring Framework/Spring-WS. Legacy `javax.xml.bind.*` code from older projects belongs to a different API family; you must choose consistent versions of Java, Spring, and the JAXB library.

## 1. What Are Marshalling and Unmarshalling?

**Marshalling** is the process of representing a Java object as XML data according to mapping rules:

```text
LookupOrderRequest { orderId = "ORD-1001" }
                │
                │ marshal
                ▼
<o:LookupOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:orderId>ORD-1001</o:orderId>
</o:LookupOrderRequest>
```

**Unmarshalling** is the reverse direction:

```text
<o:LookupOrderResponse xmlns:o="https://example.org/orders/v1">
    <o:orderId>ORD-1001</o:orderId>
    <o:status>CONFIRMED</o:status>
    <o:total>125000.00</o:total>
</o:LookupOrderResponse>
                │
                │ unmarshal
                ▼
LookupOrderResponse {
    orderId = "ORD-1001",
    status = "CONFIRMED",
    total = BigDecimal("125000.00")
}
```

Both directions must use **the same XML contract**: QName, element order, data types, occurrence counts, and namespace rules. You cannot simply rely on Java field names matching XML tag names and assume every message will be compatible.

### 1.1. Distinguishing the Layers in SOAP

```mermaid
flowchart LR
    C["SOAP client: Java object"]
    M["JAXB / Spring OXM: marshal"]
    S["SOAP Envelope, Header, Body"]
    U["JAXB / Spring OXM: unmarshal"]
    E["Spring-WS @Endpoint: Java object"]
    C --> M --> S --> U --> E
    E -. "reverse response flow" .-> C
```

**JAXB typically maps the business XML payload**, such as the `LookupOrderRequest` element inside the SOAP Body. Spring-WS and the message factory (typically SAAJ-based in the corresponding configuration) handle the SOAP Envelope, Header, Body, SOAP version, and transport. A `Jaxb2Marshaller` **does not build the entire SOAP Envelope itself**, does not send HTTP requests itself, and does not verify WS-Security itself.

| Concept | Input | Output | Responsibility |
| --- | --- | --- | --- |
| Marshalling | Java object | XML as a `Result` or equivalent | Write object data out to XML |
| Unmarshalling | XML as a `Source` or equivalent | Java object / sometimes `JAXBElement<?>` | Read XML into a Java model |
| XSD validation | XML + schema | Valid or list of errors | Verify structure and types against the contract |
| SOAP message processing | SOAP Envelope | Header/Body/Fault and message context | Handle the SOAP protocol |
| Endpoint business logic | Business object | Business result or error | Execute service behavior |
| WS-Security | SOAP message + keys/policy | Verification, signing, or encryption result | Protect messages according to policy |

Marshalling **is not synonymous with default Java serialization** like `ObjectOutputStream`. XML is an exchange format based on schemas, namespaces, and QNames, allowing non-Java systems to process it. Marshalling also does not mean an HTTP request cycle; you can invoke a marshaller directly in unit tests.

## 2. The XSD Contract as the Starting Point of Contract-First

Suppose you need to look up an order by ID. The XSD declares two global elements, one for the request and one for the response:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           xmlns:tns="https://example.org/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="LookupOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="LookupOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
                <xs:element name="total" type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Key points to note:

1. The two **root elements** have QNames `{https://example.org/orders/v1}LookupOrderRequest` and `{https://example.org/orders/v1}LookupOrderResponse`, respectively.
2. `elementFormDefault="qualified"` requires locally declared child elements to belong to the target namespace; an `<orderId>` without a namespace is not automatically equivalent to `<o:orderId>`.
3. `xs:sequence` enforces order: the response must contain `orderId`, `status`, and then `total`.
4. `xs:decimal` maps naturally to `java.math.BigDecimal`, which is preferable to binary floating-point numbers when representing monetary amounts per the contract.
5. This is a **structural contract** and does not check whether the order exists or whether its status is allowed; business constraints must be handled separately or expressed additionally in the schema where feasible.

In a **document/literal** WSDL, `wsdl:message/wsdl:part` can reference these two global elements. The JAXB model and the Spring-WS endpoint/client must correspond to the published XSD version.

## 3. How Does JAXB Map Java Objects and XML?

**Jakarta XML Binding (JAXB)** defines annotations, the context, and the marshal/unmarshal operations. The JAXB runtime provider executes those operations. In real applications, Java classes are usually **generated from the XSD using Jakarta JAXB–compatible tools**; the handwritten classes below are meant to clearly illustrate the mapping.

### 3.1. Request Class

```java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
        name = "LookupOrderRequest",
        namespace = "https://example.org/orders/v1")
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {"orderId"})
public class LookupOrderRequest {

    @XmlElement(
            name = "orderId",
            namespace = "https://example.org/orders/v1",
            required = true)
    private String orderId;

    public LookupOrderRequest() {
        // JAXB needs to be able to instantiate the class when unmarshalling.
    }

    public LookupOrderRequest(String orderId) {
        this.orderId = orderId;
    }

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }
}
```

### 3.2. Response Class

```java
import java.math.BigDecimal;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
        name = "LookupOrderResponse",
        namespace = "https://example.org/orders/v1")
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {"orderId", "status", "total"})
public class LookupOrderResponse {

    @XmlElement(namespace = "https://example.org/orders/v1",
                required = true)
    private String orderId;

    @XmlElement(namespace = "https://example.org/orders/v1",
                required = true)
    private String status;

    @XmlElement(namespace = "https://example.org/orders/v1",
                required = true)
    private BigDecimal total;

    public LookupOrderResponse() { }

    public String getOrderId() { return orderId; }
    public void setOrderId(String orderId) { this.orderId = orderId; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }
}
```

In both examples, each class must reside in its **own Java file** and use the appropriate Jakarta JAXB dependencies. They are illustrative models corresponding to the XSD; in formal contract-first development, prefer **generating code from the XSD** and using the generated classes.

### 3.3. Meaning of the Annotations

| Annotation | Meaning |
| --- | --- |
| `@XmlRootElement` | Specifies the root element QName that JAXB can marshal directly |
| `@XmlAccessorType(XmlAccessType.FIELD)` | Maps fields directly, avoiding reliance on getter/setter inference |
| `@XmlType(propOrder = {...})` | Defines the order in which fields are emitted to XML |
| `@XmlElement(name, namespace)` | Controls the name and namespace of the child element |
| `@XmlElement(required = true)` | Mapping/schema metadata; **does not replace XSD validation** |
| `@XmlAttribute` | Maps an XML attribute instead of a child element |
| `@XmlValue` | Maps a simple text value for supported types |
| `@XmlJavaTypeAdapter` | Converts special Java types using an adapter |

**Do not rely on `required = true` to guarantee that input always has a value.** An unmarshaller without schema validation enabled can still produce an object with null fields in certain cases where elements are missing. Contract and business checks must be enforced at the appropriate layer.

## 4. What Problem Does Spring OXM Solve?

**OXM** stands for *Object/XML Mapping*. Instead of having the application depend directly on the marshal/unmarshal APIs of a specific XML library, Spring provides common **interfaces**:

```java
// Two conceptual interfaces (illustrating only the primary signatures).
public interface Marshaller {
    boolean supports(Class<?> clazz);
    void marshal(Object graph, javax.xml.transform.Result result);
}

public interface Unmarshaller {
    boolean supports(Class<?> clazz);
    Object unmarshal(javax.xml.transform.Source source);
}
```

This is a **simplified representation**, omitting full throws clauses, generics, and API details. The actual interfaces reside in `org.springframework.oxm.Marshaller` and `org.springframework.oxm.Unmarshaller`. `Source` and `Result` belong to **JAXP/Java SE** (`javax.xml.transform.*`), which is why they still use the `javax` namespace even in applications using Jakarta JAXB.

Spring OXM helps:

- Standardize how application code invokes conversion via `Source`/`Result`, regardless of the underlying mapping mechanism.
- Integrate the marshaller into the Spring IoC container, configure it via beans, and reuse it across endpoints and clients.
- Centralize creating the JAXB context, managing mappings, and handling conversion errors in a single component.
- Reduce boilerplate code for initializing `JAXBContext` and marshallers in every service/client.
- Allow Spring-WS components to interact with data contracts through the OXM abstraction when the corresponding adapter/message processor is configured.

**Spring OXM does not replace the JAXB runtime.** `Jaxb2Marshaller` is an implementation of the Spring OXM interfaces backed by JAXB; you still need `jakarta.xml.bind-api` and a suitable runtime provider in a Jakarta application.

### 4.1. `Jaxb2Marshaller` Fulfills Both Roles

Spring provides `org.springframework.oxm.jaxb.Jaxb2Marshaller`, a single component that implements both:

```text
Spring OXM Marshaller
          ▲
          │
    Jaxb2Marshaller ───→ JAXBContext / JAXB runtime
          │
          ▼
Spring OXM Unmarshaller
```

**Watch the name distinction:** `org.springframework.oxm.Marshaller` is the Spring interface, whereas `jakarta.xml.bind.Marshaller` is the low-level JAXB API. `Jaxb2Marshaller` uses JAXB under the hood while exposing the Spring OXM interfaces to the application.

## 5. Configuring `Jaxb2Marshaller` in Spring

Example configuring the two classes from section 3:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OxmConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setClassesToBeBound(
                LookupOrderRequest.class,
                LookupOrderResponse.class);

        // No need for DTDs or external entities for business payloads.
        marshaller.setSupportDtd(false);
        marshaller.setProcessExternalEntities(false);
        return marshaller;
    }
}
```

`setClassesToBeBound(...)` works well when you know the exact list of JAXB classes. Once managed by Spring, the bean is initialized according to the container lifecycle; you do not need to call `afterPropertiesSet()` manually in a standard application.

For projects with many classes generated from XSDs, you can use one of these alternatives instead:

```java
marshaller.setContextPath("org.example.orders.schema");
// Or depending on how the classes are organized:
marshaller.setPackagesToScan("org.example.orders.schema");
```

**Choose an appropriate context configuration strategy**:

| Approach | Suitable When | What to Check |
| --- | --- | --- |
| `setClassesToBeBound(...)` | Few classes, explicit control over classes desired | Includes all root/request/response types that need conversion |
| `setContextPath(...)` | Conventional JAXB-generated packages | Has `ObjectFactory` or `jaxb.index` and proper metadata to create the JAXB context |
| `setPackagesToScan(...)` | Want to scan for JAXB annotations across packages | Scanning cost/rules and that the required classes are actually discovered |

These approaches are alternatives **based on how your model is organized**. Avoid configuring a context path from an older XSD version and manually renaming the Java package without regenerating the model.

### 5.1. Performing Marshalling and Unmarshalling Directly

The following example calls Spring OXM **without an HTTP/SOAP Envelope**, which is convenient for smoke testing:

```java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

public final class OrderXmlMapping {
    private final Jaxb2Marshaller marshaller;

    public OrderXmlMapping(Jaxb2Marshaller marshaller) {
        this.marshaller = marshaller;
    }

    public String toXml(LookupOrderRequest request) {
        StringWriter xml = new StringWriter();
        marshaller.marshal(request, new StreamResult(xml));
        return xml.toString();
    }

    public LookupOrderRequest fromXml(String xml) {
        Object value = marshaller.unmarshal(
                new StreamSource(new StringReader(xml)));
        return (LookupOrderRequest) value;
    }
}
```

With the two classes annotated with `@XmlRootElement` above, direct unmarshalling can return the corresponding object. With some other generated schemas, the result may be a **`JAXBElement<T>`**; inspect the root object type rather than casting unconditionally. If you construct `new Jaxb2Marshaller()` outside Spring IoC, you must configure the mapping and invoke the appropriate initialization lifecycle before use.

### 5.2. Verifying the XML Output Against the Contract

Calling:

```java
new LookupOrderRequest("ORD-1001")
```

with the configuration above will produce XML with a structure equivalent to:

```xml
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<ns2:LookupOrderRequest xmlns:ns2="https://example.org/orders/v1">
    <ns2:orderId>ORD-1001</ns2:orderId>
</ns2:LookupOrderRequest>
```

Details such as **the `ns2` prefix, the XML declaration, and pretty-printing** depend on the JAXB provider and output configuration. The `ns2` prefix has no business meaning; a QName consists of **namespace URI + local name**. Tests should compare XML structure and namespaces, rather than treating prefix differences as errors.

If a request omits the namespace on `orderId` or changes the order of child elements, the XML might still parse but will violate the XSD in section 2. Do not use byte-for-byte XML string comparison as the sole measure of compatibility.

## 6. Integrating Spring OXM with a SOAP Client

Spring-WS's `WebServiceTemplate` can use a marshaller/unmarshaller to convert between objects and SOAP payloads.

### 6.1. `WebServiceTemplate` Bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class SoapClientConfiguration {

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        return template;
    }
}
```

At runtime, you need a **message factory** matching the SOAP version (typically SAAJ-based if using SAAJ) along with the required dependencies. Spring-WS handles building and sending the SOAP message; `Jaxb2Marshaller` only processes the Java–XML payload.

### 6.2. Sending an Object and Receiving a Response Object

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class OrdersSoapClient {
    private final WebServiceTemplate template;
    private final String endpointUri;

    public OrdersSoapClient(WebServiceTemplate template,
                            String endpointUri) {
        this.template = template;
        this.endpointUri = endpointUri;
    }

    public LookupOrderResponse lookup(String orderId) {
        LookupOrderRequest request = new LookupOrderRequest(orderId);

        Object raw = template.marshalSendAndReceive(
                endpointUri,
                request,
                new SoapActionCallback(
                        "https://example.org/orders/v1/LookupOrder"));

        return (LookupOrderResponse) raw;
    }
}
```

`endpointUri` should come from environment configuration or your chosen configuration mechanism. The `SOAPAction` value in this example is an **assumed SOAP 1.1 contract value**; a real application must read `soap:operation soapAction` from the WSDL and use the exact value. `SOAPAction` differs from the endpoint URL and does not determine JAXB mapping on its own.

A valid invocation can produce a SOAP 1.1 request:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="https://example.org/orders/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <o:LookupOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:LookupOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

If you need to add WS-Security tokens, signatures, or business headers, you must use the appropriate Spring-WS callbacks, interceptors, or message processing and verify interoperability policies. **The marshaller does not automatically add a security SOAP Header** just because the request class has JAXB annotations.

## 7. Integrating Unmarshalling and Marshalling at the Endpoint

For a SOAP service receiving `LookupOrderRequest`, an endpoint can accept the object directly and return a response object:

```java
import java.math.BigDecimal;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";

    @PayloadRoot(namespace = NS, localPart = "LookupOrderRequest")
    @ResponsePayload
    public LookupOrderResponse lookup(
            @RequestPayload LookupOrderRequest request) {

        LookupOrderResponse response = new LookupOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus("CONFIRMED");
        response.setTotal(new BigDecimal("125000.00"));
        return response;
    }
}
```

This is an endpoint example for a JAXB model with `@XmlRootElement`. Spring-WS selects the endpoint by the **payload root element QName** via `@PayloadRoot`. Then the corresponding argument resolver/endpoint adapter converts the request and response. How JAXB/marshalling is handled for the endpoint depends on the Spring-WS version and parameter types; declaring a `Jaxb2Marshaller` bean for the client **does not automatically guarantee** that every server method will use that adapter.

If the endpoint uses JAXB-generated types without `@XmlRootElement` or requires special mapping, you must configure an **endpoint adapter/method processor** that supports that payload form, or use `JAXBElement<?>`/a wrapper per the contract. Do not change the XSD QName or rewrite the SOAP Body manually just to avoid configuring conversion.

### 7.1. Full Processing Flow

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant W as Spring-WS/SOAP
    participant O as OXM/JAXB
    participant E as @Endpoint
    C->>W: SOAP request (XML)
    W->>W: Read Envelope/Body, interceptors
    W->>O: Unmarshal payload
    O->>E: LookupOrderRequest
    E->>E: Business validation, lookup
    E->>O: LookupOrderResponse
    O->>W: Marshal XML payload
    W-->>C: SOAP response
```

The diagram only illustrates the typical flow. Schema validation, WS-Security verification, authorization, exception resolvers, and interceptors can be configured at different stages. Data passed into `@Endpoint` must still be validated according to business logic even when JAXB succeeds in instantiating the object.

### 7.2. When to Use Raw XML Instead of Objects?

Spring-WS also supports XML processing models such as DOM/JDOM/SAX/StAX depending on the endpoint adapter and configuration. An endpoint that needs to read very flexible content, process documents with complex mixed content, or preserve certain XML structures that are hard to map can use an XML representation instead of JAXB POJOs.

Choosing raw XML does not mean abandoning the XSD contract. Conversely, using JAXB POJOs does not mean every arbitrary XML document will map cleanly. Choose the representation that fits the data and processing requirements.

## 8. JAXB Root Elements, `JAXBElement`, and Common Mapping Pitfalls

### 8.1. Why Is `JAXBElement<T>` Sometimes Needed?

When generating code from an XSD, a complex type used by **multiple global elements**, or certain other schema constructs, can produce a Java class **without `@XmlRootElement`**. JAXB tools may provide an `ObjectFactory` with `@XmlElementDecl` methods to create a `JAXBElement<T>` carrying both **QName and value**:

```java
// Conceptual illustration; QName must match the actual XSD.
QName name = new QName(
        "https://example.org/orders/v1",
        "LookupOrderRequest");
JAXBElement<LookupOrderRequest> root =
        new JAXBElement<>(
                name, LookupOrderRequest.class, request);
```

This snippet assumes the `request` variable and imports for `QName` and `JAXBElement` are present. In formal generated code, **use `ObjectFactory`** when available to ensure the exact QName, scope, and schema structure. Do not invent a root name based on the class name if the WSDL/XSD publishes a different name.

With `@XmlRootElement` as in section 3, JAXB can marshal the instance directly. With `JAXBElement<T>`, some Spring OXM APIs return the wrapper object instead of the `T` value; tests must reflect the exact JAXB contract and configuration supporting `JAXBElement`.

### 8.2. Cases Requiring Special Handling

| Case | Meaning and Risk |
| --- | --- |
| Wrong namespace | QName differs from the contract; Spring-WS may fail to match `@PayloadRoot` or validation may fail |
| `@XmlType(propOrder)` out of sync with XSD | Marshalled XML element order is wrong; strict schema clients/servers will reject it |
| Missing `@XmlRootElement` | Direct marshalling may fail with “missing root element”; use `ObjectFactory`/`JAXBElement` as appropriate |
| `List<T>` from `maxOccurs>1` | JAXB preserves the list of elements; list order can become the wire order |
| Optional element `minOccurs=0` | May be absent; not automatically identical to an element that is present but empty |
| `nillable=true` and `xsi:nil=true` | Marks nil per schema; distinct from omitting the element |
| `@XmlJavaTypeAdapter` | Can alter representation of dates/times, IDs, or custom types; needs round-trip testing |
| Numeric type `xs:decimal` | Use `BigDecimal` to preserve the required decimal precision |
| Mixed content | Interleaved text and elements with ordering; may require `@XmlMixed` and a multi-type content list |
| Unknown elements/versions | Older clients may fail to handle new fields; version compatibility testing is required |

**Note:** In XML, attribute order is insignificant, whereas child element order may be constrained by `xs:sequence`. Namespace prefixes can change while the QName remains identical as long as the URI stays the same.

## 9. Marshalling Does Not Replace XSD Validation

This is an important boundary in Spring-WS design:

- **JAXB mapping:** Can the XML be converted into a Java object?
- **XSD validation:** Does the XML strictly conform to the schema's types, order, occurrences, facets, and namespaces?
- **Business validation:** Does the order ID exist, is the caller authorized to view the order, and is the status valid?
- **Security validation:** Do the SOAP signature, token, certificate, timestamp, and signed elements satisfy policy?

For instance, the XSD in section 2 defines `orderId` as required. If the payload omits the `<orderId>` element, an unmarshaller in some configurations may still create a request with `orderId == null`. Therefore, the endpoint should have formal validation and necessary business checks.

### 9.1. Validating Schemas with a Spring-WS Interceptor

Spring-WS provides `PayloadValidatingInterceptor` to validate payloads against an XSD. An example bean setup:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Bean
public XsdSchema ordersSchema() {
    return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
}

@Bean
public PayloadValidatingInterceptor ordersValidatingInterceptor(
        XsdSchema ordersSchema) {
    PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
    interceptor.setXsdSchema(ordersSchema);
    interceptor.setValidateRequest(true);
    interceptor.setValidateResponse(true);
    return interceptor;
}
```

These are bean methods that must be placed inside a `@Configuration` class. **The interceptor bean must be registered** in the Spring-WS interceptor chain (for example via `WsConfigurer#addInterceptors`), and the schema must be present on the classpath. Simply declaring the bean method does not guarantee validation is invoked in every configuration.

### 9.2. Configuring a Schema on the Marshaller

`Jaxb2Marshaller` also supports setting a schema for JAXB operations:

```java
marshaller.setSchema(
        new ClassPathResource("xsd/orders.xsd"));
```

This is an **additional or alternative option at a different layer**, not automatically synonymous with a request/response interceptor at the SOAP boundary. When you need to ensure every external message complies with the contract, determine the exact validation location, error-handling behavior, and request/response scope. Avoid enabling multiple redundant validation passes without understanding the purpose of each layer.

### 9.3. SOAP Faults When Conversion Fails

Errors can originate from multiple layers:

| Origin | Example | Handling Direction |
| --- | --- | --- |
| XML parser/message factory | Malformed XML, wrong SOAP version | Return an appropriate protocol error, log in a controlled manner |
| Schema validation | Element out of order/wrong namespace/wrong type | Return a contract request error, map to an appropriate SOAP Fault |
| JAXB unmarshal | Cannot create root object, cannot map type | Check schema, JAXB context, and error mapping |
| Endpoint business logic | Order not found, unauthorized | Map business error to a Fault/message per the contract |
| JAXB marshal response | Response object has wrong annotations or missing type | Investigate server-side configuration and bug |
| WS-Security | Invalid signature, token, or certificate | Reject per security policy without leaking sensitive details |

On the SOAP client side, Spring-WS may throw `SoapFaultClientException` when receiving a SOAP Fault, while marshal/unmarshal failures surface as XML mapping exceptions. **Do not catch all exceptions and treat them as business errors**; distinguish transport, contract, mapping, security, and business failures.

## 10. Performance, Lifecycle, and Thread Safety

### 10.1. Reuse the JAXB Context Instead of Creating It per Request

Creating a `JAXBContext` can incur annotation scanning and metadata construction overhead. A sound configuration practice is to declare **one `Jaxb2Marshaller` bean per application/context** managed and reused by Spring.

However, note the distinction:

- **`JAXBContext`** is designed to be reused and shared where appropriate.
- **Low-level `jakarta.xml.bind.Marshaller` and `Unmarshaller`** instances are mutable and should not be shared across concurrent requests directly; create them per use or manage them with a thread-safe strategy.
- **`Jaxb2Marshaller`** in a Spring application is designed to be used as a shared bean for its marshal/unmarshal methods; you still need to respect the component's configuration and lifecycle.

Do not instantiate `new Jaxb2Marshaller()`, configure its context, and marshal inside every single request just to avoid injecting a bean; that is expensive and error-prone.

### 10.2. Memory, Streaming, and Large Payloads

Marshalling and unmarshalling can use `StreamSource`/`StreamResult` and other `Source`/`Result` types, but choosing a stream source **does not guarantee end-to-end streaming across the entire SOAP pipeline**. The SOAP message factory, interceptors, signature verification, or JAXB may still hold structures in memory.

For large payloads:

1. Limit SOAP message size, XML depth, and element counts.
2. Inspect how the message factory and XML parser use memory.
3. Consider SOAP attachments/MTOM or an appropriate transfer mechanism if the contract requires binary data.
4. Test throughput and memory usage with realistic representative data.
5. Watch logging: avoid logging full XML containing sensitive data, tokens, or large payloads.

Spring OXM standardizes mapping, but does not eliminate transport costs, DOM tree overhead, attachment handling, or canonicalization for XML signatures.

## 11. XML Security and WS-Security in the OXM Flow

Untrusted XML can contain DTDs, external entities, or structures that exhaust resources. When unmarshalling external input:

- Keep `setSupportDtd(false)` and `setProcessExternalEntities(false)` when the application does not need to process DTDs or external entities.
- For custom parsers and schema factories, verify their security settings as well; do not rely solely on a single marshaller option to protect the entire pipeline.
- Control schema imports/includes, payload size, and parser limits.
- For SOAP services, check interceptors and transport security before passing untrusted data into business logic.

**WS-Security** features such as digital signatures, encryption, timestamps, tokens, and certificates operate at the SOAP message level. A message can **marshal cleanly via JAXB yet have an invalid signature**; conversely, a validly signed message can still **fail XSD or business rules**. Configure security interceptors according to the agreed policy and verify certificate trust and the scope of signed elements.

If XML is modified after signing (adding/removing elements, reordering signed content, changing values), signature verification can fail. XML canonicalization normalizes certain representational differences but does not allow arbitrary structural modifications. Therefore, do not "fix" a signed payload by unmarshalling and re-marshalling it before security verification and authorized processing steps.

## 12. Testing Marshalling and Unmarshalling

A good test does not merely assert that `marshal()` and `unmarshal()` throw no exceptions; it verifies **QNames, data, structure, schema compliance, and compatibility**.

### 12.1. Unit Testing Round-Trip with Spring OXM

```java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import static org.junit.jupiter.api.Assertions.*;

class OrderMarshallingTest {

    @Test
    void canRoundTripRequest() throws Exception {
        Jaxb2Marshaller oxm = new Jaxb2Marshaller();
        oxm.setClassesToBeBound(
                LookupOrderRequest.class,
                LookupOrderResponse.class);
        oxm.setSupportDtd(false);
        oxm.setProcessExternalEntities(false);
        oxm.afterPropertiesSet();

        StringWriter writer = new StringWriter();
        oxm.marshal(new LookupOrderRequest("ORD-1001"),
                    new StreamResult(writer));

        String xml = writer.toString();
        assertTrue(xml.contains("LookupOrderRequest"));
        assertTrue(xml.contains("ORD-1001"));

        Object raw = oxm.unmarshal(
                new StreamSource(new StringReader(xml)));
        LookupOrderRequest result = (LookupOrderRequest) raw;
        assertEquals("ORD-1001", result.getOrderId());
    }
}
```

The test above is a **smoke/round-trip test** for the configured mapping. Because both the marshaller and unmarshaller can share the exact same schema deviation, this test alone **does not prove the XML conforms to the XSD**. You should add a schema validator or precise XML assertions for QNames, namespaces, and element ordering.

### 12.2. Essential Test Matrix

| Test Case | What to Verify |
| --- | --- |
| Marshal valid request | Root QName, namespace, required fields, and XML order match the XSD |
| Unmarshal valid request | Object has the expected type and all fields are populated |
| Marshal then unmarshal | Round-trip preserves values and ordered repeating elements |
| XML with wrong namespace URI | Schema validation or mapping catches it per configuration |
| XML violating `xs:sequence` order | XSD validator rejects it |
| Missing `minOccurs=1` field | Validator rejects it; do not rely solely on Java annotations |
| Absent, empty, and `xsi:nil` elements | Distinguished accurately per contract and mapping |
| Decimal types | `xs:decimal` ↔ `BigDecimal` retains required precision |
| `JAXBElement<T>` root | Wrapper and QName handled properly without invalid casts |
| Unknown elements on contract version change | Reveals actual compatibility with older JAXB clients |
| Successful SOAP endpoint | `MockWebServiceClient` returns response with expected payload |
| SOAP client sends request | `MockWebServiceServer` inspects the XML generated by `WebServiceTemplate` |
| Schema validation failure | SOAP Fault/exception matches configuration |
| Missing JAXB/SAAJ provider | Runtime smoke test catches it prior to deployment |
| WS-Security (if used) | Signature, certificate, timestamp, and signed content satisfy policy |
| XML with external entities | Does not access external resources per security policy |

### 12.3. Contract Testing Across Versions

When the XSD/WSDL changes, regenerate the JAXB classes and test both directions if simultaneous support is required: **old client → new server** and **new client → old server**. Adding an optional element may keep old requests valid under the new XSD, but clients using the old XSD/model might fail to handle new responses containing unknown elements.

Do not manually tweak `@XmlType(propOrder)` or namespaces as a local "patch" when the official contract differs. Update the source contract, version it appropriately, and regenerate/test.

## 13. Diagnosing Issues by Layer

| Symptom | Check First |
| --- | --- |
| `JAXBContext` reports no provider found | `jakarta.xml.bind-api` and `jaxb-runtime` on the runtime classpath |
| Generated classes use `javax.xml.bind` while Spring uses Jakarta | XJC, Spring/Java, and JAXB API/runtime versions |
| `MarshalException`: unable to marshal root class | `@XmlRootElement` or `ObjectFactory`/`JAXBElement` |
| XML root name matches, but endpoint does not match | Payload namespace URI and `@PayloadRoot` |
| Unmarshal returns `JAXBElement<?>` | Class generation style and global element declarations; unwrap properly |
| XML element order differs from XSD | `@XmlType(propOrder)`, list mapping, and generated model version |
| Code reads the object, but validation fails | Configured schema, `minOccurs`, `choice`, QName, and facets |
| SOAP client receives a Fault despite successful marshalling | SOAP binding, server validation, auth/WS-Security, and business errors |
| SAAJ implementation not found | `jakarta.xml.soap-api` and compatible runtime provider |
| Local tests pass, but production fails | Runtime dependencies, classloader, configuration, and real data |

Separate **message creation errors**, **mapping errors**, **XSD errors**, **SOAP protocol errors**, **security errors**, and **business errors** to avoid fixing the wrong layer. Logs should record correlation/request IDs and necessary structural details without exposing sensitive data.

## 14. Self-Check Exercises

**Q1.** Does `Jaxb2Marshaller` send SOAP requests itself?

**Answer:** No. It marshals/unmarshals Java–XML through Spring OXM/JAXB. `WebServiceTemplate` and the SOAP message/transport components are responsible for sending and receiving SOAP messages.

**Q2.** Why can a request that succeeds JAXB unmarshalling still be rejected by `PayloadValidatingInterceptor`?

**Answer:** JAXB unmarshalling does not perform full XSD validation by default. XML may have wrong element order, missing required fields, invalid facets, or incorrect namespaces while still instantiating an object in certain configurations.

**Q3.** Are two payloads differing only in prefix (`ns1` vs. `ns2`) but using the same namespace URI, local name, and structure equivalent in QName?

**Answer:** Yes. Prefixes are just aliases; the expanded name depends on the URI and local name. Other XML/XSD constraints must still be satisfied.

**Q4.** Why do JAXB-generated classes sometimes lack `@XmlRootElement`?

**Answer:** Because of how the XSD separates global elements and complex types, or reuses the same type across multiple elements. `ObjectFactory` and `JAXBElement<T>` hold the QName metadata needed to marshal the root element accurately.

**Q5.** Should a single mutable `jakarta.xml.bind.Marshaller` be shared across hundreds of threads?

**Answer:** Low-level instances should not be shared across threads without proper thread-safety mechanisms. Reusing the context and using a Spring-managed `Jaxb2Marshaller` bean is the standard approach.

**Q6.** What is the risk of changing `total` in the XSD from `xs:decimal` to `xs:string` while keeping the old Java model?

**Answer:** The JAXB mapping and the wire contract can drift apart. You must evaluate compatibility, regenerate classes when needed, and test with real data and active clients.

**Q7.** Can schema validation be skipped for a SOAP request with a valid WS-Security signature?

**Answer:** No. Signatures protect integrity and authenticity per policy; schema validation verifies XML structure. Each check serves a distinct purpose.

**Q8.** If a marshaller already works in unit tests, why do we still need to test with `WebServiceTemplate`?

**Answer:** Unit tests only verify Java–XML conversion. Actual client testing is needed to verify the SOAP Envelope, SOAP version, Body payload, headers, SOAPAction, transport, and contract responses/Faults.

## Key Takeaways

- **Marshalling:** Java object → XML; **unmarshalling:** XML → Java object. Both must rely on the same XSD/WSDL contract.
- **Spring OXM** standardizes the object/XML mapping API; **`Jaxb2Marshaller`** connects Spring's interfaces to the JAXB runtime. It processes the XML payload and does not replace SOAP transport or WS-Security.
- **QNames, namespaces, element order, optional/nil elements, and `JAXBElement`** are mapping details that directly impact interoperability.
- **Successful mapping does not mean XSD-valid or business-valid.** Configure validation and test SOAP Faults/WS-Security independently of JAXB.
- **Reusing beans/contexts, verifying runtime providers, and hardening XML parsers** keep the system stable and secure.
- **Contract-first means testing end-to-end from XSD/WSDL to JAXB, endpoints, SOAP clients, and actual messages**, especially during version changes or multi-platform integration.
