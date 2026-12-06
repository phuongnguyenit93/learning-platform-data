# Testing Contracts with Valid Examples, Invalid Examples, and Error Responses

In a **SPRING_WEB_SERVICES** project, a SOAP contract is not merely an artifact for code generation. The contract is also the standard for deciding whether an XML message is accepted and how the service must respond when data is wrong. With **contract-first** development in Spring Web Services (Spring-WS), the integration team agrees on XSD, WSDL, and error rules first, then implements endpoints, JAXB mappings, and SOAP clients.

Useful contract testing must include **valid examples**, **invalid examples**, **expected error responses**, and **proof that the right layer caught the error**. Testing only a successful request misses common bugs such as wrong namespaces, missing required fields, swapped element order, wrong data types, or XSD-valid messages that violate business rules.

This lesson builds a small order contract to walk through the entire process: defining the schema, creating examples, validating SOAP payloads, distinguishing XML/XSD/business/security layers, configuring validation in Spring-WS, and building a compatibility test suite.

## 1. Learning Objectives and Completion Criteria

After this lesson, you will be able to:

- Read `targetNamespace`, `elementFormDefault`, `minOccurs`, `maxOccurs`, data types, and XSD facets to derive valid inputs.
- Build a **positive/negative** test suite for a SOAP operation from its XSD.
- Distinguish XML syntax errors, QName/namespace mismatches, XSD violations, business errors, and security errors.
- Recognize successful SOAP responses and SOAP 1.1/1.2 Faults; distinguish HTTP-layer errors from SOAP Body faults.
- Place validation in the right spot in Spring-WS and write endpoint/client tests to verify the contract.
- Determine whether a contract change is compatible with existing clients.

**Practical completion criteria:** for every XML sample, state (1) the QName of the root element in the Body, (2) the relevant XSD rule, (3) the expected outcome at the validation layer, and (4) the response or SOAP Fault per service policy. Never draw conclusions solely from HTTP status codes.

## 2. Illustrative Contract Bundle: SubmitOrder

Suppose a service accepts order creation commands via a `SubmitOrder` operation. The contract specifies:

- `requestId`: required, whitespace-normalized string of 1 to 64 characters identifying the request.
- `customerId`: required, non-empty string after whitespace normalization.
- `lines`: required, containing **at least one** `line`.
- Each `line` has `sku` of 3 to 20 characters (uppercase letters, digits, hyphens) and `quantity` as a positive integer.
- `currency`: required, accepting only `VND` or `USD`.
- Success response has `orderId` and a boolean `accepted`.

Illustrative XSD 1.0:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.org/contracts/order/v1"
           targetNamespace="https://example.org/contracts/order/v1"
           elementFormDefault="qualified"
           attributeFormDefault="unqualified">

    <xs:simpleType name="NonEmptyToken">
        <xs:restriction base="xs:token">
            <xs:minLength value="1"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="RequestIdType">
        <xs:restriction base="tns:NonEmptyToken">
            <xs:maxLength value="64"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="SkuType">
        <xs:restriction base="xs:string">
            <xs:pattern value="[A-Z0-9-]{3,20}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="CurrencyType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="VND"/>
            <xs:enumeration value="USD"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="OrderLineType">
        <xs:sequence>
            <xs:element name="sku" type="tns:SkuType"/>
            <xs:element name="quantity" type="xs:positiveInteger"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="SubmitOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="tns:RequestIdType"/>
                <xs:element name="customerId" type="tns:NonEmptyToken"/>
                <xs:element name="lines">
                    <xs:complexType>
                        <xs:sequence>
                            <xs:element name="line"
                                        type="tns:OrderLineType"
                                        minOccurs="1"
                                        maxOccurs="unbounded"/>
                        </xs:sequence>
                    </xs:complexType>
                </xs:element>
                <xs:element name="currency" type="tns:CurrencyType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="SubmitOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:NonEmptyToken"/>
                <xs:element name="accepted" type="xs:boolean"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="ValidationFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="tns:NonEmptyToken"/>
                <xs:element name="message" type="tns:NonEmptyToken"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Key rules:

| XSD Setting | Meaning When Validating Requests |
|---|---|
| `targetNamespace` | Global elements are declared in namespace `https://example.org/contracts/order/v1`. |
| `elementFormDefault="qualified"` | Local elements such as `requestId`, `sku`, and `quantity` must belong to this namespace. |
| `xs:sequence` | Child elements must appear in the exact declared order. |
| `minOccurs="1"` | Requires at least one `line` element (1 is also the default when omitted). |
| `maxOccurs="unbounded"` | Allows multiple `line` elements, not just one. |
| `xs:positiveInteger` | Integer value must be strictly greater than 0. |
| `xs:pattern` | `sku` must match the specified character set and length pattern. |
| `xs:enumeration` | `currency` must be one of the listed values, case-sensitively. |

**Note on limits:** the XSD above does not verify whether `customerId` exists in the database, whether `sku` is currently for sale, or whether `requestId` has already been processed. Those are business rules that must be verified at the service layer.

### WSDL Linking to XSD Elements

An excerpt of **WSDL 1.1** for the `SubmitOrder` operation:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="https://example.org/wsdl/order-service/v1"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/wsdl/order-service/v1">

    <wsdl:message name="SubmitOrderInput">
        <wsdl:part name="parameters" element="ord:SubmitOrderRequest"/>
    </wsdl:message>

    <wsdl:message name="SubmitOrderOutput">
        <wsdl:part name="parameters" element="ord:SubmitOrderResponse"/>
    </wsdl:message>

    <wsdl:message name="ValidationFaultMessage">
        <wsdl:part name="fault" element="ord:ValidationFault"/>
    </wsdl:message>

    <wsdl:portType name="OrderPortType">
        <wsdl:operation name="SubmitOrder">
            <wsdl:input message="tns:SubmitOrderInput"/>
            <wsdl:output message="tns:SubmitOrderOutput"/>
            <wsdl:fault name="ValidationFault"
                        message="tns:ValidationFaultMessage"/>
        </wsdl:operation>
    </wsdl:portType>
