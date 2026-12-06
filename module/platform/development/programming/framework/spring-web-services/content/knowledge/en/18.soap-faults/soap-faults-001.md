# SOAP Fault Structure in SOAP 1.1 and SOAP 1.2

When a SOAP service cannot process a message according to the contract, the appropriate error response is typically a **SOAP Fault**: a standard XML structure inside the `SOAP Body`. A SOAP Fault helps the sender distinguish between errors caused by the request message, errors at the receiver, mandatory Headers that were not understood, or SOAP version mismatches. Unlike a Java exception chain or a single HTTP status code, it is **part of the SOAP protocol** and has a different structure between **SOAP 1.1** and **SOAP 1.2**.

For example, a client calls `GetOrder` but sends an invalid `orderId`. The server can return a SOAP Fault with a fault code indicating an invalid request and a `detail` section containing the business code `INVALID_ORDER_ID`. When the database is down, the server can return a server-side fault group; when a mandatory `wsse:Security` Header is not processed properly, the Fault may belong to the security group or `MustUnderstand` according to the SOAP processing model. **Not every exception has the same root cause, and you should not return the same error message for every case.**

This lesson belongs to the **SOAP Fault** chapter of the **SPRING_WEB_SERVICES** module. In this module, we build **contract-first** SOAP services using XSD/WSDL, JAXB, and Spring-WS endpoints/clients, while also handling interceptors, XML security, WS-Security, certificates, and interoperability testing. This lesson focuses on **the standard Fault structure of both SOAP versions**, how to read Faults properly, how to describe errors with WSDL/XSD, and the implications when implementing Spring-WS.

## 1. What Is a SOAP Fault and Where Does It Live?

A typical SOAP message has an `Envelope`, an optional `Header`, and a `Body`. **A Fault is an element inside the Body**, not a custom Header or an `error` field in JSON.

~~~mermaid
flowchart TD
    A["SOAP Envelope"] --> H["SOAP Header<br/>metadata, WS-Security..."]
    A --> B["SOAP Body"]
    B --> C{"Processing result"}
    C -->|Success| R["Response payload<br/>GetOrderResponse"]
    C -->|Error| F["SOAP Fault<br/>fault code, reason, detail"]
~~~

In a typical request–response pattern, the response Body carries **either the success payload or a Fault**, never placing a successful `GetOrderResponse` alongside a `Fault` for the client to guess. A SOAP Fault is generated according to the **SOAP version of the message**, never mixing the two formats arbitrarily.

| Concept | Role | Automatically equivalent to a SOAP Fault? |
| --- | --- | --- |
| Java `Exception` | Represents an error in the program | **No**; requires a mapping mechanism |
| HTTP `400`, `500`, `502` | HTTP transport layer status | **No**; the body might not be SOAP |
| SOAP Fault | On-the-wire SOAP error structure | **Yes**; conforms to SOAP schema/processing model |
| WSDL `wsdl:fault` | Describes an operation fault at the contract level | Not a runtime-generated message |
| XSD element for fault detail | Data contract for error details | Does not decide the Fault Code on its own |
| `MessageContext` property `error` | Internal metadata for a single processing turn | **No**; the client does not automatically see the property |

**A SOAP error is not necessarily a business error.** It can also arise when a SOAP Header cannot be processed, the Envelope uses an unsupported version, or a SOAP security policy is violated. Conversely, a TLS handshake failure or a reverse proxy returning `502` can happen **before** Spring-WS even gets a chance to produce a SOAP Fault.

## 2. Two SOAP Namespaces to Distinguish Right Away

| Characteristic | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope Namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Root Fault | `soapenv:Fault` in Body | `env:Fault` in Body |
| Required Fault structure | `faultcode`, `faultstring` | `env:Code`, `env:Reason` |
| Expressing extended error codes | QName in `faultcode` or agreed detail structure | Nested `env:Subcode` |
| Multilingual reasons | `faultstring`, optionally with language info | `env:Reason` containing one or more `env:Text xml:lang` |
| Faulting node | `faultactor` (when applicable) | `env:Node` and `env:Role` |
| Application details | `detail` | `env:Detail` |

Do not just rename the XML prefix `soapenv` to `env` to switch versions. **The namespace URI changes, and the element names and relationships inside the Fault change as well.**

~~~xml
<!-- SOAP 1.1 -->
xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"

<!-- SOAP 1.2 -->
xmlns:env="http://www.w3.org/2003/05/soap-envelope"
~~~

**The prefix does not determine the version.** A SOAP Envelope using the prefix `s` is still SOAP 1.1 if the URI is the SOAP 1.1 namespace. Conversely, using the prefix `soapenv` with the SOAP 1.2 URI is still SOAP 1.2.

## 3. SOAP Fault Structure in SOAP 1.1

Example Fault for an order request with invalid data:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Invalid orderId</faultstring>
            <detail>
                <ord:InvalidOrderFault>
                    <ord:errorCode>INVALID_ORDER_ID</ord:errorCode>
                    <ord:message>Missing order ID</ord:message>
                </ord:InvalidOrderFault>
            </detail>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

In SOAP 1.1, `Fault` is an element in the SOAP 1.1 namespace, but **`faultcode`, `faultstring`, `faultactor`, and `detail` are unqualified child elements (no SOAP namespace)** in the standard syntax. This is an easy mistake to make when constructing XML manually.

### 3.1. The Four Main Elements

| SOAP 1.1 Component | Required? | Meaning |
| --- | --- | --- |
| `faultcode` | Yes | QName for **SOAP-layer error classification** |
| `faultstring` | Yes | Human-readable explanation, not a stable machine code |
| `faultactor` | Not in every case | URI identifying the SOAP node that caused the Fault; especially meaningful when passing through intermediaries |
| `detail` | Situational | Additional application data about Body processing errors; see SOAP 1.1 rules |

