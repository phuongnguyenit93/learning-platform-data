# Building Structured `detail` Payloads Matching Business Schemas

## 1. Why Does a SOAP Fault Need a Structured `detail` Section?

In a **contract-first** **Spring Web Services (Spring-WS)** service, XSD/WSDL does more than describe successful requests and responses. Enterprise integrations also need agreement on **how service callers interpret and handle failures**. A SOAP Fault carrying only `"Something went wrong"` is hard to classify: clients cannot tell whether to fix inputs, show a message, stop processing, or retry later.

For example, a `GetOrder` service may reject a call because:

- The order ID is malformed.
- The order does not exist, or the caller is not permitted to know it exists.
- The order's state forbids `CancelOrder`.
- An infrastructure dependency is temporarily unavailable.

All of these may surface as SOAP Faults, yet their **business meanings** differ. To enable controlled client handling, place an **XML element with an explicit QName**, defined by **XSD**, inside the SOAP Fault's `detail` section. Example:

```xml
<err:OrderFaultDetail xmlns:err="https://example.com/orders/fault/v1">
    <err:code>ORDER_INVALID</err:code>
    <err:message>Invalid request</err:message>
    <err:correlationId>req-20261127-a17</err:correlationId>
    <err:violation>
        <err:field>orderId</err:field>
        <err:issue>INVALID_FORMAT</err:issue>
    </err:violation>
</err:OrderFaultDetail>
```

When embedded in a valid SOAP Fault, this element is **contracted data**, not arbitrary XML. Callers can inspect `code`, display a safe message, cross-reference `correlationId`, and handle the list of field violations per agreed rules.

**Main focus of this lesson:** how to **design an XSD for Fault detail, publish it in WSDL, generate it from exceptions via Spring-WS, unmarshal it on SOAP clients, and test compatibility/security**. This is part of the **SOAP Fault** chapter in the `SPRING_WEB_SERVICES` module, building on XSD/WSDL, JAXB, endpoints, interceptors, XML security, WS-Security, and certificates.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **SOAP Fault code/reason** from a **business detail** carrying a schema-defined QName.
2. Design an `OrderFaultDetail` XSD element containing stable error codes, safe messages, trace IDs, and bounded field violations.
3. Understand the difference between SOAP 1.1's `<detail>` and SOAP 1.2's `<env:Detail>`.
4. Declare fault messages in WSDL 1.1 and recognize the limits of suffix-based automatic WSDL generation.
5. Use `SoapFaultMappingExceptionResolver`/`customizeFault` and JAXB `Jaxb2Marshaller` to write XML detail with the exact QName.
6. Distinguish public business exceptions, validation failures, infrastructure failures, and WS-Security errors.
7. Parse typed details in SOAP clients, run schema/contract tests, avoid leaking PII or stack traces, and maintain compatibility with older clients.

## 2. SOAP Fault Structure: What Belongs to Protocol vs. Business?

A **SOAP Fault** is the protocol mechanism for reporting errors when processing a SOAP message. It resides in the `SOAP Body` instead of a success response payload. Its components play distinct roles.

| Component | Meaning | Defined by |
| --- | --- | --- |
| **Fault code** | Protocol-level error group, e.g., SOAP 1.1 `Client`/`Server` or SOAP 1.2 `Sender`/`Receiver`. | SOAP specification and fault-mapping policy. |
| **Fault string / Reason** | Human-readable description, optionally localized. | SOAP version, server policy. |
| **Actor / Role / Node** | Information about the SOAP node involved when applicable. | Corresponding SOAP mechanism. |
| **Detail** | Structured supplementary data explaining errors while processing message content, usually a business element. | **XSD/WSDL and enterprise contract**. |

Never overload protocol Fault codes to carry every business code. For example, `soap:Client` broadly says the sender's message had an issue without identifying which field failed; `err:code=ORDER_INVALID` is the **application** code.

### 2.1. SOAP 1.1: The `detail` Element

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="https://example.com/orders/fault/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order request rejected</faultstring>
            <detail>
                <err:OrderFaultDetail>
                    <err:code>ORDER_INVALID</err:code>
                    <err:message>Invalid request</err:message>
                    <err:correlationId>req-20261127-a17</err:correlationId>
                    <err:violation>
                        <err:field>orderId</err:field>
                        <err:issue>INVALID_FORMAT</err:issue>
                    </err:violation>
                </err:OrderFaultDetail>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

In **SOAP 1.1**, `faultcode`, `faultstring`, and `detail` inside the standard Fault structure appear **without a namespace prefix** as shown; the business element `err:OrderFaultDetail` carries its **own namespace**. Never confuse the SOAP Envelope namespace with the business detail namespace.

Fault code `soap:Client` is used here because the request had bad data. An unexpected infrastructure error normally maps to `soap:Server` with a safe public message, **never putting stack traces in `detail`**.

### 2.2. SOAP 1.2: `Code`, `Reason`, `Detail`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:err="https://example.com/orders/fault/v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Invalid request</env:Text>
            </env:Reason>
            <env:Detail>
                <err:OrderFaultDetail>
                    <err:code>ORDER_INVALID</err:code>
                    <err:message>Invalid request</err:message>
                    <err:correlationId>req-20261127-a17</err:correlationId>
                </err:OrderFaultDetail>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

**SOAP 1.2** uses `env:Code/Value`, `env:Reason/Text`, and `env:Detail` in the **SOAP 1.2 namespace**. The code for sender errors is `Sender`, not `Client`. Receiver-side infrastructure faults typically use `Receiver`; SOAP 1.2 also supports `Subcode` when policies need hierarchical protocol codes.

| Property | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Sender error | `Client` | `Sender` |
| Receiver error | `Server` | `Receiver` |
| Human description | `faultstring` | `Reason/Text`, requires `xml:lang`. |
| Error details | `detail` | `env:Detail` |
| Hierarchical codes | No equivalent `Subcode` structure | `Code/Subcode` when appropriate. |
| Business XML in detail | Global element `err:OrderFaultDetail` | Can reuse **the same XSD/QName** for the business element. |

**Design point:** the exact same XSD for `err:OrderFaultDetail` can be shared across SOAP 1.1 and 1.2 if the contract permits, yet **never reuse the outer SOAP Fault wrapper structure verbatim** across versions. SOAP clients must understand the proper Envelope/HTTP binding.

### 2.3. Why Not Put Error Fields Directly Into the SOAP Body?

For instance, avoid replacing an error response with a `GetOrderResponse` missing success fields and carrying ad hoc `errorCode` tags:

```xml
<!-- Anti-pattern when WSDL defines GetOrderResponse as the success payload. -->
<ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
    <ord:errorCode>ORDER_INVALID</ord:errorCode>
</ord:GetOrderResponse>
```

That breaks the response XSD, tricks clients into treating failures as successes, and bypasses standard SOAP Fault resolvers. If a team chooses a **business result with an error status instead of a SOAP Fault**, that must be an explicit **contract design choice**. In this lesson, we model failures as **SOAP Faults with typed details** so clients handle them uniformly.

## 3. Designing a Business Schema for Fault Detail

The detail payload should be an XSD **global element** with a **fixed public QName**. Never turn `ex.getMessage()`, Java exception class names, or an unstructured `HashMap` into your XML contract.

### 3.1. Which Fields Are Worth Including?

| Field | Type / meaning | Notes |
| --- | --- | --- |
| `code` | Stable error code, preferably an enum or governed catalog. | Clients **branch on `code`**, never parsing English/Vietnamese prose. |
| `message` | Short message **vetted for public disclosure**. | Contains no internal exceptions, SQL, account secrets, or PII. |
| `correlationId` | Trace ID for cross-referencing logs/incidents. | Not a credential; bound length and sanitize origin. |
| `violation` | List of field violations via `field` and `issue`. | Set finite `maxOccurs`; avoid returning `rejectedValue` containing PII. |
| `retryable` | Error-level retryability hint, if contract needs it. | Does not replace retry policy/idempotency; may be omitted. |

**Never publish by default:** stack traces, Java class names, packages, SQL, file paths, internal hosts, tokens, secret keys, account numbers, passwords, full XML requests, unnecessary user IDs, or raw rejected field values.

### 3.2. Complete XSD for an `OrderFaultDetail` Element

