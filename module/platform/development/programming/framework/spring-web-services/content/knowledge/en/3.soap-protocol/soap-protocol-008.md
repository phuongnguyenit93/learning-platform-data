# SOAP over HTTP and the Independence Between Message and Transport

## 1. The Problem: SOAP Is a Message, HTTP Is One Way to Transport It

Suppose an inventory management system provides a `GetStock` operation for partners to look up stock by product SKU. Partners may invoke the system over HTTP. However, if the enterprise moves part of its integration to a message queue, two responsibilities must be separated:

- **SOAP** defines how the XML message is structured: `Envelope`, `Header`, `Body`, processing rules, and `Fault`.
- **Transport** moves the message between systems: HTTP is a common choice; other transport models such as messaging via JMS or email require corresponding bindings and supporting conventions.

This is especially important in the **SPRING_WEB_SERVICES** module: learning **contract-first** SOAP service development with XSD/WSDL, JAXB mapping, writing endpoints and SOAP clients, while handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise integration testing. To design reliably, you must first understand **which parts belong to the SOAP contract, which parts belong to HTTP, and which parts depend on the Spring-WS implementation**.

**Learning objectives:**

1. Read a SOAP request/response inside an HTTP request/response and distinguish the two layers.
2. State accurately the differences between SOAP 1.1 and SOAP 1.2 over HTTP.
3. Explain the message-model independence of SOAP from transport, along with the limits of that independence.
4. Show the relationship among XSD, WSDL, HTTP binding, SOAPAction, and Spring-WS.
5. Diagnose HTTP errors, SOAP processing errors, and contract errors without conflating them.

## 2. Viewing the Architecture Layer by Layer

```mermaid
flowchart TB
    A["Business contract: XSD / WSDL"] --> B["SOAP message: Envelope, Header, Body, Fault"]
    B --> C["SOAP binding: rules mapping SOAP onto transport"]
    C --> D["HTTP request / response"]
    C --> E["JMS message / destination (when configured and supported)"]
    D --> F["Endpoint or SOAP receiver"]
    E --> F
```

In this model, the **data contract** describes the request/response from a business standpoint; the **SOAP envelope** is the message structure; and the **binding** defines how SOAP is sent, received, and interpreted over a specific medium. HTTP also brings its own `POST` method, URLs, headers, status codes, and connection mechanics.

Do not interpret this diagram as meaning you can simply swap a URL string to run SOAP over any protocol. A JMS binding must be supported by both client and server, and must define destinations, response correlation, error handling, security, and delivery semantics.

| Question | Which Layer? | Example |
| --- | --- | --- |
| What SKU does the request need and how is quantity returned? | XSD/WSDL and business logic | `GetStockRequest` containing `sku` |
| Which XML wrapper has `Envelope`, `Header`, and `Body`? | SOAP | `soap:Body` containing `GetStockRequest` |
| Which address is the request sent to? | Transport / deployment | `https://inventory.example.org/ws` |
| Which method, media type, and status code does HTTP use? | SOAP-over-HTTP binding / HTTP | `POST`, `Content-Type`, `200` |
| How are processing/business errors described in SOAP? | SOAP Fault and error contract | `soap:Fault`, `detail` |
| Is authentication done via TLS or XML signatures? | Transport or message security | HTTPS/mTLS and WS-Security |

## 3. SOAP Structure Is Independent of HTTP Headers

A SOAP 1.1 envelope has the general form:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:inventory:v1">
    <soap:Header>
        <inv:CorrelationId>corr-982</inv:CorrelationId>
    </soap:Header>
    <soap:Body>
        <inv:GetStockRequest>
            <inv:sku>SKU-100</inv:sku>
        </inv:GetStockRequest>
    </soap:Body>
</soap:Envelope>
```

Each component has a distinct role:

- `Envelope` is the root element of the SOAP message; its namespace determines the SOAP version.
- `Header` is optional, holding *SOAP header blocks* for cross-cutting concerns such as processing metadata, message routing, or WS-Security (per the relevant specification).
- `Body` is required, holding content intended for the ultimate receiver; in common document/literal SOAP, the business element is a payload defined by XSD.
- `Fault`, if present per the SOAP version's rules, represents a **SOAP** processing error and resides inside `Body`.

### 3.1. HTTP Headers Are Not SOAP Headers

When sending the envelope above over HTTP, the request can have two header layers:

```text
HTTP request
├── Request line: POST /ws HTTP/1.1
├── HTTP headers: Host, Content-Type, SOAPAction, Authorization, ...
└── HTTP body
    └── XML SOAP Envelope
        ├── SOAP Header: inv:CorrelationId, wsse:Security, ...
        └── SOAP Body: inv:GetStockRequest
