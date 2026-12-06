# Adding a New Contract Version and Verifying Legacy Clients Still Work

## Practice Objectives

In enterprise systems using **Spring Web Services (Spring-WS)**, a SOAP service often serves multiple independently developed and deployed applications. When adding new data fields or workflows, the development team must prove that **clients released against the old contract can still call the upgraded service** without regenerating JAXB classes or updating client applications.

This lab belongs to the **Integrated Practice** chapter, combining **contract-first** design, XSD/WSDL, JAXB mapping, Spring-WS endpoints, SOAP clients, SOAP Faults, interceptors, and integration testing. After this lesson, learners will be able to:

1. Identify which parts of an XSD, WSDL, and service behavior form the client-facing contract.
2. Add a v2 contract alongside v1 without breaking existing client paths.
3. Organize namespaces, endpoints, and JAXB code so the two versions neither overwrite nor misroute each other's messages.
4. Use a **v1 client binary/code frozen prior to the upgrade** to verify backward compatibility over real HTTP/SOAP.
5. Build a test matrix and acceptance criteria clear enough for CI/CD integration.

> **Scope note:** examples use SOAP 1.1, Spring-WS, and Java. Namespace URIs, paths, and domain classes are illustrative; in production, reconcile against the WSDLs already published to partners. If a system already has a published v1 WSDL, preserve that contract rather than replacing it with the sample v1 WSDL shown here.

## 1. Problem Statement: Extending a Customer Lookup API

Suppose a service already provides the **GetCustomer** operation: the client sends a customer ID, and the server returns the ID and display name. A partner generated a Java/JAXB client from the v1 WSDL and is running stably in production. A new requirement asks to add **requestId** for transaction tracing and **loyaltyTier** in the response.

We choose a **side-by-side contract** strategy distinguished by XML namespace:

| Component | Published v1 Contract | Added v2 Contract |
|---|---|---|
| Namespace | urn:example:customer:v1 | urn:example:customer:v2 |
| Request | customerId | customerId, requestId (optional) |
| Response | customerId, displayName | customerId, displayName, loyaltyTier (optional) |
| WSDL document | /ws/customer-v1.wsdl | /ws/customer-v2.wsdl |
| SOAP endpoint address | /ws | /ws |
| JAXB classes | Dedicated v1 package | Dedicated v2 package |
| Verification target | Frozen v1 client | Newly generated v2 client |

In this example, both contracts share the HTTP endpoint **/ws**, while Spring-WS routes by **the QName of the root element inside the SOAP Body** (namespace plus element name). This is one valid design choice; if an existing system defines distinct endpoint URLs, `SOAPAction` values, or WS-Addressing configurations, preserve the published v1 values.

**Most critical success criterion:** a previously compiled v1 client still sends requests under the v1 namespace and receives responses containing only fields from the v1 contract. Merely confirming that a new client can read v2 fields does not prove backward compatibility.

## 2. Defining Compatibility Boundaries Before Editing

Compatibility does not depend solely on whether Java compiles. A change can break old clients across several layers:

| Change | Risk to v1 Clients |
|---|---|
| Removing/renaming elements or changing namespace | Legacy JAXB can no longer recognize the XML |
| Adding a mandatory element to the v1 request | Legacy clients cannot produce valid requests |
| Inserting a new field into the v1 response | Legacy clients may reject the XML if XSD validation or strict parsing is enabled |
| Reordering fields inside xs:sequence | Legacy messages may fail schema validation |
| Changing SOAPAction, binding, or SOAP 1.1 to 1.2 | Clients may hit routing or message-processing failures |
| Changing URL, service/port QName, or auth mechanism | Clients may fail to connect or authenticate |
| Changing error codes, SOAP Faults, or field semantics | Clients still parse XML yet misbehave in business logic |

**Rule of thumb:** once v1 is published, treat element QNames, v1 XSD, WSDL/binding details, the URL clients actually call, security policies, and business semantics as a compatibility commitment. Making a new field **minOccurs="0"** can help in certain incremental extensions, yet it does not automatically guarantee all legacy clients accept responses carrying new fields.

