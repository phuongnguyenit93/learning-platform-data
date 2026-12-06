# Masking Internal Details and Validating Errors Against the Contract

When a SOAP service encounters an error, it must tell partner systems **what failed and how to handle it**. Yet an uncontrolled SOAP Fault can also leak SQL table names, connection strings, internal hostnames, Java stack traces, file paths, PII, WS-Security tokens, or certificate details. The goal is not to hide every failure behind a meaningless message, but to publish **structured, stable, contract-useful errors** while keeping sensitive diagnostics strictly inside the system.

This lesson belongs to the **SOAP Fault** chapter of the **SPRING_WEB_SERVICES** module. In **contract-first** Spring Web Services (Spring-WS) services, XSD/WSDL describes exchanged payloads and errors; JAXB/Spring OXM maps payloads; endpoints and SOAP clients execute business logic; and interceptors, XML security, WS-Security, and certificates protect the integration flow. This lesson focuses on two responsibilities:

1. **Masking internal details:** never letting arbitrary exceptions dictate public Fault contents.
2. **Validating errors against the contract:** every designed Fault must match SOAP version, Fault code, detail QName, XSD/WSDL, security rules, and client handling.

Examples use SOAP 1.1 document/literal, modern Jakarta-based Spring-WS on Java 17+. SOAP 1.2 is contrasted separately. `example.org` URIs, error codes, and `SOAPAction` values are illustrative; real integrations must pull values from the agreed WSDL/XSD.

## 1. A SOAP Fault Is a Structured Message, Not a Stack Trace

A SOAP Fault describes an unsuccessful **SOAP message** processing outcome. It travels inside the SOAP Body in the format defined by the SOAP version.

Example of a simple SOAP 1.1 Fault:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Request is invalid</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Key distinctions:

| Component | Meaning | Should internal data go here? |
| --- | --- | --- |
| `faultcode` | SOAP 1.1 fault group such as `Client`, `Server`, `MustUnderstand`, `VersionMismatch` | No; use accurate protocol QName/code |
| `faultstring` | Short human-readable explanation | No; use only pre-approved public messages |
| `faultactor` | Relevant SOAP node where applicable | Never inject internal hostnames/paths for debugging |
| `detail` | Structured error data for clients per contract | Only XSD/WSDL-permitted fields; never raw exceptions |

**SOAP Faults differ from HTTP errors and Java exceptions.** A Java `SQLException` may trigger a Fault; SOAP clients receive the Fault built by the service, not necessarily that exception. A TLS handshake failure, pre-parse timeout, or API Gateway HTML `502` response may **contain no SOAP Fault** even though the client still sees a failed request.

### 1.1. Data That Must Never Leak

- Internal exception class names: `org.postgresql.util.PSQLException`, `NullPointerException`, repository classes, package names.
- SQL statements, sensitive table/column names, query parameters, connection strings, and database credentials.
- Server paths: `/srv/app/secrets/...`, `C:\\deploy\\...`, internal hostnames or IPs.
- Stack traces, source files, line numbers, classloaders, and exploitable library versions.
- Access tokens, passwords, API keys, private keys, WS-Security Header contents, or signatures.
- Customer/order/tenant data that the caller is unauthorized to see.
- Verbatim input XML payloads or attachment bytes unnecessary for error handling.

**Blocking leakage at the response-building layer** beats hoping every developer remembers to scrub sensitive strings before returning.

## 2. Distinguish Failure Categories Before Building a Fault

A public error policy should group failures by **root cause and client next action**:

| Category | Example | Classification and public message |
| --- | --- | --- |
| XML contract violation | Missing `orderId`, wrong namespace, `xs:sequence` | `INVALID_REQUEST`: fix request per XSD |
| Business rule violation | Order in non-cancellable state | `ORDER_STATE_CONFLICT`: check state |
| Resource not found | Valid `orderId` does not exist | `ORDER_NOT_FOUND` if existence disclosure is allowed |
| Unauthorized access | Principal lacks tenant permission | `ACCESS_DENIED` or existence-hiding response per policy |
| SOAP security failure | Bad signature, expired timestamp | Security Fault per WS-Security policy; reveal zero verification secrets |
| Ununderstood SOAP Header | Unhandled `mustUnderstand` Header | `MustUnderstand` SOAP Fault |
| Wrong SOAP version | SOAP 1.2 Envelope sent to 1.1-only service | `VersionMismatch` SOAP Fault or matching protocol error |
| Unexpected system failure | Database down, missing provider, server bug | `INTERNAL_ERROR`: generic message and correlation ID |
| Overload or timeout | Slow or unavailable dependency | Stable error code regarding retryability, if policy permits |

**Never classify by raw exception message.** Low-level exceptions carry rich internal details and change across library versions. Identify error categories **under controlled conditions** and map them to stable public error codes.

### 2.1. SOAP 1.1 and SOAP 1.2 Use Different Fault Structures

| Criterion | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Sender error | `Client` | `Sender` |
| Receiver error | `Server` | `Receiver` |
| Ununderstood header | `MustUnderstand` | `MustUnderstand` |
| Fault code | `faultcode` | `Code/Value` and optional `Subcode` |
| Human-readable message | `faultstring` | `Reason/Text`, with `xml:lang` |
| Structured details | `detail` | `Detail` |
| Involved node | `faultactor` | `Node` and `Role` per SOAP 1.2 semantics |

