# SOAP 1.1 and SOAP 1.2: Namespaces, Content Types, and Error Representation

## Learning Objectives

SOAP (Simple Object Access Protocol) is an XML-based messaging protocol commonly used in enterprise system integration. With Spring Web Services (Spring-WS), choosing **SOAP 1.1** or **SOAP 1.2** directly affects how HTTP requests/responses are constructed, the Envelope namespace, the HTTP content type, and the SOAP Fault structure. A business XML payload can be identical in both versions while the wrapping SOAP message differs, causing client and server incompatibility if misconfigured.

After this lesson, you will be able to:

- Identify the SOAP version via the **Envelope namespace**, rather than relying on arbitrary prefixes.
- Distinguish between `text/xml`, `application/soap+xml`, the `SOAPAction` header, and the `action` parameter.
- Read, construct, and classify SOAP Faults across both versions.
- Understand the role of `actor`/`role`, `mustUnderstand`, WSDL/XSD, and how to configure the version in Spring-WS.
- Design **contract-first** SOAP client/server interoperability tests.

## 1. Where Do the Two SOAP Versions Differ?

SOAP 1.1 and SOAP 1.2 share the same three familiar components: `Envelope` wrapping the message, optional `Header` for control metadata, and `Body` containing the payload or SOAP Fault. However, **SOAP 1.2 is a distinct protocol version** with standardized namespaces and updated binding/processing rules.

| Feature | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Commonly used HTTP `Content-Type` | `text/xml; charset=utf-8` | `application/soap+xml; charset=utf-8` |
| Action information over HTTP | `SOAPAction` header in the SOAP 1.1 HTTP binding | Optional `action` parameter of `application/soap+xml`; does not use the SOAP 1.1 `SOAPAction` rule |
| Error representation element | `env:Fault` containing `faultcode`, `faultstring`, `faultactor`, `detail` | `env:Fault` containing `env:Code`, `env:Reason`, optional `env:Node`, `env:Role`, `env:Detail` |
| Sender/receiver fault code groups | `Client`, `Server` | `Sender`, `Receiver` |
| Additional fault codes | `VersionMismatch`, `MustUnderstand` | `VersionMismatch`, `MustUnderstand`, `DataEncodingUnknown` |
| Header target addressing | `actor` | `role`, plus the `relay` mechanism |
| Multilingual Fault strings | `faultstring`, optionally with `xml:lang` | `Reason` containing one or more `Text xml:lang="..."` |
| HTTP status on SOAP error | SOAP 1.1 HTTP binding mandates HTTP 500 for SOAP processing errors | SOAP 1.2 HTTP binding differentiates cases, typically HTTP 400 for sender faults and HTTP 500 for receiver faults |

**Note:** These are typical differences when SOAP is transported over HTTP. SOAP is a message model; each transport binding has its own rules. Do not treat a specific HTTP header as an inherent property of all SOAP transports.

## 2. The SOAP Envelope Namespace Determines the Version

An XML namespace is identified by its **namespace URI**, while prefixes like `soap`, `soapenv`, `s`, or `env` are merely shorthand names chosen by the document author. For example, `env:Envelope` and `s:Envelope` represent the exact same element if both prefixes point to the same namespace URI.

### SOAP 1.1: Envelope Namespace

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1001</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

### SOAP 1.2: Envelope Namespace

~~~xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:v1">
    <env:Header/>
    <env:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1001</ord:orderId>
        </ord:GetOrderRequest>
    </env:Body>
</env:Envelope>
~~~

The same business payload `ord:GetOrderRequest` is preserved; what changes is the **namespace of the SOAP elements** (`Envelope`, `Header`, `Body`). This is a clear example of why the **business contract** (XSD) must be separated from the **wrapping protocol** (SOAP version/binding).

In the two examples:

- `{http://schemas.xmlsoap.org/soap/envelope/}Envelope` is the QName of the SOAP 1.1 Envelope.
- `{http://www.w3.org/2003/05/soap-envelope}Envelope` is the QName of the SOAP 1.2 Envelope.
- `{urn:example:orders:v1}GetOrderRequest` is the QName of the business payload, independent of the Envelope namespace.

**Common mistake:** Simply changing the prefix `soapenv:` to `env:` and assuming SOAP 1.1 has been converted to SOAP 1.2. That does not change the version. You must change the **Envelope namespace URI** and the accompanying message transport rules.

