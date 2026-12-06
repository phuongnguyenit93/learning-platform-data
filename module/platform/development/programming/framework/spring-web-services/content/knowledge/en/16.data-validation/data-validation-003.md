# Request Validation, Response Validation, and Choosing the Scope of Application

## 1. What Does Validation in Contract-First SOAP Protect?

In Spring Web Services (Spring-WS), **contract-first** development treats the XSD/WSDL as the formal contract between the service provider and SOAP callers. The XSD defines XML element QNames, datatypes, element order, occurrence counts, and valid values; the WSDL describes operations, input/output messages, SOAP bindings, and endpoint addresses.

When implementing an `@Endpoint`, there are two data directions to validate:

1. **Request validation**: whether the XML payload sent by the SOAP client conforms to the XSD before business logic processes the data.
2. **Response validation**: whether the XML payload produced by the server conforms to the published XSD before sending it back to partners.

These two directions serve different goals. Request validation protects the system from non-compliant input. Response validation catches cases where the server or Java–XML binding produces contract-violating output, preventing regressions from breaking SOAP clients generated from the WSDL.

This lesson belongs to the **Data Validation** chapter of the **SPRING_WEB_SERVICES** module. We will focus on **request validation, response validation, and choosing the scope of application**, using `PayloadValidatingInterceptor`, XSD, JAXB/OXM, SOAP Faults, and compatibility testing. It also explains why XML Schema validation **does not replace** WS-Security, certificate authentication, authorization, business checks, or XML parser security policies.

### Learning Objectives

After this lesson, you will be able to:

- Explain the difference between validating requests, responses, and the full SOAP Envelope.
- Create a constrained XSD and configure Spring-WS to validate XML data.
- Understand the role of `PayloadValidatingInterceptor`, `validateRequest`, and `validateResponse`.
- Choose validation scope for an endpoint, a namespace/version, an application, or a rollout phase.
- Distinguish XSD errors from SOAP version, SOAP Header, JAXB binding, and business errors.
- Build valid/invalid tests for both request and response directions.
- Design SOAP Faults, observability, and error handling without leaking sensitive data.
- Evaluate performance and compatibility impacts before enabling response validation on legacy systems.

## 2. Where Does Validation Sit in Spring-WS?

An overview of the request/response flow:

~~~mermaid
flowchart TD
    A["SOAP client"] --> B["HTTP/SOAP transport"]
    B --> C["MessageDispatcherServlet"]
    C --> D["SOAP Envelope, headers, endpoint mapping"]
    D --> E{"Request payload matches XSD?"}
    E -->|"No"| F["Error policy: SOAP Fault / rejection"]
    E -->|"Yes"| G["JAXB / DOM / XPath"]
    G --> H["@Endpoint"]
    H --> I["Domain service and business logic"]
    I --> J["XML response payload"]
    J --> K{"Response payload matches XSD?"}
    K -->|"No"| L["Server error handling, never silently succeed"]
    K -->|"Yes"| M["SOAP response"]
~~~

This diagram illustrates **layers of responsibility**, not an absolute ordering guarantee among every endpoint mapping, interceptor, security handler, and marshalling adapter. Actual execution order depends on the Spring-WS version and registered interceptors.

Distinctions:

| Check Layer | What Does It Check? | Is It XSD Validation? |
|---|---|---|
| HTTP/SOAP transport | Content-Type, HTTP method, request size, SOAP version | No |
| SOAP header / WS-Security | Signatures, tokens, timestamps, certificates, permissions | No |
| Payload root mapping | QName to select `@Endpoint` | No |
| **XSD validation** | Structure/types/constraints of the XML payload | **Yes** |
| JAXB/OXM | Mapping XML to Java and back | Does not enforce full XSD alone |
| Domain validation | Whether the order exists, caller has permission, status is valid | No |
| Response XSD validation | Whether server-generated XML matches the schema | **Yes** |

**Key point:** successfully invoking an endpoint does not prove the request is XSD-valid. Likewise, JAXB marshalling an object does not prove the response XML satisfies contract constraints.

## 3. End-to-End XSD Contract: GetOrder

Suppose an order lookup service defines global elements `GetOrderRequest` and `GetOrderResponse` in namespace `urn:example:orders:v1`.

Illustrative `src/main/resources/xsd/orders-v1.xsd` file:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="30"/>
            <xs:pattern value="ORD-[0-9]+"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="PAID"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId"
                            type="ord:OrderIdType"/>
                <xs:element name="includeHistory"
                            type="xs:boolean"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId"
                            type="ord:OrderIdType"/>
                <xs:element name="status"
                            type="ord:OrderStatusType"/>
                <xs:element name="note"
                            type="xs:string"
                            minOccurs="0"
                            nillable="true"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

This contract includes common constraint forms:

- Root and child **QNames**: `urn:example:orders:v1`.
- **`xs:sequence`**: elements must appear in exact order.
- **`minOccurs="0"`**: `includeHistory` and `note` are optional.
- **`nillable="true"`**: only `note` allows `xsi:nil="true"`.
- **`pattern`**: `orderId` must start with `ORD-` followed by at least one digit.
- **`enumeration`**: `status` accepts only PENDING, PAID, or CANCELLED.
- **`xs:boolean`**: `true`, `false`, `1`, and `0` are valid lexical forms.

The XSD does not check whether `ORD-2048` exists in the database, whether the caller is authorized to view it, or whether the response reflects the actual transaction state. That is the job of the domain service and security policy.

### 3.1. Valid Request

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
    <ord:includeHistory>true</ord:includeHistory>
</ord:GetOrderRequest>
~~~

Even if the client uses a different prefix or a default namespace, the message remains valid as long as QNames and structure remain unchanged.

### 3.2. Valid Response

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
    <ord:status>PAID</ord:status>
</ord:GetOrderResponse>
~~~

`note` may be omitted. The response must still keep `orderId` before `status`.

### 3.3. Invalid Request: Must Be Blocked

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ABC</ord:orderId>
</ord:GetOrderRequest>
~~~

The XML is well-formed, yet `orderId` fails `ORD-[0-9]+`. If you only call `getOrderId()` on a JAXB object, the endpoint could still receive `"ABC"` unless validation is configured.

### 3.4. Invalid Response: Must Also Be Detected

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
    <ord:status>DELIVERED</ord:status>
</ord:GetOrderResponse>
~~~