**Note that `faultcode` is a namespaced QName**, even though its enclosing tag is unnamespaced. The value `soapenv:Client` references the Envelope namespace. For an application-defined code, the QName prefix must be declared and the client's understanding of that code relies on agreement.

### 3.2. Standard SOAP 1.1 Fault Codes

| Standard Code | When to use |
| --- | --- |
| `VersionMismatch` | The SOAP node encountered an Envelope namespace not belonging to a supported version |
| `MustUnderstand` | A Header block targeted at that node had `mustUnderstand` set, but the node could not process it |
| `Client` | The request message was incomplete or invalid for processing; typically requires fixing the request |
| `Server` | The server could not process due to a receiver-side error/state, not necessarily due to a bad request |

For example, `soapenv:Client` **is not HTTP 400 written in XML**; it is a SOAP faultcode. The HTTP binding may use different status codes depending on the SOAP version and implementation. Do not use the `Client` name as a guarantee of whether an error should be retried: you must still evaluate the detail code, idempotency, and client policy.

### 3.3. `faultactor` Describes Where the Error Occurred

When a message passes through a SOAP intermediary, the node generating the Fault can declare a URI:

~~~xml
<faultactor>urn:example:gateway:validation</faultactor>
~~~

SOAP 1.1 specifies that this information is important when the faulting node is **not the ultimate destination** of the message. Do not put a random URL or internal IP into `faultactor` as debug data if the contract does not require it. This URI identifies **the node that raised the fault**, not necessarily a callable HTTP URL or an authenticated identity.

### 3.4. `detail` Is Not a Java Exception Container

`detail` is used to carry **application-specific** error information when processing the Body. SOAP 1.1 has rules on using `detail` for Body-related errors; Header processing error information is not necessarily described here. A contracted detail structure should contain a **stable error code** and minimal data for the client to handle:

~~~xml
<detail>
    <ord:OrderNotFoundFault xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-1024</ord:orderId>
        <ord:errorCode>ORDER_NOT_FOUND</ord:errorCode>
    </ord:OrderNotFoundFault>
</detail>
~~~

**Never return stack traces, SQL queries, internal hostnames, private keys, raw tokens, or certificate secrets** in `detail`. Security faults should not leak information that helps an attacker guess the truststore, accounts, or authentication policies.

## 4. SOAP Fault Structure in SOAP 1.2

SOAP 1.2 replaces the flat fields of SOAP 1.1 with a more structured model:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
                <env:Subcode>
                    <env:Value>ord:InvalidOrderId</env:Value>
                </env:Subcode>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="vi">
                    orderId không hợp lệ
                </env:Text>
                <env:Text xml:lang="en">
                    Invalid order ID
                </env:Text>
            </env:Reason>
            <env:Detail>
                <ord:InvalidOrderFault>
                    <ord:errorCode>INVALID_ORDER_ID</ord:errorCode>
                    <ord:message>Missing order ID</ord:message>
                </ord:InvalidOrderFault>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
~~~

In SOAP 1.2, `env:Code`, `env:Reason`, and `env:Detail` **all belong to the SOAP 1.2 namespace**. This is clearly different from the unnamespaced `faultcode`/`detail` child elements of SOAP 1.1.

### 4.1. Elements of `env:Fault`

| SOAP 1.2 Component | Required? | Meaning |
| --- | --- | --- |
| `env:Code` | Yes | Contains a required `env:Value` and an optional `env:Subcode` |
| `env:Reason` | Yes | One or more `env:Text` elements, each with `xml:lang` |
| `env:Node` | Optional | URI identifying the SOAP node that generated the Fault |
| `env:Role` | Optional | URI identifying the role the node was acting in when the Fault occurred |
| `env:Detail` | Optional | Additional application-directed information when processing the message |

The order of child elements of `env:Fault` per the SOAP 1.2 specification is **`Code` → `Reason` → `Node` → `Role` → `Detail`**, where optional elements may be omitted. Do not use the SOAP 1.1 element order when building a SOAP 1.2 Fault.

### 4.2. Standard Codes in SOAP 1.2

| `env:Value` | Meaning |
| --- | --- |
| `env:VersionMismatch` | The Envelope does not use a SOAP version supported by the node |
| `env:MustUnderstand` | The target node did not understand a mandatory Header block |
| `env:DataEncodingUnknown` | The SOAP node does not support a data encoding specified under the SOAP model |
| `env:Sender` | The message lacked sufficient information or had invalid information for processing |
| `env:Receiver` | Could not be processed due to reasons on the receiving node, often succeeding after the condition is resolved |

**Approximate equivalents:** SOAP 1.1 `Client` ↔ SOAP 1.2 `Sender`; SOAP 1.1 `Server` ↔ SOAP 1.2 `Receiver`. This is a **semantic classification equivalence**, not a mechanical name substitution in XML.

### 4.3. `env:Subcode` for Application Codes

An `env:Code` in SOAP 1.2 must have an `env:Value` containing the primary QName code. When finer classification is needed:

~~~xml
<env:Code xmlns:env="http://www.w3.org/2003/05/soap-envelope"
          xmlns:ord="urn:example:orders:v1">
    <env:Value>env:Sender</env:Value>
    <env:Subcode>
        <env:Value>ord:ValidationError</env:Value>
        <env:Subcode>
            <env:Value>ord:InvalidOrderId</env:Value>
        </env:Subcode>
    </env:Subcode>
</env:Code>
~~~

