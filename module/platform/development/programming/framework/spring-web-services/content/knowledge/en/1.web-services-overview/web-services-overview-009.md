# Prerequisites and Roadmap from Contract to Verified Service

## 1. The destination of learning Spring Web Services

**Spring Web Services (Spring-WS)** is the Spring ecosystem toolkit for building and consuming XML message-based web services, especially SOAP. With a **contract-first** approach, the development team agrees on data structures and exchange interfaces first, then implements Java code afterward. This fits integrations across enterprise systems that differ in programming languages, release cycles, and security requirements.

This lesson answers two questions:

1. What do you need to know before implementing a SOAP service with Spring-WS?
2. Which milestones must you cross to prove the service truly adheres to its contract, returns consistent faults, and interoperates with clients?

After this lesson, you should be able to read a SOAP message, explain the XSD–WSDL–JAXB–endpoint relationship, design your own implementation plan, and specify the test evidence required before integration or release.

**Running example:** A sales system exposes a `GetOrder` operation. The client sends an order ID; the service returns the ID and a status of `NEW`, `CONFIRMED`, or `CANCELLED`. Examples use the hypothetical namespace `https://example.org/orders/v1`; this is an XML identifier, not a network address that must be reachable.

```mermaid
flowchart LR
    A["Integration need"] --> B["XSD: XML model"]
    B --> C["WSDL: SOAP interface"]
    C --> D["JAXB: Java types"]
    D --> E["Spring-WS endpoint"]
    E --> F["SOAP client"]
    F --> G["Contract, fault, security, and compatibility tests"]
    G --> H["Verified service"]
```

A service that **merely runs** only proves Java code handled one case. A **verified** service requires evidence that XML complies with XSD, messages comply with WSDL, operations route properly, faults have a stable format, protections are enforced, and independent clients can use the published interface.

## 2. Prerequisites

### 2.1. Minimum knowledge map

| Foundation | What to understand beforehand | Self-check exercise |
|---|---|---|
| Java and Spring | Classes, interfaces, exceptions, dependency injection, beans, Spring Boot config, Maven/Gradle | Explain how an `@Endpoint` receives dependencies via constructor |
| HTTP and HTTPS | Request/response, POST method, statuses, headers, `Content-Type`, TLS | Distinguish an HTTP connection error from a SOAP Fault in the body |
| XML and namespaces | Elements, attributes, `xmlns`, prefixes, qualified names (QName), encoding | Identify the `{https://example.org/orders/v1}GetOrderRequest` element |
| XML Schema (XSD) | `xs:element`, `xs:complexType`, `xs:sequence`, data types, `minOccurs`, `maxOccurs`, `nillable` | Point out which fields are required and which `status` values are valid |
| WSDL 1.1 | `types`, `message`, `portType`, `binding`, `service`, `port` | Locate the operation, SOAP binding, and endpoint address |
| SOAP 1.1/1.2 | `Envelope`, `Header`, `Body`, `Fault`, envelope version, and media type | Point out where the application payload lives |
| JAXB | Marshalling, unmarshalling, classes generated from XSD, `JAXBElement`, `Jaxb2Marshaller` | Convert a request object into XML with the right QName |
| Testing | JUnit, Spring Test, XML assertions, integration tests, negative testing | Write assertions verifying a valid response and a missing-order case |
| Integration security | TLS, authentication, digital signatures, X.509 certificates, public/private keys, keystore/truststore | Distinguish channel protection from per-SOAP-message protection |

You do not need to master all of WS-Security to start writing an endpoint. However, you must grasp XML/XSD, SOAP, and the distinction between exchange contracts and Java objects before designing the interface.

### 2.2. XML namespaces matter more than prefix names