### SOAP Namespaces Differ from XSD/WSDL Namespaces

In a contract-first architecture, XSD defines the `GetOrderRequest` root element, its data types, and its constraints; WSDL describes operations, messages, ports, and bindings. The XSD namespace `urn:example:orders:v1` does not have to change when changing the SOAP version.

Do not confuse them:

| Namespace | Purpose |
|---|---|
| SOAP 1.1 Envelope: `http://schemas.xmlsoap.org/soap/envelope/` | Structural elements of a SOAP 1.1 message |
| SOAP 1.2 Envelope: `http://www.w3.org/2003/05/soap-envelope` | Structural elements of a SOAP 1.2 message |
| Business example: `urn:example:orders:v1` | Request/response and data types defined by the system's XSD |
| WSDL 1.1: `http://schemas.xmlsoap.org/wsdl/` | Service description language; **the WSDL version number is not the SOAP version** |
| WSDL 1.1 SOAP binding extension: `http://schemas.xmlsoap.org/wsdl/soap/` | Declares a SOAP 1.1 binding in WSDL 1.1 |
| Common WSDL 1.1 SOAP 1.2 binding extension: `http://schemas.xmlsoap.org/wsdl/soap12/` | Declares a SOAP 1.2 binding in WSDL 1.1; support depends on tooling |

WSDL 1.1 can be used with SOAP 1.2 via the corresponding extension if tooling and integration partners support it. Never infer that "WSDL 1.1 means SOAP 1.1."

## 3. HTTP Content-Type and How the Action Is Specified

SOAP itself defines the XML structure, while the HTTP binding determines how the message is carried over HTTP. This is a common source of **HTTP 415 Unsupported Media Type** errors, operation routing failures, or version errors even when the Body fully conforms to the XSD.

### 3.1. SOAP 1.1: `text/xml` and HTTP `SOAPAction`

Example SOAP 1.1 HTTP request:

~~~http
POST /services/orders HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1001</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

In the SOAP 1.1 HTTP binding:

- The Body is transmitted as XML and typically carries the media type `text/xml`.
- The HTTP `SOAPAction` header provides the intent of the request and may be used by some gateways/servers for routing.
- Under the SOAP 1.1 HTTP binding, the client must send the `SOAPAction` header (its value can be a quoted URI, an empty string `""`, or no value depending on the binding specification). Actual validation behavior across servers may vary.
- **`SOAPAction` is an HTTP header, not an element inside the SOAP Body or an XML namespace.**

The following cases can have different meanings in SOAP 1.1:

~~~http
SOAPAction: "urn:example:orders:v1/GetOrder"
SOAPAction: ""
SOAPAction:
~~~

A value of `""` indicates that the intent is indicated by the HTTP Request-URI itself; a header with no value indicates no indication of intent. In practice, do not arbitrarily alter the action value if the WSDL or service provider requires a specific one.

### 3.2. SOAP 1.2: `application/soap+xml` and the `action` Parameter

Example of SOAP 1.2 over HTTP:

~~~http
POST /services/orders HTTP/1.1
Host: api.example.test
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:v1">
    <env:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1001</ord:orderId>
        </ord:GetOrderRequest>
    </env:Body>
</env:Envelope>
~~~

The `application/soap+xml` media type is defined for SOAP 1.2. The `action` parameter in `Content-Type` is **optional per the media type definition** and is not an exact equivalent to SOAP 1.1's `SOAPAction` header.

Key distinction:

~~~http
# SOAP 1.1
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"

# SOAP 1.2
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/GetOrder"
~~~

With SOAP 1.2, do not add a SOAP 1.1-style `SOAPAction` header by default. Follow the HTTP binding/WSDL and the partner's specific requirements; if `action` is used, verify that the client sets the media type parameter properly. **The `action` value does not determine the SOAP version**: the version is still represented by the Envelope namespace and the corresponding binding rules.

### 3.3. Why Does Content-Type Matter If the XML Is Identical?

A server configured to accept SOAP 1.2 can reject:

~~~http
Content-Type: text/xml; charset=utf-8
~~~

even when the Body contains a `GetOrderRequest` that is valid against the XSD. Conversely, a SOAP 1.1 endpoint may reject `application/soap+xml`.

Several errors can occur at the HTTP/dispatcher layer **before Spring-WS reaches `@Endpoint`**. Therefore, when diagnosing issues, inspect all three layers:

1. **HTTP:** `Content-Type`, `SOAPAction`/action, URL, response status code.
2. **SOAP:** QNames of `Envelope`, `Header`, `Body`, `Fault`.
3. **Business:** QName and XSD of the first child element inside `Body` (e.g., `GetOrderRequest`).

## 4. SOAP Fault 1.1: Simple Fields

A SOAP Fault is the SOAP protocol's way of representing errors. In SOAP 1.1, `Fault` is a special element located inside `Body`. An example data validation error:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8

<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring xml:lang="en">Invalid order ID</faultstring>
            <detail>
                <ord:ValidationError>
                    <ord:field>orderId</ord:field>
                    <ord:message>Order not found</ord:message>
                </ord:ValidationError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

The four main fields:

| Field | Required? | Meaning |
|---|---|---|
| `faultcode` | Yes | QName describing the error category, such as `soap:Client` or `soap:Server` |
| `faultstring` | Yes | Human-readable error description; may use `xml:lang` |
| `faultactor` | No | URI identifying the SOAP node that caused the fault along a multi-node processing path |
| `detail` | Conditional | Detailed error information related to `Body` processing; when the Body content could not be processed successfully, `detail` must be present per SOAP 1.1 rules |

Standard SOAP 1.1 fault codes:

- `VersionMismatch`: The Envelope namespace does not match the SOAP version expected by the receiving node.
- `MustUnderstand`: A header marked as mandatory to understand could not be processed by the receiving node.
- `Client`: The message has a problem originating from the sender; for example, its structure or information does not meet requirements.
- `Server`: An error on the processing side; for example, an unavailable system dependency.

Note that `soap:Client` is a **QName**, because the `soap` prefix is bound to the SOAP 1.1 namespace. Combining `faultcode` with business details helps the caller distinguish fixable data errors from system errors that require retrying.

In SOAP 1.1 over HTTP, when a SOAP processing error occurs, the HTTP binding requires returning HTTP 500 along with the SOAP Fault. However, in real-world integrations, you must read **both the HTTP status and the Fault content**, as gateways, proxies, or implementations may have custom behaviors; an HTTP 500 could also be an HTML error page rather than a SOAP Fault.

## 5. SOAP Fault 1.2: Explicit and Extensible Structure

SOAP 1.2 changes the names and structure of error fields, using elements in the SOAP 1.2 namespace. The same data error can be represented as follows:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/soap+xml; charset=utf-8

<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:orders:v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
                <env:Subcode>
                    <env:Value>ord:InvalidOrder</env:Value>
                </env:Subcode>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Invalid order ID</env:Text>
            </env:Reason>
            <env:Detail>
                <ord:ValidationError>
                    <ord:field>orderId</ord:field>
                    <ord:message>Order not found</ord:message>
                </ord:ValidationError>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
~~~

In SOAP 1.2, `Code` and `Reason` are the two **required** components of a Fault. The following components have a clearer structure:

| Component | Meaning |
|---|---|
| `env:Code/env:Value` | Primary error code as a QName; typically `env:Sender` or `env:Receiver` |
| `env:Code/env:Subcode` | More granular error code, which can be nested across multiple levels per the SOAP 1.2 definition |
| `env:Reason/env:Text` | Human-readable description; each `Text` must have `xml:lang`, and multiple languages may be included |
| `env:Node` | URI identifying the SOAP node where the error occurred |
| `env:Role` | The role of the SOAP node at the time the error occurred |
| `env:Detail` | Detailed application-specific XML content |

SOAP 1.2 defines the following primary Fault codes:

- `env:VersionMismatch`: An unrecognized or unsupported Envelope version was received.
- `env:MustUnderstand`: A mandatory header targeting the current node could not be processed.
- `env:DataEncodingUnknown`: Encountered an `encodingStyle` value that must be understood but is not supported.
- `env:Sender`: The message is malformed or missing required information; the sender typically needs to fix the request.
- `env:Receiver`: An error occurred on the receiving side or during processing, not necessarily requiring changes to the request content.

Example SOAP 1.2 Fault for a backend failure:

~~~xml
<env:Fault xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    <env:Code>
        <env:Value>env:Receiver</env:Value>
    </env:Code>
    <env:Reason>
        <env:Text xml:lang="vi">Không thể xử lý đơn hàng lúc này</env:Text>
        <env:Text xml:lang="en">Order service is temporarily unavailable</env:Text>
    </env:Reason>