`DELIVERED` is not in the `OrderStatusType` enumeration. The server generating this response means the server itself is violating the published contract. Clients generated against the v1 enum may fail unmarshalling or misbehave.

## 4. Request Validation: Rejecting XSD-Invalid Data Before Business Logic

Request validation acts as the gatekeeper at the service's XML boundary. For `GetOrderRequest`, it detects:

| Incoming Data | Valid per XSD v1? | Reason |
|---|---|---|
| `orderId = ORD-2048` | Valid | Matches pattern |
| Missing `orderId` | Invalid | Default `minOccurs` is 1 |
| `orderId = ABC` | Invalid | Pattern mismatch |
| `orderId = ""` | Invalid | Violates minLength and pattern |
| `includeHistory = 1` | Valid | Valid lexical form of `xs:boolean` |
| `includeHistory = maybe` | Invalid | Invalid `xs:boolean` |
| `includeHistory` before `orderId` | Invalid | Violates `xs:sequence` |
| Root namespace v2 | Invalid for v1 contract | Different QName |
| Prefix `ord` changed to `x` keeping URI | Valid | Prefix is not part of QName |
| `orderId xsi:nil="true"` | Invalid | `orderId` is not nillable |

An easily overlooked detail: JAXB-generated classes may allow Java code to set `orderId = null` or `status = "DELIVERED"` depending on bindings. Generating classes from an XSD does not automatically enforce XSD constraints on Java operations.

### 4.1. What Happens When a Request Is Rejected?

When `PayloadValidatingInterceptor` detects an invalid payload, the desired behavior is:

1. Prevent the invalid request from reaching business logic that causes side effects.
2. Return a SOAP error according to the server/binding policy.
3. Record operational logs/metrics without exposing sensitive XML, tokens, or stack traces.
4. Allow clients to distinguish "contract-invalid request" from "temporary server error" if the Fault policy supports it.

How Spring-WS constructs SOAP Faults, fault codes, details, and HTTP responses depends on the implementation/version and interceptor configuration. Test with real SOAP requests rather than guessing from exception names.

## 5. Response Validation: Protecting Clients from Server Bugs

Response validation checks the **outbound payload**. It is especially valuable when:

- Multiple developers modify endpoints or mappers.
- The server uses JAXB, DOM, XPath, and custom `XmlAdapter`s.
- Adding new fields/enums risks breaking older SOAP clients.
- Partners rely on long-lived WSDL/XSD contracts for code generation.
- Multiple response paths exist: success, business branches, caches, legacy adapters.
- Upgrading Java, Spring-WS, JAXB runtime, or marshaller configurations.

Errors that response validation catches:

| Response XML | Violation |
|---|---|
| Missing `status` | Required element omitted |
| `status = DELIVERED` | Enumeration not accepted by v1 contract |
| `orderId` fails pattern | Type constraint |
| `status` before `orderId` | Sequence violation |
| Root `GetOrderResult` | Wrong global element QName |
| Unqualified child `status` | Wrong namespace |
| `note xsi:nil="true"` | Valid if nil conforms to type and element has no content |
| Extra `debugInfo` outside schema | Undeclared element |

**Warning:** Response validation does not guarantee `status=PAID` accurately reflects database state. It only checks that values **fall within XSD-permitted ranges**. Domain assertions must be tested separately.

### 5.1. Should Response Validation Always Be Enabled?

There is no single answer for all services. Validating responses adds CPU/memory overhead and can expose previously unnoticed compatibility bugs in legacy systems. For services demanding strict contract integrity, runtime response validation can be worth it. For very high-throughput systems, you might:

- Enable it fully in development, CI, and staging.
- Enable it in production for critical or high-risk operations.
- Enforce mandatory smoke/contract tests pre-deploy and monitoring metrics post-deploy.
- Apply response validation directly at the OXM layer for components generating XML outside endpoints.

Once you decide on the scope, **document the policy explicitly** rather than letting framework defaults dictate behavior by accident.

## 6. PayloadValidatingInterceptor and Validation Boundaries

Spring-WS provides `PayloadValidatingInterceptor` to validate the SOAP message **payload** against an XSD.

It does not automatically:

- Validate the entire SOAP Envelope and Headers against WS-Security rules.
- Verify certificates, XML signatures, or token expiration.
- Check all HTTP headers and `SOAPAction`/action values.
- Replace `@PayloadRoot` endpoint routing.
- Replace domain validation, authentication, and authorization.
- Replace JAXB marshalling and unmarshalling.

It operates at Spring-WS's `EndpointInterceptor` layer; when registered properly, the framework invokes it around the corresponding endpoint execution.

### 6.1. Two Flags That Should Be Set Explicitly

| Setting | Meaning |
|---|---|
| `setValidateRequest(true)` | Validate incoming request payload |
| `setValidateRequest(false)` | Do not validate request payload via this interceptor |
| `setValidateResponse(true)` | Validate endpoint-generated response payload |
| `setValidateResponse(false)` | Do not validate response payload via this interceptor |

Specify both flags explicitly rather than relying on framework-version defaults.

Example:

~~~java
PayloadValidatingInterceptor validator =
    new PayloadValidatingInterceptor();

validator.setXsdSchema(ordersSchema);
validator.setValidateRequest(true);
validator.setValidateResponse(true);
~~~

This snippet is incomplete until `validator` is registered in the interceptor chain used by `MessageDispatcherServlet`.

### 6.2. When a Request Is Rejected Before the Endpoint

In terms of responsibility, request validation must stop bad data from reaching the domain service. However, systems with multiple interceptors, security policies, or endpoint mappings may handle errors differently. Tests should assert directly:

- XSD-invalid SOAP requests are rejected.
- The domain service/mock is **not invoked**.
- No database writes or queue publishes occur.
- The SOAP Fault and HTTP response match the designed policy.

Never conclude "the validator ran" solely because a log line mentions XSD.

## 7. Java Configuration: Validating Both Request and Response

Assuming the application uses Spring Boot/Spring-WS, has the Spring XML dependency, and has `xsd/orders-v1.xsd` on the classpath.

Declare the schema bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrdersSchemaConfiguration {

    @Bean(name = "ordersSchema")
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );
    }
}
~~~

Register the interceptor:

~~~java
import java.util.List;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class OrdersValidationConfiguration implements WsConfigurer {

    private final XsdSchema ordersSchema;

    public OrdersValidationConfiguration(
            @Qualifier("ordersSchema") XsdSchema ordersSchema) {
        this.ordersSchema = ordersSchema;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setXsdSchema(ordersSchema);

        // Explicitly set the service policy.
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
~~~

Explanation:

1. `SimpleXsdSchema` supplies the XML Schema to the validator.
2. `@EnableWs` activates annotation-based Spring-WS infrastructure when using this configuration style.
3. `WsConfigurer.addInterceptors` registers the validator into the endpoint interceptor chain.
4. `validateRequest=true` checks XML before business processing.
5. `validateResponse=true` checks generated XML before sending the response.

This configuration is **for an endpoint scope where all requests/responses are defined in `orders-v1.xsd`**. If the same context hosts other services outside the orders XSD, registering a global interceptor like this can cause other endpoints to fail because their global elements are missing from this schema. That is why designing **the scope of application** matters, as discussed below.

### 7.1. Avoid Accidentally Creating Duplicate Annotation Endpoint Infrastructure

If the application already uses `@EnableWs`, XML annotation-driven configuration, or Spring Boot auto-configuration, verify which beans govern endpoint adapters, mappings, and interceptors. Do not copy another configuration block just to add validation if it creates duplicate registrations.

Also avoid instantiating `PayloadValidatingInterceptor` inside a method expecting it to run without attaching it to the chain. In startup/integration tests, confirm the interceptor is genuinely registered.

### 7.2. An XSD Bean Does Not Automatically Enable Validation

Merely having an `XsdSchema` or `DefaultWsdl11Definition` bean to publish WSDL/XSD **does not cause Spring-WS to validate requests and responses**. The system needs an interceptor or equivalent validation pipeline wired to the endpoints.

Additionally, just because a WSDL loads successfully does not mean all XSD imports/includes resolve during server validation. Verify the full schema dependency graph in the target runtime environment.

## 8. XML Configuration for Existing Systems

A legacy Spring-WS WAR application may use `web.xml` and `spring-ws-servlet.xml`. If endpoint infrastructure is enabled via `<sws:annotation-driven/>`, the interceptor can be registered using the Spring-WS XML namespace.

Example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<beans
    xmlns="http://www.springframework.org/schema/beans"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:context="http://www.springframework.org/schema/context"
    xmlns:sws="http://www.springframework.org/schema/web-services"
    xsi:schemaLocation="
        http://www.springframework.org/schema/beans
        https://www.springframework.org/schema/beans/spring-beans.xsd
        http://www.springframework.org/schema/context
        https://www.springframework.org/schema/context/spring-context.xsd
        http://www.springframework.org/schema/web-services
        https://www.springframework.org/schema/web-services/web-services.xsd">

    <context:component-scan
        base-package="com.example.orders.soap"/>

    <sws:annotation-driven/>

    <bean id="ordersSchema"
          class="org.springframework.xml.xsd.SimpleXsdSchema">
        <constructor-arg value="classpath:xsd/orders-v1.xsd"/>
    </bean>

    <sws:interceptors>
        <bean
            class="org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor">
            <property name="xsdSchema" ref="ordersSchema"/>
            <property name="validateRequest" value="true"/>
            <property name="validateResponse" value="true"/>
        </bean>
    </sws:interceptors>
</beans>
~~~

Class FQCNs, XSD namespace schema locations, and concrete configuration may need adjustments depending on your Spring-WS line; do not mechanically mix Jakarta/Javax packages or outdated schema configs.

**Check context visibility:** the `ordersSchema` bean, validator, and endpoint mappings must sit in the application context visible to the SOAP servlet. In applications with a root context and a child servlet context, beans in one context are not necessarily visible in both directions.

## 9. Validation Scope: One Concept, Many Choices

"Scope of application" involves at least **four dimensions** to decide:

1. **Data direction:** validate requests, responses, or both?
2. **Endpoint scope:** apply to one operation, one contract namespace, an endpoint group, or all SOAP endpoints?
3. **Contract version:** v1, v2, or distinct schemas running side by side?
4. **Environment and rollout stage:** development/CI/staging/production, or phased rollout?

When selecting scope, the goal is **never skipping messages that need validation and never forcing the wrong schema onto another service's messages**.

### 9.1. Strategy Matrix

| Scenario | Request | Response | Suggested Scope |
|---|---|---|---|
| Small SOAP service with a single XSD | On | On if feasible | Entire endpoint group |
| API receiving data from multiple partners | On | Depends on load and policy | Per namespace/contract |
| Service with heavy response transformation logic | On | Prioritize On | Per high-risk operation |
| Migrating from legacy XML | On after verification | On in test/staging first | Phased rollout per endpoint group |
| SOAP server with multiple contract versions | On per version | On per version | Cleanly separate v1/v2 |
| Very high-traffic service | On or evaluate risk policy | Weigh cost, back with CI contract tests | Benchmark and target groups |
| Signed/encrypted SOAP service | On along secure pipeline | On at appropriate stage | Account for security and transport |
| Organization's own SOAP client | Validate outbound if needed | Validate inbound if needed | Client/OXM boundary |

This table is a **decision framework**, not a mandatory rule imposing one pair of flags on every system. If runtime validation is disabled somewhere, compensate with risk controls and regression tests.

## 10. Do Not Apply the Wrong Schema to Every Endpoint

Suppose an application exposes two namespaces:

~~~text
urn:example:orders:v1
urn:example:billing:v1
~~~

The first endpoint handles `GetOrderRequest`; the second handles `GetInvoiceRequest`. If a single `PayloadValidatingInterceptor` with **only `orders-v1.xsd`** is registered globally for the entire endpoint chain, billing requests that are completely valid against the billing schema can still be rejected because `orders` does not declare `GetInvoiceRequest`.

This is a **scoping error**, not a defect in the billing request.

Safe ways to organize this:

- **Separate SOAP servlet contexts/endpoint groups** by contract if architecture allows. Each group gets its exact XSD and interceptor.
- **Filter interceptors by endpoint/payload** using Spring-WS conditional interceptor mechanisms such as `SmartEndpointInterceptor` or matching endpoint mapping configuration, if supported by your framework version.
- **Use an appropriate schema collection** if multiple payloads genuinely belong to the same contract and validation policy, verifying versions/namespaces and avoiding conflicting definitions.
- **Place validation near the message ingestion boundary**, rather than picking a schema from an untrusted field and accidentally bypassing the request's true schema.

If using a "smart" interceptor, ensure the predicate selects endpoints based on **XML-resolved QNames** or trusted endpoint mapping metadata rather than prefix names or client-supplied headers.

### 10.1. A Schema Grouping Diagram

~~~mermaid
flowchart TD
    A["SOAP inbound"] --> B["Endpoint mapping"]
    B --> C{"Which contract?"}
    C -->|"orders:v1"| D["orders-v1.xsd validator"]
    C -->|"billing:v1"| E["billing-v1.xsd validator"]
    C -->|"unmatched"| F["No endpoint / error handling"]
    D --> G["Order endpoint"]
    E --> H["Billing endpoint"]
~~~

This diagram describes the **desired policy**. Verify exact endpoint mapping order and interceptor/filter behavior against your Spring-WS version.

### 10.2. Why Not Just Merge Every XSD for Convenience?

A multi-XSD collection works well when schemas share the same scope, but dumping every version or business domain into one global validator carries risks:

1. A v2 message root might be treated as valid even on an endpoint serving v1 if routing/contract-version checks are missing.
2. Two schemas declaring the same global QName with different structures can conflict.
3. A change in the billing domain can break startup or validation for the orders domain.
4. Validation logs do not clearly show which contract the client intended to call.
5. Every endpoint incurs configuration/runtime overhead unrelated to its messages.

Evaluate **business scope and contract lifecycle** before merging schemas.

## 11. Choosing Scope by Contract Version v1/v2

Suppose v1 uses namespace `urn:example:orders:v1` while v2 uses `urn:example:orders:v2`. An architecture supporting both versions side by side might use:

~~~text
/orders/v1/ws       -> WSDL/XSD v1 -> @PayloadRoot(namespace=v1)
/orders/v2/ws       -> WSDL/XSD v2 -> @PayloadRoot(namespace=v2)
~~~

These paths are examples; a single shared SOAP endpoint URL with distinct QNames is also possible if the existing architecture designs it that way. What matters is that contracts, XSD validators, QName mappings, and WSDL metadata stay **consistent**.

Scenarios to test:

- v1 client sends v1 request → routed and validated under v1.
- v2 client sends v2 request → routed and validated under v2.
- v2 client sends v2 QName to a v1-only service → never misrouted as v1.
- v2 server produces v2 response → never accidentally emits a response with a v1 QName.
- Imports/includes of each XSD version resolve cleanly without cross-version mixing.

Do not change namespaces just because a deployment URL changed. A namespace URI is part of the XML interface, whereas an endpoint URL is an operational location. URI changes must be managed as contract changes, not simple proxy tweaks.

## 12. Multi-XSD Schemas: Checking Full Dependencies

Enterprise contracts are rarely a single standalone file. For example:

~~~text
orders-v1.xsd
├── xs:include orders-model-v1.xsd
└── xs:import common-types-v1.xsd
~~~

Where:

- `xs:include` is used for documents in the same target namespace (or chameleon schemas per XSD rules).
- `xs:import` is used to reference a different namespace.
- `schemaLocation` is a location hint; it does not replace matching `targetNamespace`.

When configuring validation, it is essential that **the compiled schema set includes every type and global element actually used by requests and responses**.

### 12.1. Using a Root Schema When Dependencies Resolve

If `orders-v1.xsd` includes/imports schemas via relative `schemaLocation` values that the Spring/XML provider resolver resolves from classpath resources, pointing to the root schema can suffice.

However, never infer that because the public metadata URL `/ws/orders-v1.xsd` works, the internal validator resolved every schema. Those two resolution paths may use different root URIs or resource resolvers.

### 12.2. Using Multiple Schema Resources When Needed

Some API versions of `PayloadValidatingInterceptor` and its base classes support specifying an array of schema resources to compile related documents. Style of configuration:

~~~java
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

PayloadValidatingInterceptor validator =
    new PayloadValidatingInterceptor();

validator.setSchemas(new Resource[] {
    new ClassPathResource("xsd/orders-v1.xsd"),
    new ClassPathResource("xsd/common-types-v1.xsd")
});

validator.setValidateRequest(true);
validator.setValidateResponse(true);
~~~

This **illustrates one configuration option if your Spring-WS version provides `setSchemas(Resource[])`**. Do not blindly list both the root schema and every included file if doing so causes the compiler to report duplicate declarations or resolve components twice incompatibly. Test compiling your project's actual XSDs.

When a system uses `CommonsXsdSchemaCollection` for WSDL generation, do not assume you can pass the exact same collection bean directly to every validation interceptor. WSDL generation and schema validation can have different configuration APIs. Always check **which XSD set the validator actually receives**.

### 12.3. Catching Import/Include Errors Early

Common symptoms:

| Symptom | Likely Cause |
|---|---|
| Server fails during schema initialization | Invalid XSD, unresolved import/include, duplicate definitions |
| Server starts, yet requests are rejected | Validator cannot find global element/type |
| Client downloads WSDL, yet codegen fails | Referenced XSD URL is unreachable |
| Payload uses common type, yet reports missing type | `xs:import` has wrong namespace or location |
| Tests pass in IDE, yet fail after deployment | XML Schema resources missing from JAR/WAR or resolver uses local dev paths |

For production applications, verify schema compilation at startup or in CI rather than discovering broken contracts on the first live request. Avoid relying on untrusted external XSD URLs when schemas and resolvers can be packaged locally.

## 13. Distinguishing Payload Validation from the Full SOAP Message

`PayloadValidatingInterceptor` focuses on the SOAP Body **payload**. It does not verify:

- That SOAP Headers were processed per `mustUnderstand`, actor/role, and relay rules.
- That WS-Security Timestamps are within bounds, tokens are valid, or signatures verify.
- That the client presented an authorized certificate/trust anchor.
- That HTTP path, method, `SOAPAction`/action, and Content-Type comply with the binding.
- Whether the SOAP Envelope matches version 1.1 or 1.2 accepted by the server, if failure happens in the message factory before the interceptor.
- That business values in the payload match the database and access permissions.

For instance, a request with XSD-valid `orderId=ORD-2048` must still be rejected if the caller lacks permission to view the order. Conversely, a validly signed SOAP Header does not turn a payload missing `orderId` into an XSD-valid payload.

For SOAP 1.1, the Envelope namespace is:

~~~text
http://schemas.xmlsoap.org/soap/envelope/
~~~

For SOAP 1.2:

~~~text
http://www.w3.org/2003/05/soap-envelope
~~~

If the factory only supports SOAP 1.1 and receives a 1.2 Envelope, the request can fail **before reaching XSD payload validation**. Therefore, version/media-type tests must be separated from schema-violation tests.

## 14. JAXB/OXM and Validation: Do Not Use Round-Tripping as Sufficient Proof

Spring-WS can use XSD-generated JAXB classes to receive/return payloads. Example endpoint:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class GetOrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderApplicationService service;

    public GetOrderEndpoint(OrderApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse handle(
            @RequestPayload GetOrderRequest request) {

        String status =
            service.statusOf(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(status);

        return response;
    }
}
~~~

This example assumes XJC generates `GetOrderRequest`/`GetOrderResponse` with appropriate `@XmlRootElement` annotations from the anonymous complex types in section 3's XSD, and Spring-WS has registered JAXB argument/return value processors. For schemas with named complex types, XJC may require `ObjectFactory` and `JAXBElement<T>`; adapt signatures to your actual bindings.

If `service.statusOf(...)` returns `DELIVERED` when the XSD only permits PENDING/PAID/CANCELLED, the Java code can run cleanly to the end of the method. **Only response validation catches that the returned value violates the contract enum**, unless the application enforces an equivalent check.

### 14.1. `Jaxb2Marshaller#setSchema` at the OXM Layer

If the application uses `Jaxb2Marshaller` directly for marshalling/unmarshalling, you can attach an XSD at the OXM layer:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrdersOxMConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller =
            new Jaxb2Marshaller();

        marshaller.setContextPath(
            "com.example.orders.contract.v1"
        );

        marshaller.setSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );

        return marshaller;
    }
}
~~~

