# Marshaller, Unmarshaller, and Decoupling Mapping from Clients and Endpoints

## 1. Why Do We Need a Separate OXM Layer?

When developing a **contract-first** SOAP service with **Spring Web Services (Spring-WS)**, the XSD/WSDL contract defines the XML that systems are allowed to send and receive. Inside a Java application, however, business data lives as objects. To bridge these two worlds, the application needs a mapping mechanism between **Java objects** and **XML payloads**.

The two core operations are:

- **Marshalling**: converting a Java object into XML.
- **Unmarshalling**: reading XML and creating a Java object.

For example, a client needs to send a shipment lookup request. The client knows which endpoint to call and what result it expects; it should not have to manually write code to create a `JAXBContext`, open an `XMLStreamWriter`, traverse XML elements, or decide namespaces. Likewise, a Spring-WS endpoint should focus on request handling, authorization, and business logic rather than containing manual XML parsing logic.

Spring Framework provides the **OXM (Object/XML Mapping)** abstraction layer through two interfaces: `Marshaller` and `Unmarshaller`. A widely used implementation is `Jaxb2Marshaller`, which integrates JAXB with Spring. As a result, clients and endpoints can depend on **Java contracts and business flows**, while XML conversion configuration stays in one place and can be tested independently.

This lesson belongs to the **Marshalling and OXM** chapter of the **SPRING_WEB_SERVICES** module, directly connecting to XSD/WSDL design, JAXB, SOAP endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise system integration.

### Objectives

After completing this lesson, you will be able to:

1. Distinguish Spring OXM `Marshaller`/`Unmarshaller` from the JAXB API and Spring-WS's SOAP send/receive mechanisms.
2. Configure a reusable `Jaxb2Marshaller` for XML payloads based on an XSD.
3. Use `WebServiceTemplate` to decouple SOAP transport from Java/XML conversion.
4. Build an `@Endpoint` and a domain mapper layer without leaking XML serialization into business logic.
5. Handle `JAXBElement`, QNames, namespaces, optional/null values, schema validation, and SOAP Faults.
6. Test OXM round-trips, SOAP messages, and interoperability with external clients.

## 2. Separating Responsibilities in a SOAP Service

A SOAP request typically flows through these layers:

```mermaid
flowchart LR
    A[Service caller] --> B[SOAP Client]
    B --> C[Spring OXM]
    C --> D[JAXB XML Payload]
    D --> E[SOAP Envelope / HTTP]
    E --> F[Spring-WS Endpoint Adapter]
    F --> G[Endpoint]
    G --> H[Domain Service]
    H --> I[Repository / Other Integrations]
```

This diagram is a responsibility model and does not depict every internal framework call. At runtime, OXM may be invoked on the client side before writing the payload into the SOAP Body and on the server side when passing the payload to the method handler.

| Component | What It Is Responsible For | What Should Not Be Assigned to It |
| --- | --- | --- |
| **XSD** | Defining types, namespaces, ordering, occurrences, and required fields. | HTTP communication and database operations. |
| **WSDL** | Describing operations, messages, bindings, SOAPAction, and Faults. | Replacing business logic. |
| **JAXB model** | Representing data per the XML contract using classes/annotations. | Containing business rules, retries, and authentication. |
| **Spring OXM** | Converting Java objects ↔ XML `Source`/`Result`. | Opening HTTP connections, creating SOAP headers, or managing transactions. |
| **WebServiceTemplate** | Coordinating client-side SOAP request/response, combining marshaller, transport, callbacks, and Fault handling. | Deciding business rules or domain mapping. |
| **Endpoint** | Receiving framework-decoded requests, invoking services, and returning responses. | Creating a `JAXBContext` per call or concatenating XML strings manually. |
| **Domain mapper** | Translating between JAXB contract objects and domain objects. | Generating SOAP Envelopes or depending on endpoint URLs. |
| **Interceptor/security** | Validation, appropriate logging, WS-Security, and cross-cutting concerns when configured. | Replacing business-level authorization. |

Important boundary: **SOAP Envelope, Header, and Fault are not identical to the XML payload marshalled by JAXB**. `Jaxb2Marshaller` typically converts the business content, while Spring-WS manages the SOAP structure and related callbacks/interceptors.

## 3. How Does Spring OXM Differ from Using JAXB Directly?

In Spring Framework, the two primary interfaces are:

```java
import javax.xml.transform.Result;
import javax.xml.transform.Source;

import org.springframework.oxm.Marshaller;
import org.springframework.oxm.Unmarshaller;
```

The key methods of the Spring OXM interfaces look like:

```java
void marshal(Object graph, Result result) throws XmlMappingException;

Object unmarshal(Source source) throws XmlMappingException;
```

`Marshaller` and `Unmarshaller` also provide a mechanism to check whether a type is supported, such as `supports(Class<?>)`. `Source` and `Result` belong to the JAXP API (`javax.xml.transform`), which continues to be used in modern Jakarta applications. Do not assume that every package starting with `javax` must be renamed to `jakarta`.

**Key distinctions:**

