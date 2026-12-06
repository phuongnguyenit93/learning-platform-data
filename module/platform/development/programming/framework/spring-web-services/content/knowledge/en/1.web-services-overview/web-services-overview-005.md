# Contract-First vs. Contract-Last Design in Spring Web Services

In a SOAP system, the **service contract** specifies exactly what data is exchanged, which operations are offered, and how callers connect to the service. There are two common approaches to building that contract:

- **Contract-first**: define the service's XML interface first, then write server and client code that adheres to that interface.
- **Contract-last**, often called **code-first**: write Java classes/methods first, then use tools to derive and publish the SOAP contract from code.

This is a key architectural decision when developing with **Spring Web Services (Spring-WS)**. Spring-WS orientates SOAP service development around XML messages and fits contract-first particularly well: integration teams can agree on XSD/WSDL, generate JAXB classes, build endpoints, and test message compatibility before putting the service into operation. Subsequent topics such as SOAP Faults, interceptors, XML security, WS-Security, and certificates all build on this explicit contract foundation.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain contract-first and contract-last, and identify the **source of truth** for each approach.
2. Distinguish the roles of XSD, WSDL, JAXB, and `@Endpoint` in Spring-WS.
3. Outline a contract-first workflow from business requirements to testable SOAP messages.
4. Explain why a Spring-WS endpoint with Java annotations does **not automatically** become a JAX-WS-style code-first service.
5. Choose the right strategy when integrating enterprise systems, managing versions, and avoiding breaking client applications.

## 2. What does a SOAP contract actually include?

Suppose a sales system provides a `GetOrder` operation: a partner application sends an order ID and receives the order status. Before coding, both sides must answer: what is the root XML element name of the request, what namespace does it belong to, is `orderId` required, what values are valid for status, and at what address will callers find the service?

| Component | Function | Example in the order lookup service |
| --- | --- | --- |
| **XSD (XML Schema)** | Defines elements, types, order, cardinality, and value constraints in XML. | `GetOrderRequest` contains `orderId`; `GetOrderResponse` contains `status`. |
| **WSDL (Web Services Description Language)** | Describes operations, input/output messages, bindings, and service ports/addresses. | The `GetOrder` operation uses elements defined by the XSD. |
| **SOAP Envelope** | Wire message format consisting of an optional `Header` and a `Body`. | `Body` contains the `GetOrderRequest` element. |
| **JAXB** | Maps between Java objects and XML per the defined structure. | The `GetOrderRequest` class generated from XSD. |
| **Spring-WS endpoint** | Receives XML, routes by message, and runs business logic. | Method annotated with `@PayloadRoot` to handle `GetOrderRequest`. |

**XSD and WSDL have distinct duties.** XSD says *what structure the data has*; WSDL says *through which operations, bindings, and endpoints the service exchanges that data*. Neither a Java class, an XSD file, nor a WSDL should be treated as a full replacement for the other two.

In WSDL 1.1, the following components commonly appear:

```text
wsdl:definitions
├── wsdl:types        → data schemas (typically embedding/referencing XSD)
├── wsdl:message      → elements used for messages
├── wsdl:portType     → abstract operations and input/output
├── wsdl:binding      → protocol, SOAP style, message wrapping
└── wsdl:service      → concrete port and connection address
```

A stable contract enables callers to write clients in Java, .NET, or other technologies without needing to know how the server organizes classes, packages, or databases.

## 3. Two workflows and where the source of truth lives

```mermaid
flowchart TD
    A["Business requirements and integration conventions"] --> B{"Choose design approach"}
    B -->|Contract-first| C["Design XSD and WSDL contract"]
    C --> D["Generate/map JAXB and implement Spring-WS endpoint"]
    D --> E["Test messages against the contract"]
    B -->|Contract-last / code-first| F["Design Java API and data types"]
    F --> G["Tooling generates XSD/WSDL from code"]
    G --> H["Review output contract and test clients"]
    E --> I["Partner system integration"]
    H --> I
```

**Contract-first** has the dependency direction: integration requirements → XML Schema/WSDL → implementation code. The contract must be vetted by partners before or concurrently with development; internal Java changes must not silently alter the public XML.

