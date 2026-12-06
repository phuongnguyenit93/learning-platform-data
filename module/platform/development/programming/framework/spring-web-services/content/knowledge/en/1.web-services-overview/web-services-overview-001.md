# What is Spring Web Services and how does it solve SOAP integration?

## 1. Context: Why do enterprise systems still need SOAP?

Suppose an e-commerce platform needs to look up order statuses in a partner's ERP system. The ERP only exposes a SOAP service, requires sending XML matching an agreed structure, authenticates using certificates, and returns error codes following the SOAP Fault standard. Both sides implement their systems in different languages; the integration must remain stable across multiple upgrades.

Here, the problem is not simply sending an HTTP request. The system needs a **verifiable integration contract**, a mechanism to transform between XML and Java objects, a message reception point, error handling, security, and interoperability testing between parties.

**Spring Web Services (Spring-WS)** is a framework in the Spring ecosystem for building and consuming XML/SOAP-based web services. Spring-WS prioritizes the **contract-first** approach: defining the service's XML contract first, then implementing Java code according to that contract. The framework provides message dispatching to endpoints, XML mapping, a SOAP client, interceptors, testing utilities, and integration with WS-Security solutions.

After this lesson, you will be able to:

- Explain the roles of SOAP, XSD, WSDL, JAXB, and Spring-WS in an integration transaction.
- Identify the components that process a SOAP message from the client to the business service and back.
- Demonstrate the contract-first workflow with an order lookup service.
- Distinguish the responsibilities of the data contract, application logic, SOAP Faults, security, and interoperability testing.
- Decide when to use Spring-WS and what points to verify before integrating with a partner.

## 2. Where do SOAP, XSD, WSDL, and JAXB fit into the problem?

These concepts answer different questions:

| Component | Question it answers | Practical role |
|---|---|---|
| **SOAP** (Simple Object Access Protocol) | How are messages packaged and exchanged? | Defines the XML structure consisting of `Envelope`, optional `Header`, `Body`, and `Fault`; can travel over HTTP or other transports depending on the integration solution. |
| **XSD** (XML Schema Definition) | What structure and types constitute valid XML data? | Defines elements, data types, field order, required/optional constraints, and namespaces. |
| **WSDL** (Web Services Description Language) | Which operations, messages, and addresses does the service expose? | Describes operations, messages, bindings, protocols, and endpoints so consumers can program against the contract. |
| **JAXB** (Jakarta XML Binding in newer Jakarta stacks) | How is XML converted to Java objects and vice versa? | Unmarshals XML requests to Java; marshals Java responses to XML; typically uses classes generated from XSD. |
| **Spring-WS** | How does a Spring application implement and call SOAP? | Registers the SOAP servlet, resolves endpoints by payload, handles XML, interceptors, the SOAP client, and related integrations. |

### 2.1. Structure of a SOAP message

Illustrative SOAP 1.1 request:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/order/v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>PO-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

- `Envelope` is the outer wrapper of a SOAP message.
- `Header` is optional and typically carries metadata for routing, authentication, signatures, timestamps, or extension policies.
- `Body` carries the business request or response. In the example, the business payload is `GetOrderRequest`.
- `Fault` is the SOAP error-reporting structure, appearing inside `Body` when processing fails.

The namespace `http://schemas.xmlsoap.org/soap/envelope/` is the **SOAP 1.1** namespace. SOAP 1.2 uses `http://www.w3.org/2003/05/soap-envelope` and differs in fault structure as well as media type (typically `application/soap+xml` instead of `text/xml` in SOAP 1.1). Do not assume the two versions can be interchanged arbitrarily.

**Important note:** SOAP is a messaging protocol; WSDL is a service contract description. A SOAP service may have a WSDL, but you need to understand the message structure, data types, and endpoint publishing separately.

### 2.2. What does "Contract-first" mean?

With the contract-first approach, the integration team agrees on the **XML namespace, XSD, request/response structure, operations, Fault types, and binding** before implementing business logic. Java must adhere to the contract; changing class names, packages, or internal structures should not silently alter the XML that partners see.

This is especially useful when:

1. Client and server are implemented by two different organizations.
2. The contract needs to be reviewed, versioned, and validated using tools independent of Java.
3. XML data must interoperate with .NET systems, legacy Java, ESBs, or packaged software.
4. Security policies require XML signatures, tokens, timestamps, or certificates.