| Concept | Package/API | Role |
| --- | --- | --- |
| Spring OXM `Marshaller` | `org.springframework.oxm.Marshaller` | Framework interface for Java object → XML `Result`. |
| Spring OXM `Unmarshaller` | `org.springframework.oxm.Unmarshaller` | Framework interface for XML `Source` → Java object. |
| Jakarta JAXB `Marshaller` | `jakarta.xml.bind.Marshaller` | Underlying JAXB API for marshalling. |
| Jakarta JAXB `Unmarshaller` | `jakarta.xml.bind.Unmarshaller` | Underlying JAXB API for unmarshalling. |
| `Jaxb2Marshaller` | `org.springframework.oxm.jaxb.Jaxb2Marshaller` | Spring OXM adapter using JAXB for bidirectional conversion. |

The name `Jaxb2Marshaller` is the historical name of the Spring class; when used with a compatible Spring/Jakarta stack, it works with JAXB under the `jakarta.xml.bind` namespace. **Do not mix** a JAXB generator producing `javax.xml.bind.annotation` annotations with a Jakarta-era runtime and Spring Framework without a verified compatibility solution.

### 3.1. Why Separate the Interface from the Implementation?

At the design level, calling code only needs to know **there is a service that converts objects to XML**. Configuration can choose standard JAXB, add schema validation, configure adapters, or support another class set without scattering JAXB initialization calls across clients.

However, one should not promise that swapping from JAXB to any arbitrary library will have zero impact. Object models, annotations, `JAXBElement`, and XSD contracts still carry specific requirements. The real value of OXM is **centralizing configuration, creating clean test seams, and decoupling clients/endpoints from serialization mechanics**, rather than erasing every difference between XML technologies.

## 4. End-to-End Example: Looking Up Shipment Status

Suppose an enterprise exposes a SOAP operation `GetShipmentStatus`. Contract:

- Namespace: `urn:example:shipment:v1`.
- Request: required `shipmentId`.
- Response: required `shipmentId`, required `status`, and optional `updatedAt`.
- The service uses SOAP 1.1 document/literal; the WSDL publishes the operation, SOAPAction, and endpoint.
- The XSD is the authoritative source for generating JAXB classes.

### 4.1. Input XSD

Place the sample schema at `src/main/resources/xsd/shipment-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:shipment:v1"
    targetNamespace="urn:example:shipment:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="ShipmentIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetShipmentStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId"
                    type="tns:ShipmentIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetShipmentStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="shipmentId"
                    type="tns:ShipmentIdType"/>
        <xs:element name="status"
                    type="xs:string"/>
        <xs:element name="updatedAt"
                    type="xs:dateTime"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

The schema governs element names, namespaces, and order; Spring OXM uses the generated JAXB classes to represent that structure. XJC output depends on the XSD structure and generator version. With global elements using anonymous complex types as in this example, you typically get a corresponding JAXB class with a root element annotation; with global elements referencing named types or custom bindings, you may receive a `JAXBElement<T>` via `ObjectFactory`.

### 4.2. Illustrative SOAP Request and Response

Request:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <sh:GetShipmentStatusRequest>
      <sh:shipmentId>SHP-2026-0042</sh:shipmentId>
    </sh:GetShipmentStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:sh="urn:example:shipment:v1">
  <soapenv:Body>
    <sh:GetShipmentStatusResponse>
      <sh:shipmentId>SHP-2026-0042</sh:shipmentId>
      <sh:status>IN_TRANSIT</sh:status>
      <sh:updatedAt>2026-11-27T02:00:00Z</sh:updatedAt>
    </sh:GetShipmentStatusResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

It is the **root element inside the SOAP Body** that is typically marshalled/unmarshalled. OXM does not create or control `soapenv:Envelope` and `soapenv:Header` itself. The WSDL must align the payload QName and SOAP binding; the `sh` prefix can change without altering the XML meaning as long as the namespace URI remains the same.

## 5. Configuring `Jaxb2Marshaller` Once in Spring

This example assumes the project uses Spring Framework 6/Spring-WS 4 or a compatible Jakarta combination, Java 17+, and XJC has generated the model into package `com.example.shipment.contract` from the XSD in section 4.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class ShipmentOxmConfiguration {

    @Bean
    public Jaxb2Marshaller shipmentJaxbMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.shipment.contract");
        return marshaller;
    }
}
```

Key takeaways:

- `setContextPath` points to the JAXB package containing the metadata needed to build `JAXBContext`, such as `ObjectFactory` or related descriptors.
- You can configure via `setClassesToBeBound(...)` or `setPackagesToScan(...)` where appropriate. There is no need to combine all approaches simultaneously.
- When declared as a Spring bean, the framework's initialization lifecycle prepares the configuration; there is no need to re-create `Jaxb2Marshaller` per request.
- A single Spring OXM bean can serve **both marshalling and unmarshalling**, because `Jaxb2Marshaller` implements both interfaces.
- Use the JAXB API/runtime and codegen matching your Spring/Java baseline; for Jakarta applications, generated classes must use `jakarta.xml.bind.annotation.*`.

### 5.1. Conceptual Dependencies

A valid dependency stack needs:

| Group | Example Artifact or Component |
| --- | --- |
| Spring OXM/Spring-WS | Compatible Spring Framework OXM and Spring Web Services. |
| JAXB API | `jakarta.xml.bind:jakarta.xml.bind-api` for Jakarta projects. |
| JAXB runtime | `org.glassfish.jaxb:jaxb-runtime` or a compatible runtime. |
| Build-time XJC | Codegen tool generating classes from XSD wired into Maven/Gradle builds. |
| Spring-WS test | Mock client/server and XML payload test support if used. |

Exact versions should be governed by your project's dependency management/BOM. Do not upgrade XJC or the JAXB runtime in isolation if doing so puts generated annotations, JAXB context, and Spring-WS out of sync.

### 5.2. When Supporting Multiple Contracts

An application may consume two different namespaces, such as `urn:example:shipment:v1` and `urn:partner:billing:v2`. You can define two separate OXM beans with `@Qualifier` or other identifiers so you do not accidentally serialize a model with a context that does not support it.

Avoid dumping generated classes from multiple partners into the same package if they have colliding names or differing XML policies. The transport/client layer can select the right marshaller per service, while the business layer remains unaware of those details.

## 6. Using the OXM Interfaces Directly When Working with XML

For tasks decoupled from SOAP transport, you can use pure Spring OXM:

```java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;

import org.springframework.oxm.Marshaller;
import org.springframework.oxm.Unmarshaller;

public final class XmlContractCodec {
    private final Marshaller marshaller;
    private final Unmarshaller unmarshaller;

    public XmlContractCodec(Marshaller marshaller,
                            Unmarshaller unmarshaller) {
        this.marshaller = marshaller;
        this.unmarshaller = unmarshaller;
    }

    public String encode(Object contractObject) {
        StringWriter writer = new StringWriter();
        marshaller.marshal(contractObject, new StreamResult(writer));
        return writer.toString();
    }

    public Object decode(String xml) {
        return unmarshaller.unmarshal(
                new StreamSource(new StringReader(xml)));
    }
}
```

This is a sample class to clarify **separating the mapping mechanism**. In production software, you must bound input size, accept XML only from trusted sources, harden the parser, and handle `XmlMappingException`. Do not adopt an unbounded XML reading pattern on untrusted data.

The benefit of an adapter like `XmlContractCodec` is that other components only deal with "encode/decode per contract." Still, in a standard SOAP client, let `WebServiceTemplate` invoke `Marshaller` and `Unmarshaller` directly; you do not have to invent an extra codec class unless a specific business or testing need calls for it.

### 6.1. What Are `Source` and `Result`?

- `StreamSource` and `StreamResult` handle character/byte streams via JAXP.
- `DOMSource` and `DOMResult` operate on an in-memory XML tree.
- Other JAXP variants suit specialized cases.

Choosing the source/result affects memory consumption, streaming capability, and how data is parsed. SOAP payloads can be small yet arrive at high request rates; using DOM for every large message increases allocation pressure. Only change XML representations after benchmarking and verifying security limits.

### 6.2. Handling the Object Returned by `unmarshal`

`Unmarshaller.unmarshal(Source)` returns `Object`. With JAXB, that object may be:

- A generated class carrying `@XmlRootElement`.
- A `JAXBElement<T>` wrapping the value if the schema/root type requires a wrapper.
- Another model type depending on bindings or configuration.

Avoid blind casting:

```java
GetShipmentStatusResponse response =
        (GetShipmentStatusResponse) unmarshaller.unmarshal(source);
```

if the JAXB root shape is not guaranteed. A controlled way to unwrap it:

```java
Object value = unmarshaller.unmarshal(source);
if (value instanceof jakarta.xml.bind.JAXBElement<?> element) {
    value = element.getValue();
}
if (!(value instanceof GetShipmentStatusResponse response)) {
    throw new IllegalArgumentException(
            "Unexpected XML contract root type");
}
```

This example uses Java 17 pattern matching; concrete error handling should sit at the boundary and avoid leaking sensitive request data.

## 7. Configuring `WebServiceTemplate`: Clients Do Not Marshal XML Manually

`WebServiceTemplate` coordinates SOAP transport, the message factory, request callbacks, fault/error handling, and bidirectional OXM.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.Marshaller;
import org.springframework.oxm.Unmarshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class ShipmentClientConfiguration {

    @Bean
    public WebServiceTemplate shipmentWebServiceTemplate(
            Marshaller shipmentJaxbMarshaller,
            Unmarshaller shipmentJaxbUnmarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setDefaultUri(
                "https://partner.example.invalid/soap/shipments");
        template.setMarshaller(shipmentJaxbMarshaller);
        template.setUnmarshaller(shipmentJaxbUnmarshaller);
        return template;
    }
}
```

With a single `Jaxb2Marshaller` bean implementing both interfaces, one object can typically satisfy both parameters. However, if multiple `Marshaller`/`Unmarshaller` beans exist in the Spring context, use `@Qualifier("shipmentJaxbMarshaller")` or explicit bean names to avoid ambiguity.

The `example.invalid` address is purely illustrative. In practice, the endpoint URI, timeouts, connection management, TLS/mTLS, proxies, and secrets belong in environment-specific configuration. `SOAPAction` must match the WSDL if the binding requires it.

### 7.1. The Client Deals Only with Contract and Business Logic

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class ShipmentSoapClient {
    private final WebServiceTemplate template;
    private final ShipmentContractMapper mapper;

    public ShipmentSoapClient(WebServiceTemplate template,
                              ShipmentContractMapper mapper) {
        this.template = template;
        this.mapper = mapper;
    }

    public ShipmentStatus findStatus(String shipmentId) {
        GetShipmentStatusRequest request = mapper.toRequest(shipmentId);

        Object payload = template.marshalSendAndReceive(
                request,
                new SoapActionCallback(
                        "urn:example:shipment:v1/GetShipmentStatus"));

        GetShipmentStatusResponse response =
                mapper.requireResponse(payload);
        return mapper.toDomain(response);
    }
}
```

