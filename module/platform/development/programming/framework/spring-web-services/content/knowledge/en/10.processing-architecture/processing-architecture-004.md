# SaajSoapMessageFactory and the SAAJ-Based SOAP Model

## 1. Architectural Problem: From HTTP Bytes to a SOAP Message

An enterprise integration application receives a SOAP request from an ERP system. Data enters over HTTP as bytes: there are HTTP headers, XML containing a SOAP Envelope, possibly MIME attachments, and sometimes a WS-Security Header. Spring Web Services (Spring-WS) must turn that data into a **structured SOAP message** so interceptors can inspect it, endpoints can read the payload, JAXB can convert XML to Java, and finally a response or SOAP Fault can be produced.

The component performing **SOAP message creation and reading** in this architecture is a *message factory*. A familiar choice in Spring-WS is **`SaajSoapMessageFactory`**, built on **SAAJ — SOAP with Attachments API for Java**. SAAJ represents a SOAP message as a traversable and mutable object model—essentially an XML tree in memory.

For example, a `GetOrder` operation receives:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
  <soap:Header/>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

On the Spring-WS side, the Java endpoint normally only sees `GetOrderRequest`. Before that point, however, the message factory and protocol layers received the **entire SOAP Envelope**, including Header, Body, and associated attributes.

In the **SPRING_WEB_SERVICES** module, it is essential to understand SAAJ's exact place in **contract-first** SOAP development: XSD/WSDL describes the contract, JAXB maps payloads, endpoints/clients execute interactions, and `SaajSoapMessageFactory` supplies the message model so Spring-WS can handle SOAP, Faults, and interceptors. Understanding this mechanism is especially important when integrating WS-Security, certificates, XML security, attachments, and interoperability testing.

**After this lesson, learners can:**

1. Distinguish SAAJ, `SaajSoapMessageFactory`, `SaajSoapMessage`, and other Spring-WS components.
2. Describe the structure of `SOAPMessage`, `SOAPPart`, `SOAPEnvelope`, `SOAPHeader`, `SOAPBody`, `SOAPFault`, and attachments.
3. Trace a SOAP request through the server and a SOAP response through `WebServiceTemplate`.
4. Configure SOAP 1.1 or SOAP 1.2 with the appropriate message factory.
5. Recognize how SAAJ's tree model impacts memory, security, interoperability, and testing.

## 2. What Is SAAJ and At Which Layer Does Spring-WS Use It?

**SAAJ** is the Java API for constructing, reading, and modifying SOAP messages, including the SOAP Envelope, headers, body, SOAP Faults, and MIME attachment components. An application using raw SAAJ can create a `SOAPMessage` via `MessageFactory` and manually populate XML elements.

**Spring-WS** builds an abstraction layer on top of messages so endpoints and SOAP clients do not have to manipulate individual SAAJ nodes for common tasks.

| Component | Belongs To | Role |
|---|---|---|
| `jakarta.xml.soap.MessageFactory` | Jakarta SAAJ API | Creates or parses `SOAPMessage` according to the configured SOAP protocol. |
| `jakarta.xml.soap.SOAPMessage` | Jakarta SAAJ API | Models a SOAP message with a SOAP part, MIME headers, and attachments. |
| `SOAPPart`, `SOAPEnvelope`, `SOAPHeader`, `SOAPBody` | Jakarta SAAJ API | Objects forming the XML structure of the SOAP Envelope. |
| `org.springframework.ws.soap.saaj.SaajSoapMessageFactory` | Spring-WS | Spring-WS adapter to create/read messages backed by SAAJ. |
| `org.springframework.ws.soap.saaj.SaajSoapMessage` | Spring-WS | Wraps an SAAJ `SOAPMessage`, exposing Spring-WS's `SoapMessage` interface. |
| `SoapMessage` | Spring-WS | SOAP message abstraction so Spring-WS code does not depend strictly on an implementation. |
| `MessageDispatcherServlet` | Spring-WS | Entry point for SOAP over HTTP, connecting message/dispatch machinery into Spring. |
| `@Endpoint` and `@PayloadRoot` | Spring-WS | Identifies the Java method handling a payload element by QName. |
| `Jaxb2Marshaller` | Spring OXM | Converts **payload XML ↔ Java** via JAXB bindings, not a SOAP message factory implementation. |
| `WebServiceTemplate` | Spring-WS | Client API coordinating request creation, transport invocation, and SOAP response reading. |

In particular, **SAAJ's `MessageFactory` differs from Spring-WS's `SaajSoapMessageFactory`**. The Spring-WS class uses an SAAJ provider to manage messages in the pipeline, while Spring endpoint interfaces and configuration remain above it.

### 2.1. Distinguishing Jakarta and Javax APIs

In modern stacks such as **Spring Framework 6 / Spring-WS 4 with Jakarta**, the SAAJ API uses package `jakarta.xml.soap.*`. Older Spring-WS/JAXB projects may use `javax.xml.soap.*`. Never mix these two API families in the same message pipeline without a controlled compatibility layer.

SAAJ is **no longer built into modern JDKs** the way older Java projects used to rely on. Both the API and a compatible **SAAJ provider/implementation** are required in runtime dependencies; `spring-boot-starter-web-services` normally brings in the necessary pieces according to the Boot version's dependency management. When encountering "provider not found" errors, inspect the dependency tree and versions instead of merely adding Java imports.