**Avoid a common misconception:** contract-first does not mean you always have to write the entire WSDL by hand. You can design the XSD first and let Spring-WS generate a WSDL 1.1 from the schema following naming conventions; you can also maintain a static WSDL as the canonical contract. In environments requiring strict control over operations, bindings, policies, and versioning, a reviewed static WSDL is the more predictable choice.

## 3. Which parts does Spring-WS solve?

Spring-WS focuses on **XML messages** and operates in a **payload-centric** manner: endpoints are usually selected by the root element of the payload (QName, consisting of namespace + local name), rather than by Java method name or REST path.

```mermaid
sequenceDiagram
    participant C as SOAP client / ERP
    participant S as MessageDispatcherServlet
    participant I as EndpointInterceptor
    participant E as @Endpoint
    participant B as Business service
    C->>S: SOAP Envelope (HTTP)
    S->>I: Parse message / validate
    I->>E: Valid XML payload
    E->>B: Business lookup
    B-->>E: Result or exception
    E-->>I: JAXB response / SOAP Fault
    I-->>S: SOAP response
    S-->>C: SOAP Envelope
```

Key building blocks:

| Component | Responsibility |
|---|---|
| `MessageDispatcherServlet` | Receives and dispatches SOAP messages into the Spring-WS processing pipeline; usually mapped under `/ws/*`. |
| `EndpointMapping` | Resolves the endpoint based on message information, commonly the QName of the payload element. |
| `@Endpoint`, `@PayloadRoot` | Declares the class that handles XML payloads and the corresponding operation. |
| `@RequestPayload`, `@ResponsePayload` | Binds the request/response payload to the endpoint's parameter and return value via the appropriate adapter/marshaller. |
| JAXB / `Jaxb2Marshaller` | Maps between XML and Java using classes corresponding to the schema. |
| `EndpointInterceptor` | Executes cross-cutting logic such as XML validation, security checks, auditing, or message observation. |
| `WebServiceTemplate` | Client-side API for sending SOAP requests, receiving SOAP responses, and mapping data. |
| `SoapFaultMappingExceptionResolver` | Helps map Java exceptions into controlled SOAP Faults. |

The components above serve the integration layer. Actual business logic should still reside in a separate service/domain layer, so that the endpoint only handles contract translation and call orchestration.

## 4. Contract-first example: building an order lookup service

Scenario: a partner sends `GetOrderRequest` containing an order ID. The system returns `GetOrderResponse` containing the order ID, status, and total amount. The contract namespace is `https://example.org/order/v1`. The snippets below illustrate Spring Boot using Spring-WS with the Jakarta library stack (for example, Spring Boot 3.x and Java 17+); when using another version, verify dependency compatibility and `jakarta.*`/`javax.*` JAXB packages.

### Step 1. Define the XSD first

Save at `src/main/resources/orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/order/v1"
           xmlns:tns="https://example.org/order/v1"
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
        <xs:element name="totalAmount" type="xs:decimal"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Key points to read in the XSD:

- `targetNamespace` is the identifier of the XML contract. Changing the namespace can prevent clients from recognizing the existing operation.
- `elementFormDefault="qualified"` places child elements in the XML content within the contract namespace.
- `xs:sequence` requires elements to appear in the exact declared order. XML containing all fields in the wrong order may still be invalid.
- `xs:decimal` for `totalAmount` supports decimal numbers per XML Schema; on the Java side it usually maps to `BigDecimal`.
- Elements are required by default (`minOccurs="1"`). When extending the contract, consider `minOccurs`, `maxOccurs`, and compatibility with existing clients.

In production, the contract also needs to specify order ID length, currency, status enums, versioning rules, and business error structures. Do not treat this illustrative schema as a complete contract for every ERP.

### Step 2. Add dependencies and generate JAXB classes

With Spring Boot, the foundational dependency can be declared as follows:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-web-services</artifactId>
</dependency>
```

Perform **JAXB class generation from XSD** using an XJC/JAXB plugin compatible with the project's JDK and Jakarta versions. The expected result is types such as `GetOrderRequest` and `GetOrderResponse` in an example package like `com.example.orders.schema`. Some code-generation configurations produce `JAXBElement<T>` instead of objects with `@XmlRootElement`; therefore, the client and endpoint must follow the exact generated code.