Before starting v2, archive a verification baseline containing the v1 WSDL and all imported/included XSDs, a valid v1 SOAP request/response pair, client generation instructions, connection parameters, and live test output from the v1 client against the current server. Keep the client code generated from this WSDL in a separate module or test fixture; **never regenerate the v1 client from new sources during compatibility testing**.

## 3. Designing v1 and v2 XSDs

### 3.1. Freezing the v1 Schema

The snippet below illustrates the shape of the already-published v1 XSD, not an instruction to alter an existing live schema:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:customer:v1"
    xmlns:tns="urn:example:customer:v1"
    elementFormDefault="qualified">

  <xs:element name="GetCustomerRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="customerId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetCustomerResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="customerId" type="xs:string"/>
        <xs:element name="displayName" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

Assume the published file is **xsd/customer-v1.xsd**. After the upgrade, keep this schema untouched, including its namespace, element names, data types, `xs:sequence` order, and `minOccurs`/`maxOccurs` constraints.

### 3.2. Creating a New Schema for v2

Create **xsd/customer-v2.xsd** with a new namespace. Preserve the semantics of legacy fields, append new fields at the end of each sequence, and allow omitting them when unused:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:customer:v2"
    xmlns:tns="urn:example:customer:v2"
    elementFormDefault="qualified">

  <xs:element name="GetCustomerRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="customerId" type="xs:string"/>
        <xs:element name="requestId" type="xs:string"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetCustomerResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="customerId" type="xs:string"/>
        <xs:element name="displayName" type="xs:string"/>
        <xs:element name="loyaltyTier" type="xs:string"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

The root elements in this example use **anonymous complex types**, so standard JAXB/XJC tooling generates root classes that can be marshalled/unmarshalled directly. If your project's schema defines global elements referencing named complex types, JAXB may emit **JAXBElement** and **ObjectFactory**; adjust endpoint and client signatures to match the actual generated classes.

**Note:** `minOccurs="0"` only allows *omitting* fields within v2. A v1 client keeps working because the server continues to honor the **intact v1 contract**, not because v2 has optional fields.

## 4. Publishing Two WSDLs and Separating JAXB Code

In Spring-WS, **DefaultWsdl11Definition** can publish a WSDL from an XSD. The minimal configuration below assumes the application does not register **MessageDispatcherServlet** elsewhere:

~~~java
@Configuration
@EnableWs
public class CustomerWsConfiguration {
    private static final String V1_NS = "urn:example:customer:v1";
    private static final String V2_NS = "urn:example:customer:v2";

    @Bean
    ServletRegistrationBean<MessageDispatcherServlet> messageDispatcherServlet(
            ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean("customerV1Schema")
    XsdSchema customerV1Schema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/customer-v1.xsd"));
    }

    @Bean("customerV2Schema")
    XsdSchema customerV2Schema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/customer-v2.xsd"));
    }

    @Bean(name = "customer-v1")
    DefaultWsdl11Definition customerV1Wsdl(
            @Qualifier("customerV1Schema") XsdSchema schema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("CustomerPortV1");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace(V1_NS);
        wsdl.setSchema(schema);
        return wsdl;
    }

    @Bean(name = "customer-v2")
    DefaultWsdl11Definition customerV2Wsdl(
            @Qualifier("customerV2Schema") XsdSchema schema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("CustomerPortV2");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace(V2_NS);
        wsdl.setSchema(schema);
        return wsdl;
    }
}
~~~

Imports from Spring Framework, Spring Boot, and Spring-WS are omitted to highlight the mechanism. In projects using Spring Boot's servlet auto-configuration, reuse the existing setup to avoid registering two servlets. With the configuration above, the WSDLs are typically reachable at **/ws/customer-v1.wsdl** and **/ws/customer-v2.wsdl**.

If the v1 WSDL is currently served as a **static WSDL** or has customized bindings, SOAPAction values, service/port names, addresses, or policies, keep that v1 artifact and publication mechanism untouched and add only the corresponding v2 publication. Regenerating the v1 WSDL with new settings can unintentionally alter the contract even when the XSD is unchanged.

JAXB code generation must use **two separate source configs and target packages**, for example:

| Codegen Input | Output Package |
|---|---|
| customer-v1.xsd | com.example.soap.v1 |
| customer-v2.xsd | com.example.soap.v2 |