`env:Subcode` **can be nested across multiple levels**; each level carries only one `Value` and at most one nested `Subcode`. The QName values `ord:ValidationError` and `ord:InvalidOrderId` are illustrative application codes; they must be published/stabilized by contract rather than assumed to mirror Java exception names.

If an older client only inspects `env:Sender` and ignores Subcode, it can handle the error generically. If a client needs to handle `ord:InvalidOrderId`, the server must commit to that code and test interoperability. Do not use Subcode to hold free-form messages or exception stack traces.

### 4.4. `env:Reason` Supports Multiple Languages

~~~xml
<env:Reason xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    <env:Text xml:lang="vi">Đơn hàng không tồn tại</env:Text>
    <env:Text xml:lang="en">Order not found</env:Text>
</env:Reason>
~~~

Each `env:Text` requires `xml:lang` per the SOAP 1.2 structure, allowing messages to be provided in multiple languages. **`Reason` is a description for human readers**, not a stable classification protocol for clients. Clients should handle errors using `Code`/`Subcode` and the contracted `Detail` section, not by checking `reason.contains("not found")` or comparing localized strings.

### 4.5. `env:Node` and `env:Role` Are Different

~~~xml
<env:Node xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    urn:example:gateway:orders
</env:Node>
<env:Role xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    http://www.w3.org/2003/05/soap-envelope/role/next
</env:Role>
~~~

- **Node** identifies the **SOAP node** that generated the Fault.
- **Role** represents the **SOAP role** the node was performing when the error occurred.
- They are URIs within the processing model and do not themselves prove identity/certificates or access permissions.
- URIs should not contain sensitive internal details if responses leave toward partner networks.

### 4.6. `env:Detail` Has Its Own XML Structure

~~~xml
<env:Detail xmlns:env="http://www.w3.org/2003/05/soap-envelope"
            xmlns:ord="urn:example:orders:v1">
    <ord:OrderNotFoundFault>
        <ord:orderId>ORD-1024</ord:orderId>
        <ord:errorCode>ORDER_NOT_FOUND</ord:errorCode>
    </ord:OrderNotFoundFault>
</env:Detail>
~~~

This is the application-specific XML detail, not a dumping ground for every internal error. You can share the same **global XSD element** for fault detail data across SOAP 1.1 and SOAP 1.2, while **the SOAP wrapper element** differs: `detail` versus `env:Detail`.

## 5. Comparison Table Between SOAP 1.1 and SOAP 1.2

| What needs to be expressed | SOAP 1.1 | SOAP 1.2 | Key takeaway |
| --- | --- | --- | --- |
| Fault element | `soapenv:Fault` | `env:Fault` | Both sit in Body, but in different namespaces |
| Primary fault code | `faultcode` | `env:Code/env:Value` | Value is a QName |
| Structured subcode | No standard `Subcode` equivalent | Nestable `env:Subcode` | Use when a machine-readable taxonomy is needed |
| Request-caused error | `Client` | `Sender` | Do not automatically equate with HTTP 400 |
| Server-side error | `Server` | `Receiver` | Does not automatically dictate retry policy |
| Explanation | `faultstring` | `env:Reason/env:Text` | Do not parse to drive workflow |
| Originating node | `faultactor` | `env:Node` | Do not confuse with HTTPS endpoint address |
| Role on error | Expressed via SOAP processing/faultactor | `env:Role` | More explicit in SOAP 1.2 |
| Application details | `detail` | `env:Detail` | Detail elements defined by dedicated XSD |
| MustUnderstand | `soapenv:MustUnderstand` | `env:MustUnderstand` | Depends on node/role receiving the Header |
| VersionMismatch | `soapenv:VersionMismatch` | `env:VersionMismatch` | Wrong Envelope namespace |

Two things to keep in mind when writing code or tests:

1. **Do not try to convert SOAP 1.1 to SOAP 1.2 via string replace.** You must use the appropriate SOAP message factory/binding, XML namespaces, and Fault model for each version.
2. **Do not confuse protocol errors with business errors.** Both can be represented as a SOAP Fault, but their classification codes, XSD details, security posture, and client reactions must differ.

## 6. SOAP Faults in Real-World Scenarios

Examples of what a `GetOrder` SOAP service may encounter:

| Scenario | Usually appropriate classification | What to watch out for |
| --- | --- | --- |
| Request violates XSD, missing `orderId` | SOAP 1.1 `Client` or SOAP 1.2 `Sender` | Schema validation must actually be enabled |
| `orderId` is well-formed but does not exist | Contracted Business Fault; Sender/Client group if policy chooses | Do not leak orders belonging to another tenant |
| Client sends unsupported SOAP version | `VersionMismatch` | Parser/transport must be able to return an appropriate Fault |
| `mustUnderstand` Header targeted at node is unhandled | `MustUnderstand` | Consider actor/role; not every unknown Header is an error |
| Invalid SOAP security signature/token | Security Fault per WS-Security policy | Do not leak key/truststore details |
| Database unavailable | SOAP 1.1 `Server` or SOAP 1.2 `Receiver` | Do not assume retry is safe for operations with side effects |
| JAXB response marshalling missing required element | Server/response contract error | Validate outbound; do not return schema-invalid responses |
| Proxy returns 502, TLS handshake fails | **Not necessarily a SOAP Fault** | Distinguish gateway/transport from SOAP runtime |

A business mapping such as `ORDER_NOT_FOUND` should be defined once in the **contract**, then used consistently across SOAP 1.1/1.2. Do not let Java exception names or the language of `faultstring` become your public API.

## 7. Defining Fault Detail with XSD: The Data Contract for Errors

In **contract-first** design, an application can define a **global element** for error details so clients can generate JAXB classes or corresponding data types.