`GetShipmentStatusRequest`/`Response` are JAXB classes generated from the XSD; `ShipmentContractMapper` and `ShipmentStatus` are defined in section 9. Depending on the shape of the generated model, `mapper.toRequest` may need to return `JAXBElement<GetShipmentStatusRequest>` instead of the class directly. In that case, change the adapter's return type while keeping how `WebServiceTemplate` accepts the payload unchanged.

There is no `JAXBContext.newInstance` or XML parser inside the client; the client simply:

1. Converts business parameters into a contract request.
2. Sends and receives via the OXM-configured `WebServiceTemplate`.
3. Validates the response and maps it to a domain value.

This lets you evolve JAXB/schema/transport configuration without scattering serialization code across business methods.

### 7.2. Where Are SOAP Headers and Security Configured?

`marshalSendAndReceive` primarily marshals the **payload**. SOAP headers, `SOAPAction`, trace metadata, or WS-Security live in other mechanisms such as `WebServiceMessageCallback`, `ClientInterceptor`, transport configuration, and security interceptors.

For example, `SoapActionCallback` sets `SOAPAction` in the snippet above; it does not replace WS-Security configuration. If a partner requires XML Signature, timestamps, or tokens, you must configure a compatible security interceptor/stack (such as WSS4J) and test actual signed SOAP messages.

Do not place passwords, private keys, or trust store settings inside JAXB request DTOs unless the contract explicitly defines them as business fields.

## 8. Spring-WS Endpoints: Keeping Business Methods Concise