This configuration validates XML on **code paths flowing through that marshaller**. It does not automatically guarantee every Spring-WS endpoint uses `ordersMarshaller` if argument/return value processors are configured differently.

Distinction:

| Mechanism | Location |
|---|---|
| `PayloadValidatingInterceptor` | SOAP endpoint interceptor chain |
| `Jaxb2Marshaller#setSchema` | Marshal/unmarshal calls passing through that marshaller |
| `SchemaFactory`/`Validator` | Standalone XML validation via JAXP |
| Domain Bean Validation / business logic | Application rules, not a replacement for XSD |

A single request can be checked at multiple layers, though you should avoid mindless duplicate validation that burns CPU without adding value. Choose based on trust boundaries, marshaller reuse, and safety requirements.

### 14.2. Successful JAXB Unmarshalling Does Not Prove XML Is XSD-Valid

Some JAXB runtimes populate fields without enforcing every `xs:pattern`, `xs:enumeration`, cardinality, or element order unless schema validation is enabled. Having Java objects generated from an XSD is insufficient to prove incoming XML matches the contract.

Similarly, `marshaller.marshal(value, target)` completing without an exception does not prove the output XML is XSD-valid, especially with nullable fields, empty lists, and custom adapters.

## 15. SOAP Faults for Request Errors and Response Errors