Illustrative XSD:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:complexType name="OrderNotFoundFaultType">
        <xs:sequence>
            <xs:element name="errorCode" type="xs:string"/>
            <xs:element name="orderId" type="xs:string"
                        minOccurs="0"/>
            <xs:element name="correlationId" type="xs:string"
                        minOccurs="0"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="OrderNotFoundFault"
                type="ord:OrderNotFoundFaultType"/>
</xs:schema>
~~~

With SOAP 1.1, this data can live inside:

~~~xml
<detail>
    <ord:OrderNotFoundFault xmlns:ord="urn:example:orders:v1">
        <ord:errorCode>ORDER_NOT_FOUND</ord:errorCode>
        <ord:orderId>ORD-1024</ord:orderId>
        <ord:correlationId>req-8f21</ord:correlationId>
    </ord:OrderNotFoundFault>
</detail>
~~~

With SOAP 1.2, the same XML element sits inside `env:Detail`. In both cases, **child element order** inside `ord:OrderNotFoundFault` must match `xs:sequence`, and the `QName` of each child must match the `urn:example:orders:v1` namespace.

### Use `detail` for Machines, `Reason`/`faultstring` for Humans

| Data | Recommendation |
| --- | --- |
| `errorCode` | Stable, documented, language-independent |
| `correlationId` | Can be used for log correlation; verify source and avoid leaking sensitive identifiers |
| `orderId` | Only return when the caller is authorized to know that identifier |
| `faultstring` / `Reason` | Short, clear text; can be localized and updated |
| `stackTrace` | **Never return** in public SOAP Faults |
| Certificate/trust/token details | **Never return** in security faults |

**Note on authorization errors:** `OrderNotFoundFault` may reveal whether a specific order exists or not. For callers not authorized to view a resource, many systems choose a generic error code to avoid leaking internal state.

## 8. Describing Operation Faults in WSDL 1.1

XSD defines the error detail, but **WSDL** declares which operation can advertise that fault. The abbreviated snippets below are **fragments** of a full document/literal WSDL, not a complete WSDL file.

~~~xml
<!-- Assumes definitions declares wsdl, soap, ord, and tns. -->
<wsdl:message name="OrderNotFoundFaultMessage">
    <wsdl:part name="fault"
               element="ord:OrderNotFoundFault"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
        <wsdl:fault name="OrderNotFoundFault"
                    message="tns:OrderNotFoundFaultMessage"/>
    </wsdl:operation>
</wsdl:portType>
~~~

And in the SOAP 1.1 binding of the same operation:

~~~xml
<!-- wsdl:binding excerpt; omits full binding/service sections. -->
<wsdl:operation name="GetOrder">
    <soap:operation soapAction="urn:example:orders:GetOrder"/>
    <wsdl:input>
        <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
        <soap:body use="literal"/>
    </wsdl:output>
    <wsdl:fault name="OrderNotFoundFault">
        <soap:fault name="OrderNotFoundFault"
                    use="literal"/>
    </wsdl:fault>
</wsdl:operation>
~~~

To actually publish it, the WSDL also needs `definitions`, namespace imports, input/output messages, binding/port/service, `soap:address`, and resolvable schema dependencies. SOAP 1.2 in WSDL 1.1 typically uses different binding extensions (such as the SOAP 1.2 WSDL binding namespace) rather than **just** swapping the `SOAP Envelope namespace` in the SOAP 1.1 example.

### Important Limitations of WSDL Faults

- `wsdl:fault` describes errors **published in the contract**, usually so clients can generate appropriate exception/binding types.
- Protocol-level SOAP errors such as `VersionMismatch`, `MustUnderstand`, or security errors can happen **without being modeled as individual business `wsdl:fault` entries**.
- Each Fault detail element should have a **global XSD element** and a QName referenceable under the chosen binding.
- WSDL does not automatically turn a Java exception into a SOAP Fault; the server needs an **exception resolver** and logic to populate the detail.
- When adding/removing/changing Fault details, you must test clients generated from older WSDLs, as changing error types can be a **breaking change**.

## 9. Where Does Spring-WS Create SOAP Faults?

In Spring-WS, the high-level error-handling flow looks like this:

~~~mermaid
flowchart TD
    A["SOAP request"] --> B["Transport / SOAP parsing"]
    B --> C["Endpoint mapping + interceptors"]
    C --> D["JAXB / endpoint / domain service"]
    D --> E{"Result"}
    E -->|OK| F["SOAP success response"]
    E -->|Exception| G["EndpointExceptionResolver<br/>exception mapping"]
    G --> H["SoapFault in response Body"]
    C -->|"Security / schema fault"| H
    H --> I["Version-specific SOAP response"]
    B -.->|"Error before SOAP processing"| J["HTTP / gateway error<br/>may have no SOAP Fault"]
~~~

This diagram illustrates responsibilities; it **does not claim** that every security/parser/transport error passes through the exact same `EndpointExceptionResolver`. Errors may be handled by a validator, security interceptor, or another layer before the endpoint executes.

Several relevant Spring-WS components:

| Component | Purpose |
| --- | --- |
| `@SoapFault` | Statically declares a mapping from an exception type to Fault code/reason via annotation |
| `SoapFaultAnnotationExceptionResolver` | Reads `@SoapFault` annotations to produce a SOAP Fault |
| `SoapFaultMappingExceptionResolver` | Maps exception classes to fault definitions via configuration |
| `SoapFaultDefinition` | Holds fault code, fault string/reason, and locale of a Fault definition |
| `SoapFault` / `SoapFaultDetail` | Abstractions for working with Faults in a SOAP message |
| `PayloadValidatingInterceptor` | Validates payloads against XSD at the configured point |
| `Wss4jSecurityInterceptor` | Enforces WS-Security policies according to configuration |

