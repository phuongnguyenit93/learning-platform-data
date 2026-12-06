# Client, Server, Sender, Receiver, and Fault Root-Cause Classification

In a **contract-first** SOAP service built with Spring Web Services (Spring-WS), a failed call is more than a Java exception or an HTTP status code. At the protocol layer, SOAP defines a **SOAP Fault** to describe unsuccessful message processing. When clients and servers use different SOAP versions, the fault code names also differ: SOAP 1.1 uses **`Client` / `Server`**, whereas SOAP 1.2 uses **`Sender` / `Receiver`**.

This lesson belongs to the **SOAP Fault** chapter in the `SPRING_WEB_SERVICES` module. The focus is on distinguishing the meanings of these fault codes, identifying **root causes** across XML/XSD/WSDL, JAXB/OXM, endpoints, interceptors, WS-Security, certificates, and infrastructure, and mapping errors into contract-compliant Faults that are safe and straightforward for enterprise SOAP clients to process.

> **Practical rule:** A Fault code should reflect **the party that needs to fix the root cause**, not simply the side that threw the exception. An `UnmarshallingFailureException` is not automatically `Client`, and a business error such as "order not found" is not necessarily a server error.

## 1. What Is a SOAP Fault? How Does It Differ from HTTP Errors and Java Exceptions?

A SOAP message has an `Envelope` containing an optional `Header` and a `Body`. When a protocol-level processing error occurs, the `Body` can hold a **`Fault`** instead of a normal business response.

```mermaid
flowchart TD
    A["SOAP client sends HTTP request"] --> B["Transport / TLS / Servlet"]
    B --> C["SOAP parser, Header, Body"]
    C --> D["Interceptors: security and XSD validation"]
    D --> E["Endpoint / application service"]
    E --> F{"Processing result"}
    F -->|"Success"| G["SOAP Body: business response"]
    F -->|"Error expressible in SOAP"| H["SOAP Body: Fault"]
    B -. "Cannot create/read SOAP message" .-> I["May result in HTTP/transport error only"]
    C -. "VersionMismatch / MustUnderstand" .-> H
    D -. "Schema or security fault" .-> H
    G --> J["SOAP client"]
    H --> J
    I --> J
```

Three concepts need to be clearly separated:

| Concept | Example | Role |
| --- | --- | --- |
| **Java exception** | `InvalidOrderException`, `SAXParseException` | Internal runtime error signal; not a contract format |
| **SOAP Fault** | `soap:Client`, `env:Sender`, with reason/detail | On-the-wire SOAP error message with version-specific semantics |
| **HTTP/transport status** | HTTP 400, 500, timeout, TLS failure | Result at the HTTP/connection layer; insufficient to replace Fault content |

A request can receive HTTP 500 **along with a valid SOAP Fault**, whereas a timeout or TLS handshake failure can leave **no SOAP Envelope at all** for the client to read. Therefore, HTTP status alone cannot tell you what kind of failure occurred.

**Contract-first** means XSD/WSDL defines requests, responses, and published business faults, while standard SOAP Fault codes describe error categories at the SOAP layer. Reliable integration requires keeping these two layers consistent and never exposing Java stack traces to partners.

## 2. SOAP 1.1: `Client` and `Server`

SOAP 1.1 uses the Envelope namespace:

```text
http://schemas.xmlsoap.org/soap/envelope/
```

A SOAP Fault contains the classic elements:

- `faultcode`: QName error code, e.g., `soap:Client`.
- `faultstring`: human-readable explanation of the error.
- `faultactor`: processing component associated with the fault; optional and context-dependent.
- `detail`: detailed information about errors related to processing the Body, used when appropriate.

### 2.1. `soap:Client`

Used when the incoming message **was incorrectly formed or lacked necessary information for processing**. Typically means the sender must fix the request before retrying.

Example of a request sending an `orderId` that violates the XSD:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="https://example.com/orders/faults/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Request is invalid according to contract</faultstring>
            <detail>
                <err:ValidationFault>
                    <err:code>INVALID_ORDER_ID</err:code>
                    <err:field>orderId</err:field>
                </err:ValidationFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

`err:ValidationFault` is a **service-defined** element and must have a corresponding XSD if the detail is published as part of the contract. You cannot arbitrarily invent element names inside Fault and assume every SOAP client will understand them.

Causes typically belonging to the sender/client category:

1. Body does not match the operation's QName or is missing required elements.
2. Values violate XSD types or constraints.
3. Action and payload are inconsistent under integration policy.
4. Mandatory Header is missing or business data is malformed.
5. Request lacks authorization, depending on how the service defines security/business faults.

**Note:** `Client` does not imply the client **intentionally** did something wrong; it simply indicates the current message needs modification or cannot be accepted as sent.

### 2.2. `soap:Server`

Used when the message could not be processed due to an issue on the **SOAP processor/server application side**, rather than a malformed message.

Example of a transient database access error:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Server</faultcode>
            <faultstring>Service is temporarily unable to process the request</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

In production, never send exception class names, database hostnames, SQL statements, keystore paths, or stack traces inside `faultstring`. Detailed technical information should be written to controlled server logs and linked via a correlation ID.

Common server-side causes:

- **Server-side** XML/JAXB/schema configuration errors.
- Repository, connection pool, or upstream dependency failures.
- Server-generated response objects failing to marshal into contract-compliant XML.
- Unexpected internal processing failures that cannot be attributed to a bad request.
- Overloaded server infrastructure or temporarily unavailable resources.

`Server` **does not automatically prove a retry is worthwhile**: configuration bugs will not heal on their own, whereas transient backend failures may recover. Retry policies need richer signals than the Fault code alone.

## 3. SOAP 1.2: `Sender` and `Receiver`

SOAP 1.2 uses a different namespace:

```text
http://www.w3.org/2003/05/soap-envelope
```

The SOAP 1.2 Fault structure is more explicit than SOAP 1.1:

| Component | Meaning |
| --- | --- |
| `env:Code/env:Value` | SOAP-level fault code, e.g., `env:Sender` |
| `env:Code/env:Subcode` | Specialized QName fault code, nestable |
| `env:Reason/env:Text` | Explanation in one or more languages (`xml:lang` attribute) |
| `env:Node` | URI of the SOAP node generating the Fault, if applicable |
| `env:Role` | Role of the node generating the Fault, if applicable |
| `env:Detail` | Detailed error information per contract/profile |

### 3.1. `env:Sender` — The Request Needs to Be Fixed

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:err="https://example.com/orders/faults/v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
                <env:Subcode>
                    <env:Value>err:InvalidOrderId</env:Value>
                </env:Subcode>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">
                    Invalid order ID format
                </env:Text>
            </env:Reason>
            <env:Detail>
                <err:ValidationFault>
                    <err:code>INVALID_ORDER_ID</err:code>
                    <err:field>orderId</err:field>
                </err:ValidationFault>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

This is a **SOAP 1.2** example; you cannot just swap prefixes to use it as SOAP 1.1. `Subcode` is a SOAP 1.2 mechanism; if partners use SOAP 1.1 and need business codes conveyed, design an appropriate `detail`/business fault structure.

### 3.2. `env:Receiver` — Error on the Processing Side

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Receiver</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">
                    Service cannot complete the request at this time
                </env:Text>
            </env:Reason>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

`Receiver` indicates the message **was not processed due to a failure at the receiving node**; depending on the cause, resending later may succeed. That still does not permit blind infinite retries: idempotency and transaction state must be checked.

### 3.3. Other Standard Fault Codes

Beyond the two primary codes, SOAP 1.2 also defines:

- **`VersionMismatch`:** The Envelope uses a SOAP version the receiving node cannot process.
- **`MustUnderstand`:** A header targeted at the node required mandatory processing, but the node did not understand it.
- **`DataEncodingUnknown`:** The specified data encoding method is not understood or supported by the node.

SOAP 1.1 also has `VersionMismatch` and `MustUnderstand`, though it does not share the same Fault structure or full code set as SOAP 1.2.

## 4. Comparison Table: SOAP 1.1 vs SOAP 1.2

| Topic | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Request/sender-caused error | `Client` | `Sender` |
| Processor/server-caused error | `Server` | `Receiver` |
| Wrong SOAP Envelope version | `VersionMismatch` | `VersionMismatch` |
| Mandatory header not understood | `MustUnderstand` | `MustUnderstand` |
| Declared encoding not understood | No top-level code of same name in standard 1.1 set | `DataEncodingUnknown` |
| Where fault code is stored | `faultcode` | `Code/Value`, optionally with `Subcode` |
| Description text | `faultstring` | `Reason/Text` with `xml:lang` |
| Business details | `detail` | `Detail` |
| Success Body | Business response element | Business response element |
| Common HTTP transport binding | `text/xml` and `SOAPAction` header | `application/soap+xml`, action optional in media type |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |

**`Client` is not an interchangeable alias for `Sender`** within the same SOAP version; each belongs to its respective namespace and structure. In Spring-WS, abstractions such as `clientOrSender` or `serverOrReceiver` reflect semantic equivalence, but **the XML on the wire must follow the configured version**.

### Check SOAP Version Before Classifying

A request can fail because:

- A SOAP 1.2 Envelope was sent to a server supporting only SOAP 1.1.
- The HTTP `Content-Type` does not match the Envelope.
- The client sent `SOAPAction` using 1.1 rules while the endpoint uses a SOAP 1.2 profile.
- The published WSDL declares a different binding than the runtime message factory.

If the error is a **SOAP version mismatch**, do not blindly classify everything as `Client` simply because the server could not read the Body. Identify `VersionMismatch` and handle it according to the protocol; whether a SOAP Fault or HTTP error is returned depends on where the mismatch is detected and the message factory.

## 5. Classify Errors by Root Cause, Not by Exception Name

An exception like `UnmarshallingFailureException` can happen because **the input XML is invalid**, or because **the JAXB model on the server is misconfigured**. Consequently, mapping every "unmarshal" error to `Client` will misreport a server deployment with the wrong JAXB package as a partner error.