Validation can fail at two very different points:

- **Request invalid**: client sent XML violating the contract.
- **Response invalid**: server generated XML violating the contract, or a mapper/server code broke.

These two scenarios should not be lumped into the same vague error message.

### 15.1. Request Invalid: Sender-Side Error

A SOAP 1.1 Fault might look like:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Request payload does not match contract</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

SOAP 1.2 uses `Code`/`Reason` and the `Sender` code family instead of `Client`. This is an **illustrative example of error classification**, not a promise of exact default output across every Spring-WS version. Inspect the actual Fault produced by your interceptor/resolver and corresponding HTTP binding.

### 15.2. Response Invalid: Server-Side Error

If the server produces an invalid response, never silently return an XSD-violating SOAP success payload and leave the client to cope. Depending on policy and pipeline capabilities, return a server/receiver-side SOAP Fault, record metrics, and alert. Avoid letting response validation trigger an unhandled secondary Fault because the response was already committed or other interceptors altered the message.

In tests, verify **actual behavior** rather than assuming invalid responses always turn into a specific `serverOrReceiverFault()` with fixed detail. Note especially that a SOAP Fault produced by an exception resolver is typically **not a global success response element** in the business XSD; never configure a validator that forces Fault bodies to match `GetOrderResponse`.

### 15.3. Designing Faults That Do Not Leak Internal Information

A Fault should contain minimal information:

- Error category: contract error vs. system error.
- Policy-defined stable error code.
- Correlation ID if safely generated and controlled.
- Client-usable message without leaking sensitive data.

Avoid including in Fault details:

- SQL queries, stack traces, system file paths.
- Access tokens, passwords, private certificate data.
- Verbatim SOAP payloads containing customer data.
- Internal details about schema resolvers or file locations if they pose security risks.

For services with dedicated WSDL fault messages, test SOAP Fault details and fault QNames/namespaces against the contract; validating only success payloads does not cover faults.

## 16. Request Validation Does Not Replace Domain Validation

The sample XSD allows `ORD-[0-9]+`. Yet business logic can require additional rules:

- `ORD-2048` must exist.
- The user must belong to a tenant authorized to view the order.
- Locked orders cannot be modified.
- Certain state transitions are forbidden.
- Monetary amounts must comply with payment policy.
- Idempotency/correlation IDs must prevent duplicate processing.

Such rules cannot be enforced using `xs:pattern` or `xs:enumeration` alone.

A clean separation of responsibilities:

~~~mermaid
flowchart LR
    A["SOAP XML"] --> B["XSD validation"]
    B --> C["Map XML -> domain command"]
    C --> D["Authentication / authorization"]
    D --> E["Domain invariants"]
    E --> F["Business operation"]
~~~

The exact placement of authentication/authorization may occur before mapping or before other steps depending on WS-Security and interceptor policies. The diagram emphasizes that **all responsibility layers must be addressed**, without prescribing one rigid security ordering.

### 16.1. An Empty Field May Be XSD-Valid Yet Business-Invalid

If an XSD uses `xs:string` without `minLength`, an empty string can be XSD-valid. The domain may require a non-empty code.

Thus, tests must know **which constraint is being verified at which layer**. Do not change XSD expectations simply because business code rejects a value that the XSD allows.

### 16.2. Optional, Empty, and `xsi:nil`

With:

~~~xml
<xs:element name="note"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

three states:

~~~xml
<!-- note omitted -->
~~~

