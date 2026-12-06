# Testing Boundary Values, Invalid Data, and Contract-Violating Responses

## 1. Why Must Contract-First SOAP Also Test Failure Cases?

In **Spring Web Services (Spring-WS)**, a **contract-first** SOAP service typically publishes an **XSD** to define XML element QNames, datatypes, order, and occurrence bounds, while the **WSDL** defines operations, messages, and SOAP bindings. XJC can generate JAXB classes from the XSD; server endpoints and SOAP clients use JAXB/OXM or direct XML handling to exchange messages.

A test suite that only sends "clean" happy-path messages and checks that a response came back is **insufficient**. In enterprise integrations, failures can come from:

- **Boundary data:** monetary amount `0`, exceeding precision by one smallest unit, identifiers at exact max length, lists at exact `maxOccurs`, omitted optional elements, Unicode characters, and timestamps on timezone boundaries.
- **Invalid data:** non-well-formed XML, wrong namespaces, broken `xs:sequence` order, unsupported enums, negative numbers, malformed dates, unknown elements, extra structure, or payloads crafted to overload parsers.
- **Contract-violating responses:** server returns XML with a QName mismatching the WSDL, a new enum unknown to legacy clients, missing required elements, wrong amount types, inconsistent SOAP Faults, or content modified outside signature scope.
- **Business/security errors despite schema-valid XML:** partner holds a valid identity yet lacks permission to view the order; retried requests cause duplicate processing; tokens are expired; signatures cover a different XML node than the one actually processed.

**Goal:** catch these cases **before** partner clients fail JAXB unmarshalling, misprocess data, suffer data leaks, or record corrupted transactions.

### Learning Objectives

After this lesson in the `SPRING_WEB_SERVICES` **Data Validation** chapter, you will be able to:

1. Distinguish testing **well-formed XML**, **SOAP protocol**, **XSD schemas**, **JAXB bindings**, **business logic**, **security**, and **contract compatibility**.
2. Design boundary-value, equivalence-partition, and negative test matrices from XSD facets.
3. Validate both **inbound requests** and **server-emitted responses**, including invalid responses that JAXB could still parse.
4. Configure `PayloadValidatingInterceptor` in Spring-WS and understand the limits of validating at only one layer.
5. Use JAXP `Schema`/`Validator`, `MockWebServiceClient`, and SOAP client mocks to test independently of business logic.
6. Test SOAP Faults, QNames, WS-Security, XML security, certificates, optional fields, and compatibility with released clients.

## 2. Six Testing Layers That Should Not Be Conflated

An XML document can pass one layer while failing another. For example, a request with matching closing tags and the right QName may still omit a required field, or include every field while the caller lacks access rights.

```mermaid
flowchart TD
    A["SOAP request / response"] --> B["1. XML well-formed & parser safety"]
    B --> C["2. SOAP Envelope / Header / Body protocol compliance"]
    C --> D["3. QName and XSD contract validation"]
    D --> E["4. JAXB/OXM or direct XML binding"]
    E --> F["5. Authentication, authorization, and business logic"]
    F --> G["6. Client/server compatibility and operations"]
```

This is a **responsibility model**, not a rigid sequence imposed on every stack. For WS-Security-encrypted messages, infrastructure must decrypt/verify before the application sees the payload to validate; parsers also process certain structures before interceptors run.

| Layer | Question | Example Failure |
| --- | --- | --- |
| **XML syntax / parser** | Is XML well-formed and safely parsed? | `<ord:orderId>ABC` unclosed tag; blocked XXE/DTD. |
| **SOAP protocol** | Are Envelope, Body, Header, SOAP version right? | SOAP 1.2 Envelope sent to SOAP 1.1-only endpoint. |
| **XSD contract** | Are QNames, order, types, enums, cardinality, facets valid? | `status=UNKNOWN`, `amount=-1`, missing `orderId`. |
| **JAXB/OXM** | Does XML map cleanly to/from contract-generated Java objects? | Missing `@XmlRootElement` or wrong `JAXBElement`/context. |
| **Business & security** | Is caller authorized? Is the transaction valid? | Viewing another customer's order despite valid ID format. |
| **Compatibility** | Do legacy clients, other WSDL versions, and gateways behave as promised? | Response adds a new element breaking clients generated from old XSDs. |

**Two mandatory rules:**

1. **Successful `JAXB unmarshal` does not prove the XML passed full XSD validation.** Some bindings still instantiate objects when optional/required elements are missing if schema validation is disabled.
2. **Successful XSD validation does not prove the caller is authenticated or authorized.** XML contracts express structure and data constraints, not full authorization policies or business side effects.

## 3. Setting Up a Sample Contract to Derive Test Cases

For reproducible testing, start from the **approved XSD** rather than inferring valid values from current Java DTOs. Suppose an order-lookup SOAP service publishes namespace:

```text
https://example.com/orders/v1
```

Sample schema `src/main/resources/xsd/orders-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderCodeType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{6}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="CONFIRMED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="AmountType">
        <xs:restriction base="xs:decimal">
            <xs:minInclusive value="0"/>
            <xs:totalDigits value="8"/>
            <xs:fractionDigits value="2"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="NoteType">
        <xs:restriction base="xs:string">
            <xs:maxLength value="80"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="TagType">
        <xs:restriction base="xs:string">
            <xs:pattern value="[A-Z]{2,10}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderCodeType"/>
                <xs:element name="includeTags" type="xs:boolean"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderCodeType"/>
                <xs:element name="status" type="ord:OrderStatusType"/>
                <xs:element name="amount" type="ord:AmountType"/>
                <xs:element name="estimatedAt" type="xs:dateTime"
                            minOccurs="0"/>
                <xs:element name="note" type="ord:NoteType"
                            minOccurs="0" nillable="true"/>
                <xs:element name="tag" type="ord:TagType"
                            minOccurs="0" maxOccurs="3"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

This XSD is tailored for **learning validation** and omits full domain constraints: `amount` specifies no currency; `estimatedAt` does not require a timezone; the XSD does not specify which orders a caller may read. Real contracts must add those elements along with WSDL operations, SOAP Faults, and security policies.

### 3.1. Minimal Valid Request

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-000000</ord:orderId>
</ord:GetOrderRequest>
```

Omitting `includeTags` is valid because `minOccurs="0"`. In contrast, `orderId` is required and must match `ORD-[0-9]{6}`.

### 3.2. Minimal Valid Response

```xml
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-000000</ord:orderId>
    <ord:status>PENDING</ord:status>
    <ord:amount>0.00</ord:amount>
</ord:GetOrderResponse>
```

This response is schema-valid: `amount=0` is allowed by `minInclusive=0`; `estimatedAt`, `note`, and `tag` may all be omitted.

### 3.3. Response with Optional Fields and Boundary Values

```xml
<ord:GetOrderResponse
    xmlns:ord="https://example.com/orders/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
    <ord:orderId>ORD-999999</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
    <ord:amount>999999.99</ord:amount>
    <ord:estimatedAt>2026-12-31T23:59:59+07:00</ord:estimatedAt>
    <ord:note xsi:nil="true"/>
    <ord:tag>VIP</ord:tag>
    <ord:tag>EXPORT</ord:tag>
    <ord:tag>PRIORITY</ord:tag>
</ord:GetOrderResponse>
```

Here:

- `999999.99` has **8 significant digits** and **2 decimal places**, matching the sample facets.
- `note` permits `xsi:nil="true"` because `nillable="true"` is declared.
- Three `tag` elements hit the **exact upper bound** of `maxOccurs="3"`.
- `estimatedAt` carries an offset, though `xs:dateTime` alone does not compel partners to send a timezone; if business logic requires an explicit offset, add an appropriate policy/type/constraint.

## 4. Techniques for Designing Boundary Data from XSD

**Boundary Value Analysis (BVA)** targets points right on boundaries; **Equivalence Partitioning** divides inputs into valid and invalid classes. In XSD, many boundaries are directly encoded by facets.