| Root cause group | Example | Party that needs to act first | Fault direction if producible |
| --- | --- | --- | --- |
| Non-well-formed request XML | Missing closing tag, unescaped `&` | Sender | `Client/Sender` or appropriate protocol/parser error |
| Well-formed XML violating XSD | Missing `orderId`, invalid enum, wrong `xs:sequence` | Sender | `Client/Sender` |
| Wrong SOAP Envelope/namespace version | SOAP 1.2 sent to SOAP 1.1-only endpoint | Sender/integration team | `VersionMismatch` when applicable |
| Mandatory header not understood | `mustUnderstand` targeted at node is unsupported | Sender/integration config | `MustUnderstand` |
| Action and payload mismatch | `GetOrder` action with `CancelOrderRequest` Body | Sender, unless server WSDL is wrong | `Client/Sender` or published routing error |
| Request rejected due to authN/authZ | Invalid token, user lacks tenant permission | Sender/security control | Security Fault or HTTP error per profile |
| Business rule violation | Canceling shipped order, insufficient balance | Sender/business | Business fault with clear code/detail |
| Server XSD/JAXB mismatch | JAXB classes generated from old schema, missing import | Server ops team | `Server/Receiver` |
| Server generates XSD-invalid response | Missing required output field | Server dev team | `Server/Receiver` |
| Upstream database/service unavailable | DB timeout, downstream dependency down | Ops/dependency team | `Server/Receiver` |
| Unhandled programming bug | `NullPointerException`, endpoint bug | Server dev team | `Server/Receiver` with safe external message |
| TLS, DNS, TCP before SOAP parsing | TLS handshake failure, dropped connection | Transport/infrastructure | **May have no SOAP Fault** |

**A root cause can span multiple parties**: for example, the server publishes an inaccurate WSDL, causing the client to send the wrong action. On the wire the message looks like a sender error, yet the **organizational root cause** belongs to the server. Systems must retain enough evidence of the published contract rather than assigning blame mechanically via Fault codes.

## 6. Fault Code Decision Workflow

The following decision tree can be used when defining error policies:

```mermaid
flowchart TD
    A["A SOAP call fails"] --> B{"Was the SOAP request parsed/received?"}
    B -->|"No: network/TLS"| C["Transport error; may have no Fault"]
    B -->|"Yes"| D{"Specific SOAP protocol error?"}
    D -->|"Version mismatch"| E["VersionMismatch"]
    D -->|"Mandatory header not understood"| F["MustUnderstand"]
    D -->|"No"| G{"Does request violate contract/policy?"}
    G -->|"Yes: XML/XSD/action"| H["Client 1.1 / Sender 1.2"]
    G -->|"Yes: security"| I["Security fault/challenge per profile"]
    G -->|"No"| J{"Business error given valid state?"}
    J -->|"Yes"| K["Published business fault"]
    J -->|"No"| L{"Did server/processing path fail?"}
    L -->|"Yes"| M["Server 1.1 / Receiver 1.2"]
    L -->|"Unclear"| N["Investigate root cause; avoid blaming client"]
```

This decision tree **does not generate Faults automatically**; it is a classification guide. In practice, capture: SOAP version, request QName, WSDL operation, failure stage, exception chain, business code, authentication/authorization trace, and response status.

**The technical order** of parser, security interceptor, payload validator, and endpoint adapter can vary; not every request passes through those checks in the exact sequence shown above. Classification must reflect the steps that actually executed.

## 7. Contract Example: Request Data and Business Fault

Suppose an order lookup service uses namespace `https://example.com/orders/v1` and rejects order IDs that violate XSD. Part of the schema:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">
    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

A valid request has the SOAP Body:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

Schema violation:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>-5</ord:orderId>
</ord:GetOrderRequest>
```

Here the XML is **well-formed**, but `-5` violates `xs:positiveInteger`. If payload validation is enabled, this error should be classified as a **request/sender error**, not a database error or a server JAXB error.

### Business Errors Differ from XSD Errors

A fully schema-valid request `orderId=42` may reference an order that does not exist. At the contract level, the system can choose to:

1. Return a **business SOAP Fault** published in WSDL/XSD, such as `ORDER_NOT_FOUND`.
2. Return a **normal business response** containing a lookup status, if the WSDL is designed that way.

Both approaches can be appropriate in different systems; never switch abruptly from a normal response to a Fault without managing compatibility. If using a Fault, select the **top-level SOAP code** and detail per policy: a business fault may belong to the sender/client group if the request references an invalid or unauthorized resource, yet **not finding data is not automatically a SOAP protocol error**.

## 8. WSDL 1.1: Publishing Business Faults with `wsdl:fault`

So partners can generate clients and handle structured business faults, WSDL 1.1 can declare a fault message. Example XSD for the detail:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:err="https://example.com/orders/faults/v1"
           targetNamespace="https://example.com/orders/faults/v1"
           elementFormDefault="qualified">
    <xs:element name="OrderFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="xs:string"/>
                <xs:element name="message" type="xs:string"/>
                <xs:element name="correlationId" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

The following WSDL 1.1 fragments show the relationship between fault message, portType, and binding:

```xml
<!-- Inside wsdl:definitions: prefixes wsdl, soap, tns, err are declared -->
<wsdl:message name="OrderFaultMessage">
    <wsdl:part name="fault" element="err:OrderFault"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
        <wsdl:fault name="OrderFault"
                    message="tns:OrderFaultMessage"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersBinding" type="tns:OrdersPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation soapAction="urn:example:orders:v1:GetOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
        <wsdl:fault name="OrderFault">
            <soap:fault name="OrderFault" use="literal"/>
        </wsdl:fault>
    </wsdl:operation>