</env:Fault>
~~~

For a SOAP 1.2 endpoint over HTTP, a `Sender` fault typically maps to HTTP 400; a `Receiver` fault typically maps to HTTP 500 per the binding. HTTP-layer errors such as wrong media type, authentication failures, proxy issues, or connection errors may produce non-SOAP responses, so do not assume every HTTP 4xx/5xx contains an `env:Fault`.

### 5.1. Comparing Fault 1.1 and 1.2

| Requirement | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Error due to invalid request | `soap:Client` | `env:Sender` |
| Server-side processing error | `soap:Server` | `env:Receiver` |
| Human-readable description | `faultstring` | `env:Reason/env:Text` |
| Detailed error for client | `detail` | `env:Detail` |
| Hierarchical / business error codes | Can create custom QName codes or leverage `detail` | Nested `env:Subcode` and `env:Detail` |
| Faulting node | `faultactor` | `env:Node` and `env:Role` |
| Multilingual support | `faultstring` with `xml:lang` | Multiple `env:Text` elements with respective `xml:lang` |

SOAP 1.2 Fault **does not merely rename** `faultcode` to `Code`: it introduces nested structures and different constraints. A client that only knows how to look up `faultstring` or `detail` in SOAP 1.1 format may fail to parse a SOAP 1.2 Fault.

### 5.2. Error Details Should Be a Stable Contract

For contract-first services, design the business error payload `ord:ValidationError` in XSD, including the error code, violating field, and an appropriate message. This part can remain consistent across SOAP versions, even though the **Fault wrapper** differs.

For example:

~~~xml
<ord:ValidationError xmlns:ord="urn:example:orders:v1">
    <ord:code>ORDER_NOT_FOUND</ord:code>
    <ord:field>orderId</ord:field>
    <ord:message>Order not found</ord:message>
</ord:ValidationError>
~~~

Never send stack traces, internal file paths, access tokens, certificate details, or sensitive system internals in Faults returned to clients. For security errors such as invalid signatures or missing WS-Security tokens, the error codes and response content must also comply with the WS-Security specification and the corresponding integration policy.

## 6. Mandatory Processing Headers: `actor`, `role`, `mustUnderstand`

SOAP does more than wrap a Body. In enterprise integration, the Header often carries a correlation ID, routing information, or WS-Security. SOAP defines rules specifying **which node must process a header** and how to behave if it does not understand it.

### SOAP 1.1

~~~xml
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
             xmlns:sec="urn:example:security:v1">
    <sec:SecurityInfo soap:mustUnderstand="1">
        <sec:requestId>req-009</sec:requestId>
    </sec:SecurityInfo>
</soap:Header>
~~~

In SOAP 1.1, `actor` can be used to identify the target SOAP node. If `actor` is absent, the header is aimed at the ultimate receiver under the SOAP 1.1 processing model. `mustUnderstand="1"` means the targeted receiving node must understand and process the header according to its rules; otherwise, it must generate a `MustUnderstand` Fault.

### SOAP 1.2

~~~xml
<env:Header
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:sec="urn:example:security:v1">
    <sec:SecurityInfo
        env:mustUnderstand="true"
        env:role="http://www.w3.org/2003/05/soap-envelope/role/ultimateReceiver">
        <sec:requestId>req-009</sec:requestId>
    </sec:SecurityInfo>
</env:Header>
~~~

SOAP 1.2 uses `role` instead of `actor`, and adds `relay` to govern how unprocessed headers are forwarded in certain situations. The boolean value for `mustUnderstand` can use `true`/`false` or `1`/`0` per SOAP 1.2's XML Schema boolean type.

**Do not copy a 1.1 header verbatim to 1.2.** If the Header is digitally signed via WS-Security/XML Signature, changing the namespace, node position, or content can also affect the signature. Both SOAP processing and XML security must be reconfigured and retested when switching versions.

## 7. SOAP Version, WSDL, and Spring Web Services