### 4.1. Partition Table per Rule

| XSD Rule | Valid Boundary Values | Invalid Boundary Values | What to Verify |
| --- | --- | --- | --- |
| `OrderCodeType` pattern `ORD-[0-9]{6}` | `ORD-000000`, `ORD-999999` | `ORD-00000`, `ORD-1000000`, `ord-123456` | Length, uppercase prefix, exact digit count. |
| `AmountType minInclusive=0` | `0`, `0.01` | `-0.01` | Lower bound includes 0; do not reject 0 when contract permits it. |
| `fractionDigits=2` | `1.23` | `1.234` | Decimal precision; use a non-zero third decimal digit for clear testing. |
| `totalDigits=8` | `999999.99` | `9999999.99` | Total significant digits, not string length including the decimal point. |
| `OrderStatusType` enum | `PENDING`, `CONFIRMED`, `CANCELLED` | `UNKNOWN`, `confirmed` | Closed value set and case sensitivity. |
| `includeTags minOccurs=0` | Element absent | Two `includeTags` elements | Absence allowed, repetition forbidden. |
| `note minOccurs=0 nillable=true` | Absent, `xsi:nil="true"`, empty string | Text longer than 80 characters | Distinguish **missing**, **nil**, **empty**, and populated values. |
| `tag minOccurs=0 maxOccurs=3` | 0, 1, or 3 tags | 4 tags | Occurrence count, not just per-tag values. |
| `TagType` pattern `[A-Z]{2,10}` | `AB`, 10 uppercase letters | `A`, 11 uppercase letters, `abc` | Combined length and character set bounds. |
| `estimatedAt xs:dateTime` | `2026-12-31T23:59:59+07:00` | `2026-13-01T10:00:00Z` | Month 13 is invalid; timezone semantics are separate. |

Do not test only one generic bad value. **Each facet needs at least one on-boundary case, one just-outside-boundary case, and one representative interior case**; e.g., negative amounts, too many integer digits, and too many fractional digits detect distinct defects.

### 4.2. Remember the Difference Between Value and Lexical Representation

For `xs:decimal`, one numeric value can have multiple string representations; when testing `fractionDigits` or `totalDigits`, **never replace schema checks with a hand-rolled regex on string length** assuming equivalent behavior. XML Schema evaluates rules over the value/type space and facets.

Similarly, `xs:dateTime` can express the same absolute instant using different offsets. Two different date strings are not necessarily two different instants. When business logic compares "before/after", separate **lexical validation** from **domain instant/zone comparison**.

### 4.3. Optional, Nil, and Empty Are Three Distinct States

```xml
<!-- 1. Absent: ord:note is omitted. -->
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-123456</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
    <ord:amount>10.00</ord:amount>
</ord:GetOrderResponse>
```

```xml
<!-- 2. Nil: element present with no value per XSD. -->
<ord:note xmlns:ord="https://example.com/orders/v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:nil="true"/>
```

```xml
<!-- 3. Empty: element present with empty string. -->
<ord:note xmlns:ord="https://example.com/orders/v1"></ord:note>
```

The last two `note` snippets only show **child-element syntax**, not standalone `GetOrderResponse` documents. The sample XSD allows all three states at the `note` slot of the response. JAXB may map some cases to `null` or `JAXBElement<?>` depending on bindings; tests must therefore check the **wire XML format**, not merely `assertNull` on objects.

### 4.4. Commonly Overlooked Boundary Combinations

- Optional element placed in the **right slot** of `xs:sequence` versus inserted in the wrong position.
- Element carrying `xsi:nil="true"` when `nillable` defaults to `false`.
- Leading/trailing whitespace in pattern-constrained fields; never rely on implicit trimming.
- Lists with exact `maxOccurs` versus **exceeding by exactly one item**.
- XSD `boolean` lexical forms (`true`/`false`/`1`/`0`) versus `"yes"`.
- Monetary values at `0`, near `0`, near upper bounds, and with high decimal precision.
- Boundary dates with offsets, leap years, and midnight rollovers across timezones.
- Properly escaped `&`, `<`, or Unicode characters versus accidental injected markup.

## 5. Invalid Data: Crafting Test Cases by Error Layer

### 5.1. Non-Well-Formed XML

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-123456
</ord:GetOrderRequest>
```

Missing closing tag `</ord:orderId>`. The parser can reject this **before** endpoint mapping, JAXB, or `PayloadValidatingInterceptor` runs. Tests must verify safe server rejection without assuming every parser failure routes through the business exception resolver.

### 5.2. Wrong QName and Namespace

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v2">
    <ord:orderId>ORD-123456</ord:orderId>
</ord:GetOrderRequest>
```

The local name is still `GetOrderRequest`, yet the actual QName is `{https://example.com/orders/v2}GetOrderRequest`. It **will not match** a `@PayloadRoot` expecting the v1 namespace.

Distinguish:

- **No matching endpoint** due to wrong Body root QName.
- **Endpoint matched** yet inner content violates schema.
- **Wrong SOAP Envelope version**, failing before endpoint selection.

These failures can yield different Faults/HTTP statuses depending on configuration. Never arbitrarily change v1 mapping to v2 to "fix" a client sending the wrong contract.

### 5.3. Wrong Order and Cardinality in `xs:sequence`

```xml
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:status>CONFIRMED</ord:status>
    <ord:orderId>ORD-123456</ord:orderId>
    <ord:amount>10.00</ord:amount>
</ord:GetOrderResponse>
```

Each individual value looks valid, yet the **order** of `status` and `orderId` breaks `xs:sequence`. Tests that only check text substrings or parse XML into an unordered map miss this bug.

Similarly, sending four `tag` elements when `maxOccurs=3` or two `status` elements instead of one is a cardinality violation, even if every text value matches the enum.

### 5.4. Unknown Elements and Open Schemas

```xml
<ord:GetOrderResponse
    xmlns:ord="https://example.com/orders/v1"
    xmlns:ext="https://partner.example.com/ext/v1">
    <ord:orderId>ORD-123456</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
    <ord:amount>10.00</ord:amount>
    <ext:warehouseCode>HCM-01</ext:warehouseCode>
</ord:GetOrderResponse>
```

The sample XSD **has no `xs:any`**, so `ext:warehouseCode` at the end of the response is **invalid**. A JAXB runtime might silently ignore or retain unknown elements depending on settings; instantiating a Java object does not prove the response matches the contract.

If another schema includes `xs:any` in an extension region, separately test `namespace`, `processContents=strict/lax/skip`, `minOccurs`/`maxOccurs`, and semantics. A wildcard **does not automatically make a mandatory extension backward-compatible**.

### 5.5. Lexical Space and Datatype Errors

Example response containing:

```xml
<ord:amount xmlns:ord="https://example.com/orders/v1">
    12,50
</ord:amount>
```

Commas are not valid `xs:decimal` syntax in XML Schema; a compliant parser must not interpret decimals using the server's locale. `12.50` is valid, whereas `12,50` is invalid for `xs:decimal`. Other invalid cases to test:

| Type | Valid per XSD Type | Invalid Examples |
| --- | --- | --- |
| `xs:boolean` | `true`, `false`, `1`, `0` | `yes`, `TRUE`. |
| `xs:decimal` | `12.50` | `12,50`, `NaN`. |
| `xs:dateTime` | `2026-12-31T23:59:59Z` | `2026-13-01T23:59:59Z`. |
| `OrderStatusType` enum | `PENDING` | `DELIVERED`, `pending`. |
| `OrderCodeType` | `ORD-123456` | `123456`, `ORD-12A456`. |

Schema tests must use XML's **lexical space**, not Java/UI locale parsers/formatters. When mapping `xs:dateTime` to `Instant` or `LocalDateTime` in domain models, define offset/timezone conventions and test them separately; a lexically valid date string does not guarantee the intended time semantics.

### 5.6. Business-Invalid Despite Schema-Valid Data