```

| Comparison Point | HTTP Header | SOAP Header |
| --- | --- | --- |
| Location | Outside the XML envelope, part of the HTTP message | Inside `soap:Envelope` |
| Syntax | Names and values per HTTP rules | Namespaced XML elements |
| Lifecycle | Tied to a single HTTP transfer | Tied to the SOAP message |
| Examples | `Content-Type`, `Authorization` | `wsse:Security`, `inv:CorrelationId` |
| When switching transport | Must be mapped/replaced with a corresponding mechanism | Can be preserved at the SOAP level if supported by the receiver |

For example, `Authorization: Bearer ...` is an HTTP header, while a token inside `wsse:Security` is SOAP Header data. They differ in location, security rules, and handling. **Never assume an HTTP header automatically becomes a SOAP Header when moving to JMS.**

## 4. SOAP 1.1 over HTTP: A Complete Request–Response Cycle

This is an illustrative example assuming an endpoint serving SOAP 1.1 at `/ws`, with payload declared by XSD in namespace `urn:example:inventory:v1`.

### 4.1. HTTP Request Containing a SOAP 1.1 Envelope

```http
POST /ws HTTP/1.1
Host: inventory.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:inventory:v1:GetStock"

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:inventory:v1">
    <soap:Body>
        <inv:GetStockRequest>
            <inv:sku>SKU-100</inv:sku>
        </inv:GetStockRequest>
    </soap:Body>
</soap:Envelope>
```

Layer-by-layer breakdown:

| Component | Meaning |
| --- | --- |
| `POST /ws HTTP/1.1` | HTTP request sending data to the `/ws` path |
| `Host` | Target HTTP server host |
| `Content-Type: text/xml; charset=utf-8` | Standard media type for SOAP 1.1 over HTTP, with UTF-8 encoding |
| `SOAPAction: "..."` | HTTP header from the SOAP 1.1 HTTP binding indicating request intent; value must match contract/config if the receiver uses it for routing |
| Blank line after headers | Boundary between HTTP headers and HTTP body |
| `soap:Envelope` | XML SOAP message, model-independent from HTTP header structure |
| `inv:GetStockRequest` | Business payload element in the contract namespace |

**SOAPAction is not the SOAP Body name.** It is a hint carried in a SOAP 1.1 HTTP header. One server may use action for inspection/routing, while a Spring-WS endpoint routes by the QName of the payload root element. Therefore, you cannot rely on `SOAPAction` alone to conclude that the request conforms to the XSD.

In SOAP 1.1 over HTTP, the specification states clients use the `SOAPAction` header; its value may be a quoted URI or an empty string depending on the contract. Some legacy SOAP stacks have quirks, making interoperability testing with partners essential.

### 4.2. HTTP Response Containing a SOAP 1.1 Response

```http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:inventory:v1">
    <soap:Body>
        <inv:GetStockResponse>
            <inv:quantity>42</inv:quantity>
        </inv:GetStockResponse>
    </soap:Body>
</soap:Envelope>
```

HTTP `200 OK` signals that the request succeeded at the HTTP level. The response itself must still be verified for a valid SOAP Envelope, correct version, expected response element, and XSD validity.

Not every HTTP `200` means business data is valid: the server could return XML violating the contract or the client could misparse it. Similarly, upon receiving `500`, inspect the response body to distinguish a valid SOAP Fault from an infrastructure error returning HTML or plain text.

## 5. SOAP 1.2 over HTTP: Differences from SOAP 1.1

SOAP 1.2 still has `Envelope`/`Header`/`Body`, but the **envelope namespace, HTTP media type, and action representation** differ from SOAP 1.1.

```http
POST /ws HTTP/1.1
Host: inventory.example.org
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:inventory:v1:GetStock"

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
    xmlns:inv="urn:example:inventory:v1">
    <soap:Body>
        <inv:GetStockRequest>
            <inv:sku>SKU-100</inv:sku>
        </inv:GetStockRequest>
    </soap:Body>