Sample file `src/main/resources/xsd/order-fault-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:err="https://example.com/orders/fault/v1"
           targetNamespace="https://example.com/orders/fault/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="ErrorCodeType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="ORDER_INVALID"/>
            <xs:enumeration value="ORDER_NOT_FOUND"/>
            <xs:enumeration value="ORDER_CONFLICT"/>
            <xs:enumeration value="SERVICE_UNAVAILABLE"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="IssueCodeType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="REQUIRED"/>
            <xs:enumeration value="INVALID_FORMAT"/>
            <xs:enumeration value="OUT_OF_RANGE"/>
            <xs:enumeration value="INVALID_STATE"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="PublicMessageType">
        <xs:restriction base="xs:string">
            <xs:maxLength value="160"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="CorrelationIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="[A-Za-z0-9_-]{1,64}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="PublicFieldPathType">
        <xs:restriction base="xs:string">
            <xs:maxLength value="100"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="FieldViolationType">
        <xs:sequence>
            <xs:element name="field" type="err:PublicFieldPathType"/>
            <xs:element name="issue" type="err:IssueCodeType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="OrderFaultDetail">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="err:ErrorCodeType"/>
                <xs:element name="message" type="err:PublicMessageType"/>
                <xs:element name="correlationId"
                            type="err:CorrelationIdType"
                            minOccurs="0"/>
                <xs:element name="violation"
                            type="err:FieldViolationType"
                            minOccurs="0"
                            maxOccurs="20"/>
                <xs:element name="retryable"
                            type="xs:boolean"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

These design choices are deliberate:

1. **Dedicated namespace `.../fault/v1`** separates fault details from business requests/responses and establishes a clear versioning boundary.
2. `OrderFaultDetail` is a **global element** giving it a QName usable in WSDL fault messages and as a JAXB root.
3. Error codes form a **closed catalog**; every value carries stable meaning. Before adding codes, check older consumers because their JAXB enums may reject unknown values.
4. `message` has a max length, yet XSD **does not know** what is PII: the application must only emit pre-approved messages.
5. `violation` is optional and capped at **20** to guard against oversized error payloads. If more than 20 violations occur, the server selects a representative subset; never emit a 21st item.
6. `field` is a **contract-defined public path** like `orderId` or `items[2].quantity`, never a database column `orders.customer_id` or a Java private field. XSD bounds only length; the application should enforce an allowlist of public field names.
7. `retryable` is optional and never means "retry immediately"; backoff and retry counts must follow operational/client policies and operation idempotency.

### 3.3. Application Error Codes and SOAP Codes Are Not Identical

| Scenario | Typical protocol SOAP Fault | `err:code` | What the client should do |
| --- | --- | --- | --- |
| Malformed `orderId` | SOAP 1.1 `Client` / SOAP 1.2 `Sender` | `ORDER_INVALID` | Fix input data before resending. |
| Order does not exist (or existence hidden) | `Client` / `Sender` per contract | `ORDER_NOT_FOUND` | Do not repeatedly retry the same ID; show safe error. |
| Order in non-cancellable state | `Client` / `Sender` | `ORDER_CONFLICT` | Check business state; do not auto-repeat action. |
| Infra dependency temporarily unresponsive | `Server` / `Receiver` | `SERVICE_UNAVAILABLE` if disclosure policy allows | Backoff/circuit breaker per contract; check idempotency. |
| Code bug or unknown exception | `Server` / `Receiver` | May have **no business detail** | Report safe error; trace `correlationId` in server telemetry. |

**Do not establish a mechanical rule** saying "every data-check exception is SOAP Client, every other exception is SOAP Server". Separate bad inputs, domain state, permissions, dependency outages, and bugs, then publish stable mappings for partners.

### 3.4. Do Not Mix Field Violations with Raw Validation Messages

An XSD validator error may contain parser-dependent strings such as `cvc-pattern-valid` or internal XPath expressions. Never echo raw `SAXParseException.getMessage()` in public Faults because:

- Wording varies across JAXP providers/versions.
- It may quote rejected input values.
- It is not a stable programmatic error code for clients.
- It sometimes leaks file paths/`schemaLocation` or config details.

Instead, **map through a public error catalog**. For an `orderId` error, publish `field=orderId`, `issue=INVALID_FORMAT`, and `code=ORDER_INVALID`. Only do this when the system can **reliably** pinpoint the field and issue; otherwise return a generic fault without `violation`.

## 4. Publishing Typed Details in WSDL 1.1

Merely adding `OrderFaultDetail` to XSD does not tell partners **which operation can emit this fault**. For a **WSDL 1.1** service, declare the fault in **message**, **portType operation**, and **SOAP binding** per the contract.

### 4.1. Distinguishing XSD Elements, WSDL Messages, and Runtime SOAP Faults

```mermaid
flowchart TD
    A["XSD: global element err:OrderFaultDetail"] --> B["WSDL message: OrderFaultMessage"]
    B --> C["wsdl:portType operation / wsdl:fault"]
    C --> D["wsdl:binding operation / soap:fault use=literal"]
    D --> E["Client generates fault type or handles error per WSDL"]
    A --> F["Spring-WS resolver creates Detail element"]
    F --> G["SOAP Envelope / Body / Fault / detail"]
    E <-->|"XML Contract"| G
```

| Component | Responsibility | What it does NOT do automatically |
| --- | --- | --- |
| **XSD global element** | Defines the QName and structure of `OrderFaultDetail`. | Does not pick Fault codes or create Java exceptions. |
| **WSDL fault message** | Documents the error payload bound to an operation. | Does not make the server auto-emit valid detail when throwing. |
| **Spring-WS exception resolver** | Chooses the SOAP-level Fault and builds detail content at runtime. | Does not replace WSDL/XSD or contract validation. |
| **JAXB marshaller** | Converts Java detail objects into XML inside `detail`. | Does not decide whether the error is safe to disclose. |
| **SOAP client** | Receives the Fault and parses typed detail per contract. | Should not guess error meaning by parsing `faultstring`. |

### 4.2. Illustrative WSDL Excerpt

Suppose a WSDL 1.1 uses `targetNamespace="https://example.com/orders/service/v1"`, prefix `tns` for the service namespace, and `err` for the fault namespace, with `GetOrderRequestMessage`/`GetOrderResponseMessage` already defined. The fault section can be declared as:

```xml
<!-- Excerpt inside wsdl:definitions; namespaces,
     request/response messages, and wsdl:service are declared externally. -->
<wsdl:message name="OrderFaultMessage">
    <wsdl:part name="fault"
               element="err:OrderFaultDetail"/>
</wsdl:message>

<wsdl:portType name="OrdersPort">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderRequestMessage"/>
        <wsdl:output message="tns:GetOrderResponseMessage"/>
        <wsdl:fault name="OrderFault"
                    message="tns:OrderFaultMessage"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoapBinding" type="tns:OrdersPort">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation
            soapAction="https://example.com/orders/GetOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
        <wsdl:fault name="OrderFault">
            <soap:fault name="OrderFault" use="literal"/>
        </wsdl:fault>
    </wsdl:operation>
</wsdl:binding>
```

**Example note:** this is an excerpt, **not a standalone WSDL**. A complete WSDL also needs namespace declarations for `wsdl`, `soap`, `tns`, and `err`; a `wsdl:types` section referencing/importing XSDs; request/response messages; and `wsdl:service`/port/address. When the fault XSD lives in a different namespace than the business XSD, `wsdl:types` must import that schema properly into the contract model.

**Reading the three fault locations in WSDL:**

1. `wsdl:message` references the **global element** `err:OrderFaultDetail`, never an arbitrary Java type.
2. `wsdl:portType/wsdl:operation/wsdl:fault` binds the fault to a specific operation.
3. `wsdl:binding/wsdl:operation/wsdl:fault/soap:fault` specifies how the SOAP binding transmits the fault as literal XML.

The WSDL name `OrderFault` and the QName `err:OrderFaultDetail` **are not the same name**: the first names the WSDL fault, while the second identifies the XML element inside SOAP Detail.

### 4.3. `DefaultWsdl11Definition` Can Detect `Fault` Suffixes

Spring-WS provides `DefaultWsdl11Definition` to generate WSDLs from XSDs via suffix conventions. Properties such as `requestSuffix`, `responseSuffix`, and **`faultSuffix`** govern detection of the corresponding messages/operations.

Example:

```java
DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
wsdl.setPortTypeName("OrdersPort");
wsdl.setTargetNamespace("https://example.com/orders/v1");
wsdl.setLocationUri("/ws");
wsdl.setSchema(ordersSchema);
wsdl.setFaultSuffix("Fault");
```

This is an **illustrative configuration** (assuming an `ordersSchema` bean and required imports exist). If a fault element is named `GetOrderFault` or follows a consistent convention understood by the provider, WSDL generation may detect it. **`OrderFaultDetail` does not end with `Fault`**, so never assume the configuration above will generate the exact `wsdl:fault` you need.

For multi-schema/multi-namespace contracts or partner-approved contracts, always:

- Inspect the WSDL **actually served** at the public URL.
- Verify `wsdl:fault` names, `wsdl:part element`, SOAP bindings, and all imports.
- Use a **managed static WSDL** or a custom provider/configuration whenever suffix inference fails to express your fault contract accurately.
- Maintain **contract tests on the WSDL**, not solely on instantiated Java classes.

`DefaultWsdl11Definition` does not generate typed details at runtime. Even with a valid WSDL fault declaration, the server still needs an **exception resolver** producing SOAP Faults with actual `OrderFaultDetail` payloads.

## 5. Boundary Between Internal Exceptions and Public Error Codes

Before writing a resolver, **decide which errors are permitted to surface as business details**.

### 5.1. Do Not Serialize Exceptions Directly

Examples to avoid:

```java
// Anti-pattern: message may contain SQL, IDs, tokens, or internal paths.
String publicMessage = exception.getMessage();

// Anti-pattern: stack traces and Java class names are implementation details.
String publicDetail = exception.toString();
```

These are unstable over time, leak internal data, and couple clients to Java stack traces. Instead, the application layer should throw a **classified** error with an internal code mapped cleanly to the contracted code.

### 5.2. Building Explicit Business Error Types

Java 17+ example:

```java
import java.util.List;
import java.util.Objects;

public enum PublicOrderError {
    ORDER_INVALID,
    ORDER_NOT_FOUND,
    ORDER_CONFLICT
}

public enum PublicIssue {
    REQUIRED,
    INVALID_FORMAT,
    OUT_OF_RANGE,
    INVALID_STATE
}

public record PublicFieldViolation(
        String publicField,
        PublicIssue issue) {
    public PublicFieldViolation {
        Objects.requireNonNull(publicField);
        Objects.requireNonNull(issue);
    }
}