**Important:** These mappings depend on the Spring-WS version, SOAP version, and resolver/interceptor ordering. If multiple resolvers apply, deliberately define their order and use integration tests to verify the actual Fault emitted.

### 9.1. Declaring Exceptions with `@SoapFault`

Example for a **SOAP 1.1** service:

~~~java
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid request")
public class InvalidOrderRequestException extends RuntimeException {
    public InvalidOrderRequestException(String message) {
        super(message);
    }
}
~~~

When the corresponding resolver is registered and selects this exception, the application can return a Fault with the `Client` classification and the declared reason. **This is a static mapping**: `faultStringOrReason` does not automatically pull dynamic content from `ex.getMessage()`. Do not send internal exception messages to clients through arbitrary string concatenation.

For SOAP 1.2, the corresponding classifications are typically **`Sender`/`Receiver`**; annotation/resolver configurations must match the SOAP version rather than assuming `Client` and `Sender` share the same QName. Confirm the mapping against your project's runtime and version.

### 9.2. Mapping Exceptions via `SoapFaultMappingExceptionResolver`

Configuration example for a **SOAP 1.1** environment:

~~~java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class SoapFaultResolverConfig {
    @Bean
    public SoapFaultMappingExceptionResolver soapFaultResolver() {
        SoapFaultMappingExceptionResolver resolver =
                new SoapFaultMappingExceptionResolver();

        Properties mappings = new Properties();
        mappings.setProperty(
                InvalidOrderRequestException.class.getName(),
                "CLIENT,Invalid request");
        mappings.setProperty(
                OrderNotFoundException.class.getName(),
                "CLIENT,Order not found");
        resolver.setExceptionMappings(mappings);

        SoapFaultDefinition fallback = new SoapFaultDefinition();
        fallback.setFaultCode(SoapFaultDefinition.SERVER);
        fallback.setFaultStringOrReason("Service temporarily unavailable");
        resolver.setDefaultFault(fallback);
        resolver.setOrder(1);
        return resolver;
    }
}
~~~

This example assumes `InvalidOrderRequestException` and `OrderNotFoundException` are application-defined exception types, and no higher-priority resolver alters the outcome. Mapping strings like `CLIENT,reason` must be checked against the syntax supported by your Spring-WS version; a `Client` mapping on SOAP 1.1 must not be copied verbatim to SOAP 1.2 without verification.

**The resolver does not automatically generate typed Fault detail from exception names.** If the WSDL publishes `OrderNotFoundFault` with `errorCode`/`orderId` fields, you must configure or customize logic to produce **XSD-compliant XML detail**. Never rely solely on `faultstring` and claim the typed fault contract is fulfilled.

### 9.3. Creating Controlled Fault Details

An implementation can use `SoapFault` and `SoapFaultDetail` from the framework-created SOAP response to append detail elements. Structurally:

~~~text
Classified Java exception
  ↓
Exception resolver selects SOAP Fault Code/Reason
  ↓
SoapFaultDetail populated according to XSD
  ↓
SOAP 1.1: <detail> ... </detail>
SOAP 1.2: <env:Detail> ... </env:Detail>
  ↓
Client reads detail QName and business code
~~~

Detail-populating logic can live in a custom exception resolver or extension point supported by your Spring-WS version. When using JAXB, marshal the **global element** `ord:OrderNotFoundFault` into the appropriate detail container; do not marshal an **entire Envelope** or manually nest a `Fault` inside a `Fault`.

Separate **machine-readable error codes** from **Reason/faultstring text**. Avoid exposing `Exception.toString()`, raw SQL, or third-party library messages to clients.

## 10. How Does a Spring-WS Client Read a SOAP Fault?

When the server returns a SOAP Fault, `WebServiceTemplate` has a mechanism to detect and handle the Fault. Under common default configurations, errors from SOAP responses can be represented as exceptions in the `WebServiceFaultException` family, specifically `SoapFaultClientException`.

Example of reading the code and reason (illustrative snippet for a client with a configured `WebServiceTemplate`):

~~~java
import org.springframework.ws.soap.client.SoapFaultClientException;

try {
    GetOrderResponse result = (GetOrderResponse)
            webServiceTemplate.marshalSendAndReceive(request);
    // Handle success.
} catch (SoapFaultClientException ex) {
    var faultCode = ex.getFaultCode();
    String reason = ex.getFaultStringOrReason();

    // Write sanitized logs, classify by SOAP version and contract.
    // Do not retry blindly just because Server/Receiver code appears.
    handleSoapFault(faultCode, reason);
}
~~~

This is an example of **reading basic information**, assuming a custom `handleSoapFault` method and a client configured with the proper JAXB root binding. For typed Fault details, the client may need logic to unmarshal `SoapFaultDetail` into generated JAXB types, or use another tool's client/proxy binding that generates dedicated exceptions.

### Do Not Use `faultstring` Text to Drive Business Logic

**Avoid:**

~~~java
if (reason.contains("not found")) {
    // Decide to recreate the order...
}
~~~

Because `Reason` can change language or phrasing, `faultstring` is not a stable code. Use the QName of `Code`/`Subcode`, the QName of the detail element, and `errorCode` inside the contracted XSD fault detail.

### Handling Transport Errors Separately

A client may encounter:

- Failed TLS/mTLS connections.
- Timeouts, dropped connections, or proxies returning 502/504.
- HTTP responses not containing a valid SOAP Envelope.
- SOAP Envelopes of the wrong version.
- Standard SOAP Faults from a partner.

These scenarios do not share the same exception type, do not expose the same readable data, and should not share a single retry rule. An HTTP 502 from a gateway **does not automatically become a `SoapFaultClientException`**.

## 11. HTTP Status and SOAP Fault: Two Related Layers That Are Not Identical