</wsdl:binding>
```

These are **illustrative fragments**, not a complete WSDL: `tns:GetOrderInput`, `tns:GetOrderOutput`, and namespace imports must be declared in the full document.

**Important:** `wsdl:fault` describes business faults that integration tools can model; protocol faults like `VersionMismatch` or `MustUnderstand` are not necessarily listed as a declared business fault on every operation. JAX-WS/JAXB tooling may map declared faults and undeclared SOAP faults differently.

If the server only returns a free-form `faultstring` when the WSDL promises `err:OrderFault` in the detail, clients generated from the WSDL may fail to map it into the expected exception/business model. Test the **Fault detail QName**, content, and schema on the wire.

## 9. Spring-WS: Turning Java Exceptions into Fault Codes

On a Spring-WS server, an `@Endpoint` method can throw an exception when business processing fails. One way to **map exceptions to SOAP Faults** is `SoapFaultMappingExceptionResolver`.

Simple configuration example:

```java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class SoapFaultConfiguration {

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
        fallback.setFaultStringOrReason(
                "Service is temporarily unable to process the request");
        resolver.setDefaultFault(fallback);

        resolver.setOrder(1);
        return resolver;
    }
}
```

In this example, `InvalidOrderRequestException` and `OrderNotFoundException` are **application-defined business exception classes**; the snippet illustrates the mapping mechanism, not the entire domain model.

Key points to understand:

- Mapping strings like `CLIENT,Invalid request` contain a logical fault code and reason/faultstring following the resolver's supported syntax. With SOAP 1.2, the framework must produce a Fault matching the message factory's **SOAP version**.
- `defaultFault` applies a server-side fault code when an exception has no explicit mapping; never expose stack traces to partners.
- `resolver.setOrder(1)` is only an example of exception resolver ordering; verify other registered resolvers so you do not inadvertently override policy.
- The resolver bean must actually be used by the Spring-WS dispatcher. Having the bean in the context does not guarantee that all errors—such as pre-dispatch parser failures—pass through it.
- Mapping a top-level fault code **does not generate structured business detail**. To emit `err:OrderFault` conforming to XSD, extend/configure the resolver or write Fault detail creation code using Spring-WS APIs according to the contract.

Spring-WS also provides `@SoapFault` and `SoapFaultAnnotationExceptionResolver` in supported configurations/versions. Annotations can be convenient for simple errors, though coupling every business fault to Java code can make the domain layer dependent on SOAP. For multi-transport systems, a transport-independent business error model mapped at the SOAP adapter can be easier to maintain.

### Do Not Map Every `RuntimeException` to Client

A dangerous configuration:

```text
RuntimeException -> CLIENT,Invalid request
```

This hides server-side `NullPointerException`s, database errors, and JAXB response marshalling errors, misleading partners into thinking their request was invalid. Instead, map only **explicitly identified request/business-condition exceptions**; unmapped errors should fall into the server branch with correlation-ID logging.

## 10. Classifying Errors Across Spring-WS Layers

A request can fail **before the endpoint method is ever invoked**:

```mermaid
flowchart TD
    A["HTTP/TLS"] --> B["SOAP MessageFactory"]
    B --> C["EndpointMapping"]
    C --> D["EndpointInterceptor"]
    D --> E["Argument resolver / JAXB unmarshal"]
    E --> F["@Endpoint"]
    F --> G["JAXB marshal / response interceptor"]
    G --> H["SOAP response"]
    A -. "Network/TLS error" .-> I["Transport"]
    B -. "Malformed XML / version" .-> J["Protocol/parser"]
    C -. "No mapping found" .-> K["Routing/contract"]
    D -. "Security/XSD rejected" .-> L["Interceptor fault"]
    E -. "Cannot convert XML" .-> M["Input or binding"]
    F -. "Domain/upstream error" .-> N["Business or server"]
    G -. "Schema-invalid response" .-> O["Server/contract"]
```

| Layer | Symptom | First place to check |
| --- | --- | --- |
| Transport / gateway | DNS, TLS, timeout, HTTP 401/403 before SOAP | Certificates, network, HTTP filters, gateway |
| Message factory | Envelope XML unparseable, wrong version | SOAP version, Content-Type, parser security |
| Endpoint mapping | `No endpoint mapping found` | SOAP Body QName, SOAPAction, WSDL, bean scanning |
| Interceptor | Schema validation or WS-Security fails | Actual XSD, token/signature, interceptor order |
| JAXB/OXM inbound | `UnmarshalException` or conversion failure | Root QName, generated classes, schema/validation events |
| Application service | Business exception or upstream timeout | Business rules, permissions, transactions, dependencies |
| JAXB/OXM outbound | Response fails to marshal | `ObjectFactory`, `JAXBElement`, required fields, namespaces |
| Response validation | Response XML violates XSD | Compare server code against published XSD/WSDL version |

**The criterion for classification** is root cause and remediation responsibility, not merely which component detected the error. For instance, a `SAXParseException` occurring when the server tries to load a broken XSD from the classpath is a **server error**, even though the exact same exception class can appear when parsing malformed request XML.

## 11. Payload Schema Validation: Why XSD and JAXB Alone Are Not Enough

XSD checks QNames, data types, required elements, ordering, enums, patterns, `minOccurs`, `nillable`, and other constraints. JAXB maps XML ↔ Java, yet **successful unmarshalling does not prove full XSD validation occurred**.

Example:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>0</ord:orderId>
</ord:GetOrderRequest>
```