The two elements below share the **same QName**, because prefixes are only aliases:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.org/orders/v1"/>
<o:GetOrderRequest xmlns:o="https://example.org/orders/v1"/>
```

Conversely, `<GetOrderRequest>` with no default namespace declared sits in the **empty namespace**; it differs from the two elements above. Spring-WS identifies endpoints by the `namespace` and `localPart` pair, so a wrong namespace usually results in no matching operation even if the element name looks right.

In XSD, `elementFormDefault="qualified"` requires local elements in the XML content to belong to the target namespace as well. Agree on this rule right in the contract and test against real XML.

### 2.3. SOAP consists of an envelope wrapper and a business payload

SOAP 1.1 request example:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

`Envelope` and `Body` belong to the **SOAP namespace**; `GetOrderRequest` and `orderId` belong to the **business namespace**. The payload inside `Body` is validated against the application's XSD. `Header` can carry metadata such as WS-Addressing or WS-Security tokens/signatures.

SOAP 1.1 typically uses `Content-Type: text/xml` and SOAP 1.2 typically uses `application/soap+xml`. The two versions have different envelope namespaces and fault conventions; configure the exact version published in the WSDL/binding. Never assume a SOAP 1.2 client can send a 1.2 envelope to a service that only supports SOAP 1.1.

### 2.4. Distinguish responsibilities of XSD, WSDL, and Java

| Component | Question answered | If changed without control |
|---|---|---|
| XSD | Which XML elements, types, and constraints are valid? | Clients fail to decode or fail schema validation |
| WSDL | Which operations, messages, protocols/bindings, and addresses exist? | Clients generate wrong operations or cannot call the service |
| JAXB | Which Java types correspond to the XML structure? | Wrong element names, namespaces, types, or serialization |
| Spring-WS endpoint | Which payload is handled, and which business logic is called? | Fails to route or returns wrong content |
| SOAP client | How are envelopes sent and responses/faults read? | Wrong headers, URL, SOAP version, or QName |
| Testing/CI | Do the contract, behavior, and security still hold after every change? | Compatibility failures surface only when connecting live systems |

XSD and WSDL are the **external contract**; Java classes are the internal implementation. Never let class names, method names, or database entity structures dictate the wire interface by accident.

## 3. Step 1 — Lock down the business scenario and data contract

Before authoring XSD, clarify:

- **Actor:** an inventory management system needs to query order status from a sales system.
- **Operation:** `GetOrder`.
- **Input:** `orderId`, non-empty string.
- **Success output:** `orderId` and `status` within the published value set.
- **Error cases:** invalid `orderId`; order not found; internal error; schema-invalid request.
- **Non-functional requirements:** caller authentication, response timeout bounds, masking sensitive data in logs, traceability.

A quality contract also documents the business meaning of each field: `CONFIRMED` means the order is confirmed rather than payment completed; within what scope `orderId` is unique; and what error type a non-existent ID produces.

### Illustrative XSD

Saved at `src/main/resources/xsd/orders.xsd` in the example project:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/orders/v1"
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
        <xs:element name="status" type="tns:OrderStatus"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:simpleType name="OrderStatus">
    <xs:restriction base="xs:string">
      <xs:enumeration value="NEW"/>
      <xs:enumeration value="CONFIRMED"/>
      <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
  </xs:simpleType>
</xs:schema>
```

The XSD above checks that `status` is one of three values, yet **does not yet** forbid `orderId` from being an empty string: `xs:string` still allows `""`. If "non-empty" is a contractual commitment, add a simpleType with `xs:minLength value="1"` or an appropriate `xs:pattern`. Additional business checks are still necessary, such as authorization to access the order.

For real-world schemas, consider:

1. Using strict types for dates/times (`xs:dateTime`, timezone conventions), monetary amounts (`xs:decimal` and currency), and identifiers.
2. Declaring requiredness with `minOccurs`, distinguishing **absent** from `xsi:nil="true"` via `nillable`; the two states are not inherently equivalent.
3. Using `maxOccurs` to express bounded or unbounded lists. Specifying element order with `xs:sequence`.
4. Naming elements in business terms and maintaining versioned namespace conventions; planning for contract evolution from the start.

**First verification checkpoint:** every sample request/response must validate against the XSD; include at least one valid XML and one intentionally invalid XML (wrong type, wrong namespace, or missing required element) to prove the validator genuinely enforces the rules.

## 4. Step 2 — Publish a consistent WSDL interface

WSDL 1.1 describes **operations** and exchanged messages. Key sections:

| WSDL section | Meaning in the `GetOrder` example |
|---|---|
| `types` | Embeds or imports the XSD defining `GetOrderRequest`, `GetOrderResponse` |
| `message` | References the XML elements used as request/response |
| `portType` | Abstract interface containing the `GetOrder` operation |
| `binding` | How messages are transmitted, e.g., SOAP 1.1 over HTTP with document/literal |
| `service` / `port` | Actual endpoint address for clients to call |

In **document/literal** design, SOAP Body contents are described by XSD elements rather than legacy RPC encoding. The `GetOrderRequest` / `GetOrderResponse` naming convention aligns with `DefaultWsdl11Definition`'s request/response suffix-based WSDL generation.

Two contract-first workflows are common:

- **Approved static WSDL:** store the WSDL and related XSDs as versioned artifacts, review changes via diff, and use that exact contract for code generation and testing. Appropriate when partners have signed off on a fixed WSDL.
- **Approved XSD, generated WSDL:** Spring-WS produces the WSDL from the XSD while the team still governs and inspects the published WSDL output. Appropriate when XSD is the canonical source and endpoint config is owned by the dev team.

Generating WSDL at runtime does **not** mean the WSDL may change arbitrarily. When independent clients exist, control the snapshot or WSDL artifact they depend on; renaming operations, bindings, namespaces, or addresses can break integrations.

**Verification checkpoint:** open the WSDL in a SOAP client tool and verify `GetOrder`, request/response structures, endpoint address, and SOAP version. Any imported/included XSDs must be reachable or packaged properly.

## 5. Step 3 — Generate the JAXB model from the contract

**Marshalling** converts Java objects into XML; **unmarshalling** reads XML into Java objects. In contract-first projects, JAXB classes should be **generated from the approved XSD**, typically via XJC integrated into Maven/Gradle. On modern Java, JAXB code-generation tooling is a separate dependency or plugin, not bundled in the JDK by default.

The build pipeline should be deterministic:

```text
orders.xsd (canonical source)
  -> validate schema
  -> XJC / codegen plugin (version-pinned config)
  -> JAXB classes and ObjectFactory
  -> compile application and run XML tests
```

For instance, generation yields types like `GetOrderRequest`, `GetOrderResponse`, `OrderStatus`, and `ObjectFactory`, depending on schema structure and generator settings. Never hand-edit generated code; modify the XSD or binding configuration and regenerate so CI remains reproducible.

Several notes:

- Spring Boot 3 / Spring-WS 4 use the **`jakarta.xml.bind`** ecosystem; older Spring projects may still use **`javax.xml.bind`**. Never mix both API namespaces in the same implementation.
- If a JAXB class has `@XmlRootElement`, it can be marshalled directly. If the generator produces roots via `JAXBElement`, use the appropriate factory/wrapper.
- `Jaxb2Marshaller` should specify a `contextPath` or classes bound to the generated package; test marshalling/unmarshalling against the contract's actual namespaces and types.
- Keep JAXB DTOs at the **integration boundary**. Business logic should operate on its own domain model so schema-generated classes do not leak across every layer.

**Verification checkpoint:** a `GetOrderRequest` object marshals into XML with QName `{https://example.org/orders/v1}GetOrderRequest`, unmarshals back cleanly, and the XML validates against the XSD.

## 6. Step 4 — Build the Spring-WS endpoint from the contract

The example below illustrates a Spring Boot application using SOAP 1.1, with generated JAXB classes in package `org.example.orders.contract`. You need the Spring Web Services starter dependency, compatible JAXB dependencies, and testing dependencies; the code assumes an `OrdersService` interfacing with the business layer.

### 6.1. Configure servlet, schema, and WSDL

```java
@EnableWs
@Configuration
public class WebServiceConfig extends WsConfigurerAdapter {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> messageDispatcherServlet(
            ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace("https://example.org/orders/v1");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
```

The types used here belong to the corresponding Spring packages: `org.springframework.ws.config.annotation`, `org.springframework.ws.transport.http`, `org.springframework.ws.wsdl.wsdl11`, `org.springframework.xml.xsd`, `org.springframework.core.io`, and Spring Boot servlet registration.

