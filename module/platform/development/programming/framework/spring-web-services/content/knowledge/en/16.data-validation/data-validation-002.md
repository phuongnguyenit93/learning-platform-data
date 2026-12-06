# PayloadValidatingInterceptor and Validation Schema Configuration

## 1. Why Does Contract-First SOAP Need Payload Validation?

A **Spring Web Services (Spring-WS)** service can receive a SOAP Envelope that is completely valid XML syntax and routes to the right operation via `@PayloadRoot`, yet the request content still **fails to conform to the published XSD**. For example, a client sends `GetOrderRequest` missing `orderId`, uses the wrong namespace, places elements in the wrong order, or passes a negative number into a quantity field that only permits positive integers.

In the **contract-first** model, the XSD/WSDL is the data exchange contract between systems. Payload validation catches contract deviations **before business logic consumes the data** and, when configured, catches server-generated responses that violate the schema before sending them to partners.

Spring-WS provides **`PayloadValidatingInterceptor`**, an interceptor that uses an **XML Schema (XSD)** to validate the XML payload. It is a component of the SOAP message processing chain, not a Bean Validation annotation on a Java DTO.

This lesson belongs to the **Data Validation** chapter and covers:

- Understanding the scope of `PayloadValidatingInterceptor` and its place in the server pipeline.
- Creating an XSD for request/response and registering `XsdSchema`.
- Enabling validation with `WsConfigurer` and `@EnableWs`.
- Distinguishing `validateRequest` from `validateResponse`.
- Handling multiple schemas, namespaces, imports/includes, and contract versioning.
- Classifying XSD errors, SOAP Faults, endpoint mapping, HTTP/TLS, and WS-Security.
- Writing integration tests sufficient to prove **validation actually executes**, not merely that a WSDL exists.

**End goal:** contract-valid SOAP requests are processed; schema-invalid requests never enter business logic along the success path; errors are interpreted at the right layer without leaking sensitive information or breaking client compatibility.

## 2. Where Does Validation Sit in the Spring-WS Architecture?

~~~mermaid
flowchart TD
    A["SOAP client"] --> B["HTTP(S), reverse proxy, TLS"]
    B --> C["MessageDispatcherServlet"]
    C --> D["WebServiceMessageFactory reads SOAP XML"]
    D --> E["MessageDispatcher / EndpointMapping"]
    E --> F["EndpointInterceptor chain"]
    F --> G{"Payload matches XSD?"}
    G -->|"No"| H["Stop processing / return configured error"]
    G -->|"Yes"| I["EndpointAdapter + @Endpoint"]
    I --> J["Create response SOAP payload"]
    J --> K{"Response validation enabled?"}
    K -->|"Yes"| L["Validate response against XSD"]
    K -->|"No"| M["Send response"]
    L --> M
    L -->|"Invalid"| N["Handle response error per policy"]
~~~

This is a **high-level diagram**, not an exhaustive specification of the exact ordering of every mapping, interceptor, resolver, and SOAP Fault. In Spring-WS, endpoint interceptors are attached to the endpoint selected by the mapping configuration; therefore, distinguish errors occurring **before mapping** from errors checked by interceptors **after an endpoint is selected**.

| Layer | Primary Check | Example Errors |
| --- | --- | --- |
| DNS/TCP/TLS/HTTP | Address, connection, certificates, method, Content-Type | 404, 415, TLS handshake failure |
| SOAP parser / message factory | Well-formed XML and SOAP Envelope by version | XML syntax error, `VersionMismatch` |
| Endpoint mapping | Root payload QName or SOAP action | No handler found for a new namespace |
| **`PayloadValidatingInterceptor`** | **Payload conforms to configured XSD** | Missing required element, wrong numeric type, wrong order |
| JAXB binding | XML ↔ Java classes | Unable to marshal/unmarshal type or root |
| Business validation | Business rules and operation permissions | Order does not exist, cancellation not permitted |
| WS-Security | Signature, token, timestamp, and policy | Invalid signature, expired token |

**Do not collapse these layers into a single "validation" bucket.** A valid XSD does not prove the caller is authorized, the signature is valid, the order ID exists, or the data is safe for all subsequent processing.

### 2.1. `@PayloadRoot` Does Not Replace XSD Validation

Suppose an endpoint is annotated with:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "GetOrderRequest"
)
~~~

Spring-WS can pick the right method when the SOAP Body contains `{urn:example:orders:v1}GetOrderRequest`. However, that selection **does not guarantee** the child element `orderId` exists, has the right type, appears in the right order, or satisfies `xs:pattern` rules.

In particular, when the root QName is completely wrong, no endpoint may be found **before the endpoint's validation interceptor is ever called**. Therefore, tests must distinguish **endpoint mapping errors** from **structural payload errors inside a recognized root**.

## 3. Sample XSD: Defining Verifiable Validity Conditions

Let us design a minimal order contract at:

`src/main/resources/xsd/orders.xsd`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="8"/>
            <xs:maxLength value="16"/>
            <xs:pattern value="ORD-[0-9]{4,12}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="FOUND"/>
            <xs:enumeration value="NOT_FOUND"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId"
                            type="tns:OrderIdType"/>
                <xs:element name="includeItems"
                            type="xs:boolean"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status"
                            type="tns:OrderStatusType"/>
                <xs:element name="itemCount"
                            type="xs:nonNegativeInteger"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Contract analysis:

| Declaration | Validation Meaning |
| --- | --- |
| `targetNamespace="urn:example:orders:v1"` | Global elements `GetOrderRequest`/`GetOrderResponse` belong to this namespace |
| `elementFormDefault="qualified"` | Local elements `orderId`, `includeItems`, `status`, `itemCount` must also belong to the corresponding namespace |
| `xs:sequence` | Child element order is fixed and cannot be arbitrarily swapped |
| `orderId: minLength/maxLength/pattern` | Code must follow `ORD-` and 4–12 digits, totaling 8–16 characters |
| `includeItems: xs:boolean, minOccurs=0` | Optional; if present, must have a valid boolean lexical value such as `true`/`false`/`1`/`0` |
| `status: xs:enumeration` | Only `FOUND` or `NOT_FOUND` is accepted |
| `itemCount: xs:nonNegativeInteger` | Non-negative integer only; optional |

**Note:** XSD cannot verify every business rule. Structurally, the schema allows `status=NOT_FOUND` together with `itemCount=100`; if those two fields require a specific logical relationship, business validation or an appropriate supplemental constraint mechanism is needed.

### 3.1. A Valid Request Payload

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>ORD-1001</o:orderId>
    <o:includeItems>true</o:includeItems>
</o:GetOrderRequest>
~~~

This payload satisfies the declared QNames, element order, and pattern. The prefix `o` matters less than the **namespace URI**.

### 3.2. Four Invalid Payloads

**Missing required `orderId`:**

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:includeItems>true</o:includeItems>
</o:GetOrderRequest>
~~~

**`orderId` does not match pattern:**

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>ORDER-ABC</o:orderId>
</o:GetOrderRequest>
~~~

**Wrong order inside `xs:sequence`:**

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:includeItems>true</o:includeItems>
    <o:orderId>ORD-1001</o:orderId>
</o:GetOrderRequest>
~~~

**Local element in wrong namespace:**

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <orderId>ORD-1001</orderId>
</o:GetOrderRequest>
~~~

In the final example, `GetOrderRequest` has the right namespace, but `orderId` is unqualified. With `elementFormDefault="qualified"`, that element is **invalid**, even though the local name and text look identical.

### 3.3. A Valid Response

~~~xml
<o:GetOrderResponse xmlns:o="urn:example:orders:v1">
    <o:status>FOUND</o:status>
    <o:itemCount>3</o:itemCount>
</o:GetOrderResponse>
~~~

If the server returns `<o:itemCount>-1</o:itemCount>` or `<o:status>SUCCESS</o:status>`, the XML response violates the schema. This is why **response validation** is valuable for SOAP APIs serving multiple partners.

## 4. Which Object Performs Validation?

### 4.1. `PayloadValidatingInterceptor`

`org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor` belongs to the SOAP server interceptor infrastructure. It uses a configured XSD to validate the **payload**, sparing you from manually converting XML into DOM and calling `SchemaFactory` inside every endpoint.

Common settings:

~~~java
PayloadValidatingInterceptor validator =
        new PayloadValidatingInterceptor();
validator.setXsdSchema(ordersSchema);
validator.setValidateRequest(true);
validator.setValidateResponse(false);
~~~

Meaning:

- `setXsdSchema(...)`: selects the XSD used by the interceptor to validate data.
- `setValidateRequest(true)`: enables request payload validation.
- `setValidateResponse(false)`: in the initial example, response payloads are not yet validated.

Once the system has a stable response XSD, you can set `setValidateResponse(true)` and thoroughly test the response path. **Do not assume every Spring-WS version handles response validation failures with the same HTTP status or SOAP Fault**; verify the behavior of your version and configured resolvers.

### 4.2. Having an `XsdSchema` Does Not Mean Validation Is Enabled

`org.springframework.xml.xsd.XsdSchema` is an abstraction representing a schema. An `XsdSchema` bean can be used to **publish a WSDL** via `DefaultWsdl11Definition` and can also be **assigned to an interceptor** for validation.

These two roles are independent:

~~~text
XsdSchema bean
    ├── DefaultWsdl11Definition → publishes XSD/WSDL
    └── PayloadValidatingInterceptor → validates XML
~~~

If you only create `XsdSchema` and `DefaultWsdl11Definition` without **registering the interceptor**, Spring-WS does not automatically validate incoming requests against that XSD.

### 4.3. Scope of Payload Validation

Payload validation focuses on the **application Body content**. It does not automatically guarantee:

- A valid SOAP Envelope version; that belongs to the SOAP stack/message factory.
- Understood/verified SOAP Headers; requires header processing and WS-Security.
- An HTTP `SOAPAction` consistent with the operation; requires contract/mapping/policy alignment.
- Valid HTTP auth or TLS/mTLS; these are transport and security layer responsibilities.
- JAXB objects conforming to all business rules; JAXB mapping is distinct from schema/business validation.
- Caller permission to view/cancel an order; requires domain or policy authorization.

Therefore, treat `PayloadValidatingInterceptor` as **an XML contract guard**, not an all-purpose firewall.

## 5. Complete Configuration in a Spring Boot Application

This example uses a Spring Boot application with the **Web Services** dependency and an appropriate Servlet runtime. With Maven, the core dependencies may look like:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>

    <dependency>
        <groupId>wsdl4j</groupId>
        <artifactId>wsdl4j</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is only a dependencies snippet, not a complete POM. The project needs a compatible Spring Boot parent/BOM, JDK, and build configuration; any library not managed by the BOM needs an explicit compatible version. Do not randomly mix `javax.servlet` and `jakarta.servlet` generations.