</soap:Envelope>
```

### 5.1. Quick Comparison Table

| Criterion | SOAP 1.1 over HTTP | SOAP 1.2 over HTTP |
| --- | --- | --- |
| SOAP Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common media type | `text/xml` | `application/soap+xml` |
| Where action is carried per binding | HTTP `SOAPAction` header | `action` parameter of `Content-Type`, when present |
| Top-level SOAP fault code names | `Client` / `Server` | `Sender` / `Receiver` |
| SOAP model | SOAP 1.1 Note | SOAP 1.2 Recommendation, with a more formalized binding model |

**Do not change a single detail to "upgrade" SOAP 1.1 to 1.2.** Changing only `Content-Type` while keeping the old envelope namespace creates a conflict between the message and its version declaration. Client and server must agree on the SOAP version, HTTP binding, WSDL, and processor.

In SOAP 1.2, the media type's `action` parameter is optional per the applicable conventions; it **does not imply a requirement to send a SOAP 1.1-style `SOAPAction` header**. If the integration uses WS-Addressing, `wsa:Action` is a SOAP header under the WS-Addressing specification; it relates semantically to the operation, yet lives in a different layer and must follow its own rules.

### 5.2. HTTP POST Is Common, Not the Definition of SOAP

Most document/literal request–response SOAP services use `POST` because they send an XML envelope in the HTTP body. The SOAP 1.2 HTTP binding also describes using HTTP `GET` for specific information-retrieval cases, yet **there is no rule saying "every SOAP request can switch from POST to GET."** Which methods are permitted depends on the binding, message exchange pattern, and actual contract/implementation.

## 6. HTTP Status and SOAP Fault Are Two Error-Reporting Layers

A request can fail at different points:

```mermaid
flowchart TD
    A["SOAP client sends HTTP request"] --> B{"Reaches HTTP endpoint?"}
    B -- "No" --> C["Connection error, DNS, TLS, timeout..."]
    B -- "Yes" --> D{"HTTP accepts request?"}
    D -- "No" --> E["HTTP status such as 401, 404, 415..."]
    D -- "Yes" --> F{"SOAP processing succeeds?"}
    F -- "No" --> G["SOAP Fault if SOAP stack can build one"]
    F -- "Yes" --> H["SOAP response or ack per MEP/binding"]
```

| Scenario | Typical Symptom | Investigation Direction |
| --- | --- | --- |
| Cannot connect to server | DNS, timeout, connection refused | Network, proxy, DNS, firewall, endpoint URI |
| TLS handshake failed | Certificate / hostname verification failure | Truststore, keystore, certificate chain, hostname |
| Unauthenticated / unauthorized at HTTP layer | `401` or `403` | HTTP auth, tokens, reverse proxy, access policies |
| Wrong URL/method/media type | `404`, `405`, `415` | HTTP route, `POST`, `Content-Type`, SOAP version |
| Invalid SOAP Envelope/contract | SOAP Fault or error from schema validator/dispatcher | Namespace, XSD, payload root, SOAP binding |
| Business throws exception mapped to SOAP Fault | SOAP Envelope containing `Fault` | `faultcode`/`faultstring` or `Code`/`Reason`/`Detail` |

### 6.1. SOAP 1.1 Fault Example

An illustrative Fault message:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="urn:example:inventory:errors:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid SKU</faultstring>
            <detail>
                <err:ValidationError>
                    <err:field>sku</err:field>
                    <err:reason>missing</err:reason>
                </err:ValidationError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Per the SOAP 1.1 HTTP binding, SOAP processing errors are represented with HTTP `500 Internal Server Error` and a SOAP Fault in the body. In practice, intermediaries or implementations may deviate from the spec, so **still check HTTP status, `Content-Type`, and the XML body**; never assume every `500` response contains a SOAP Fault.

SOAP 1.2 uses a different `Fault` structure: for instance, `Code/Value` carries `env:Sender` or `env:Receiver`, `Reason/Text` carries the description, and `Detail` carries optional error data. The SOAP 1.2 HTTP binding defines rules mapping fault types to HTTP status codes; do not blindly apply SOAP 1.1 Fault rules to SOAP 1.2.

### 6.2. Example of HTTP 500 Without a SOAP Fault

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/html; charset=utf-8

<html><body>Gateway error</body></html>
```

This is an **HTTP/infrastructure error** from the SOAP client's perspective: the body is not a SOAP envelope. Trying to parse this HTML as a `soap:Fault` will trigger secondary errors and obscure the root cause.

### 6.3. HTTP 200 and Retries Do Not Imply Safe Transactions

SOAP-over-HTTP typically uses `POST`. If an HTTP timeout occurs **after the server has processed the request** but **before the client receives the response**, the client cannot know for sure whether the operation failed. Resending an order-creation or payment command can execute the action twice.