With SOAP over HTTP, both the HTTP status and the SOAP Envelope matter.

| Scenario | Key point |
| --- | --- |
| SOAP 1.1 handling SOAP error over HTTP | SOAP 1.1 HTTP binding specifies returning HTTP **500** with a SOAP Fault when a SOAP error occurs during request processing |
| SOAP 1.2 handling Fault over HTTP | SOAP 1.2 HTTP binding maps statuses by fault type, commonly distinguishing groups such as `Sender`/`Receiver`; verify against the specific binding |
| Gateway/proxy `502`/`504` | No guarantee of a valid SOAP Fault |
| Client receives unexpected HTTP status | May be caused by SOAP version/binding, proxy rewrites, container, or security filter |
| SOAP Fault contains `Client`/`Sender` code | Does not mean it always corresponds to HTTP 400 in every environment |

Do not design a client that merely checks `status >= 400` and ignores the SOAP Body; nor design a client that ignores HTTP errors if the SOAP parser cannot read the content. For enterprise integrations, you must test **actual responses through the gateway**, including `Content-Type`, HTTP status, Envelope namespace, and Fault detail.

### SOAP 1.1 and SOAP 1.2 Have Different Content-Types

A SOAP 1.1 request/response over HTTP typically uses `text/xml` and a `SOAPAction` header per its binding; the SOAP 1.2 HTTP binding typically uses `application/soap+xml`, which may carry an `action` parameter.

**Do not switch from 1.1 to 1.2 merely by changing the Content-Type** while ignoring the Envelope version, WSDL binding, Fault model, and client message factory. A Content-Type/Envelope mismatch can fail **even before reaching the endpoint**.

## 12. SOAP Faults, Interceptors, and Security Check Order

In a contract-first service with WS-Security, errors can occur before the `@Endpoint` method is invoked:

~~~mermaid
flowchart TD
    A["SOAP request"] --> B["Transport / TLS / XML parser"]
    B --> C["SOAP security<br/>signature, token, decrypt"]
    C --> D["XSD validation / JAXB"]
    D --> E["@Endpoint / business service"]
    E --> F["SOAP success response"]
    B -.->|Error| G["Transport error<br/>or SOAP Fault if context exists"]
    C -.->|Error| H["Security Fault per policy"]
    D -.->|Error| I["Schema / data Fault"]
    E -.->|Error| J["Business / server Fault"]
    H --> K["SOAP response generated if possible"]
    I --> K
    J --> K
~~~

This diagram shows **the flow of responsibilities**, not a guarantee of the exact interceptor ordering in every project. Spring-WS may need to route to the endpoint to determine the interceptor chain; the XML parser must run before the security engine can read Headers; decryption/verification follow the configured policy order.

Key principles:

1. **Invalid signatures must be rejected before business side effects.** Never write an order to the database and then return a security Fault.
2. **Do not expose internal details in security Faults.** Overly specific reasons can leak certificate trust details, accounts, or algorithms.
3. **Do not use `faultstring` as a substitute for security auditing.** Internal audit logs require sanitized details such as correlation ID, failed policy type, and timestamp.
4. **Do not relax XML parser protections to read Faults or requests.** Both clients and servers must harden XML parsers against untrusted input.
5. **Do not treat `mustUnderstand` as authentication.** It is part of the SOAP processing model, not proof of a valid token or signature.

### When a Header Is Not Understood

A SOAP Header can contain `mustUnderstand` and `actor` (SOAP 1.1) or `role` (SOAP 1.2). If a Header block **is targeted at the current SOAP node** and marked mandatory, yet the node cannot process it, `MustUnderstand` is the appropriate fault classification. An unknown Header **not targeted at this node** does not automatically trigger a `MustUnderstand` Fault at that node.

For `wsse:Security`, both the Header model and WS-Security policy must be handled properly. A request with an invalid Security Header may produce a Fault from the security stack; not every such failure is represented by the same `MustUnderstand` code.

## 13. Versioning Rules and Fault Compatibility

Changing Faults can break clients even when the request/response "happy path" does not change.

| Change | Risk | How to manage |
| --- | --- | --- |
| Switching SOAP 1.1 to 1.2 | Every Fault element name and binding changes | Explicit version/binding; test clients generated from WSDL |
| Moving `ord:OrderNotFoundFault` to a new namespace | Detail QName changes; JAXB/clients may fail to recognize it | XSD/WSDL versioning policy |
| Removing the `errorCode` field | Clients can no longer classify the error | Preserve contract or release a new version |
| Changing `ORDER_NOT_FOUND` to arbitrary text | Client logic relying on stable codes breaks | Documented error codes and regression tests |
| Changing only `faultstring` or Reason language | Clients doing string matching may break | Instruct clients to use machine codes/detail |
| Adding a new SOAP 1.2 Subcode | Strict clients may require updates | Publish error taxonomy and sensible fallbacks |
| Returning a new stack trace in `Detail` | Security leak and implementation exposure | Sanitize details; expose public fields only |
| Changing HTTP status mapping | HTTP clients/gateways may behave differently | Test bindings through the actual proxy |

For operations with **side effects** (such as `PlaceOrder`), a `Receiver`/`Server` Fault is not enough to tell whether the server already persisted data. Clients should use an **idempotency key**, correlation ID, status query, or defined business confirmation mechanism instead of retrying indefinitely.

## 14. Testing SOAP Faults with Spring-WS

Do not just test that `OrderService` throws an exception, because that **does not prove** Spring-WS generates a Fault with the right QName, version, and Detail. You must test against **actual SOAP messages**.

### 14.1. Server-Side Testing with `MockWebServiceClient`