The code snippets below illustrate the Jakarta stack; when using older Spring-WS, replace the entire compatible Spring/JAXB/SAAJ stack rather than doing a search-and-replace on a single import line.

## 3. Structure of a `SOAPMessage` in SAAJ

SAAJ separates the **SOAP XML part** from the **MIME part** of a message.

```mermaid
flowchart TB
    M["SOAPMessage"]
    M --> MH["MimeHeaders"]
    M --> SP["SOAPPart"]
    M --> AT["AttachmentPart (0..n)"]
    SP --> EN["SOAPEnvelope"]
    EN --> HD["SOAPHeader (optional)"]
    EN --> BD["SOAPBody"]
    BD --> PL["Payload: GetOrderRequest"]
    BD --> FT["SOAPFault (on error)"]
```

This is a conceptual model: a normal SOAP Body holds the business payload; on error, it holds a `SOAPFault` matching the SOAP version. Never treat a success payload and a Fault as two simultaneous business results returned for the same invocation.

### 3.1. `SOAPPart` and the XML Tree

`SOAPPart` represents the primary XML section of a `SOAPMessage`. It contains `SOAPEnvelope`, through which `SOAPHeader` and `SOAPBody` are accessed. Nodes in the SOAP part expose DOM/SAAJ interfaces for querying and modification.

Advantages of the tree model:

- Header/Body structure can be read at multiple points.
- Convenient for adding SOAP Headers, correlation metadata, or performing complex XML operations.
- Fits libraries that traverse or transform the XML tree, such as signature processing and certain WS-Security mechanisms.

In return, the parser creates objects and typically keeps the **SOAP XML part in memory**. With very large payloads or high request concurrency, heap pressure and garbage collection time can become significant.

### 3.2. What Does `SOAPHeader` Carry?

The SOAP Header is the place for message-level metadata: routing info, correlation, SOAP extensions, security tokens, WS-Security signatures/timestamps, or processing instructions across intermediaries.

Do not confuse them:

| Component | Location | Examples |
|---|---|---|
| **HTTP header** | HTTP transport layer | `Content-Type`, `SOAPAction` in SOAP 1.1 under certain bindings |
| **SOAP Header** | Inside `Envelope` | `wsse:Security`, `wsu:Timestamp`, correlation header |
| **SOAP Body** | Inside `Envelope` | `GetOrderRequest`, `GetOrderResponse`, or SOAP Fault |

HTTP `SOAPAction` is **not an XML element inside the SOAP Header**. Check the WSDL binding and SOAP version to know how the action is represented.

### 3.3. `SOAPBody` Carries the XSD-Defined Payload

In the contract-first approach, the QName of the first element in Body (for example `{urn:example:orders:v1}GetOrderRequest`) is usually what Spring-WS uses to dispatch to the right `@PayloadRoot`.

SAAJ manages the Envelope and Body, whereas verifying whether the payload has a present `orderId`, valid types, or right element order is the responsibility of **schema validation** and business logic. Being able to construct a `SOAPMessage` does not mean the payload is valid under WSDL/XSD.

### 3.4. MIME Headers and Attachments

`SOAPMessage` also has MIME headers and can hold `AttachmentPart` elements. This is useful when SOAP exchanges documents or binary files. However, **support for `AttachmentPart` does not automatically mean client/server have enabled MTOM/XOP**. How attachments are packaged, MIME-encoded, streamed, and bandwidth-optimized must match the contract and stack configuration.

## 4. Manually Creating a SOAP Request with Raw SAAJ

The following Java example illustrates the **tree model**. In a regular Spring-WS application using JAXB, you generally do not need to write these low-level steps manually.

```java
import jakarta.xml.soap.MessageFactory;
import jakarta.xml.soap.SOAPBody;
import jakarta.xml.soap.SOAPBodyElement;
import jakarta.xml.soap.SOAPConstants;
import jakarta.xml.soap.SOAPEnvelope;
import jakarta.xml.soap.SOAPMessage;
import javax.xml.namespace.QName;

public final class SaajMessageExample {
    private static final String NS = "urn:example:orders:v1";

    public static void main(String[] args) throws Exception {
        MessageFactory factory =
                MessageFactory.newInstance(SOAPConstants.SOAP_1_1_PROTOCOL);

        SOAPMessage message = factory.createMessage();
        SOAPEnvelope envelope = message.getSOAPPart().getEnvelope();
        SOAPBody body = envelope.getBody();

        QName requestName = new QName(NS, "GetOrderRequest", "ord");
        SOAPBodyElement request = body.addBodyElement(requestName);
        request.addChildElement(new QName(NS, "orderId", "ord"))
               .addTextNode("ORD-1001");

        // Synchronize changes before writing the message out.
        message.saveChanges();
        message.writeTo(System.out);
    }
}
```

Steps:

1. `MessageFactory` is the SAAJ factory, requested to create a SOAP 1.1 message.
2. `getSOAPPart().getEnvelope()` returns the SOAP Envelope model.
3. `getBody()` returns the SOAP Body for adding the payload.
4. `QName` identifies an element by namespace URI and local name; the `ord` prefix is a shorthand convenience.
5. `saveChanges()` finalizes pending updates in the message before `writeTo(...)` outputs the content.