An endpoint can receive and return JAXB-mapped objects:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class ShipmentStatusEndpoint {
    private static final String NAMESPACE =
            "urn:example:shipment:v1";

    private final ShipmentQueryService queryService;
    private final ShipmentContractMapper mapper;

    public ShipmentStatusEndpoint(ShipmentQueryService queryService,
                                  ShipmentContractMapper mapper) {
        this.queryService = queryService;
        this.mapper = mapper;
    }

    @PayloadRoot(
        namespace = NAMESPACE,
        localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public GetShipmentStatusResponse getStatus(
            @RequestPayload GetShipmentStatusRequest request) {

        ShipmentStatus status =
                queryService.findStatus(request.getShipmentId());

        return mapper.toResponse(status);
    }
}
```

In a Spring-WS configuration supporting JAXB-annotated models, the endpoint adapter can convert the SOAP Body into the appropriate Java parameter. If the project uses a different JAXB style or wants explicit OXM control, configure a method argument/return value processor supporting marshalling, such as `MarshallingPayloadMethodProcessor`, according to your Spring-WS version. **Do not assume that merely declaring a `Jaxb2Marshaller` bean causes every endpoint adapter to use it automatically.**

What the endpoint above deliberately avoids:

- Does not manually parse SOAP Envelopes, headers, or XML strings.
- Does not call `JAXBContext.newInstance` per request.
- Does not open HTTP connections back to the client.
- Does not expose database entities directly in the SOAP response.
- Does not embed WS-Security logic inside the mapper.

When a service requires a SOAP Fault with a `detail` element per the WSDL, the endpoint/resolver must map the error to a contract-compliant Fault; that is an error-handling boundary, not the responsibility of a standard marshaller.

### 8.1. Using `Source` Instead of JAXB Objects

Spring-WS also supports endpoints that accept/return an XML `Source` when applications manipulate XML directly:

```java
@PayloadRoot(
    namespace = "urn:example:shipment:v1",
    localPart = "GetShipmentStatusRequest")
@ResponsePayload
public Source getStatus(@RequestPayload Source requestXml) {
    return xmlEndpointAdapter.handle(requestXml);
}
```

`xmlEndpointAdapter` is an illustrative application component responsible for translating `Source` → Java contract/domain → response `Source` via OXM. This pattern helps when custom mapping control or raw XML processing is required, though it usually increases code volume. For contract-first services with a clean JAXB model, endpoints taking and returning typed objects are generally simpler and easier to test.

## 9. Separating the Domain Model from the JAXB Contract Model

Even after OXM configuration is moved out of the client, JAXB classes remain **integration-boundary models** and should not replace the domain model.

Example domain model:

```java
public record ShipmentStatus(String shipmentId, String state) {
}
```

Mapper between contract and domain:

```java
import jakarta.xml.bind.JAXBElement;

public final class ShipmentContractMapper {

    public GetShipmentStatusRequest toRequest(String shipmentId) {
        GetShipmentStatusRequest request =
                new GetShipmentStatusRequest();
        request.setShipmentId(shipmentId);
        return request;
    }

    public ShipmentStatus toDomain(
            GetShipmentStatusResponse response) {
        return new ShipmentStatus(
                response.getShipmentId(),
                response.getStatus());
    }

    public GetShipmentStatusResponse toResponse(
            ShipmentStatus status) {
        GetShipmentStatusResponse response =
                new GetShipmentStatusResponse();
        response.setShipmentId(status.shipmentId());
        response.setStatus(status.state());
        return response;
    }

    public GetShipmentStatusResponse requireResponse(Object value) {
        if (value instanceof JAXBElement<?> element) {
            value = element.getValue();
        }
        if (!(value instanceof GetShipmentStatusResponse response)) {
            throw new IllegalStateException(
                    "Unexpected response contract type");
        }
        return response;
    }
}
```

This example assumes XJC generates classes with a no-arg constructor, setters, and a direct root element as in the sample schema. If the generator produces a different structure, the mapper is the place to construct a `JAXBElement` via `ObjectFactory` or map differing property names. Client and domain code can keep their interfaces unchanged.

### 9.1. Why Not Return JAXB Classes Directly from the Domain Service?

If the domain service directly returns `GetShipmentStatusResponse`, XSD changes can ripple across many business layers. By contrast, with an independent `ShipmentStatus`:

- Renaming `status` to `stateCode` in the domain;
- Adding an optional XML attribute;
- Switching JAXB toolchains;
- Changing the WSDL namespace in a new version;

mostly impacts the **boundary adapter/mapper**, without forcing the entire service layer to depend on JAXB annotations.

In a very small project, domain types and JAXB DTOs may look similar. Keeping their responsibilities distinct still prevents tight coupling from becoming painful as the system grows.

## 10. `@XmlRootElement`, `JAXBElement`, and QName

### 10.1. Case with `@XmlRootElement`

A generated class annotated to represent a root element:

```java
@XmlRootElement(
    name = "GetShipmentStatusRequest",
    namespace = "urn:example:shipment:v1")
public class GetShipmentStatusRequest {
    // Generated JAXB fields, getters, setters...
}
```

can usually be passed directly to `Marshaller.marshal(...)` or `WebServiceTemplate.marshalSendAndReceive(...)`.

### 10.2. Case Without `@XmlRootElement`

If `GetShipmentStatusRequest` is only a named complex type, XJC may generate a factory method returning a `JAXBElement` with the canonical QName:

```java
ObjectFactory factory = new ObjectFactory();
GetShipmentStatusRequest value = new GetShipmentStatusRequest();
value.setShipmentId("SHP-2026-0042");

JAXBElement<GetShipmentStatusRequest> root =
        factory.createGetShipmentStatusRequest(value);

// Marshal 'root', not just 'value'.
```

`ObjectFactory` methods depend on the actual schema and may differ from this example. Do not assemble a QName with the wrong namespace or derive the element name solely from the Java class name.

### 10.3. Data Types Prone to Subtle Differences

| XSD Rule | Java/XML Risk | How to Verify |
| --- | --- | --- |
| `minOccurs="0"` | May omit the element, which is not synonymous with nil. | Marshal the object and inspect the XML. |
| `nillable="true"` | `xsi:nil="true"` differs from an absent element. | Test absent/nil/present on both client and server. |
| `xs:sequence` | XML must preserve order; Java field order does not dictate the contract. | Run schema validation after marshalling. |
| `xs:dateTime` | May lack a timezone; Java type mapping depends on XJC. | Standardize UTC/offset rules and test. |
| `xs:decimal` | Usually maps to `BigDecimal`; differs from `double`. | Test scale and boundary values. |
| `xs:enumeration` | Generated Java enums are fixed and may reject new values. | Define versioning and unknown-value policy. |
| `xs:choice` | Only one branch is allowed; codegen may emit special properties. | Test round-trips across branches. |
| `xs:any` | May hold DOM nodes or extension objects. | Test with real clients and schema policies. |

**The marshaller does not automatically solve all compatibility issues.** It performs mapping based on schema, annotations, bindings, and runtime behavior. Business rules and contract evolution must be designed and verified separately.

## 11. Schema Validation: Which Layer Should Own It?

Successful marshalling **does not guarantee the data is valid against the business contract**. Some XSD constraints will not be checked unless validation is explicitly enabled. For instance, a `shipmentId` exceeding `maxLength` can be set on a JAXB object without raising an error on the setter call.

Validation can be enforced at multiple points:

1. **In the mapper/domain**: verify business inputs such as non-empty IDs, permissions, and valid states.
2. **In JAXB/OXM**: configuring `Jaxb2Marshaller` with an XSD schema and appropriate validation event handling validates XML during marshal/unmarshal.
3. **In a Spring-WS interceptor**: use a payload validating interceptor on the client/server if policy requires it.
4. **In contract tests**: validate actual request/response XML against the published XSD version.
5. **Across partners**: read/write XML with different stacks to confirm interoperability.

Example schema configuration for OXM:

```java
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Bean
public Jaxb2Marshaller shipmentJaxbMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.shipment.contract");
    marshaller.setSchema(
        new ClassPathResource("xsd/shipment-v1.xsd"));
    return marshaller;
}
```

If used, this **replaces** the simpler bean in section 5 rather than defining a duplicate bean name. Ensure the XSD and all imported schemas are on the classpath or resolved safely. Validation consumes CPU and can change how invalid payloads are handled, so align it with the endpoint/client contract.

### 11.1. Validation Does Not Replace Authorization

A SOAP request with XSD-valid XML may still attempt to look up a shipment belonging to another account. Authorization rules belong in the security/business layer. Even a document carrying a valid WS-Security signature is not automatically authorized to view every `shipmentId`.

### 11.2. Do Not Log Sensitive XML by Default

Logging full SOAP payloads can expose customer data, tokens, or sensitive business details. Log correlation IDs, operations, result codes, and explicitly permitted fields; mask or strip sensitive content. Enabling raw XML debug logging in production must be time-bounded with a clear retention policy.

## 12. SOAP Faults Are Not Ordinary Unmarshalling Results

`Unmarshaller` is responsible for reading XML according to the configured types. For a SOAP Fault, `WebServiceTemplate` typically detects the Fault structure and invokes a fault resolver; it does not simply return a `GetShipmentStatusResponse` with an `ERROR` status in all situations.

Client-side example:

```java
try {
    ShipmentStatus result = shipmentSoapClient.findStatus(
            "SHP-2026-0042");
    useStatus(result);
} catch (SoapFaultClientException ex) {
    // Read SOAP fault code/reason/detail per the contract.
    handleSoapFault(ex);
} catch (WebServiceIOException ex) {
    // Timeout/connection/TLS: SOAP response may never have arrived.
    handleTransportFailure(ex);
}
```

`useStatus`, `handleSoapFault`, and `handleTransportFailure` are illustrative application methods; `SoapFaultClientException` and `WebServiceIOException` belong to the Spring-WS client API in the corresponding versions. Your runtime may use different resolvers/transport exceptions depending on configuration, so test the actual exceptions produced by your stack.

Distinguish clearly between:

- **Business response**: the request was processed and may return an accepted or rejected outcome modeled in the XSD.
- **SOAP Fault**: a SOAP-level error message; a typed `detail` element may carry information matching the WSDL `fault`.
- **No SOAP response**: timeout, TLS handshake failure, connection reset; never assume the operation failed at the business level.

For side-effecting operations like `CreateShipment`, retrying after a timeout must rely on a request ID/idempotency key and a status lookup flow; OXM itself provides no exactly-once guarantee.

## 13. Interceptors, WS-Security, and XML Security Live Outside the Mapping Layer

Security spans multiple distinct concerns:

| Concern | Primary Layer |
| --- | --- |
| Safe XML parsing, preventing external entities/entity expansion | XML parser/JAXB configuration and payload limits. |
| SOAP message validation | OXM schema validation or Spring-WS interceptors. |
| TLS/mTLS, server/client certificates | Transport/TLS configuration, trust/key management. |
| XML Signature, Encryption, Timestamp, tokens | WS-Security interceptor/stack such as WSS4J when configured. |
| Authorization on a shipment operation | Authentication/authorization and domain service. |
| Safe auditing/logging | Middleware/interceptors and data governance policy. |

`Jaxb2Marshaller` does not replace `Wss4jSecurityInterceptor`, does not sign SOAP Headers, and does not manage certificate trust. Conversely, a WS-Security interceptor does not govern how JAXB maps `xs:decimal`, `xs:dateTime`, or `JAXBElement`.

When using XML Signature, avoid arbitrarily re-parsing and re-serializing signed messages at unintended points, because canonicalization and signed element references can be broken. For untrusted XML, keep DTD/external entity resolution disabled unless required; configure safe parsers/schema loaders and enforce appropriate payload size and XML depth limits.

## 14. Performance and Lifecycle of OXM

Creating a `JAXBContext` or generating classes per SOAP request is unnecessary overhead. In Spring, configure `Jaxb2Marshaller` as a shared bean, initialize it once, and let the framework manage its lifecycle.

Key metrics to observe:

- **Requests per second** and p95/p99 latency before/after enabling schema validation.
- **CPU** spent on marshalling/unmarshalling, DOM construction, or XML parsing.
- **Memory/GC** behavior with large payloads, large element lists, and deep object graphs.
- **XML signing/encryption** overhead if WS-Security is enabled.
- **HTTP connections** and backend latency, as downstream service time often outweighs OXM overhead.

Low-level JAXB `Marshaller` and `Unmarshaller` objects are not safe to share arbitrarily across multiple threads. Spring's `Jaxb2Marshaller` is designed as a reusable adapter bean; avoid manually caching a low-level JAXB instance and sharing it concurrently across requests without ensuring thread safety.

Do not conclude that "OXM is slower than manual XML parsing" without benchmarking identical payloads, validation/security rules, and system conditions.

## 15. Testing the OXM Layer Separately from Clients and Endpoints

A clear testing strategy has three layers:

### 15.1. JAXB/OXM Round-Trip Test

Goal: Java request → XML → Java request, verifying QNames, namespaces, and fields.

Skeleton code:

```java
GetShipmentStatusRequest original =
        new GetShipmentStatusRequest();