On modern JDKs, JAXB is no longer bundled in the JDK: the build configuration must include the appropriate JAXB API/runtime. Do not mix `javax.xml.bind`-based classes with a runtime expecting `jakarta.xml.bind`.

### Step 3. Publish the WSDL and register the SOAP servlet

Java configuration example:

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

@EnableWs
@Configuration
public class SoapWebServiceConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext applicationContext) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(applicationContext);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition = new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("https://example.org/order/v1");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
```

With the configuration above, Spring-WS can serve the WSDL at a path like `/ws/orders.wsdl` (depending on the context path and deployment setup). `DefaultWsdl11Definition` infers operations from request/response element names using common suffixes such as `Request` and `Response`; here the corresponding operation is `GetOrder`. If naming conventions, SOAPAction, binding, or contract policies do not match partner requirements, use an agreed static WSDL (for instance via `SimpleWsdl11Definition`) or configure WSDL generation appropriately.

`setTransformWsdlLocations(true)` can adjust the published address in the WSDL based on the incoming request. Behind a reverse proxy or API gateway, verify the public URL, HTTPS scheme, and forwarded headers; never assume the internal backend address is always right for clients.

### Step 4. Write the SOAP endpoint, separating business logic from protocol

```java
import com.example.orders.schema.GetOrderRequest;
import com.example.orders.schema.GetOrderResponse;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NAMESPACE = "https://example.org/order/v1";
    private final OrderQueryService orderQueryService;

    public OrderEndpoint(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @PayloadRoot(namespace = NAMESPACE, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        // OrderQueryService is the business service implemented by the application.
        Order order = orderQueryService.findById(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setStatus(order.status());
        response.setTotalAmount(order.totalAmount());
        return response;
    }
}
```

This snippet assumes the generated JAXB classes have getters/setters as shown and `Order` is an application domain type (with `id()`, `status()`, `totalAmount()`). If XJC generates `JAXBElement` or a different API, adjust the signature to match the generated classes.

Here, Spring-WS maps a payload with QName `{https://example.org/order/v1}GetOrderRequest` to the `getOrder` method. The Java method name is not part of the public contract; the QName and XML data are what clients rely on. Errors such as a non-existent order should be translated into deliberate SOAP Faults rather than leaking stack traces.

### Step 5. Verify actual SOAP request/response

Example request sent over HTTP:

```http
POST /ws HTTP/1.1
Host: integration.example.org
Content-Type: text/xml; charset=utf-8

<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="https://example.org/order/v1">
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>PO-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

The `SOAPAction` header may be required depending on the WSDL/binding and partner system; do not invent a value without checking the contract.

A successful response looks like:

```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="https://example.org/order/v1">
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:orderId>PO-1001</ord:orderId>
      <ord:status>PAID</ord:status>
      <ord:totalAmount>149.50</ord:totalAmount>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

When testing, compare the **namespace, element names, data order, data types, and SOAP version** against the contract rather than only checking whether HTTP returns 200.

## 5. Acting as a SOAP client with `WebServiceTemplate`

Spring-WS supports both the SOAP provider and consumer sides. When a partner only publishes a WSDL/XSD, the typical client workflow is: read the contract → generate JAXB classes → configure the marshaller and message sender → send requests → handle responses/Faults.

Example client configured with Spring:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrderSoapClientConfig {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.schema");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate orderWebServiceTemplate(
            Jaxb2Marshaller orderMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(orderMarshaller);
        template.setUnmarshaller(orderMarshaller);
        template.setDefaultUri("https://partner.example.org/ws");
        return template;
    }
}
```

Calling the service:

```java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("PO-1001");

GetOrderResponse response = (GetOrderResponse)
        orderWebServiceTemplate.marshalSendAndReceive(request);
```

For services that specify a SOAPAction in the WSDL, you can pass `new SoapActionCallback("...")` to the corresponding overload of `marshalSendAndReceive`. For JAXB types generated as `JAXBElement`, you need to send the appropriate root element using `ObjectFactory`.

**What the application must add before running in production:** environment-configured endpoints, HTTPS connections and truststore, connect/read timeouts, SOAP version selection, security, logging with sensitive-data masking, error classification, and a controlled retry policy. `WebServiceTemplate` handles the SOAP send/receive mechanics, but it does not decide those operational policies for you.

## 6. How does Spring-WS handle real-world integration concerns?

### 6.1. SOAP Fault: structured errors instead of arbitrary messages

SOAP Fault represents errors at the protocol level. SOAP 1.1 example for an invalid request:

```xml
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Invalid order identifier</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

In SOAP 1.1, the `Client` code usually indicates an error caused by the request, and `Server` indicates a processing-side error. SOAP 1.2 changes the corresponding code system, such as `Sender` and `Receiver`, and alters the fault structure as well. Applications should not craft raw XML Faults while ignoring the active SOAP version.

In Spring-WS, `SoapFaultMappingExceptionResolver` can map Java exceptions to faults with appropriate codes and reasons. For complex contracts, you can provide `detail` according to the XSD/WS policy required by the partner. A reference classification table:

| Event | Handling approach |
|---|---|
| XML violates schema or misses required fields | Fault reflecting an invalid request, accompanied by a business code if defined by the contract. |
| Order does not exist | Business Fault with a stable identifier or a dedicated business response, depending on contract design. |
| Temporary storage system failure | Server-side Fault; retry only when the operation is safe and policy allows. |
| Invalid authentication/signature | Reject the request without disclosing certificate details or secret data. |

Do not include stack traces, connection strings, or internal data in `faultstring`/`detail`. HTTP status has transport-level meaning, yet a SOAP client must still inspect the Fault structure; do not rely solely on status codes to infer success or failure.

### 6.2. Interceptors and XML validation

`EndpointInterceptor` executes around endpoint processing, making it suitable for cross-cutting concerns. `PayloadValidatingInterceptor` can validate request/response payloads against XSD:

- **Request validation** catches schema-invalid data before business logic is invoked.
- **Response validation** helps detect when the server accidentally returns XML that violates the contract.
- **Observability** logs correlation IDs, processing duration, and operation type, with sensitive content masked.
- **Security** enforces message-level security via the corresponding configuration.

XSD validation only proves that XML is structurally valid. Conditions such as "the order belongs to the right customer", "the code is locked", or "duplicate transaction" still need to be checked in the business service.

### 6.3. XML Security, WS-Security, and certificates

Three layers are often confused:

| Mechanism | Primary guarantee | Limits and conditions |
|---|---|---|
| **HTTPS/TLS** | Encrypts transport and authenticates the server via certificate. | Protects only the transport channel within a connection session; requires CA/truststore management and hostname verification. |
| **mTLS** | Authenticates both client and server with TLS certificates. | Primarily authenticates the two connection endpoints; does not replace XML signatures if the contract requires message-level security through intermediaries. |
| **WS-Security** | Message-level protection: UsernameToken, timestamp, XML signature, XML encryption depending on policy. | Both parties must agree on algorithms, token placement, certificates, validity periods, and verification policies. |

Spring-WS integrates WS-Security through the `spring-ws-security` module and the Apache WSS4J library stack; for example, `Wss4jSecurityInterceptor` to validate or attach security elements on SOAP messages. Configuration must follow the **partner's policy**, such as signing the `Body`, using X.509 certificates, or requiring a timestamp or UsernameToken; do not assume adding a UsernameToken satisfies every WS-Security standard.

Regarding certificates, distinguish a **keystore** (your own private key and certificate) from a **truststore** (trusted certificates/CAs). When rotating certificates, plan the rollout, cutover timing, and simultaneous compatibility between client and server.

Other important measures:

- Disable unnecessary external entities/DTD processing and configure XML parsers safely to mitigate XXE and entity expansion risks.
- Limit message size, timeouts, concurrency, and XML processing resources.
- Validate timestamps, clock skew, and replay protection when policy requires; do not treat a valid signature as sufficient for unlimited replays.
- Avoid logging plain-text passwords, private keys, raw SOAP headers, or customer data.
- Prefer maintained cryptographic algorithms and libraries, and verify compatibility with the WSS4J and Spring-WS versions in use.

### 6.4. Contract versioning and partner compatibility

A small Java change can still break XML compatibility. For example, renaming `GetOrderRequest` to `FetchOrderRequest` or changing namespace `/v1` to `/v2` changes the QName recognized by the endpoint and client.

When modifying a contract, check:

1. **XSD structure:** changes to `xs:sequence` order, data types, min/max occurrences, enums, required fields, or nillable fields.
2. **WSDL:** operations, bindings, SOAPAction, endpoint addresses, and message parts.
3. **Fault:** error codes and `detail` elements that clients handle.
4. **Security:** certificates, policies, algorithms, SOAP headers, timestamps.
5. **Deployment:** proxies, context paths, SOAP 1.1/1.2, and test environments.

For breaking changes, you can publish a new namespace/endpoint version and keep the old contract active during a transition period. Do not automatically assume "adding a field" is always backward compatible: clients with strict XSD validation or code generated from the old schema may still reject unknown elements.

### 6.5. Performance, idempotency, and observability

SOAP/XML typically incurs higher parsing, validation, marshalling/unmarshalling, and signature-processing overhead than simple JSON communication. Under high load, measure per-step latency, payload size, Fault counts, partner timeouts, and thread pool/connection saturation.

For read operations like `GetOrder`, retrying may be appropriate after a transient connection error. For write operations like `CreatePayment`, blind retries can create duplicate transactions; you need a business key/idempotency key or reconciliation mechanism specified by the contract. Never treat "SOAP over HTTP" as an exactly-once processing guarantee.

## 7. Testing against the contract, not just Java methods

A test calling `orderEndpoint.getOrder(...)` directly can prove business logic works, yet fails to verify actual SOAP processing. Spring-WS provides the `spring-ws-test` module with utilities such as `MockWebServiceClient` for endpoints and `MockWebServiceServer` for SOAP clients.

Test layers should include:

| Test layer | Examples to verify |
|---|---|
| **Schema validation** | Requests/responses match the XSD; wrong namespace, missing `orderId`, wrong order, or invalid types are detected. |
| **Endpoint integration** | The envelope passes through `MessageDispatcherServlet` to the right `@PayloadRoot`; the response has the right QName/payload. |
| **SOAP client contract** | `WebServiceTemplate` sends the right SOAPAction/binding, unmarshals valid responses, and handles Faults and timeouts properly. |
| **Negative tests** | Malformed XML, business errors, internal exceptions, invalid certificates or signatures, duplicate requests. |
| **Interoperability** | Clients from other technologies can read the WSDL, generate code successfully, and exchange the same XML with the server. |
| **Security & operations** | TLS/mTLS, truststore, WS-Security policy, certificate rotation, message size limits, and safe logging. |

**Practical approach:** prepare canonical XML request/response pairs (golden samples) accepted by the partner; run schema validation and actual SOAP tests. Compare based on XML structure and namespaces rather than raw byte strings, since namespace prefixes (`ord` vs. `ns2`) and whitespace may differ while semantics remain identical.

Example minimal test suite for `GetOrder`:

1. `PO-1001` exists → `GetOrderResponse` with `status=PAID` and exact total amount.
2. Missing `orderId` → rejected according to the specified validation/Fault rules.
3. Request with namespace `https://example.org/order/v2` → does not match the v1 endpoint if v2 is not configured.
4. Non-existent order → stable Fault code or business response per the contract.
5. Expired certificate or invalid signature → rejected according to security policy.

## 8. When to choose Spring-WS over other integration approaches?

| Criterion | Spring-WS / SOAP | REST with JSON (for comparison) |
|---|---|---|
| Contract | XSD/WSDL explicitly defines XML structure, operations, and bindings. | Often uses OpenAPI/JSON Schema; contracts may be enforced strictly or flexibly depending on the project. |
| Communication style | Message-centric with SOAP Envelope/Header/Body; supports the WS-* ecosystem. | HTTP resource-oriented; easy to use for web/mobile and public services. |
| Security | TLS and optional message-level WS-Security. | Typically uses TLS, OAuth 2.0/OIDC, tokens, and other application-layer mechanisms. |
| Interoperability | Suitable when a partner already publishes a WSDL and requires SOAP/WS-Security. | Suitable when parties control the HTTP/JSON contract and want to reduce XML complexity. |
| Implementation cost | Requires managing namespaces, schemas, bindings, JAXB, and SOAP policies. | Usually lighter for routine CRUD, though still requiring versioning, security, and contract tests. |

**Prefer Spring-WS** when you must communicate with existing SOAP systems, comply with mandatory WSDL/XSD contracts, share contracts across multiple platforms, or require WS-Security per partner requirements. **Do not force SOAP** on new systems that only need simple JSON communication and have no SOAP constraints; the choice should be driven by the actual contract and integration ecosystem.

Spring-WS also differs from a pure JAX-WS approach: Spring-WS is built around XML messages and Spring components with payload-based endpoints; JAX-WS provides its own SOAP service model based on JAX-WS APIs/annotations. Both can support certain SOAP scenarios; the decision also depends on your existing stack and partner requirements.

## 9. Common pitfalls when getting started

| Symptom | Common cause | Where to check |
|---|---|---|
| Cannot invoke operation despite correct URL | `@PayloadRoot` has wrong namespace/localPart. | Inspect the actual QName in the SOAP Body and the XSD/WSDL. |
| XML looks right but JAXB unmarshal fails | Classes generated from XSD differ in namespace, element order, `JAXBElement`, or `javax/jakarta` version. | Compare XSD, generated code, JAXB runtime, and golden XML. |
| Client downloads WSDL but calls the wrong address | Address in WSDL points to backend HTTP or wrong context path behind a proxy. | Check public URL, forwarded headers, and WSDL location transformation. |
| HTTP 500 with unclear error | Server returned a SOAP Fault or infrastructure error. | Read the Fault safely, distinguishing business, validation, and transport errors. |
| Integration works in test but fails in production | Differences in certificates, TLS policy, SOAPAction, SOAP version, or timezone. | Diff configurations between environments and test with the partner's actual client. |
| Retries create duplicate records | Write operation lacks an idempotency mechanism. | Design a business key and retry/reconciliation policy. |
| One side makes a "minor schema upgrade" and breaks the other | XML/WSDL change was not tested for backward compatibility. | Version contracts and run consumer interoperability tests before rollout. |

## 10. Workflow for deploying SOAP integration in enterprise environments

A verifiable step-by-step workflow:

1. **Receive the contract from the partner:** store the XSD/WSDL and documentation on SOAP version, binding, SOAPAction, faults, authentication, and signature policy.
2. **Confirm sample messages:** agree on request/response/Fault payloads with exact namespaces; validate against the schema.
3. **Design contract-first:** if acting as server, finalize XSD/WSDL before writing endpoints; track versions in source control.
4. **Generate JAXB and implement:** decouple endpoint/client adapters from business services; apply appropriate Spring-WS configuration.
5. **Add security and operational safeguards:** XML validation, TLS/mTLS/WS-Security, timeouts, safe logging, resource limits, and Fault monitoring.
6. **Run interoperability testing:** test both success and failure cases against WSDL/XSD, golden XMLs, and real clients; verify certificate rotation.
7. **Roll out with control:** version explicitly, monitor error rates/latency, and prepare a fallback plan if partners are incompatible.

### Self-check questions

1. Why does renaming the Java method `getOrder` usually leave the SOAP contract unchanged, whereas changing `localPart` on `@PayloadRoot` can break clients?
2. Why is testing only the `OrderQueryService` class insufficient to guarantee that the SOAP integration with the ERP works?
3. HTTPS is enabled, yet the partner still requires XML signatures and timestamps. How do the two mechanisms protect different scopes?
4. If you add a required element to `GetOrderRequest`, what could happen to clients generated from the old XSD?
5. When a `CreatePayment` request times out, what conditions are required before automatically retrying?

### Suggested hands-on exercise

Extend `orders.xsd` with a `currency` field restricted to the set of currency codes supported by the system. Then regenerate JAXB classes, update `OrderEndpoint`, write sample XML requests/responses, and create one valid payload test and two failure tests (missing `currency`; wrong namespace). Finally, try using a standalone SOAP client to read `orders.wsdl` and call the service. If legacy clients exist, evaluate the compatibility impact before making `currency` a required field.

---

**Takeaway:** Spring-WS solves the SOAP integration layer using a contract-first approach: **XSD/WSDL defines what both systems commit to exchanging; Spring-WS receives and sends messages; JAXB maps XML; endpoints connect to business logic; and Faults, interceptors, WS-Security, and testing ensure the contract operates reliably in enterprise environments.**