This snippet **only constructs and serializes a SOAP message**; it does not send an HTTP request to a server. In practice, Spring-WS `WebServiceTemplate` and transport handle sending/receiving.

Output may use different prefixes or extra namespace declarations; do not write tests comparing raw XML strings strictly when prefixes differ yet QNames match. When dealing with XML signatures, let the XML Signature/WS-Security library perform canonicalization per policy instead of normalizing XML manually via string replacement.

### 4.1. Reading a `SOAPMessage` from an `InputStream`

SAAJ can build a message from received MIME/HTTP data:

```java
import jakarta.xml.soap.MessageFactory;
import jakarta.xml.soap.MimeHeaders;
import jakarta.xml.soap.SOAPConstants;
import jakarta.xml.soap.SOAPMessage;
import java.io.InputStream;

public SOAPMessage parseSoap11(InputStream input) throws Exception {
    MimeHeaders headers = new MimeHeaders();
    headers.addHeader("Content-Type", "text/xml; charset=utf-8");

    MessageFactory factory =
            MessageFactory.newInstance(SOAPConstants.SOAP_1_1_PROTOCOL);

    // Use only with a size-bounded InputStream and secure parser settings.
    return factory.createMessage(headers, input);
}
```

This example method belongs inside a valid Java class and must be called with an `InputStream` managed by the transport layer. `Content-Type` should come from the actual request, never hard-coding SOAP 1.1 when the server accepts SOAP 1.2. For untrusted data, apply size limits, DTD/external-entity restrictions, and appropriate provider settings before parsing.

Direct use of SAAJ should be limited to adapters or utilities that genuinely need to inspect/modify the Envelope. If an application only needs `orderId`, building/walking a `SOAPMessage` manually is usually far more complex than using `@Endpoint` and JAXB.

## 5. `SaajSoapMessageFactory` in the Spring-WS Pipeline

Spring-WS uses the message factory interface to create new messages or read messages from transport. With the SAAJ implementation:

- **`SaajSoapMessageFactory`** bridges Spring-WS message creation with SAAJ.
- **`SaajSoapMessage`** wraps `jakarta.xml.soap.SOAPMessage` and provides Spring-WS APIs like `SoapMessage`.
- **`SaajSoapMessage#getSaajMessage()`** grants access to the underlying SAAJ message when SAAJ operations are genuinely required.

Hence, the message factory is **not** responsible for executing business use cases, JAXB mapping, or verifying signatures on its own. It provides the representation used by other layers.

### 5.1. Server-Side Flow

```mermaid
sequenceDiagram
    participant C as SOAP Client
    participant H as HTTP / MessageDispatcherServlet
    participant M as SaajSoapMessageFactory
    participant I as Interceptors
    participant E as @Endpoint + JAXB
    participant B as Application Service
    C->>H: HTTP request + SOAP XML
    H->>M: Read message from transport
    M-->>H: SaajSoapMessage (SAAJ SOAPMessage)
    H->>I: Check security/schema/metadata
    I->>E: Select endpoint by payload QName
    E->>B: Execute use case
    B-->>E: Result or exception
    E-->>I: JAXB response / Fault mapping
    I-->>H: SOAP response
    H->>M: Write response message
    H-->>C: HTTP response + SOAP XML
```

The diagram shows the sequence at a conceptual level. Exact timing of message initialization, endpoint selection, interceptor execution, or Fault mapping depends on configuration and specific extensions. Interceptors do not merely "run once before the endpoint": there are hooks for handling requests, responses, and faults.

Distinct responsibilities:

| Step | Questions to Control |
|---|---|
| Transport | Are URL, HTTP method, Content-Type, TLS/mTLS, timeouts, and input size appropriate? |
| Message factory | Can it create/parse the SOAP Envelope with the right version and provider? |
| Interceptor | Is the request XSD-valid? Are security/timestamp/signature headers valid? |
| Endpoint mapping | Does the QName in Body match `@PayloadRoot`? |
| JAXB / adapter | Does the XML payload map to the XSD-generated classes? |
| Application service | Is the caller authorized? Is data business-valid? Is idempotency handled? |
| Fault handling | Are exceptions converted to contract-compliant SOAP Faults without leaking internal details? |

For example, an XML request with the wrong namespace can still be a syntactically valid `SOAPMessage`, yet **endpoint mapping finds no matching handler**. Therefore, never diagnose every SOAP failure as an "SAAJ error."

### 5.2. Client-Side Flow

```mermaid
sequenceDiagram
    participant A as Application Service
    participant C as SOAP Client Adapter
    participant T as WebServiceTemplate
    participant M as SaajSoapMessageFactory
    participant P as Partner SOAP Server
    A->>C: GetOrder command/query
    C->>T: marshalSendAndReceive(JAXB request)
    T->>M: Create SOAP message
    M-->>T: SaajSoapMessage
    T->>P: SOAP request over transport
    P-->>T: SOAP response / SOAP Fault
    T->>M: Parse SOAP response
    M-->>T: SaajSoapMessage
    T-->>C: JAXB result or client exception
    C-->>A: Domain response or translated error
```