original.setShipmentId("SHP-2026-0042");

StringWriter writer = new StringWriter();
marshaller.marshal(original, new StreamResult(writer));

String xml = writer.toString();
Object decoded = unmarshaller.unmarshal(
        new StreamSource(new StringReader(xml)));

if (decoded instanceof JAXBElement<?> wrapper) {
    decoded = wrapper.getValue();
}
GetShipmentStatusRequest restored =
        (GetShipmentStatusRequest) decoded;

assertEquals("SHP-2026-0042", restored.getShipmentId());
```

Place this in a test class with `Marshaller`/`Unmarshaller` injected and appropriate assertion imports. Do not stop at asserting object round-trips; also add XSD validation and root QName checks. Both sides sharing the exact same faulty mapping can still round-trip cleanly while partner clients fail to read the XML.

### 15.2. Testing `WebServiceTemplate` Without Real Network Calls

Spring-WS provides `MockWebServiceServer` to mock a SOAP server for the template. Test structure:

```java
MockWebServiceServer server =
        MockWebServiceServer.createServer(webServiceTemplate);

server.expect(payload(new StringSource(expectedRequestXml)))
      .andRespond(withPayload(
          new StringSource(responsePayloadXml)));

ShipmentStatus result =
        shipmentSoapClient.findStatus("SHP-2026-0042");