### 5.1. Source Layout

~~~text
order-soap-service/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/example/orders/ws/
    │   │   ├── OrderSoapApplication.java
    │   │   ├── OrderContractConfig.java
    │   │   ├── OrderValidationConfig.java
    │   │   └── OrderEndpoint.java
    │   └── resources/
    │       ├── application.properties
    │       └── xsd/orders.xsd
    └── test/java/...
~~~

`orders.xsd` is the sample file from section 3. In a real application, configuration classes can be split by module or package; what is mandatory is that they are component-scanned/imported by Spring and operate within the same appropriate SOAP application context.

### 5.2. Entry Point and Servlet Path

~~~java
package example.orders.ws;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderSoapApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderSoapApplication.class, args);
    }
}
~~~

With a Spring Boot version providing Web Services servlet auto-configuration, you can set:

~~~properties
server.port=8080
spring.webservices.path=/ws
~~~

The `spring.webservices.path` property adjusts the SOAP servlet path when Boot **manages the registration**. If the application manually defines a `ServletRegistrationBean<MessageDispatcherServlet>`, inspect the back-off behavior and actual mapping rather than assuming this property applies to a manual servlet.

### 5.3. Schema and WSDL Configuration

~~~java
package example.orders.ws;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;

@Configuration
@EnableWs
public class OrderContractConfig {

    private static final String NAMESPACE =
            "urn:example:orders:v1";

    @Bean("ordersSchema")
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(
            @Qualifier("ordersSchema") XsdSchema schema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setServiceName("OrderService");
        definition.setTargetNamespace(NAMESPACE);
        definition.setLocationUri("/ws/orders");
        definition.setSchema(schema);
        definition.setCreateSoap11Binding(true);
        definition.setCreateSoap12Binding(false);
        return definition;
    }
}
~~~

Key parts:

1. `@EnableWs` enables Spring-WS annotation configuration infrastructure.
2. `ordersSchema` loads the XSD from the classpath.
3. The WSDL bean named `orders` publishes a SOAP 1.1 contract from the schema; with servlet mapping `/ws/*`, the URL is typically `/ws/orders.wsdl`.
4. `setLocationUri("/ws/orders")` sets the SOAP endpoint address advertised in the WSDL, which must stay consistent with where the servlet receives HTTP POSTs.
5. `@Qualifier("ordersSchema")` avoids accidental injection ambiguity if multiple `XsdSchema` beans exist in the context.

**Generating a WSDL does not replace validation.** You must still register the interceptor separately below. Furthermore, if a static WSDL is already consumed by partners, do not think changing the XSD inside the app is enough: the published contract and schema validation must be versioned in sync.

### 5.4. Registering `PayloadValidatingInterceptor` via `WsConfigurer`

~~~java
package example.orders.ws;

import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrderValidationConfig implements WsConfigurer {

    private final XsdSchema ordersSchema;

    public OrderValidationConfig(
            @Qualifier("ordersSchema") XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();
        validator.setXsdSchema(ordersSchema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(false);
        interceptors.add(validator);
    }
}
~~~

In this example, `@EnableWs` is already on `OrderContractConfig`; `OrderValidationConfig` does not need to repeat `@EnableWs`. Implementing `WsConfigurer` participates in Spring-WS configuration; `addInterceptors` registers the validator into the endpoint chain.

**Three easily confused distinctions:**

- Instantiating `new PayloadValidatingInterceptor()` inside an application method **is not enough**: it must be added to the interceptor chain or proper configuration infrastructure.
- Declaring a `PayloadValidatingInterceptor` bean without **linking it to the endpoint mapping chain** does not prove requests are being validated.
- An XSD loaded for WSDL generation may **not** be the XSD the interceptor uses if configuration points to the wrong bean.

In production projects, if you want Spring-managed lifecycle callbacks and reuse of an explicitly configured interceptor, you can declare the validator as a `@Bean` and inject it into `WsConfigurer`; it still must be added to the chain. The example above intentionally creates the interceptor inside the configuration callback to highlight the core wiring.

### 5.5. An Endpoint to Observe Validation Running Before Business Logic

~~~java
package example.orders.ws;

import javax.xml.transform.Source;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.xml.transform.StringSource;

@Endpoint
public class OrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public Source getOrder(@RequestPayload Element request) {
        NodeList ids = request.getElementsByTagNameNS(NS, "orderId");
        String orderId = ids.item(0).getTextContent();

        // In this example, input has already been checked by the XSD validator.
        // Real projects must apply authentication, authorization, and business rules.
        String status = orderId.equals("ORD-1001")
                ? "FOUND"
                : "NOT_FOUND";

        return new StringSource(
                "<o:GetOrderResponse " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:status>" + status + "</o:status>" +
                "</o:GetOrderResponse>");
    }
}
~~~

This is an **illustrative endpoint**, assuming `PayloadValidatingInterceptor` ran successfully before the method call so `orderId` exists and is XSD-valid. In real applications, do not rely solely on an infrastructure assumption when handling untrusted data; apply proper validation, controlled error handling, and domain logic as required.

The response uses `status` drawn from two known internal constants without interpolating user input into XML. In production systems, use standard JAXB/`Source` builders and return typed SOAP Faults on errors; never assemble XML strings manually from unescaped input.