SOAP 1.2 example:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:e="https://example.org/orders/errors/v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">
                    Invalid request
                </env:Text>
            </env:Reason>
            <env:Detail>
                <e:ServiceError>
                    <e:code>INVALID_REQUEST</e:code>
                    <e:message>Request does not match the contract</e:message>
                </e:ServiceError>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

Never convert SOAP 1.1 to SOAP 1.2 merely by renaming `Client` to `Sender`; Envelope, Fault structure, HTTP binding, media type/action, and WSDL binding must all be compatible.

## 3. Contract-First XSD Design for Fault Details

A useful Fault detail has a **stable QName**, machine-readable error code, public description, and bounded metadata. Suppose we define a shared `ServiceError` element in a namespace separate from business operations:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/errors/v1"
           xmlns:e="https://example.org/orders/errors/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="ErrorCodeType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="INVALID_REQUEST"/>
            <xs:enumeration value="ORDER_NOT_FOUND"/>
            <xs:enumeration value="ORDER_STATE_CONFLICT"/>
            <xs:enumeration value="ACCESS_DENIED"/>
            <xs:enumeration value="INTERNAL_ERROR"/>
            <xs:enumeration value="TEMPORARILY_UNAVAILABLE"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="ServiceError">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="e:ErrorCodeType"/>
                <xs:element name="message" type="xs:string"/>
                <xs:element name="correlationId"
                            type="xs:string" minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

`ServiceError` and its fields are an illustrative contract. If clients generate JAXB classes from XSD, **adding a new enum value** can affect existing consumers depending on generated bindings; manage versions and run compatibility tests. You can choose `xs:string` with an externally versioned error catalog if codes expand frequently, though that trades away compile-time checks and requires clients to handle unknown codes safely.

### 3.1. Public Fault Detail Example

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:e="https://example.org/orders/errors/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Request does not match the contract</faultstring>
            <detail>
                <e:ServiceError>
                    <e:code>INVALID_REQUEST</e:code>
                    <e:message>Please correct the request</e:message>
                    <e:correlationId>req-2026-501</e:correlationId>
                </e:ServiceError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Here:

- `faultcode` handles **SOAP protocol classification**.
- `ServiceError/code` handles **business/structural classification for clients**.
- `ServiceError/message` is a public message, **never** taken from arbitrary `exception.getMessage()` values.
- `correlationId` helps support locate matching events in monitoring without exposing stack traces.

In SOAP 1.1, `detail` can contain one or more application elements; the contract must specify count, QName, and semantics. Prefer **one stable primary error structure** whenever possible rather than emitting ad hoc formats per code path.

### 3.2. Should Violating Field Names Appear in Faults?

Possibly, if **bounded and normalized**. For example, a schema might include `fieldErrors` listing public field names like `orderId` or `quantity`. Still:

- Never copy raw `SAXParseException#getMessage()` because it can leak sensitive XML values, rejected inputs, or schema paths.
- Never emit arbitrary XPaths with namespaces, sensitive attributes/values, JAXB class names, or server file paths.
- Return only field names **published in the XSD** via an allowlist.
- Cap the number of returned errors to prevent huge responses or exposing every internal validation rule.
- For security/authorization errors, omit **field details entirely** to minimize information disclosure.

**Sufficiently helpful messages** never mean echoing full parser diagnostics.

## 4. How Does WSDL 1.1 Publish Typed Faults?

XSD defines `e:ServiceError`; WSDL 1.1 declares **message parts**, **abstract operation faults**, and **concrete SOAP fault bindings** when faults are formally part of the contract.

Fragment assuming matching namespace declarations in `wsdl:definitions`:

```xml
<!-- Prefixes wsdl, soap, tns, e, o are declared in the WSDL document. -->

<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="o:GetOrderRequest"/>
</wsdl:message>

<wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="o:GetOrderResponse"/>
</wsdl:message>

<wsdl:message name="ServiceErrorMessage">
    <wsdl:part name="error" element="e:ServiceError"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
        <wsdl:fault name="ServiceError"
                    message="tns:ServiceErrorMessage"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation soapAction="urn:example:orders:GetOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
        <wsdl:fault name="ServiceError">
            <soap:fault name="ServiceError" use="literal"/>
        </wsdl:fault>
    </wsdl:operation>
</wsdl:binding>
```

This is a **fragment**, not a standalone WSDL: it needs `wsdl:definitions`, a `types` section importing/embedding XSDs, full namespaces, and `wsdl:service/port`. Once complete, consumers can generate exception/fault detail types per their tooling and binding.

**A WSDL fault declaration is a contract, not code that throws Faults by itself.** The server must still map exceptions to Faults containing accurate `e:ServiceError`. Conversely, if the server emits an ad hoc `detail` absent from the approved WSDL/XSD, clients may fail to parse it or ignore key data.

### 4.1. Caution with Auto-Generated WSDLs

`DefaultWsdl11Definition` can generate WSDLs by XSD convention, yet never assume it automatically expresses every **typed fault**, security policy, or custom partner binding. Whenever explicit control over `wsdl:fault`/`soap:fault` and versioning is needed, **a project-managed static WSDL** is far easier to verify against approved contracts.

## 5. Designing a Public Fault Policy

Rather than letting each endpoint pick messages ad hoc, build a **controlled mapping table**:

| Public code | Condition | SOAP 1.1 Fault code | Client-facing message | Retry? |
| --- | --- | --- | --- | --- |
| `INVALID_REQUEST` | Invalid XSD/input | `Client` | `Request is invalid` | Not before fixing |
| `ORDER_NOT_FOUND` | Order missing, disclosure permitted | `Client` or contract-defined type | `Order was not found` | Usually no |
| `ORDER_STATE_CONFLICT` | Action violates state | `Client` by convention | `Operation is not allowed in current state` | After state changes |
| `ACCESS_DENIED` | Principal lacks permission | `Client` or dedicated security Fault | `Access denied` | No unless permissions change |
| `TEMPORARILY_UNAVAILABLE` | Dependency briefly unavailable | `Server` | `Service temporarily unavailable` | Only if idempotency/retry policy permits |
| `INTERNAL_ERROR` | Unexpected bug/failure | `Server` | `Internal processing error` | Per policy, never blindly |

This is an **illustrative policy**, not a mandatory mapping in the SOAP spec. Business error codes also depend on WSDL, exception classification, and service security requirements.

### 5.1. Never Let Retries Cause Unwanted Side Effects

When a client receives `Server` or `TEMPORARILY_UNAVAILABLE`, **never assume the server did not execute business work**. For order creation, the server may have committed data before dropping the connection while sending the response.

Therefore:

- Design **idempotency keys** or status-lookup APIs for side-effecting operations.
- Publish clearly which error codes are retryable and under what conditions.
- Apply backoff, retry caps, and circuit breakers as needed.
- Never recommend blind retries solely upon seeing SOAP Fault `Server` or HTTP 500.

This is a core part of the **error contract**, not merely client-side post-fault behavior.

### 5.2. Rules to Avoid Disclosing Resource Existence

A partner unauthorized to access `ORD-1001` may not be allowed to learn that the order exists. For the exact same request:

- Authorized caller: `ORDER_NOT_FOUND` when the order truly does not exist.
- Unauthorized caller: return `ACCESS_DENIED` or a deliberate existence-hiding error per policy.

Never return messages like "Order ORD-1001 belongs to customer X" just to help debugging. Error codes and detail granularity must follow **authorization policy**, not solely repository exception types.

## 6. Architecture for Mapping Exceptions to Faults

A clean architecture classifies exceptions at the **boundary** instead of forwarding exception messages directly to clients:

```mermaid
flowchart TD
    A["SOAP request"] --> B["Parser / Security / XSD / Endpoint"]
    B --> C{"Failure category?"}
    C -->|Known client error| D["Public error catalog"]
    C -->|Defined business error| D
    C -->|Unexpected internal error| E["INTERNAL_ERROR fallback"]
    D --> F["Fault code + safe reason + XSD detail"]
    E --> F
    F --> G["SOAP Fault returned to client"]
    C --> H["Internal logs / metrics"]
    H --> I["Correlation ID, stack trace in controlled environment"]
```

**Keep the two channels separate:**

1. **Public channel:** stable, information-controlled SOAP Faults.
2. **Internal channel:** logs, traces, and alerts for operations, with dedicated access/retention/redaction policies.

Never use a single error string for both client responses and detailed diagnostics, because the two channels have different needs and privilege levels.

### 6.1. Business Exceptions Carry Error Codes, Never Sending Debug Strings Over the Wire

```java
public enum PublicErrorCode {
    INVALID_REQUEST,
    ORDER_NOT_FOUND,
    ORDER_STATE_CONFLICT,
    ACCESS_DENIED,
    INTERNAL_ERROR,
    TEMPORARILY_UNAVAILABLE
}

public final class BusinessFaultException extends RuntimeException {
    private final PublicErrorCode code;

    public BusinessFaultException(
            PublicErrorCode code, String internalDescription) {
        super(internalDescription);
        this.code = code;
    }

    public PublicErrorCode getCode() {
        return code;
    }
}
```

These two `public` types belong in **two separate Java files** in a real project. `internalDescription` is for server logs only, **never copied into `faultstring` or `ServiceError/message`**. In production, use only a fixed catalog of public codes, pulling public text from a vetted catalog:

```java
public final class PublicErrorMessages {
    private PublicErrorMessages() { }

    public static String safeMessage(PublicErrorCode code) {
        return switch (code) {
            case INVALID_REQUEST -> "Request is invalid";
            case ORDER_NOT_FOUND -> "Order was not found";
            case ORDER_STATE_CONFLICT ->
                    "Operation is not allowed in current state";
            case ACCESS_DENIED -> "Access denied";
            case TEMPORARILY_UNAVAILABLE ->
                    "Service temporarily unavailable";
            case INTERNAL_ERROR -> "Internal processing error";
        };
    }
}
```

One essential check is **whether the caller is permitted to know that specific error type**. Not every `BusinessFaultException` is automatically safe to expose: developers must apply policy-compliant mappings and never stuff exception causes, SQL, or tenant details into codes/messages.

## 7. Mapping SOAP Faults with Spring-WS

Spring-WS offers server-side exception resolvers including `SoapFaultMappingExceptionResolver`, `SoapFaultAnnotationExceptionResolver`, and base class `AbstractSoapFaultDefinitionExceptionResolver`. Depending on configuration, endpoint exceptions convert to `SoapFault`.

### 7.1. Mapping Exceptions with `SoapFaultMappingExceptionResolver`

Configuration example with **safe, static** codes/messages:

```java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class SoapFaultResolverConfig {

    @Bean
    public SoapFaultMappingExceptionResolver faultResolver() {
        SoapFaultMappingExceptionResolver resolver =
                new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();
        mappings.setProperty(
                BusinessFaultException.class.getName(),
                "CLIENT,Request could not be completed");
        resolver.setExceptionMappings(mappings);

        SoapFaultDefinition fallback = new SoapFaultDefinition();
        fallback.setFaultCode(SoapFaultDefinition.SERVER);
        fallback.setFaultStringOrReason("Internal processing error");
        resolver.setDefaultFault(fallback);
        resolver.setOrder(1);
        return resolver;
    }
}
```