~~~xml
<ord:note xmlns:ord="urn:example:orders:v1"/>
~~~

~~~xml
<ord:note
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

can all be XSD-valid, while an update operation might define absent = keep unchanged, nil = clear, and empty = empty string. To preserve this distinction, design JAXB bindings/`JAXBElement` or mappers appropriately.

`PayloadValidatingInterceptor` ensures these states are **schema-structurally valid**, without deciding the domain semantics of "clear" vs. "keep".

## 17. Designing Separate Request and Response Test Suites

Never write a single "SOAP call succeeds" test and treat validation as verified. Your test table should include boundary and negative cases for **both directions**.

### 17.1. Request Matrix

| Test | Client-Sent XML | Expectation |
|---|---|---|
| R1 | `orderId=ORD-2048` | XSD-valid; endpoint allowed to process |
| R2 | Missing `orderId` | Rejected before business logic |
| R3 | `orderId=ABC` | Rejected due to pattern |
| R4 | Empty `orderId` | Rejected |
| R5 | `includeHistory=1` | Valid per `xs:boolean` |
| R6 | `includeHistory=maybe` | Rejected |
| R7 | Swapped `includeHistory` and `orderId` | Rejected per sequence |
| R8 | Different prefix, v1 URI preserved | Valid |
| R9 | Default v1 namespace | Valid |
| R10 | v2 namespace | Not dispatched as v1 |
| R11 | Non-well-formed XML | Parser/SOAP processing error; business logic not run |
| R12 | SOAP 1.2 Envelope in SOAP 1.1-only factory | Version/transport error; do not confuse with XSD violation |

### 17.2. Response Matrix

| Test | Server-Generated Response | Expectation |
|---|---|---|
| S1 | `status=PAID` with all fields | Valid |
| S2 | `status=DELIVERED` | Rejected/flagged due to enum |
| S3 | Missing `status` | Rejected/flagged |
| S4 | `status` before `orderId` | Rejected/flagged |
| S5 | Unqualified child `status` | Rejected/flagged |
| S6 | `note` absent | Valid |
| S7 | `note xsi:nil="true"` | Valid if nillable semantics are correct |
| S8 | Extra `debugInfo` outside schema | Rejected/flagged |
| S9 | Response uses default namespace instead of `ord` prefix | Valid |
| S10 | SOAP Fault from business error | Verify per Fault contract; do not force match against success response XSD |

**Testing responses is crucial for error paths and rare branches**, as regressions frequently surface in less-exercised response paths.

### 17.3. Each Negative Case Should Break Only One Thing

When crafting XML to test a pattern, keep all other fields valid. If you simultaneously omit a root element and use the wrong namespace, the test may fail for an unintended reason. This makes it harder to tell which constraint the validator is enforcing.

In combined integration tests, you can intentionally introduce multiple errors to verify safe rejection; however, per-constraint tests must state expectations clearly.

## 18. Testing XML Directly with `SchemaFactory` Before Sending SOAP

You can decouple XML Schema testing from Spring-WS to verify whether a fixture conforms to the contract. Use JAXP `SchemaFactory`, `Schema`, and `Validator`:

~~~java
import java.io.StringReader;

import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

import org.springframework.core.io.ClassPathResource;

SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

factory.setFeature(
    XMLConstants.FEATURE_SECURE_PROCESSING,
    true
);

factory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_DTD,
    ""
);

factory.setProperty(
    XMLConstants.ACCESS_EXTERNAL_SCHEMA,
    ""
);

ClassPathResource xsd =
    new ClassPathResource("xsd/orders-v1.xsd");

Schema schema = factory.newSchema(xsd.getURL());
Validator validator = schema.newValidator();

String xml = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-2048</ord:orderId>
    </ord:GetOrderRequest>
    """;

validator.validate(
    new StreamSource(new StringReader(xml))
);
~~~

This snippet demonstrates JAXP usage in tests. For XSDs importing/including multiple documents, resolve them via a trusted local resolver rather than relying on uncontrolled network access. For untrusted input, in addition to the properties above, ensure the active XML parser and validator restrict DTD/external access per policy. Also bound XML size and complexity.

`Schema` is generally reusable, whereas `Validator` is mutable and **should not be shared concurrently across threads** without an implementation thread-safety guarantee.

### 18.1. Well-Formed XML Does Not Mean Schema-Valid

A document with matching tags and syntactically valid namespace declarations can still be invalid:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>INVALID</ord:orderId>
</ord:GetOrderRequest>
~~~

The XML parser can read it; the XSD validator must reject it due to `pattern`. That is why both parser checks and schema validation must be tested rather than collapsed into "XML is readable".

## 19. Testing Endpoints with `MockWebServiceClient`

Spring-WS provides `MockWebServiceClient` in `spring-ws-test` to send payloads through the endpoint infrastructure without starting a real HTTP server.

Example happy-path test:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

class OrderValidationEndpointTest {

    private final MockWebServiceClient client;

    OrderValidationEndpointTest(ApplicationContext context) {
        client = MockWebServiceClient.createClient(context);
    }

    @Test
    void acceptsValidRequestAndReturnsValidResponse() {
        String request = """
            <ord:GetOrderRequest
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-2048</ord:orderId>
            </ord:GetOrderRequest>
            """;

        String expected = """
            <ord:GetOrderResponse
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-2048</ord:orderId>
                <ord:status>PAID</ord:status>
            </ord:GetOrderResponse>
            """;

        client.sendRequest(
                withPayload(new StringSource(request))
            )
            .andExpect(
                payload(new StringSource(expected))
            );
    }
}
~~~

This is an **illustrative skeleton**: running it requires the Spring test extension, an ApplicationContext configuring the endpoints/validation, and a test `OrderApplicationService` returning `PAID`. In real projects, install dependencies and create business fixtures/stubs instead of treating the snippet as a standalone runnable JUnit class.

### 19.1. Testing Invalid Requests Without Calling Business Logic

An invalid-request test should:

1. Send a payload missing `orderId`.
2. Assert the configured SOAP Fault (e.g., using `ResponseMatchers.clientOrSenderFault()` where appropriate).
3. Verify the mock domain service was never called.
4. Confirm no side effects occurred.

Conceptual skeleton:

~~~java
String invalid = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:includeHistory>true</ord:includeHistory>
    </ord:GetOrderRequest>
    """;