Therefore, when designing enterprise integrations, account for:

- **Idempotency** for operations with side effects: a unique request ID, persisting processing outcomes, and rejecting or returning the cached result on duplicate submissions.
- **Request–response correlation** using a transaction ID in the contract or SOAP Header; never assume an HTTP connection ID represents a business transaction.
- **Timeouts/retries** tailored to the nature of the operation; do not blindly retry every `500` error or timeout.

## 7. What Does "Transport Independence" Mean—and What Does It Not Mean?

Architectural independence means SOAP **is not identical to HTTP**. SOAP defines message structure and processing rules, while the **transport binding** defines how messages travel over a specific channel.

### 7.1. What Can Stay the Same

Consider the same contract-defined stock lookup request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:inventory:v1">
    <soap:Body>
        <inv:GetStockRequest>
            <inv:sku>SKU-100</inv:sku>
        </inv:GetStockRequest>
    </soap:Body>
</soap:Envelope>
```

If both ends support the corresponding SOAP binding, the following **can** remain consistent:

1. **SOAP message model**: `Envelope`, `Body`, and header blocks supported by both parties.
2. **Data contract**: Request/response QNames, XSD element structures, validation rules.
3. **Business semantics**: `GetStockRequest` queries stock for a SKU and responds with the promised data types.
4. **Part of application processing**: XSD validation logic, JAXB conversions, and payload or SOAP Header handling if not coupled to HTTP APIs.

This **does not guarantee** the transmitted bytes stay 100% identical: XML serialization, namespace prefixes, encoding, packaging, attachments, and transport metadata may vary. XML signatures must also preserve canonicalization and integrity over the signed content.

### 7.2. What Must Be Redesigned or Additionally Configured

| Aspect | Over HTTP | Over JMS or Message-Based Transport |
| --- | --- | --- |
| Destination address | HTTP(S) endpoint URL | Destination/queue/topic and connection settings |
| Transport-layer metadata | HTTP headers, `Content-Type`, `SOAPAction` in SOAP 1.1 HTTP binding | Messaging system properties/headers; custom binding conventions |
| Send/receive model | Common HTTP request–response | May be asynchronous; requires reply destination/correlation by design |
| Transport error reporting | HTTP status, network/TLS errors | Broker, delivery, acknowledgment, dead-letter errors |
| Retry/delivery | Client/proxy retries, timeouts | Redelivery, acknowledgment, duplicate delivery |
| Channel security | TLS, mTLS, HTTP auth | Broker TLS, messaging authentication/ACLs |
| Spring-WS configuration | HTTP transport / `MessageDispatcherServlet` | Corresponding transport module and message sender/listener, if supported |

**Example:** Switching from HTTP to JMS eliminates the concept of HTTP `200 OK` for the same single exchange. If the business operation requires a reply, client and server must agree on how to receive responses, timeouts, and message correlation. The SOAP payload may keep the same structure, yet **delivery semantics** must be solved at the transport/application layer.

JMS is a Java messaging API; running SOAP over JMS typically relies on specific conventions or binding specifications. Do not assume every SOAP stack, WSDL tool, or partner supports SOAP/JMS identically. SMTP and other channels likewise require proper packaging, routing, and operational support.

### 7.3. WSDL Separates Business Declarations from Bindings and Endpoints

WSDL 1.1 separates concerns across distinct sections:

```mermaid
flowchart LR
    X["types / XSD"] --> M["message"]
    M --> P["portType: logical operations"]
    P --> B["binding: SOAP + transport + style/use"]
    B --> S["service / port: deployment address"]