Consider request:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-654321</ord:orderId>
</ord:GetOrderRequest>
```

The ID format is valid, yet the order may belong to another account. A test invoking only the schema validator will **PASS**, whereas authorization tests must prove the application service **returns no data** when the caller lacks permission.

Business cases to keep distinct from schema errors:

- Order does not exist, was cancelled, or is not yet released.
- Order status is enum-valid yet incompatible with the requested operation.
- Estimated delivery time lies in the past, exceeds SLA, or violates timezone policy.
- Replayed request causing duplicate side effects on write operations.
- Caller holds a valid certificate yet lacks access to the specific resource.

Separating these cases supports stable **SOAP Faults and business error codes**, instead of lumping everything into "invalid XML".

## 6. Testing Contract-Violating Responses: The Most Commonly Missed Area

Many teams validate only **inbound requests** and assume server responses are always valid because Java code produced them. That assumption is unsafe:

- A mapper can emit a new enum absent from client schemas.
- A constructed JAXB object can omit a required field or carry a value violating an XSD facet.
- Hand-written DOM/StAX code can emit the wrong namespace or element order.
- An interceptor/transformer can alter the response after marshalling.
- The server deployed contract v2 while still exposing WSDL v1 to some partners.
- A SOAP Fault is constructed with a structure or `detail` inconsistent with published agreements.

**If older clients reject the response or misread data, the producer still has a contract bug** even if the endpoint succeeded with HTTP "200 OK".

### 6.1. Response Missing a Required Field

```xml
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-123456</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
</ord:GetOrderResponse>
```

`amount` is required by the XSD yet omitted. Some unmarshalling paths still create a Java object with `amount=null` when schema validation is off; tests merely checking "no Java exception thrown" are not enough.

**Expectation:** catch invalid responses before publishing; when a valid response cannot be emitted, the server must follow an explicit error strategy (such as a server-side SOAP Fault) rather than silently sending broken XML or a half-formed SOAP Body.

### 6.2. Response Containing an Out-of-Contract Enum

```xml
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-123456</ord:orderId>
    <ord:status>REFUNDED</ord:status>
    <ord:amount>10.00</ord:amount>
</ord:GetOrderResponse>
```

`REFUNDED` is absent from the sample XSD enumeration. Even if the Java domain has a refunded state, the v1 SOAP contract mapper must emit an **agreed valid public value** or publish a new contract version. Never leak internal states into XML expecting v1 JAXB clients to "figure it out".

Even adding a new enum value to a newer XSD does not ensure clients generated from the **older XSD** can read it: test legacy consumers. This is a **breaking change** even when the root QName stays identical.

### 6.3. Responses with Wrong Namespace, Order, or Cardinality

Outbound failures worth testing:

1. Root `<GetOrderResponse>` **with no namespace declaration**.
2. Root carrying `https://example.com/orders/v2` while WSDL advertises v1.
3. `amount` appearing before `status`, violating `xs:sequence`.
4. Two `status` elements.
5. Four `tag` elements when `maxOccurs=3`.
6. `note` with `xsi:nil="true"` alongside text or child elements, violating nil rules.
7. Negative `amount`, excessive precision, or Java `double` rounding artifacts violating contract.
8. `estimatedAt` with invalid lexical syntax or wrong timezone mapping.

Response tests must verify both **QNames and content**. A single assertion like `response.getStatus() == CONFIRMED` misses wrong namespaces and element order on the wire.

### 6.4. Server Response Validation and Client Response Validation Differ

| Location | Purpose | Caveat |
| --- | --- | --- |
| **Server – before sending** | Catch mapper/marshaller bugs and prevent emitting schema-invalid responses. | Verify exact failure behavior: logging, Fault, blocking send, whether DB already committed. |
| **Client – after receiving** | Protect consumers from untrusted messages or contract drift. | Cannot fix producer bugs; needs clear detection, rejection, and error reporting rules. |
| **Offline contract test** | Validate response XML fixtures/snapshots against the released XSD. | Does not replace testing transport, SOAP Headers, WS-Security, and runtime state. |

**Important:** never assume turning on `setValidateResponse(true)` on every interceptor **automatically emits a clean SOAP Fault and suppresses the bad response**. Failure behavior depends on the interceptor class, Spring-WS version, and pipeline. Test **what actually goes over the wire**, error logs/metrics, request termination, and Fault policy. If side effects happened before catching the bad response, also address **atomicity/transactions** and compensation.

### 6.5. Testing Consumers Against an Intentionally Invalid Mock Response

Assume the real server is fine. In SOAP client tests, configure a mock server returning:

```xml
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-123456</ord:orderId>
    <ord:status>UNKNOWN</ord:status>
    <ord:amount>12.345</ord:amount>
</ord:GetOrderResponse>
```

This response intentionally injects **two independent violations**: enum `UNKNOWN` and `fractionDigits` exceeding 2. Verify:

- A standalone schema validator rejects it.
- The JAXB client may throw a binding error or partially map depending on runtime; **never substitute one runtime's quirk for schema proof**.
- The client classifies this as an **invalid response/contract violation**, not "order not found" or normal business success.
- Logs/telemetry leak no sensitive data; retries cause no side effects violating operation semantics.

Maintain fixtures isolating **one error each** alongside multi-error fixtures, because validators may stop at the first error and leave remaining branches untested.

## 7. Configuring Schema Validation in Spring-WS

Spring-WS provides `PayloadValidatingInterceptor` for SOAP servers. It validates XML payloads against a provided schema. However, **having an XSD on the classpath does not enable validation**; the interceptor must be instantiated and **registered in the chain** that requests actually traverse.

### 7.1. Registering the XSD and `PayloadValidatingInterceptor`

Example Java configuration in an application with `@EnableWs` and `MessageDispatcherServlet` active:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.server.endpoint.adapter.method.MethodArgumentResolver;
import org.springframework.ws.server.endpoint.adapter.method.MethodReturnValueHandler;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrderValidationConfiguration implements WsConfigurer {

    private final PayloadValidatingInterceptor validator;

    public OrderValidationConfiguration(
            PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Bean
    public static XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders-v1.xsd"));
    }

    @Bean
    public static PayloadValidatingInterceptor orderValidator(
            XsdSchema ordersSchema) {
        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        return interceptor;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }

    // Compatible with both Spring-WS 4.0.x (abstract callbacks)
    // and 4.1+ (default callbacks).
    @Override
    public void addArgumentResolvers(
            List<MethodArgumentResolver> resolvers) {
    }

    @Override
    public void addReturnValueHandlers(
            List<MethodReturnValueHandler> handlers) {
    }
}
```

**Notes for using this example:**

- Ensure `@EnableWs` infrastructure with servlet/endpoint mappings exists in the same Spring context. `@EnableWs` is not implied merely by implementing `WsConfigurer`.
- `@Bean static` avoids circular initialization when the configuration class injects an interceptor it defines itself. You can split into two `@Configuration` classes for extra clarity.
- `setValidateRequest(true)` rejects XSD-invalid requests per configured validation handling.
- `setValidateResponse(true)` enables response checks, though **verify exact failure behavior** before relying on it as a production guardrail. Some configurations only log or halt the chain rather than automatically emitting a complete Fault for every response error.
- For multiple XSDs/imports/includes, configure schema resolvers/catalogs and restrict external access. Never let clients dictate where the validator fetches schemas via untrusted `xsi:schemaLocation`.
- When targeting Spring-WS 4.1+, `WsConfigurer` provides default methods so the two empty overrides can be omitted; in 4.0.x, they are generally required to implement the interface.

### 7.2. When Is Response Validation Appropriate?

Enabling it in test/staging environments is consistently helpful to catch mappers generating bad XML. For production, evaluate:

1. Should every response be validated at runtime, or only in build/integration tests to avoid runtime overhead?
2. What happens on an invalid response: is sending blocked, is a standard SOAP Fault emitted, or is only a warning logged?
3. If business logic already updated the database before catching a response error, do commit/rollback align with transaction contracts?
4. Do any endpoints stream binary/MTOM payloads where validating or materializing responses consumes excessive memory?
5. How will test clients observe failures with and without server response validation?

**Financially or partner-sensitive systems** may demand strict pre-publish verification, yet must never assume a single interceptor solves atomicity or security duties alone.

### 7.3. JAXB/OXM Also Has Its Own Schema Hook

When using `Jaxb2Marshaller` on the client or inside an OXM pipeline:

```java
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("com.example.orders.contract.v1");
marshaller.setSchema(
    new ClassPathResource("xsd/orders-v1.xsd"));