// With compatible default interceptor configuration and application
// SOAP Fault policy, for example:
client.sendRequest(withPayload(new StringSource(invalid)))
      .andExpect(
          org.springframework.ws.test.server.ResponseMatchers
              .clientOrSenderFault()
      );

// With a mocked business service, also add verifyNoInteractions(...)
// or verify(mock, never()) for the corresponding operation.
~~~

Because Fault behavior can be customized, real tests should verify fault type, details, and business invariants per your service's policy. Avoid tests that merely assert "any error occurred" without protecting error semantics.

### 19.2. Testing Invalid Responses

To test response validation, configure a test `OrderApplicationService` or endpoint mapper to intentionally emit `status=DELIVERED`, then:

1. Send a valid request.
2. Verify the response validator catches the violation.
3. Verify the server **does not emit an invalid XML success response** per policy.
4. Check the framework's actual SOAP Fault/error/callback behavior.
5. Check metrics/logs while ensuring no sensitive data leaks.

Do not assume an invalid response always converts into a `serverOrReceiverFault()` with fixed detail; inspect Spring-WS configuration and how errors are handled once response generation has started.

### 19.3. Real HTTP SOAP Testing Is Still Necessary

`MockWebServiceClient` cannot replace:

- Servlet URL mappings and context paths.
- SOAP 1.1/1.2 Content-Type and `SOAPAction`/action headers.
- Reverse proxies, TLS, timeouts, and HTTP status codes.
- Public WSDL/XSD URLs and their imports/includes.
- WS-Security transport/message integration.
- Independent clients generated from WSDL in Java/.NET/ESB stacks.

Smoke tests over real HTTP are essential to prove request/response validation works in the deployed configuration.

## 20. Measuring Performance Before Enabling on High Traffic

XSD validation reads and validates the XML tree/events. Cost depends on:

- Payload size.
- Element count and complex constructs (`xs:choice`, patterns, lists, etc.).
- Whether schemas are precompiled/reused or recompiled per request.
- SOAP message factory and DOM/SAX/StAX/JAXB pipeline.
- Number of redundant validation layers.
- Concurrent request volume and memory limits.

A meaningful measurement plan:

| Metric | Observation |
|---|---|
| Latency p50, p95, p99 | Compare before/after enabling validation |
| CPU / GC | Detect XML parsing and validation overhead |
| Throughput | Measure sustained requests/second |
| Schema errors by QName/operation | Track which clients violate the contract |
| Invalid response events | Alert on server-side regressions |
| Memory and payload size | Bound risks with large XML payloads |
| Fault rate per client | Spot issues during rollout |

Do not pick scope based on a hunch that "validation is slow"; benchmark on representative fixtures and traffic.

### 20.1. Never Compile XSDs Per Request

Schema compilation carries significant cost. Configure `XsdSchema`/interceptors/validators as managed components and reuse lifecycle-safe objects rather than calling `SchemaFactory.newSchema(...)` on every SOAP request.

Still verify thread-safety of runtime objects: individual `Validator` instances are generally not thread-safe across threads, whereas framework-managed interceptors typically manage synchronization/pooling appropriately. Do not cache arbitrary parser/validator types without understanding thread-safety.

### 20.2. Production Response Validation Needs an Error Policy

A long-running service may previously have returned XSD-invalid XML that some clients tolerated. Enabling strict response validation can cause those response paths to fail. That is not a reason to abandon validation forever; it is a signal to triage and address **real-world compatibility** before rollout.

Define acceptance criteria, test in staging with rollback readiness, and measure impact before enabling across all production operations.

## 21. A Sensible Rollout Roadmap

Suppose a system has 30 SOAP operations and multiple integrated partners. Avoid enabling global validation without knowing which operations map to which schemas.

Controlled process:

1. **Map contracts:** WSDLs, XSDs, namespaces, versions, endpoint mappings, and schema dependencies.
2. **Build a scope matrix:** which operations validate requests, which validate responses, and in which environments.
3. **Lock XML fixtures:** valid and negative request/response fixtures for each global element QName.
4. **Check in CI:** compile XSDs, run unit round-trip, schema validation, and SOAP endpoint tests.
5. **Enable in staging:** run simulated traffic, independent SOAP clients, and partner test cases.
6. **Measure performance:** latency, CPU, memory, throughput, and error/Fault rates.
7. **Roll out to production in groups:** prioritize request validation at ingress; enable response validation based on risk and test results.
8. **Monitor classified violations:** contract version, QName, client/operation; never log raw sensitive XML.
9. **Prepare rollback:** in case a new validator disrupts valid clients due to a schema/config bug.
10. **Standardize long-term:** every XSD/JAXB/endpoint change runs contract regression tests before release.

Never repurpose an XSD field's meaning for operational convenience without assessing partner impact. If a breaking contract change is necessary, manage it with a v2 version and parallel support window instead of disabling the validator so clients stop seeing errors.

## 22. Security: Protecting XML Before Validating and When Reporting Errors

XSD validation is a structural defense layer; it must also be operated securely.

### 22.1. XXE and External Schema Resolution

XML parsing and schema compilation can involve DTDs, external entities, and `xs:import`/`xs:include`. When data or paths originate from untrusted sources, configure:

- Block unnecessary DTDs/external entities.
- Restrict `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA`.
- Use packaged schema resources and trusted resolvers.
- Bound XML depth, size, and occurrence counts.
- Avoid dynamic schema URLs pointing to client-chosen sources without strict allowlists and controls.

Never let a parser ignore unsupported secure-processing flags and silently fall back to insecure defaults. Test security against the actual runtime XML parser/SOAP factory.

### 22.2. WS-Security Is a Separate Layer

Signed or encrypted SOAP messages may require:

- Verifying signatures and certificates.
- Validating tokens, timestamps, and replay protection.
- Authenticating callers and enforcing authorization.
- Managing the order of security checks, decryption, and validation per architecture.

Never treat an XSD-valid message as a trusted message. Also never mutate signed XML after verification without understanding the impact on signatures and audits.

### 22.3. Logging Validation Failures Can Leak Data

A schema error can pinpoint an element/attribute location, sometimes quoting its value. In logs or SOAP Faults, avoid recording entire messages containing personal data, tokens, account numbers, and internal stack traces.

Include a safe correlation ID, categorized error code, and per-QName metrics, keeping sensitive details strictly under access-controlled incident-response policies.

## 23. Quick Diagnostic Table