`WebServiceTemplate` coordinates sending/receiving, marshallers, and client fault handling; the factory is just one link. If the partner uses SOAP 1.2 while the client creates SOAP 1.1, failure can happen before the message reaches the business endpoint.

## 6. Configuring the Message Factory in Spring Boot / Spring-WS

In a Spring Boot application, `spring-boot-starter-web-services` usually supplies the dependencies and setup needed for SOAP. When you need explicit control over the SOAP version, declare a `SaajSoapMessageFactory` bean.

Example for SOAP 1.1:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class SoapMessageConfiguration {

    @Bean(name = "messageFactory")
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
```

When Spring manages the bean, factory initialization runs according to the bean lifecycle. If you instantiate `new SaajSoapMessageFactory()` outside a Spring container for standalone code, ensure the object is initialized per API requirements, including calling `afterPropertiesSet()` where applicable.

### 6.1. Switching to SOAP 1.2

When the **WSDL binding contract requires SOAP 1.2**, select:

```java
factory.setSoapVersion(SoapVersion.SOAP_12);
```

This change affects the SOAP Envelope namespace and message Content-Type, rather than being merely a performance option. Switching the server's factory must go hand in hand with WSDL binding, client compatibility, and Fault testing.

**Configuration warning:** an application might already have Spring Boot auto-configuration or a registered message factory. If you declare an additional bean, verify which bean is actually wired into `MessageDispatcherServlet` and `WebServiceTemplate`. With Spring-WS servlets, bean name `messageFactory` is commonly the default name looked up in the application context; however, exact wiring depends on servlet registration and framework version.

Avoid letting auto-configuration create a SOAP 1.1 factory alongside your own SOAP 1.2 factory and assuming the entire server/client automatically switched to SOAP 1.2.

### 6.2. Using a Dedicated Message Factory for a Client

If a client needs to call a partner using SOAP 1.2, you can configure `WebServiceTemplate` with a dedicated factory:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class PartnerSoapClientConfiguration {

    @Bean
    public SaajSoapMessageFactory partnerSoap12Factory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_12);
        return factory;
    }

    @Bean
    public WebServiceTemplate partnerTemplate(
            SaajSoapMessageFactory partnerSoap12Factory,
            Jaxb2Marshaller partnerMarshaller) {
        WebServiceTemplate template =
                new WebServiceTemplate(partnerSoap12Factory);
        template.setMarshaller(partnerMarshaller);
        template.setUnmarshaller(partnerMarshaller);
        template.setDefaultUri("https://partner.example.org/soap");
        return template;
    }
}
```

`partnerMarshaller` is an application-configured JAXB bean mapping the partner's XSD/WSDL; the URL is illustrative. Before production rollout, configure timeouts, TLS/truststore, SOAPAction/action per WSDL, authentication/WS-Security mechanisms, and transport error handling.

**Dependency note:** if the application simultaneously runs a SOAP 1.1 server, give client factory/template beans distinct names to prevent accidental autowiring into endpoints or other templates. In multi-partner projects, use `@Qualifier` or explicit per-adapter wiring rather than relying purely on type-based bean inference.

## 7. SOAP 1.1 and SOAP 1.2: Differences the Factory Must Respect

| Criterion | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP media type | `text/xml` | `application/soap+xml` |
| Action with HTTP binding | Usually uses HTTP `SOAPAction` per binding/WSDL | Can use the `action` parameter of the media type or binding-defined mechanism |
| Base Fault codes | `Client`, `Server` | `Sender`, `Receiver` |
| Fault structure | `faultcode`, `faultstring`, optional `detail` | `Code`, `Reason`, optional `Detail`, `Subcode`, `Role` |

SOAP 1.2 Envelope example:

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:ord="urn:example:orders:v1">
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

The business payload `GetOrderRequest` can look identical between SOAP 1.1 and 1.2, yet the Envelope layer, HTTP binding, and Faults are not identical. Never swap the Envelope namespace using text replacement and assume the SOAP version has been converted properly.

Some SAAJ setups allow creating message factories with constants `SOAP_1_1_PROTOCOL` or `SOAP_1_2_PROTOCOL`. Provider support depends on the implementation; when selecting a SOAP version, test actual message parsing/serialization and binding behavior. Do not assume client and server automatically negotiate versions.

## 8. SAAJ and the Contract-First Model: Who Handles Which Part?

Simple XSD example:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:v1"
           xmlns:tns="urn:example:orders:v1"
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
```

XSD and WSDL form the **contract**, while the factory is the message-processing implementation.

| Component | What Does It Determine? |
|---|---|
| **XSD** | Business elements, QNames, data types, sequence, and XML constraints |
| **WSDL** | Operations, input/output/fault, SOAP binding, service address |
| **`SaajSoapMessageFactory`** | How server/client create and read SOAP messages in Spring-WS |
| **JAXB/XJC** | How schema-defined XML maps to generated Java types |
| **`@PayloadRoot` / endpoint** | Method handling the business payload |
| **Application service** | Business rules, authorization, transactions, and idempotency |
| **Interceptor/security** | Validation, SOAP Header/WS-Security, and cross-cutting concerns |

Example endpoint caring only about the request payload:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    private final OrderQueryService service;
    private final OrderContractMapper mapper;

    public OrderEndpoint(
            OrderQueryService service, OrderContractMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        var order = service.findById(request.getOrderId());
        return mapper.toResponse(order);
    }
}
```

This is an illustrative skeleton: `OrderQueryService`, `OrderContractMapper`, and JAXB-generated `GetOrderRequest`/`GetOrderResponse` belong to the specific project. If XJC generates `JAXBElement<T>` instead of root objects, adapters/endpoints must match the actual generated code.

Key point: endpoint code **does not need to know how many DOM nodes SAAJ created**. Usually Spring-WS and JAXB suffice for business logic. Drop down to SAAJ only when message-level manipulation cannot be satisfied by higher-level abstractions.

### 8.1. The Message Factory Does Not Generate WSDL

`SaajSoapMessageFactory` **does not** auto-generate XSD/WSDL. Spring-WS provides components like `DefaultWsdl11Definition` to generate WSDL 1.1 from XSD and conventions, or `SimpleWsdl11Definition` to publish static WSDL. That belongs to the contract exposure layer, not SOAP message parsing.

An application with a perfectly working SAAJ factory can still publish a WSDL with the wrong endpoint URL, wrong binding, or missing policies, preventing partners from integrating. Always verify the WSDL from an external client perspective.

## 9. When Is Direct SAAJ Access Needed?

In most applications, developers only need `@Endpoint`, JAXB, interceptors, and `WebServiceTemplate`. Direct SAAJ becomes useful when:

1. You need to manipulate a SOAP Header/Body in a way higher-level interfaces lack APIs for.
2. You need to parse unusual SOAP message structures from a legacy partner.
3. You handle low-level attachments/MIME per contract.
4. You write diagnostic/gateway adapters requiring direct access to the `SOAPMessage` object.

Example unwrapping the underlying message when it is **already known** to be `SaajSoapMessage`:

```java
import jakarta.xml.soap.SOAPMessage;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.saaj.SaajSoapMessage;

public SOAPMessage unwrapSaaj(SoapMessage message) {
    if (!(message instanceof SaajSoapMessage saaj)) {
        throw new IllegalArgumentException(
                "This operation requires a SAAJ-backed SOAP message");
    }
    return saaj.getSaajMessage();
}
```

This method uses Java pattern matching for `instanceof` (Java 17+). It depends on the SAAJ implementation; if the application later changes message factories, this code must be revisited.

**Avoid by default:** creating an interceptor just to walk the entire DOM on every request and dump the body into logs; that adds overhead, risks leaking confidential data, and can interfere with signature handling.

### 9.1. Modifying the Message Can Break XML Signatures

If `wsse:Security` contains an XML Signature, adding/removing/editing Body or Header nodes after signing can cause signature verification to fail. On the outbound path, complete payload marshalling/transformations per the contract **before** signing and avoid modifying signed sections afterward.

On the inbound path, never trust business data before signature, timestamp, identity, and authorization have been verified per policy. Performing XML operations via SAAJ does not automatically guarantee safety.

## 10. SOAP Faults Under the SAAJ Model

When a request fails, the SOAP response may contain a **SOAP Fault**. SAAJ provides `SOAPFault` matching the version, while Spring-WS provides APIs and exception resolvers to turn application errors into Faults.

SOAP 1.1 Fault example:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Invalid order request</faultstring>
      <detail>
        <e:code xmlns:e="urn:example:errors:v1">INVALID_ORDER_ID</e:code>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

Layers to keep separate:

- **Parser/message factory**: whether the XML/Envelope has valid SOAP structure for processing.
- **Schema validation**: whether the payload matches XSD, namespaces, and data types.
- **Application**: whether `orderId` exists, the caller is authorized, and the operation is business-valid.
- **Fault mapping**: returning contract-compliant code, reason, and detail without leaking stack traces, SQL, or tokens.

Spring-WS supports `SoapFaultMappingExceptionResolver` and custom exception resolver mechanisms. You do not have to call `SOAPBody.addFault()` manually inside an endpoint. If the WSDL requires typed Faults, design the schema/detail explicitly and test against clients generated from the WSDL.

**Early-error note:** if incoming data is too malformed to build a SOAP message, failure can happen right at the parsing/transport layer; the exact response depends on the framework, SOAP version, and request condition. You cannot guarantee every malformed input byte stream receives a clean business Fault.

## 11. Interceptors, Schema Validation, and WS-Security

SAAJ builds the representation; interceptors enforce processing policies:

| Concern | Example Tool / Class | Responsibility |
|---|---|---|
| XML schema | `PayloadValidatingInterceptor` | Checks request/response payloads against agreed XSDs |
| Audit/observability | Custom `EndpointInterceptor` | Correlation ID, operation type, duration, and status |
| SOAP Fault | `SoapFaultMappingExceptionResolver` | Maps exceptions to rule-based SOAP Faults |
| WS-Security | `Wss4jSecurityInterceptor` when using matching stack | Verifies/inserts WS-Security signatures, tokens, timestamps, encryption per policy |
| Transport security | TLS/mTLS + certificates | Channel encryption, endpoint/client authentication per configuration |
| Business authorization | Application/security service | Verifies whether the actor has permission to access specific data |

### 11.1. Relationship Between SAAJ and WS-Security

WS-Security typically operates on the SOAP Header and signed or encrypted XML Body/Header sections. A tree-accessible message model like SAAJ helps libraries carry out many of these tasks. However, **choosing `SaajSoapMessageFactory` does not automatically enable WS-Security**.

Suppose the contract requires:

- TLS with a valid server certificate.
- XML Signature over the Body using an X.509 key.
- `wsu:Timestamp` in Header, validated for expiration and replay policy.
- Accepting only partners whose identity is in the trust policy.

To satisfy this, the application must configure transport TLS/truststore, a WS-Security module (e.g., WSS4J), and authorization, plus test requests with invalid, expired, or replayed signatures. Merely parsing into a `SOAPMessage` checks none of those requirements.

### 11.2. XML Security and Untrusted Input

XML-related risks include **XXE (external entities), network-loaded DTDs, entity expansion, deeply nested XML, and oversized payloads or attachments**.

Defensive measures:

1. Enforce Content-Length limits, post-decompression size limits, read timeouts, and concurrency caps at gateway/server.
2. Configure the SAAJ provider and underlying XML parser to block unnecessary external entities/DTDs; verify compatibility with the running provider.
3. Restrict XSD/WSDL include/import sources; never dynamically fetch schemas from URLs supplied inside a request.
4. Apply schema validation and independent business checks.
5. Limit attachment count/size and sanitize sensitive data in logs.
6. Keep SAAJ, JAXB, Spring-WS, and XML/Security dependencies maintained, verifying behavior after every provider upgrade.

**Do not assume a single universal setter on `SaajSoapMessageFactory` eliminates all XML parser risks.** Depending on the SAAJ implementation, XML parser policies may need configuration on the provider, transport layer, or deployment environment; verify with negative tests using malicious XML. If a provider cannot enforce required restrictions, switch to a safely supported implementation rather than ignoring configuration exceptions.

## 12. Performance and Memory Implications of SAAJ

SAAJ's DOM/tree model is convenient for Header, Body, and security manipulation, yet carries costs:

| Factor | Impact | How to Manage |
|---|---|---|
| Parsing SOAP Envelope into tree | Node/object count grows with XML size | Cap payload sizes, measure peak heap, avoid huge messages |
| High request concurrency | Multiple SOAP trees reside in memory simultaneously | Bound concurrency and size threads/heap |
| JAXB unmarshalling | Adds a domain/DTO object graph alongside the SOAP tree | Avoid retaining JAXB DTOs, DOM, and XML copies longer than needed |
| Interceptors accessing XML | May traverse/transform the tree multiple times | Enable only necessary validation/logging and measure overhead |
| XML Signature / WS-Security | Hashing, canonicalization, and transforms consume CPU/memory | Benchmark with realistic payloads and signing policies |
| SOAP attachments | MIME and binary content can become huge | Choose suitable attachment handling, verify provider behavior, cap sizes |

**Do not infer:** "Because we use a JAXB marshaller, requests/responses will stream end-to-end" or "Because SAAJ has attachments, binary files are never buffered in RAM." Reality depends on the implementation, Spring-WS message factory, security steps, validation, logging, and application code.

### 12.1. When Is SAAJ Sufficient?

SAAJ is usually well suited when:

- SOAP payloads are small/medium and well-defined by schema.
- You need SOAP Header/Fault manipulation combined with WS-Security/interceptors.
- Partners require SOAP 1.1/1.2 and your library stack supports SAAJ cleanly.
- Easier testing and maintenance outweigh managing low-level XML streams or parsers directly.

Consider alternatives when:

- SOAP Bodies carry huge data batches across high concurrent traffic.
- Systems must process records incrementally without materializing the entire XML document.
- Memory and GC overhead from XML trees is a benchmark-confirmed bottleneck.
- Very large attachment workflows require true streaming that the current SAAJ provider cannot deliver.

In these cases, examine the **entire architecture** and Spring-WS/WS-Security compatibility—for example, redesigning the contract for pagination/batching or using attachments—rather than assuming swapping one factory bean guarantees streaming.

### 12.2. A Practical Sizing Example

Suppose a SOAP Body carries 5 MB of XML. You must not assume each request consumes just 5 MB of heap: the DOM tree allocates many node objects, character strings, attributes, namespaces, and copies during JAXB/validation processing. With 100 concurrent requests, peak memory can spike sharply.

The right way to verify is to measure:

- Peak heap, GC pauses, and allocation rate.
- p50/p95/p99 latency under concurrency.
- XML size, node count, attachments, and XML signature overhead.
- Parse/marshal duration relative to business logic/database/network time.

If payloads scale with record counts, consider pagination or designing a `GetOrdersPage` operation with a cursor/token to bound each message. The new contract must specify snapshot/ordering/cursor validity so records are neither skipped nor duplicated.

## 13. SOAP Attachments and Tree Model Limits

SAAJ provides `AttachmentPart` outside the primary SOAP Part. A SOAP with Attachments message can be packaged inside a MIME multipart message. This differs from **inline base64** directly inside `SOAPBody`: inline base64 inflates the XML Body and incurs text-parsing overhead.

| Binary Transfer Approach | Description | What to Check |
|---|---|---|
| Inline base64 in Body | Binary encoded as characters inside XML | Increases message size, affects DOM/JAXB and signatures |
| SOAP with Attachments (SwA) | MIME attachment parts outside the SOAP Part | MIME boundary, Content-ID, content type, size/streaming |
| MTOM/XOP | Binary optimization per contract/stack | WSDL policy, marshaller, message factory/provider, and support on both sides |

Do not automatically label every `AttachmentPart` as MTOM. With WS-Security, signing/encrypting attachments may have separate profiles and policies; test real interoperability with partners.

If the goal is exchanging documents hundreds of MBs in size, evaluate object storage, secure upload URLs, or chunked contracts if permitted by stakeholders, because pushing every byte through a single SOAP Body can become an architectural bottleneck.

## 14. Diagnosing Errors by Architectural Layer

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `No SAAJ provider` / cannot create `MessageFactory` | Missing SAAJ implementation or Jakarta/Javax version mismatch | Check runtime dependencies, Spring/Boot/JAXB/SAAJ versions |
| Server fails to parse SOAP 1.2 request | Factory/binding configured for SOAP 1.1 or wrong Content-Type | Compare Envelope namespace, Content-Type, and WSDL binding |
| Request parses cleanly yet endpoint is not called | Payload QName does not match `@PayloadRoot` | Check namespace URI and local name inside Body |
| JAXB unmarshal error | Schema, namespace, generated binding, or `JAXBElement` mismatch | Compare XML with generated classes, enable validation in the right spot |
| HTTP 500 with no business response | Server returned a SOAP Fault or parser/transport failed | Read SOAP Fault, inspect safe logs, distinguish early errors from app errors |
| XML signature invalidated after modifying body | Interceptor/adapter altered signed nodes | Check marshal/sign/transform order and canonicalization |
| Client fails after switching SOAP 1.1 → 1.2 | Envelope/Content-Type/Fault and WSDL binding changed | Run contract tests with real clients; never switch the factory in isolation |
| OutOfMemoryError on large SOAP batches | SAAJ tree, JAXB object graph, and high concurrency | Measure heap and concurrency, limit payloads, paginate |
| Attachments work in tests yet fail in production | Proxy limits, MIME multipart/Content-ID, provider, or policy | Inspect actual MIME wire data, content type, and limits |
| WSDL displays internal URL | Reverse proxy/forwarded headers or publication config | Fetch WSDL from client-facing address |
| `SOAPAction` mismatch despite right QName | WSDL SOAP binding and client callback misaligned | Compare HTTP action with WSDL and SOAP version |
| Structurally valid SOAP request violates permissions | Confusing XML validation with authorization | Verify identity from TLS/WS-Security and data-level rules |

## 15. Layered Testing for SAAJ and Spring-WS

Tests must verify both **the factory itself** and **how the system uses the factory**.

### 15.1. Unit Testing SOAP Message Creation with SAAJ

JUnit 5 example verifying namespaces and payload elements instead of raw XML byte comparisons:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import jakarta.xml.soap.MessageFactory;
import jakarta.xml.soap.SOAPBodyElement;
import jakarta.xml.soap.SOAPConstants;
import jakarta.xml.soap.SOAPMessage;
import javax.xml.namespace.QName;
import org.junit.jupiter.api.Test;

class SaajMessageTest {
    @Test
    void createsSoap11MessageWithExpectedPayloadQName() throws Exception {
        SOAPMessage message = MessageFactory.newInstance(
                SOAPConstants.SOAP_1_1_PROTOCOL).createMessage();

        SOAPBodyElement payload = message.getSOAPBody()
                .addBodyElement(
                    new QName("urn:example:orders:v1",
                              "GetOrderRequest", "ord"));
        payload.addChildElement(
                new QName("urn:example:orders:v1", "orderId", "ord"))
               .addTextNode("ORD-1001");

        assertEquals(
                "http://schemas.xmlsoap.org/soap/envelope/",
                message.getSOAPPart().getEnvelope().getNamespaceURI());
        assertEquals("GetOrderRequest", payload.getLocalName());
        assertEquals("urn:example:orders:v1", payload.getNamespaceURI());
    }
}
```

This test only proves SAAJ builds the tree accurately. It **does not yet** test XSD, WSDL, HTTP transport, WS-Security, or business endpoints.

### 15.2. Testing Spring-WS Server and Client

Spring-WS provides the `spring-ws-test` toolkit:

- **`MockWebServiceClient`** sends XML payloads into the Spring dispatcher and asserts responses or Faults, verifying dispatch/endpoints/interceptors at integration level.
- **`MockWebServiceServer`** simulates an external endpoint for a `WebServiceTemplate` and verifies the XML sent by the SOAP client adapter.

Key test scenarios:

1. Send a valid `GetOrderRequest`; JAXB unmarshals cleanly and endpoint returns `GetOrderResponse` with the right namespace/XSD.
2. Send a SOAP 1.2 message to a SOAP 1.1-agreed endpoint; expect rejection or contract/stack-appropriate error, without mis-dispatching.
3. Send a payload with the wrong QName; verify the endpoint is not mistakenly invoked.
4. Send a missing `orderId`; schema validator rejects and returns a Fault per policy.
5. Business service throws a business exception; Fault code/detail does not leak stack traces.
6. Request has invalid WS-Security signature/timestamp; rejected before producing side effects.
7. SOAP client uses the WSDL binding with the matching version and SOAPAction when required.
8. Send large messages and attachments; measure heap, timeouts, transport limits, and cleanup.
9. Fetch WSDL from outside a reverse proxy; verify the public endpoint URI.

### 15.3. Contract-First Golden XML

A golden message suite should include:

```text
request/soap11-get-order.xml
request/soap12-get-order.xml
request/wrong-namespace.xml
request/invalid-schema.xml
response/soap11-get-order.xml
fault/soap11-client-fault.xml
fault/soap12-sender-fault.xml
security/invalid-signature.xml
```

Filenames only suggest test organization; you do not need to implement both SOAP 1.1 and SOAP 1.2 in the same service. Keep only the versions actually supported by the contract.

For XML, assert namespace URIs, local names, values, and schema compliance; prefixes and whitespace can vary without changing meaning. For WS-Security, signature verification must run through a signing/verification library using the right algorithms and canonicalization, never plain string comparison.

## 16. Practice Exercises

### Exercise 1 — Exploring the SAAJ Tree

Create a SOAP 1.1 `GetOrderRequest` using raw SAAJ, doing the following:

1. Create a `MessageFactory` for `SOAP_1_1_PROTOCOL`.
2. Navigate `SOAPPart → SOAPEnvelope → SOAPBody`.
3. Add the payload using `QName` instead of XML string concatenation.
4. Call `saveChanges()` and output the message.
5. Change the prefix from `ord` to `p` and verify the QName does not change.

Explain why text output with different prefixes remains compatible with XSD/WSDL.

### Exercise 2 — Configuring the Factory in Spring-WS

Bootstrap a Spring Boot project with `spring-boot-starter-web-services`, an XSD for `GetOrder`, and an `@Endpoint`. Configure `SaajSoapMessageFactory` with the matching version and verify:

- The server accepts requests with the defined Envelope namespace.
- `@PayloadRoot` dispatches by payload QName.
- The published WSDL shows the right binding and client-visible URL.
- A schema-invalid request returns an error response adhering to policy.

Then try switching the server to SOAP 1.2 on an experimental branch and update the associated tests. Do not assume changing `SoapVersion` alone suffices for every client.

### Exercise 3 — Memory Diagnostics

Generate a payload containing tens of thousands of `order` elements based on an extended version of the illustrative XSD. Measure peak heap and latency when:

1. Parsing into an SAAJ `SOAPMessage`.
2. Parsing and then JAXB-unmarshalling elements into Java objects.
3. Running concurrent requests with and without schema validation/logging.

Write conclusions based on measurements: separate parsing cost, JAXB cost, business logic, and logging overhead; propose size limits and pagination if needed.

### Exercise 4 — SOAP Header, Fault, and Security

Design a request carrying a correlation header and a business error `ORDER_NOT_FOUND`. Complete:

1. Add the correlation header using Spring-WS-supported APIs; access SAAJ directly only with concrete justification.
2. Map the business exception into a stable SOAP Fault.
3. Write Fault tests for the SOAP version supported by the contract.
4. Document which interceptors handle XSD validation, WS-Security signature/timestamp, and auditing.
5. Verify passwords, certificate private keys, or sensitive data are never written into SOAP logs.

## 17. Selection and Deployment Checklist

- [ ] XSD/WSDL defines the contract independently of SOAP message handling mechanics.
- [ ] Confirmed whether the stack uses `jakarta.xml.soap` or `javax.xml.soap` along with matching SAAJ provider dependencies.
- [ ] `SaajSoapMessageFactory` is genuinely the factory used by servlet/client, with no duplicate or conflicting beans.
- [ ] SOAP 1.1/1.2 matches Envelope namespace, Content-Type, Faults, and WSDL binding.
- [ ] Endpoints process payloads by QName; JAXB does not depend on namespace prefixes.
- [ ] XML parsers and attachments enforce size/resource limits and block external entities per policy.
- [ ] XSD validation, SOAP Fault mapping, WS-Security, and authorization have dedicated layers.
- [ ] Measured performance and peak heap under representative load; never assumed SAAJ streams everything automatically.
- [ ] Tested server/client with SOAP XML, Faults, security, and real interoperable clients.
- [ ] Fetched and tested WSDL from partner environments through real proxies and TLS.

---

**Takeaway:** `SaajSoapMessageFactory` is **Spring-WS's bridge to SAAJ** for creating and parsing SOAP messages using a tree model. It manages the representation of SOAP Envelope/Header/Body and attachments; **XSD/WSDL** governs the contract, **JAXB** maps payloads, **endpoints/application services** execute business logic, and **interceptors, SOAP Fault mapping, XML/WS-Security, and transport** safeguard the message path. Understanding these boundaries enables building compatible, secure, and reliably operated SOAP endpoints and clients in enterprise systems.