**Contract-last** reverses the dependency direction: Java API/objects → mapping tools → XSD/WSDL. This direction can start fast when all consumers are controlled by the same team. Renaming Java fields, changing annotations, or upgrading WSDL-generation tooling can unintentionally change the contract.

> **Key distinction:** Having Spring-WS generate a **WSDL from a pre-designed XSD** is still contract-first. "Having an auto-generated WSDL file" does not equal "code-first"; check whether tooling generates from **Java code** or from an **already-finalized XML Schema**.

## 4. Implementing a contract-first flow with Spring-WS

The example below uses a SOAP 1.1 order lookup service. To keep the example focused, it uses a single request–response operation without real persistence. In an actual project, sample files live at `src/main/resources/xsd/orders.xsd`, while Java classes belong to application packages.

### Step 1 — Define the business contract

- Operation: look up an order by `orderId`.
- Request: `GetOrderRequest` must carry an `orderId` between 1 and 40 characters long.
- Response: `GetOrderResponse` returns `orderId` and `status` in `PENDING`, `CONFIRMED`, `CANCELLED`.
- Version 1 namespace: `https://example.com/orders/v1` (an identifier URI, not necessarily a reachable URL).
- Order-not-found case: requires a dedicated error strategy, such as a SOAP Fault with a stable business error code.

Agreeing early on element names, namespaces, required rules, and errors avoids each side assuming a different data shape.

### Step 2 — Write the XSD before writing the endpoint

File `orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderId">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="40"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatus">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="CONFIRMED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderId"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderId"/>
                <xs:element name="status" type="tns:OrderStatus"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Notes on reading the schema:

- `targetNamespace` defines the identifier of elements/types published by the schema; this URI must match the namespace handled by the endpoint.
- `elementFormDefault="qualified"` requires local elements such as `orderId` and `status` to belong to the schema's namespace. XML **prefixes** can vary, but the **namespace URI** must match.
- `xs:sequence` enforces element order; `minOccurs` defaults to `1`, so `orderId` is required.
- `xs:minLength` only blocks zero-length strings; if business rules forbid whitespace-only values, add an appropriate restriction or business check.
- An enumeration list closes the set of valid values; adding a new status can break clients generated with the old enum, even if it is "just adding a value".

**Schema validity does not imply business validity.** XSD verifies message shape; business code must still check order existence, access rights, data limits, and contextual rules.

### Step 3 — Publish the WSDL from the schema

Spring-WS provides `DefaultWsdl11Definition` to create a basic WSDL 1.1 from an XSD. With `Request`/`Response` suffix conventions, it recognizes input/output message pairs and generates the `GetOrder` operation.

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
public class OrdersSoapConfiguration {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        var definition = new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setTargetNamespace("https://example.com/orders/v1");
        definition.setLocationUri("/ws");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
```

**Prerequisites for the example to run:** the application needs the Spring-WS dependency, a SOAP/JAXB processing stack compatible with the Spring version in use, and a `MessageDispatcherServlet` mapped to `/ws/*` (auto-configured or explicitly registered depending on application setup). Under common setup, the WSDL bean named `orders` is published at a path like `/ws/orders.wsdl`. The actual address depends on servlet mapping, context path, and reverse proxies.

Generating WSDL from XSD is convenient to start with, yet for approved partner contracts many systems choose to **store and publish a static WSDL**. That allows exact control over `binding`, `soapAction`, `service`/`port` names, addresses, imports, and fault definitions. Do not rely on WSDL regeneration always producing byte-identical output across configuration changes or library upgrades.

### Step 4 — Generate JAXB classes from the XSD

Run an XJC/JAXB tool compatible with your project's JDK and Jakarta XML Binding version to generate mapping types. Illustrative output:

```text
orders.xsd
   └── XJC/JAXB
       ├── GetOrderRequest
       ├── GetOrderResponse
       ├── OrderStatus
       └── ObjectFactory
```

The `GetOrderRequest`/`GetOrderResponse` classes represent the public XML structure; the application can map them to its own business model. **Do not manually edit generated JAXB code**, as the next generation pass will overwrite edits. Customize via the schema, binding files, or application-owned adapter/mapper classes.

When using Spring Boot 3/Spring Framework 6 or newer, pay attention to the `jakarta.xml.bind.*` API stack; older projects may still use `javax.xml.bind.*`. Mixing the two API stacks or using an incompatible XJC plugin easily causes compile or marshal/unmarshal errors.