Never generate v2 into the v1 package because both schemas declare **GetCustomerRequest** and **GetCustomerResponse**. For compatibility testing, keep a separate legacy client artifact (for example in package **legacy.v1**) generated from the v1 WSDL before modifying the server; that provides verification independent of the new code.

## 5. Building an Endpoint Serving Both Versions Concurrently

Spring-WS selects handler methods using **@PayloadRoot**. Two methods sharing the same localPart remain distinct because of their namespaces:

~~~java
@Endpoint
public class CustomerEndpoint {
    private static final String V1_NS = "urn:example:customer:v1";
    private static final String V2_NS = "urn:example:customer:v2";

    private final CustomerRepository repository;

    public CustomerEndpoint(CustomerRepository repository) {
        this.repository = repository;
    }

    @PayloadRoot(namespace = V1_NS, localPart = "GetCustomerRequest")
    @ResponsePayload
    public com.example.soap.v1.GetCustomerResponse getCustomerV1(
            @RequestPayload com.example.soap.v1.GetCustomerRequest request) {
        Customer customer = repository.findById(request.getCustomerId());

        var response = new com.example.soap.v1.GetCustomerResponse();
        response.setCustomerId(customer.id());
        response.setDisplayName(customer.displayName());
        return response;
    }

    @PayloadRoot(namespace = V2_NS, localPart = "GetCustomerRequest")
    @ResponsePayload
    public com.example.soap.v2.GetCustomerResponse getCustomerV2(
            @RequestPayload com.example.soap.v2.GetCustomerRequest request) {
        Customer customer = repository.findById(request.getCustomerId());

        var response = new com.example.soap.v2.GetCustomerResponse();
        response.setCustomerId(customer.id());
        response.setDisplayName(customer.displayName());
        response.setLoyaltyTier(customer.loyaltyTier());
        // requestId can be recorded in correlation logs per system policy.
        return response;
    }
}

// Example shared domain model for both versions:
record Customer(String id, String displayName, String loyaltyTier) {}
interface CustomerRepository {
    Customer findById(String customerId);
}
~~~

This snippet assumes the application provides a CustomerRepository bean and configures JAXB marshalling/unmarshalling for both namespaces; package names must match actual XJC output.

Both endpoints share the business layer, yet **each version constructs its response from its own JAXB classes**. Therefore, v1 responses never contain loyaltyTier, whereas v2 responses can include it. Never return a v2 object directly and hope legacy JAXB ignores the extra XML elements.

When using a schema-validating interceptor, ensure v1 messages validate against the v1 schema and v2 messages validate against the v2 schema. If a single interceptor validates every request against the v1 XSD, v2 requests will be rejected even when the v2 endpoint is registered. Route validation by version or load a combined/schema-set configuration according to your project's design.

## 6. Testing with Live SOAP Requests and Responses

### 6.1. Legacy Client Request

A v1 client continues sending a root element in the v1 namespace:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:c="urn:example:customer:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <c:GetCustomerRequest>
      <c:customerId>C-001</c:customerId>
    </c:GetCustomerRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

The response received by the v1 client must continue matching the v1 schema:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:c="urn:example:customer:v1">
  <soapenv:Body>
    <c:GetCustomerResponse>
      <c:customerId>C-001</c:customerId>
      <c:displayName>An Nguyen</c:displayName>
    </c:GetCustomerResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

### 6.2. New Client Request

A v2 client uses the new namespace and may supply requestId:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:c="urn:example:customer:v2">
  <soapenv:Body>
    <c:GetCustomerRequest>
      <c:customerId>C-001</c:customerId>
      <c:requestId>REQ-2026-001</c:requestId>
    </c:GetCustomerRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

The v2 response may include loyaltyTier:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:c="urn:example:customer:v2">
  <soapenv:Body>
    <c:GetCustomerResponse>
      <c:customerId>C-001</c:customerId>
      <c:displayName>An Nguyen</c:displayName>
      <c:loyaltyTier>GOLD</c:loyaltyTier>
    </c:GetCustomerResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

In this example, Spring-WS routes solely on the Body. If live integration clients require `SOAPAction`, WS-Addressing, security tokens, or digital signatures, include those headers in the test fixtures rather than comparing only the SOAP Body.