```

When Spring manages and initializes the bean, OXM uses that schema during marshal/unmarshal calls through **that specific marshaller**. This **does not guarantee** every server `@Endpoint` uses that bean; endpoint adapters may use separate JAXB bindings. Test the live execution path rather than just spotting a bean in config.

Also, a `JAXBContext` only knows registered types/elements. Roots without `@XmlRootElement` require valid `JAXBElement`/`ObjectFactory` factories. Distinguish wrong JAXB root, wrong QName, and wrong XSD.

## 8. Standalone XSD Testing with JAXP `Validator`

For **contract-violating responses**, a check **independent of the JAXB runtime** is critical. Standard Java provides `SchemaFactory` and `Validator` to validate XML fixtures or serialized outputs directly.

### 8.1. Helper Method to Validate an XML Payload

```java
import java.io.InputStream;
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class ContractXmlValidator {
    private final Schema schema;

    public ContractXmlValidator() throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        try (InputStream xsd = ContractXmlValidator.class
                .getResourceAsStream("/xsd/orders-v1.xsd")) {
            if (xsd == null) {
                throw new IllegalStateException("XSD not found");
            }
            schema = factory.newSchema(new StreamSource(xsd));
        }
    }

    public void validate(String xmlPayload) throws Exception {
        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(
            new StreamSource(new StringReader(xmlPayload)));
    }
}
```

This code assumes the sample schema is **a single XSD needing no external include/import resolution**. For multi-XSD graphs, supply a controlled `LSResourceResolver`/catalog with proper base URIs; never block all imports accidentally and "fix" it by allowing uncontrolled network access. If a provider lacks required security features, tests/apps should **fail closed** or switch implementations rather than ignoring configuration errors.

`Schema` can be safely reused per specification; `Validator` **must not be shared arbitrarily across threads** because it holds per-validation mutable state. The method above creates a fresh `Validator` on each call.

### 8.2. Testing a Valid Response and an Invalid Response

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

class OrderContractSchemaTest {
    private final ContractXmlValidator validator =
        new ContractXmlValidator();

    OrderContractSchemaTest() throws Exception {}

    @Test
    void responseHopLeVoiGiaTriBien() {
        String xml = """
            <ord:GetOrderResponse
               xmlns:ord="https://example.com/orders/v1">
              <ord:orderId>ORD-999999</ord:orderId>
              <ord:status>CONFIRMED</ord:status>
              <ord:amount>999999.99</ord:amount>
            </ord:GetOrderResponse>
            """;
        assertDoesNotThrow(() -> validator.validate(xml));
    }

    @Test
    void responseCoEnumNgoaiHopDongBiTuChoi() {
        String xml = """
            <ord:GetOrderResponse
               xmlns:ord="https://example.com/orders/v1">
              <ord:orderId>ORD-123456</ord:orderId>
              <ord:status>UNKNOWN</ord:status>
              <ord:amount>12.34</ord:amount>
            </ord:GetOrderResponse>
            """;
        assertThrows(org.xml.sax.SAXException.class,
            () -> validator.validate(xml));
    }
}
```

This is a **JUnit 5 example** using Java text blocks, assuming `ContractXmlValidator` is in test sources and the XSD is on the test runtime classpath. `UNKNOWN` violates the enumeration while remaining well-formed XML, so the schema validator must reject it; exact exception subtypes depend on provider behavior, though schema errors typically derive from `SAXException`.

### 8.3. Creating Multiple Intentional Invalid Fixtures

Store XML fixtures (or generate them systematically in tests) with names describing **the violated rule**, for example:

```text
valid-minimal-response.xml
valid-max-tags-response.xml
valid-nil-note-response.xml
invalid-missing-amount.xml
invalid-unknown-status.xml
invalid-amount-negative.xml
invalid-fraction-digits.xml
invalid-response-namespace.xml
invalid-response-order.xml
invalid-too-many-tags.xml
invalid-extra-element.xml
invalid-malformed-xml.xml
```

This list shows **suggested fixture names**, not files required to be created in this lesson. In real projects, fixtures are contract test assets that should be versioned alongside the corresponding XSD/WSDL.

## 9. Testing the Spring-WS Server with `MockWebServiceClient`

`MockWebServiceClient` in `spring-ws-test` sends SOAP requests through Spring-WS infrastructure inside a Spring test context. It tests **endpoint mapping**, **interceptors**, **JAXB/payload adapters**, **SOAP Faults**, and **responses** without opening a real HTTP server.

### 9.1. Happy-Path Test

Assume the application has:

- An `@Endpoint` bean receiving `GetOrderRequest` and returning `GetOrderResponse` via JAXB.
- `@EnableWs` and endpoint adapters initialized.
- `PayloadValidatingInterceptor` registered as in section 7.
- A mocked/fixture `OrderQueryService` returning a valid order.

In an integration JUnit class with `ApplicationContext applicationContext` injected:

```java
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource request = new StringSource("""
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-123456</ord:orderId>
    </ord:GetOrderRequest>
    """);

StringSource expected = new StringSource("""
    <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-123456</ord:orderId>
      <ord:status>CONFIRMED</ord:status>
      <ord:amount>12.50</ord:amount>
    </ord:GetOrderResponse>
    """);

client.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(payload(expected));
```

This is an **illustrative test body**, not a standalone runnable class: the test context must supply required beans, and the stub `OrderQueryService` must return the expected response. The `payload(expected)` matcher compares XML structure using test XML comparison, which **does not replace standalone XSD validation**. Add validation tests on marshalled XML and tests with clients generated from the published WSDL.

### 9.2. Testing a Request Missing a Required Element

```java
import static org.springframework.ws.test.server.ResponseMatchers
    .clientOrSenderFault;

StringSource invalidRequest = new StringSource("""
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1"/>
    """);

client.sendRequest(withPayload(invalidRequest))
    .andExpect(clientOrSenderFault());
```

With an **active SOAP validation interceptor** and the sample XSD, omitting `orderId` is a schema error; a client/sender Fault aligns with typical validator configuration. Next, verify **the application service was never invoked**—for instance via a test double/mock—rather than checking only for a Fault.

**Do not apply this matcher to every error:** malformed XML may fail in the parser before reaching the dispatcher; a wrong root namespace may miss endpoint mapping; a TLS certificate error may keep the request from reaching the server at all. Each layer has its own public outcome depending on deployment stack.

### 9.3. Testing All Data Thresholds with Matching Requests and Responses

Verify:

- `orderId=ORD-000000` and `ORD-999999` pass schema validation.
- `orderId=ORD-00000`, `ORD-1000000`, and `ord-123456` are rejected.
- Absent `includeTags` passes; `includeTags=yes` is rejected.
- Responses with `amount=0.00`, `amount=999999.99`, and 0 or 3 `tag` elements are emitted cleanly.
- Responses with `amount=-0.01`, `amount=12.345`, or 4 `tag` elements are caught as schema violations.
- Absent, nil, and empty `note` are verified against **application semantics**, not merely Java `null`.

Not every combination must run over live HTTP integration tests. Individual XSD facets are cheaper to cover exhaustively in **schema unit tests**; choose a representative set to prove **the Spring-WS path genuinely enables and enforces validation**.

### 9.4. Testing a Producer Intentionally Generating an Invalid Response