### Step 5 — Build a Spring-WS endpoint around XML elements

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NAMESPACE = "https://example.com/orders/v1";

    private final OrderQueryService orderQueryService;

    public OrderEndpoint(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @PayloadRoot(namespace = NAMESPACE, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        // OrderQueryService is the business service implemented by the application.
        var order = orderQueryService.findById(request.getOrderId());

        var response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setStatus(OrderStatus.fromValue(order.status()));
        return response;
    }
}
```

The snippet assumes `OrderQueryService.findById` returns a DTO with `id()` and `status()`, where `status()` is a string matching an enum value in the XSD. `GetOrderRequest`, `GetOrderResponse`, `OrderStatus`, and their imports come from generated JAXB code. In a real project, implement the business service, mappers, and error handling for missing orders.

Spring-WS routes endpoints based on the **QName of the root element inside the SOAP Body**, consisting of `{namespace URI}localPart`. Here the request QName is `{https://example.com/orders/v1}GetOrderRequest`. The Java method name `getOrder` and Java package names play no part in identifying the message on the wire.

### Step 6 — Observe the actual XML exchanged

A SOAP 1.1 request valid under the schema above:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="https://example.com/orders/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2026-001</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

Response:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                  xmlns:ord="https://example.com/orders/v1">
    <soapenv:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-2026-001</ord:orderId>
            <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

To test manually, save the request as `request.xml` and send it to the configured endpoint:

```bash
curl -X POST http://localhost:8080/ws \
  -H 'Content-Type: text/xml; charset=utf-8' \
  --data-binary @request.xml
```

The command above applies to SOAP 1.1. If the contract specifies a `SOAPAction`, the client must send the matching header; SOAP 1.2 uses a different media type (`application/soap+xml`) and must be configured accordingly. Do not rely solely on HTTP 200: verify response elements, namespaces, schema conformance, and SOAP faults against the contract.

## 5. What does contract-last/code-first look like?

In code-first, the team writes methods, data classes, and annotations first. A JAX-WS-capable runtime can inspect Java interfaces to produce WSDL/XSD. The following example only illustrates **code-first thinking with JAX-WS**, **not a Spring-WS endpoint**:

```java
import jakarta.jws.WebMethod;
import jakarta.jws.WebService;

@WebService(
    name = "OrderPortType",
    targetNamespace = "https://example.com/orders/v1"
)
public interface OrderSoapApi {

    @WebMethod(operationName = "GetOrder")
    GetOrderResponse getOrder(GetOrderRequest request);
}
```

When deploying this interface on a compatible JAX-WS runtime, the toolchain can generate messages, types, and WSDL following runtime mapping rules, annotations, and JAXB configuration. **The example is not self-contained:** you still need an implementation class, data DTOs/annotations, a runtime, and endpoint publishing configuration. The generated XML structure can differ from the XSD in the previous section, such as wrapping messages around method and parameter names.

With **Spring-WS**, `@Endpoint`, `@PayloadRoot`, `@RequestPayload`, and `@ResponsePayload` exist to **process XML payloads**. They do **not** generate a code-first XSD/WSDL contract from Java method signatures the way a JAX-WS runtime can. Even if you write `@Endpoint` first and then design the XSD and declare `DefaultWsdl11Definition`, contract publishing still takes the XML Schema as input. Never promise that "Spring-WS automatically infers WSDL from any endpoint class."

Where control is easily lost with code-first:

1. **XML names and structures depend on the generator.** Changing signatures, parameter names, annotations, or toolchain versions can alter the external messages.
2. **Java types do not express every integration rule.** For example, `String orderId` alone does not express a 40-character limit, namespaces, and fault rules the way a vetted schema does.
3. **Cross-platform interoperability needs verification.** The contract might work with clients generated by the same tool yet fail on .NET clients or partner clients.
4. **Contract documentation may arrive late.** Service consumers only see what the runtime emits after the API is written, making changes on their end costlier.

Code-first still has its place: rapid prototyping, internal systems where one team owns both server and client, or when an organization's workflow actively governs the generated WSDL as a versioned, tested artifact.

## 6. Comparison to guide your choice

| Criterion | Contract-first | Contract-last/code-first |
| --- | --- | --- |
| Source of truth | Agreed XSD/WSDL. | Java API and contract-generation config. |
| Starting point | Design XML messages, operations, faults, namespaces. | Design Java classes, interfaces, methods. |
| Internal Java changes | Contract can stay intact if mapping is unchanged. | Risk of changing the contract upon regeneration. |
| XML control | Explicit control over elements, types, `minOccurs`, order, namespaces. | Depends on annotations and mapping tools. |
| Multi-technology integration | Well suited since the contract is language-independent. | Requires extra checks on generated output and compatibility. |
| Initial startup time | Requires earlier schema discussion and design. | Often faster to build an initial prototype. |
| Strength in Spring-WS | Fits payload-based routing; supports publishing WSDL from XSD. | Not an automatic code-first flow on `@Endpoint`; requires another toolchain to emit WSDL from Java. |
| Primary risk | Overly rigid contract, poor expression of needs, or weak version governance. | Drift between code and contract, unintended XML changes. |

**Recommendation:** For enterprise SOAP services with external consumers, multiple implementation teams, long-lived contracts, and compatibility test requirements, prefer **contract-first**. For short-lived experiments or internal systems owned by a single team, **code-first** can be acceptable if the generated WSDL is still reviewed, versioned, and tested over the wire.

## 7. Contract governance to avoid breaking clients

With SOAP, Java classes can change invisibly to clients; even a tiny public XML change can impact numerous integrations.

### Namespaces, QNames, and compatibility

The following changes are usually **breaking** or high-risk:

- Renaming the root element from `GetOrderRequest` to `FindOrderRequest` or changing `targetNamespace`, causing existing QNames to stop matching the endpoint.
- Reordering elements in `xs:sequence`, changing `xs:string` to `xs:int`, or making an optional field required.
- Removing an enum value or returning a new enum value that older clients do not handle.
- Switching from SOAP 1.1 to SOAP 1.2, or altering binding/`SOAPAction` while legacy clients still use the previous format.
- Modifying WSDL service/port/address or security policies without notifying and testing with existing partners.

Sometimes adding an element with `minOccurs="0"` can be schema-compatible; however, generated clients or strict XML validators may still be affected. Therefore, **never conclude compatibility solely because the XSD remains valid**; test against real clients and legacy XML samples.

When an incompatible change is necessary, the safe option is typically to release a new namespace/contract such as `.../v2`, keep the old endpoint version running during a transition period, announce deprecation milestones, and supply sample requests/responses per version. URIs containing `/v1` or `/v2` are only a convention; routing and compatibility guarantees must be enforced in deployment.

### Preventing drift between schema, WSDL, and code

A contract-first project needs clear governance rules:

1. Store published XSDs and WSDLs in version control with change history.
2. Generate JAXB classes from the approved schema source; never edit generated classes directly.
3. During builds or CI, validate schemas and diff the published contract against the approved baseline (if file-level stability is required).
4. Test XML messages independently of Java objects, especially namespaces, order, and required fields.
5. Give partners an interoperability test window before changing contracts in production.

Spring-WS can use `PayloadValidatingInterceptor` or `SchemaValidatingInterceptor` depending on payload validation needs. Validators catch XSD-invalid XML at the service boundary, yet do not replace authorization checks, business logic, message size limits, or client testing.

## 8. Multi-layer contract-first testing

Contract correctness should be judged by **observable behavior on the wire**, not only Java unit tests.

| Test layer | Question to answer | Execution tip |
| --- | --- | --- |
| Schema check | Does XML match order, types, namespaces, and constraints? | Validate sample requests/responses against XSD; add samples missing `orderId`, bad enum, bad namespace. |
| Endpoint test | Does it route to the right QName and return the expected payload? | Use Spring-WS `MockWebServiceClient` or equivalent tests with real SOAP requests. |
| WSDL contract test | Do `operation`, binding, service/port, and address match what is published? | Inspect the deployed WSDL; compare against the project's canonical WSDL. |
| Client test | Can a client generated from WSDL marshal/unmarshal both ways? | Use `WebServiceTemplate` or partner Java/.NET client; execute real requests/responses. |
| Fault test | Do order-not-found, bad XML, or system errors produce the right fault? | Send negative cases; verify SOAP Fault code, reason, and detail per policy. |
| Security test | Are transport and message policies enforced? | Verify TLS, authentication, WS-Security/signatures if required by the integration contract. |

Three minimal test cases for the example:

```text
Case A — valid:
  Body = {https://example.com/orders/v1}GetOrderRequest
  orderId = ORD-2026-001
  → returns GetOrderResponse with valid orderId and status.

Case B — schema violation:
  orderId = "" (empty string)
  → rejected when XSD validation is enabled.

Case C — wrong namespace:
  Body = {https://example.com/orders/v2}GetOrderRequest
  → does not match v1 @PayloadRoot; verify error fault/response handling.
```

In real testing, distinguish XML validation errors, missing-endpoint errors, and business errors. Each category can map to a different SOAP Fault; **never assume** every case returns the same HTTP status or the same fault detail.

### Data contracts alone are not enough for security

XSD primarily describes the **SOAP Body**; requirements for authentication, timestamps, digital signatures, or message encryption usually involve **SOAP Headers and WS-Security**, sometimes expressed via policies attached to WSDL. TLS certificates authenticate/protect the transport channel, whereas WS-Security signatures can protect message contents across intermediaries. Depending on architecture, both may be needed alongside access control and secure XML parser settings.

When designing contract-first, document with partners the SOAP version, security standard, required headers, fault handling, and message limits. Successfully generating a client from a WSDL is **not enough** to prove it interacts correctly or securely in an enterprise environment.

## 9. Selection scenarios and migration paths

**Scenario A — Bank integrating long-term partners:** Java/.NET systems across organizations must sustain transactions for years. Lock XSD/WSDL and sample messages first; test each partner's client; release a new version for breaking changes. This is the classic sweet spot for contract-first.

**Scenario B — Internal experimental service:** One team builds both server and client to validate a business idea quickly. Code-first tooling can spin up the service rapidly; before expanding to external partners, save the generated WSDL, review the data structures, and transition to a stable contract governance process.

**Scenario C — Migrating a legacy code-first system to Spring-WS:** Extract the WSDL/XSD currently consumed by clients, collect real SOAP messages, identify discrepancies/exceptions, and lock that contract as the input. Next, generate JAXB classes, write Spring-WS endpoints with matching `@PayloadRoot`, map exceptions to SOAP Faults, and run regression tests against legacy clients. **Do not redesign XML from the current Java model** if the goal is preserving external compatibility.

## 10. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`@Endpoint` auto-generates WSDL from Java methods." | Spring-WS processes SOAP messages and typically publishes WSDL from configured schemas/definitions; JAX-WS code-first is a different model. |
| "Using `DefaultWsdl11Definition` means code-first." | If the input is a team-designed XSD, it is contract-first with automated WSDL generation. |
| "`GetOrderRequest` can be replaced with any class name." | Spring-WS routes by QName in the SOAP Body. Renaming internal classes must not arbitrarily rename XML elements. |
| "Valid XSD means business logic and security are safe." | XSD only validates XML structure/values within its expressive power; you still need business validation, auth, WS-Security/TLS, and negative tests. |
| "Adding an optional field or enum value is always safe." | You must test generated clients and actual validation rules; some clients reject new data. |
| "Regenerating WSDL on every deploy carries no risk." | Configs, toolchains, and publishing environments can alter the contract; check for drift and manage versions. |

## 11. Self-check questions

1. If two applications in different languages must agree on SOAP before writing the server, which approach do you choose? Who approves the XSD/WSDL?
2. In the `GetOrderRequest` example, if a client sends the right element name with namespace URI `/v2`, will the current `@PayloadRoot` handle it? Why?
3. `DefaultWsdl11Definition` takes `orders.xsd` to generate a WSDL. Is this contract-first or contract-last?
4. What can happen to a client when `OrderStatus` adds `RETURNED`, yet the legacy client only defines three enum values?
5. Why are both `MockWebServiceClient` tests and tests using a client generated from the partner's WSDL valuable, even if Java endpoint unit tests already pass?

**Conclusion:** In Spring Web Services, treat the message structure and SOAP contract as a public interface independent of Java implementation details. Contract-first is especially valuable when long-term compatibility, strict XSD/WSDL control, and enterprise integration are required. Contract-last helps get started quickly in suitable contexts, yet the resulting WSDL/XSD must still be reviewed and protected like a real API.