The code above demonstrates **Fault code and reason**. `mappings` sets only one shared message for `BusinessFaultException`; it **does not yet generate `e:ServiceError` detail carrying each business code**, does not handle role/locale, and is not guaranteed to cover failures outside the exception resolver chain.

To emit XSD-valid `ServiceError`, implement **SOAP Fault detail customization** via the appropriate extension point (e.g., subclassing the resolver and overriding the Fault customization hook for your Spring-WS version), or use a dedicated application-controlled fault handler. Inside customization:

1. Classify exceptions via `instanceof`/allowlisted error codes.
2. Look up public `faultstring`/`message` from the catalog.
3. Build `detail` with **exact QName `e:ServiceError`**, obeying XSD `xs:sequence`.
4. Bound metadata: include only sanitized correlation IDs, never `Throwable#getMessage()` or stack traces.
5. Ensure fallback emits `INTERNAL_ERROR` for unclassified exceptions.

**Do not treat the resolver bean snippet above as a complete typed-fault example.** Inspect actual emitted Fault XML after adding detail customization and verify WSDL/XSD; registering a resolver alone does not prove typed faults exist.

### 7.2. `@SoapFault` for Static Cases

Spring-WS also supports `@SoapFault` on exceptions in supported setups:

```java
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;

@SoapFault(
        faultCode = FaultCode.CLIENT,
        faultStringOrReason = "Request is invalid")
public class InvalidOrderRequestException extends RuntimeException {
    public InvalidOrderRequestException() {
        super("Internal order validation failed");
    }
}
```

Note this annotation requires `SoapFaultAnnotationExceptionResolver` to be registered and active; it does not populate **typed Fault details**, configure resolver precedence, or handle transport/security errors. `faultStringOrReason` must be a safe static string without raw input interpolation.

### 7.3. Exception Resolver Order and Fallbacks

When multiple resolvers exist, specialized resolvers must run ahead of generic ones. Check:

- Which resolver owns known errors?
- Which resolver acts as **the final fallback** for unmapped exceptions?
- Is any other resolver returning raw `exception.getMessage()` in Faults?
- Do interceptor/parser/WS-Security errors flow through the same resolver?
- If fault handling **itself throws an exception**, what does the client actually observe?

Never add a fallback to "hide internal bugs" and assume all code paths are safe. Run end-to-end tests from the SOAP consumer's perspective, including pre-endpoint failures.

When JAXB/Spring OXM throws `org.springframework.oxm.XmlMappingException` or similar mapping errors, **do not automatically assume it is a client request error**: the cause could be invalid input XML, or a misconfigured server JAXB model, or a **response** marshalling bug. Classify by processing stage and validation performed; if the cause cannot be safely pinned down, use a server-side fallback rather than leaking causes or misblaming the client.

## 8. Prevent Data Leakage Through `faultstring`, `detail`, and SOAP Headers

Masking must be verified across **the entire SOAP response**, not just one field:

| On-the-wire location | Risk | Prevention |
| --- | --- | --- |
| SOAP `faultstring`/`Reason` | Exception message leaks SQL/file paths | Fixed public message catalog |
| SOAP `detail`/`Detail` | Debug object/stack trace serialized | XSD detail allowlist, dedicated mapper |
| Response SOAP Headers | Stale tokens, internal principal details | Only agreed, necessary headers |
| HTTP response headers | `Server`, debug headers, hostnames, routing info | Harden gateway/server configuration |
| HTML/plaintext error pages | Stack traces from servlet container/proxy | Configure global error handlers across stack |
| Logging/tracing exports | Bodies/headers logged by interceptors | Redaction, access control, retention |

**Do not assume Spring-WS resolvers alone are enough** when failures happen before the dispatcher creates a SOAP response. With gateways/API proxies, audit non-SOAP HTTP 4xx/5xx responses too.

### 8.1. Use Correlation IDs Instead of Public Stack Traces

To support operations, Faults can return a `correlationId`:

```xml
<e:ServiceError xmlns:e="https://example.org/orders/errors/v1">
    <e:code>INTERNAL_ERROR</e:code>
    <e:message>Internal processing error</e:message>
    <e:correlationId>req-2026-501</e:correlationId>
</e:ServiceError>
```

Server logs record the same ID alongside the exception:

```java
log.error(
    "SOAP processing failed, code={}, correlationId={}",
    PublicErrorCode.INTERNAL_ERROR,
    correlationId,
    exception);
```

This snippet assumes `log`, `correlationId`, and `exception` are in scope inside the logging component. Logs with stack traces belong **strictly on protected internal channels**; never push raw logs/exceptions into Faults. Logs themselves require PII/secret redaction and access controls.

Any client-supplied correlation ID must be bounded in length, character set, and trust before logging; if invalid, generate an ID on the server. A correlation ID **is not a credential** and must never grant unauthenticated access to sensitive records.

### 8.2. Do Error Messages Need Multilingual Support?

SOAP 1.2 `Reason/Text` uses `xml:lang`; SOAP 1.1 `faultstring` can also follow language rules per profile/contract. If Vietnamese/English support is needed:

- Keep **`code` invariant** for programmatic client branching.
- Translate only **public `message`s** from the catalog—never translate error codes.
- Choose locale per policy/agreement without blindly trusting arbitrary locale headers.
- Provide a default fallback locale and verify UTF-8/XML encoding.

Never use translated prose as a retry or error-classification key.

## 9. XSD Data Errors and Business Validation

Spring-WS can use `PayloadValidatingInterceptor` to block XSD-invalid payloads before reaching endpoints. With JAXB/Spring OXM, `Jaxb2Marshaller#setSchema(...)` can also validate during marshalling/unmarshalling when that bean is used.

Typical failure:

```xml
<!-- XSD requires orderId before quantity;
     this example intentionally reverses the order. -->
<o:CreateOrderRequest
    xmlns:o="https://example.org/orders/v1">
    <o:quantity>2</o:quantity>
    <o:orderId>ORD-1001</o:orderId>
</o:CreateOrderRequest>
```

When the validator detects an XSD error:

1. Never allow business logic to run on contract-invalid input.
2. Return a SOAP-version-appropriate request error.
3. Include `INVALID_REQUEST` in `detail` **if the pipeline emits typed Faults**.
4. Never echo verbatim SAX/XSD parser lines into public Faults.
5. Store sufficient internal diagnostics and correlation IDs with redaction.

**`PayloadValidatingInterceptor` does not automatically emit `e:ServiceError` detail matching the sample XSD.** If all validation failures must share that exact fault detail, configure/extend validation error handling or a dedicated fault response layer to preserve the contract.

### 9.1. Does Multi-Layer Validation Cause Duplicate or Misleading Faults?

A request may pass through XSD validation, JAXB unmarshalling, and business validation. Validating the same payload against the same schema in both the interceptor and JAXB adds overhead for little extra safety. Still, each layer has a distinct job:

- XSD: contract XML structure.
- JAXB: type mapping and Java binding.
- Business: state/domain rules.
- Security: identity, signatures, and authorization.

Pick a **primary enforcement point per boundary**, never skipping security or business checks just to save CPU.

### 9.2. Business Faults with Dynamic Context

An error like `ORDER_STATE_CONFLICT` can be published without revealing overly granular internal state:

```xml
<e:ServiceError xmlns:e="https://example.org/orders/errors/v1">
    <e:code>ORDER_STATE_CONFLICT</e:code>
    <e:message>Operation is not allowed in current state</e:message>
    <e:correlationId>req-2026-501</e:correlationId>
</e:ServiceError>
```

If a specific state is published in the WSDL/business contract and the caller is authorized to see it, include a strongly typed field. Never turn Fault detail into a dump of the entire entity or database record.

## 10. WS-Security, Certificates, and Masking Sensitive Failures

In enterprise integrations, SOAP Headers may carry WS-Security tokens, XML Signatures, XML Encryption, timestamps, or certificates.

**Separate responsibilities:**

| Check | Typically performed by | What may be disclosed |
| --- | --- | --- |
| Invalid/expired token | Security interceptor/WSS4J | Generic security error code per policy |
| XML signature mismatch | WS-Security verification | Reveal no keys, signed bytes, or specific algorithms unless needed |
| Expired timestamp / replay | WS-Security policy | Reveal no replay window sizes or internal nonce details |
| Untrusted certificate | TLS stack or WS-Security trust validation | Appropriate connection failure / security Fault |
| Caller lacks tenant permission | Authorization layer | `ACCESS_DENIED` or existence-hiding fault |
| XSD-invalid XML payload | XSD validator | `INVALID_REQUEST` when not a security failure |

**A SOAP Fault is never a place to display raw certificate chains, subject DNs, private key aliases, truststore paths, tokens, passwords, WSS4J exceptions, or internal policy configs.**

For TLS handshake failures, **a SOAP Fault often cannot be sent** because the TLS channel was never established; clients receive transport exceptions. For WS-Security errors after parsing SOAP, security interceptors can emit policy-defined Faults. Never conflate the two.

### 10.1. `mustUnderstand` and Security Faults

A `wsse:Security` Header may carry `mustUnderstand="1"`. If a node lacks understanding of a mandatory header, SOAP specifies a `MustUnderstand` Fault. If the node has a security processor and understands the header yet rejects an invalid signature, that is a **security validation failure**—do not disguise it as "header not understood".

Never write `SoapEndpointInterceptor#understands(...)` returning `true` for every header just to suppress `MustUnderstand` errors; that can bypass critical security checks. Configure the component that genuinely verifies WS-Security.

### 10.2. Blocking XML Signature Wrapping and Post-Signing Mutations

A parser may see multiple same-named elements across SOAP Body/Headers. Never arbitrarily process one `GetOrderRequest` element for business logic when the security stack verified the signature on a different element. Rely on the verified node results and **signed-part policies** from the security library.

Round-tripping XML through JAXB/DOM can alter structure; XML canonicalization normalizes only specific differences. **Never "fix" signature failures by skipping verification or accepting payloads different from what was signed.**

## 11. Never Leak Information Through Interceptor SOAP Faults

Many failures occur outside `@Endpoint`:

- `PayloadValidatingInterceptor` blocks requests on XSD violations.
- `Wss4jSecurityInterceptor` rejects signatures/tokens.
- `SoapEndpointInterceptor` rejects unhandled mandatory headers.
- The message factory rejects incompatible Envelopes/`Content-Type`.
- HTTP transport fails to establish a connection.

Consequently, configuring `SoapFaultMappingExceptionResolver` only for a few business exceptions is **not enough** to prevent leaks across all paths. Test every path:

| Failure location | Handling path | What to verify |
| --- | --- | --- |
| Business endpoint | Exception resolver | No exception text leaked; accurate typed Fault |
| Endpoint adapter/JAXB | Marshalling/unmarshalling error | Safe fallback and matching error code |
| XSD interceptor | Validation Fault | Normalized public Fault if policy requires |
| Security interceptor | Security Fault | Zero token/cert/crypto details leaked |
| SOAP dispatcher | `MustUnderstand`, mapping error | Valid protocol Fault; zero internal traces |
| SOAP message factory | XML parse/version mismatch | Fault or HTTP error; debug pages disabled |
| Servlet container/gateway | 404/413/502/503 or TLS failure | Non-SOAP responses also contain no debug/secrets |

### 11.1. When an Interceptor Stops a Request Early

`EndpointInterceptor#handleRequest(...)` returning `false` halts downstream processing; **it does not guarantee a well-formed SOAP Fault was constructed**. When rejecting by policy, build a valid Fault or route through an exception path tested on your exact Spring-WS version.

Never throw `RuntimeException("token=" + token)` hoping a resolver will scrub it. Sensitive data can appear in Faults, logs, or error pages depending on the stack.

## 12. Automated Contract Testing for Errors

A thorough test does more than assert "the server returned a Fault". It proves **the Fault contains exactly what the contract permits** and **excludes everything forbidden**.

### 12.1. Structural Assertions

For every published fault, assert:

1. SOAP version and Envelope namespace match the binding.
2. SOAP Body contains **one appropriate Fault**.
3. Fault code is a standard QName for the SOAP version.
4. Public Fault reason comes from the vetted catalog.
5. `detail` has root QName `{https://example.org/orders/errors/v1}ServiceError` when specified.
6. Field order and types inside `detail` validate against XSD.
7. `code` belongs to the contract's public code set.
8. `correlationId`, if present, is sanitized/bounded and correlates with server logs.
9. No extra framework- or mapper-injected fields appear.

Use **XML-aware assertions**: namespace URIs, local names, structure, and schema validation. Avoid byte-for-byte string comparisons since prefixes, whitespace, and namespace declarations can vary equivalently.

### 12.2. XSD Validation for Fault Detail

From a parsed SOAP 1.1 Fault, extract `e:ServiceError` **inside `detail`** and validate it with JAXP `Schema/Validator` or schema-backed JAXB:

```java
import javax.xml.XMLConstants;
import javax.xml.transform.dom.DOMSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import org.w3c.dom.Element;

// 'trustedErrorSchema' is a trusted XSD resource from the app.
SchemaFactory factory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

Schema schema = factory.newSchema(trustedErrorSchema);
Validator validator = schema.newValidator();
validator.validate(new DOMSource(serviceErrorElement));
```

This snippet shows **the core check**, assuming `trustedErrorSchema` and `serviceErrorElement` came from controlled sources via a hardened XML parser. Never validate an entire SOAP Envelope directly against `errors.xsd`; that schema defines the **detail element**, not the SOAP message. If the error schema uses imports/includes, configure a resolver for trusted local sources instead of enabling arbitrary network access.

### 12.3. Checking Forbidden-Content Lists

A safety check can scan SOAP response strings:

```java
import static org.junit.jupiter.api.Assertions.*;

void assertNoInternalDetails(String soapXml) {
    assertFalse(soapXml.contains("java.lang."));
    assertFalse(soapXml.contains("SQLException"));
    assertFalse(soapXml.contains("jdbc:"));
    assertFalse(soapXml.contains("at com.example.internal."));
    assertFalse(soapXml.contains("/srv/app/"));
    assertFalse(soapXml.contains("BEGIN PRIVATE KEY"));
}
```

This is only a **smoke test for common forbidden patterns**, not a complete data-loss filter; secrets take many forms. The primary defense is **schema allowlists + a public error catalog + testing diverse real failure modes**. Never put real secrets into test fixtures or test output.

### 12.4. Testing SOAP Servers with `MockWebServiceClient`

With Spring-WS Test, send a payload and assert the Fault branch:

```java
import org.springframework.xml.transform.StringSource;
import static org.springframework.ws.test.server.RequestCreators.*;
import static org.springframework.ws.test.server.ResponseMatchers.*;

String xml = """
        <o:CreateOrderRequest
            xmlns:o="https://example.org/orders/v1">
            <o:orderId>ORD-1001</o:orderId>
            <o:quantity>-2</o:quantity>
        </o:CreateOrderRequest>
        """;

mockClient.sendRequest(withPayload(new StringSource(xml)))
          .andExpect(clientOrSenderFault());
```

This assumes `mockClient` was built from an `ApplicationContext` with matching endpoints, interceptors, and schemas rejecting the input. `clientOrSenderFault()` proves only the Fault code group—**it does not verify XSD-compliant `detail` or absence of leaked data**; add explicit XML response assertions.

### 12.5. Testing SOAP Clients Receiving Faults

A Spring-WS client using `WebServiceTemplate` receives `SoapFaultClientException` when the server emits a Fault under default handling. The client must:

- Read Fault code and detail **per contract**.
- Classify errors into actions: fix request, handle business conflict, block access, or retry conditionally.
- Never parse `faultstring` with regex to drive business decisions.
- Fall back safely when detail is missing, codes are unrecognized, SOAP versions differ, or non-SOAP responses arrive.
- Never log WS-Security SOAP Headers or sensitive response Bodies when catching exceptions.