Create an **isolated test configuration** where the endpoint emits a bad response, such as `status=UNKNOWN` or missing `amount`. Then:

1. Send a valid `GetOrderRequest` using `MockWebServiceClient`.
2. Confirm the producer detects the invalid response when `setValidateResponse(true)`.
3. Verify the **exact final outcome**: is the response blocked, does the server emit a valid SOAP Fault, does it only log a warning, or does it throw an exception?
4. Confirm no invalid XML body is accidentally emitted for a client to accept as success.
5. Also test responses constructed manually via `Element`/`Source`, since those paths are not constrained by JAXB annotations.

Do not declare two `@Endpoint` beans with the same `@PayloadRoot` in one context to simulate bad responses; replace the endpoint with a test bean or use a separate context to avoid duplicate mapping errors before reaching validation.

## 10. Testing the SOAP Client When the Server Sends Bad Data

A Spring-WS client can use `WebServiceTemplate` and `Jaxb2Marshaller` to consume XML. Do not test only against the server your own team controls: use a **mock server** intentionally returning invalid responses.

### 10.1. Creating a Client-Side Mock

In `spring-ws-test`, `MockWebServiceServer` inspects requests sent by `WebServiceTemplate` and supplies mock responses:

```java
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

MockWebServiceServer server =
    MockWebServiceServer.createServer(webServiceTemplate);

StringSource expectedRequest = new StringSource("""
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-123456</ord:orderId>
    </ord:GetOrderRequest>
    """);

StringSource invalidResponse = new StringSource("""
    <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-123456</ord:orderId>
      <ord:status>UNKNOWN</ord:status>
      <ord:amount>12.50</ord:amount>
    </ord:GetOrderResponse>
    """);

server.expect(payload(expectedRequest))
    .andRespond(withPayload(invalidResponse));

// Next: invoke WebServiceTemplate or the real SOAP gateway.
// Verify the client rejects the bad response rather than treating it as success.
// Afterward, call server.verify() to confirm mock expectations.
```

This illustrates a **test setup**; `webServiceTemplate` must be a configured client. If the SOAP client requires specific actions, tokens, or headers, matchers and mock setup must reflect them. Never use a Body-only mock to claim TLS/certificates or WS-Security were tested.

### 10.2. Verifying Consumer Failure Handling

You can configure the consumer's `Jaxb2Marshaller` with a schema:

```java
Jaxb2Marshaller oxm = new Jaxb2Marshaller();
oxm.setContextPath("com.example.orders.contract.v1");
oxm.setSchema(new ClassPathResource("xsd/orders-v1.xsd"));

webServiceTemplate.setMarshaller(oxm);
webServiceTemplate.setUnmarshaller(oxm);
```

If `WebServiceTemplate` and OXM are Spring-managed beans, lifecycle initialization runs automatically; in manual tests creating `oxm` outside the container, complete initialization (e.g., `afterPropertiesSet()`) before use.

On a response containing `UNKNOWN`, the consumer must **never return a normal business result**. Tests can assert the client catches a validation/unmarshalling error and the gateway maps it to the appropriate **public integration error type** per project exception policy. Never write `assertThrows(IllegalArgumentException.class)` from guesswork; verify exact exceptions thrown by your Spring OXM/JAXB provider and adapter.

### 10.3. Consumer Tests Should Not Rely Only on JAXB Exceptions

Even when **JAXB throws no error**, a response can still fail the XSD—for example, missing a required element that JAXB leaves `null`. For clear safeguards, add:

- Validation of the **raw XML payload** against the **XSD signed off by the client**, independent of binding outcomes.
- Checks on root QName, element order, required/optional fields, enums, amounts, and date/time formats.
- Verification that downstream business code is never called with objects containing missing or invalid fields.
- Tests for error mapping, retry behavior, circuit breakers, and telemetry per policy.

In particular, for a SOAP gateway calling external systems, **retrying a contract violation rarely helps** if the producer keeps emitting the same invalid XML. Never treat schema errors like network timeouts; set up classification policies and partner alerting.

## 11. Verifying SOAP Faults and Error Payloads

A SOAP Fault is **part of the SOAP interaction**, not an arbitrary serialized Java exception. When testing invalid inputs, verify both **that the error was caught** and **that the error response is intelligible to clients**.

### 11.1. Classifying Errors to Choose Expectations

| Scenario | Error Source | What to Assert |
| --- | --- | --- |
| Request missing required element | XSD validation once endpoint is matched | Sender/client Fault per policy; business service never runs. |
| Request root has wrong QName | Endpoint mapping / contract version | Never misrouted; final outcome follows dispatcher/error strategy. |
| Non-well-formed XML | XML parser/protocol | Rejected safely, potentially before interceptors/endpoints. |
| Wrong SOAP version | SOAP layer | Version mismatch/protocol error per SOAP stack. |
| Mandatory SOAP Header not understood | SOAP `mustUnderstand` processing | `MustUnderstand` Fault when protocol policy applies. |
| Expired token/signature, invalid signature | WS-Security/authentication | Business logic skipped; error reveals no secrets. |
| Caller unauthorized to view order | Authorization/business | Published Fault or business error; no data leaked. |
| Server builds XSD-invalid response | Producer contract violation | Detected and blocked/mapped per policy; never silently succeeds. |
| Server database error | Internal | Appropriate server/receiver Fault; no stack trace or SQL exposed. |

SOAP 1.1 and SOAP 1.2 differ in Fault structure and codes (`Client`/`Server` vs. `Sender`/`Receiver`). Test matchers can group equivalent meanings, yet never hardcode one Fault format across all SOAP versions.

### 11.2. Abbreviated SOAP 1.1 Fault Example

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid request payload</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

This is an **illustrative shape**, not the fixed default of every Spring-WS configuration. XSD errors may include a `detail` per published policy; if present, include only necessary error metadata—never the full payload, account secrets, stack traces, SQL table names, or internal paths.

### 11.3. Never Use HTTP Status as the Sole Test

HTTP transport has its own status semantics; SOAP bindings carry protocol errors in Body/Fault. A system might return HTTP 500 with a SOAP Fault for certain failures, or a proxy might return HTTP 4xx/5xx **without any SOAP Envelope**. Hence a test asserting only `assertEquals(500, status)` does not prove the server returned a valid Fault.

Verify **both layers**:

1. **HTTP-level:** status, `Content-Type`, `SOAPAction` where applicable, TLS/transport, and gateway limits.
2. **SOAP-level:** Envelope version, Fault code/reason/detail, zero leaked business data, and contract semantics.

For failures before the SOAP stack runs (e.g., TLS, malformed HTTP), do not force everything into a SOAP Fault if operational contracts do not promise one.

## 12. Negative Security Tests: Valid XML Is Not Necessarily Safe

XML Schema cannot replace **XML parser hardening**, **WS-Security**, **TLS/mTLS**, or resource authorization. Strong test suites also exercise **well-formed/XSD-valid** yet untrusted inputs, as well as payloads targeting the parser itself.

### 12.1. Preventing XXE and External Resource Fetches

When accepting external XML, an unhardened parser can read DTDs/entities or schemas from client-supplied URLs. Test that:

- Requests containing DTDs/external entities **never cause the server to read local files or make outbound network calls** against policy.
- XML parsers/transformers and `SchemaFactory`/schema resolvers restrict external access.
- Requests carrying `xsi:schemaLocation` never force the server to download an XSD from a client-supplied address unless contract/policy explicitly permits it.
- Parsers fail safely rather than ignoring limits if a provider rejects `FEATURE_SECURE_PROCESSING` or `ACCESS_EXTERNAL_*`.
- Schema imports/includes use trusted catalogs or resolvers backed by governed sources.

With this lesson's sample XSD, the server can load the XSD from its own classpath. **Never trust a partner-sent `schemaLocation`** to replace the signed contract.

### 12.2. Memory, Node Count, and Processing Time Limits