```

- `types` and `message` describe the exchanged data.
- `portType` describes logical operations and their messages.
- `binding` describes how operations map onto a specific protocol/transport.
- `service`/`port` publishes the access location for that binding.

One contract can declare multiple bindings for the same logical interface if tooling and the runtime support it. However, adding a new binding is **concrete design and implementation work**, not an automatic property of SOAP.

## 8. Contract-First WSDL 1.1 Illustrating an HTTP Binding

The following example uses `document/literal`, a common organization in Spring-WS. For readability, the contract namespace is `urn:example:inventory:v1` and the URL is an **illustrative** development endpoint:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    name="InventoryService"
    targetNamespace="urn:example:inventory:v1"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:inventory:v1">

    <wsdl:types>
        <xs:schema
            targetNamespace="urn:example:inventory:v1"
            elementFormDefault="qualified">
            <xs:element name="GetStockRequest">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="sku" type="xs:string"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>
            <xs:element name="GetStockResponse">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="quantity" type="xs:int"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="GetStockInput">
        <wsdl:part name="parameters" element="tns:GetStockRequest"/>
    </wsdl:message>
    <wsdl:message name="GetStockOutput">
        <wsdl:part name="parameters" element="tns:GetStockResponse"/>
    </wsdl:message>

    <wsdl:portType name="InventoryPortType">
        <wsdl:operation name="GetStock">
            <wsdl:input message="tns:GetStockInput"/>
            <wsdl:output message="tns:GetStockOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="InventorySoap11HttpBinding"
                  type="tns:InventoryPortType">
        <soap:binding style="document"
                      transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetStock">
            <soap:operation soapAction="urn:example:inventory:v1:GetStock"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="InventoryService">
        <wsdl:port name="InventorySoap11HttpPort"
                   binding="tns:InventorySoap11HttpBinding">
            <soap:address location="http://localhost:8080/ws"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

Details to distinguish carefully:

| Declaration | Meaning |
| --- | --- |
| `xs:schema targetNamespace=...` | Namespace of the business payload |
| `wsdl:part element="tns:GetStockRequest"` | Message points to a global XSD element; payload name is not dictated by HTTP |
| `soap:binding style="document"` | Document-style organization of the SOAP body |
| `transport="http://schemas.xmlsoap.org/soap/http"` | URI identifying the **SOAP-over-HTTP transport binding**, not the host address to call |
| `soap:body use="literal"` | Body uses XML matching the schema/contract |
| `soap:operation soapAction=...` | Action value per SOAP 1.1 WSDL binding, used as a hint/basis for configuring HTTP SOAPAction |
| `soap:address location="http://localhost:8080/ws"` | Actual endpoint URL in this example |

The address `http://localhost:8080/ws` is strictly for local testing. Production environments typically use HTTPS with the appropriate domain/port. Changing `soap:address` from HTTP to HTTPS does not change the QNames of XSD elements; however, the client must connect over TLS and validate certificates properly.

## 9. Spring Web Services: Where SOAP Is Processed and Where HTTP Is Configured

### 9.1. Spring-WS Endpoints Process the SOAP Payload