## 6. Enabling Request and Response Validation

### 6.1. Request Validation

~~~java
validator.setValidateRequest(true);
validator.setValidateResponse(false);
~~~

This policy works well initially when protecting the endpoint from schema-invalid payloads while response/fault structures are still stabilizing. When a request has a mapped root QName and passes through the interceptor chain, the validator checks the XSD **before the business method runs** in standard configurations.

What tests should confirm:

- Schema-valid requests enter the endpoint exactly once.
- Schema-invalid requests are not processed as successful calls.
- Data in SOAP Fault/error responses conforms to policy and does not leak infrastructure details.
- Requests with the wrong root QName are classified as mapping errors, not confused with XSD errors of a matched endpoint.

### 6.2. Response Validation

~~~java
validator.setValidateRequest(true);
validator.setValidateResponse(true);
~~~

When `validateResponse` is enabled, **response payloads** produced by endpoints are also checked against the schema through the interceptor mechanism. This is a valuable safeguard when:

- An endpoint returns a `status` outside the allowed enum.
- JAXB marshals a response missing a required element.
- A developer changes a response namespace or element order without updating the contract.
- Multiple teams contribute endpoints to the same service.

Do not treat response validation as a zero-cost feature:

- It adds XML parsing/validation overhead on the response path.
- If only the request schema was configured, responses using a different namespace/type may be rejected.
- A response error occurring *after* business execution must be handled differently from an invalid request; **never blindly retry write operations**.
- Exact logging, halting, or Fault-generation behavior on invalid responses depends on configuration/implementation; test it against your active stack.

**Example:** an invoice-creation SOAP request may have already committed the transaction successfully, yet the generated XML response violates the XSD. Letting a client blindly retry on a response error can create duplicate invoices. For write operations, design idempotency and outcome reconciliation mechanisms.

### 6.3. Validation Does Not Change the SOAP Contract

Adding an interceptor **does not modify the XSD** and does not automatically update the WSDL. If the XSD specifies a pattern for `orderId`, the server must validate against the exact same schema exposed to clients. Never silently enforce a "stricter" internal schema that rejects XML declared valid by the published WSDL unless supplemental contract rules have been explicitly published.

## 7. Handling Validation Errors and SOAP Faults

A schema-invalid SOAP request should receive a controlled error response rather than letting business code throw a `NullPointerException`. Spring-WS can generate error responses inside the interceptor chain and via exception/Fault handling mechanisms.

**Do not assume a single HTTP/SOAP Fault result across all configurations.** Fault codes, HTTP statuses, fault details, and handling paths vary with SOAP version, interceptor implementation, and registered resolvers/policies.

### 7.1. Illustrative SOAP 1.1 Fault

A Fault can take the form:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Payload does not match XML Schema</faultstring>
            <detail>
                <err:ValidationError
                    xmlns:err="urn:example:errors:v1">
                    <err:code>INVALID_REQUEST</err:code>
                </err:ValidationError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

This is an **illustrative Fault design**, not a claim that `PayloadValidatingInterceptor` generates `err:ValidationError` by default. To produce a `detail` with fixed QNames and fields, you must define the error schema/contract and configure the corresponding Fault generation mechanism. In SOAP 1.2, Fault elements are `Code`, `Reason`, and `Detail`, rather than SOAP 1.1's `faultcode`/`faultstring`.

### 7.2. What Should and Should Not Be Returned to Clients

Return:

- A stable error code such as `INVALID_REQUEST` per contract.
- A brief description sufficient for the client to identify the violation category.
- A correlation ID to match server logs when needed.

Do not automatically expose:

- Absolute paths to XSD files inside the container.
- Java stack traces, internal class names, or parser configurations.
- Request contents containing personal data or credentials.
- Raw exception messages from XML libraries without sanitization.

When listing field-level errors for clients, establish limits on error count, allowed disclosure, and **Fault format stability** before publishing the contract.

### 7.3. Distinguishing Schema Errors from Other Layer Errors

| Symptom | Likely Error Layer | What to Check |
| --- | --- | --- |
| HTTP 404 or 405 | URL/Servlet mapping, HTTP method | `soap:address`, HTTP URL, and gateway route |
| SOAP Envelope fails to parse | XML syntax or SOAP message factory | Envelope namespace, well-formed XML |
| "No endpoint mapping found" | QName/action mismatch | `@PayloadRoot`, `@SoapAction`, namespace |
| `xs:sequence`/`pattern` error | **XSD validation** | Active XSD used by the interceptor |
| JAXB unmarshal exception | XML ↔ Java binding | Generated DTOs, JAXB context, QNames, nillable |
| SOAP `MustUnderstand` | Header processing | SOAP Header and policy |
| Invalid WS-Security signature | Security interceptor | Signed parts, token, timestamp, certificate |
| HTTP 500 with SOAP Fault | SOAP framework/endpoint/security | Fault code, detail, and contract |
| HTTP 500 with HTML | Web server or gateway | HTTP Content-Type/body; do not treat as SOAP Fault |
| TLS handshake failure | SSL/TLS connection | Truststore, certificate, mTLS |

**An HTTP 500 alone does not prove the validator ran.** Only by inspecting the SOAP response/Fault, logs, or testing specific XSD conditions can you confirm validation is active.

## 8. How XSD Validation Differs from JAXB and Bean Validation

When using JAXB/XJC, Java classes generated from a schema may declare:

~~~java
@XmlElement(name = "orderId", required = true)
protected String orderId;
~~~

The `required=true` attribute does not make every `setOrderId(null)` call throw an exception. JAXB is primarily responsible for **mapping** and does not enforce full schema constraints such as patterns, lengths, enumerations, `maxOccurs`, or element relationships by default.

| Tool | What Does It Check? | Examples |
| --- | --- | --- |
| XSD + `PayloadValidatingInterceptor` | Wire XML structure per schema | QNames, element order, numeric types, patterns, `minOccurs` |
| JAXB marshaller/unmarshaller | XML ↔ Java object mapping | `XMLGregorianCalendar`, enums, lists, root elements |
| Bean Validation (Jakarta Validation) | Constraints on Java objects when triggered | `@NotBlank`, `@Size`, application-defined rules |
| Business validation | Domain and system rules | Cancellation rights, inventory, state transitions |

Both validation approaches complement each other:

1. **XSD validation** blocks payloads violating the XML contract.
2. **Bean/domain validation** enforces rules that cannot or should not be expressed in XSD.

For example, `orderId="ORD-9999"` matches the pattern yet does not exist in the database. The interceptor accepts the request; business logic still returns a "not found" error per contract. This is **not a flaw in XSD validation**—it is the boundary of responsibilities.

### 8.1. `minOccurs`, `nillable`, and Empty Values

Three states must be designed clearly:

~~~xml
<!-- dueDate element omitted -->
~~~

~~~xml
<o:dueDate/>
~~~

~~~xml
<o:dueDate
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

- `minOccurs="0"` permits **omitting** the element.
- `nillable="true"` permits the element to appear with `xsi:nil="true"`.
- An empty element like `<o:dueDate/>` may be valid for `xs:string` but **invalid** for standard `xs:date`.

A `null` JAXB property does not necessarily distinguish an omitted element from an explicit `xsi:nil`. Validation tests must use **real XML**, not merely Java object comparisons.

## 9. Multiple Schemas and `xs:include`/`xs:import`

Enterprise systems rarely use a single XSD file. For example:

~~~text
xsd/
├── orders.xsd
├── common-types.xsd
└── customer-types.xsd
~~~

`orders.xsd` can use:

~~~xml
<xs:include schemaLocation="common-types.xsd"/>
~~~

when the included file shares the **same target namespace** (or is a *chameleon schema* declaring no `targetNamespace` per XSD rules).

For a schema in a different namespace, use `xs:import`:

~~~xml
<xs:import
    namespace="urn:example:customers:v1"
    schemaLocation="customer-types.xsd"/>
~~~

Types from the imported namespace are then referenced using a prefix bound to that URI, such as `cust:CustomerIdType`.

### 9.1. Choosing How to Configure Schemas

- For **a single relatively self-contained XSD**, `SimpleXsdSchema` is straightforward and sufficient for simple cases.
- For **multiple linked XSDs** requiring import/include resolution, consider the **`XsdSchemaCollection`** abstraction and an appropriate implementation such as Spring XML's **`CommonsXsdSchemaCollection`** for your version, or another framework-supported schema resolution mechanism.
- For **multiple unrelated namespaces**, do not blindly mix all XSDs into a single interceptor unless they form a valid schema collection and are properly scoped to endpoints.
- When configuring XSDs for both WSDL and the validator, verify both **`schemaLocation`** and how the resolver actually locates resources inside JAR/WAR packages.

Never change `schemaLocation` inside an XSD to an arbitrary external URL just to make the build pass. Manage allowed resource access, offline builds, schema versions, and security policies.

### 9.2. A Single Schema Cannot Recognize Every Payload

Suppose the same SOAP servlet serves:

- `GetOrderRequest` in namespace `urn:example:orders:v1`.
- `CreateInvoiceRequest` in namespace `urn:example:invoices:v1`.

If a single `PayloadValidatingInterceptor` uses **only** `orders.xsd` and applies globally to all endpoints, invoice requests can be rejected **even when valid against the invoice schema**.

Architectural options include:

1. Building a **schema collection** capable of validating both namespaces when appropriate.
2. Organizing **interceptors per endpoint/service group** if the application uses corresponding scoping/mapping mechanisms.
3. Separating SOAP servlet/application context configurations per contract when strict isolation is needed.
4. Using controlled QName-based schema selection for complex projects; test the exact scope and processing order carefully.

**No magic guarantees the right XSD is selected by HTTP URL alone.** HTTP routing and payload QNames are distinct; design schema selection to align with your endpoint mapping strategy.

### 9.3. Schema Version Management

Changing `targetNamespace` from `...:v1` to `...:v2` can break `@PayloadRoot` and older clients' generated JAXB classes. Altering `pattern`, enumerations, or `minOccurs` requirements can also cause previously valid requests to fail.

For services published to multiple partners:

- Version released XSD/WSDL bundles explicitly.
- Ensure the schema used by the interceptor matches the published contract.
- Run contract regression tests against existing client payloads.
- Do not silently "tighten" a schema without assessing client impact.
- When serving v1 and v2 concurrently, clearly define endpoint mapping and per-version validator selection.

## 10. Interceptor Ordering: Validation, Security, and Authorization

An application may simultaneously require:

~~~text
SOAP request
  ├── SOAP Header / WS-Security processing
  ├── XSD payload validation
  ├── operation authorization check
  └── business execution
~~~