`maxOccurs=3` on `tag` limits only that element **when validation runs**. It does not bound total SOAP Envelope size, depth of other XML regions, text length, signature verification resources, or concurrent request volume.

Test for:

1. Payloads near and above the **HTTP request byte limit**.
2. Abnormally deep XML, high node counts, huge text nodes, or prohibited entity expansions.
3. High concurrent requests near limits to measure heap, GC, timeouts, and CPU usage.
4. Large multipart/MTOM attachments if binary payloads are supported.
5. Oversized SOAP Headers or floods of unknown header elements, not just the Body.

**Expectation:** the server rejects safely per policy without OOM errors or thread-pool exhaustion. Exact HTTP/SOAP output depends on which layer blocks it—transport failures can occur before a SOAP Fault is produced.

### 12.3. WS-Security: Verify the Exact Protected Content

When contracts require tokens, timestamps, signatures, or encryption on SOAP messages, tests must confirm **the data processed by the application is the exact protected data**:

| Scenario | What to Verify |
| --- | --- |
| Missing or invalid token | Business endpoint does not run when policy requires a valid token. |
| Expired timestamp | Request rejected; never relax clock windows outside policy. |
| Invalid signature or untrusted certificate | Request never treated as authenticated. |
| Signature protects one element while app reads another | Prevent **XML Signature wrapping** by checking IDs/references/QNames/exact consumed nodes. |
| Unhandled `mustUnderstand` SOAP Header | Emits appropriate Header Fault instead of silently ignoring it. |
| Replayed request | Enforce nonces/timestamps/replay cache/idempotency per threat model and operation. |
| Valid TLS yet principal lacks permission to view order | Business authorization still rejects. |

Never mutate SOAP XML after signature verification and then consume the modified version. Interceptors, transformers, or loggers can alter nodes/namespaces in ways affecting canonicalization, so test against **your exact WSS4J/SOAP message factory stack**.

### 12.4. Testing Access Control and Data Partitioning

A schema-valid `GetOrderRequest` carrying another customer's order ID must still be rejected:

```text
Principal A + ORD belonging to A → allowed (if permitted by policy).
Principal A + ORD belonging to B → zero data of B in response/Fault.
Unauthenticated principal + valid ORD → rejected per policy.
Principal A + nonexistent ORD → defined error revealing nothing about B.
```

This is an **authorization and data-isolation test**, not a schema negative test. Never build logic assuming "matching the ID pattern grants access". Inspect application services/repositories to ensure queries are scoped by the trusted principal.

## 13. Testing Compatibility Across Contract Versions

An XSD edit can break **clients generated from older XSD/WSDLs**, even when the new server and new client talk cleanly to each other. Therefore test both **XML wire-format compatibility** and **business semantics**.

### 13.1. Producer/Consumer Version Matrix

| Producer | Consumer | Question to Answer |
| --- | --- | --- |
| Server v1 | Client v1 | Does the baseline contract work and remain intact? |
| Server v1.1 | **Unregenerated Client v1** | Can it still read and interpret new responses properly? |
| Server v1 | Client v1.1 | Does the new client handle omitted optional fields cleanly? |
| Server v1.1 | Client v1.1 | Do new fields, schemas, and Faults work as expected? |
| Server v2 | Client v1 | Is v1 still supported via its own operation/namespace? If not, was the breaking change properly announced? |
| Server v1/v2 | Cross-platform Java/.NET clients | Are namespaces, enums, nils, date/times, `SOAPAction`, and Faults compatible? |

Never **regenerate every client against the new schema** and declare backward compatibility tested. Real partner clients may run JAXB/.NET code generated from an old WSDL for years.

### 13.2. "Just Adding an Optional Field" Does Not Guarantee Safety

Suppose server v1.1 adds optional `<ord:deliveryWindow>` to `GetOrderResponse`:

```xml
<ord:deliveryWindow>2026-12-02</ord:deliveryWindow>
```

If client v1 was generated from an XSD **disallowing that element**, a strict validator or partner JAXB runtime may reject the response. Even if the client ignores unknown elements, the new business behavior must never **depend on older clients understanding that field**.

If the v1 XSD included an explicit `xs:any` extension point from the start, evolution is easier, yet still requires testing:

- Wildcard `namespace` and `processContents`.
- Legacy clients' JAXB `@XmlAnyElement`/`JAXBElement`/DOM bindings.
- Whether ignoring the extension preserves safe semantics.
- Whether WS-Security signatures properly cover the new element.
- Whether XML size, counts, and element ordering still match contract bounds.

### 13.3. Changes That Easily Break Compatibility

| Change | Potential Impact |
| --- | --- |
| Changing namespace v1 to v2 | Alters Body QNames; `@PayloadRoot` and legacy JAXB clients fail to match. |
| Renaming root `GetOrderResponse` | Consumers fail to recognize the global element. |
| Reordering `xs:sequence` | Legacy validators/consumers reject responses. |
| Removing a required field or omitting required values | Legacy clients receive missing data, causing business failures. |
| Adding a new enumeration value | Legacy client enums fail to parse it. |
| Changing `minOccurs`/`nillable` | Missing vs. nil semantics break or produce unsupported values. |
| Switching decimal to double or changing rounding | Precision loss and altered monetary semantics. |
| Altering SOAP Fault/detail structure | Client error handlers fail to classify faults properly. |
| Enabling a new `mustUnderstand` Header | Legacy clients lack support for the mandatory processing rule. |
| Changing WS-Security policy/certificates | Legacy clients get rejected before Body processing. |

Upgrading Spring-WS, JAXB/XJC, or SOAP message factories also warrants **live XML regression tests**. Never infer that "Java compiles" means the wire contract stayed identical.

### 13.4. Which XSD Version Should Validate?

In the producer's CI:

- Validate new outputs against the producer's **published XSD**.
- Validate released XML fixtures to catch a new XSD accidentally rejecting valid legacy payloads.
- Run **real v1 clients** against new outputs and verify behavior when new fields are absent or ignored.

In the consumer's CI:

- Validate mocked producer responses against the **XSD version the consumer committed to support**.
- Test behavior when the producer sends XML from an unsupported version.
- Never fetch the latest WSDL/XSD dynamically from a server to regenerate models on every build without approval; doing so hides **contract drift**.

**In systems with multiple WSDLs/XSDs**, govern namespaces and schema catalogs per operation so similar documents from different versions never mix.

## 14. From Test Matrices to Mutation and Property-Based Tests

Hand-authoring a handful of XML fixtures is a good start, and can be expanded with **mutation testing** or **property-based testing** driven by the defined schema.

### 14.1. Mutating One Rule at a Time from a Valid Baseline

Starting from the minimal valid response, apply **one mutation** per case:

1. Delete `amount`.
2. Change `status` to an unknown enum.
3. Switch root namespace to v2.
4. Swap `status` and `orderId`.
5. Set `amount` to `-0.01`.
6. Set `amount` to `12.345`.
7. Insert 4 `tag` elements.
8. Add `xsi:nil="true"` on `amount` (not `nillable`).
9. Insert an unknown element disallowed by wildcards.
10. Break a closing tag to produce malformed XML.

Each mutation must carry an **explicit expectation**: parser failure, schema validator rejection, unmatched endpoint mapping, or business/security rejection. Never build a catch-all test asserting "any exception occurred", which hides which policy actually fired.

### 14.2. Never Build Production XML via String Concatenation

In tests, building simple text fixtures is fine when **intentionally crafting invalid XML**. When emitting XML from business data in application code, use:

- A JAXB marshaller with exact contract QNames;
- DOM APIs creating elements via `createElementNS` and text via `setTextContent`;
- `XMLStreamWriter` emitting elements/namespaces and text via `writeCharacters`.

Concatenating `"<ord:orderId>" + userInput + "</ord:orderId>"` risks escaping bugs and XML injection; inputs containing `&`, `<`, or quotes must be handled by a proper serializer.

### 14.3. Testing Invariants (Metamorphic Properties)

Useful properties:

- **Changing the XML prefix** while preserving namespace URI and local name → identical routing/validation result.
- **Adding whitespace** between elements in a matching content model → identical data semantics.
- **Changing a single character in the namespace URI** → different QName, never misrouted.
- **Swapping two elements in `xs:sequence`** → flips from valid to invalid when order is required.
- **Increasing tag count from 3 to 4** → flips from valid to `maxOccurs` violation.
- **Changing `note` from absent to nil** → both may be XSD-valid, yet business logic must distinguish their meanings.

Property-based tests do not replace signed-off golden fixtures. Especially if a test generator constructs XML ignoring the XSD, it can emit "valid cases" that actually break the schema; use an **independent schema validator** as the oracle for contract tests.

### 14.4. Bounded Fuzzing Without Turning CI into an Unbounded Stress Test

You can fuzz:

- Unicode characters, XML special characters, and very long strings;
- Multiple namespace prefixes, unknown elements, and invalid `xsi:nil`;
- Malformed number/`dateTime` lexical forms;
- Deeply nested XML trees within test environment bounds;
- Unusual SOAP Headers and malformed WS-Security data.

Enforce caps on time, memory, case counts, and test isolation; never generate unbounded payloads or enable XXE indiscriminately for testing. Heavy load tests belong in a dedicated performance pipeline rather than bogging down every pull request.

## 15. Organizing Test Tiers and CI Gates

A quality test suite must be both **fast on code edits** and **capable of catching real contract bugs**. You do not need to send every boundary value over live HTTP on every build, nor should you stop at plain Java object unit tests.

### 15.1. Test Pyramid for Spring-WS

```mermaid
flowchart TD
    A["Unit: XSD fixtures, validator, mapper, JAXB"]
    B["Spring-WS integration: MockWebServiceClient"]
    C["SOAP client: MockWebServiceServer and WebServiceTemplate"]
    D["Cross-version: client v1/v2, released WSDL/XSD"]
    E["E2E/operational: HTTP, TLS, WS-Security, proxy, load"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E
```

| Tier | Primary Checks | When to Run |
| --- | --- | --- |
| **XSD-only unit** | Valid/invalid XML across facets, namespaces, sequence, nil, enums. | Every commit / pull request. |
| **Mapper/JAXB unit** | Response construction, accurate XML marshalling, key value round-trips. | Every commit / pull request. |
| **Spring-WS server integration** | Endpoint mapping, validation interceptor, invalid requests, SOAP Faults. | Service CI. |
| **Spring-WS client mock** | Server returns schema-invalid response, wrong Fault, or wrong namespace. | SOAP client/gateway CI. |
| **Contract compatibility** | WSDL/XSD v1, v1.1, v2; unregenerated legacy clients. | Every contract change and pre-release. |
| **Operational/security E2E** | HTTP SOAP versions, TLS/mTLS, WS-Security, proxies, payload limits. | Staging/pre-production and scheduled runs. |
| **Load/fuzz** | Heap/GC, parse latency, bounded parser bombs, concurrency volume. | Dedicated pipeline, before major infra changes. |

**Organizational tip:** give each schema a set of XML fixtures named for the exact error tested; give each SOAP operation at least one positive integration test and several representative negative tests; give each client tests handling **contract-violating responses**; evaluate every schema change against released WSDLs/XSDs.

### 15.2. Recommended CI Pipeline Steps

```text
1. Validate and compile XSD/WSDL (including includes/imports).
2. Generate JAXB/XJC using a version-locked toolchain when using generated types.
3. Compile & run unit tests for mappers and schema fixtures.
4. Run Spring-WS server tests:
   - valid request → valid response;
   - XSD-invalid request → business logic skipped;
   - invalid response → producer violation detected;
   - business error → appropriate SOAP Fault.
5. Run SOAP client tests with valid/invalid mock responses.
6. Run compatibility tests against released contracts.
7. Run security/HTTP/load checks in appropriate environments and schedules.
8. Permit release only when all mandatory gates pass.
```

Never pull an unversioned dynamic WSDL to **silently regenerate clients before compatibility tests**. The goal is detecting incompatibilities with existing consumers, not masking breakage by syncing everything to the new contract.

### 15.3. PASS/FAIL Criteria Should Assert Behavior, Not Just Exceptions

A "reject XSD-invalid request" case should verify **four conditions**:

1. No false success result.
2. SOAP Fault or error response follows published policy for that error type.
3. Application service executes no unintended business logic.
4. Logs/metrics trace the failure without leaking sensitive data.

A "contract-violating response" case should verify **five conditions**:

1. Invalid XML output is caught by a schema validator using the **matching XSD version**.
2. Evidence proves the consumer does not treat invalid XML as normal business output.
3. Producer-side validation/telemetry records the error as designed.
4. Actual SOAP Fault/HTTP outcome is verified if a response is emitted.
5. No uncontrolled side effects remain if the error occurs after business execution.

For HTTP/TLS errors occurring prior to SOAP, criteria must match that layer; never force Spring-WS interceptors or application services to run just to synthesize a SOAP Fault.

## 16. Case Study: JAXB-Valid Yet Contract-Invalid Response

**Context:** A `GetOrder` service published XSD/WSDL v1. A team refactored the Java mapper after adding an internal `REFUNDED` status. Their test only checked that a Java object was returned:

```java
// Counter-example: far too weak an assertion.
GetOrderResponse response = mapper.toContractResponse(order);
assertNotNull(response);
```

In staging, the endpoint emitted:

```xml
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-123456</ord:orderId>
    <ord:status>REFUNDED</ord:status>
    <ord:amount>12.345</ord:amount>
</ord:GetOrderResponse>
```

Two contract violations:

- `REFUNDED` is not in v1's `OrderStatusType`.
- `12.345` exceeds `fractionDigits=2`.

### 16.1. Why Did the Simple Java Test Miss It?

`assertNotNull(response)` only proved the mapper returned an object. It did not verify marshalled QNames, JAXB annotation consistency, and certainly did not validate the XSD.

Even `assertEquals(REFUNDED, response.getStatus())` could accidentally validate a status **absent from the v1 contract** if the developer tested against an internal enum or inconsistent custom bindings.

### 16.2. Remediation Plan

1. Treat the **published v1 XSD/WSDL** as the source of truth—never tweak the schema just to fit a buggy mapper.
2. Add schema tests for fixtures containing `REFUNDED` and `12.345`, each in its own test.
3. Fix `OrderContractMapper` to emit a valid v1 public value **matching committed semantics**, or map unrepresentable states to a published business error.
4. If v1 cannot represent the new domain semantics without losing critical meaning, design **contract v2** while maintaining v1 under a support plan.
5. Add positive marshal/validate tests and client-side negative response tests using `MockWebServiceServer`.
6. Check Faults, certificate/security policies, and retry behavior when errors happen outside tests.
7. Run compatibility tests with **clients generated from schema v1**, not just new clients.

### 16.3. Unsuitable Choices

- **Do not disable response validation** to stop clients from complaining.
- **Do not blindly add `REFUNDED` to v1** while skipping compatibility review.
- **Do not switch `amount` to `double`** and accept precision loss.
- **Do not overwrite a partner-owned XSD** simply because current Java sources added a new field.
- **Do not translate contract errors into "order not found"**, which corrupts semantics and hides root causes.