Spring-WS is a framework for building SOAP services centered on XML payloads and XSD/WSDL contracts. A typical endpoint routes based on the **QName of the first payload element in the Body**, whereas accepting SOAP 1.1 or SOAP 1.2 depends on the SOAP message factory, transport configuration, and published binding.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Matching Content-Type?"}
    B -- "No" --> X["HTTP layer / media type error"]
    B -- "Yes" --> C{"Correct Envelope namespace / SOAP version?"}
    C -- "No" --> Y["Version error or rejected during parsing"]
    C -- "Yes" --> D["Process Header and mustUnderstand"]
    D --> E["Read Body, determine payload QName"]
    E --> F["XSD validation if enabled"]
    F --> G["Spring-WS @Endpoint"]
    G --> H["Version-matched Response or SOAP Fault"]
~~~

The diagram illustrates key decision points; the exact validation order depends on the stack and deployment configuration. For instance, an implementation may reject `Content-Type` before reading the XML.

### 7.1. Choosing the SOAP Version for the SAAJ Message Factory

In a Spring-WS application using `SaajSoapMessageFactory`, you can configure the SOAP version to create/read:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
@EnableWs
public class SoapWebServiceConfig {

    @Bean(name = "messageFactory")
    public SaajSoapMessageFactory messageFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_12);
        return factory;
    }
}
~~~

The example above illustrates configuring **SOAP 1.2** in a compatible Spring-WS application. If SOAP 1.1 is needed, use `SoapVersion.SOAP_11` and publish an appropriate 1.1 binding. In projects with different library/SAAJ versions, message factory initialization and servlet configuration may require adjustments; verify via integration tests.

Changing a single configuration line does not mean a protocol migration is complete. The client, server, WSDL, and intermediary components must all agree on the version.

### 7.2. WSDL Binding Must Match the Version

In WSDL 1.1, `soap:binding` typically indicates a SOAP 1.1 binding, while `soap12:binding` in the corresponding extension can indicate SOAP 1.2:

~~~xml
<!-- WSDL 1.1 excerpt: illustrating a SOAP 1.1 binding -->
<wsdl:binding name="OrderSoap11Binding" type="tns:OrderPortType"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:tns="urn:example:orders:v1"
              xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <!-- corresponding wsdl:operation and soap:operation/soap:body -->
</wsdl:binding>

<!-- WSDL 1.1 excerpt: illustrating a SOAP 1.2 binding extension -->
<wsdl:binding name="OrderSoap12Binding" type="tns:OrderPortType"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:tns="urn:example:orders:v1"
              xmlns:soap12="http://schemas.xmlsoap.org/wsdl/soap12/">
    <soap12:binding style="document"
                    transport="http://schemas.xmlsoap.org/soap/http"/>
    <!-- corresponding wsdl:operation and soap12:operation/soap12:body -->
</wsdl:binding>
~~~

These two snippets only illustrate how binding namespaces differ; they are **not complete WSDLs**. A real WSDL needs complete `types`, `message`, `portType`, `binding`, `service`, and matching operation/input/output definitions.

When generating WSDL from XSD with Spring-WS or publishing a hand-written WSDL, verify:

- Whether the SOAP version declared in the **binding/port** matches the runtime configuration.
- Whether request/response element namespaces and names match the XSD.
- Whether the Action URI, endpoint address, and document/literal style fit the clients that must be supported.
- Whether client-generation tools (JAX-WS, .NET/WCF, or other integration products) actually support the SOAP 1.2 binding extension being used.

**Document/literal** is the common choice for contract-first services, enabling payloads to be cleanly described with XSD. It is a representation and binding style, **not another name for SOAP 1.1 or SOAP 1.2**.

### 7.3. Endpoint Routing by Payload QName

Example endpoint handling `GetOrderRequest`:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class GetOrderEndpoint {

    private static final String NAMESPACE = "urn:example:orders:v1";
    private final OrderService orderService;

    public GetOrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NAMESPACE, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        return orderService.getOrder(request);
    }
}
~~~

This illustrative code assumes `GetOrderRequest` and `GetOrderResponse` have been generated/mapped by JAXB with appropriate marshalling configured. Routing via `@PayloadRoot` only inspects the payload QName, so it **does not automatically detect or fix SOAP version mismatches**. An incorrect `Content-Type` or Envelope namespace can cause the request to be rejected before reaching the endpoint.

### 7.4. Mapping Exceptions to SOAP Faults

Spring-WS provides exception resolvers to convert exceptions into SOAP Faults. For example, an annotated business exception:

~~~java
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid order request"
)
public class InvalidOrderException extends RuntimeException {

    public InvalidOrderException(String message) {
        super(message);
    }
}
~~~