## 7. Writing Tests Proving the v1 Client Still Works

### 7.1. The Decisive Check: Running the Frozen v1 Client/Binary

A test that constructs requests using `com.example.soap.v1` classes freshly generated from current sources can miss compatibility regressions if both server and client accidentally shifted together. Use the **legacy.v1** artifact compiled before v2 development began and execute tests over HTTP against the upgraded server.

JUnit 5 and Spring Boot 3 example (assuming test record **C-001** exists):

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CustomerContractCompatibilityIT {

    @LocalServerPort
    private int port;

    private WebServiceTemplate templateFor(Class<?>... boundTypes)
            throws Exception {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setClassesToBeBound(boundTypes);
        marshaller.afterPropertiesSet();

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        return template;
    }

    @Test
    void frozenV1ClientStillWorksAfterServerUpgrade() throws Exception {
        WebServiceTemplate client = templateFor(
            legacy.v1.GetCustomerRequest.class,
            legacy.v1.GetCustomerResponse.class);

        var request = new legacy.v1.GetCustomerRequest();
        request.setCustomerId("C-001");

        Object raw = client.marshalSendAndReceive(
            "http://localhost:" + port + "/ws", request);

        var response = assertInstanceOf(
            legacy.v1.GetCustomerResponse.class, raw);
        assertEquals("C-001", response.getCustomerId());
        assertEquals("An Nguyen", response.getDisplayName());
    }

    @Test
    void newV2ClientReceivesNewField() throws Exception {
        WebServiceTemplate client = templateFor(
            com.example.soap.v2.GetCustomerRequest.class,
            com.example.soap.v2.GetCustomerResponse.class);

        var request = new com.example.soap.v2.GetCustomerRequest();
        request.setCustomerId("C-001");
        request.setRequestId("REQ-2026-001");

        Object raw = client.marshalSendAndReceive(
            "http://localhost:" + port + "/ws", request);

        var response = assertInstanceOf(
            com.example.soap.v2.GetCustomerResponse.class, raw);
        assertEquals("C-001", response.getCustomerId());
        assertEquals("GOLD", response.getLoyaltyTier());
    }
}
~~~

Imports are omitted. Use **org.springframework.boot.test.web.server.LocalServerPort** on Spring Boot 3; adjust package/imports if your project targets another version. When real schemas cause JAXB to generate JAXBElement instead of `@XmlRootElement`, use `ObjectFactory` to wrap requests and unwrap responses. The `legacy.v1` artifact must be generated from the **archived original v1 WSDL**, completely independent of v2 code generation.

If binary compatibility is the goal, also run the **pre-upgrade built v1 client application** against its original classpath without rebuilding; recompiling old source still cannot catch all binary-level or runtime configuration incompatibilities.

### 7.2. Checking WSDL/Schemas and Negative Cases

Pair the client tests above with XML contract checks:

- **v1 WSDL:** diff against the saved original for service, port, portType, operation, message, binding QNames, `SOAPAction`, location URI, and XSD imports. If dynamic WSDLs rewrite the host per environment, normalize only the host before diffing; never ignore actual contract changes.
- **v1 XSD:** confirm QNames, types, cardinalities, and element order are unchanged; validate sample v1 requests and responses against the v1 schema.
- **v2 XSD:** validate v2 requests both with and without `requestId`; validate v2 responses both with and without `loyaltyTier`.
- **v1 Client:** call through real transport and middleware (proxies, authentication, WS-Security if enabled); confirm business data and critical SOAP Faults retain their original semantics.
- **v2 Client:** confirm new fields marshal/unmarshal cleanly and shared fields stay consistent with v1.
- **Error messages:** send a root element with an undeclared namespace or schema-invalid payload, verifying the service returns a controlled error rather than misrouting. A SOAP Fault is emitted only when the application/interceptor is configured to handle that failure mode; never assume every failure automatically produces a SOAP Fault.

You can use **MockWebServiceClient** to test Spring-WS mapping and validation, while keeping HTTP tests against the real v1 client. Mock tests alone cannot prove the WSDL is published at the right URL, nor that transport, certificates, or WS-Security settings remain compatible.

### 7.3. Minimum Test Matrix