**Case study takeaway:** SOAP interface defects can live inside **responses generated by your own server**, not only in external requests. Solid tests hold both producers and consumers to the contract.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "If XJC generated JAXB classes, XML is always XSD-valid." | Generated types only express bindings; runtime data can still violate constraints and validation is not enabled automatically on every path. |
| "JAXB blocks invalid requests, so schema validation isn't needed." | JAXB does not enforce all facets without an active schema validator. |
| "Validating requests alone is enough." | Invalid responses also break legacy clients or corrupt business handling. |
| "`@ResponsePayload` guarantees responses match the WSDL." | The annotation only routes return values to payload serialization; it does not replace schema validation. |
| "HTTP 200 proves the SOAP response is valid." | Inspect SOAP Body/Fault, QNames, XSD, and semantics. |
| "A SOAP Fault is always HTTP 500." | Depends on SOAP binding, transport, and failure layer; HTTP status never replaces checking Faults. |
| "`minOccurs=0` and `nillable=true` are identical." | One permits omitting the element; the other permits presence with `xsi:nil`. |
| "`xs:decimal` uses commas in Vietnamese locale." | XML Schema defines a locale-independent lexical space separate from Java/UI formatting. |
| "A response with a new optional field is guaranteed compatible with old clients." | Legacy clients may run strict validation or use JAXB bindings that reject unknown fields. |
| "`setValidateResponse(true)` guarantees a clean SOAP Fault on invalid XML." | Verify exact interceptor behavior and actual wire output. |
| "`MockWebServiceClient` already tests HTTPS/TLS." | It tests server dispatching only, not HTTP transport/security E2E. |
| "An XSD-valid request is authorized." | Authorization is a separate responsibility anchored in a trusted identity. |
| "Having a WS-Security token is enough to trust any Body node." | Verify signatures/IDs cover the exact nodes consumed by the app. |
| "One test with five errors at once tests every rule." | Validators may stop on the first error; write isolated per-rule mutations. |
| "Regenerating the client from the new WSDL and testing proves backward compatibility." | You must test unregenerated legacy clients and schemas. |

## 18. Pre-Release SOAP Data Testing Checklist

- [ ] XSD/WSDL are governed **contract-first** with explicit versions and namespaces.
- [ ] Both **well-formed and malformed** XML tested against hardened parsers.
- [ ] Valid and invalid **root QNames**, namespace URIs, local names, and `xs:sequence` order tested.
- [ ] All critical facets tested: `pattern`, `minLength/maxLength`, `minInclusive/maxInclusive`, `totalDigits/fractionDigits`, enums.
- [ ] `minOccurs/maxOccurs` tested on-boundary and **one past boundary**.
- [ ] **Optional / nil / empty / missing** states tested against both XSD and domain semantics.
- [ ] `xs:dateTime`, timezones/offsets, and Java date/time conversions tested per policy.
- [ ] Monetary values tested accurately with `BigDecimal` without arbitrary rounding.
- [ ] Unknown elements, extension namespaces, and `xs:any` tested where contracts allow wildcards.
- [ ] **Actual response XML** validated, not merely Java objects or HTTP status codes.
- [ ] `PayloadValidatingInterceptor` registered in the active chain with the right XSD; response-validation failure behavior verified.
- [ ] SOAP client has tests for **contract-violating responses**, classifying errors properly rather than returning normal results.
- [ ] SOAP Faults verified across code/reason/detail, not HTTP status alone.
- [ ] Verified the business service is never invoked on XSD-invalid or unauthorized requests.
- [ ] XML security tested: XXE/DTD blocking, size/depth bounds, trusted schema resolvers.
- [ ] WS-Security tested: tokens, timestamps, signatures, certificate trust, replay, and signed-node integrity.
- [ ] Principal/tenant and resource-level authorization tested, even with schema-valid IDs.
- [ ] Released XSD/WSDL fixtures exist and are tested with v1/v2 and Java/.NET clients for cross-platform integrations.
- [ ] Errors occurring **before endpoint mapping** and **after business side effects** are tested.
- [ ] CI gates, descriptive rule-focused test names, and reproducible regression tracking are in place.

## 19. Self-Check Questions

1. Under what conditions do well-formed XML, XSD-valid XML, JAXB-unmarshalled objects, and business-authorized requests differ?
2. Why does a matching `@PayloadRoot` not guarantee `orderId` matches its regex pattern?
3. With `fractionDigits=2` and `totalDigits=8`, why do `999999.99` and `12.345` fall into different validity outcomes?
4. If `minOccurs=0` and `nillable=false`, are an omitted element and an element with `xsi:nil="true"` equally valid?
5. Why can sending four `tag` elements fail XSD validation even when every `tag` matches the pattern?
6. Why does adding `REFUNDED` to a domain enum not permit emitting that value in SOAP v1?
7. When a SOAP response omits `amount` yet JAXB unmarshalling throws no error, what independent check catches it?
8. Does `setValidateResponse(true)` guarantee a standard SOAP Fault for every invalid response? What must you verify?
9. How do `MockWebServiceClient` and `MockWebServiceServer` test two opposite integration directions?
10. Why write mutations breaking one facet at a time rather than a single payload containing five simultaneous errors?
11. If a v1 SOAP client rejects a new optional field from server v1.1, what conclusion follows about backward compatibility?
12. When a request carries an XSD-valid ID yet the caller lacks permission to view the order, is that a schema error or an authorization error?
13. At which layer should requests containing DTDs and external entities be blocked, and why is an interceptor after parsing insufficient?
14. Does a SOAP Header with a valid timestamp and signature automatically prove the data read by the application is the signed node?
15. Why is asserting HTTP 500 insufficient to prove a compliant SOAP Fault?
16. When the server detects an XSD-invalid response **after writing to the database**, what transaction and side-effect issues must be addressed?

## 20. Hands-On Practice Exercise

Design a test suite for two SOAP operations: `GetOrder` (read-only) and `CancelOrder` (state-mutating).

### Part A — XSD Boundary and Negative Tests

1. Use `GetOrderRequest`/`GetOrderResponse` XSD from section 3 and add a `CancelOrderRequest`/`CancelOrderResponse` pair with distinct QNames.
2. Create at least **three valid** and **ten invalid** fixtures covering facets, cardinality, nil, and XML structure.
3. Run `SchemaFactory`/`Validator` to verify valid/invalid fixtures, noting the exact facet tested in each.
4. Marshal a `GetOrderResponse` via JAXB and validate the resulting XML; test a mapper omitting `amount` or emitting a new enum.

### Part B — Spring-WS Endpoint and SOAP Client

5. Register `PayloadValidatingInterceptor` for requests; test enabling response validation in the test environment.
6. Use `MockWebServiceClient` to send valid, XSD-invalid, and wrong-namespace requests; verify whether the endpoint/service is invoked or blocked.
7. Use `MockWebServiceServer` to feed the client responses with wrong QName, invalid enum, and missing field; separate contract violations from transport failures.
8. Verify published SOAP Faults for invalid requests and business errors without exposing internal exceptions.

### Part C — Security, Side Effects, and Compatibility

9. Send an XSD-valid `CancelOrder` request without authorization; verify database state **remains unchanged**.
10. Send a duplicate request and verify idempotency enforcement per the chosen rule.
11. Test invalid WS-Security tokens/signatures or expired timestamps; ensure business logic never runs.
12. Test a JAXB client generated from WSDL v1 against a v1.1 response carrying a new field; document findings and versioning choices.
13. If an invalid response is caught after side effects, describe appropriate transaction boundaries, rollbacks, or compensation.
14. Assemble a **coverage matrix** listing test name, layer, XML fixture, expected result, actual result, and compatibility status.

**Completion criteria:** no schema-invalid payload is accepted as valid data; producers never silently emit contract-violating responses; consumers reject unsupported responses; errors follow SOAP/HTTP policy; permissions and business state stay protected; compatibility is proven using **legacy clients and real XML**.

## 21. Summary

Data testing for a contract-first **Spring Web Services** service must go beyond happy paths: start with **XSD/WSDL as the source of truth**, write **boundary tests** for every facet, **negative tests** for structure and protocol, and verify **both requests and responses**. Even server-generated responses can breach contracts while Java code runs cleanly, requiring **independent schema validation** and client-side tests.

In practice, combine `PayloadValidatingInterceptor`, JAXB/OXM, and JAXP tools with tests for SOAP Faults, XML security, WS-Security/certificates, authorization, and client compatibility. **A resilient integration does not merely process valid data—it detects, rejects, and reports errors cleanly whenever invalid data is received or produced.**