When `SoapFaultAnnotationExceptionResolver` is registered and handles this exception, the framework can generate the sender-side fault code corresponding to the message's SOAP version, such as `Client` (SOAP 1.1) or `Sender` (SOAP 1.2). Separate configuration is required if you want a `detail`/`Detail` payload with structured business errors; the annotation only illustrates selecting the basic Fault code and message.

For infrastructure errors, choose a receiver-side fault (`Server`/`Receiver`) and a client-safe message. Do not return business errors as HTTP 200 with a pseudo-success payload, as doing so makes it difficult for clients to distinguish real results from errors.

### 7.5. SOAP Clients Must Use Matching Factories and Headers

A Spring-WS client using `WebServiceTemplate` must marshal/unmarshal XML according to the JAXB binding while sending the correct SOAP version:

~~~java
SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
factory.setSoapVersion(SoapVersion.SOAP_12);
factory.afterPropertiesSet();

WebServiceTemplate template = new WebServiceTemplate(factory);
template.setMarshaller(jaxbMarshaller);
template.setUnmarshaller(jaxbMarshaller);

Object response = template.marshalSendAndReceive(
    "https://api.example.test/services/orders",
    getOrderRequest
);
~~~

The example assumes `jaxbMarshaller` is already configured and `getOrderRequest` is a marshalable object/JAXB element. For SOAP 1.1, a service requiring a specific `SOAPAction` can use a callback:

~~~java
Object response = template.marshalSendAndReceive(
    "https://api.example.test/services/orders",
    getOrderRequest,
    new SoapActionCallback("urn:example:orders:v1/GetOrder")
);
~~~

The second snippet applies when the client is configured with a SOAP 1.1 message factory and imports the corresponding Spring-WS callback. For SOAP 1.2, check how your SOAP library/transport sets the `action` parameter in the media type per the WSDL and partner requirements, rather than blindly copying SOAP 1.1 `SOAPAction` header rules.

## 8. Integration Troubleshooting Scenarios

### Scenario A: SOAP Body Matches XSD, but Server Returns HTTP 415

**Symptom:** The request sends a `GetOrderRequest` with valid business structure, but the server reports unsupported media type.

**Check:** Compare the contract version published by the endpoint against the actual `Content-Type`. If the server only accepts SOAP 1.2 while the client is sending `text/xml`, switch to `application/soap+xml` and use the corresponding SOAP 1.2 Envelope.

**Takeaway:** Passing XSD validation (if testing the payload in isolation) does not prove that the SOAP/HTTP request is valid.

### Scenario B: Client Changed `Content-Type`, Yet Still Gets VersionMismatch

**Symptom:** The HTTP header specifies `application/soap+xml`, but the XML still contains:

~~~xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
~~~

**Cause:** The Envelope namespace still belongs to SOAP 1.1. You must reconstruct the SOAP message for the right version, including `Envelope`, `Header`, `Body`, and Fault mechanisms.

### Scenario C: SOAP 1.2 Server Returns an Error, but Client Looks for `faultstring`

**Symptom:** The client fails to read the error content because it only extracts `/Envelope/Body/Fault/faultstring`.

**Cause:** SOAP 1.2 uses `env:Reason/env:Text` and has no SOAP 1.1-style `faultstring`. Use a version-aware SOAP library or a parser that selects XPath/QName expressions based on the appropriate namespace.

### Scenario D: Request Includes a WS-Security Header and Fails with MustUnderstand

**Symptom:** The server returns a `MustUnderstand` Fault.

**Check:** Which header has `mustUnderstand`, which role/actor it targets, whether the WS-Security interceptor is enabled, and whether the Envelope version matches the security pipeline. If digitally signed, verify canonicalization and XML Signature validation along with the partner's certificate/trust configuration.

**Takeaway:** A SOAP endpoint can parse the Body cleanly and still have to reject the message because a mandatory header was not processed.

### Scenario E: SOAP Fault Is Replaced by an HTML Page from a Proxy

**Symptom:** The client receives HTTP 500 with an HTML body instead of a `soap:Fault`/`env:Fault`.

**Possible Cause:** A reverse proxy, load balancer, web server, or servlet container returned an error before the SOAP stack could construct a Fault. Inspect the status, `Content-Type`, actual response code, and infrastructure logs. You cannot force a SOAP parser to read HTML as a SOAP Fault.

## 9. SOAP 1.1/1.2 Interoperability Testing

