# Validation Errors, SOAP Faults, and Publishable Response Content

In a **contract-first** **Spring Web Services (Spring-WS)** service, the XSD/WSDL tells clients what XML to send, while the server must verify requests before executing business logic. When data is invalid, the service must not only **detect the error**—it must also return a **SOAP Fault that is protocol-compliant, contract-stable, and safe to publish to partners**.

These are three separate tasks. The XSD validator knows an XML element appeared in the wrong spot or missed a field; the application service knows a SKU is discontinued; the WS-Security component knows a signature is invalid. **Not all technical details of those failures may be exposed in a SOAP Fault.** Broadcasting stack traces, table names, token contents, user data, or internal parser diagnostics can expose system internals without helping clients recover properly.

This lesson belongs to the **Data Validation** chapter of the `SPRING_WEB_SERVICES` module. It connects XSD/WSDL design, JAXB/OXM, endpoints, `PayloadValidatingInterceptor`, `EndpointExceptionResolver`, SOAP 1.1/1.2 Faults, XML security, WS-Security, certificates, and compatibility testing. Examples target Spring-WS 4.x and Java 17+/Jakarta JAXB; illustrative snippets note where application types or project configuration are required.

## Learning Objectives

After this lesson, you will be able to:

1. Classify **XML parse**, **XSD schema validation**, **JAXB binding**, **business validation**, **authorization**, **WS-Security**, and **server failure** errors.
2. Explain SOAP 1.1 Fault structure versus SOAP 1.2 Fault structure, especially `Client/Sender` and `Server/Receiver` codes.
3. Configure `PayloadValidatingInterceptor` to reject invalid requests while **not exposing raw validation errors**.
4. Design public error content using **stable codes, safe messages, correlation IDs, and bounded violation lists**.
5. Use `SoapFaultMappingExceptionResolver` and custom fault-detail hooks for business errors.
6. Distinguish a **WSDL-declared fault** from runtime exceptions or interceptor-generated faults without assuming they automatically align.
7. Design retry/no-retry policies for SOAP clients by error category without drawing false conclusions about transaction state.
8. Test fault bodies, details, namespaces, disclosure boundaries, security, and interoperability across Java/.NET clients.

## 1. Scenario: Invalid `SubmitOrder` Data

Suppose a purchasing service accepts orders via `SubmitOrder`. A client sends:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Body>
    <ord:SubmitOrderRequest>
      <ord:requestId>REQ-2026-0042</ord:requestId>
      <ord:buyerId>BUYER-21</ord:buyerId>
      <ord:items>
        <ord:item>
          <ord:sku>SKU-RED</ord:sku>
          <ord:quantity>0</ord:quantity>
        </ord:item>
      </ord:items>
    </ord:SubmitOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

If the XSD requires `quantity` from 1 to 999, `0` is a **schema validation** error. No database access is needed to tell the XML violates the contract.

Now change `quantity` to `3`. The XML is XSD-valid, yet `SKU-RED` does not exist. That is a **business error** basic schemas cannot determine. If the buyer lacks permission to order, that is an **authorization failure**. If the SOAP signature was tampered with, that is a **WS-Security failure**. If the database drops the connection while saving the order, that is an **infrastructure error**.

All of these may yield error responses, yet their codes, messages, published details, and client actions must differ.

### 1.1. Every Error Must Answer Three Questions

| Question | Example | Where It Is Decided |
| --- | --- | --- |
| **Should business logic run?** | `quantity=0` → no | XSD validator/interceptor |
| **What should the SOAP Fault say?** | `INVALID_REQUEST`, "Invalid request data" | Error contract and fault handler |
| **What should the client do?** | Fix quantity; do not retry identical bad request endlessly | Client recovery policy |

Do not conflate these three questions. A validator may detect an error accurately while still needing **publication rules** so internal details are never leaked.

## 2. Validation Layers and Where Errors Occur

A typical Spring-WS processing path:

~~~mermaid
flowchart TD
    A["HTTP/TLS, SOAP message"] --> B{"Well-formed XML and valid SOAP?"}
    B -- "No" --> X["Parse/transport/protocol error"]
    B -- "Yes" --> C["MessageDispatcher: endpoint mapping"]
    C --> D{"Endpoint found?"}
    D -- "No" --> Y["No endpoint / dispatch error"]
    D -- "Yes" --> E["EndpointInterceptor: WS-Security + XSD validation"]
    E --> F{"Message qualifies?"}
    F -- "No" --> Z["Security/validation SOAP Fault"]
    F -- "Yes" --> G["EndpointAdapter / JAXB"]
    G --> H["Application service: business rules + authorization"]
    H --> I{"Use case succeeded?"}
    I -- "No" --> J["Exception resolver → SOAP Fault"]
    I -- "Yes" --> K["JAXB response / response validation"]
    K --> L["SOAP response over transport"]
~~~

This is a layered diagram, not a guarantee that **all** errors flow through the same `EndpointExceptionResolver` or always yield a full SOAP Fault. Early parse/transport errors can occur **before any endpoint exists**; failures after a response has started streaming cannot always be turned into a clean fault.

| Error Type | Example | Detecting Component | Disclosure Note |
| --- | --- | --- | --- |
| Non-well-formed XML | Missing closing tag, broken namespace declaration | XML parser/message factory | Usually disclose only a generic XML error |
| SOAP protocol | Wrong Envelope namespace, unhandled `mustUnderstand` Header | SOAP infrastructure | SOAP Fault/protocol error per version |
| XSD schema validation | Missing `buyerId`, `quantity=0`, wrong `xs:sequence` | `PayloadValidatingInterceptor`/schema validator | Request error; avoid echoing raw parser diagnostics |
| JAXB/OXM | Missing root QName, unsupported unmarshal/marshal | Adapter/JAXB/OXM | Could be bad request or server misconfig; classify, do not guess from exception name |
| Business validation | SKU does not exist, quantity exceeds internal cap | Application/domain service | Stable business code; never leak sensitive data |
| Authorization | Buyer does not own order | Security policy/application service | Do not disclose other users' resources |
| WS-Security | Expired timestamp, invalid token/signature | Security interceptor | Public reason should usually be minimal |
| Database/remote service | Timeout, deadlock, downstream unavailable | Application/infrastructure | Server error or unknown outcome; separate retry policy |
| Response validation | Server generates XSD-invalid response XML | Response validator/tests | **Server-side bug**, never blame a valid request |
| Network delivery | Client times out after commit | Transport/network | No SOAP Fault may arrive; idempotency required |