`0` is invalid for `xs:positiveInteger`. Yet if the Java binding accepts the numeric value and schema validation is disabled, the error may only surface deep inside the application service.

Spring-WS supports configuring `PayloadValidatingInterceptor` to reject requests that violate XSD:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapSchemaValidationConfig {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean
    public PayloadValidatingInterceptor payloadValidator(
            XsdSchema ordersSchema) {
        PayloadValidatingInterceptor interceptor =
                new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        return interceptor;
    }
}
```

To take effect, the interceptor must be **registered in the endpoint chain**, e.g., via `WsConfigurer#addInterceptors`. The default Fault-generation behavior when validation fails must be verified against your Spring-WS version; never assume all validation errors go through `SoapFaultMappingExceptionResolver`.

With response validation, if server output does not match the XSD, that is a **server-side error**, even though the validator uses the same schema set as the request. Never turn a response validation failure into a `Client/Sender` fault asking the client to fix a valid request.

## 12. SOAP Headers, `MustUnderstand`, and `VersionMismatch`

### 12.1. `MustUnderstand` Is Not a Regular `Client` Fault

SOAP allows marking a header so that the targeted node must understand and process it. SOAP 1.1 example:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="https://example.com/soap/context/v1">
    <ctx:ProcessingMode soap:mustUnderstand="1">
        strict
    </ctx:ProcessingMode>
</soap:Header>
```

This is only a Header fragment, not a complete SOAP Envelope. If the targeted node **does not understand** the mandatory header, the error belongs to **`MustUnderstand`**. However, if the node **does understand the header** and rejects the `strict` value by policy, the error may be a different validation/policy fault. Do not conflate the two cases.

In SOAP 1.1, the `actor` attribute routes a header to a processing node; SOAP 1.2 uses the `role` concept. Do not reject every `mustUnderstand` header along the path if the current node is not the intended target under the corresponding SOAP rules.

### 12.2. `VersionMismatch`

A client sends a SOAP 1.2 Envelope to a server supporting only SOAP 1.1:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    <env:Body>...</env:Body>
</env:Envelope>
```

Recognizing a version mismatch is the responsibility of the SOAP message processing layer. The response may be a `VersionMismatch` Fault or an HTTP/protocol error depending on handler capabilities and configuration. Do not try to push a mismatched Envelope into a JAXB request DTO and turn it into a business `INVALID_ORDER`.

### 12.3. SOAP 1.2's `DataEncodingUnknown`

If a SOAP 1.2 message specifies a data encoding the node does not understand, `DataEncodingUnknown` has specific semantics. Do not use this code for ordinary UTF-8 character conversion errors or malformed `xs:decimal` values; it pertains to SOAP data encoding rules, not all serialization errors.

## 13. WS-Security, TLS, and Authentication Failures

A SOAP client can send an XSD-valid request that still fails security policy: untrusted certificate, invalid XML signature, expired token, out-of-window timestamp, signature not covering the Body, or insufficient permissions for a tenant.

These errors must be classified by **security layer and specific policy**, not inferred solely from `Client`:

| Case | Processing layer | Response direction |
| --- | --- | --- |
| TLS handshake fails | Transport | Usually no SOAP Fault |
| mTLS lacks valid certificate | TLS/gateway | May stop before SOAP dispatcher |
| Invalid UsernameToken/token | WS-Security / authentication | Security fault or error per profile; leak no credentials |
| Invalid XML Signature | WS-Security | Security fault; never expose private key or truststore config |
| Timestamp too old | WS-Security/replay policy | Reject per profile/time window |
| Valid principal but missing tenant permission | Authorization | Access-denied/business security fault matching contract |
| Endpoint response not signed as policy requires | Outbound WS-Security on server | Server/profile error; fix response signing pipeline |

**Seeing a `wsse:Security` element does not prove the message was authenticated.** A dedicated interceptor must verify tokens/signatures/timestamps, trust chains, and the scope of protected nodes. If only the SOAP Body is signed while the `TenantId` header is unsigned, the tenant header must not be treated as integrity-protected.

Protect against **XML Signature Wrapping**: the node consumed by the endpoint must be the exact node whose signature was verified. Do not use Faults to tell an attacker "which node or key failed signature verification" if that detail exceeds response policy.

## 14. SOAP Fault Detail: Enough for Partners to Handle, Never Leaking Internals

A stable Fault design typically has two layers of information:

1. **Standard SOAP fault code:** protocol classification (`Client/Server` or `Sender/Receiver`).
2. **Namespaced business error code/detail:** describes a business error per schema, e.g., `ORDER_NOT_FOUND`, `INSUFFICIENT_PERMISSION`, or `INVALID_ORDER_ID`.

Example detail in SOAP 1.1:

```xml
<detail xmlns:err="https://example.com/orders/faults/v1">
    <err:OrderFault>
        <err:code>ORDER_NOT_FOUND</err:code>
        <err:message>Matching order was not found</err:message>
        <err:correlationId>srv-79fa</err:correlationId>
    </err:OrderFault>
</detail>
```

In SOAP 1.2, the detail sits inside `env:Detail`. **Never force clients to parse `faultstring`/`Reason` with regex** to decide what action to take; descriptive strings can change across languages and policies. Whenever a contract requires machine processing, provide a stable error code with a clear QName and schema.

### Which Fields Should / Should Not Appear in Detail?

| Consider publishing | Avoid publishing |
| --- | --- |
| Stable business error code | Java class/stack trace |
| Server-generated Correlation ID | Server paths, database/table names |
| Invalid input field name if non-sensitive | Secret header/token values |
| User-appropriate message | Private keys, certificate paths, truststores |
| Approved remediation guidance | Tenant IDs/resources the caller is not authorized to know |
| Retry hint if supported by contract | Internal infrastructure or sensitive topology info |

An error like "account or order does not exist" may need to return a message that **does not distinguish** existence vs non-existence if confirming existence leaks information. Details depend on security requirements and caller privileges.

## 15. HTTP Status and SOAP Fault: Do Not Infer One-Way

SOAP over HTTP typically pairs an HTTP status with Fault XML. In SOAP 1.1, SOAP processing faults are typically sent with HTTP 500 under the HTTP binding; the SOAP 1.2 HTTP binding has its own status rules based on Fault code and context. In **practice**, behavior is also shaped by servlets, API gateways, security filters, reverse proxies, and client libraries.

| Client observation | Can conclude | Cannot yet conclude |
| --- | --- | --- |
| HTTP 500 + XML SOAP Fault | Server returned a SOAP fault at app/protocol layer | Every 500 is automatically `Server/Receiver` |
| HTTP 400 + SOAP Fault | A request/protocol error expressed in SOAP | Every 400 Fault is identical |
| HTTP 401/403 with no Envelope | Rejected at an HTTP/security layer | Whether the SOAP endpoint ran |
| HTTP 200 + SOAP response | HTTP-level response message received | Payload is automatically XSD-valid/business-consistent |
| HTTP 200 + SOAP Fault (quirky implementation) | Must inspect Body to detect Fault | Should not treat status 200 alone as success |
| Timeout/connection drop | Complete result was not received | Whether the server executed the business action |

When standardizing a system, stick to the **published SOAP binding version** and test HTTP statuses according to the profile, rather than treating arbitrary HTTP statuses as equivalent protocol signals. Gateway errors without a SOAP Envelope must be handled separately by the client from SOAP exceptions.

Some SOAP clients throw a generic exception class upon seeing HTTP 500. In interoperability tests, inspect the **Content-Type, Envelope namespace, and actual fault code received**, rather than logging status alone.

## 16. On the SOAP Client Side: Reading Faults and Choosing Actions

The Spring-WS client provides `WebServiceTemplate`. When receiving a SOAP Fault on a supported path, the template can convert it into a `SoapFaultClientException` (unless the application customizes fault handling/resolvers).

Illustrative example:

```java
import javax.xml.namespace.QName;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.SoapFaultClientException;

public final class OrderClient {
    private final WebServiceTemplate template;

    public OrderClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(Object request) {
        try {
            return template.marshalSendAndReceive(
                    "https://api.example.com/ws", request);
        } catch (SoapFaultClientException ex) {
            QName code = ex.getFaultCode();
            String description = ex.getFaultStringOrReason();

            // Log only sanitized error codes/metadata. Do not log tokens/Body.
            throw new RemoteSoapFailure(code, description, ex);
        }
    }
}
```

`RemoteSoapFailure` is an **application-defined exception**, not provided in the fragment. In a real application, `request` should be a valid JAXB class or `JAXBElement` per XSD/WSDL; URL, SOAPAction, and WS-Security must be configured according to the contract.

A client strategy should distinguish:

- **Received SOAP Fault:** read version, fault code QName, detail, and contracted error code.
- **Transport exception:** DNS, TLS, HTTP without a SOAP Envelope, timeout; no XML fault code exists.
- **Client JAXB/OXM error:** cannot marshal request or unmarshal response, possibly due to client model/schema mismatch.
- **Structured business fault:** handle by contract-defined error code, not by `faultstring` phrasing.

**Never catch `Exception` and retry everything.** If the server already executed the request before the client timed out reading the response, a retry without idempotency can create duplicate transactions.

## 17. Retries, Idempotency, and the Operational Meaning of Faults

`Client/Sender` typically suggests **fixing the request before resending**. `Server/Receiver` may indicate either a transient glitch **or** a persistent deployment bug. No top-level code alone suffices to decide on retries.

| Scenario | Retry identical request? | Notes |
| --- | --- | --- |
| Missing required XSD element | **No** | Payload must be fixed first |
| Invalid token/certificate | **No** with unchanged credentials | Credentials must be refreshed/fixed per policy |
| Business fault `ORDER_NOT_FOUND` | Usually **no** | Unless contract explicitly states eventual consistency/retry |
| Database timeout before execution | Possibly, with limits | Must know operation semantics |
| Server overloaded with retry hint | Possibly | Exponential backoff, jitter, retry budget |
| Endpoint response marshalling bug | **No** from client side if avoidable | Retrying does not fix server bugs |
| Timeout after sending payment command | **Never blindly** | Server state is unknown; requires idempotency key/status query |
| HTTP 429/503 from gateway | Per HTTP/gateway policy | May lack a SOAP Fault; check `Retry-After` and limits |