A Fault that is **schema-valid yet carries an unrecognized error code** still needs a safe branch; never crash on a `switch` missing a default branch when the contract allows extensibility.

## 13. Negative and Regression Test Matrix

| Scenario | Fault and security expectation |
| --- | --- |
| Valid request | Success response, no Fault |
| Missing XSD-required field | `INVALID_REQUEST` or defined request Fault; endpoint not invoked |
| Wrong namespace or `xs:sequence` order | Caught by XSD validation; zero SAX parser traces leaked |
| Order missing for authorized caller | Contracted `ORDER_NOT_FOUND`; zero database details leaked |
| Caller lacks tenant permission | Existence-hiding error per authorization policy |
| Order in non-modifiable state | `ORDER_STATE_CONFLICT`; no unnecessary internal state exposed |
| SQL exception carrying query/connection string | Public `INTERNAL_ERROR`, zero raw exception text |
| Unexpected `NullPointerException` in endpoint | Safe fallback, stable error code |
| Response JAXB marshalling failure | Safe server-side Fault, zero class/package leaks |
| Unknown header with `mustUnderstand=true` | SOAP `MustUnderstand`, never silently ignored |
| Incompatible SOAP version | Version-matching protocol/Fault error, no HTML debug page |
| Invalid WS-Security signature | Security rejection, zero key/certificate/algorithm debug details |
| Untrusted TLS certificate | TLS failure; do not assume a SOAP Fault exists |
| Broken XSD schema import at server startup | Fail startup or clear internal config log; zero paths exposed to clients |
| Exception inside interceptor | Tested fallback/response; zero stack traces leaked |
| Proxy returns 502 or container returns 500 | No debug page exposing internal config |
| Fault detail has wrong QName or missing field | Contract test fails |
| Fault detail includes unexpected field | Schema/allowlist test fails |
| Newly added error code | Older clients fall back safely or versioning applied |
| Response includes correlation ID | Valid ID, not a credential, correlates in logs |
| Client retries side-effecting request | Idempotency/retry policy enforced |

Be sure to test **deliberate failures injected at every layer**: endpoint, OXM, XSD interceptor, security interceptor, message factory, and gateway. Teams that test only `OrderNotFoundException` miss the worst leaks—stack traces from unexpected crashes.

### 13.1. Compatibility Testing Across Contract Versions

When updating `ServiceError` XSD or error-code catalogs:

1. Preserve stable meanings for existing codes; never silently change what `INVALID_REQUEST` means.
2. Test SOAP clients generated from older WSDLs/XSDs against new details.
3. Verify namespace QNames, element ordering, and `minOccurs`.
4. Ensure clients have fallbacks for unrecognized codes if the contract permits extensions.
5. For breaking changes, version namespaces/WSDLs/endpoints per your integration strategy.

Never assume "only changing the error message" is harmless: partners may inspect error codes, QNames, detail types, or fault bindings.

## 14. When Faults Originate in Other Layers

**Not every error is decided by `SoapFaultMappingExceptionResolver`.** Flow overview:

```mermaid
flowchart TD
    A["SOAP client"] --> B{"TLS/HTTP received?"}
    B -->|No| C["Transport exception; may have no SOAP"]
    B -->|Yes| D{"SOAP parseable?"}
    D -->|No| E["Protocol Fault/HTTP error"]
    D -->|Yes| F{"Security/XSD passed?"}
    F -->|No| G["Security/validation Fault"]
    F -->|Yes| H["Endpoint"]
    H -->|Business exception| I["Application Fault resolver"]
    H -->|Unexpected exception| J["Safe fallback resolver"]
    G --> K["Verify zero info leakage"]
    I --> K
    J --> K
    E --> K
```

Because paths diverge, enforce two policy layers:

- **SOAP layer:** WSDL-compliant Fault codes/details and security policies once a SOAP message exists.
- **HTTP/gateway/servlet layer:** dedicated error handling for 404/413/502/TLS/proxies and pre-SOAP errors; zero debug pages, request dumps, or container stack traces.

Clients must separate **SOAP Faults** from **SOAP transport exceptions** and fall back cleanly on non-SOAP responses. Never try parsing an HTML error page as a SOAP Fault and call it a "server schema bug".

## 15. Operational Observability Without Leaking Secrets

Structure logging/tracing on the **minimum necessary data** principle:

| Log data | Log it? | Reason |
| --- | --- | --- |
| Server-issued / sanitized Correlation ID | Yes | Links request–Fault–downstream dependencies |
| Operation QName | Yes if non-sensitive | Identifies business path |
| Public error code | Yes | Tracks error rates |
| Timing, outcome, and dependency name | Bounded | Diagnoses latency and outages |
| Exception class and stack trace | Internally under access control | Supports root-cause investigation |
| Raw SOAP Body/Header | Not by default | May contain PII, tokens, signatures, transactions |
| SQL with parameter values | No, or only after strict redaction | Leaks data and internal schemas |
| Private keys / truststore passwords | Never | System secrets |
| Detailed certificate metadata | Only when strictly needed and controlled | Can reveal internal trust topology |

### 15.1. Preventing Log Injection

Even a correlation ID can come from a client. Unchecked values containing newlines, control characters, or injected JSON can corrupt logs. Enforce strict formats/lengths and use structured logging. Never put raw headers into unbounded-cardinality metric keys.

### 15.2. Metrics Grouped by Public Error Code

Useful metrics:

- SOAP Fault count by `publicErrorCode` and SOAP operation.
- Ratio of `Client/Sender` vs. `Server/Receiver`.
- XSD validation errors, WS-Security failures, and transport errors.
- P95/P99 operation latency; dependency timeout rate.
- `INTERNAL_ERROR` fallback spikes needing investigation.

Never use `correlationId`, `orderId`, or raw exception messages as metric labels—they cause high cardinality and data leakage.

## 16. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `faultstring = ex.getMessage()` | Leaks SQL/stacktrace/config | Use public message catalog |
| Serializing raw exception into `detail` | Internal details exposed in XML | Use XSD error DTO allowlist |
| Letting another default resolver emit raw messages | Unexpected errors leak | Audit resolver ordering and safe fallbacks |
| Using SOAP `Server` for all errors | Clients cannot separate input fixes from retries | Classify SOAP + application error codes |
| Returning `ORDER_NOT_FOUND` to unauthorized callers | Leaks resource existence | Enforce authorization-aware policies |
| Adding error codes without testing old clients | Breaks JAXB enum/codegen clients | Run compatibility tests and version properly |
| Testing only `faultcode`, skipping `detail` | Typed contract drifts | Add XSD/QName assertions on `detail` |
| Masking only in endpoint resolvers | Interceptors/gateways still leak debug info | Test every error layer independently |
| Parsing `faultstring` with regex | Fragile across languages and text edits | Use typed, stable error codes |
| Retrying every HTTP 500 / SOAP Server Fault | Creates duplicate orders/side effects | Enforce idempotency and retry policies |
| Logging tokens / SOAP headers | Exposes security credentials | Redact, structure logs, restrict access |
| Using raw XML parser errors as field paths | Exposes schemas/paths/inputs | Return only allowlisted public fields |

## 17. Self-Check Exercises

**Question 1.** A `SQLException` message contains `jdbc:postgresql://db.internal`. Should `exception.getMessage()` be used as `faultstring` for SOAP clients?

**Answer:** No. That is internal implementation detail. Return a public code such as `INTERNAL_ERROR`, a generic message, and a correlation ID; record the exception in controlled internal logs.

**Question 2.** Why does registering `SoapFaultMappingExceptionResolver` alone not prove the server emits XSD-valid `e:ServiceError`?

**Answer:** Default resolvers map only Fault code/reason; typed `detail` must be built via an extension or custom logic matching QName, ordering, and schema, and verified on the wire.

**Question 3.** The error XSD defines `code`, then `message`, then `correlationId`. Is a response swapping `message` and `code` valid?

**Answer:** No, if the schema uses `xs:sequence` in that order. Validate the `ServiceError` element against XSD in contract tests.

**Question 4.** Does a SOAP Fault with `faultcode=soap:Server` mean the client should retry immediately?

**Answer:** No. The operation may have committed before the response was lost later. Retries must rely on application error codes, idempotency, and agreed policies.

**Question 5.** A request has an invalid WS-Security signature while its XML matches the XSD. Should the server return `INVALID_REQUEST` naming the certificate alias in the Fault?

**Answer:** Never expose certificate/alias details. This is a security failure governed by security policy. XSD validity never replaces signature verification.

**Question 6.** Is a SOAP Fault required when a TLS handshake fails because the client does not trust the server certificate?

**Answer:** Not necessarily, and normally a SOAP Fault cannot even be sent since the TLS channel was never established. The client receives a transport/TLS exception and must handle it separately from SOAP Body Faults.

**Question 7.** Why might `ORDER_NOT_FOUND` be inappropriate for every caller?

**Answer:** It can leak whether a resource exists. Public granularity must respect access permissions and anti-enumeration policies.

**Question 8.** Why is a unit test asserting only `clientOrSenderFault()` insufficient?

**Answer:** It verifies only the SOAP Fault category. You must also check detail QName/XSD, application error code, safe message, absence of stack traces/secrets, and that the endpoint did not execute on invalid requests.

**Question 9.** If existing clients generate enums from XSD and the server adds `RATE_LIMITED`, what must be checked?

**Answer:** Older clients may fail to recognize the enum and hit parse errors. Run compatibility tests, verify fallbacks, or follow XSD/WSDL versioning.

**Question 10.** A SOAP response returns contract-compliant Fault detail, yet the HTTP gateway returns an HTML debug page on timeouts. Can you conclude internal information is fully masked?

**Answer:** No. Test and configure SOAP, servlet/container, and gateway/transport layers together, because pre-SOAP or out-of-dispatcher failures can still leak data.

## Takeaways

- **A SOAP Fault is an error-exchange contract, not a debug channel.** Never put `Throwable#getMessage()`, stack traces, SQL, tokens, certificates, or raw SOAP payloads into public responses.
- **Define typed Fault details in XSD/WSDL** with stable QNames and error codes; validate Fault codes, XML structure, namespaces, and consumer compatibility.
- **Classify errors by layer:** SOAP protocol, XSD, JAXB/OXM, business logic, WS-Security, TLS/HTTP, and system errors each require distinct handling.
- **Spring-WS exception resolvers need a safe fallback**, yet resolvers alone are not enough when errors arise pre-endpoint or in security, message factories, or gateways.
- **Correlation IDs link public Faults to internal logs** and are never credentials; logs and metrics also need redaction, data bounds, and access control.
- **A `Server` Fault never guarantees an operation did not run.** Clients must obey idempotency and retry policies, especially for side-effecting operations.
- **Test negative paths across every layer**, including detail XSD contracts, unexpected crashes, security failures, SOAP 1.1/1.2, client versions, and non-SOAP HTTP responses.