With the default context path, the WSDL bean named `orders` is typically exposed at `http://localhost:8080/ws/orders.wsdl`; the SOAP endpoint accepts POST requests at `http://localhost:8080/ws`. These are **illustrative** addresses; host, HTTPS, context path, proxies, and deployment configuration determine the actual URL. `setTransformWsdlLocations(true)` adjusts service addresses inside the WSDL based on the request, though reverse proxy configuration still needs verification.

### 6.2. Route the SOAP Body to the endpoint

```java
@Endpoint
public class OrdersEndpoint {
    private static final String NAMESPACE =
        "https://example.org/orders/v1";

    private final OrdersService ordersService;

    public OrdersEndpoint(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @PayloadRoot(namespace = NAMESPACE, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        var order = ordersService.findById(request.getOrderId())
            .orElseThrow(() -> new OrderNotFoundException(request.getOrderId()));

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setStatus(OrderStatus.fromValue(order.statusCode()));
        return response;
    }
}
```

In the example, `OrdersService` and `OrderNotFoundException` are application components to implement; `order.statusCode()` returns a code mapped to the contract enum. JAXB classes, domain types, and imports must match your actual project.

Key points:

- `@Endpoint` marks a SOAP-handling bean; this is not a REST controller using `@RequestMapping`.
- `@PayloadRoot` selects the handler by the **QName of the root element in the SOAP Body**; the Java method name does not control routing.
- `@RequestPayload` and `@ResponsePayload` declare the converted payloads; proper marshalling configuration lets you use JAXB objects instead of manual DOM manipulation.
- The endpoint layer should handle **protocol/DTO translation**, check boundary preconditions, and delegate to business services. Avoid burying database queries or authentication policies in one giant method.

Expected success response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-001</ord:orderId>
      <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

Test manually using a `get-order.xml` file containing the request envelope from section 2:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  --data-binary @get-order.xml
```

If the binding requires `SOAPAction`, the client must send the specified value; `SoapActionCallback` can be used when calling with the Spring-WS client. When errors occur, distinguish HTTP/TLS/routing issues from SOAP Faults handled by the service.

## 7. Step 5 — Standardize faults and interceptors

### 7.1. SOAP Faults are part of the interface

SOAP Faults represent errors at the SOAP level. In SOAP 1.1, `Fault` usually has `faultcode`, `faultstring`, and `detail` (if present). SOAP 1.2 uses a different fault structure and code names. In SOAP 1.1, `Client` usually indicates an issue with the request; `Server` usually indicates the system could not process a valid request. In SOAP 1.2, the common equivalents are `Sender` and `Receiver`.

Example of a business error with a stable code:

```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>ORDER_NOT_FOUND</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

In a simple project, exceptions can be mapped with annotations:

```java
@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "ORDER_NOT_FOUND"
)
public class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(String orderId) {
        super("Order not found");
    }
}

@Bean
public SoapFaultAnnotationExceptionResolver soapFaultResolver() {
    SoapFaultAnnotationExceptionResolver resolver =
        new SoapFaultAnnotationExceptionResolver();
    resolver.setOrder(1);
    return resolver;
}
```

The resolver bean is declared in a `@Configuration` class. For production contracts requiring structured error details, design a stable **XML fault detail** and use an appropriate resolver (such as a subclass of `AbstractSoapFaultDefinitionExceptionResolver`) to emit schema-valid detail elements; never include stack traces, server details, or secrets in SOAP Faults.

**Contract note:** if partners need to recognize specific errors via structured XML, error definitions and examples should be documented, published, and tested consistently in the WSDL/XSD contract rather than relying solely on `faultstring` text. Authentication errors, schema errors, and business errors need explicit mapping rules rather than sharing one generic code across every failure.

### 7.2. Validation interceptors guard the contract at the boundary

`PayloadValidatingInterceptor` can inspect request payloads **before entering the endpoint** and responses **before returning to the client**. Example extending the configuration in section 6:

```java
@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    PayloadValidatingInterceptor validator =
        new PayloadValidatingInterceptor();
    validator.setXsdSchema(ordersSchema());
    validator.setValidateRequest(true);
    validator.setValidateResponse(true);
    interceptors.add(validator);
}
```

This goes inside `WebServiceConfig extends WsConfigurerAdapter`. In production configuration, verify the fault behavior returned for schema-invalid requests and ensure schemas are loaded once via an appropriate bean.