</wsdl:definitions>
```

This is an **excerpt to explain QName linkage**, not a complete WSDL: you must add `wsdl:types` embedding or importing the schema, `wsdl:binding`, `wsdl:service`, and Fault binding declarations. `wsdl:fault` expresses the error contract at the WSDL level; it **does not automatically make** Spring-WS emit the right `ValidationFault` inside `soap:Fault/detail`. You must implement the matching error mapping and test actual output.

## 3. Valid Examples: Request, Response, and What Is Verified

Valid SOAP 1.1 request under the XSD in Section 2:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Header/>
    <soap:Body>
        <ord:SubmitOrderRequest>
            <ord:requestId>REQ-2026-001</ord:requestId>
            <ord:customerId>CUS-100</ord:customerId>
            <ord:lines>
                <ord:line>
                    <ord:sku>BOOK-001</ord:sku>
                    <ord:quantity>2</ord:quantity>
                </ord:line>
                <ord:line>
                    <ord:sku>PEN-003</ord:sku>
                    <ord:quantity>5</ord:quantity>
                </ord:line>
            </ord:lines>
            <ord:currency>VND</ord:currency>
        </ord:SubmitOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Verify each aspect:

1. The Envelope uses the SOAP 1.1 namespace, and Body contains one business payload.
2. The payload QName is `{https://example.org/contracts/order/v1}SubmitOrderRequest`.
3. Child elements belong to the business namespace and follow the exact order `requestId`, `customerId`, `lines`, `currency`.
4. `lines` contains two `line` elements, satisfying the minimum-one constraint.
5. Both SKUs match the pattern, both quantities are positive, and `currency` is `VND`.

When business logic accepts the order, the endpoint can return:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <ord:SubmitOrderResponse>
            <ord:orderId>ORD-8801</ord:orderId>
            <ord:accepted>true</ord:accepted>
        </ord:SubmitOrderResponse>
    </soap:Body>
</soap:Envelope>
```

This response is valid per XSD, yet **schema validation does not prove** the order committed or prices were accurate. Business rules and data integrity must be tested independently.

### Two XML Forms, One QName

The following request is also valid: prefix `x` replaces `ord` while keeping the same namespace URI.

```xml
<x:SubmitOrderRequest
    xmlns:x="https://example.org/contracts/order/v1">
    <x:requestId>REQ-2026-002</x:requestId>
    <x:customerId>CUS-100</x:customerId>
    <x:lines>
        <x:line>
            <x:sku>BOOK-001</x:sku>
            <x:quantity>1</x:quantity>
        </x:line>
    </x:lines>
    <x:currency>USD</x:currency>
</x:SubmitOrderRequest>
```

This is a **payload** (element inside the SOAP Body), not a full Envelope. A form using a default namespace is equally valid:

```xml
<SubmitOrderRequest xmlns="https://example.org/contracts/order/v1">
    <requestId>REQ-2026-003</requestId>
    <customerId>CUS-100</customerId>
    <lines>
        <line>
            <sku>BOOK-001</sku>
            <quantity>1</quantity>
        </line>
    </lines>
    <currency>VND</currency>
</SubmitOrderRequest>
```

All three payloads share the exact same root QName. An endpoint matching by namespace URI and local name must accept all three representations provided business values are valid.

## 4. Building Intentional Invalid Examples

Start from the valid request in Section 3 and change **only one condition** at a time. This isolates which constraint caused the failure, avoiding multi-fault tests whose results are hard to interpret.

### 4.1. Wrong Namespace URI

```xml
<ord:SubmitOrderRequest
    xmlns:ord="https://example.org/contracts/order/v2">
    <!-- Keep child elements identical to the valid request -->
</ord:SubmitOrderRequest>
```

The root QName is now `{https://example.org/contracts/order/v2}SubmitOrderRequest`, differing from the `v1` contract. Sending the child elements under the `v2` namespace fails `v1` XSD validation altogether.

In Spring-WS, a wrong root QName can also cause **endpoint lookup failure** via `@PayloadRoot` before that endpoint's validation interceptor runs. Therefore, do not assume every namespace error will turn into the exact same schema validation SOAP Fault.

### 4.2. Missing Required Element

Inside `line`, omit `quantity`:

```xml
<ord:line xmlns:ord="https://example.org/contracts/order/v1">
    <ord:sku>BOOK-001</ord:sku>
</ord:line>
```

Invalid because `quantity` defaults to `minOccurs="1"`. Similarly, omitting `customerId` or `currency` fails.

### 4.3. Wrong Order in `xs:sequence`

```xml
<ord:line xmlns:ord="https://example.org/contracts/order/v1">
    <ord:quantity>2</ord:quantity>
    <ord:sku>BOOK-001</ord:sku>
</ord:line>
```

Even though both fields are present with valid types, the order must be `sku` followed by `quantity`.

### 4.4. Value Violating Data Type

```xml
<ord:line xmlns:ord="https://example.org/contracts/order/v1">
    <ord:sku>BOOK-001</ord:sku>
    <ord:quantity>0</ord:quantity>
</ord:line>
```

`0` is outside the `xs:positiveInteger` value space. `-2` and `abc` are also invalid, for two distinct reasons: `-2` is a non-positive integer, while `abc` is not an integer.

### 4.5. Pattern and Enumeration Violations

```xml
<ord:line xmlns:ord="https://example.org/contracts/order/v1">
    <ord:sku>book 001</ord:sku>
    <ord:quantity>1</ord:quantity>
</ord:line>
```

SKU contains lowercase letters and a space, violating the pattern. Replacing currency with `<ord:currency>EUR</ord:currency>` in the full request also fails because the XSD permits only `VND` or `USD`.

### 4.6. Empty List

```xml
<ord:lines xmlns:ord="https://example.org/contracts/order/v1"/>
```

`lines` must contain at least one `line`. Presence of the container element without child elements still violates `minOccurs="1"` on `line`.

### 4.7. Undeclared Element or Invalid Nillability

For example, inserting `<ord:discountCode>SALE</ord:discountCode>` into the request when the XSD has no such element. When the validator enforces the schema, the request must be rejected.

For `xsi:nil="true"`, it may only be used when the element declaration permits `nillable="true"`. In the sample XSD, `quantity` does not declare nillable, so:

```xml
<ord:quantity
    xmlns:ord="https://example.org/contracts/order/v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
```

is invalid. **Missing element**, **empty element**, and **nil element** are not three equivalent forms; what is accepted depends on `minOccurs`, data type, and `nillable`.

### 4.8. Not Well-Formed XML

```xml
<ord:sku xmlns:ord="https://example.org/contracts/order/v1">
    BOOK-001
</ord:quantity>
```

Opening and closing tags mismatch. This is an **XML syntax error** that parsers may reject before XSD validation runs; do not classify it as an XSD facet violation.

### Minimal Negative Test Table

| ID | Mutation on Valid Request | Violated Rule | Expected Result |
|---|---|---|---|
| N01 | Change namespace `/v1` to `/v2` | Payload QName | Not routed as `v1` operation; exact error depends on endpoint mapping. |
| N02 | Omit `customerId` | `xs:sequence`, `minOccurs` | XSD reject. |
| N03 | Swap `sku` and `quantity` | `xs:sequence` | XSD reject. |
| N04 | `quantity=0` | `xs:positiveInteger` | XSD reject. |
| N05 | `sku=book 001` | `xs:pattern` | XSD reject. |
| N06 | `currency=EUR` | `xs:enumeration` | XSD reject. |
| N07 | Empty `lines` | `line minOccurs=1` | XSD reject. |
| N08 | Add `discountCode` | Undeclared in content model | XSD reject. |
| N09 | `quantity xsi:nil=true` | `nillable` defaults to false | XSD reject. |
| N10 | Mismatched closing tag | XML well-formedness | XML parser rejects before or outside XSD validation. |
| N11 | `customerId=CUS-DOES-NOT-EXIST` | Business data rule | May **pass XSD**; service rejects per business policy. |
| N12 | Resend already-processed `requestId` | Idempotency | May pass XSD; service must resolve duplicate per contract. |

These examples are **mutated fragments**, except for the complete payloads in Section 3. When running automated tests, embed them inside a complete payload structure; sending a standalone `line` fails because it is not the contract's global root `SubmitOrderRequest`.

## 5. Layering Verification: Where Is Each Error Caught?

For enterprise SOAP services, distinguish at least five layers:

| Verification Layer | Question | Example Error |
|---|---|---|
| XML parser | Is the XML document well-formed with declared prefixes? | Missing closing tag, undeclared prefix. |
| SOAP protocol | Do Envelope/Body match SOAP version, structure, and required headers? | SOAP 1.2 Envelope sent to an endpoint requiring SOAP 1.1. |
| XML Schema (XSD) | Do payload QName, structure, types, and facets obey the contract? | Missing `currency`, `quantity=0`, wrong `sequence`. |
| Business | Is data valid per domain rules and system state? | Customer does not exist, duplicate `requestId`, limit exceeded. |
| Security/policy | Is caller permitted; are signature, token, timestamp, and certificate valid? | Invalid WS-Security UsernameToken, bad signature, expired certificate. |

These layers may execute in different orders depending on handlers, message factories, interceptors, endpoint mappings, and security policies. An early error can block a request **before invoking the business endpoint**. Never promise every failure becomes an identical Fault: TLS errors terminate at the transport layer before any SOAP message exists to return a Fault.

### Two Examples Where XSD Does Not Decide Business Outcomes

```xml
<ord:customerId xmlns:ord="https://example.org/contracts/order/v1">
    CUS-DOES-NOT-EXIST
</ord:customerId>
```

This string satisfies `NonEmptyToken`. To know whether the customer exists, the service must query data.

Similarly, `requestId=REQ-2026-001` may have valid length yet already have been processed earlier. Idempotency checks may return the prior result, reject it, or follow an agreed policy. XSD cannot guarantee "each request is processed at most once."

### SOAP Envelope Is Not the XSD Payload

If an interceptor validates only the **payload**, the XSD in Section 2 applies to `SubmitOrderRequest`, not the entire `soap:Envelope`. The Envelope follows its own SOAP schema/protocol. Keep this distinction in mind when writing tests: payload schemas usually do not validate SOAP Headers, WS-Security signatures, or access rights.

## 6. Valid Responses and Error Responses per Contract

### 6.1. Success: SOAP Response

A typical SOAP 1.1 over HTTP call returns `HTTP/1.1 200 OK`, content type `text/xml`, and a SOAP Body carrying `SubmitOrderResponse`. The `accepted=true` value is **business data** per contract, not an HTTP status.

```http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

[SOAP Envelope containing ord:SubmitOrderResponse]
```

### 6.2. Contract Data Error: SOAP 1.1 Fault

Example of a **custom error policy**: when `quantity=0` violates XSD, the server can generate a client-category SOAP Fault. Below is an **illustrative response configured deliberately by the service**, not a default `detail` structure guaranteed by every Spring-WS interceptor:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8
```

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Request payload violates the XML contract</faultstring>
            <detail>
                <ord:ValidationFault>
                    <ord:code>INVALID_ORDER_REQUEST</ord:code>
                    <ord:message>One or more fields are invalid</ord:message>
                </ord:ValidationFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

In SOAP 1.1, `faultcode` and `faultstring` describe fault category and reason, while `detail` can carry structured data for callers. `faultcode=soap:Client` indicates a problem with the sender's message; `soap:Server` typically indicates a processing failure on the server.

Under the SOAP 1.1 HTTP binding, SOAP Faults commonly accompany HTTP 500. However, HTTP status, presence of a Fault, and `detail` content depend on binding, middleware configuration, and how errors are raised and handled. Do not hardcode tests asserting **every** invalid request yields this exact payload unless the API explicitly mandates it.

**Never expose** stack traces, SQL table names, security tokens, personal data, or internal file paths inside Faults. Standardize public error codes and attach a safe correlation ID to inspect detailed server logs.

### 6.3. SOAP 1.2 Uses a Different Fault Structure

SOAP 1.2 uses `Code`, `Reason`, and `Detail`, rather than SOAP 1.1's `faultcode`/`faultstring`:

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:ord="https://example.org/contracts/order/v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">
                    Invalid request payload
                </env:Text>
            </env:Reason>
            <env:Detail>
                <ord:ValidationFault>
                    <ord:code>INVALID_ORDER_REQUEST</ord:code>
                    <ord:message>Invalid order payload</ord:message>
                </ord:ValidationFault>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

`env:Sender` corresponds to sender-side faults; `env:Receiver` typically relates to receiver-side faults. When switching SOAP versions, update Envelope namespaces, HTTP bindings, content types, and Fault generation/parsing. You cannot turn SOAP 1.1 into SOAP 1.2 merely by swapping prefix `soap` for `env`.

### 6.4. Should Business Errors Return a Fault or a Response?

Two common approaches exist; pick one and document it consistently in the contract:

- **Structured SOAP Fault**: suitable when an error prevents processing the operation, such as invalid data or unauthorized caller, per service policy.
- **Business response with status**: suitable for anticipated business outcomes modeled publicly in XSD, such as statuses `REJECTED`, `PENDING`, `ACCEPTED`.

Returning `SubmitOrderResponse(accepted=false)` when a customer exceeds credit limits works if API rules define that as a normal business outcome; however, the sample response in Section 2 makes `orderId` required, so you must either supply an `orderId` or **redesign the schema** to model rejections cleanly. Never return a payload missing `orderId` and call it a "valid error response."

## 7. Implementing Validation in Spring Web Services

Conceptual processing flow:

```mermaid
flowchart TD
    A["SOAP request via transport"] --> B["XML parser & SOAP message"]
    B --> C["Security / SOAP headers per config"]
    C --> D["Find endpoint by payload QName"]
    D --> E{"XSD payload valid?"}
    E -- "No" --> F["Block business logic and emit error per policy"]
    E -- "Yes" --> G["JAXB unmarshal and run service"]
    G --> H{"Business logic succeeded?"}
    H -- "Yes" --> I["Marshal SOAP response"]
    H -- "No" --> J["Business response or SOAP Fault"]
    I --> K["Optional response validation"]
```

This diagram only shows functional steps; exact ordering among security, mapping, interceptors, and unmarshalling depends on Spring-WS configuration. An early failure may prevent later steps from running.

In Spring-WS, `PayloadValidatingInterceptor` is commonly used to validate request/response payloads against XSD. Illustrative Java config for a schema on the classpath:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class ContractValidationConfiguration implements WsConfigurer {

    @Bean
    public XsdSchema orderSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/order-v1.xsd")
        );
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(orderSchema());
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        interceptors.add(interceptor);
    }
}
```

This follows standard Spring-WS APIs; when applying, verify against your version's APIs, place the XSD at `src/main/resources/xsd/order-v1.xsd`, and configure endpoints/JAXB accordingly. `validateRequest=true` checks request payloads; `validateResponse=true` helps catch XSD-invalid responses, though it adds overhead and requires careful handling of Faults if response validation fails. In production, enabling response validation depends on quality vs. performance trade-offs.

Key reminders:

1. **The service owns the schema**; never fetch and trust a schema from a client-supplied `xsi:schemaLocation`.
2. Published XSDs and runtime schema validators must share the exact same version; otherwise clients following the WSDL may be rejected by the server.
3. Payload validation does not replace authentication, authorization, WS-Security, message size caps, or hardened XML parser settings.
4. Interceptors can block requests before the business endpoint runs; also test that **no side effects occur** on invalid requests.
5. Default Fault responses from validation interceptors can vary in detail by version/config. If the contract requires `ValidationFault` as in Section 6, configure custom Fault mapping or resolvers and test exact output.

### Endpoint and QName Routing

Contract-aligned endpoint annotation example:

```java
@Endpoint
public class OrderEndpoint {
    private static final String NAMESPACE =
        "https://example.org/contracts/order/v1";

    @PayloadRoot(namespace = NAMESPACE,
                 localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        // Business service: verify customer, deduplicate requestId,
        // persist order, and build XSD-compliant SubmitOrderResponse.
        return orderService.submit(request);
    }
}
```

This snippet assumes Spring-WS imports, `orderService`, and JAXB classes are provided by the application. `@PayloadRoot` uses namespace URI and local part: different prefixes with the same QName route correctly; wrong namespaces may fail before reaching the endpoint's validation interceptor. With XSD-generated JAXB, actual request/response types may be wrapped in `JAXBElement` depending on schema structure and JAXB version.

## 8. Writing Contract Tests with Spring-WS

### 8.1. Testing Endpoints with MockWebServiceClient

`MockWebServiceClient` sends simulated SOAP payloads into your Spring-WS configuration and asserts responses. Conceptual test example:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.validPayload;

import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

// mockClient initialized from the Spring application context
StringSource validRequest = new StringSource("""
    <ord:SubmitOrderRequest
        xmlns:ord="https://example.org/contracts/order/v1">
        <ord:requestId>REQ-TEST-01</ord:requestId>
        <ord:customerId>CUS-100</ord:customerId>
        <ord:lines>
            <ord:line>
                <ord:sku>BOOK-001</ord:sku>
                <ord:quantity>2</ord:quantity>
            </ord:line>
        </ord:lines>
        <ord:currency>VND</ord:currency>
    </ord:SubmitOrderRequest>
    """);

mockClient.sendRequest(withPayload(validRequest))
          .andExpect(noFault())
          .andExpect(validPayload(
              new ClassPathResource("xsd/order-v1.xsd")
          ));
```

This example uses Java 15+ text blocks. `validPayload(...)` verifies the **response payload** matches the schema; pairing it with `noFault()` ensures no Fault occurred. For business-specific tests, also assert `orderId` and `accepted` using expected payloads or XPath. Checking only "response is valid per XSD" can miss wrong business results.

For invalid requests, separate expected failure classes:

- Cases N02–N09: when the validation interceptor runs per policy, expect the request to be blocked with no business logic executed.
- N01: may fail to match an endpoint due to wrong QName. Assert exact Fault shapes only after configuring explicit error mappings.
- N10: XML parse errors may arise in the message factory layer before reaching the endpoint.
- N11–N12: XSD may still pass, so verify domain rules and responses against published policy.

When client errors must yield a SOAP Fault, `ResponseMatchers.clientOrSenderFault()` helps check Fault category; also assert error codes/`detail` if the contract mandates a specific structure. For malformed XML or security rejections occurring before SOAP dispatch, testing over real HTTP/transport reflects behavior more accurately.

### 8.2. Testing SOAP Clients with MockWebServiceServer

`MockWebServiceServer` simulates the SOAP server called by `WebServiceTemplate`. For Spring-WS clients, verify:

- JAXB marshalling emits the exact QName and field order.
- The client sends the right SOAP version, `SOAPAction`, headers, and certificates/signatures if required by contract.
- The client unmarshals schema-compliant responses and handles structured SOAP Faults.
- Timeouts or HTTP failures are handled as transport errors, never mistaken for valid business responses.
- On retries, `requestId` stays identical so the receiver can deduplicate.

For instance, a client test should assert the outbound payload validates against `order-v1.xsd`, not merely that `WebServiceTemplate` reached the mock server.

### 8.3. Standalone XSD Validation in Java

You can use standard Java XSD validation to verify **payload elements** without booting a SOAP server:

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

SchemaFactory factory = SchemaFactory.newInstance(
    XMLConstants.W3C_XML_SCHEMA_NS_URI
);

// Restrict DTD/external schema access from external sources.
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

// Illustrative XSD path: use a trusted project-managed file.
Schema schema = factory.newSchema(
    new java.io.File("src/main/resources/xsd/order-v1.xsd")
);

String payload = """
    <ord:SubmitOrderRequest
        xmlns:ord="https://example.org/contracts/order/v1">
        <ord:requestId>REQ-TEST-01</ord:requestId>
        <ord:customerId>CUS-100</ord:customerId>
        <ord:lines>
            <ord:line>
                <ord:sku>BOOK-001</ord:sku>
                <ord:quantity>2</ord:quantity>
            </ord:line>
        </ord:lines>
        <ord:currency>VND</ord:currency>
    </ord:SubmitOrderRequest>
    """;

Validator validator = schema.newValidator();
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
validator.validate(new StreamSource(new StringReader(payload)));
```

If validation succeeds, `validate` returns without throwing; if invalid, `SAXParseException` or an appropriate `SAXException` is thrown. Depending on the JAXP provider, some security properties may be unsupported and require explicit configuration error handling rather than silent ignoring.

In practice, account for `xs:import`/`xs:include` and trusted catalog resolvers: setting `ACCESS_EXTERNAL_SCHEMA=""` blocks external schema loading, so pre-package required resources or configure a resolver for trusted paths. Never re-enable global network access just to make a test pass.

**Limitation of standalone validation:** it does not test SOAP Envelopes, WS-Security, WSDL bindings, HTTP statuses, endpoint mappings, or business logic. Use higher test layers to cover the full contract.

## 9. Designing Error Response Tests

A strong error test suite verifies not only that "an error happened," but that the **right error**, at the **right layer**, caused **no unintended side effects**.

| Scenario | How to Test | What to Assert |
|---|---|---|
| Not well-formed XML | Send SOAP XML with mismatched closing tag | Parser or transport rejects; no new order record created. |
| Wrong payload namespace | Change URI `v1` to `v2` | Not accepted as `v1` `SubmitOrderRequest`. |
| Missing field / facet violation | Send full Envelope with invalid `Body` content | Validation rejects; endpoint skips business logic if validation runs prior to processing. |
| Client fault | Send contract-violating request | SOAP Fault carries policy-compliant code and `detail`, without leaking internals. |
| XSD-invalid response | Force service to emit response missing `orderId` | Response validation test fails; invalid response is never published as success. |
| Business error | Send non-existent `customerId` | XSD may pass; service returns declared business result/Fault. |
| Duplicate submission | Resend recorded `requestId` | Does not create a second order if contract promises idempotency. |
| Unauthenticated | Send without required token/signature | Rejected at security layer; business logic never runs. |
| Interrupted response | Drop connection after server commits | Client reconciles by `requestId` instead of spawning unbounded new requests. |

Use distinct criteria at each layer:

1. **Schema-level**: right validation error type, valid/invalid XML sources behave as expected.
2. **Endpoint-level**: structured SOAP Fault or response, accurate QName routing, service uncalled on invalid payloads.
3. **Transport-level**: HTTP status, content type, SOAP version, timeouts, and connection open/close behavior.
4. **Cross-system contract-level**: a real client using published WSDL/XSD exchanges messages; verify namespace and version changes.

### Do Not Depend on Technical Validator Wording

Messages from `SAXParseException` vary across Java runtimes, XML parsers, and library versions. Never assert exact diagnostic strings like `"cvc-complex-type.2.4.a"` in a public contract unless the API explicitly standardizes them.

Better yet, return stable API error codes such as `INVALID_ORDER_REQUEST`; internal tests can log validator details, while integration tests assert business error codes, Fault detail QNames, and required fields.

## 10. Contract Review and Change Workflow

Even a small XSD change can break clients using WSDL-generated JAXB code:

| Contract Change | Likely Impact |
|---|---|
| Changing `targetNamespace` or root element name | Changes QName; old clients may be rejected or fail to route. |
| Reordering elements in `xs:sequence` | Old payloads fail XSD; generated JAXB code may change. |
| Adding a **required** element | Old requests omitting the new element are rejected. |
| Adding an **optional** element | Usually easier for old requests, yet old clients/validators must still be tested when receiving new responses. |
| Tightening pattern, maxLength, minOccurs, or enumeration | Previously valid messages become invalid. |
| Expanding enumeration | New server accepts more values, yet old clients with generated enums may fail on new values. |
| Changing SOAP Fault/`detail` structure | Old clients may fail to decode or classify errors. |
| Switching SOAP 1.1 to SOAP 1.2 | Affects Envelope namespace, HTTP binding, and SOAP Faults, not just prefixes. |

A contract modification workflow should include:

1. Maintain a set of **golden messages** including valid requests/responses and negative cases N01–N12.
2. Validate every example against the new schema; identify which cases intentionally change outcome.
3. Rerun endpoint and SOAP client tests, especially generated JAXB classes.
4. Run a real partner/simulator client over HTTP against published WSDL and XSD.
5. For incompatible changes, consider a new namespace/version or transition plan giving old clients time to upgrade.
6. Archive test results to prove why messages were accepted or rejected.

Contract-first does not mean XSD/WSDL is written only once. It means interface changes must be **deliberately designed and tested before** rolling out to deployment.

## 11. Security Related to Contract Testing

XSD validation must work alongside other controls:

- **Hardened parser:** restrict DTDs/entities and external resource lookups; set XML size and depth/structure limits to prevent resource exhaustion.
- **SOAP/WS-Security:** verify signatures, timestamps, tokens, certificates, or agreed authentication; schema-valid XML is not automatically trustworthy.
- **TLS and certificates:** authenticate connection peers; TLS handshake failures usually produce no SOAP Fault because traffic never reaches the SOAP layer.
- **Fault hygiene:** keep sensitive data out of `faultstring`, `Reason`, `Detail`, or publicly accessible logs.
- **Observability:** record request/correlation IDs, QNames, structured error codes, and tracing info while masking sensitive fields.

Note: in XML, a client-supplied `xsi:schemaLocation` is not a "trusted contract" for the server. XSDs and processing policies must come from trusted configuration. For operations requiring signatures, the content validated must match what was verified under a consistent security policy; any post-verification modification must be carefully scrutinized.

## 12. Practice Exercise: Predict Outcomes Before Running the Validator

Using the XSD in Section 2, review the mutations below and predict the outcome first:

| Sample | Change from Valid Payload | XSD-Valid? | Explanation |
|---|---|---|---|
| A | Prefix `ord` changed to `p`, keeping `v1` URI | **Yes** | QName unchanged. |
| B | `quantity=1` | **Yes** | Valid positive integer. |
| C | `quantity=0` | **No** | Outside `xs:positiveInteger`. |
| D | `currency=usd` | **No** | Enumeration is case-sensitive. |
| E | Omit `customerId` | **No** | Missing required element in `xs:sequence`. |
| F | Add a valid third `line` | **Yes** | `maxOccurs="unbounded"`. |
| G | `requestId` is spaces only | **No** | `xs:token` collapses whitespace; violates `minLength=1`. |
| H | Use namespace URI `.../order/v2` | **No** | QName does not match `v1` global element. |
| I | `customerId=CUS-NOT-REGISTERED` | **May be valid** | Valid per XSD type; business logic may reject. |
| J | `sku=BOOK_001` | **No** | Underscore not allowed by pattern. |
| K | `lines` has a `line` missing `sku` | **No** | Missing required element. |
| L | Replace `accepted=true` with `accepted=1` in response | **Yes** | `xs:boolean` accepts lexical values `true`, `false`, `1`, `0`. |

Common trap in the exercise: **XSD-valid** XML is not automatically business-valid; conversely, a request with a wrong root QName may be blocked by endpoint mapping before the XSD validator ever runs.

### Additional Testing Task

Create one more valid `SubmitOrderRequest` containing two `line` items, then create three invalid copies: one with a wrong namespace, one with `quantity=-1`, and one omitting `currency`. For each copy, document:

1. The full XML payload to send.
2. Which XSD or QName rule is violated.
3. Which layer will likely detect the error first given the configuration.
4. Actual SOAP Fault/HTTP behavior when executed against Spring-WS.
5. Proof that the service persists no new order when the request is rejected.

Do not merely log "test failed": test output must prove it failed for the **right reason** and protected business state.

## Summary

SOAP contract testing starts from **XSD and WSDL** but must extend to **actual wire XML, SOAP responses/Faults, and business side effects**. Keep a baseline suite of valid examples, craft invalid cases targeting one constraint at a time, pinpoint the detecting layer, and compare real responses against API policy.

In Spring Web Services, `PayloadValidatingInterceptor`, JAXB mappings, `@PayloadRoot`, `MockWebServiceClient`, and `MockWebServiceServer` support end-to-end contract verification from payloads to clients and endpoints. XSD validation does not replace business validation, XML security, or WS-Security; only combining all of those layers with interoperability testing keeps enterprise SOAP integrations dependable.