With a Spring test application context containing the endpoint and exception resolver:

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.serverOrReceiverFault;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

String requestXml = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-1024</ord:orderId>
    </ord:GetOrderRequest>
    """;

MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(withPayload(new StringSource(requestXml)))
      .andExpect(serverOrReceiverFault());
~~~

This is an **illustrative example** for a case where a service stub/fixture throws a server-side error. Specific matcher methods and overloads may depend on the Spring-WS Test version; verify the API against your project dependencies. Java text blocks require Java 15+. For `Client/Sender` input errors, choose the corresponding matcher instead of asserting every exception is a server fault.

When verifying **Fault detail**, add namespace-aware assertions on the SOAP Body and the XML detail section rather than merely checking that a Fault exists. A Fault with the right `Code` but missing `ord:OrderNotFoundFault` still violates the WSDL contract.

### 14.2. Mandatory Test Matrix

| Category | Input/condition | Expectation |
| --- | --- | --- |
| SOAP 1.1 invalid input | Missing `orderId`, validation enabled | `faultcode` in appropriate fault group; `faultstring` and detail match contract |
| SOAP 1.2 invalid input | Same request, SOAP 1.2 binding | `env:Code/env:Value` is `env:Sender`; `Reason` contains `Text xml:lang` |
| Order not found | `ORD-1024` cannot be found | Detail QName `ord:OrderNotFoundFault`, stable `errorCode` |
| System error | DB unavailable | Server/Receiver Fault; no stack trace leaked |
| SOAP version mismatch | 1.2 Envelope sent to 1.1-only stack | Version error handled per SOAP stack capabilities |
| MustUnderstand | Mandatory header targeted at node not understood | MustUnderstand Fault per version |
| WS-Security | Invalid signature/token/timestamp | Rejected, business logic not invoked, Fault per security policy |
| Unauthorized | Caller not permitted to view order | Standardized Fault, no cross-tenant data leaked |
| HTTP proxy error | Gateway returns 502 | Client does not assume a SOAP Fault is present |
| Localized Reason | SOAP 1.2 `vi` and `en` | Client does not rely on prose wording |
| Schema-invalid detail | Missing `errorCode`/wrong namespace | Tests reject or flag non-contract response |
| Compatibility | Java/.NET/ESB using published WSDL | Reads Fault code and typed detail identically |

### 14.3. Testing SOAP Clients with `MockWebServiceServer`

`MockWebServiceServer` is suited for testing the `WebServiceTemplate` client side: the client sends valid XML, receives a SOAP Fault from a fixture, and classifies the exception. Separately test:

- Valid SOAP Faults in SOAP 1.1/1.2.
- Typed detail `OrderNotFoundFault` matching the published QName.
- HTTP transport errors that are not SOAP Faults.
- Faults without detail or with unrecognized detail: client handles safe fallback.
- Retry/idempotency when the operation may already have caused side effects.

**Do not confuse the two tools:** `MockWebServiceClient` tests server endpoints; `MockWebServiceServer` tests the SOAP client side. Neither replaces real testing through proxies/TLS, certificates, and WS-Security policies.

## 15. Troubleshooting When Clients Say They "Don't Understand the Fault"

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Client cannot parse Fault | SOAP 1.1/1.2 namespaces or structures mixed | Compare Envelope/Fault child QNames |
| Server returns `<faultcode>` in SOAP 1.2 | Used 1.1 schema for SOAP 1.2 | Must use `env:Code/env:Value` |
| Server returns `<env:Detail>` in SOAP 1.1 | Used SOAP 1.2 wrapper in wrong version | SOAP 1.1 uses unnamespaced `detail` |
| Client reports Fault has no code | Missing `faultcode` or `env:Code`, SOAP Body not valid SOAP | Validate SOAP structure |
| Client cannot read typed detail | Wrong QName, field order, namespace, or WSDL part | Compare global XSD element + actual XML |
| Server returns localized Reason and client fails to classify | Client matches `faultstring` instead of machine code | Use Code/Subcode/errorCode |
| Fault contains stack trace | Resolver exposes internals | Sanitize messages, customize exception mapping |
| Received HTTP 502 with no Fault | Proxy/gateway failed before backend generated SOAP response | Inspect HTTP and gateway logs |
| Fault reports MustUnderstand despite Header present | Target SOAP node did not process mandatory header | Check actor/role, mustUnderstand, interceptors |
| SOAP Fault emitted but client times out | Connection/transport failed after response creation | Check transport logs, idempotency/status |
| XSD request valid yet security Fault returned | Invalid signature/identity/timestamp | Review policy and sanitized audit logs |
| Fault has right code but missing response header | Exception occurred before Header-adding interceptor | Check error/response lifecycle branch |

### Root-Cause Triage Flow

~~~mermaid
flowchart TD
    A["Client receives error"] --> B{"HTTP response present?"}
    B -->|No| C["TLS / timeout / network"]
    B -->|Yes| D{"Body has valid SOAP Envelope?"}
    D -->|No| E["Proxy / HTTP error / Content-Type"]
    D -->|Yes| F{"SOAP version matches binding?"}
    F -->|No| G["Message factory / WSDL binding"]
    F -->|Yes| H{"SOAP Body contains Fault?"}
    H -->|No| I["Check normal response / transport"]
    H -->|Yes| J{"Code and Reason structurally valid?"}
    J -->|No| K["Fix Fault serializer/mapper"]
    J -->|Yes| L{"Detail QName and XSD correct?"}
    L -->|No| M["Fix typed Fault contract"]
    L -->|Yes| N["Check client/fallback/retry policy"]
~~~

When troubleshooting, log **the Fault QName**, SOAP version, machine error code, sanitized correlation ID, and HTTP status. Never dump entire security Headers, private keys, sensitive certificates, or raw payloads containing PII.

## 16. Mistakes to Avoid

1. **Throwing a Java exception and expecting the client to read it as a SOAP Fault.** You must have an exception resolver/SOAP stack producing a properly formatted Fault.
2. **Treating HTTP 500 as sufficient.** SOAP clients need a protocol-compliant SOAP Body to interpret the error; a proxy-generated HTTP 500 may contain no Fault.
3. **Mixing SOAP 1.1 and 1.2 elements.** `faultstring` does not replace `env:Reason`; `detail` is not `env:Detail`.
4. **Using `faultstring` as a stable error code.** Text can be localized or reworded.
5. **Exposing stack traces and SQL in `detail`.** Only include safe, useful data per the XSD/WSDL.
6. **Assuming every error is `Client/Sender`.** Database or response marshalling failures require a different classification.
7. **Assuming SOAP 1.2 Subcodes are auto-generated from exception classes.** You must publish the taxonomy and configure Subcode creation.
8. **Treating `MustUnderstand` as a business field error.** It relates to SOAP Header targeting/processing.
9. **Enabling XSD validation and assuming all Fault details are automatically schema-valid.** You must test and, if needed, validate outbound XML details separately.
10. **Retrying `Receiver/Server` Faults indefinitely.** You must know whether side effects occurred and whether an idempotency policy exists.
11. **Handling security Faults like ordinary input errors.** Never skip token/signature verification or return excessive details about security internals.
12. **Testing only Java methods without testing SOAP XML.** The real contract lies in QNames, bindings, and on-the-wire messages.

## 17. Self-Assessment Exercises

### Exercise A — Reading SOAP 1.1 Structure

Given a SOAP 1.1 `Fault` with `faultcode=soapenv:Client`, `faultstring="Order not found"`, and `detail` containing `ord:OrderNotFoundFault`. Identify the namespace of each element, the QName of `faultcode`, and the data segment the client should use to classify the error.

### Exercise B — Converting to SOAP 1.2 Structure

Starting from the SOAP 1.1 Fault in Exercise A, design a SOAP 1.2 Fault:

- `env:Code/env:Value=env:Sender`.
- `env:Subcode/env:Value=ord:OrderNotFound`.
- `env:Reason` containing Vietnamese and English `Text` entries with `xml:lang`.
- `env:Detail` keeping `ord:OrderNotFoundFault` per the XSD.

Explain why you cannot simply replace `soapenv` with `env`.

### Exercise C — Defining a Typed Fault in WSDL

Write `wsdl:message` and `wsdl:fault` for `OrderNotFoundFault`, referencing a global XSD element. Create a SOAP 1.1 binding fault with `use="literal"` and explain how a client generated from the WSDL can generate the error's data type.

### Exercise D — Configuring Spring-WS

Create a `@SoapFault` exception for invalid requests and a `SoapFaultMappingExceptionResolver` with a server error fallback. Test with `MockWebServiceClient` to verify that the actual Fault code matches the SOAP version used. When dynamic `Detail` is required, design a custom exception resolver/binding rather than returning `ex.getMessage()`.

### Exercise E — Security and Transport Errors

Compare three cases: a SOAP Header with `mustUnderstand` not processed by the target node; an invalid WS-Security signature; and a failed TLS handshake. Which cases can produce a SOAP Fault, and which case never reaches Spring-WS SOAP processing?

### Exercise F — Interoperability and Retry

Suppose a SOAP `PlaceOrder` call times out after the server may have already persisted the order. Explain why seeing only a `Receiver` Fault or a transport error is insufficient to decide on a retry. Propose an idempotency key, status query, and how the client should distinguish safe errors.

## 18. Checklist When Publishing SOAP Faults

| Item | Completion criteria |
| --- | --- |
| **Version** | SOAP 1.1 and/or SOAP 1.2 explicitly decided in WSDL/binding |
| **Fault structure** | SOAP 1.1 has `faultcode`/`faultstring`; SOAP 1.2 has `Code`/`Reason` |
| **QName** | Standard fault codes, Subcodes, and detail elements have accurate namespaces |
| **Detail** | Typed XML detail per XSD, leaking no stack traces/secrets |
| **WSDL** | `wsdl:fault`/`soap:fault` included when publishing business errors |
| **Spring-WS** | Exception resolvers/annotations/interceptors configured and tested |
| **Validation** | Requests and responses adhere to contract; Fault detail schema-checked as needed |
| **Security** | WS-Security faults do not leak certificates/tokens/secrets; verification never bypassed |
| **HTTP** | Status + Content-Type + SOAP Body verified through actual proxy |
| **Client** | Classifies via QName/errorCode, never parsing `faultstring`/`Reason` |
| **Retry** | Idempotency and recovery rules defined for operations with side effects |
| **Interoperability** | Tested across Java/.NET/ESB, SOAP 1.1/1.2, typed detail, and transport errors |

**Conclusion:** A **SOAP Fault** is the standard error element inside the **SOAP Body**, but **SOAP 1.1 and SOAP 1.2 structures are not identical**. SOAP 1.1 uses `faultcode`, `faultstring`, `faultactor`, and `detail`; SOAP 1.2 uses `Code` (optionally with `Subcode`), `Reason`, `Node`, `Role`, and `Detail`. In **contract-first** **SPRING_WEB_SERVICES** services, publish business errors via XSD/WSDL, configure Spring-WS resolvers/interceptors to generate version-accurate Faults, avoid exposing sensitive information, and test both SOAP responses and HTTP/WS-Security behavior with independent clients. **Machine-readable error codes and contracted detail payloads are the foundation for reliable automated handling**, while `faultstring`/`Reason` helps humans understand incidents.