Other uses for interceptors include:

- Attaching or extracting correlation IDs to link logs across systems.
- Collecting processing times and error counts per operation without logging full sensitive payloads.
- Authenticating and inspecting messages at the protocol boundary.
- Enforcing common pre/post-processing requirements without duplicating them across endpoints.

**Verification checkpoint:** test requests missing `orderId`, with the wrong namespace, with a response `status` outside the enum, and for a non-existent order. Each case must yield the expected result; schema-invalid responses must be caught in tests.

## 8. Step 6 — Build a SOAP client and prove interoperability

Spring-WS clients typically use `WebServiceTemplate` with `Jaxb2Marshaller`. Example:

```java
@Configuration
public class OrdersClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.contract");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri("http://localhost:8080/ws");
        return template;
    }
}
```

Calling the operation:

```java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-001");

Object result = ordersTemplate.marshalSendAndReceive(request);
GetOrderResponse response = (GetOrderResponse) result;
System.out.println(response.getStatus());
```

The example assumes the generator produces root element classes that marshal/unmarshal directly. If the schema/binding yields `JAXBElement`, construct requests via `ObjectFactory` and unwrap responses accordingly; never cast blindly.

In production systems, also configure connect and read timeouts, authentication, per-environment URLs, HTTPS, `SoapFaultClientException` handling, and a retry policy. **Only perform controlled retries on safe operations or with idempotency mechanisms**; SOAP does not automatically ensure a write operation can be resent without side effects.

Interoperability testing does not stop at two Java components sharing the same model. A client written in another platform, such as .NET or Apache CXF, must be able to generate requests from the WSDL/XSD and parse real responses/faults. Testing only two apps using the exact same JAXB classes risks sharing the same flawed assumption about the contract.

## 9. Step 7 — Protect both the transport channel and the message

Enterprise SOAP integrations typically involve two protection layers:

| Layer | What does it protect? | Typical technologies |
|---|---|---|
| Transport protection | Confidentiality and integrity of data **over a single connection**; authenticates server and optionally client | HTTPS/TLS, mTLS, truststores |
| Message-level protection | Signatures, encryption, and authenticity bound to the **SOAP message**, valuable when messages pass through intermediaries | WS-Security, X.509, XML Signature, XML Encryption, Timestamp |

TLS and WS-Security address overlapping problems yet do not substitute for each other in every architecture. If a partner mandates signed SOAP messages, enabling HTTPS alone does not satisfy the security contract.

Spring-WS integrates with WSS4J via `Wss4jSecurityInterceptor` to configure actions such as signature verification, timestamps, or encryption aligned with both parties' security profiles. Before configuring, agree **precisely** on:

1. SOAP version, accepted signing/encryption algorithms, elements to sign (Body, Timestamp, and relevant headers), and canonicalization rules.
2. X.509 certificates, trusted CA chains, key usage purposes, certificate distribution/rotation, and revocation policies.
3. Private key stores (keystore), trusted certificate stores (truststore), access controls, and environment-specific password/secret management.
4. Timestamp acceptance windows, clock synchronization, replay protection, and behavior on invalid signatures.
5. Security failure behavior: reject the request, write minimal audit logs for investigation, and never echo keys or sensitive token contents.

**XML security** is also a prerequisite when accepting external XML. Ensure parsers and XML libraries use hardened settings against DTD/entity expansion, external entities/XXE, remote resource fetching, and excessive payload depth or size. Schema validation **does not replace** parser hardening and resource limits.

A minimal security checklist for integration environments: valid HTTPS, trusted and unexpired certificates, proper operation-level authorization, negative tests for bad signatures/timestamps, rejection of weak algorithms, and zero-downtime certificate rotation plans.

## 10. Step 8 — Test to turn "implemented" into "verified"

### 10.1. Complementary test layers