| Symptom | Possible Cause | Priority Check |
|---|---|---|
| XSD-invalid requests still reach business logic | Interceptor unregistered or request validation disabled | `WsConfigurer`, chain, `validateRequest` |
| Valid request rejected when calling another service | Global validator uses an unrelated service's schema | Scope by endpoint/namespace |
| Response missing field still succeeds | Response validation disabled/not running | `validateResponse`, endpoint adapter, schema |
| Validator reports missing type | Unresolved XSD import/include | Namespace, `schemaLocation`, resources |
| WSDL loads, yet client misses XSD | Wrong public XSD location | GET full schema externally |
| SOAP request fails before validator | Wrong Content-Type/Envelope version | SOAP message factory and binding |
| JAXB parses invalid request | XSD validation disabled or binding ignores facets | XSD validator/OXM/interceptor |
| Response fails only on one code branch | Mapper/enum/DOM builds invalid XML | Test response branch, QName, sequence |
| Unexpected Fault format | Different exception resolver/interceptor policy | Runtime SOAP 1.1/1.2 Fault |
| Slow after new deployment | Duplicate validation or overly frequent schema compilation | Performance metrics, lifecycle |
| v2 client fails on v1 validator | Wrong scope/version selected | Namespace/version, endpoint mapping |
| XSD-valid data yet unauthorized | XSD does not check authorization | WS-Security/identity/domain validation |

### 23.1. Investigation Checklist When a Request Is Rejected

If you receive a SOAP Fault reporting an invalid schema:

1. Capture the actual request and SOAP version (masking sensitive data).
2. Inspect the payload root QName; compare with `@PayloadRoot`.
3. Check the XSD version the validator is actually using.
4. Verify `xs:include`/`xs:import` and schema resource sources.
5. Confirm the right interceptor was selected for the endpoint.
6. Inspect the reported constraint: missing element, type, namespace, sequence, facet, etc.
7. Run that XML fixture through a standalone JAXP validator.
8. Verify whether the client uses the matching WSDL/XSD version.
9. Determine whether the bug is a non-compliant client, wrong server scope, or a breaking contract change.

Never "fix" it by changing namespaces or disabling all validation before finding the root cause.

## 24. Hands-On Practice Exercise

A SOAP system has:

~~~text
orders:v1:
  GetOrderRequest -> GetOrderResponse
  UpdateOrderRequest -> UpdateOrderResponse

billing:v1:
  GetInvoiceRequest -> GetInvoiceResponse
~~~

Requirements:

- Partner requests must conform to the XSD.
- Responses from `UpdateOrder` must be strictly validated because write data is critical.
- Responses from `GetOrder` are validated in CI/staging, and in production based on benchmark results.
- Do not use the orders schema to validate billing.
- SOAP v1/v2 contracts must be cleanly separated.
- Validation errors must not expose stack traces or sensitive data to partners.

Tasks:

1. Draw a diagram of servlet/endpoint mappings and corresponding `XsdSchema` beans.
2. Create a scope table for each request/response operation.
3. Write XSDs for at least `GetOrderRequest`/`GetOrderResponse`, including pattern and enum constraints.
4. Register `PayloadValidatingInterceptor` with both flags explicitly set for the orders group.
5. Design scope filtering for the billing group (via endpoint mapping/filter or a separate servlet context).
6. Create request fixtures: valid, missing required field, wrong namespace, wrong `xs:sequence`.
7. Intentionally emit a response with an invalid enum and confirm response validation catches it.
8. Verify request-side and server-side SOAP Faults per policy.
9. Run SOAP integration tests and an independent generated client.
10. Measure latency/CPU before and after enabling validation in production-like staging.
11. Describe a rollback plan if enabling response validation uncovers a legacy invalid XML branch.
12. Propose how to version a v2 contract without impacting v1 clients.

**Acceptance criteria:** contracts are validated in the right direction and at the right endpoint; invalid requests cause no side effects; invalid responses are never treated as valid success; Faults, performance, and versioning are controlled.

## 25. Pre-Release Checklist

- [ ] XSD/WSDL contracts and namespaces are clearly defined for every endpoint.
- [ ] `PayloadValidatingInterceptor` is registered in the proper Spring-WS interceptor chain.
- [ ] `validateRequest`/`validateResponse` are explicitly set per policy.
- [ ] XSD schemas cover all requests and responses requiring validation.
- [ ] `xs:include`/`xs:import` dependencies are resolved and verified.
- [ ] No service's schema is mistakenly applied to an unrelated endpoint.
- [ ] v1/v2 contract versions are separated properly by QName and operational routing.
- [ ] Positive/negative tests exist for both requests and responses.
- [ ] Invalid requests do not execute business logic or cause side effects.
- [ ] Invalid responses are detected and handled per policy without silently returning invalid success XML.
- [ ] SOAP Faults do not expose stack traces, tokens, or sensitive data.
- [ ] WS-Security, authorization, and XML parser hardening are tested separately.
- [ ] Performance has been measured with validation enabled on representative traffic.
- [ ] SOAP 1.1/1.2, public WSDL/XSD URLs, and independent clients have been tested.
- [ ] Regression fixtures and a rollback plan exist for migration/rollout.

## 26. Key Takeaways

- **Request validation protects inbound data; response validation protects the server's published contract to clients.**
- **`PayloadValidatingInterceptor` validates XML payloads against XSD**—it does not validate full SOAP Headers, WS-Security, or business rules.
- **Scope of application** must consider request/response direction, endpoint groups, namespaces/versions, and environments together.
- **A single global validator does not fit distinct contracts** if its schema does not cover every endpoint's messages.
- **Successful JAXB parsing/marshalling is not enough to prove XML conforms to schema**; standalone validation and negative tests are needed.
- **SOAP Faults must classify errors and protect sensitive information**; request errors and response errors carry different responsibilities.
- **Contract-first goes hand in hand with compatibility testing:** verify XSD, WSDL, SOAP runtime, and generated clients after every change.

**Self-check question:** A Spring-WS application has two namespaces: `urn:example:orders:v1` and `urn:example:billing:v1`. You register a global `PayloadValidatingInterceptor` with `orders-v1.xsd`, enabling both request and response validation. A billing client sends XML completely valid under `billing-v1.xsd` yet receives a SOAP Fault. Why is this likely a **scoping error** rather than a client payload error? Propose two configuration approaches so each endpoint uses its own schema, along with a test suite proving invalid requests are rejected while valid requests for both domains succeed.