In practice, **the registration order of interceptors affects behavior**, and certain steps (such as reading the SOAP Envelope and selecting the endpoint) happen **before** the endpoint interceptor chain.

Key principles:

1. Validation must never be treated as a substitute for **authentication/authorization**.
2. Never allow sensitive business logic to run before required security checks pass.
3. Low-level XML parsers must be hardened **at XML ingestion time**, without waiting for a validator to block XXE after parsing.
4. Register interceptors explicitly and **test actual execution order** when multiple interceptors exist, especially when one interceptor can short-circuit the chain.
5. Define behavior for validation failures, security failures, or SOAP Header `mustUnderstand` errors: Fault types and logs may differ.

**Example:** a request has the right root QName and an XSD-valid Body, yet its SOAP Header contains an expired WS-Security timestamp. The validator may have no objection to the payload; the security interceptor must still reject it. Conversely, a validly signed request does not guarantee `orderId` satisfies the XSD.

## 11. Secure Configuration When Compiling and Reading XML Schemas

XML can contain DTDs, external entities, or schema references. When processing XML from untrusted users or partners, mitigate **XXE**, SSRF, local file disclosure, and resource exhaustion attacks.

### 11.1. Never Accept Validation Schemas from Untrusted Input

An XML instance may contain:

~~~xml
<o:GetOrderRequest
    xmlns:o="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation=
      "urn:example:orders:v1 https://attacker.example/schema.xsd">
    <o:orderId>ORD-1001</o:orderId>
</o:GetOrderRequest>
~~~

**Never trust a client-supplied schema URL to override the server's contract.** Validation must rely on application-managed XSDs and a controlled resolver. Also avoid writing custom code that "reads `xsi:schemaLocation` and fetches the URL" without strict access controls.

Some parsers/validators behave differently regarding schema hints, external DTDs, and imports; test your actual JAXP/Spring-WS configuration instead of assuming every implementation blocks them by default.

### 11.2. Guidelines for Hardening Parsers and Schema Resolvers

- **Limit SOAP request size**, XML depth, and node/attribute counts to match stack and gateway capacity.
- **Restrict external DTD/schema access** and disable unnecessary XML external entity processing in parsers and message factories.
- Control `xs:include`/`xs:import`: allow resources only from the classpath or a trusted repository.
- Fail on unsupported critical security settings rather than silently ignoring them.
- Never log full XML payloads containing PII/tokens, especially inside validation error messages.
- Verify all SOAP parser, JAXB, and XML security dependencies/runtimes if the application uses multiple XML processors.

`PayloadValidatingInterceptor` performing schema checks **cannot protect the system from risks that already occurred during earlier parsing**. XML protection must begin where data enters the system.

### 11.3. JAXP Example When a Custom Validator Is Needed Outside Spring-WS

To illustrate protective settings, a component **compiling XSD directly** via JAXP can configure:

~~~java
import javax.xml.XMLConstants;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;

SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
factory.setFeature(
        XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(
        XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(
        XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(
        trustedLocalSchemaSource);
~~~

`trustedLocalSchemaSource` is an application-provided `Source` with an appropriate `systemId`/resource resolver when the schema uses imports/includes. This snippet only **illustrates hardening a custom XSD compilation path**, not how to set properties directly on `PayloadValidatingInterceptor`. When local imports/includes are needed, configure an explicit resolver instead of disabling protection to allow fetching arbitrary external URLs.

## 12. Testing `PayloadValidatingInterceptor` in Spring-WS

### 12.1. Testing Spring-WS Logic with `MockWebServiceClient`

`MockWebServiceClient` sends SOAP payloads into the Spring-WS application context without opening a real HTTP port. Example test:

~~~java
import static org.springframework.ws.test.server.RequestCreators
        .withPayload;
import static org.springframework.ws.test.server.ResponseMatchers
        .noFault;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

class OrderEndpointValidationTest {

    @Autowired
    ApplicationContext context;

    @Test
    void validPayloadIsAccepted() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        String xml =
                "<o:GetOrderRequest " +
                "xmlns:o=\"urn:example:orders:v1\">" +
                "<o:orderId>ORD-1001</o:orderId>" +
                "</o:GetOrderRequest>";

        client.sendRequest(withPayload(new StringSource(xml)))
                .andExpect(noFault());
    }
}
~~~

This example assumes execution inside a **Spring test context containing the Spring-WS configuration and endpoints**, such as `@SpringBootTest` or an equivalent test configuration with compatible Spring-WS test dependencies. Without a bootstrapped context, placing `@Autowired` on a plain class will not inject anything.

Note: for valid requests, asserting `noFault()` alone does not prove the **response conforms to the schema**; add assertions on the root QName and XML values or suitable response matchers. To prove validation runs, specifically **test a payload with the right root QName that violates the XSD**.

### 12.2. Testing Schema-Invalid Requests

Sample input to test the interceptor:

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1">
    <o:orderId>INVALID</o:orderId>
</o:GetOrderRequest>
~~~

The root `GetOrderRequest` still has the right QName, so endpoint mapping can select the handler. However, `INVALID` violates `xs:pattern`. Tests should verify:

1. The validator rejects the request as configured.
2. **The business endpoint is not invoked along the success path.**
3. The response/Fault falls into the specified contract error category without exposing a stack trace.

In some SOAP 1.1 configurations, you can assert client/sender-type SOAP Faults using response matchers, though exact output depends on handlers and version mappings. Never write tests checking only **HTTP 500** to conclude the validator worked; mock SOAP clients typically bypass the HTTP layer.

### 12.3. Testing Schema-Invalid Responses

Simulate an endpoint returning:

~~~xml
<o:GetOrderResponse xmlns:o="urn:example:orders:v1">
    <o:status>SUCCESS</o:status>
    <o:itemCount>-2</o:itemCount>
</o:GetOrderResponse>
~~~

With `setValidateResponse(true)`, the response above violates **two constraints**:

- `SUCCESS` is not in the `FOUND/NOT_FOUND` enum.
- `-2` is invalid for `xs:nonNegativeInteger`.

Tests should record interceptor/resolver behavior when a response is invalid; never let a business response succeed silently without detecting the violation. For operations with side effects, also test error reporting and reconciliation after business work has already completed.

### 12.4. Recommended Test Matrix

| Input / Condition | Expectation | Why? |
| --- | --- | --- |
| `orderId=ORD-1001` | XSD-valid | Matches pattern and length |
| Omit `orderId` | Rejected by validator | Required element |
| `orderId=BAD` | Rejected | Does not match `xs:pattern` |
| `orderId=ORD-1` | Rejected | Too few digits |
| `includeItems=true` | XSD-valid | Valid boolean |
| `includeItems=maybe` | Rejected | Outside `xs:boolean` lexical space |
| `includeItems` before `orderId` | Rejected | Violates `xs:sequence` |
| Unqualified `orderId` | Rejected | Violates `elementFormDefault=qualified` |
| Prefix `o` changed to `x` with same URI | Still XSD-valid | QName unchanged |
| Root uses `v2` namespace instead of `v1` | Misses v1 mapping or fails validation depending on path | Wrong root QName |
| `itemCount=-1` in response | Invalid response when response validation is on | `nonNegativeInteger` |
| `status=SUCCESS` in response | Invalid response when response validation is on | Invalid enum |
| SOAP 1.2 Envelope sent to SOAP 1.1-only binding | SOAP version/transport error | Not an XSD pattern error |
| HTTP POST to `.wsdl` URL | Server URL/method error | Not a request schema error |
| Expired SOAP Header token, schema-valid Body | Security layer rejects per policy | XSD does not validate tokens |
| Input containing DTD/external entity | Blocked by parser/security policy | XXE occurs before validation |
| Two different-namespace contracts sharing a single-schema interceptor | Do not falsely reject valid operations of the other contract | Schema scoping must be accurate |

### 12.5. Real HTTP Tests Beyond Mocks

To test the endpoint end-to-end, send SOAP 1.1 to the URL advertised by `soap:address`:

~~~http
POST /ws/orders HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: ""
~~~

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

Because the example WSDL declares no specific `soapAction`, an empty HTTP action illustrates SOAP 1.1; for real services, follow the published WSDL/runtime action.

Run additional tests through the HTTPS gateway and proxy to verify HTTP statuses, TLS, public WSDL URLs, Content-Types, and transport errors. `MockWebServiceClient` **does not replace** testing Servlet mappings or TLS certificates.

## 13. Common Configuration Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Schema-invalid requests still reach business logic | Validator not registered or request validation disabled | `WsConfigurer.addInterceptors`, endpoint chain, `validateRequest` |
| WSDL has valid XSD, yet server does not validate | Only `XsdSchema`/`DefaultWsdl11Definition` registered | Verify an active `PayloadValidatingInterceptor` exists |
| All requests for service B are rejected | Validator uses service A's XSD | Bean qualifiers, XSD collection, interceptor scoping |
| Missing field causes no error on JAXB object | JAXB does not enforce all XSD facets by default | Test real XML payloads through validator |
| Root `GetOrderRequest` does not reach endpoint | Wrong namespace or handler not scanned | `@PayloadRoot`, URI/local name, component scan |
| `schemaLocation` import fails to resolve | Wrong resource path or missing resolver | Classpath, `xs:include`/`xs:import`, packaging |
| WSDL works only locally | `soap:address` uses internal URL | Proxy, servlet mapping, public WSDL |
| Response rejected by validator | Response XSD differs from actual payload | `validateResponse`, serializer, JAXB schema |
| SOAP Fault lacks expected detail | Resolver and Fault contract not designed/wired | Actual response and exception handling |
| HTTP 415 | SOAP Content-Type/version mismatch | SOAP 1.1 vs SOAP 1.2 binding |
| SOAP Header signature error | WS-Security policy, not payload XSD | Token/signature/certificate |
| External DTD gets loaded | XML parser/resolver not hardened | JAXP/SAAJ parser, XXE tests |

**The most effective diagnostic** is to send a **valid** request and a request **violating a single XSD facet** sequentially to the same endpoint. If both succeed, validation may not be running; if both fail, the schema, mapping, or infrastructure may be misconfigured. Isolate one variable at a time to pinpoint the root cause.

## 14. Operational Design: Performance, Observability, and Contract Changes

### 14.1. Cost of XML Validation

XSD validation requires parsing/evaluating XML against the schema and can impact latency, especially with large SOAP Bodies or many repeating elements. Ways to mitigate risk:

- Load/compile schemas during application configuration startup rather than compiling the XSD per request.
- Measure latency and memory across realistic payload sizes.
- Enforce payload size limits at the reverse proxy, Servlet container, and parser.
- Use streaming XML techniques where appropriate, without assuming every SOAP stack performs fully streaming validation.
- Never silently disable validation simply because benchmarks look slow; evaluate partner security and contract requirements first.

### 14.2. Logs and Metrics

Observe fields such as:

~~~text
correlationId
soapVersion
operation / payloadQName
schemaVersion
validationOutcome = PASS | FAIL
validationErrorCategory
httpStatus / soapFaultCode
elapsedMillis
~~~

Do not log full SOAP Bodies containing PII or SOAP Headers containing UsernameTokens/signatures by default. For validation errors, log sanitized rule codes or element names with bounded length rather than copying raw user input.

### 14.3. Schema Changes Are Runtime Behavior Changes

Suppose `orderId` was previously an unrestricted `xs:string`, and the team later adds the pattern `ORD-[0-9]{4,12}`. Legacy clients sending `LEGACY-ABC` will immediately start receiving errors once the interceptor loads the new schema, **even though Java endpoint code did not change**.

Therefore, in CI/CD:

1. Diff XSD/WSDL files against the currently deployed version.
2. Run regression tests with existing client payloads.
3. Verify the validator and published WSDL use the **exact same version**.
4. Assess backward compatibility and partner notification processes.
5. Run v1/v2 side-by-side when introducing breaking contract changes.

## 15. Case Study Exercise

An invoice-management SOAP service exposes two operations:

- `CreateInvoiceRequest` in namespace `urn:example:invoice:v1`.
- `GetOrderRequest` in namespace `urn:example:orders:v1`.

The application loads both XSD files to generate WSDLs, yet `WsConfigurer` configures only:

~~~java
PayloadValidatingInterceptor validator =
        new PayloadValidatingInterceptor();
validator.setXsdSchema(ordersSchema);
validator.setValidateRequest(true);
interceptors.add(validator);
~~~

Result: order queries work, while invoice creation reports a schema error even though the request conforms to the invoice XSD.

**Questions:**

1. Why is having two `XsdSchema` beans in the context insufficient?
2. Is the issue a missing `@PayloadRoot`, invalid XML, or validation schema scope?
3. Can this be solved by renaming the `orders` WSDL bean to `invoices`?
4. If response validation is added, what must be done with the schemas for both responses?
5. If a client sends a schema-valid payload without permission to create invoices, should the validator let it pass so business logic can check authorization?

**Suggested Answers:**

1. Because the interceptor is assigned **only `ordersSchema`**; having an `invoiceSchema` bean for WSDL publication does not automatically make the validator use it.
2. Assuming the root QName is mapped and the request matches the invoice XSD, the main issue is the interceptor's **schema selection/scope**. Verify the actual mapping before concluding.
3. **No.** The WSDL bean name controls how the WSDL document is published, not which schema the interceptor validates against.
4. Configure a schema collection or properly scoped interceptors capable of recognizing responses for both contracts, then test both.
5. **Validation only checks structure.** Operation authorization must be verified independently; never execute business logic merely because the XSD is valid.

### 15.1. Advanced Hands-On Exercise

Build a `ReserveStock` service:

~~~xml
<s:ReserveStockRequest xmlns:s="urn:example:stock:v1">
    <s:sku>SKU-1001</s:sku>
    <s:quantity>2</s:quantity>
</s:ReserveStockRequest>
~~~

Requirements:

1. Create an XSD with global element `ReserveStockRequest`, required `sku`, and `quantity` as `xs:positiveInteger`.
2. Publish a document/literal WSDL and verify the `soap:address` URL.
3. Register `PayloadValidatingInterceptor` in Spring-WS with request validation enabled.
4. Test `quantity=0`, negative numbers, missing `sku`, wrong namespace, wrong order, and valid XML.
5. Prove that stock reservation business logic **does not execute** when requests are schema-invalid.
6. Add a response XSD and enable response validation; test a response missing a required field.
7. Test SOAP Fault responses, safe log fields, and real HTTP transport separately.
8. If a second contract is added to the same servlet, explain how to prevent one service's schema from falsely rejecting the other's requests.

**Acceptance criteria:** requests/responses conform to the XSD, the interceptor is wired into the right chain, errors are not confused with TLS/HTTP/WS-Security, and schema changes are covered by tests.

## 16. Key Takeaways

- **`PayloadValidatingInterceptor`** uses an XSD to validate **SOAP payloads**, protecting XML contracts in Spring-WS.
- **`XsdSchema` beans and WSDL publication do not automatically enable validation**: you must attach the interceptor to the endpoint processing chain.
- **`setValidateRequest(true)`** validates requests; **`setValidateResponse(true)`** validates responses and requires evaluating performance cost and error-handling policies.
- **`@PayloadRoot` only selects endpoints by QName** and does not guarantee child fields are XSD-valid. Unmatched roots may fail before the validation interceptor runs.
- **XSD validation is distinct from JAXB mapping, Bean Validation, and business validation**: they complement rather than replace one another.
- With multiple XSDs or namespaces, configure **schema selection/collections and interceptor scoping** accurately so one operation's schema is not applied to another.
- Verifying SOAP Headers, WS-Security, TLS, authorization, and XML parser hardening are **separate responsibilities**; payload XSD validation does not solve them.
- **Do not assume all validation failures produce the same SOAP Fault or HTTP status.** Test against your actual SOAP version, endpoint mappings, and resolvers.
- Always test **at least one valid payload and multiple payloads intentionally violating XSD facets**, alongside response validation, concurrency, security, and HTTP(S) integration where needed.