| Layer | What to prove | Expected evidence |
|---|---|---|
| XSD contract | Valid XML passes, invalid XML is rejected; QNames and types match | Positive/negative XML suite and schema validation results |
| JAXB mapping | Marshalling and unmarshalling preserve structure, namespaces, and enum values | Round-trip tests and XML compared against contract samples |
| Endpoint/service | Routes to the right `PayloadRoot`, invokes business logic, builds proper responses | Spring-WS tests with fixed inputs/outputs |
| SOAP client | Client sends accurate payloads, handles responses/faults, honors timeouts | Mocked client transport, simulated network errors |
| Faults and validation | Input errors, not-found, and internal errors emit proper faults | Fault code/detail assertions, no leaked internal info |
| Security | Authorized requests pass; tampered requests, bad signatures, expired tokens are blocked | Negative security tests and audit logs |
| System interoperability | Independent consumer works with the published WSDL and endpoint | Tests with a different-stack client and integration environment |
| Regression/CI | Code changes do not break the published contract | WSDL-XSD snapshot/diff checks, automated pipeline tests |

### 10.2. Testing endpoints with MockWebServiceClient

Spring-WS provides `MockWebServiceClient` in its test library to send payloads into the configured endpoints without real HTTP calls. Illustrative test with `ORD-001` preloaded in the service/repository:

```java
@SpringBootTest
class OrdersEndpointTest {
    @Autowired
    private ApplicationContext applicationContext;

    @Test
    void getOrder_returnsContractResponse() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        String request = """
            <ord:GetOrderRequest xmlns:ord="https://example.org/orders/v1">
              <ord:orderId>ORD-001</ord:orderId>
            </ord:GetOrderRequest>
            """;

        String expected = """
            <ord:GetOrderResponse xmlns:ord="https://example.org/orders/v1">
              <ord:orderId>ORD-001</ord:orderId>
              <ord:status>CONFIRMED</ord:status>
            </ord:GetOrderResponse>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
              .andExpect(noFault())
              .andExpect(payload(new StringSource(expected)));
    }
}
```

`withPayload` comes from `RequestCreators`, while `noFault`/`payload` come from `ResponseMatchers` in Spring-WS test (using static imports in this example). This test requires an `OrdersService` implementation seeded with deterministic test data. Depending on XML comparison needs, XPath or XMLUnit matchers may be useful to avoid fragility around insignificant formatting details.

For **clients**, use `MockWebServiceServer` to set request expectations and stub SOAP responses/faults, isolating client tests from live servers. For **the whole system**, still test over real HTTP/TLS to catch servlet mapping, proxy, WSDL address, header, and certificate issues that unit tests miss.

### 10.3. Mandatory test case matrix

| Input / scenario | Expectation |
|---|---|
| `ORD-001` exists | Returns valid `GetOrderResponse` with the right `status` |
| `orderId` missing | Payload blocked by validation or input error per contract |
| `orderId` empty | Rejected if XSD specifies `minLength` or a defined business rule |
| Wrong namespace on `GetOrderRequest` | Not processed as a valid request for the operation |
| Order does not exist | Stable business SOAP Fault without leaking internal data |
| Unexpected exception | Server-side SOAP Fault, logged with correlation ID |
| Response with `status=UNKNOWN` | Caught as invalid by tests/schema validation |
| Client uses unsupported SOAP version | Returns version/protocol error per published configuration |
| Invalid signature/credential | Rejected before executing protected business logic |
| Valid request from cross-platform client | Parses responses and faults per the contract |
| Schema/WSDL change | CI detects diff; team assesses compatibility before release |

Happy-path-only tests are insufficient. In particular, include **negative tests** proving that validators, fault handlers, and security layers genuinely reject invalid inputs.

## 11. Contract versioning and compatibility management

Partners may update clients months behind the server. Therefore, every XSD/WSDL change must be assessed on both the **producer** (server) and **consumer** (client) sides.

| Change | Initial assessment |
|---|---|
| Add an **optional** element to response | May be XSD-compatible for some clients, yet code-generated clients or strict validators can still reject it; must be tested |
| Add a **required** element to request | Usually breaks legacy clients that do not send the new field |
| Rename element/namespace | Changes QName; usually a breaking change |
| Remove an element or change data type | Usually breaks consumer schemas or logic |
| Add a value to an enum | Can break clients compiled with static enums unable to parse the new value |
| Change operation, binding, SOAP version, or WS-Security policy | Can break clients or integration configs |
| Change endpoint URL only | Leaves message structure intact, yet may require updating connection configs, TLS, and firewalls |