assertEquals("IN_TRANSIT", result.state());
server.verify();
```

This is a test sketch assuming `expectedRequestXml` and `responsePayloadXml` hold **XML payloads** per the XSD, with static imports coming from Spring-WS test support. Ensure the exact `WebServiceTemplate` instance shared between the client and mock is wired, and also test `SOAPAction`, Faults, and headers if required by the contract.

### 15.3. Testing Endpoints with SOAP XML

`MockWebServiceClient` can send XML payloads into the Spring-WS application context and verify responses. Essential cases:

| Test Case | Goal |
| --- | --- |
| Request with valid QName and ID | Endpoint routes to the right method and unmarshals cleanly. |
| XSD-compliant response | JAXB produces the contracted element order and namespaces. |
| Request missing a required field | Validation handles it properly; blocked at the boundary before reaching business logic. |
| Wrong root namespace | Does not misroute to the wrong endpoint. |
| Optional `updatedAt` absent/present | Client and server share the same semantics. |
| `JAXBElement` root | Mapper/client handles the wrapper properly. |
| SOAP Fault with typed detail | Client receives and parses the fault per the WSDL instead of casting it as a normal response. |
| Timeout/HTTP/TLS failure | Client distinguishes transport errors from SOAP Faults. |
| WS-Security invalid signature/timestamp | Interceptor rejects per policy without leaking secrets. |
| Java and .NET clients reading the same XML | Verifies interoperability outside a single JVM. |

### 15.4. Testing Must Use Realistic Messages

At the enterprise level, maintain a suite of sample request/response XMLs—both valid and invalid—matching the signed-off WSDL/XSD. Across Java/JAXB, .NET, or other SOAP stacks, verify marshalling, unmarshalling, SOAP bindings, Faults, `SOAPAction`, and security policies. Successfully generating Java classes is only one piece of interoperability.

## 16. Common Pitfalls

| Symptom | Possible Cause | How to Diagnose/Fix |
| --- | --- | --- |
| `MarshalException`: unable to marshal root | Class lacks `@XmlRootElement` or context does not recognize root. | Check generated `ObjectFactory`; use `JAXBElement` with the exact QName. |
| `UnmarshalException`: unexpected element | Wrong namespace, QName, root element, or context package. | Compare root XML QName with the XSD and `setContextPath`. |
| Class exists, but XML element order is wrong | Annotations/order/codegen out of sync with schema. | Validate XML against XSD and check `@XmlType(propOrder)` in generated code. |
| `ClassNotFoundException` or missing JAXB API | Missing JAXB runtime/API, wrong dependency scope, mixing `javax`/`jakarta`. | Inspect the dependency tree, Java baseline, and annotation package. |
| Client sends `<value/>` instead of omitting the field | Optional/null/empty mapping differs from intended semantics. | Check XSD `minOccurs`, `nillable`, and actual marshalled XML. |
| SOAP Fault cast as response | Client fails to separate responses, Faults, and transport failures. | Check `FaultMessageResolver` and exception handling branches. |
| SOAP header missing after marshalling | Confusing JAXB payload with Envelope/Header. | Use appropriate callbacks/interceptors; do not put technical headers in business DTOs. |
| XML valid in JAXB, but partner rejects it | XSD validation disabled or WSDL/SOAP binding mismatch. | Validate payload, compare SOAP version/Action, run partner tests. |
| OXM bean exists, but endpoint does not bind typed request | Endpoint adapter lacks a matching processor or model lacks JAXB metadata. | Verify method argument/return value processors and generated classes. |
| Latency/GC spikes | Large payloads, DOM usage, schema validation, XML signatures, or repeated `JAXBContext` creation. | Profile, reuse configuration, tune payload sizes and resources. |
| XXE/entity expansion vulnerability | XML parser/loader permits uncontrolled external entities/DTDs. | Disable entity resolution, harden parsers, and enforce size limits. |

## 17. Recommended Implementation Workflow

```mermaid
flowchart TD
    A[Finalize contract-first XSD and WSDL] --> B[Generate JAXB classes in build]
    B --> C[Configure Jaxb2Marshaller bean]
    C --> D[Write JAXB ↔ domain mapper]
    D --> E[Configure WebServiceTemplate]
    D --> F[Write @Endpoint + domain service]
    E --> G[SOAP client tests]
    F --> H[SOAP endpoint tests]
    G --> I[XSD + Fault + interoperability tests]
    H --> I
    I --> J[Security and performance checks]
    J --> K[Release versioned contract and service]