| Case | Client and Payload | Expected Result |
|---|---|---|
| C1 | Frozen v1 client → upgraded server, v1 namespace | PASS; response conforms to v1 XSD, no client library change required |
| C2 | v2 client → upgraded server, v2 namespace | PASS; reads `loyaltyTier` |
| C3 | v2 client omits `requestId` | PASS per v2 XSD; `requestId` is optional |
| C4 | v1 request missing `customerId` | Rejected by v1 schema validation |
| C5 | Request with unsupported namespace | Not misrouted to v1/v2 endpoints; consistent error response |
| C6 | v1 client with strict XSD validation on v1 response | PASS; response contains no leaked v2 fields |
| C7 | v1 client using pre-upgrade auth/WS-Security setup | PASS; signatures, tokens, certificates, and policies remain compatible |
| C8 | v1 WSDL and v1 XSD before/after upgrade | Zero contract-breaking changes |

If the service exposes multiple operations or serves multiple partners, expand the matrix to cover **every v1 operation** and at least one representative fixture per client, including business fault cases. One passing `GetCustomer` test does not cover the whole contract.

## 8. Troubleshooting Common Parallel-Deployment Failures

| Symptom | Possible Cause | How to Diagnose |
|---|---|---|
| v1 client fails unmarshalling after upgrade | Server returns v2 response for v1 request; QName/schema changed | Capture the SOAP Body and check namespace and v1 XSD |
| Endpoint-not-found error | Wrong namespace/localPart in `@PayloadRoot`; misconfigured interceptor | Log the actual payload QName and inspect mappings |
| v2 client hits endpoint but fails validation | XSD interceptor is configured only with v1 | Verify per-version schema selection |
| JAXB classes collide or overwrite each other | Same package/output directory for v1 and v2 | Separate codegen tasks and target packages |
| `/ws/customer-v1.wsdl` changed after upgrade | v1 WSDL accidentally regenerated with new ports/bindings | Diff against the frozen v1 WSDL snapshot |
| SOAP Body is valid yet legacy client still fails | `SOAPAction`, auth, WS-Security, certificate, or HTTP endpoint changed | Test over live connection and compare headers/policies |
| Client parses XML yet receives wrong business data | Inconsistent business rules between v1 and v2 | Compare domain invariants and run boundary data tests |

If XML messages are signed via WS-Security, verify live signatures, namespaces, accepted algorithms, timestamps, and certificate chains. Altering Body structure or policies can break signature verification even when a new schema is valid. For SOAP Faults, preserve the fault codes/details that legacy clients rely on, or add explicit compatibility mappings.

## 9. Release Process and Acceptance Criteria

Follow this sequence for a contract-first change:

1. **Capture v1 baseline:** archive the v1 WSDL/XSD, sample requests/responses, and a working v1 client; record endpoint URLs, `SOAPAction`, and security policies.
2. **Add v2 independently:** create v2 XSD/WSDL, a new JAXB package, and QName-based endpoint mappings; leave v1 serving configuration untouched.
3. **Run local tests:** validate XSDs, test endpoints, and run the frozen v1 client against the upgraded server before sharing v2 with partners.
4. **Verify in integration environment:** validate published URLs, proxies, authentication, SOAP Faults, logging, and WS-Security in a production-like setup.
5. **Deploy and monitor:** track v1/v2 traffic, SOAP Fault rates, unmarshalling errors, latency, and legacy client health. Schedule v1 retirement only after explicit migration agreements with every partner.

An upgrade is **accepted** only when all of the following hold:

- v1 WSDL/XSD and all partner-committed connection attributes remain compatible.
- Legacy v1 client/binary calls the upgraded server over the real transport, receives valid v1 responses, and handles errors identically.
- v2 clients can use the new extensions without affecting v1 routing, validation, or security.
- Test matrix C1–C8 passes and is automated in the project's CI pipeline.
- Rollback to the prior deployment or disabling the v2 endpoint is possible without modifying v1 clients.

**Extension exercise:** add an update-customer operation to both WSDLs while keeping v1 SOAP Fault policies stable, then run the same matrix using a v1 client generated before adding the new operation. Intentionally alter the v1 namespace or add a required field to the v1 request to see which tests catch the regression, then restore the contract and confirm all tests pass again.