There is no absolute "compatible" classification without knowing how real consumers parse XML. Therefore, for each change:

1. Retain the published contract and generate a diff between versions.
2. Test sample XMLs from legacy consumers against the new producer, and the reverse when needed.
3. Version the namespace/endpoint or run versions in parallel for breaking changes.
4. Release only after key consumers confirm integration test results.

Teams should store **XSD/WSDL, sample XML requests/responses/faults, error code tables, security requirements, and compatibility tests** together per release version or in a traceable artifact repository.

## 12. Hands-on roadmap by verification milestones

The following roadmap guides learning from contract to shippable service. Each milestone produces a concrete artifact with clear exit criteria.

| Milestone | Tasks | Artifact | Passes when… |
|---|---|---|---|
| **M0 — Preparation** | Review XML namespaces, XSD, SOAP, WSDL, Java/JAXB, Spring beans | QName notes and 2 sample envelopes | Correctly identifies Body, namespaces, and operations |
| **M1 — Define business case** | Finalize `GetOrder`, inputs/outputs, rules, error catalog | Operations and scenarios table | Client and server agree on fields, statuses, and errors |
| **M2 — Lock contract** | Author XSD, build/publish WSDL, manage versions | `orders.xsd`, `orders.wsdl` or generated WSDL snapshot, XML samples | Schemas validate; WSDL accurately describes operations and binding |
| **M3 — Generate model** | Generate JAXB and test marshalling/unmarshalling | Auto-generated JAXB classes, round-trip tests | Emitted XML carries right QNames and validates against XSD |
| **M4 — Build endpoint** | Configure servlet, WSDL, `@PayloadRoot`, service | Spring-WS endpoint handling `GetOrder` | Successful SOAP requests return schema-valid responses |
| **M5 — Harden boundary** | Add schema validation, fault resolvers, logging/tracing | Interceptors and error codes | Invalid requests and business errors yield expected outcomes |
| **M6 — Client & security** | Configure `WebServiceTemplate`, TLS, WS-Security if required | Sample client, security config, test certificates | Client handles responses/faults; negative auth tests pass |
| **M7 — Prove compatibility** | Mock tests, HTTP/TLS integration tests, independent client, CI regression | Test report, XML samples, versioned WSDL/XSD | Zero unresolved contract or compatibility issues |

**Sensible order:** lock sample XMLs and contract first; generate JAXB next; build endpoint and client afterward; add validation/faults/security; finally test independent interoperability and protect via CI. Repeat the verification cycle after every contract change.

### End-of-lesson hands-on assignment

Implement a minimal version of `GetOrder` with Spring-WS meeting these criteria:

1. XSD defines request/response elements and status enum; `orderId` is constrained to be non-empty.
2. WSDL contains the expected operation, document/literal binding, and reachable endpoint.
3. Java model is generated from XSD; requests/responses validate after marshalling.
4. Endpoint returns `CONFIRMED` for `ORD-001` and a fault with code `ORDER_NOT_FOUND` for missing IDs.
5. Validator catches at least three distinct invalid inputs; responses are schema-checked too.
6. Spring-WS client calls successfully and handles SOAP Faults; a client from another technology stack can read the WSDL.
7. Includes negative security tests per agreed policy, HTTP/TLS tests, and contract-change compatibility checks.

### Definition of Done: a "verified" service

Mark complete only with evidence for **all** of the following:

- **Contract:** XSD and WSDL are versioned, namespaces/bindings/operations match, and valid sample XMLs are archived alongside.
- **Execution:** server processes published requests, JAXB maps accurately, and responses pass schema validation.
- **Errors:** invalid inputs, business errors, and server errors produce consistent SOAP Faults without leaking internal details.
- **Security:** TLS and WS-Security/X.509 requirements (if in contract) are verified with both positive and negative tests; XML parsers are securely configured.
- **Interoperability:** at least one independent ecosystem client executes operations and interprets responses and faults.
- **Regression:** CI pipeline runs schema checks, endpoint/client tests, contract diffs, and archives results as evidence.

Upon completing these milestones, you will not only know how to write a SOAP method in Spring-WS, but also how to **design, protect, verify, and maintain a contract-first enterprise integration interface**.