### 2.1. Schema Validation Does Not Equal Business Validation

`xs:minInclusive` can forbid `quantity=0`, yet it cannot tell whether 3 units remain in stock. `xs:pattern` can enforce a `requestId` format, yet it cannot detect whether that `requestId` was already used with a different payload.

Separate responsibilities clearly:

- **XSD:** constraints stably expressible via XML types, sequences, cardinality, and namespaces.
- **Application service:** business invariants tied to state, databases, and transactions.
- **Security:** identity, signatures, certificates, and operation permissions.
- **Fault publisher:** translates failures into a **publishable error contract**, never passing internal exceptions verbatim.

### 2.2. Request Validation and Response Validation Differ

An XSD-invalid request is something **the client can fix**. An XSD-invalid response is typically **a server implementation bug**, since the server is emitting non-compliant data. Enabling response validation catches defects, yet **does not automatically guarantee** a SOAP Fault is emitted on an invalid response.

In Spring-WS `PayloadValidatingInterceptor`, invalid requests typically halt processing and produce a client/sender fault; invalid responses **do not automatically generate a fault** under this interceptor's standard behavior. Put appropriate logging, tests, and handling policies in place so bad data is never silently returned.

## 3. Designing the XSD from Scratch: Which Errors Can Schema Catch?

Illustrative file `src/main/resources/xsd/orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="RequestIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="8"/>
      <xs:maxLength value="64"/>
      <xs:pattern value="[A-Za-z0-9._-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="QuantityType">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="999"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="ItemType">
    <xs:sequence>
      <xs:element name="sku" type="xs:string"/>
      <xs:element name="quantity" type="ord:QuantityType"/>
    </xs:sequence>
  </xs:complexType>

  <xs:complexType name="ItemsType">
    <xs:sequence>
      <xs:element name="item" type="ord:ItemType"
                  minOccurs="1" maxOccurs="100"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="SubmitOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="ord:RequestIdType"/>
        <xs:element name="buyerId" type="xs:string"/>
        <xs:element name="items" type="ord:ItemsType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="SubmitOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <!-- Public error detail used in the SOAP Fault example. -->
  <xs:complexType name="ViolationType">
    <xs:sequence>
      <xs:element name="field" type="xs:string"/>
      <xs:element name="rule" type="xs:string"/>
      <xs:element name="message" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>

  <xs:complexType name="ViolationsType">
    <xs:sequence>
      <xs:element name="violation" type="ord:ViolationType"
                  minOccurs="1" maxOccurs="10"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="OrderFault">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="code" type="xs:string"/>
        <xs:element name="message" type="xs:string"/>
        <xs:element name="correlationId" type="xs:string"
                    minOccurs="0"/>
        <xs:element name="violations" type="ord:ViolationsType"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

</xs:schema>
~~~

This is a **learning XSD**, not a finalized production contract. Real systems should constrain `sku`, `buyerId`, error codes, and `field` with explicit rules; enums for `code`/`rule` or extensible error versioning can be defined. The example caps **published `violation` entries at 10**, while the app must still bound error string lengths and how many raw validation errors are processed internally.

Checks caught by the XSD:

| XML Request | Outcome |
| --- | --- |
| Exactly one `SubmitOrderRequest`, one `items` with 1..100 `item`s, quantity 1..999 | Structurally valid |
| Missing `buyerId` | Invalid because `xs:sequence` requires the field |
| `quantity=0` | Invalid because of `xs:positiveInteger` |
| `quantity=1000` | Invalid because of `maxInclusive=999` |
| Empty `items` | Invalid because `item minOccurs=1` |
| `items` with 101 `item`s | Invalid because of `maxOccurs=100` |
| `buyerId` before `requestId` | Invalid because of `xs:sequence` |
| XML prefix changed while namespace URI stays identical | Still valid |
| Root `SubmitOrderRequest` carries v2 namespace | Invalid under v1 contract |
| XSD-valid SKU that does not exist in inventory | XSD **does not know**; check in application service |

**Note:** declaring `OrderFault` in the XSD does not automatically convert Java exceptions into fault details matching this schema. A fault contract also requires matching WSDL definitions and runtime code constructing `SoapFaultDetail`.

## 4. What Is a SOAP Fault and How Does It Differ from a Success Response?

A SOAP request-response operation has two standard observable outcomes:

- **Success response**: SOAP Body holds `SubmitOrderResponse`, matching the output global element in the WSDL.
- **SOAP Fault**: SOAP Body holds `Fault` in the SOAP Envelope namespace, carrying a code, reason, and optional application-typed **detail**.

Never disguise an error as `SubmitOrderResponse(status="ERROR")` if the XSD/WSDL does not publish that status. A client using generated WSDL stubs would treat such a message as success despite business failure.

### 4.1. SOAP 1.1 Fault

Example of a schema error translated into a fault with **filtered** detail:

~~~xml
<env:Envelope
    xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <env:Body>
    <env:Fault>
      <faultcode>env:Client</faultcode>
      <faultstring>Invalid request data</faultstring>
      <detail>
        <ord:OrderFault>
          <ord:code>INVALID_REQUEST</ord:code>
          <ord:message>Please check the order information</ord:message>
          <ord:correlationId>c-6e9f1a</ord:correlationId>
          <ord:violations>
            <ord:violation>
              <ord:field>items.item.quantity</ord:field>
              <ord:rule>MIN_VALUE</ord:rule>
              <ord:message>Quantity must be greater than 0</ord:message>
            </ord:violation>
          </ord:violations>
        </ord:OrderFault>
      </detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
~~~

`faultcode=Client` is a **SOAP 1.1 protocol-layer code**, indicating an error tied to the sender's message. `INVALID_REQUEST` is an **application/business code** inside the fault detail. Both may appear together and **must not be conflated**.

This example does not imply `PayloadValidatingInterceptor` produces that detail by default. The default interceptor emits its own error detail shape when enabled; producing exact `ord:OrderFault` requires implementing a custom policy/fault builder or resolver.

### 4.2. SOAP 1.2 Fault

SOAP 1.2 has a different Envelope namespace and Fault structure:

~~~xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:v1">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">
          Invalid request data
        </env:Text>
      </env:Reason>
      <env:Detail>
        <ord:OrderFault>
          <ord:code>INVALID_REQUEST</ord:code>
          <ord:message>Please check the order information</ord:message>
        </ord:OrderFault>
      </env:Detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
~~~

SOAP 1.1 uses `Client/Server` while SOAP 1.2 uses `Sender/Receiver` for general classification, yet the `Fault` structure, namespaces, reason representation, and HTTP media types differ. **Never copy a 1.1 fragment verbatim into a 1.2 Envelope.** Check the active SOAP factory, WSDL binding, and client version.

### 4.3. How Much Information Should Be Disclosed?

| Field | What to Publish | Avoid |
| --- | --- | --- |
| SOAP Fault code | `Client/Sender` or `Server/Receiver` per error/protocol category | Tagging every error as `Server` or `Client` regardless of cause |
| Fault reason | Short, clear sentence with no sensitive data | Raw `exception.getMessage()` |
| Application error `code` | Machine-readable, stable code such as `INVALID_REQUEST` | Java exception or package names |
| `message` inside detail | Safe guidance to fix the error | SQL, filesystem paths, secrets, stack traces |
| `field` | Allowlisted logical field name | Raw XPath/XSD diagnostics, user input values, sensitive indices |
| `rule` | Predefined constraint code | Private regexes or confidential internal rules |
| `correlationId` | Non-PII ID for support lookup | Access tokens, account IDs, or unvalidated caller IDs |
| `violations` list | Bounded count and length | Thousands of parser errors or reflected payload fragments |

`OrderFault` is a **public contract**: changing element names, namespaces, required fields, or error codes can break clients just like changing requests or responses.

## 5. Configuring `PayloadValidatingInterceptor` Safely

Spring-WS provides `org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor` to validate payloads against XSD. Per the Spring-WS 4.1.4 API:

- By default, the validator checks **requests**; enable `validateResponse` if you want to validate responses.
- Schema-invalid requests cause the interceptor to **halt processing** and create a SOAP `Client/Sender` fault for SOAP messages.
- **Schema-invalid responses are not automatically turned into SOAP Faults** by this interceptor; fault responses themselves are not validated like success responses.
- In `AbstractFaultCreatingValidatingInterceptor`, `addValidationErrorDetail` defaults to **true**, which can embed verbatim validator errors into `detail`.

Therefore, for externally exposed production services, consider **disabling raw validation details** unless there is an explicit review policy governing what may be published.

### 5.1. Spring-WS Configuration Bean

~~~java
import java.util.List;
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
@EnableWs
public class OrdersValidationConfiguration implements WsConfigurer {

    @Bean
    public PayloadValidatingInterceptor ordersValidator() {
        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();

        validator.setSchema(
            new ClassPathResource("xsd/orders-v1.xsd"));

        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        // Never return verbatim SAXParseException/XML diagnostics.
        validator.setAddValidationErrorDetail(false);

        // Safe, stable wording at the public layer.
        validator.setFaultStringOrReason("Invalid request data");
        validator.setFaultStringOrReasonLocale(
            Locale.forLanguageTag("en"));

        return validator;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(ordersValidator());
    }
}
~~~

When applying this code, ensure `@EnableWs`, servlet mappings, and Spring-WS beans do not duplicate existing Boot auto-configuration.

You can use `setXsdSchema(XsdSchema)` if an XSD bean already exists, or `setSchemas(Resource...)`/a schema collection for multi-file contracts. The `ClassPathResource` path must exist inside the runtime JAR/WAR.

### 5.2. Why `setAddValidationErrorDetail(false)` Matters

When raw detail is enabled, the validator can place **exact diagnostic messages** from `SAXParseException` into the SOAP Fault, including element/type names, invalid XML snippets, or parser-specific details.

Even if a parser message **contains no credentials**, public APIs should not expose that wording because:

1. Wording varies across parser implementations, providers, and versions; clients cannot parse it reliably.
2. It can reveal internal schema structure, internal field names, or input values.
3. Error counts and message sizes may violate policy bounds.
4. Schema updates can change error text for the same failing request.
5. Localization and user-friendly messaging are harder than mapping machine-readable codes.

Disabling raw detail establishes a **safe default**. If clients need to know which field failed, **build an allowlist filter**: map errors to approved `field`/`rule`/`message` entries with a strict item cap rather than emitting raw `SAXParseException.getMessage()`.

### 5.3. Response Validation Is Not a Sanitizer

Enabling `validator.setValidateResponse(true)` catches XSD-invalid XML responses generated by the server during development and testing. However, it **does not replace**:

- Checking which data a caller is allowed to receive.
- Enforcing field-level permissions on sensitive attributes.
- Ensuring error codes never contain internal values.
- Validating fault response details against schema.
- Protecting HTTP responses once streaming to the client has started.

Under the default API, the validator logs and halts the response interceptor chain on invalid responses; **it does not automatically synthesize a corresponding SOAP Fault**. Write tests to catch failures and fix mappers/XSDs. For critical services, add observability and response schema tests rather than hoping a validator will "auto-fix" marshalled output.

## 6. Business Validation: Errors After XML Is XSD-Valid

Suppose a request has `quantity=3` and a syntactically valid SKU, yet the system does not sell `SKU-RED` or the buyer exceeds an order limit. That is not a `SAXParseException`, and you should never force XSD to check database state.

### 6.1. Business Invocation Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as SOAP client
    participant I as PayloadValidatingInterceptor
    participant E as @Endpoint
    participant A as Application service
    participant R as Fault resolver
    C->>I: XSD-valid SubmitOrderRequest
    I-->>E: Proceed
    E->>A: submit(command)
    A->>A: Check SKU / permissions / state
    A-->>E: OrderRuleViolationException
    E-->>R: Exception bubbles up
    R-->>C: SOAP Fault per public error policy
~~~

This error path differs from an interceptor emitting a fault directly at validation time. What matters is maintaining **one unified publication policy** for error codes, detail namespaces, and disclosure levels regardless of whether the fault originates in an interceptor or a service.

### 6.2. Public Error Codes Are Not Exception Class Names

An example error code catalog:

| Public Code | Category | Meaning / Actionability |
| --- | --- | --- |
| `INVALID_REQUEST` | Validation | XML/payload fails contract; fix input |
| `SKU_NOT_AVAILABLE` | Business rule | Item unavailable; pick another SKU or contact support |
| `ORDER_LIMIT_EXCEEDED` | Business rule | Exceeds business limit; adjust order |
| `REQUEST_ID_CONFLICT` | Idempotency | Same key sent with different payload; no new order created |
| `NOT_AUTHORIZED` | Security/authorization | Caller unauthorized; do not disclose resources |
| `SERVICE_TEMPORARILY_UNAVAILABLE` | Server | Temporary system error; retry per policy |
| `UNEXPECTED_ERROR` | Server | Unexpected failure; investigate using correlation ID |

Never return names like `org.hibernate.exception.ConstraintViolationException` or `SqlIntegrityConstraintViolationException` to clients. Even for database unique constraint violations, the application must determine semantically whether it represents `REQUEST_ID_CONFLICT` or an internal data error, and publish only a defined public code.

### 6.3. XSD Errors and Business Errors Should Not Accidentally Couple

Whether the application distinguishes "SKU does not exist" from "SKU exists but out of stock" is a rule that may be published or intentionally masked per policy. If knowing whether a SKU exists is sensitive, collapse both into `SKU_NOT_AVAILABLE` to prevent enumeration.

Error granularity depends on **the API surface and caller audience**. Information safe for an authenticated logistics partner may be unsafe on an unauthenticated public endpoint. Review the error catalog as part of the integration interface.


## 7. `EndpointExceptionResolver` and Error Mapping Policies

Spring-WS uses `EndpointExceptionResolver` to handle exceptions in the endpoint flow. Common SOAP options include:

| Mechanism | Role | Caveat |
| --- | --- | --- |
| `SimpleSoapExceptionResolver` | Creates SOAP Server/Receiver fault for exceptions | By default may use **exception message** as reason |
| `SoapFaultMappingExceptionResolver` | Maps exception classes to configured codes/strings | Requires explicit mappings and a safe default fault |
| `SoapFaultAnnotationExceptionResolver` | Uses `@SoapFault` on exception classes | Does not automatically generate complex detail schemas |
| Custom `EndpointExceptionResolver` or subclass | Generates custom detail/application codes, correlation IDs, and policy | Must ensure serializer never leaks sensitive data |

**Note:** `PayloadValidatingInterceptor` can **create faults directly** inside `handleRequestValidationErrors` without the application service throwing an exception; not every XSD error passes through the endpoint fault mapper. If you want all errors to share the same `OrderFault` schema, build a consistent fault-rendering path shared by both the interceptor and business exceptions.

### 7.1. Configuring Mappings Without Exposing Exception Messages

Illustrative Spring-WS configuration bean:

~~~java
import java.util.Properties;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class OrdersFaultConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver ordersFaultResolver() {
        SoapFaultMappingExceptionResolver resolver =
            new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();

        // Project-defined application-layer exceptions.
        mappings.setProperty(
            OrderRuleViolationException.class.getName(),
            "CLIENT,Invalid order data");

        mappings.setProperty(
            RequestIdConflictException.class.getName(),
            "CLIENT,Request identifier conflict");

        resolver.setExceptionMappings(mappings);

        // Never emit raw ex.getMessage() on server failures.
        SoapFaultDefinition defaultFault = new SoapFaultDefinition();
        defaultFault.setFaultCode(SoapFaultDefinition.SERVER);
        defaultFault.setFaultStringOrReason(
            "Service is temporarily unable to process the request");
        resolver.setDefaultFault(defaultFault);

        // Set order according to the project's active resolver chain.
        resolver.setOrder(-1);
        return resolver;
    }
}
~~~

Wrapped `import` statements in code blocks should stay on **a single line** when applied. `OrderRuleViolationException` and `RequestIdConflictException` are application-defined classes. `CLIENT`/`SERVER` in mappings are translated by Spring-WS into Client/Server or Sender/Receiver depending on SOAP version; verify wire output in both versions if your service supports both.

**Why set a safe default fault?** Without a fallback, a technical exception can fall back to exposing internal message text containing hostnames, SQL, file paths, or sensitive data. The default reason must be a generic message; diagnostic details belong in access-controlled logs and metrics.

### 7.2. Connecting Java Exceptions to `OrderFault`

To emit structured details, subclass `SoapFaultMappingExceptionResolver` and override:

~~~java
@Override
protected void customizeFault(
        Object endpoint, Exception ex, SoapFault fault) {
    // 1. Accept only approved business exception types.
    // 2. Build an OrderFault DTO holding public code/message.
    // 3. Marshal the DTO to XML into fault.addFaultDetail().
    // 4. Never copy internal exception messages into detail.
}
~~~

This is an **extension-point skeleton**: `AbstractSoapFaultDefinitionExceptionResolver.customizeFault(Object, Exception, SoapFault)` receives the created fault. You can call `SoapFaultDetail.addFaultDetailElement(QName)` or pass `fault.addFaultDetail().getResult()` to a JAXB marshaller to write an `OrderFault` root matching the namespace/XSD.

Example of published data **without** leaking raw exceptions:

~~~java
if (ex instanceof OrderRuleViolationException rule) {
    OrderFault publicFault = new OrderFault();
    publicFault.setCode(rule.publicCode());       // Whitelisted
    publicFault.setMessage(rule.publicMessage()); // Safe, stable
    // JAXB marshaller writes publicFault into SoapFaultDetail Result.
}
~~~

`OrderFault` is assumed to be the JAXB class generated from section 3's `OrderFault` XSD; `rule.publicCode()` and `rule.publicMessage()` are application-designed APIs that never copy `getMessage()` or unvetted data. In production code, handle marshalling failures carefully so an error while building a fault **does not trigger a new information-leak chain**.

One subtle pitfall: both a validation interceptor and a resolver may try to write `SoapFaultDetail`. Avoid **adding two mismatched detail roots** or mixing raw validator detail with filtered `OrderFault` entries. Designate **one clear owner of fault details** for each error branch.

### 7.3. What Does `@SoapFault` Solve?

You can annotate exceptions directly:

~~~java
@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid request data")
public class InvalidOrderException extends RuntimeException {
    // ...
}
~~~

This requires importing `org.springframework.ws.soap.server.endpoint.annotation.SoapFault` and `FaultCode`, plus configuring `SoapFaultAnnotationExceptionResolver` so the annotation is honored. While handy for fault codes/reasons, it **does not replace structured detail design/serialization**. Leaving the fault reason defaulted to the exception message risks data leaks if exceptions carry sensitive strings.

In Spring-WS, multiple resolvers can coexist. Review **order/precedence and exception scope**; an earlier resolver catching an exception prevents later resolvers from adding custom fault details.

## 8. Must the WSDL Declare `OrderFault`?

In contract-first design, the answer depends on error type and partner expectations. A **structured business fault** should generally be declared explicitly in the WSDL so client generators know the fault message and XSD types.

### 8.1. WSDL 1.1 Declared Fault

Illustrative **abbreviated fragments** in a WSDL 1.1 document with namespace `ord=urn:example:orders:v1`, assuming matching input/output messages are already defined:

~~~xml
<wsdl:message name="OrderFaultMessage">
  <wsdl:part name="fault" element="ord:OrderFault"/>
</wsdl:message>

<wsdl:portType name="OrdersPort">
  <wsdl:operation name="SubmitOrder">
    <wsdl:input message="ord:SubmitOrderRequestMessage"/>
    <wsdl:output message="ord:SubmitOrderResponseMessage"/>
    <wsdl:fault name="OrderFault"
                message="ord:OrderFaultMessage"/>
  </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoapBinding" type="ord:OrdersPort">
  <!-- soap:binding / input / output omitted -->
  <wsdl:operation name="SubmitOrder">
    <wsdl:fault name="OrderFault">
      <soap:fault name="OrderFault" use="literal"/>
    </wsdl:fault>
  </wsdl:operation>
</wsdl:binding>
~~~

In a complete WSDL, declare `wsdl`/`soap` namespaces, all message types, `soap:binding`, binding `wsdl:input`/`wsdl:output`, and `wsdl:service`. The fragment highlights the chain:

~~~text
SOAP Fault detail
    ↓ QName
{urn:example:orders:v1}OrderFault
    ↓ WSDL part/@element
OrderFaultMessage
    ↓ wsdl:portType/wsdl:fault
SubmitOrder operation
    ↓ binding wsdl:fault + soap:fault
SOAP 1.1 document/literal fault contract
~~~

Declaring a SOAP Fault in the WSDL does **not make the runtime automatically map** `OrderRuleViolationException` to that fault. You still need a resolver and serializer producing the right QName and type.

### 8.2. Not Every Fault Can or Should Be Modeled as One Business Fault

Some failures happen **before an endpoint or operation is identified**: unparseable XML, wrong SOAP version, unmatched request mapping, or certain WS-Security errors. For those, infrastructure may emit a protocol-level SOAP Fault without `OrderFault` detail.

Conversely, `INVALID_REQUEST` or business rule errors can be standardized as `OrderFault` per the WSDL if the contract defines it. Do not expect early protocol/security failures to automatically pass through a business resolver that the framework never invokes at that stage.

### 8.3. Dynamic vs. Static WSDLs

`DefaultWsdl11Definition` typically infers operations from XSD global elements suffixed with `Request`/`Response`. Simply **adding an `OrderFault` global element** to the XSD does not guarantee the generator builds every `wsdl:fault` with the intended business semantics.

When multiple partners generate clients and rely on strict fault-detail compatibility, consider **publishing a reviewed static WSDL** with explicit fault messages/bindings, or verify with automated tests that your dynamic WSDL emits every required element. Inspecting the XSD alone is not enough.

### 8.4. Versioning Errors Just Like Responses

Breaking changes include:

- Changing `OrderFault`'s namespace or local name.
- Renaming error codes handled by clients.
- Turning an optional detail field into a required one.
- Changing `violations` from 0..n to another representation.
- Switching `faultCode` from Client to Server, altering client retry behavior.
- Switching SOAP 1.1 to 1.2 without binding and client support.

Test **old client → new server** and **new client → old server**, and define a policy for unknown future error codes so clients do not crash on a newly introduced code.

## 9. Policy for Publishable Error Content

"Publishable" does **not mean sending everything the server knows**. It is a security and product decision balancing partner self-service debugging against data exposure limits.

### 9.1. Three Information Tiers

| Tier | Information | Where Allowed? |
| --- | --- | --- |
| **Public contract** | Error code, generic reason, allowlisted field/rule, correlation ID | SOAP Fault returned to partners |
| **Internal diagnostic** | Redacted validation trace, exception type, request context, bounded metrics | Access-controlled logs/traces |
| **Secret/sensitive** | Passwords, access tokens, private keys, payment data, unnecessary PII | Never in Faults; must also be masked/protected in logs |

For example, `SAXParseException` might emit a technical message:

~~~text
cvc-minInclusive-valid: Value '0' is not facet-valid
with respect to minInclusive '1' for type 'QuantityType'.
~~~

In controlled internal logs, knowing this cause is helpful. In the public SOAP Fault, all you need is:

~~~text
code: INVALID_REQUEST
field: items.item.quantity
rule: MIN_VALUE
message: Quantity must be greater than 0
~~~

Here, `field` is a **logical identifier** verified and allowlisted by the system, not an arbitrary caller-supplied XPath or parser stack trace.

### 9.2. Publish Only Errors Clients Can Act On

A practical policy:

- **Client can fix input:** provide a clear description without reflecting sensitive data.
- **Client needs to re-authenticate:** give a generic credentials/signature error without leaking token-validity nuances that aid key-guessing attacks.
- **Client lacks permission:** depending on threat model, avoid revealing whether the resource exists.
- **Server error:** return "Unable to process request" with a correlation ID; omit internal endpoints or SQL.
- **Partner-dependency error:** report the appropriate error category and retry guidance without exposing backend topology.
- **Complex validation:** cap total violations, deduplicate repeated errors, and handle overflow cleanly.

### 9.3. Specific Values to Protect

1. **Input values:** never echo customer names, emails, birthdates, tokens, auth codes, or entire invalid field values.
2. **Paths:** avoid filesystem paths, classpaths, JDBC URLs, internal hostnames, or topic names.
3. **Stack traces:** never emit Java frames or internal package names.
4. **Parser errors:** never couple public APIs to raw `cvc-*` diagnostics.
5. **Regex/business policies:** avoid disclosing internal rules that could be gamed, aside from contract-declared rules.
6. **Correlation IDs:** UUIDs/correlationIds must contain no secrets; if client-supplied, bound format/length and prevent log injection.
7. **Localized messages:** clients must branch on **`code`**, never by parsing translated text.
8. **Counts and sizes:** cap both Faults and logs to prevent amplification/DoS.

### 9.4. Do Not Leak Information via Error Differences

An order-lookup API returning `ORDER_NOT_FOUND` when missing and `ACCESS_DENIED` when present but unauthorized leaks whether the order exists. Under threat models requiring anti-enumeration, consider a unified public message (e.g., "Order unavailable") while keeping distinct causes in internal logs.

Similarly, keep signature errors minimal: telling the public "certificate X exists but nearly matched" helps attackers optimize brute-force attempts. **Information disclosure must be reviewed per caller audience, not just inside an exception mapper.**

## 10. SOAP Faults, Transactions, and Retry Policies

### 10.1. SOAP Codes Do Not Decide Everything

A Client/Sender fault usually signals a request problem, yet **not every Client fault is non-retryable**. Expired authorization may only require refreshing credentials, while a business rate limit may call for waiting per policy. Conversely, a Server/Receiver fault can happen **after the transaction has already committed**, so retrying an order-creation request without idempotency can create duplicates.

| Outcome Category | What the Client Should Do | Risks to Consider |
| --- | --- | --- |
| `INVALID_REQUEST` | Fix XML/values and send an updated command | Do not infinitely retry the same bad payload |
| `REQUEST_ID_CONFLICT` | Query status/reconcile intent; never rotate `requestId` just to bypass the lock | Can cause duplicate side effects |
| `NOT_AUTHORIZED` | Authenticate/authorize per policy | Never leak credentials in logs/Faults |
| `SKU_NOT_AVAILABLE` | Pick another SKU or handle in business flow | Avoid exposing private catalog details |
| `SERVICE_TEMPORARILY_UNAVAILABLE` | Backoff/jitter and bounded retry when safe | Prior attempt may have committed |
| Timeout/connection reset | Query status or retry **with the same idempotency key** | Cannot assume server rolled back |
| SOAP Fault in WS-Security branch | Fix policy/certificate/token; do not brute-force | May require ops/reconfiguration |

### 10.2. "Fault" Does Not Mean "DB Rollback"

Failures occur at different points in time:

~~~mermaid
flowchart TD
    A["SOAP request"] --> B["XSD + Security validation"]
    B --> C{"Valid?"}
    C -- "No" --> D["Fault before business logic"]
    C -- "Yes" --> E["@Transactional application service"]
    E --> F{"Commit succeeded?"}
    F -- "No" --> G["Fault/transport error: verify outcome"]
    F -- "Yes" --> H["JAXB marshal SOAP response"]
    H --> I{"Response sent/received?"}
    I -- "Yes" --> J["Client receives success"]
    I -- "No" --> K["Server committed, yet client may not know"]
    K --> L["Idempotent retry / GetStatus"]
~~~

An XSD error typically rejects **before the use case**; a response marshalling or network failure **can occur after commit**. Clients therefore cannot deduce transaction state from HTTP status or the mere presence of a SOAP Fault.

For side-effecting commands, specify `requestId`, uniqueness constraints, and reliable status queries for retries. Never advise "on Server error, send a fresh `requestId`" when the previous attempt might have created an order.

## 11. WS-Security, XML Security, and Fault Disclosure

### 11.1. Signatures, Tokens, and XSD Answer Different Questions

- **XSD validation:** does the XML match the schema, types, cardinality, and order?
- **WS-Security:** do signatures, timestamps, tokens, and encryption satisfy policy?
- **TLS/mTLS:** is the transport protected, and are certificate chain/hostname/client identity valid?
- **Authorization:** is the authenticated principal permitted to act on that specific data?

An XSD-valid request **can still be forged**. A validly signed request **can still violate business rules**. Never use one layer's pass as an excuse to skip another.

### 11.2. Never Expose Raw Security Exceptions

`Wss4jSecurityInterceptor` and the security stack handle bad tokens, expired timestamps, signature mismatches, and untrusted certificates. They can generate faults under their own policies and do not necessarily flow through the same application exception resolver.

When designing error content:

- Return a generic reason like "Request does not satisfy security policy" when sufficient for the contract.
- Never echo tokens, private certificate material, decoded credentials, or raw signed fragments.
- Never reveal overly granular verification details that assist brute-force attacks.
- Write access-controlled logs with correlation IDs, normalized error categories, and masked details.
- Configure certificate trust, hostname verification, and rotation separately at the transport/security layer.

### 11.3. Harden XML Parsers Before Validation Runs

Untrusted XML can trigger XXE, external entity resolution, entity expansion, or oversized documents. Harden parsers and message factories, restrict DTDs/external entities, and cap request size, node counts, depth, and processing time.

Do not try to solve XXE by "returning a safe SOAP Fault" after the parser has already read a local file. **Parser hardening must take effect before input is processed.** For signed SOAP messages, verify that the signed XML node is the exact node consumed by JAXB/endpoints; avoid broad local-name XPath queries that expose XML signature wrapping risks.

### 11.4. What About Errors Before `@Endpoint` Exists?

`PayloadValidatingInterceptor` is an endpoint interceptor running in the invocation chain **after mapping selects an endpoint**. If XML fails to parse, the HTTP path is wrong, the TLS handshake fails, or no mapping matches, that interceptor may never run.

Protect across multiple layers: gateway/HTTP filters, transport parsers, WS-Security/endpoint interceptors, and application policies. Never claim a single custom fault resolver uniformly formats **every error in the system** regardless of where it occurs.

## 12. Observability: Public Errors vs. Internal Information

Strong partner support does not require dumping full exceptions. Instead:

~~~text
Public SOAP Fault
  ├── code: INVALID_REQUEST
  ├── message: Invalid request data
  └── correlationId: c-6e9f1a

Protected telemetry
  ├── correlationId: c-6e9f1a
  ├── operation: SubmitOrder
  ├── classification: XSD_VALIDATION
  ├── internalValidationCategory: MIN_INCLUSIVE
  ├── durationMs: ...
  └── sampled, redacted diagnostic (if policy allows)
~~~

A correlation ID is **not a secret**, yet it should never embed real emails, phone numbers, or account IDs. Validate it if client-supplied; if server-generated, use a stable collision-resistant format. Partners can pass this ID to support teams to look up details in access-controlled internal logs.

### 12.1. Useful Metrics

| Metric | Purpose | Avoid |
| --- | --- | --- |
| Error count by operation and public code | Spot contract regressions | Putting raw `orderId`/email as metric labels |
| `INVALID_REQUEST` rate | Measure client payload quality | Mixing with server errors and misattributing blame |
| Response validation failure rate | Catch server/serializer bugs | Publishing internal diagnostics externally |
| SOAP Fault Client/Sender vs. Server/Receiver | Track error trends | Treating Fault code alone as complete business metrics |
| WS-Security/TLS errors by category | Monitor certificate/policy integration | Logging private keys or tokens |
| Timeout retries / idempotency conflicts | Monitor system stability | Inferring transaction success/failure from HTTP status alone |

Do not log **entire SOAP Envelopes** for every request. If enabling XML logging for debugging, apply sampling, redaction, retention limits, and access controls.

## 13. Testing Validation Errors and Publishable Content

An error contract is trustworthy only when external clients can receive and interpret the **wire XML** accurately.

### 13.1. Test Matrix

| Case | SOAP Expectation | Disclosure Check |
| --- | --- | --- |
| Missing `buyerId` | Client/Sender fault | No raw SAX parser text |
| `quantity=0` | Client/Sender fault | Generic code or filtered detail |
| `quantity=1000` | Client/Sender fault | Never reaches application service |
| Empty `items` | Client/Sender fault | No internal schema path leaked |
| Wrong request namespace | Schema/mapping error per config | Never routed to wrong version endpoint |
| Non-well-formed XML | Parse/protocol error; may lack application detail | No stack trace |
| XSD-valid XML with nonexistent SKU | Business fault per policy | Safe `SKU_NOT_AVAILABLE` code |
| Same `requestId`, different payload | `REQUEST_ID_CONFLICT` fault | Does not echo previous payload |
| Principal lacks permission | Fault/rejection per security policy | Does not leak order existence if policy forbids |
| Bad signature/timestamp | Security fault | No token/certificate leaked |
| Unhandled `NullPointerException` on server | Server/Receiver fault | Generic reason, no stack trace |
| Response missing `status` | Validation/tests detect server bug | Never turned into "client sent bad data" |
| Fault detail with > 10 violations | Never published beyond policy cap | Size/length limits enforced |
| SOAP 1.1 client | Proper SOAP `Client/Server` structure | `detail` carries right QName |
| SOAP 1.2 client | Proper SOAP `Sender/Receiver` structure | `env:Detail` uses right namespace |
| Java client generated from WSDL | Receives fault with matching code and detail | Typed binding works |
| .NET client generated from WSDL | Receives same semantics despite different binding model | Interoperability |
| Failure after DB commit | Client may see fault/timeout | Idempotent retry creates no duplicates |
| Fault before endpoint mapping | Do not expect business resolver to run | Test gateway/transport behavior |

### 13.2. Testing `PayloadValidatingInterceptor` with `MockWebServiceClient`

Spring-WS Test provides `clientOrSenderFault()` to assert the right fault class per SOAP version. Test skeleton:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

// Assumes applicationContext + Spring-WS beans are configured.
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

client.sendRequest(
        withPayload(new StringSource(invalidSubmitOrderXml)))
      .andExpect(
        clientOrSenderFault("Invalid request data"));
~~~

`StringSource` is a Spring XML utility. `invalidSubmitOrderXml` must be the `SubmitOrderRequest` **payload root** (not a full SOAP Envelope when using `withPayload`). With `validateRequest=true` and a matching endpoint mapping, schema errors must be blocked before the business call.

The test above **does not yet inspect the fault detail**. Add assertions on the SOAP Envelope or a custom `ResponseMatcher` to verify:

- No raw validation messages, Java class names, filesystem paths, SQL, or tokens appear.
- Detail root namespace/QName and `code`, `message`, `correlationId` fields conform to policy.
- With `setAddValidationErrorDetail(false)`, no raw validator detail is emitted.
- If policy specifies custom `OrderFault`, the custom validator/resolver actually emits schema-compliant detail.

### 13.3. Testing Business Faults and Resolvers

Mock the application service to throw `OrderRuleViolationException` and send an **XSD-valid** request. Expectations:

1. Request passes XSD validation and mapping.
2. Endpoint invokes the service.
3. Resolver selects the appropriate `Client/Sender` fault.
4. Detail root `{urn:example:orders:v1}OrderFault` contains the approved public code.
5. Reason/detail does not reflect internal exception messages.
6. Correlation ID appears if required by the contract and populated by the active interceptor/context branch.

Also test **unmapped** exceptions to verify the `Server/Receiver` fallback uses a generic reason. Do not test only the "neat" error path.

### 13.4. Response Validation and Serialization Errors

Write a test returning a response with a schema-invalid `status`; with `validateResponse` enabled, verify detection per Spring-WS behavior, **without assuming the interceptor automatically emits a fault**. Add marshalling, schema validation, and log/metric tests to prevent shipping invalid responses.

If a SOAP response was partially sent or the client disconnected, only a transport error may occur. Integration tests should separate fault paths from network paths.

### 13.5. Client-Side Tests

On the SOAP client side, `MockWebServiceServer` can simulate:

- SOAP 1.1 Client faults and Server faults.
- SOAP 1.2 Sender/Receiver faults (when supported by the client/message factory).
- Transport/timeout errors with no SOAP response.
- Details missing optional fields or carrying a new error code.
- Faults containing UTF-8 Vietnamese text, or changed XML prefixes with matching namespace URIs.

With `WebServiceTemplate`, verify that SOAP Fault handling takes a distinct path from success unmarshalling (typically throwing a SOAP fault client exception or invoking a configured fault resolver/handler). Never try to force a Fault into JAXB `SubmitOrderResponse`.

### 13.6. Testing Real WSDL Faults

Do not stop at Java classes. Also:

1. Fetch the WSDL from the live published endpoint.
2. Trace `wsdl:operation/wsdl:fault` to `wsdl:message/part` and the global `OrderFault` element.
3. Verify `soap:fault use="literal"` in the relevant binding.
4. Generate sample Java/.NET clients from the WSDL.
5. Trigger real errors to compare XML fault detail/QName/namespace against the WSDL.
6. Test old clients against new WSDL/XSD versions per compatibility policy.

An XSD containing `OrderFault` that neither the WSDL nor the resolver uses is **an incomplete error contract**, not a success just because the build is green.

## 14. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Better Alternative |
| --- | --- | --- |
| Echoing `SAXParseException.getMessage()` in Faults | Leaks schema details/values and couples to parser wording | Generic fault reason + optional safe violations |
| Using `exception.getMessage()` for all faults | Leaks SQL, paths, tokens, or internal state | Public error catalog |
| Returning HTTP 200 + out-of-schema `status="ERROR"` | Clients treat as success; breaks schema | Contract-compliant SOAP Fault |
| Tagging XSD errors as Server faults | Misassigns blame and triggers bad client retries | Client/Sender fault per policy |
| Tagging response validation failures as Client faults | Masks server bugs | Server-side incident + recovery |
| Adding `OrderFault` to XSD assuming runtime emits it automatically | Clients receive unexpected detail structure | Tested resolver/serializer |
| Enabling raw validation detail and custom faults together | Two inconsistent detail sources; leaks raw errors | Single owner of fault details |
| Clients matching only on `faultstring` | Breaks under localization | Stable `code`/QName |
| Putting `requestId` or customer names in metric labels | Leaks PII and explodes cardinality | Operation + public code |
| Returning "order exists but you don't own it" to unauthorized callers | Leaks resource existence | Threat-model-aligned disclosure policy |
| Assuming Server fault means DB rollback | Failure can happen post-commit | Idempotency + status query |
| Retrying commands with a new `requestId` after timeout | Can create duplicate side effects | Reuse same key for same intent |
| Treating `wsse:Security` Header presence as authenticated | Easily spoofed | WSS4J validation |
| Selecting XML nodes by local name only | XML signature wrapping / version mixups | QName + security-aware parsing |
| Calling Java methods directly and assuming SOAP Faults work | Bypasses dispatcher/interceptor/resolver | `MockWebServiceClient` and wire tests |
| Unbounded error lists in responses | Amplification/DoS | Cap violation count/bytes and sanitize |

## 15. Process for Designing an Error Contract

~~~mermaid
flowchart TD
    A["Enumerate failure modes"] --> B["Classify: schema / business / security / server"]
    B --> C["Choose SOAP Fault codes per version"]
    C --> D["Define public error codes and safe messages"]
    D --> E["XSD OrderFault + WSDL binding where needed"]
    E --> F["Validator policy: disable raw details"]
    F --> G["Exception resolver / custom detail mapping"]
    G --> H["Security review: PII, tokens, stack traces"]
    H --> I["Test SOAP 1.1/1.2 + Java/.NET"]
    I --> J["Monitoring, versioning, and client recovery"]
~~~

Minimum review checklist:

1. Are XSD, business, authorization, WS-Security, and infrastructure errors clearly separated?
2. For each error, does the client have a clear action and know whether retrying is safe?
3. Are public reasons and details ever pulled verbatim from exception messages?
4. What is the maximum number of violations, and what are the field length bounds?
5. Are field paths allowlisted **logical field names**?
6. Is there a server-controlled correlation ID tied to access-controlled log lookup?
7. Do SOAP 1.1 and 1.2 use the right Fault codes and structures?
8. Does the WSDL declare fault details where partners need typed fault generation?
9. Are there tests for pre-mapping errors, interceptor errors, and post-commit errors?
10. Can older clients handle new error codes and optional fields?
11. Does the security interceptor verify the right XML node and identity before business logic runs?
12. Does error documentation match actual responses from Spring-WS?

### Self-Check Questions

1. At which validation layers do `quantity=0` and `SKU_NOT_AVAILABLE` differ? Do they share the same retry policy?
2. Why can `PayloadValidatingInterceptor` stop a request before the `@Endpoint` method executes?
3. Why should `setAddValidationErrorDetail(false)` receive careful attention on externally published SOAP APIs?
4. Does an interceptor's fault response automatically pass through `SoapFaultMappingExceptionResolver`?
5. How do SOAP 1.1 `Client` and SOAP 1.2 `Sender` faults differ in XML structure?
6. Can you add `OrderFault` to the XSD and omit `wsdl:fault` and exception resolvers? Why or why not?
7. Why is `OrderFault.code` more stable than having clients parse `faultstring`?
8. If a request already committed to the DB yet SOAP response marshalling fails, can the client conclude the transaction rolled back?
9. Which categories of data must never appear in public fault details?
10. When a client lacks permission to view an order, how do you avoid revealing whether that order exists?
11. Does a response validation failure mean the client's request was invalid or that the server emitted invalid data?
12. To test real fault XML, how does `MockWebServiceClient` differ from invoking a Java method directly?
13. If the WSDL changes `OrderFault`'s namespace, what errors might clients generated from the older version hit?
14. Why do raw parser diagnostics and allowlisted rules differ in security and stability?

## References

- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — endpoint validation, exception handling, SOAP Faults, and test support.
- [Spring-WS API — PayloadValidatingInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/interceptor/PayloadValidatingInterceptor.html) — request/response validation and error behavior.
- [Spring-WS API — AbstractFaultCreatingValidatingInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/interceptor/AbstractFaultCreatingValidatingInterceptor.html) — `setAddValidationErrorDetail` and custom fault string/detail.
- [Spring-WS API — SoapFaultMappingExceptionResolver](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/SoapFaultMappingExceptionResolver.html) — mapping exceptions to faults.
- [Spring-WS API — AbstractSoapFaultDefinitionExceptionResolver](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/AbstractSoapFaultDefinitionExceptionResolver.html) — `customizeFault` for details.
- [Spring-WS API — ResponseMatchers](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/ResponseMatchers.html) — `clientOrSenderFault` and test matchers.

**Remember:** **Validation decides whether a request may be processed; SOAP Faults transmit errors per protocol; the public error contract decides what information may be sent to partners.** Validate XSD at the boundary, separate business/authorization/security errors, disable raw validation details unless explicitly approved for disclosure, and use stable error codes alongside reviewed fault schemas. Test both success and fault paths, SOAP 1.1/1.2, and post-timeout retries so your Spring-WS service integrates safely and reliably.