In Spring-WS, endpoints can route by the **QName of the payload element**, decoupled from URLs and HTTP headers.

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class InventoryEndpoint {

    private static final String NAMESPACE = "urn:example:inventory:v1";
    private final InventoryService inventoryService;

    public InventoryEndpoint(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @PayloadRoot(namespace = NAMESPACE, localPart = "GetStockRequest")
    @ResponsePayload
    public GetStockResponse getStock(@RequestPayload GetStockRequest request) {
        int available = inventoryService.getAvailableQuantity(request.getSku());

        GetStockResponse response = new GetStockResponse();
        response.setQuantity(available);
        return response;
    }
}
```

This illustrates the **payload dispatch mechanism**; `InventoryService` and the request/response classes are illustrative types that must be defined or generated from XSD in a real project. With JAXB, configure an appropriate marshaller/unmarshaller; depending on code generation, root elements may be declared via annotations or `ObjectFactory`/`JAXBElement`.

The annotation:

```java
@PayloadRoot(namespace = "urn:example:inventory:v1",
             localPart = "GetStockRequest")
```

matches the element:

```text
{urn:example:inventory:v1}GetStockRequest
```

Whether the client XML uses `<inv:GetStockRequest>` or a default namespace, Spring-WS matches on the qualified name (URI + local name) when using `@PayloadRoot`. The HTTP method does not determine the payload name.

In a standard SOAP-over-HTTP deployment, `MessageDispatcherServlet` receives the HTTP request, creates a `WebServiceMessage` via the message factory, and hands it off to endpoint mapping/adapters. Spring-WS SOAP interceptors can process the message in this pipeline; business code does not need to manually parse `HttpServletRequest` to extract the SOAP Body.

### 9.2. Spring-WS Client with `WebServiceTemplate`

Example calling SOAP 1.1 per the contract above (assuming `webServiceTemplate` has a message factory, JAXB marshaller/unmarshaller, and HTTP message sender configured):

```java
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class InventorySoapClient {

    private final WebServiceTemplate webServiceTemplate;

    public InventorySoapClient(WebServiceTemplate webServiceTemplate) {
        this.webServiceTemplate = webServiceTemplate;
    }

    public GetStockResponse getStock(String sku) {
        GetStockRequest request = new GetStockRequest();
        request.setSku(sku);

        return (GetStockResponse) webServiceTemplate.marshalSendAndReceive(
            "https://inventory.example.org/ws",
            request,
            new SoapActionCallback("urn:example:inventory:v1:GetStock")
        );
    }
}
```

`WebServiceTemplate` handles sending/receiving SOAP messages and mapping objects via configured components. `SoapActionCallback` illustrates setting the SOAP action on the request; for SOAP 1.1/HTTP the action is sent per the binding's header rule, whereas SOAP 1.2 requires the corresponding message factory and media type. **Do not treat this callback as a substitute for configuring the right SOAP version.**

The configuration cleanly separates responsibilities:

| Spring-WS Component | Responsibility |
| --- | --- |
| `WebServiceTemplate` | Coordinates client-side message send/receive, callbacks, and errors |
| `WebServiceMessageFactory`, e.g. `SaajSoapMessageFactory` | Creates SOAP messages with the appropriate version |
| JAXB marshaller/unmarshaller, e.g. `Jaxb2Marshaller` | Converts Java objects ↔ XML payloads per binding |
| `WebServiceMessageSender` | Sends messages over a concrete transport; e.g. HTTP sender config |
| `@Endpoint`, `@PayloadRoot` | Receives and routes requests by payload inside Spring-WS |
| `EndpointInterceptor` | Intercepts the message pipeline: logging, validation/observation, cross-cutting logic |

If replacing HTTP with another transport, you must choose a module/sender/listener actually supported by Spring-WS and your deployment environment. JAXB inputs and endpoint logic can remain useful, yet endpoint addressing, response correlation, timeouts, security, and fault handling must all be revisited. **You cannot simply swap `https://...` for `jms:...` and assume the integration will work.**

### 9.3. Separating HTTP Checks from SOAP Checks

A reverse proxy can block a request before it ever reaches `MessageDispatcherServlet`, for instance due to TLS, body size, or HTTP authentication. An `EndpointInterceptor` only runs once the message reaches that stage in Spring-WS. Thus, for troubleshooting, logs need visibility at the right layer:

- HTTP access logs: URI, method, status, duration, correlation metadata (avoid leaking tokens).
- SOAP/application logs: payload root QName, SOAP version, action if present, business correlation ID, validation results, and Faults.
- Infrastructure logs: TLS/proxy, connection pools, timeouts, networking.

In systems handling sensitive data, never unconditionally log entire `wsse:Security` blocks, passwords, tokens, or personal payloads.

## 10. Systematically Testing SOAP over HTTP

### 10.1. Sending SOAP 1.1 Manually

Save the SOAP 1.1 request XML body from section 4 into an illustrative file `get-stock-soap11.xml`, then call it from a terminal (`localhost` assumes a running local service):

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:inventory:v1:GetStock"' \
  --data-binary @get-stock-soap11.xml
```

Depending on your shell, quoting/line-continuation syntax differs; on Windows PowerShell use `curl.exe` when invoking curl directly. This command only illustrates posting an HTTP body from a file; it does not create a contract or start a server.

Verification sequence:

1. Check the response **HTTP status** and `Content-Type`.
2. Confirm the response is a SOAP Envelope XML and matches the **correct SOAP version**.
3. If there is a `Fault`, read the fault code, string/reason, and `detail`; do not look solely at HTTP `500`.
4. If successful, verify the response root QName, XSD structure, and business data.
5. Compare the sent `SOAPAction` against the WSDL and how the endpoint/server routes requests.

### 10.2. High-Value Tests for Contract-First Integration

| Test | Action | Assertion |
| --- | --- | --- |
| SOAP 1.1 happy path | Send proper `text/xml` + SOAP 1.1 namespace | Response matches SOAP 1.1, QName, and XSD |
| Wrong SOAP version | SOAP 1.2 envelope with SOAP 1.1 HTTP headers | Server rejects or reports version mismatch per binding/stack |
| Wrong media type | SOAP 1.1 body with `application/json` | Produces diagnosable error, not misclassified as business failure |
| Wrong payload namespace | Right local name with wrong contract URI | Rejected by validation or endpoint mapping |
| Inconsistent SOAPAction | Action differs from WSDL/config value | Confirm whether server actually routes by action or payload |
| Business fault | Invalid SKU | SOAP Fault structured with `detail` per contract |
| Post-send timeout | Artificially delay response | Verify retry/idempotency and whether the server already processed it |
| HTTPS with untrusted cert | Use truststore lacking appropriate CA | Distinguish TLS failure from SOAP Fault |

For SOAP 1.2, re-test with namespace `http://www.w3.org/2003/05/soap-envelope` and `application/soap+xml`; never reuse SOAP 1.1 media-type settings and infer compatibility.

### 10.3. Switching Transports Requires New Tests

The same XML schema test suite can be reused across HTTP and messaging, but binding-specific tests must be added:

- HTTP: URL, method, status, headers, proxies, TLS, and request–response timeouts.
- Messaging: destinations, correlation, ordering, acknowledgments, redelivery, duplicate delivery, dead-letter handling, and reply timeouts.
- Both: payload/XSD, SOAP version, SOAP Headers, Faults, and business consistency.

This is why **transport independence enables contract reuse**, without eliminating transport-level interoperability testing.

## 11. Security: HTTPS and WS-Security Solve Different Scopes

### 11.1. Transport Security

When SOAP travels over HTTPS, TLS protects the connection between the two TLS endpoints, providing transport encryption and server authentication; with mTLS, both parties can authenticate via certificates. However, if TLS terminates at a reverse proxy and forwards traffic internally, the protection boundary of each hop must be explicitly reviewed.

TLS **does not** automatically provide XML signatures for SOAP messages and does not protect a message end-to-end when traversing intermediaries permitted to read or alter the body.

### 11.2. Message Security

WS-Security defines mechanisms for attaching tokens, signatures, and encryption metadata inside the SOAP Header and related parts. Example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:inv="urn:example:inventory:v1">
    <soap:Header>
        <wsse:Security>
            <!-- Token/signature built by WS-Security library -->
        </wsse:Security>
    </soap:Header>
    <soap:Body>
        <inv:GetStockRequest>
            <inv:sku>SKU-100</inv:sku>
        </inv:GetStockRequest>
    </soap:Body>
</soap:Envelope>
```

The XML above **only illustrates where the WS-Security Header sits**; it contains no valid token or signature and is not a usable security template as-is.

| Requirement | Example Measure | Layer |
| --- | --- | --- |
| Protect SOAP connections over the Internet | HTTPS, mTLS | Transport |
| Authenticate a SOAP message across multiple hops | Tokens/certificates per WS-Security | SOAP message |
| Guarantee part of content has not been tampered with | XML Signature with compliant processing and references | SOAP message |
| Control who can call which operation | Infrastructure authentication/authorization + application policies | Multiple layers |

When migrating from HTTP to messaging, HTTPS settings no longer apply as-is; broker/transport security must be configured anew. When using WS-Security, you must still test interoperability across profiles, algorithms, canonicalization, key trust, and endpoint behavior. **SOAP message independence does not guarantee that security configurations automatically work on a different transport.**

## 12. Common Misconceptions and How to Untangle Them

| Misconception | Correct Understanding |
| --- | --- |
| "SOAP is just XML sent via HTTP POST." | SOAP is an XML message model; HTTP POST is the common delivery mechanism under the HTTP binding. |
| "If HTTP 200 is returned, business logic succeeded." | You must check the SOAP body, QName, schema, and business result. |
| "HTTP 500 is always a SOAP Fault." | It could be a proxy/web server/application error returning non-SOAP content. |
| "SOAPAction and request element name are the same." | SOAPAction is binding action metadata; payload QName is the XML element name. They may align by configuration, yet are not identical. |
| "HTTP Headers and SOAP Headers are the same." | HTTP Headers sit outside the XML; SOAP Headers sit inside the Envelope with XML/SOAP semantics. |
| "SOAP 1.2 only differs from SOAP 1.1 in Content-Type." | Envelope namespaces, Faults, and binding semantics also differ. |
| "You can use the same HTTP WSDL to run JMS unchanged." | You need an appropriate binding, addressing, software stack, and operational mechanics. |
| "Switching from HTTP to JMS requires no retesting." | Contracts can be reused, yet delivery, correlation, retries, errors, and security must all be retested. |

## 13. Practice Scenarios with Solutions

### Exercise 1. Identify the Boundary Between HTTP and SOAP

Given the request:

```http
POST /services/stock HTTP/1.1
Host: partner.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:inventory:v1:GetStock"
X-Correlation-ID: http-123

<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:i="urn:example:inventory:v1">
    <s:Header>
        <i:CorrelationId>soap-456</i:CorrelationId>
    </s:Header>
    <s:Body>
        <i:GetStockRequest><i:sku>SKU-5</i:sku></i:GetStockRequest>
    </s:Body>
</s:Envelope>
```

**Question:** How many correlation IDs are present and which layer does each belong to? If only the XML Envelope is moved to another transport, which ID can travel with it?

**Answer:** There are two distinct IDs: `http-123` in the HTTP header `X-Correlation-ID` and `soap-456` in the SOAP Header `i:CorrelationId`. When moving the Envelope to another transport, `soap-456` stays with the message. `http-123` does not travel automatically; carrying it across requires mapping it to new transport metadata or moving it into the SOAP contract by design.

### Exercise 2. Identify Version and Mismatch Errors

A partner sends:

```http
POST /ws HTTP/1.1
Host: inventory.example.org
Content-Type: application/soap+xml; charset=utf-8

<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">
    <s:Body>...</s:Body>
</s:Envelope>
```

**Question:** Is the message self-consistent regarding the SOAP version?

**Answer:** No. The media type `application/soap+xml` is used for SOAP 1.2, whereas the namespace `http://schemas.xmlsoap.org/soap/envelope/` is SOAP 1.1. Message factory, namespace, binding, and media type must all align with the version supported by the server.

### Exercise 3. Distinguish a Fault from an HTTP Error

Case A: the server returns HTTP `500`, `Content-Type: text/xml`, and a SOAP 1.1 `Envelope` containing a `Fault` with `faultcode` `soap:Client`.

Case B: the server returns HTTP `500`, `Content-Type: text/html`, and content `<h1>502 Bad Gateway</h1>`.

**Question:** Which case contains a SOAP Fault? How do the debugging leads differ?

**Answer:** Case A contains a SOAP Fault; inspect the fault code, message/`detail`, and determine the contract violation or application error. Case B has no SOAP Fault; inspect the proxy/gateway, server logs, HTTP routing, and infrastructure. The HTTP status code alone is insufficient to classify the error.

### Exercise 4. Can an Operation Move to JMS Just by Changing the URL?

A Spring-WS client currently calls `GetStock` using `WebServiceTemplate` over HTTPS. A partner wants to switch to a queue to reduce coupling to HTTP response latency.

**Question:** What can stay the same and what must change?

**Answer:** You can keep the XSD for `GetStockRequest`/`GetStockResponse`, the SOAP Envelope structure, and most payload business logic once both sides agree on the contract. You must build/configure the JMS binding and transport sender/listener; define destinations, reply/correlation, timeouts, acknowledgments, retry/redelivery, broker security, and error-reporting rules. You must also verify that both libraries and partner systems support compatible SOAP/JMS and retest the entire transport interaction.

### Exercise 5. Choosing a Retry Strategy

A SOAP client invokes `CreateShipment` over HTTP `POST`. The server creates the shipment successfully, yet the TCP connection drops before the response reaches the client.

**Question:** Is it guaranteed safe to immediately resend the exact same request?

**Answer:** No. The client does not know whether the server committed. You need a transaction/idempotency key and a mechanism to check status or return the prior result for that key before deciding to retry. Neither SOAP nor HTTP automatically provides exactly-once guarantees for this operation.

## 14. Practical Checklist When Building Integrated SOAP Services

1. **Define the contract:** clear XSD, request/response QNames, WSDL bindings, and SOAP version.
2. **Verify HTTP binding:** `Content-Type`, `SOAPAction`/action parameter, HTTP method, endpoint URI, and response semantics.
3. **Configure Spring-WS:** message factory matching SOAP version; JAXB matching schema; endpoint mapping matching QName; sender matching transport.
4. **Separate error layers:** network/TLS → HTTP → SOAP parse/Fault → XSD → business logic.
5. **Secure the message:** distinguish HTTPS/mTLS from WS-Security, XML Signatures, tokens, and confidentiality policies.
6. **Design for reliability:** timeouts, retries, idempotency, and correlation tailored to each operation.
7. **Test interoperability:** valid requests/responses, Faults, version/action/schema errors, certificates, proxies; if adding transports, test their delivery semantics accordingly.

**Key takeaway:** SOAP describes **the message and SOAP-level processing**. HTTP describes **one way of transporting messages and transport-level responses**. A contract-first system is only reliable when WSDL/XSD, SOAP version, HTTP binding, endpoints, clients, and operational policies are all aligned.

### References

- [W3C — SOAP 1.1 (Note)](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — SOAP 1.2 Part 2: Adjuncts](https://www.w3.org/TR/soap12-part2/).
- [W3C — WSDL 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