A useful test suite should cover the **success path**, **fault path**, and **combined version/header errors**. Do not test Java endpoints with unit tests alone; send and receive HTTP messages like an external system.

| Test Case | Request | Expected Result |
|---|---|---|
| SOAP 1.1 success | Envelope 1.1, `text/xml`, appropriate SOAPAction | SOAP 1.1 response and XSD-valid payload if service supports 1.1 |
| SOAP 1.2 success | Envelope 1.2, `application/soap+xml` | SOAP 1.2 response and XSD-valid payload if service supports 1.2 |
| Wrong media type | Envelope 1.2 with `text/xml` | Rejected or corresponding error returned; must not be treated as success |
| Wrong Envelope namespace | SOAP 1.1 namespace sent to a 1.2-only endpoint | Rejected / VersionMismatch per stack behavior |
| Data error | Send invalid orderId | Corresponding SOAP Fault with consistent code, reason, and detail |
| Backend error | Simulate unavailable dependency | Receiver-side SOAP Fault; no stack trace or credentials exposed |
| Unrecognized header | Header targeting endpoint with `mustUnderstand` enabled and no handler | `MustUnderstand` Fault |
| QName check | Change prefix while keeping namespace | Behavior unchanged when QName is unchanged |
| Independent client | .NET client or non-Java SOAP client | Successfully exchanges messages and decodes Faults properly |
| WSDL compatibility | Generate client from published WSDL | Bindings and operations actually match runtime behavior |

`curl` can be used to inspect raw HTTP headers and SOAP responses (for example, `request-soap11.xml`/`request-soap12.xml` are test fixtures, not files created by the command snippet):

~~~bash
# SOAP 1.1
curl -i -X POST "https://api.example.test/services/orders" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1/GetOrder"' \
  --data-binary @request-soap11.xml

# SOAP 1.2
curl -i -X POST "https://api.example.test/services/orders" \
  -H 'Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/GetOrder"' \
  --data-binary @request-soap12.xml
~~~

For automated testing in Spring-WS, use the SOAP request/response testing utilities supported by your project while asserting **Envelope namespace, SOAP version, HTTP Content-Type, fault code, XSD payload, and Fault content**. Expectations for HTTP status must reflect the actual binding and test conditions, especially for errors returned by infrastructure before the SOAP stack.

## 10. Design Checklist for Contract-First Implementation

When building enterprise SOAP services with Spring-WS, every protocol-layer decision should be documented clearly in the implementation contract:

1. Choose SOAP 1.1 or SOAP 1.2 based on partner requirements and client/server capabilities; if both must be supported, clearly design the bindings/ports and implementation for each version.
2. Publish unified WSDL/XSD artifacts: payload QName, action, endpoint URI, XML Schema, document/literal binding, and business errors.
3. Configure the message factory to match the SOAP version rather than leaving it to defaults.
4. Handle SOAP Faults via exception resolvers, distinguishing sender errors from receiver errors; describe business details using a stable XML structure.
5. Validate schemas and namespaces at the SOAP boundary; handle `mustUnderstand` headers with appropriate interceptors.
6. For WS-Security, certificates, XML signing, and encryption, verify the exact XML namespaces/elements processed by the security pipeline.
7. Run interoperability tests with representative partner clients, including error scenarios and non-SOAP HTTP responses.

### Key Takeaways

- **The SOAP Envelope namespace** determines the version: `http://schemas.xmlsoap.org/soap/envelope/` for SOAP 1.1 and `http://www.w3.org/2003/05/soap-envelope` for SOAP 1.2.
- SOAP 1.1 over HTTP commonly uses **`text/xml` + `SOAPAction` header**; SOAP 1.2 uses **`application/soap+xml`** with an optional `action` parameter.
- SOAP 1.1 Faults use `faultcode`/`faultstring`/`detail`; SOAP 1.2 Faults use `Code`/`Reason`/`Detail` and optionally `Subcode`.
- WSDL/XSD defines the contract, JAXB maps the payload, and Spring-WS processes the SOAP message; **all three must align in version and binding** for reliable integration.

**Self-check question:** A partner sends `Content-Type: application/soap+xml`, a SOAP Envelope in the SOAP 1.1 namespace, and an XSD-valid business payload. What will you inspect and fix first? If processing fails due to a data error, how will the returned SOAP Fault differ between SOAP 1.1 and SOAP 1.2?