### Idempotency Is Distinct from SOAP Fault Codes

A read operation like `GetOrder` can be retried much more safely than a fund transfer or order cancellation. For state-changing operations:

1. Design an **idempotency key** bound to principal/operation/business entity.
2. Persist processing state for an appropriate retention window.
3. On client timeout, support querying transaction status or detecting duplicate requests.
4. Do not treat client-declared `wsa:MessageID` or correlation IDs as replay protection unless the server enforces uniqueness.
5. Apply backoff/jitter and cap total retries to prevent traffic spikes when the server is failing.

**`Receiver/Server` does not mean "retry immediately".** It identifies the faulting party, not a complete retry control protocol.

## 18. Observability: Classifying Errors for Metrics and Investigation

An error should carry rich **internal technical context**, kept separate from what is returned to the client:

```text
internalTraceId = srv-79fa
soapVersion     = 1.1
requestQName    = {https://example.com/orders/v1}GetOrderRequest
operation       = GetOrder
stage           = inbound-validation
faultCategory   = SENDER_CONTRACT
soapFaultCode   = {http://schemas.xmlsoap.org/soap/envelope/}Client
businessCode    = INVALID_ORDER_ID
exceptionRoot   = SAXParseException
outcome         = rejected-before-business
```

The log above is **illustrative**; do not force an unparseable request into a resolved `requestQName`. For TLS errors or malformed envelopes, corresponding fields may be absent.

Dimensions worth considering:

- `soapVersion`, operation QName, and request payload QName.
- Detection stage: transport, parser, mapping, inbound validation, security, business, outbound marshal.
- Logical fault code and actual wire QName.
- Stable business code; retryable status per policy, **never inferred solely from HTTP 500**.
- Processing outcome / whether the transaction committed.
- Internal trace ID to cross-reference restricted logs; never put stack traces into Faults.

Control metric cardinality: never use `orderId`, tokens, usernames, arbitrary tenant IDs, or raw `faultstring` as unbounded metric labels.

## 19. Test Matrix for `Client/Server/Sender/Receiver` Classification

To test thoroughly, use at least three layers: **exception classification unit tests**, **Spring-WS endpoint tests**, and **HTTP/client interoperability tests**.

| ID | Scenario | Expected Fault / handling path |
| --- | --- | --- |
| F01 | SOAP 1.1, `orderId=-5` violates XSD | Request Fault `Client` or published validator behavior |
| F02 | SOAP 1.2, `orderId=-5` violates XSD | Request Fault `Sender` per configuration |
| F03 | SOAP 1.1, server database unavailable | `Server`, database hostname not exposed |
| F04 | SOAP 1.2, upstream service unavailable | `Receiver`, safe reason |
| F05 | SOAP 1.1 Envelope wrong version | `VersionMismatch` or appropriate protocol handling |
| F06 | SOAP 1.2 mandatory header not understood | `MustUnderstand` |
| F07 | SOAP 1.2 unsupported encoding | `DataEncodingUnknown` when applicable |
| F08 | XML missing closing tag | Parser/protocol rejection; must not assume endpoint ran |
| F09 | SOAP Body schema-valid but wrong operation namespace | Appropriate routing/contract fault |
| F10 | SOAPAction and payload QName conflict | Rejected per consistency policy |
| F11 | SOAP client omits required SOAPAction | Published contract/routing error |
| F12 | XSD `positiveInteger` receives `0` | Rejected by request validation |
| F13 | Server missing XSD import at startup | Server configuration failure; do not blame client |
| F14 | Client JAXB request model fails to marshal | **Client-side** OXM error before sending |
| F15 | Server JAXB fails to marshal response | `Server/Receiver` or appropriate server failure |
| F16 | Response XML missing required output field | Response validation error; do not return invalid success |
| F17 | `OrderNotFoundException` per declared fault | `err:OrderFault` detail with valid QName/schema |
| F18 | Unmapped Java error, e.g., `NullPointerException` | Default server fault, no stack trace leaked |
| F19 | Invalid WS-Security token | Security fault, business logic not executed |
| F20 | Valid signature, principal lacks tenant permission | Authorization denied, no data returned |
| F21 | mTLS handshake fail | Transport error; do not expect SOAP Fault |
| F22 | HTTP 500 with SOAP Fault | Client parses Body and fault code, not treated as plain HTTP error |
| F23 | Timeout after state-changing POST | Client does not retry blindly; checks idempotency |
| F24 | SOAP 1.2 with business `Subcode` | Subcode QName accurate; detail matches contract |
| F25 | `MustUnderstand` vs invalid header value error | Classified into two distinct cases |
| F26 | Gateway HTTP 401 without SOAP Envelope | Client handles transport/auth, does not parse as SOAP Fault |
| F27 | Duplicate client-sent correlation ID | Not blindly treated as same transaction; apply idempotency policy |
| F28 | .NET/Java client generated from published WSDL | Interoperably understands declared fault and fault detail |
| F29 | SOAP Fault response contains sensitive data | Caught by tests and blocked from release |
| F30 | Upgrading SOAP 1.1 to 1.2 in staging | Fault codes/Envelope/Content-Type match version |