public final class PublicOrderFaultException
        extends RuntimeException {

    private final PublicOrderError publicError;
    private final List<PublicFieldViolation> violations;

    public PublicOrderFaultException(
            PublicOrderError publicError,
            List<PublicFieldViolation> violations) {
        super("Order request rejected");
        this.publicError = Objects.requireNonNull(publicError);
        this.violations = List.copyOf(violations);
    }

    public PublicOrderError publicError() {
        return publicError;
    }

    public List<PublicFieldViolation> violations() {
        return violations;
    }
}
```

These are **separate Java type declarations** (in practice placed in separate `.java` files within the package), not a single `.java` file holding multiple public top-level types. They demonstrate passing error codes and violations across the application/service boundary; they **are not JAXB contract classes**.

**Safety notes:**

- Allow only vetted `PublicOrderError` values; never accept arbitrary `code` values from input.
- `publicField` must come from an **allowlist of public XML field names** like `orderId`, never directly from user strings or persistence column names.
- Bound violation count and field lengths during mapping; never assume every exception holds safe data.
- Never use `getMessage()` from an unclassified exception as `err:message`.
- Internal failures such as JDBC errors, TLS failures, dependency timeouts, or `NullPointerException` must never be wrapped into `PublicOrderFaultException` with details exposing internal causes.

### 5.3. Categorizing Errors Before Emitting XML

```mermaid
flowchart TD
    A["Exception during SOAP processing"] --> B{"Classified as public business fault?"}
    B -->|Yes| C["Select SOAP Client/Sender per policy"]
    C --> D["Map public code/violation, safe message"]
    D --> E["Marshal err:OrderFaultDetail into Fault detail"]
    B -->|No| F{"Protocol or WS-Security error?"}
    F -->|Yes| G["Dedicated resolver / interceptor handles"]
    F -->|No| H["SOAP Server/Receiver with generic message"]
    E --> I["Send SOAP Fault and record internal trace"]
    G --> I
    H --> I
```

If the business requires distinguishing certain transient errors (`SERVICE_UNAVAILABLE`), add a **controlled public exception type/mapping** and test retry policies accordingly. Never assume every server-side exception needs a typed detail; sometimes **having no detail** is safer to avoid leaking implementation internals.

## 6. Spring-WS: Using a Resolver to Write Fault Detail with JAXB

Spring-WS offers dedicated components to turn exceptions into SOAP Faults:

| Component | Strengths | Limitations |
| --- | --- | --- |
| `SimpleSoapExceptionResolver` | Creates basic Faults; offers `customizeFault(MessageContext, Object, Exception, SoapFault)`. | Does not know business error codes; defaults to exception message. |
| `SoapFaultMappingExceptionResolver` | Maps exception classes to Fault code/string/reason; `customizeFault(Object, Exception, SoapFault)` can add detail. | Must build detail payload yourself and restrict undisclosed errors. |
| `SoapFaultAnnotationExceptionResolver` | Uses `@SoapFault` annotations on exceptions to select fault definitions. | Annotation does not auto-create business XML detail; combine with custom resolver/infra. |
| `PayloadValidatingInterceptor` | Validates request/response XML against XSD in the interceptor chain. | Validation errors may be handled **outside** business exception resolvers. |
| WS-Security interceptor / SOAP protocol layer | Handles signatures, tokens, `mustUnderstand`, and SOAP versions per responsibility. | Never force these errors through business detail paths indiscriminately. |

For **typed details driven by business exceptions**, `SoapFaultMappingExceptionResolver` is straightforward: it configures top-level Fault codes, and its `customizeFault` callback builds XML details from JAXB objects.

### 6.1. Configuring JAXB for the Fault Schema

Suppose XJC generates classes from `order-fault-v1.xsd` into `com.example.orders.fault.v1`, producing classes/enums such as:

```text
com/example/orders/fault/v1/
  OrderFaultDetail.java
  ErrorCodeType.java
  IssueCodeType.java
  FieldViolationType.java
  ObjectFactory.java
  package-info.java
```

Exact names depend on the XJC version and binding customizations; for a global element with an anonymous complex type like section 3's schema, `OrderFaultDetail` normally carries `@XmlRootElement`. If XJC generates a root as `JAXBElement<OrderFaultType>`, use the corresponding `ObjectFactory` when marshalling.

A Spring `Jaxb2Marshaller` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class FaultBindingConfiguration {
    @Bean
    public Jaxb2Marshaller orderFaultMarshaller() {
        Jaxb2Marshaller binding = new Jaxb2Marshaller();
        binding.setContextPath("com.example.orders.fault.v1");
        return binding;
    }
}
```

`setContextPath` requires the JAXB/XJC package to contain metadata such as `ObjectFactory` or `jaxb.index`. For hand-written JAXB classes, `setClassesToBeBound(...)` may also fit. **JAXB API and runtime must share the same generation**: Spring Framework 6 / Jakarta-based Spring-WS versions use `jakarta.xml.bind.*`, whereas older JAXB 2.x code uses `javax.xml.bind.*`. Never edit generated sources via manual package string replacements.

### 6.2. Using `SoapFaultDetail.getResult()` to Marshal the Root Element

Spring-WS provides `SoapFault.addFaultDetail()`, and `SoapFaultDetail.getResult()` returns a `javax.xml.transform.Result` usable to **marshal the business error element directly inside Detail**.

Understand the structure clearly:

```text
SOAP Fault (protocol)
    └── detail / Detail (container)
          └── err:OrderFaultDetail (JAXB root from XSD)
                ├── err:code
                ├── err:message
                ├── err:correlationId
                └── err:violation ...
```

Never call `detail.addFaultDetailElement(QName("OrderFaultDetail"))` **and then** marshal an `OrderFaultDetail` root of the same name into that element's `getResult()`: that risks creating **two nested roots**. Pick **one** of these approaches:

1. **Typed JAXB root:** call `fault.addFaultDetail().getResult()` and marshal the entire `OrderFaultDetail` element into the container.
2. **Manual element construction:** call `detail.addFaultDetailElement(QName)` and write only its **child contents** via the corresponding XML Result API, without marshalling a duplicate root.

### 6.3. Custom Resolver with JAXB

The snippet below illustrates a complete resolver at the **business SOAP fault** layer, assuming `PublicOrderFaultException` from section 5, XSD-generated JAXB classes, and a `CorrelationIdProvider` bean returning a safely generated/sanitized ID:

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapFaultDetail;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

import com.example.orders.fault.v1.ErrorCodeType;
import com.example.orders.fault.v1.FieldViolationType;
import com.example.orders.fault.v1.IssueCodeType;
import com.example.orders.fault.v1.OrderFaultDetail;

public final class OrderDetailFaultResolver
        extends SoapFaultMappingExceptionResolver {

    private final Jaxb2Marshaller marshaller;
    private final CorrelationIdProvider ids;

    public OrderDetailFaultResolver(
            Jaxb2Marshaller marshaller,
            CorrelationIdProvider ids) {
        this.marshaller = marshaller;
        this.ids = ids;
    }

    @Override
    protected void customizeFault(
            Object endpoint, Exception exception, SoapFault fault) {

        if (!(exception instanceof PublicOrderFaultException error)) {
            return; // Generic Fault; never disclose internal exceptions.
        }

        OrderFaultDetail payload = new OrderFaultDetail();
        payload.setCode(toWireCode(error.publicError()));
        payload.setMessage(safePublicMessage(error.publicError()));
        payload.setCorrelationId(ids.currentId());

        for (PublicFieldViolation violation : error.violations()) {
            if (payload.getViolation().size() >= 20) {
                break;
            }
            FieldViolationType item = new FieldViolationType();
            item.setField(allowlistedField(violation.publicField()));
            item.setIssue(toWireIssue(violation.issue()));
            payload.getViolation().add(item);
        }

        SoapFaultDetail detail = fault.addFaultDetail();
        marshaller.marshal(payload, detail.getResult());
    }

    private static ErrorCodeType toWireCode(PublicOrderError error) {
        return switch (error) {
            case ORDER_INVALID -> ErrorCodeType.ORDER_INVALID;
            case ORDER_NOT_FOUND -> ErrorCodeType.ORDER_NOT_FOUND;
            case ORDER_CONFLICT -> ErrorCodeType.ORDER_CONFLICT;
        };
    }

    private static IssueCodeType toWireIssue(PublicIssue issue) {
        return switch (issue) {
            case REQUIRED -> IssueCodeType.REQUIRED;
            case INVALID_FORMAT -> IssueCodeType.INVALID_FORMAT;
            case OUT_OF_RANGE -> IssueCodeType.OUT_OF_RANGE;
            case INVALID_STATE -> IssueCodeType.INVALID_STATE;
        };
    }

    private static String safePublicMessage(PublicOrderError code) {
        return switch (code) {
            case ORDER_INVALID -> "Invalid request";
            case ORDER_NOT_FOUND -> "Order not found";
            case ORDER_CONFLICT -> "Operation not permitted in current state";
        };
    }

    private static String allowlistedField(String candidate) {
        return switch (candidate) {
            case "orderId", "quantity", "requestedAt" -> candidate;
            default -> throw new IllegalArgumentException(
                "Error field name is not approved for disclosure");
        };
    }
}
```

`CorrelationIdProvider` is an **application-defined abstraction**, not a built-in Spring-WS interface; for example:

```java
public interface CorrelationIdProvider {
    String currentId();
}
```

Implementations must return an ID generated by the server or validated/sanitized to match the XSD pattern `[A-Za-z0-9_-]{1,64}`; never take unbounded raw values from SOAP Headers or HTTP headers.

**Critical points in this code:**

- `customizeFault` receives a **Fault already created by the resolver**, so it does not create a SOAP Envelope itself.
- Only `PublicOrderFaultException` produces **business detail**; unrecognized exceptions carry no business detail.
- `payload.getViolation().add(...)` matches the **JAXB live list** pattern typically generated by XJC for `maxOccurs>1`.
- `marshaller.marshal(payload, detail.getResult())` produces the exact `err:OrderFaultDetail` root per JAXB metadata. Never construct XML via string concatenation.
- Helpers map **internal codes → contract enums** and **fixed public messages**; never use `exception.getMessage()`.
- If detail marshalling fails, the exception resolver itself can fail while handling another exception. Test schema/binding and fallback paths thoroughly; never treat `customizeFault` as guaranteed exception-free.

**Code note:** Java classes in sections 5–6 are **multi-file illustrative examples** of an app using compatible Java 17+/Spring-WS/Jakarta JAXB; full imports, bean scanning, service code, package declarations, and HTTP setup are omitted. Never edit XJC-generated Java classes to add fields outside the XSD.

### 6.4. Registering the Resolver and Safe Fault Codes

To make `OrderDetailFaultResolver` active for the dispatcher, register it as a Spring bean and map the public exception:

```java
import java.util.Properties;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;