```

In a real project:

1. **Define the XSD/WSDL** and agree on SOAP 1.1/1.2, namespaces, operations, Faults, and security policies.
2. **Hook XJC into the build** so the generated JAXB model is regenerated from the contract on every clean build.
3. **Create the OXM bean** with the proper context, adding schema validation if required by policy.
4. **Build the domain mapper** for business data/values; keep the domain decoupled from JAXB.
5. **Configure the SOAP client** using `WebServiceTemplate` with marshaller/unmarshaller, URI, `SOAPAction`, transport, and required interceptors.
6. **Build the endpoint** and verify the adapter reads/binds the typed payload properly.
7. **Test XML round-trips, schemas, SOAP Faults, network failures, and security** using real messages.
8. **Verify interoperability with partner clients** generated from the WSDL; specifically test QNames, optional/null fields, timestamps, enums, and signatures.
9. **Manage versions** of contracts, JAXB codegen, runtimes, and certificate configurations across the operational lifecycle.

## 18. Hands-On Exercises

### Exercise 1 — Standalone Spring OXM

Create a `Jaxb2Marshaller` from the sample XSD and run `XmlContractCodec`. Marshal `GetShipmentStatusRequest` to XML, inspect the QName and namespace, then unmarshal it back. Add a request missing `shipmentId` and enable schema validation to observe the error.

### Exercise 2 — Decoupling Transport from Mapping

Starting from the `ShipmentSoapClient` example, move all `GetShipmentStatusRequest` construction and `GetShipmentStatusResponse` extraction into `ShipmentContractMapper`. Confirm the client only calls the mapper and `WebServiceTemplate`. Write unit tests for the mapper and a separate test for the SOAP payload.

### Exercise 3 — `JAXBElement` and Root QName

Modify the XSD so the global element references a named complex type, then regenerate JAXB. Check whether the model has `@XmlRootElement` or requires `ObjectFactory`. Update only the adapter layer so the client marshals the right QName and compare the resulting XML.

### Exercise 4 — Faults Are Not Responses

Simulate both a SOAP Fault carrying `detail` and a timeout with no SOAP response. Implement two distinct handling paths: Faults extract the contract error code, while timeouts follow retry/idempotency rules. Explain why you cannot call `Unmarshaller.unmarshal` on the entire SOAP Envelope and cast it to `GetShipmentStatusResponse`.

### Exercise 5 — Cross-Platform and Security Testing

Generate a .NET client (or another SOAP stack) from the corresponding WSDL. Send a request using a different prefix with the same namespace, and verify optional `updatedAt`, Faults, and `SOAPAction`. If the integration requires WS-Security, test real messages signed with an appropriate certificate as well as invalid timestamp/signature cases.

## 19. Pre-Handoff Checklist

- [ ] XSD/WSDL is the authoritative contract, versioned with consistent namespace rules.
- [ ] JAXB generated classes target the exact Jakarta/`javax` baseline and are never hand-edited.
- [ ] `Jaxb2Marshaller` is configured centrally, not instantiated per request.
- [ ] OXM handles XML payloads while SOAP Envelope/Header/transport live in their proper layers.
- [ ] Clients use `WebServiceTemplate` with the configured marshaller/unmarshaller and contract-accurate `SOAPAction`.
- [ ] Endpoints use handlers/adapters supporting JAXB objects or an explicitly configured OXM adapter.
- [ ] The domain model has no direct dependency on generated JAXB models.
- [ ] `JAXBElement`, QNames, `@XmlRootElement`, `minOccurs`, and `nillable` are tested.
- [ ] Schema validation is never assumed active by default; an XML contract test suite exists.
- [ ] SOAP Faults, business rejections, and timeouts/connection failures are handled separately.
- [ ] XML parsers, WS-Security, TLS/mTLS, and certificates are configured and tested per policy.
- [ ] Marshalling/unmarshalling and real SOAP calls have been verified with at least one non-Java client when required by the contract.
- [ ] Errors and latency are monitored without logging sensitive data.

## 20. Summary

**Marshaller** converts Java objects into XML and **Unmarshaller** performs the reverse; Spring OXM provides both interfaces to decouple this responsibility from SOAP clients and endpoints. `Jaxb2Marshaller` bridges Spring OXM interfaces to XSD-generated JAXB classes, while `WebServiceTemplate` and Spring-WS endpoint adapters handle SOAP transport, payload extraction, and handler dispatch.

With a **contract-first** approach, a sustainable architecture maintains clear boundaries: **XSD/WSDL → JAXB contract model → OXM → client/endpoint → domain service**. Distinguishing payloads from Envelopes/Faults, isolating a domain mapper, aligning Jakarta/JAXB versions, and testing with realistic XML messages keep Spring Web Services integrations reliable—even when enterprise environments demand schema validation, interceptors, WS-Security, and certificates.