### Critical Assertions

A test needs more than "received an error HTTP status". Verify:

1. **Envelope namespace**, SOAP version, top-level fault code, and, for SOAP 1.2, subcode when present.
2. **Fault detail QName/schema** for published business faults.
3. **Whether the endpoint/application service executed** when requests fail schema or security checks.
4. **Fault string/reason contains no secrets**, Java stack traces, or unauthorized tenant data.
5. **Client behavior:** separates Faults from timeouts/TLS and enforces proper retry/idempotency rules.
6. **Published WSDL/XSD** matches the version used in server/client tests.

With Spring-WS Test, `MockWebServiceClient` supports testing endpoints with framework response matchers; `MockWebServiceServer` supports mocking responses when testing `WebServiceTemplate`. Always verify matcher APIs against your actual library version rather than copying nonexistent method signatures. To verify HTTP 400/500, proxies, TLS, and SOAP 1.1/1.2 bindings, run **integration tests over real transport**.

## 20. Case Study: One Exception, Two Opposite Root Causes

**Context:** The order service receives a request and logs:

```text
UnmarshallingFailureException
  caused by UnmarshalException
  caused by SAXParseException
```

The operations team wants to map all of those errors to `soap:Client` because "unmarshalling is an input error". Yet there are two scenarios:

**Scenario A — Bad request:** the client sends `<orderId>abc</orderId>` while the XSD requires `xs:positiveInteger`. The server's schema compiler works properly and the JAXB model matches the XSD. This is a **sender/client** error and should be rejected with appropriate input field details.

**Scenario B — Misdeployed server:** the server runs JAXB classes from v1 while the published WSDL/XSD is v2; the request XML conforms completely to v2, yet the old unmarshaller rejects the new QName. The failure occurs in the **exact same unmarshal path**, but the root cause is **the server being out of sync with its contract**; blame must not be shifted to the client.

**Investigation procedure:**

1. Capture the **WSDL/XSD the real client actually downloads**, not just what sits in the repository.
2. Record the request QName/namespace and SOAP version actually received by the server.
3. Validate the request against the published schema version independently of JAXB.
4. Inspect generated classes, `package-info.java`, `@XmlSchema`, `ObjectFactory`, and `Jaxb2Marshaller` configuration.
5. Distinguish schema-instance errors from server binding/configuration errors.
6. Fix the root cause, keep external Faults safe, and add regression tests for **both scenarios**.

**Expected outcome:** Scenario A is classified as Client/Sender, while Scenario B is classified as Server/Receiver or an equivalent deployment failure. An exception name alone is never enough to conclude.

## 21. Checklist Before Publishing a SOAP Fault Contract

1. **Know the SOAP version and HTTP binding** in use; never mix `Client/Server` with `Sender/Receiver` in XML on the wire.
2. **Distinguish standard top-level Fault codes** from business error codes, `Subcode`, and `Detail`.
3. **Identify `VersionMismatch`, `MustUnderstand`**, and SOAP 1.2's `DataEncodingUnknown` in their proper contexts.
4. **Classify from root cause**, not just exception name or HTTP status.
5. **Keep XSD and WSDL on the same version**, including global elements for requests, responses, and declared business faults.
6. **Verify exception resolvers are actually registered**, mapping only valid exceptions and defaulting unknown errors to server/receiver.
7. **Do not confuse interceptor-generated Faults** with exceptions handled by resolvers; test both paths.
8. **Enable appropriate inbound validation** and check response validation, never blaming clients for server output errors.
9. **Separate authentication/authorization from XSD**; a valid token does not guarantee operation or tenant permission.
10. **Never assume every error produces a SOAP Envelope**: TLS, DNS, HTTP gateways, or pre-dispatcher parsing may leave only transport errors.
11. **Restrict external Fault details**: never include exception classes, SQL, tokens, keystores, or unauthorized data.
12. **Use stable business codes** with namespaces/schemas and test Java/.NET clients if partners must parse them automatically.
13. **Apply conditional retries**, idempotency keys, and transaction status checks for state-changing operations.
14. **Record metrics by error category and stage**, linked via internal trace IDs without leaking PII.
15. **Test SOAP 1.1 and SOAP 1.2 separately**, covering HTTP status, Content-Type, Envelope, Fault code, and detail.
16. **Verify interoperability from the published WSDL**, not solely by calling Java methods directly or using local XML mocks.

**Conclusion:** SOAP 1.1's `Client` and SOAP 1.2's `Sender` generally indicate that the request needs correction, whereas `Server` and `Receiver` describe processing-side errors. Still, **Fault codes do not replace root-cause investigation**, do not dictate complete retry policies, and do not on their own separate protocol, business, security, and transport errors. In contract-first Spring-WS, proper classification combines XSD/WSDL, JAXB/OXM, interceptors, exception resolvers, WS-Security, and how real clients consume Faults. A resilient error model must return **version-accurate SOAP codes, contracted business details, actionable information, and zero leaked internal data**.