@Configuration
public class OrderFaultResolverConfiguration {

    @Bean
    public OrderDetailFaultResolver orderDetailFaultResolver(
            @Qualifier("orderFaultMarshaller")
            Jaxb2Marshaller faultMarshaller,
            CorrelationIdProvider correlationIds) {

        OrderDetailFaultResolver resolver =
            new OrderDetailFaultResolver(
                faultMarshaller, correlationIds);

        Properties mappings = new Properties();
        mappings.setProperty(
            PublicOrderFaultException.class.getName(),
            "CLIENT,Order request rejected"
        );
        resolver.setExceptionMappings(mappings);

        SoapFaultDefinition fallback = new SoapFaultDefinition();
        fallback.setFaultCode(SoapFaultDefinition.SERVER);
        fallback.setFaultStringOrReason(
            "Service temporarily unavailable");
        resolver.setDefaultFault(fallback);

        resolver.setOrder(0);
        return resolver;
    }
}
```

This shows **SOAP 1.1 Fault codes `Client`/`Server`** via Spring-WS's mapping editor. For SOAP 1.2, verify your infrastructure emits proper `Sender`/`Receiver` codes and version-accurate Reason/Detail before production. `resolver.setOrder(0)` sets position among exception resolvers; if other resolvers exist, test actual execution order and which exceptions each handles.

**Behavior explained:**

- `PublicOrderFaultException` maps to a client/sender Fault carrying `OrderFaultDetail`.
- Other exceptions fall into the **default fault** with a generic message and **no business detail**.
- `FaultDefinition` controls code and reason; XML elements inside `detail` are built in `customizeFault`, not from `faultstring`.
- `CorrelationIdProvider` must be properly configured—pulling IDs from a trusted, sanitized request context. Never put a mutable `currentId` field on a singleton resolver to store per-request state.
- When an application uses multiple JAXB contexts across namespaces, qualifiers prevent injecting the **success payload** marshaller into **fault detail** handling.

**Do not treat this setup as "catching every exception and exposing all details".** Errors in parsing, validation, SOAP Headers/WS-Security, or pre-endpoint mapping may be handled elsewhere without reaching this resolver. Test all failure paths to confirm real behavior.

### 6.5. How Does a Business Endpoint Raise Errors?

Abbreviated example:

```java
import java.util.List;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "https://example.com/orders/v1";
    private final OrderQueryService queryService;
    private final OrderContractMapper mapper;

    public OrderEndpoint(OrderQueryService queryService,
                         OrderContractMapper mapper) {
        this.queryService = queryService;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        String id = request.getOrderId();
        if (id == null || !id.matches("ORD-[0-9]{6}")) {
            throw new PublicOrderFaultException(
                PublicOrderError.ORDER_INVALID,
                List.of(new PublicFieldViolation(
                    "orderId", PublicIssue.INVALID_FORMAT)));
        }

        OrderSummary order = queryService.findVisibleOrder(id);
        if (order == null) {
            throw new PublicOrderFaultException(
                PublicOrderError.ORDER_NOT_FOUND,
                List.of());
        }
        return mapper.toGetOrderResponse(order);
    }
}
```

This uses **supplementary validation to illustrate exception mapping**, not as a reason to skip XSD validation. `OrderQueryService.findVisibleOrder` is assumed to filter orders by the **authenticated and authorized** identity; a syntactically valid ID does not prove user permission. `GetOrderRequest`/`GetOrderResponse` belong to the **success** JAXB/XJC model, distinct from `OrderFaultDetail` in the fault namespace.

In real projects, keep validation/domain policies out of the endpoint so application services emit classified errors. When a resource must be hidden, return `ORDER_NOT_FOUND` for both "does not exist" and "unauthorized" per your security policy; never reveal secret existence via differing messages.

### 6.6. XSD Validation and WS-Security Errors Do Not Necessarily Reach the Business Resolver

A request missing `orderId` may be rejected by `PayloadValidatingInterceptor` **before calling the endpoint**. In that case `PublicOrderFaultException` was never thrown, so `customizeFault` never runs for that XSD failure.

If validation errors also need a unified typed detail, **explicitly design a validation-error conversion path** (e.g., extending the interceptor/exception resolver per your Spring-WS version), mapping a **redacted, sanitized** subset into `ORDER_INVALID` and testing thoroughly. Never assume `PayloadValidatingInterceptor` automatically calls `OrderDetailFaultResolver`.

Likewise, XML signature, timestamp, token, or `mustUnderstand` errors are handled by security/protocol rules. Never replace security failures with `ORDER_INVALID` just to keep one `detail` shape everywhere.

### 6.7. Writing XML Manually Without JAXB

Spring-WS also provides `SoapFaultDetail.addFaultDetailElement(QName)`. When an app does not use JAXB for the Fault schema, you can:

1. Create a detail entry `{https://example.com/orders/fault/v1}OrderFaultDetail` via `addFaultDetailElement(...)`.
2. Write child elements `code`, `message`, `correlationId`, and `violation` via DOM, StAX, or a transformer into `SoapFaultDetailElement.getResult()`.
3. Ensure XSD ordering, QNames, cardinality, and escaping; validate the emitted XML against the XSD.

Creating only the container and plain text is **insufficient** to express `OrderFaultDetail`:

```java
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapFaultDetail;
import org.springframework.ws.soap.SoapFaultDetailElement;

SoapFaultDetail detail = fault.addFaultDetail();
SoapFaultDetailElement entry = detail.addFaultDetailElement(
    new QName(
        "https://example.com/orders/fault/v1",
        "OrderFaultDetail"
    )
);

// entry.getResult() receives child XML written by a serializer.
// DO NOT marshal another OrderFaultDetail root with the same name inside here.
```

For multi-field contracts like this example, a **JAXB marshaller** is far less error-prone. If using DOM/StAX, check full namespaces and use XML writers rather than concatenating `"<err:code>" + userInput + "</err:code>"`. Client-derived data must be escaped and minimized even inside Fault details.

## 7. How Does a SOAP Client Read Typed Details?

Detail payloads only pay off when consumers can **classify errors programmatically**. With `WebServiceTemplate`, standard fault resolvers throw `SoapFaultClientException` upon receiving a SOAP Fault, allowing client code to inspect `SoapFault` and its detail entries.

### 7.1. Do Not Branch Business Logic on `faultstring`

Anti-pattern:

```java
// Fragile whenever the server rewords or localizes messages.
if (ex.getFaultStringOrReason().contains("order not found")) {
    // ...
}
```

Fault string/Reason is for humans and may be localized. Clients should branch on **QName `OrderFaultDetail` + `code`** and contracted `issue` codes.

### 7.2. Reading Detail Entries and Unmarshalling with JAXB

Example logic handling `SoapFaultClientException`:

```java
import java.util.Iterator;
import javax.xml.namespace.QName;

import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapFaultDetail;
import org.springframework.ws.soap.SoapFaultDetailElement;
import org.springframework.ws.soap.client.SoapFaultClientException;

import com.example.orders.fault.v1.OrderFaultDetail;

public final class OrderClientFaultReader {
    private static final QName DETAIL_QNAME = new QName(
        "https://example.com/orders/fault/v1",
        "OrderFaultDetail"
    );

    private final Jaxb2Marshaller faultUnmarshaller;

    public OrderClientFaultReader(Jaxb2Marshaller faultUnmarshaller) {
        this.faultUnmarshaller = faultUnmarshaller;
    }

    public OrderFaultDetail readOrNull(
            SoapFaultClientException exception) {

        SoapFault fault = exception.getSoapFault();
        SoapFaultDetail detail = fault.getFaultDetail();
        if (detail == null) {
            return null;
        }

        Iterator<SoapFaultDetailElement> entries =
            detail.getDetailEntries();
        while (entries.hasNext()) {
            SoapFaultDetailElement entry = entries.next();
            if (!DETAIL_QNAME.equals(entry.getName())) {
                continue;
            }

            Object decoded =
                faultUnmarshaller.unmarshal(entry.getSource());

            if (decoded instanceof OrderFaultDetail result) {
                return result;
            }
            if (decoded instanceof jakarta.xml.bind.JAXBElement<?> wrapper
                    && wrapper.getValue() instanceof OrderFaultDetail result) {
                return result;
            }
            throw new IllegalStateException(
                "Order fault detail has an unexpected binding");
        }
        return null;
    }
}
```

`SoapFaultDetailElement.getSource()` provides XML for **the detail entry**, not the entire SOAP Envelope. This snippet assumes `Jaxb2Marshaller` is configured with the **fault contract package** and initialized. For legacy JAXB 2.x systems, `JAXBElement` lives in `javax.xml.bind`; never mix JAXB 2.x generated classes with Jakarta XML Binding runtimes.

In production, consumers must:

- Accept only **contracted QNames**.
- **XSD-validate** detail entries, especially from external servers; successful unmarshalling does not prove facets like `maxOccurs` or `maxLength` were enforced.
- Bound bytes, detail entry count, violation count, and text lengths before logging or displaying.
- Check `code` and `issue` values; on unknown codes or newer namespaces, apply a **controlled fallback** rather than treating the call as successful.
- Never display raw details containing unauthorized info to end users.
- Separate server SOAP Faults from **transport failures** (timeouts, DNS, TLS) and parse/contract violations.

### 7.3. Error Classification in a SOAP Gateway

```text
WebServiceTemplate receives SOAP response
        │
        ├── Success payload
        │      └── JAXB/Source → application result
        │
        └── SOAP Fault (SoapFaultClientException)
               ├── Valid Detail QName + schema
               │      ├── ORDER_INVALID → fix input
               │      ├── ORDER_NOT_FOUND → report not found
               │      ├── ORDER_CONFLICT → handle business state
               │      └── SERVICE_UNAVAILABLE → bounded retry policy
               ├── Unrecognized or XSD-invalid Detail → upstream contract error
               └── No detail → generic SOAP fault handling
```

**`retryable=true` is not an unconditional retry command.** For `CancelOrder` or side-effecting operations, check idempotency keys, prior request state, timeout/HTTP ambiguity, backoff, and max attempts before retrying. A careless retry can repeat actions or cause double charges.

### 7.4. Why Can One Fault Carry Multiple Detail Entries?

A SOAP Fault detail may contain **multiple entries** across different namespaces per the specification/stack. Under this lesson's contract, stipulate **exactly one** `err:OrderFaultDetail` entry per business fault, with explicit policies for any extensions.

Clients must never assume "the first entry is always the business detail"; check every entry's QName and handle unexpected/duplicate entries:

- **Zero** matching entries → fallback.
- **One** valid `OrderFaultDetail` → decode.
- **Two** `OrderFaultDetail` entries → likely a contract violation; never pick the first arbitrarily if they conflict.
- Entry QName with another namespace/version → never force-cast to v1.

The `readOrNull(...)` snippet above shows lookup and decoding only. In production, enforce count and duplicate checks per your agreed policy.

## 8. Schema Validation for Fault Detail: JAXB Marshalling Success Is Not Enough

When `OrderFaultDetail` is built from JAXB classes, an app can accidentally produce an oversized `message`, a disallowed enum code, more than 20 `violation`s, or a `correlationId` violating the regex pattern. Successful JAXB serialization **does not automatically prove** every XSD facet is satisfied.

### 8.1. Validate the Business Element, Not the Entire Envelope

`order-fault-v1.xsd` defines a **global element `err:OrderFaultDetail`**. To validate Fault responses against this schema:

1. Verify the SOAP Envelope/Fault matches the **SOAP version**.
2. Extract `SoapFaultDetail` from `SoapFault`.
3. Locate the entry with QName `{https://example.com/orders/fault/v1}OrderFaultDetail`.
4. Use a **JAXP `Validator`** to validate **that entry's** XML against the fault XSD.
5. Check detail entry counts and duplicate/unknown-namespace policies.

**Do not** use an XSD defining only `OrderFaultDetail` to validate **the entire SOAP Envelope**, since the Envelope belongs to the SOAP namespace rather than the fault schema's root. Likewise, never validate a SOAP Fault against `GetOrderResponse`'s XSD: success and fault bodies have different structures.

### 8.2. Using JAXP `SchemaFactory` and `Validator` in Tests

Helper validating an `OrderFaultDetail` fragment:

```java
import java.io.InputStream;
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public final class FaultDetailSchemaValidator {
    private final Schema schema;

    public FaultDetailSchemaValidator() throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
            XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        try (InputStream xsd = getClass().getResourceAsStream(
                "/xsd/order-fault-v1.xsd")) {
            if (xsd == null) {
                throw new IllegalStateException(
                    "Missing order-fault-v1.xsd");
            }
            schema = factory.newSchema(new StreamSource(xsd));
        }
    }

    public void validate(String detailXml) throws Exception {
        Validator validator = schema.newValidator();
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(
            XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(
            new StreamSource(new StringReader(detailXml)));
    }

    public Schema schema() {
        return schema;
    }
}
```

This uses **standard JAXP** and assumes a standalone XSD needing no external URL imports. If the schema uses `xs:import`/`xs:include`, configure a **controlled** resource resolver/catalog, proper base URIs, and consistent hardening. If a JAXP provider lacks required security properties, **fail closed** or switch providers—never ignore silently.

`Schema` is safe to reuse across threads per API spec; `Validator` is stateful and **must never be shared across threads**. The code above creates a fresh `Validator` per invocation.

### 8.3. Positive and Negative Schema Fixtures

**Valid:**

```xml
<err:OrderFaultDetail
    xmlns:err="https://example.com/orders/fault/v1">
    <err:code>ORDER_CONFLICT</err:code>
    <err:message>Operation not permitted in current state</err:message>
    <err:correlationId>req-20261127-b42</err:correlationId>
    <err:violation>
        <err:field>orderId</err:field>
        <err:issue>INVALID_STATE</err:issue>
    </err:violation>
    <err:retryable>false</err:retryable>
</err:OrderFaultDetail>
```

**Invalid** because the error code is outside the enum:

```xml
<err:OrderFaultDetail
    xmlns:err="https://example.com/orders/fault/v1">
    <err:code>SQL_ERROR_42</err:code>
    <err:message>Internal driver failure</err:message>
</err:OrderFaultDetail>
```

**Invalid** due to `xs:sequence` order:

```xml
<err:OrderFaultDetail
    xmlns:err="https://example.com/orders/fault/v1">
    <err:message>Invalid request</err:message>
    <err:code>ORDER_INVALID</err:code>
</err:OrderFaultDetail>
```

Maintain dedicated fixtures for other failures: missing `code`, missing `message`, 65-character `correlationId`, more than 20 `violation`s, out-of-enum `issue`, `field` over 100 chars, `retryable=yes` (not in `xs:boolean` lexical space), v2 QName, unnamespaced root, or `xsi:nil` on non-`nillable` elements.

### 8.4. Should Schema Validation Be Enabled on `Jaxb2Marshaller`?

An OXM bean can be configured as:

```java
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("com.example.orders.fault.v1");
marshaller.setSchema(
    new ClassPathResource("xsd/order-fault-v1.xsd"));
```

When managed and initialized by Spring, this schema validates marshalling/unmarshalling right through **the marshaller itself**. That is great in **test/integration environments** to catch structural defects before release.

In production, however, **while already handling an exception**, a schema validation error inside the marshaller can break error reporting itself. Therefore:

- Thoroughly test public mappers upfront, bounding lengths, enums, and limits.
- Test the failure path when schema validation fails so a safe fallback takes over.
- Decide explicitly whether runtime validation runs on every Fault or whether CI/staging tests plus strict types/mappings protect production.
- Never feed JAXB objects built from untrusted sources into Faults without sanitization.

**Limitation:** `PayloadValidatingInterceptor` is normally configured to validate **business request/response payloads**, while Fault detail sits inside a SOAP Fault. Never assume that interceptor validates `OrderFaultDetail` automatically; add dedicated tests/validators for Fault details.

## 9. Testing Spring-WS Servers Emitting Accurate Fault Details

### 9.1. Testing a Business Exception via `MockWebServiceClient`

`MockWebServiceClient` from `spring-ws-test` dispatches requests through the Spring test context without launching an HTTP server. Assuming endpoints, resolvers, `@EnableWs`, SOAP message factory, and mocked service are configured:

```java
import javax.xml.namespace.QName;
import javax.xml.validation.Schema;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapFaultDetail;
import org.springframework.ws.soap.SoapFaultDetailElement;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.xml.sax.SAXException;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers
    .clientOrSenderFault;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource request = new StringSource("""
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-123456</ord:orderId>
    </ord:GetOrderRequest>
    """);

Schema faultSchema = new FaultDetailSchemaValidator().schema();
QName expectedQName = new QName(
    "https://example.com/orders/fault/v1",
    "OrderFaultDetail");

client.sendRequest(withPayload(request))
    .andExpect(clientOrSenderFault())
    .andExpect((sentRequest, response) -> {
        assertInstanceOf(SoapMessage.class, response);
        SoapFault fault =
            ((SoapMessage) response).getSoapBody().getFault();
        assertNotNull(fault);
        SoapFaultDetail detail = fault.getFaultDetail();
        assertNotNull(detail);

        var entries = detail.getDetailEntries();
        assertTrue(entries.hasNext());
        SoapFaultDetailElement entry = entries.next();
        assertEquals(expectedQName, entry.getName());
        assertFalse(entries.hasNext()); // Contract: exactly one entry.

        try {
            faultSchema.newValidator().validate(entry.getSource());
        } catch (SAXException invalidDetail) {
            throw new AssertionError(
                "Fault detail violates XSD", invalidDetail);
        }
    });
```

This is an **illustrative integration test body**, assuming `ApplicationContext`, endpoint, and mocked service throwing `PublicOrderFaultException` are wired. `FaultDetailSchemaValidator` comes from section 8. In real tests configure the stub so this request hits the error branch and add JAXB assertions for `code`, `message`, and `violation`.

**Critical point:** `clientOrSenderFault()` only verifies **Fault category**. The custom `ResponseMatcher` checks **exactly one detail entry and XSD validity**, preventing a Fault with the right code yet broken detail from passing tests.

### 9.2. Testing That Internal Exceptions Leak No Details

Write a dedicated test making the application service throw an internal exception (such as a controlled `IllegalStateException` in a mock). Expect:

- SOAP Fault in the configured Server/Receiver category.
- `faultstring`/Reason is a generic public message **containing zero** internal exception details.
- No `OrderFaultDetail` exposing SQL, stack traces, hostnames, or infrastructure details.
- Correlation ID still recorded **in internal logs/telemetry** for operations tracing.
- No success SOAP response emitted alongside the Fault.

When an error occurs **before the dispatcher** (malformed XML, TLS, SOAP version mismatch), it may bypass `OrderDetailFaultResolver`; classify tests by layer instead of forcing all failures into one business detail shape.

### 9.3. Server-Side Fault Detail Matrix

| Scenario | Which Fault group? | Expected Detail | Additional checks |
| --- | --- | --- | --- |
| `orderId` fails pattern yet reaches service | Client/Sender | `ORDER_INVALID` + `orderId/INVALID_FORMAT` | Repository not called if rejected early. |
| Order not found or hidden | Client/Sender per contract | `ORDER_NOT_FOUND`, no account data | Do not leak existence of secret resources. |
| Cancel order in invalid state | Client/Sender | `ORDER_CONFLICT` + issue if appropriate | Zero unwanted side effects. |
| Unexpected JDBC error | Server/Receiver | **No** public business detail | Zero SQL/stack traces leaked. |
| XSD interceptor rejects request | Per validator policy | May be separate Fault **bypassing business resolver** | Verify actual failure path. |
| Invalid WS-Security signature | Security/protocol | Security-policy detail, not default `OrderFaultDetail` | Business logic never invoked. |
| Valid request yet mapper emits out-of-XSD enum | May share SOAP Fault code | **Detail caught as invalid** in tests | Fail test; fix mapper/contract. |
| No endpoint mapping found | Dispatcher/transport policy | Business detail not guaranteed | Test real HTTP/SOAP outcome. |

### 9.4. Testing SOAP 1.1 and SOAP 1.2 Independently

If the service publishes both SOAP versions, run at least one case per version verifying:

- Accurate Envelope namespace.
- Fault codes `Client/Server` vs. `Sender/Receiver`.
- `faultstring` vs. `Reason/Text xml:lang`.
- `detail` vs. `env:Detail`.
- **Shared QName and XSD** of `err:OrderFaultDetail` if permitted by contract.
- Matching HTTP `Content-Type` and `SOAPAction`/`action` binding.

Never merely swap `soap` prefix to `env` in a fixture and call it SOAP 1.2. Configure the message factory/binding and run through the right SOAP stack version.

## 10. Testing SOAP Clients Receiving Real Fault Details

On the client, test responses intentionally returning partner Faults, not just happy paths. `MockWebServiceServer` lets you supply a **complete SOAP Envelope** containing a Fault and typed detail.

### 10.1. Mock Response as a Complete SOAP Fault

```java
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.ws.soap.client.SoapFaultClientException;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withSoapEnvelope;

MockWebServiceServer server =
    MockWebServiceServer.createServer(webServiceTemplate);

StringSource expectedRequest = new StringSource("""
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-123456</ord:orderId>
    </ord:GetOrderRequest>
    """);

StringSource faultEnvelope = new StringSource("""
    <soap:Envelope
        xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
        xmlns:err="https://example.com/orders/fault/v1">
      <soap:Body>
        <soap:Fault>
          <faultcode>soap:Client</faultcode>
          <faultstring>Order request rejected</faultstring>
          <detail>
            <err:OrderFaultDetail>
              <err:code>ORDER_NOT_FOUND</err:code>
              <err:message>Order not found</err:message>
              <err:correlationId>req-20261127-xyz</err:correlationId>
            </err:OrderFaultDetail>
          </detail>
        </soap:Fault>
      </soap:Body>
    </soap:Envelope>
    """);

server.expect(payload(expectedRequest))
    .andRespond(withSoapEnvelope(faultEnvelope));

SoapFaultClientException error = assertThrows(
    SoapFaultClientException.class,
    () -> webServiceTemplate.marshalSendAndReceive(
        "https://api.example.com/ws", orderRequest));

// Next step: invoke OrderClientFaultReader.readOrNull(error),
// verify ORDER_NOT_FOUND code, QName, XSD, and fallback.
server.verify();
```

Assuming `webServiceTemplate` has a marshaller for **JAXB requests** and uses the default fault resolver throwing `SoapFaultClientException`; `orderRequest` is an initialized `GetOrderRequest`. `withSoapEnvelope(...)` expects a **SOAP Envelope**, not just a `GetOrderResponse` payload. This snippet is a **test body**, not a full JUnit class.

In tests with `OrderClientFaultReader`, verify decoded values belong to **v1 namespace and XSD**. If detail is unrecognized or schema-invalid, the client must classify it as an upstream contract violation/generic fault—**never** silently treating it as `ORDER_NOT_FOUND`.

### 10.2. Negative Client Fixtures

| Mocked response | Consumer expectation |
| --- | --- |
| Fault with valid QName `OrderFaultDetail`, `ORDER_INVALID` | Decodes code and issue, reports safe input error. |
| Fault with valid QName `OrderFaultDetail` missing `code` | Detects schema violation/fallback; never returns success. |
| Fault with `code=JAVA_NULL_POINTER` outside enum | Rejected as contract-violating detail, not a valid public code. |
| Unnamespaced Fault detail | Do not cast as v1; fallback/contract error. |
| Fault detail in v2 namespace | Handle under v2 contract if supported; otherwise fallback. |
| Fault with **two** `OrderFaultDetail` entries | Detects duplicate; never picks one at random. |
| Fault with no detail | Reads SOAP-level code/reason and reports generic error. |
| `Server` Fault with `retryable=true` in detail | Retries only per contract, idempotency, and backoff—never blindly. |
| Error HTTP response lacking SOAP Envelope | Classifies transport/proxy error; skips JAXB Fault unmarshalling. |
| SOAP 1.2 response sent to SOAP 1.1-only client | Rejects/reports version mismatch; never misreads `Detail`. |

### 10.3. Contract Verification Independent of the Client's JAXB

JAXB unmarshalling can succeed on constraint-violating XML when schema validation is disabled. When clients parse Faults from external systems, combine:

- An XSD validator run against `SoapFaultDetailElement.getSource()`.
- QName, entry count, and payload size checks.
- Verification that `code`/`issue` fall within supported sets.
- Signature and protected-XML verification when WS-Security requires it.
- XML fixtures simulating **older clients** and **newer servers**.

**Clients should never "fix" non-compliant responses by substituting error codes or guessing enums.** When partners publish changes, follow contract governance/versioning processes.

## 11. Security and Information Safety in Business Fault Details

A **SOAP Fault is also data crossing a trust boundary**. XSD schemas standardize types, yet do not prevent systems from leaking sensitive information. Many security incidents stem from stuffing excessive "debug details" into Faults.

### 11.1. "Public-First, Internal-Second" Design Principle

| Information | Put in public detail? | Safe handling approach |
| --- | --- | --- |
| Published code `ORDER_INVALID` or `ORDER_CONFLICT` | **Yes**, when appropriate. | Use enums/allowlists and keep semantics stable. |
| Public XML field name `orderId` | **Yes**, if needed to guide input fixes. | Use allowlists; never expose database column names. |
| Server-controlled `correlationId` | **Yes**, within XSD limits. | For incident correlation; never as an access credential. |
| Stack traces / Java exception classes | **No**. | Keep strictly in access-controlled internal logs. |
| SQL, JDBC URLs, internal tables/columns | **No**. | Keep in server telemetry; never send to partners. |
| API keys, tokens, passwords, private keys, certificate secrets | **Never**. | Redact in both Faults and logs. |
| Raw SOAP Envelopes or WS-Security Headers | **No**, unless a special reviewed contract requires it. | Never embed request XML inside Faults. |
| IDs of resources caller cannot view | **Normally no**. | Use codes hiding resource/account existence. |
| Rejected field values, e.g., national ID numbers | **No by default**. | Return only issue codes and public field paths. |
| Partner-displayable user messages | **Yes**, when vetted. | Keep short; never embed technical details. |

**Correlation is not authentication:** having a `correlationId` never grants access like a token or authorization check. If accepting an ID from requests, verify origin, bound length and characters, and prefer server-generated IDs to avoid log injection or arbitrary labels.

### 11.2. What Belongs in Logs Rather Than Faults?

A structured server log entry might carry:

```text
event=soap_fault
operation=GetOrder
public_code=ORDER_CONFLICT
correlation_id=req-20261127-a17
soap_version=1.1
duration_ms=47
trace_id=...
internal_exception_type=OrderStateTransitionException
```

These are **illustrative log fields**, not advice to dump full exceptions or customer data into logs. Internal details must follow restricted-access, retention, masking, and data-protection policies.

For metrics, use bounded `public_code` values as labels; **never put correlation IDs or raw messages into metric labels** since cardinality will explode.

### 11.3. Authorization Failures May Need to Hide Resource Existence

Suppose User A looks up User B's order. If the server returns:

```xml
<err:code>ORDER_OWNED_BY_ANOTHER_USER</err:code>
```

even without returning order fields, the error reveals **that the order exists and belongs to someone else**. In sensitive workflows, the contract may standardize on `ORDER_NOT_FOUND` for both "does not exist" and "not authorized to see".

This is a **security product policy decision**, not a blind rule for every case. Some operations require an explicit `ACCESS_DENIED`, provided it does not create an unintended data-disclosure oracle.

### 11.4. XML Security Does Not Stop at Character Escaping

Even when details are serialized via JAXB, guard against:

- **XXE / external entities:** disable or restrict external resources on parsers/transformers/schema resolvers receiving untrusted XML.
- **XML size/depth/quotas:** cap `message` length, `violation` count, SOAP Envelope size, detail entry count, and concurrent requests.
- **QName confusion:** compare **namespace URI + local name**, never local name alone.
- **Signature wrapping:** verify the data consumed by clients matches the exact node covered by the signature when policy mandates it.
- **WS-Security:** signatures/timestamps/tokens/encryption may apply to Fault responses per agreement; clients must enforce the policy.
- **TLS/mTLS/certificates:** protect transport and/or transport identity; **never replace** schema validation or authorization.
- **Log injection:** never echo raw SOAP Header/Body data into fault messages or unguarded logs.

Never use `StringBuilder` to assemble XML detail from client inputs. Use JAXB/DOM/StAX writers and validate against XSD and quotas before emitting.

### 11.5. WS-Security and Fault Responses Need Explicit Rules

A question to settle with partners: **must SOAP Fault responses be signed or encrypted like success responses?** The answer depends on WS-SecurityPolicy and failure stage:

- When a business Fault occurs **after successful authentication**, outbound protection can run per policy just like normal responses.
- When signing/authentication fails **at the outset**, do not assume the server can still emit a signed Fault via normal outbound pipelines.
- Never put tokens, passwords, or signature-failure internals into `detail` to "help clients debug".
- Clients must verify signatures covering **the actual SOAP Fault/detail** when contracted, rather than checking for any arbitrary `<Signature>`.

**Never infer from a single generic security interceptor config that all errors are signed.** Test invalid signatures, expired timestamps, missing tokens, wrong roles, untrusted certificates, and whether Fault responses pass through the outbound security chain.

### 11.6. Should `retryAfterSeconds` Be Returned in Detail?

Some systems include `retryAfterSeconds` or `retryable` during transient dependency outages. This works when:

1. **XSD/WSDL** defines its meaning and units clearly.
2. Clients separate transient faults from input faults.
3. The operation supports **idempotency** or prevents duplicate side effects on retry.
4. Limits exist for backoff, jitter, max attempts, and retry amplification against a struggling server.

`retryable=true` never means **every request is safe to retry**. On write operations, losing a response after commit leaves clients unsure whether work succeeded. Use idempotency keys, status queries, or compensating recovery protocols.

## 12. Evolving Fault Detail Schemas and Backward Compatibility

Error schemas are consumed by partners just like success response schemas. Adding, removing, or modifying fields in `OrderFaultDetail` must be governed carefully.

### 12.1. Common Changes

| XSD / WSDL change | Potential impact | Assessment |
| --- | --- | --- |
| Changing namespace `.../fault/v1` to `.../fault/v2` | Root QName changes; v1 JAXB clients fail to decode. | **Breaking** without parallel support. |
| Renaming `OrderFaultDetail` | Clients checking QName ignore the entry. | **Breaking**. |
| Adding enum code `ORDER_LOCKED` | Old clients with closed enums may fail to parse. | **Breaking risk**; test with live clients. |
| Adding an optional `violation` field | Strict v1 XSD clients may reject new elements. | Do not assume backward compatibility. |
| Increasing `violation` `maxOccurs` from 20 to 100 | Older strict validators reject >20 items. | Test older clients and guard limits. |
| Making `message` mandatory and longer | Alters schema validation and UI behavior. | Review old constraints and specific clients. |
| Removing `code` or changing enum to numeric | Clients lose business branching key. | **Breaking**. |
| Reordering `xs:sequence` | Strict clients/XSD validators reject payload. | **Breaking** for existing wire format. |
| Changing `retryable` from optional to required | Older Faults lack the field; newer consumers reject. | Test bidirectional compatibility. |
| Switching SOAP 1.1 to SOAP 1.2 | Fault structure, HTTP binding, and code/reason change. | Protocol migration, not just detail schema. |
| Changing `wsdl:fault` name/message/part | Generated clients change exception types/handlers. | Re-test WSDL codegen and runtime. |

One crucial pitfall: **"Adding an optional field to a new schema" does not guarantee "older clients accept XML carrying that field"**. If XSD v1 has no wildcard, strict client validators or JAXB classes compiled from v1 may reject the new response.

### 12.2. Decoupling Public Fault Schemas from Internal Exceptions

Never let every refactoring of a Java exception name alter the Fault detail's QName:

```text
Internal exceptions:
  OrderNotFoundException
  DomainStateConflict
  RepositoryTimeout
  OptimisticLockFailure
         ↓
   Error classification + safe mapping
         ↓
Public fault contract:
  err:OrderFaultDetail
  code = ORDER_NOT_FOUND / ORDER_CONFLICT / ...
         ↓
Java / .NET / legacy SOAP clients
```

This lets you refactor domain, persistence, or class names **without changing XML on the wire**. XSD-generated JAXB classes stay at the transport/integration boundary; never put `@Entity` or domain logic into fault classes.

### 12.3. When v2 Is Needed, Choose One Clear Strategy

- **Keep v1:** continue emitting `OrderFaultDetail` in the v1 namespace using published v1 codes, mapping new business scenarios onto valid v1 representations.
- **Publish v2:** introduce namespace `.../fault/v2` and matching WSDL fault messages with controlled client/server rollout.
- **Dual support v1/v2:** select contracts by agreed endpoint/operation version, **never switching on an arbitrary client-sent field**.
- **Design extensibility upfront:** use `xs:any` or extension blocks with explicit `namespace`/`processContents`/`maxOccurs` policies, still backed by client compatibility tests.

Never silently repurpose `ORDER_CONFLICT` to mean something different just because "the name looks the same". **Compatibility covers both XML structure and error-code semantics.**

### 12.4. Producer/Consumer Compatibility Matrix

| SOAP Fault producer | Consumer | What to test |
| --- | --- | --- |
| Server v1 | Client generated from WSDL/XSD v1 | Standard outcome, QName/code/violation. |
| Server v1.1 | **Un-regenerated v1 client** | Are new enum values or optional fields rejected? |
| Server v1 | New v1.1 client | Does client tolerate absent `retryable` or older messages? |
| Server v2 | Client v1 | Are v1 endpoints/faults kept separate? Safe fallback on v2 namespace? |
| Java Spring-WS server | .NET / legacy client | Are `wsdl:fault`, SOAP binding, QName, nil, and code/reason interpreted identically? |
| Server hits WS-Security error before business logic | Clients of any version | Do clients handle Faults lacking business detail per policy? |

**Never regenerate every client against the new WSDL and claim backward compatibility is proven.** Real compatibility testing uses **clients and XML fixtures released prior to the change**.

## 13. Common Implementation Pitfalls and Diagnostics

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| SOAP Fault appears without `OrderFaultDetail` | Another resolver caught the exception, `customizeFault` was skipped, or failure occurred pre-endpoint. | Check resolver ordering, exception type, and failing layer. |
| Nested `OrderFaultDetail/OrderFaultDetail` in detail | Manually added entry then marshalled JAXB root of same name into it. | Use `fault.addFaultDetail().getResult()` to marshal **one root**, or write child elements manually. |
| JAXB complains `@XmlRootElement` missing | XJC generated a `JAXBElement` wrapper for a named complex type. | Use `ObjectFactory`/`JAXBElement` with exact QName; do not edit generated code. |
| Cannot create JAXB context | Wrong `contextPath`, missing `ObjectFactory`, incompatible provider, or `javax`/`jakarta` mismatch. | Check XJC/JAXB API/runtime and compiled classpath. |
| Fault has SOAP Client code yet client cannot read detail | Wrong QName, missing global element in XSD/WSDL, or namespace/format mismatch. | Compare full QName and WSDL part; validate entry XML. |
| Response `faultstring` contains SQL/stack trace | Default exception message emitted. | Use safe static messages + fallback; audit default resolvers/order. |
| Field violation leaks sensitive data | Included rejected value or raw parser exception. | Emit only allowlisted `field` and public `issue`; redact. |
| Unusually huge XML detail | Unbounded `message` or `violation`, excessive parser logging. | Enforce XSD bounds, input sizes, entry counts, and runtime quotas. |
| Old client breaks after adding one error code | Closed enum in v1 client rejects new code. | Test older versions; preserve v1 codes or release fault v2. |
| WSDL lacks `wsdl:fault` despite `OrderFaultDetail` in XSD | Global element name mismatches `faultSuffix` convention or WSDL misconfigured. | Inspect generated WSDL; use static WSDL or custom provider. |
| `Client/Sender` and `Server/Receiver` mixed up | Fault code hardcoded for wrong SOAP version or misclassified. | Test SOAP 1.1/1.2 and every error category. |
| Validation interceptor emits different Fault format | Validation interceptor runs before business resolver. | Design validation mapping separately; do not assume interceptor calls `customizeFault`. |
| Signature-failure Fault leaks business data | Security Fault mis-mapped or decorated. | Maintain security boundary; disclose zero domain data prior to auth. |
| Fault contains duplicate detail entries with same QName | Multiple layers append detail or serializer runs twice. | Audit chain, enforce single business entry policy, test duplicates. |
| HTTP 500 yet client finds no SOAP Fault | Gateway/transport/timeout failure or truncated SOAP response. | Diagnose HTTP and SOAP separately; never assume every 500 carries a SOAP Envelope. |

### 13.1. Diagnostic Flow

```mermaid
flowchart TD
    A["Client cannot understand Fault"] --> B{"Valid versioned SOAP Envelope/Fault?"}
    B -->|No| C["Check HTTP transport, proxy, SOAP version, parser"]
    B -->|Yes| D{"Fault code/reason appropriate?"}
    D -->|No| E["Check exception mapping and resolver order"]
    D -->|Yes| F{"Expected Detail entry QName present?"}
    F -->|No| G["Check customizeFault, exception class, pipeline"]
    F -->|Yes| H{"Entry conforms to published XSD?"}
    H -->|No| I["Check JAXB mapper, namespace, lists, and version"]
    H -->|Yes| J{"Client supports code/semantics?"}
    J -->|No| K["Check WSDL version, enums, fallback policy"]
    J -->|Yes| L["Check error handling, retries, authorization"]
```

A single log line carrying `correlationId` and QName/code can suffice for diagnosing contract errors. Never log full Faults/Envelopes containing PII or tokens without governed controls.

## 14. Case Study: Canceling an Order in an Invalid State

A partner sends `CancelOrderRequest` for an already delivered order `ORD-123456`. The domain service detects that the state disallows cancellation.

**Do NOT return:**

```xml
<detail>
    <exception>com.acme.orders.domain.StateTransitionException</exception>
    <debug>UPDATE orders SET status=... FAILED</debug>
</detail>
```

Why: no public schema for the elements; exposes Java class, SQL, and internal logic; gives clients no stable error code.

**Return a contracted Fault**, e.g., SOAP 1.1:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="https://example.com/orders/fault/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order request rejected</faultstring>
            <detail>
                <err:OrderFaultDetail>
                    <err:code>ORDER_CONFLICT</err:code>
                    <err:message>Operation not permitted in current state</err:message>
                    <err:correlationId>req-20261127-c41</err:correlationId>
                    <err:violation>
                        <err:field>orderId</err:field>
                        <err:issue>INVALID_STATE</err:issue>
                    </err:violation>
                    <err:retryable>false</err:retryable>
                </err:OrderFaultDetail>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

### 14.1. Four Test Layers for the Case Study

1. **Domain test:** cancellation leaves a delivered order unchanged; exception classifies as `ORDER_CONFLICT`.
2. **Mapper test:** public exception produces the right enum, fixed message, allowlisted/bounded violations; never copies raw exception messages.
3. **Spring-WS integration test:** server emits a sender-side Fault with exactly one `OrderFaultDetail`, valid QName and XSD, and no success response.
4. **SOAP client test:** client generated from WSDL v1 parses `ORDER_CONFLICT` and does not auto-retry given `retryable=false`; falls back safely on unknown codes/namespaces.

Add **authorization** tests too: a caller unauthorized to view an order must not learn its state. Apply `ORDER_NOT_FOUND` or the appropriate access error per policy rather than revealing "the order was already delivered" via `ORDER_CONFLICT`.

### 14.2. Why Should Fault Detail Have Its Own Version?

A year later, the team wants to add `currentStatus` for partner display. If that value could leak info or strict v1 clients reject extra elements, adding an optional field to `fault/v1` is not automatically safe. Review security and compatibility. You can publish `fault/v2` for consumers supporting the new field while keeping `fault/v1` for older consumers.

This is the core benefit of contract-first: teams **agree on schemas before implementation**, rather than letting internal Java exception layouts dictate wire XML by accident.

## 15. Practice Exercise

Add structured Fault detail to a Spring-WS `GetOrder`/`CancelOrder` SOAP service:

1. Create an `OrderFaultDetail` XSD with its own namespace and enum codes `ORDER_INVALID`, `ORDER_NOT_FOUND`, `ORDER_CONFLICT`, `SERVICE_UNAVAILABLE`.
2. Set safe constraints on `message`, `correlationId`, `violation` list, and `issue` codes; explain why `rejectedValue` is omitted.
3. Add a WSDL fault message referencing the global element and bind `wsdl:fault`/`soap:fault` to the operations. If using `DefaultWsdl11Definition`, verify generated WSDL output when the element name does not match the default suffix.
4. Generate JAXB classes with XJC matching your project's Java/Spring-WS/Jakarta JAXB stack.
5. Configure `Jaxb2Marshaller` for the **fault contract package** and build a `SoapFaultMappingExceptionResolver` overriding `customizeFault`.
6. Trigger `ORDER_INVALID` with a malformed `orderId`; return a SOAP Fault with typed detail containing `field=orderId`, `issue=INVALID_FORMAT`.
7. Trigger `ORDER_CONFLICT` when canceling a delivered order; confirm **zero side effects** and zero internal-state leaks if the principal lacks permission.
8. Trigger an unexpected exception; verify a generic SOAP Fault with **no sensitive business detail**.
9. Run JAXP `Validator` on `OrderFaultDetail` across mutations: invalid enum, missing `code`, oversized `correlationId`, wrong element order, >20 violations.
10. Use `MockWebServiceClient` to assert Fault code/Reason, detail QName, entry count, and XSD. Use `MockWebServiceServer` to test client decoding of typed detail and fallbacks.
11. Run separate SOAP 1.1 and SOAP 1.2 suites; confirm the business XML inside detail keeps its namespace while **the Fault wrapper** changes.
12. Test a client generated from WSDL/XSD v1 against a server emitting a new error code; record results and decide whether to preserve v1 or release v2.
13. Verify WS-Security, TLS/certificates, parser limits, and logging policies in an appropriate integration environment.

**Completion criteria:** the server emits a **protocol-valid SOAP Fault** carrying **one XSD-valid business XML detail**, WSDL publishes the fault element, clients decode stable error codes, zero internal exceptions leak, data/security/transport failures are tested, and an older-client compatibility strategy is in place.

## 16. Checklist When Releasing Typed SOAP Fault Details

- [ ] Root element `OrderFaultDetail` has a **dedicated QName/namespace** defined in XSD.
- [ ] `wsdl:message`, `wsdl:portType/wsdl:fault`, and `soap:fault` accurately reflect the contract; live served WSDL inspected.
- [ ] `code` and `issue` catalogs are stable and independent of Java class/exception names.
- [ ] Public `message` is pre-approved, length-bounded, and free of PII/SQL/stack traces.
- [ ] `correlationId` is safely generated/sanitized, usable for log correlation yet never used as an auth credential.
- [ ] `violation` enforces cardinality bounds and allowlisted public field names.
- [ ] JAXB root/`JAXBElement` is configured properly; no duplicate nested `OrderFaultDetail` marshalling.
- [ ] `SoapFaultMappingExceptionResolver` is registered in the right order with a safe fallback for unclassified errors.
- [ ] XSD, SOAP protocol, and WS-Security errors are handled at their respective layers without assuming they hit the business resolver.
- [ ] SOAP 1.1/1.2 Faults tested independently for Envelope, code, reason, Detail, and HTTP binding.
- [ ] XSD validation of **the detail entry** runs independently of JAXB.
- [ ] Mock server/client tests verify QNames, Fault codes, typed details, unknown codes, and duplicate entries.
- [ ] Clients distinguish contract faults from transport timeouts/TLS failures and never retry unconditionally.
- [ ] WS-Security policies, signatures on Faults/details, and certificate trust tested when required by contract.
- [ ] Parsers/transformers/schema resolvers protect against XXE, oversized inputs, and external resources.
- [ ] Unauthorized resource existence is never disclosed through error codes or messages.
- [ ] Tests run against **clients generated from older WSDLs** to verify backward compatibility.
- [ ] XML fixtures and error-code documentation are versioned alongside XSD/WSDL.

## 17. Self-Check Questions

1. How do a SOAP Fault code and `err:code` differ in scope and meaning?
2. How does SOAP 1.1's `detail` element differ from SOAP 1.2's `env:Detail`?
3. Why should `OrderFaultDetail` be a **global XSD element** rather than merely a Java class?
4. In WSDL 1.1, what are the roles of `wsdl:message`, `wsdl:portType/wsdl:fault`, and `soap:fault`?
5. Why might `DefaultWsdl11Definition.setFaultSuffix("Fault")` fail to detect an element named `OrderFaultDetail`?
6. When should you use `SoapFaultMappingExceptionResolver` and `customizeFault` instead of only `@SoapFault`?
7. Why should you not marshal an `OrderFaultDetail` JAXB root into `SoapFaultDetailElement.getResult()` when an element with that QName was already created?
8. If JAXB unmarshals `OrderFaultDetail` successfully, are `message maxLength` and `violation maxOccurs` guaranteed to be validated?
9. Why should clients never parse `faultstring` to decide retries or input fixes?
10. Are `PayloadValidatingInterceptor` errors guaranteed to pass through `OrderDetailFaultResolver`? Why or why not?
11. When should the server emit **no** business detail and return only a generic public Fault?
12. Why is a `correlationId` useful for investigation yet never proof of identity?
13. When adding a new enum code to an updated XSD, why might older JAXB clients fail?
14. How do WS-Security, XML Signature, and TLS/mTLS relate to protecting SOAP Fault details?
15. If the server committed a cancellation yet the client only timed out, should the client rely on `retryable=true` to resend immediately?
16. Which checks prove that server-emitted `OrderFaultDetail` has the right QName, XSD conformance, and information safety?

## 18. API References

Official resources to cross-check against your **actual Spring-WS version**:

- [Spring Web Services Reference: Exception Handling and SOAP Faults](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — describes `SimpleSoapExceptionResolver` and `SoapFaultMappingExceptionResolver`.
- [SoapFault API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/SoapFault.html) — `addFaultDetail()` and Fault accessors.
- [SoapFaultDetail API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/SoapFaultDetail.html) — `getResult()`, `addFaultDetailElement(...)`, `getDetailEntries()`.
- [AbstractSoapFaultDefinitionExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/server/endpoint/AbstractSoapFaultDefinitionExceptionResolver.html) — `customizeFault(...)` callback.
- [DefaultWsdl11Definition API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/wsdl/wsdl11/DefaultWsdl11Definition.html) — request/response/fault suffixes.
- [SoapFaultClientException API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/client/SoapFaultClientException.html) — reading Faults on the client.
- [MockWebServiceClient and ResponseMatchers](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/ResponseMatchers.html) — server-side Fault response testing.

These links are API references and do not imply your project uses 4.1.x. When using another Spring-WS/JAXB generation, check method signatures, `javax`/`jakarta` packages, and test SOAP messages on your exact locked runtime.

## 19. Summary

The `detail` section of a SOAP Fault is **your opportunity to publish a structured error contract**: a clear QName, XSD-defined fields, WSDL fault bindings per operation, Spring-WS resolvers generating schema-valid XML, and SOAP clients acting on stable error codes rather than guessing from prose strings.

In contract-first Spring Web Services, the sustainable workflow is **designing the public error model upfront**, keeping it decoupled from internal exceptions/domain/persistence, using controlled JAXB/OXM or XML writers to build `OrderFaultDetail`, and testing SOAP 1.1/1.2, Fault codes/Reasons, detail QNames, schema validation, WS-Security, certificates, and client compatibility.

**Remember:** a protocol-valid SOAP Fault with **XSD-invalid detail**, **drifting error-code semantics**, or **leaked internal data** is still a severe integration failure. A strong typed detail must be **machine-readable, safe to disclose, and stable across contract versions**.
