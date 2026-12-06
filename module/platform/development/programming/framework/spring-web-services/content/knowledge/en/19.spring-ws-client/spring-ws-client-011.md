# `SoapFaultClientException`, Transport Errors, and Data Conversion Errors

## 1. Why classify errors on the SOAP client?

Suppose an enterprise **orders** service calls a partner system over SOAP using **Spring Web Services (Spring-WS)**. The client uses `WebServiceTemplate` and JAXB classes generated from XSD/WSDL to send `GetOrderRequest` and receive `GetOrderResponse`.

When a call fails, three fundamentally different phenomena can occur:

1. **The server returned a valid SOAP Fault.** For example, the partner reports that the order ID does not exist. The Spring-WS client typically throws `SoapFaultClientException`.
2. **SOAP message exchange failed as expected.** For example, wrong DNS, TLS handshake failure, socket timeout, or a reverse proxy returning HTTP 502. These are **transport or HTTP/protocol errors**, not necessarily SOAP Faults.
3. **XML and Java objects could not convert to each other.** For example, JAXB cannot marshal the request root or cannot unmarshal the response due to a wrong QName/namespace. These are **XML/JAXB mapping errors**, not evidence that the server returned a SOAP Fault.

If you lump everything together as "SOAP call failed, retry," the system can retry malformed requests infinitely, leak internal information in logs, or **re-execute a transaction that already succeeded when only the response was lost**.

This lesson belongs to the **Spring-WS Client** chapter in the `SPRING_WEB_SERVICES` module. It follows the **contract-first** methodology: XSD/WSDL defines XML structure, JAXB maps objects, `WebServiceTemplate` sends and receives SOAP; SOAP Faults, interceptors, WS-Security, TLS/certificates, and compatibility testing make enterprise integrations reliable.

### Learning objectives

After this lesson, you will be able to:

- Distinguish `SoapFaultClientException`, transport/HTTP errors, marshalling errors, and unmarshalling errors.
- Explain how `WebServiceTemplate` handles requests, responses, SOAP Faults, and connection failures across stages.
- Read Fault codes, reasons/`faultstring`, and details per **SOAP 1.1 or SOAP 1.2** without depending on server-side Java exceptions.
- Separate failures where **the request never left**, failures where **the request was sent with unknown outcome**, and failures where **the response arrived yet could not be decoded**.
- Diagnose XSD/JAXB root QName, namespace, and version mismatches.
- Design error classification, retries, idempotency, correlation IDs, and safe logging.
- Write client tests with `MockWebServiceServer` and HTTP/TLS integration tests.

## 2. Full execution path of `WebServiceTemplate`

```mermaid
flowchart TD
    A["Java input / JAXB root"] --> B["Marshaller: Java -> XML payload"]
    B --> C["WebServiceMessageFactory creates SOAP Envelope"]
    C --> D["WebServiceMessageCallback + ClientInterceptor"]
    D --> E["MessageSender / HTTP(S)"]
    E --> F{"What comes back from partner?"}
    F -->|"No connection / timeout / TLS"| T["Transport/IO error"]
    F -->|"HTTP error, non-SOAP"| H["Transport/protocol error"]
    F -->|"SOAP Fault"| G["FaultMessageResolver"]
    G --> X["SoapFaultClientException (common default)"]
    F -->|"Normal SOAP response"| U["Unmarshaller: XML -> Java"]
    U -->|"Success"| R["Java response object"]
    U -->|"Incompatible QName/type/XML"| J["Mapping/unmarshal error"]
    B -->|"Cannot produce valid XML"| M["Mapping/marshal error"]
```

This diagram shows **logical responsibilities**, not a strict byte-for-byte ordering of callbacks across every version. In particular, HTTP/TLS errors can happen **before the client finishes sending the request**, whereas unmarshalling errors happen **after a response has been received**.

### 2.1. Key classes

| Component | Role in the SOAP client |
| --- | --- |
| `WebServiceTemplate` | Orchestrates sending requests / receiving responses, combining marshaller, message sender, callbacks, interceptors, and fault resolver |
| `Jaxb2Marshaller` | Maps JAXB objects ↔ XML using XSD/WSDL-generated classes |
| `WebServiceMessageFactory` | Creates/reads SOAP 1.1/1.2 messages as configured |
| `WebServiceMessageCallback` | Customizes the SOAP message before sending (e.g., SOAPAction/Headers) |
| `ClientInterceptor` | Observes/intercepts client-side requests, responses, or SOAP Faults |
| `WebServiceMessageSender` | Sends/receives over HTTP(S) or configured transport |
| `FaultMessageResolver` | Processes a SOAP message identified as a Fault |
| `SoapFaultClientException` | Client exception representing a server-sent SOAP Fault |
| `XmlMappingException` and subclasses | XML ↔ object conversion errors in Spring OXM/JAXB |

### 2.2. Distinguishing where the error occurred

| Stage | Example | What can be inferred? |
| --- | --- | --- |
| Before sending | JAXB cannot marshal request root | No evidence the request left the client |
| Opening connection | Hostname cannot resolve | No SOAP response; check network/config |
| TLS handshake | Untrusted certificate | Secure connection failed; server endpoint likely never saw the request |
| After sending request | Read timeout | **Uncertain** whether the server processed it or not |
| HTTP response | HTTP 502 HTML from gateway | Not a valid SOAP Fault merely because status is an error |
| SOAP Fault | SOAP Envelope containing `Fault` | Server/SOAP processor reported a protocol/application-level fault |
| SOAP response | Wrong response root QName | XML arrived, yet client JAXB could not decode it |
| After unmarshalling | Java object violates business invariant | Client validation/business error, not XML transport |

In this lesson, **transport error** encompasses connection, I/O, or non-SOAP HTTP errors; exact Java exception classes vary across paths and library versions.

## 3. A SOAP Fault is a structured message, not just any HTTP 500

### 3.1. SOAP 1.1 Fault example

Server returns:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8
```

Body:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid request</faultstring>
            <detail>
                <err:OrderError xmlns:err="urn:example:orders:fault:v1">
                    <err:code>INVALID_ORDER_ID</err:code>
                    <err:requestId>req-42</err:requestId>
                </err:OrderError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

This is a **server-generated SOAP Fault**, normally handled on the Spring-WS client via `FaultMessageResolver`. With the standard SOAP resolver, Java callers receive `SoapFaultClientException`.

### 3.2. SOAP 1.2 Fault example

SOAP 1.2 uses a different Envelope namespace and `Code`/`Reason`/`Detail`:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:err="urn:example:orders:fault:v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Invalid request</env:Text>
            </env:Reason>
            <env:Detail>
                <err:OrderError>
                    <err:code>INVALID_ORDER_ID</err:code>
                    <err:requestId>req-42</err:requestId>
                </err:OrderError>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

| Feature | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common fault codes | `Client` / `Server` | `Sender` / `Receiver` |
| Human-readable description | `faultstring` | `Reason/Text` with `xml:lang` |
| Application details | `detail` | `Detail` |
| Common HTTP Content-Type | `text/xml` | `application/soap+xml` |

Never hardcode client logic assuming "all caller errors carry the string `Client`." Under SOAP 1.2, the code is typically `Sender`; always match against QName/code and the actual SOAP version.

### 3.3. Three easily confused HTTP events

| HTTP response | SOAP body | Classification |
| --- | --- | --- |
| `500` + `text/xml` | Valid SOAP 1.1 `Fault` | SOAP Fault |
| `502` + `text/html` | Proxy error page | Transport/gateway error |
| `200` + `text/xml` | Normal SOAP Envelope | Normal response; still must unmarshal and validate |

Some non-compliant systems return SOAP Faults with unusual HTTP statuses like `200` or `400`. Spring-WS offers options for connection error/fault checking, yet **do not disable them by default to "patch" a non-compliant server**: changing them alters error semantics and requires verification per version and partner.

### 3.4. Fault codes alone do not decide retries

A SOAP Fault `Server`/`Receiver` can indicate a transient failure, yet **never proves business logic did not execute**. If a client sends `PayOrder` and gets a Fault while building the response, the payment may already have committed.

For side-effecting operations, retries must rely on an **idempotency key**, transaction ID, or status-query mechanism—not solely on `faultcode` or HTTP 500.

## 4. `SoapFaultClientException` in Spring-WS

Common class:

```java
org.springframework.ws.soap.client.SoapFaultClientException
```

`SoapFaultClientException` represents a **partner-returned SOAP Fault** translated by client-side Fault resolution into a Java exception. It is not the Java exception class thrown inside the server. The server can run on any framework or language and still emit a standard SOAP Fault.

### 4.1. Accessing fault code, fault reason, and `SoapFault`

```java
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.client.SoapFaultClientException;

public final class FaultInspector {

    public static void inspect(SoapFaultClientException exception) {
        QName faultCode = exception.getFaultCode();
        String reason = exception.getFaultStringOrReason();
        SoapFault fault = exception.getSoapFault();

        System.out.println("Fault code: " + faultCode);
        System.out.println("Reason (public): " + reason);
        System.out.println(
            "Has detail: " + (fault.getFaultDetail() != null)
        );
    }
}
```

This illustrates **reading Fault structure**, not production logging policy. Never log raw `SoapFault` or `detail` unredacted; partners may include sensitive data. `javax.xml.namespace.QName` is the Java XML QName API even when JAXB uses `jakarta.xml.bind`.

### 4.2. Avoid using `getMessage()` or fault reason as an error code

Avoid:

```java
if (exception.getMessage().contains("not found")) {
    // Guessing business meaning from free-form English text.
}
```

Descriptions can be translated, re-punctuated, altered during server upgrades, or contain unstable wording. Enterprise clients should inspect **structured error codes inside Fault details published in XSD/WSDL**, alongside the SOAP-level Fault code.

### 4.3. `FaultMessageResolver` determines client behavior

`WebServiceTemplate` delegates SOAP Fault handling to `FaultMessageResolver`. A common default implementation is:

```java
org.springframework.ws.soap.client.core.SoapFaultMessageResolver
```

It translates a SOAP Fault into `SoapFaultClientException`. If an application registers a custom resolver, exception types or domain error mapping may differ. Therefore, **never assume every SOAP Fault always surfaces as `SoapFaultClientException` across all setups**.

Note the class packages:

- `SoapFaultClientException`: `org.springframework.ws.soap.client`.
- `SoapFaultMessageResolver`: `org.springframework.ws.soap.client.core`.

### 4.4. When the client receives only an HTTP exception

If the response is not a valid SOAP message, `WebServiceTemplate` may have no `SoapFault` to wrap into `SoapFaultClientException`—for instance, HTTP 401 from a gateway without a SOAP Envelope, HTTP 502 HTML, or a connection reset. Classify these as transport/protocol failures; **never force HTML bodies into SOAP Faults**.

## 5. Configuring a JAXB client and `WebServiceTemplate`

Suppose the order contract defines two global elements:

```text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v1}GetOrderResponse
```

XJC/JAXB may generate:

```text
GetOrderRequestType
GetOrderResponseType
ObjectFactory.createGetOrderRequest(...)
ObjectFactory.createGetOrderResponse(...)
```

When global elements generate `JAXBElement`, use `ObjectFactory` to ensure the **wire root QName**. Instantiating `GetOrderRequestType` alone may lack `@XmlRootElement`.

### 5.1. Minimal Spring configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersSoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.jaxb");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri("https://partner.example.org/ws");
        return template;
    }
}
```

This uses a placeholder package `org.example.orders.jaxb` and URL; replace them with your real JAXB package and the verified `soap:address` from the WSDL. Compatible Spring-WS, Spring OXM, and JAXB runtime dependencies are required (modern stacks use Jakarta JAXB; older stacks may use `javax.xml.bind`).

**Not yet configured here:** HTTP timeouts, pooling, TLS/mTLS, keystores/truststores, SOAP version/message factory, authentication, WS-Security, or client interceptors. Configure those per real requirements—never assume merely instantiating `WebServiceTemplate` provides security.

### 5.2. Sending a JAXB request with `SOAPAction`

```java
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersSoapClient {

    private final WebServiceTemplate template;
    private final ObjectFactory objectFactory = new ObjectFactory();

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public GetOrderResponseType getOrder(String orderId) {
        GetOrderRequestType request = new GetOrderRequestType();
        request.setOrderId(orderId);

        JAXBElement<GetOrderRequestType> root =
            objectFactory.createGetOrderRequest(request);

        Object raw = template.marshalSendAndReceive(
            root,
            new SoapActionCallback("urn:example:orders:v1:GetOrder")
        );

        if (!(raw instanceof JAXBElement<?> element) ||
                !(element.getValue() instanceof GetOrderResponseType value)) {
            throw new IllegalStateException(
                "Unexpected JAXB response root or type"
            );
        }
        return value;
    }
}
```

This example targets a **binding generating `JAXBElement`**; other schemas generate `@XmlRootElement` classes directly. Production code must also check the **response element's QName**, not just its Java value type, because two global elements can share one complex type. On older Java versions, rewrite `instanceof` pattern matching accordingly.

`SoapActionCallback` only sets `SOAPAction` per the SOAP binding; **it does not create business SOAP Headers or WS-Security tokens**. Verify the action string against the real WSDL rather than inferring it from Java method names.

### 5.3. Where can a Fault or failure occur when calling this method?

`marshalSendAndReceive(...)` can fail:

- During request **marshalling**, before HTTP is sent.
- During **transport** after marshalling.
- During **Fault resolution** when the server returns a SOAP Fault.
- During **unmarshalling** of a normal response.
- Inside client **callbacks/interceptors**.

Hence a single `try/catch (Exception)` returning `null` destroys vital recovery context.

## 6. Catching and classifying exceptions without losing context

Spring-WS and Spring OXM provide distinct exception hierarchies:

| Group | Common Java types | Core meaning |
| --- | --- | --- |
| SOAP Fault | `SoapFaultClientException` | Received a Fault from the SOAP processor/server per active resolver |
| HTTP/transport | `WebServiceTransportException` | Transport/protocol response error, e.g., HTTP status not treated as a SOAP Fault |
| I/O | `WebServiceIOException` | Connection/write/read error, typically wrapping `IOException` or lower-level failures |
| Other Spring-WS client errors | `WebServiceClientException` | Other client send/receive failures; inspect cause |
| Object/XML mapping | `XmlMappingException`, `MarshallingFailureException`, `UnmarshallingFailureException` | Failed converting Java object ↔ XML |
| JAXB underlying cause | `jakarta.xml.bind.MarshalException`, `UnmarshalException` (or `javax` on older stacks) | Lower-level cause wrapped by Spring OXM |
| Client-side business validation | Application-defined exceptions | Payload converted cleanly, yet violates client business rules |

**Note:** exact exception classes and inheritance can vary across Spring-WS/OXM versions, message senders, and JAXB providers. This table lists **diagnostic groups**, not a guarantee that one failure always maps to one class across every stack.

### 6.1. Classification pattern at the SOAP adapter layer

Example using stable high-level Spring-WS/OXM exceptions:

```java
import org.springframework.oxm.XmlMappingException;
import org.springframework.ws.client.WebServiceClientException;
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.client.WebServiceTransportException;
import org.springframework.ws.soap.client.SoapFaultClientException;

public final class OrdersGateway {

    private final OrdersSoapClient soapClient;

    public OrdersGateway(OrdersSoapClient soapClient) {
        this.soapClient = soapClient;
    }

    public OrderResult findOrder(String orderId) {
        try {
            GetOrderResponseType response = soapClient.getOrder(orderId);
            return OrderResult.success(
                response.getOrderId(), response.getStatus()
            );
        } catch (SoapFaultClientException fault) {
            return OrderResult.soapFault(
                fault.getFaultCode(),
                fault.getFaultStringOrReason()
            );
        } catch (XmlMappingException mapping) {
            return OrderResult.mappingFailure(
                "XML mapping failed"
            );
        } catch (WebServiceClientException clientError) {
            if (clientError instanceof WebServiceIOException) {
                return OrderResult.transportUncertain(
                    "Network or I/O failure"
                );
            }
            if (clientError instanceof WebServiceTransportException) {
                return OrderResult.transportFailure(
                    "HTTP/transport failure"
                );
            }
            return OrderResult.clientFailure(
                "Other Spring-WS client failure"
            );
        }
    }
}
```

`OrderResult` here is an **application-designed result type** omitted for brevity. This snippet shows **catch ordering and grouping**, not a standalone compilable implementation. Inspect underlying causes when logging for internal diagnostics, and never expose raw exception messages blindly.

**Why catch `SoapFaultClientException` first?** Because it represents a structured SOAP Fault; catching only the superclass `WebServiceClientException` and labeling everything a network error loses server-reported business error details.

**Why not retry inside every `catch`?** Because `transportUncertain` can happen **after the server received and processed the request**; retry decisions require knowing whether the operation is idempotent or checkable via a status query.

### 6.2. Never return `null` and swallow errors

Anti-pattern:

```java
try {
    return (GetOrderResponseType)
        template.marshalSendAndReceive(request);
} catch (Exception e) {
    return null;
}
```

Besides risking a `ClassCastException` when JAXB wraps roots in `JAXBElement`, this code erases the distinction between client bugs, timeouts, SOAP Faults, and mapping failures. Callers might interpret `null` as "order does not exist," turning an infrastructure outage into a business state.

Instead, return an explicitly classified result type or throw distinct **domain gateway exceptions** that higher layers can handle per policy.

### 6.3. Preserve the original cause

When wrapping exceptions:

```java
throw new PartnerTransportException(
    "Could not complete SOAP call to partner",
    originalException
);
```

`PartnerTransportException` is application-defined. Keep `originalException` as the cause for internal logs, yet never serialize raw causes, stack traces, or HTTP headers to end-user responses.

A useful internal error model captures:

```text
category         = SOAP_FAULT | TRANSPORT | XML_MAPPING | CLIENT_POLICY
phase            = BEFORE_SEND | CONNECTION | AFTER_SEND_UNKNOWN | AFTER_RECEIVE
operation        = GetOrder
requestId        = req-42
partnerErrorCode = INVALID_ORDER_ID (if defined by contract)
retryDecision    = NEVER | CONDITIONAL | SAFE_WITH_IDEMPOTENCY
internalCause    = exception object (internal only)
```

Never guess `phase` purely from the exception class if the sender offers no milestone signal. When uncertain whether the server received the request, mark **UNKNOWN** rather than fabricating `BEFORE_SEND`.

## 7. Transport errors: DNS, connections, TLS, timeouts, and HTTP gateways

### 7.1. Common failure modes

| Incident | Signal | Where to check first |
| --- | --- | --- |
| DNS resolution failure | Unknown host in cause chain | Hostname in WSDL/URI, DNS, deployment environment |
| TCP connection refused | Cannot open target port | Host/port, firewall, whether service is running |
| Connect timeout | Connection failed to establish in time | Network, proxy, connect timeout configuration |
| TLS handshake failure | Incompatible cert/trust/hostname/algorithm | Certificate chain, truststore, SNI, mTLS |
| Read/response timeout | Waited too long for response | Server latency, upstream, read timeout; business outcome uncertain |
| Connection reset | Socket closed mid-exchange | Proxy idle timeout, server restart, network, pooling |
| HTTP 401/403 | Authentication/authorization/CSRF/gateway policy | HTTP credentials, certificates, proxy, filters |
| HTTP 404 | Wrong endpoint URL / context path | WSDL `soap:address`, reverse proxy rewrite, servlet mapping |
| HTTP 413 | SOAP request too large | Content length, server/proxy limits, attachments |
| HTTP 415 | Incompatible media type or SOAP version | `text/xml` vs. `application/soap+xml`, Envelope namespace |
| HTTP 502/503/504 | Reverse proxy / upstream unavailable | Gateway logs, health, capacity, backend routes |
| HTTP 500 without SOAP Envelope | Server/proxy failed without emitting valid SOAP Fault | HTTP body, Content-Type, access logs |

These can surface as `WebServiceIOException`, `WebServiceTransportException`, or wrapped causes. **Never drive retry policies solely from substring matches on `getMessage()`.**

### 7.2. Connect timeout differs from read timeout

```text
Client
  |
  |-- DNS / TCP / TLS establish --|  connect timeout (sender-dependent)
  |
  |-- write SOAP request ---------|
  |
  |-- wait response --------------|  read/response timeout
  |
  |-- read response / parse XML --|
```

A connect timeout usually means the service was never reached. A **read timeout after sending the request** is especially hazardous for side-effecting operations because the server may have completed the action while the client never received the reply.

Not every sender separates milestones identically. HTTP connection pooling can fail while acquiring a socket or reusing an idle one; proxies can drop after forwarding. Inspect real traces and causes rather than blaming all timeouts on a single phase.

### 7.3. Timeout configuration depends on message sender and version

`WebServiceTemplate` delegates transport to `WebServiceMessageSender`. Spring-WS offers URLConnection-based or Apache HttpClient-based senders depending on version and dependencies. Configuration can include:

- Connect timeout.
- Response/read timeout.
- Connection pool size and per-route limits.
- Idle/connection lifetime and stale-connection detection.
- TLS/mTLS, keystore/truststore, and hostname verification.
- Proxy settings.
- Transport authentication headers or credentials.

**No single timeout snippet works across all Spring-WS 3.x/4.x/5.x versions and HTTP senders.** Methods like `setConnectionTimeout(...)` or `setReadTimeout(...)` accept different parameter types across APIs. Configure the **exact sender you use** and verify timeouts via integration tests against an intentionally delayed server.

Conceptual budget:

```text
connectionTimeout = 3 s   (illustrative)
responseTimeout   = 10 s  (illustrative)
operationDeadline = 15 s  (illustrative)
```

These values are **not fixed recommendations**; tune them to expected latency, SLAs, retry budgets, and load. Never set overly tight timeouts that trigger retry storms against partners.

### 7.4. TLS and mTLS errors are not SOAP Faults

When a truststore rejects the server certificate or the hostname mismatches, TLS fails before any SOAP application ever inspects the request. Under mTLS, the client must also present an accepted client certificate/private key.

Verify:

1. Is the server certificate unexpired and chained to a trusted CA?
2. Does the certificate hostname/SAN match the client's target URI?
3. Are the right truststore and client keystore loaded for that environment?
4. Does a reverse proxy / TLS termination or SNI alter the effective endpoint?
5. Is the client certificate trusted by the partner?
6. Do TLS protocols and cipher suites comply with security policy?

**Never disable hostname verification or trust all certificates as a "quick fix" in production.** Doing so destroys server identity verification and risks sending SOAP data and credentials to an untrusted party.

### 7.5. HTTP 401/403 and SOAP authentication errors differ

For example:

- HTTP Basic or bearer auth rejected at a gateway returns **HTTP 401/403 without a SOAP Fault**.
- Invalid WS-Security UsernameToken or XML Signature returns a **SOAP security Fault** generated by the SOAP processor once the message reaches the SOAP stack.
- Failed mTLS produces only a **TLS handshake exception**, with no HTTP response.

Never use a single `SoapFaultClientException` handler to "handle all login failures," and never rely solely on HTTP status codes to diagnose WS-Security failures.

## 8. Reading HTTP status and SOAP responses as two distinct signals

### 8.1. HTTP 500 can be a valid SOAP 1.1 Fault

Some HTTP clients treat all non-2xx statuses as generic errors, yet the SOAP 1.1 HTTP binding specifies that Faults are typically returned with HTTP 500. `WebServiceTemplate` includes Fault-detection logic across the response, message, and connection; do not short-circuit with `if (status != 200) throw new TransportException()` before the SOAP Fault resolver can run.

### 8.2. Signs of a non-SOAP response

A gateway may return:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Upstream unavailable</body></html>
```

This body has no SOAP Envelope; attempting to unmarshal it as `GetOrderResponseType` will fail. Classify this properly as a gateway/transport outage—do not label it "`GetOrderResponse` violates XSD" merely because JAXB cannot parse HTML.

### 8.3. Do not toggle Fault-checking flags blindly

`WebServiceTemplate` exposes options such as:

```java
template.setCheckConnectionForError(true);
template.setCheckConnectionForFault(true);
```

This snippet merely illustrates **the existence of transport-level error/fault checking flags**, not a recommendation for every partner. When a server returns non-standard status codes, consult Spring-WS documentation on these flags; base changes on your sender/stack version and test **both valid Faults and HTML errors**.

Do not handle a partner returning SOAP Faults with HTTP 200 by blindly disabling error checks without considering the consequences: gateway errors or unusual HTTP statuses could be misinterpreted.

### 8.4. SOAP 1.2 differs from SOAP 1.1 at the HTTP layer

SOAP 1.2 typically uses `application/soap+xml` and carries its action as a content-type parameter instead of SOAP 1.1's HTTP `SOAPAction` header. Message factory, WSDL binding, Envelope namespace, HTTP sender, and endpoint must align.

A SOAP 1.2 message sent with `Content-Type: text/xml` or a SOAP 1.1 Envelope namespace fails before the application ever sees `GetOrderResponse`. Test each SOAP version separately rather than tweaking HTTP headers alone.

## 9. Data conversion errors: distinguishing marshalling and unmarshalling

**Marshalling** converts a Java object to XML for sending; **unmarshalling** converts XML responses back into Java objects.

```mermaid
flowchart LR
    J1["GetOrderRequestType / JAXBElement"] -->|"marshal"| XML1["GetOrderRequest XML"]
    XML1 -->|"SOAP request"| P["Partner"]
    P -->|"SOAP response"| XML2["GetOrderResponse XML"]
    XML2 -->|"unmarshal"| J2["GetOrderResponseType / JAXBElement"]
```

Errors occur in **both directions**:

| Error | Typical stage | Check |
| --- | --- | --- |
| Missing JAXB root element | Request marshal | `ObjectFactory`, `@XmlRootElement`, `JAXBElement` |
| Missing class/package in JAXB context | Marshal or unmarshal | `setContextPath`, `classesToBeBound`, dependencies |
| `javax`/`jakarta` JAXB mismatch | Context init or mapping | Align Spring/OXM/JAXB versions |
| Wrong response root QName | Response unmarshal | Actual `{namespaceURI}localPart` QName |
| Wrong XML namespace on child elements | Unmarshal/validation | `elementFormDefault` and JAXB `package-info` |
| Unknown enum literal | Response unmarshal or business validation | XSD enum version / client generated model |
| Unparseable value | Unmarshal | `xs:dateTime`, decimals, booleans, adapters |
| Wrong element order / nesting | Unmarshal/validation | XSD `xs:sequence`, `xs:choice` |
| SOAP 1.1 parser used on SOAP 1.2 | Message parsing before JAXB | Message factory and Envelope version |
| SOAP Body contains Fault yet client maps response DTO | Fault path skipped or custom resolver misconfigured | Fault detection/resolver prior to unmarshal |

### 9.1. QName is an element's full identity

A JAXB client expects:

```text
{urn:example:orders:v1}GetOrderResponse
```

Yet the partner returns:

```xml
<GetOrderResponse>
    <orderId>ORD-100</orderId>
    <status>CREATED</status>
</GetOrderResponse>
```

Without a default namespace in scope, the actual root is:

```text
{}GetOrderResponse
```

The two roots are **not equivalent**. The client throws a JAXB "unexpected element" error even though the local name matches. Compare full QNames rather than `getLocalName()` alone.

### 9.2. Prefixes are not the culprit if the namespace URI matches

These two XML fragments share the same root QName:

```xml
<ord:GetOrderResponse
    xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-100</ord:orderId>
    <ord:status>CREATED</ord:status>
</ord:GetOrderResponse>
```

```xml
<x:GetOrderResponse
    xmlns:x="urn:example:orders:v1">
    <x:orderId>ORD-100</x:orderId>
    <x:status>CREATED</x:status>
</x:GetOrderResponse>
```

If a client breaks solely because a prefix changed, the bug lies in string-based XML handling or namespace-unaware XPath—**not in JAXB QNames**.

### 9.3. Root `JAXBElement` vs. raw named type

XSD:

```xml
<xs:complexType name="GetOrderResponseType">
    <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
    </xs:sequence>
</xs:complexType>

<xs:element name="GetOrderResponse"
            type="tns:GetOrderResponseType"/>
```

`GetOrderResponseType` is a **named type**, while `GetOrderResponse` is a **global element**. JAXB `ObjectFactory` produces `JAXBElement<GetOrderResponseType>` carrying the global element's QName.

Thus if the client calls `marshalSendAndReceive` and casts directly:

```java
GetOrderResponseType response =
    (GetOrderResponseType) template.marshalSendAndReceive(request);
```

it throws `ClassCastException` when the unmarshaller returns `JAXBElement<GetOrderResponseType>`. **`ClassCastException`** here is an application object-handling bug, not `SoapFaultClientException`.

### 9.4. Successful unmarshalling does not prove full XSD compliance

Depending on JAXB and schema-validation settings, XML violating a pattern or missing an element may still unmarshal into a Java object, or be rejected during mapping.

When the contract enforces `xs:pattern`, `xs:minOccurs`, `xs:sequence`, or `xs:enumeration`, enable and test XSD validation on requests and responses. Never assume `Jaxb2Marshaller` automatically enforces every schema constraint merely because classes were generated from the XSD.

### 9.5. A post-response mapping error does not prove the operation failed

A server may execute `CancelOrder` and return XML with the wrong root QName. The client fails unmarshalling **after the server already cancelled the order**. Retrying immediately because of a JAXB error can trigger duplicate side effects if the service is not idempotent.

On response mapping errors, log the correlation/transaction ID, check WSDL/schema compatibility, and query business status for side-effecting operations rather than auto-retrying immediately.

## 10. Contract-first XSD/WSDL and invalid response scenarios

A sample contract helps clarify whether a failure stems from **a server Fault** or **client/server schema skew**.

### 10.1. Simple XSD for `GetOrder`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{3,10}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="CREATED"/>
            <xs:enumeration value="SHIPPED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId"
                        type="tns:OrderIdType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId"
                        type="tns:OrderIdType"/>
            <xs:element name="status"
                        type="tns:OrderStatusType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="tns:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="tns:GetOrderResponseType"/>
</xs:schema>
```

This contract defines explicit root QNames, `orderId` pattern restrictions, and permitted `status` values.

### 10.2. Contract SOAP request/response

SOAP 1.1 Request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

SOAP 1.1 Response:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-100</ord:orderId>
            <ord:status>CREATED</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

If the server returns `<ord:GetOrderResult>` instead of `<ord:GetOrderResponse>`, or `<ord:status>PENDING</ord:status>` outside the enum, errors surface in mapping/validation or client code depending on configuration.

### 10.3. WSDL 1.1 excerpt

```xml
<!-- Excerpt; assumes wsdl/tns/soap prefixes are declared
     and XSD is imported properly in wsdl:types. -->
<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="tns:GetOrderRequest"/>
</wsdl:message>
<wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="tns:GetOrderResponse"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation
            soapAction="urn:example:orders:v1:GetOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

This is **not a complete WSDL**: `definitions`, schema imports, `service`/`port`, and enclosing declarations are omitted. Yet it highlights two essential client checks:

- `wsdl:part/@element` points to the **global element QName**, not a Java class name.
- `soap:operation/@soapAction` may differ from local names or namespace URIs guessed by the client.

When a server publishes its WSDL via `DefaultWsdl11Definition`, read `SOAPAction` from the **actually published WSDL**. Never assume a WSDL generated from an XSD automatically emits `urn:example:orders:v1:GetOrder`.

### 10.4. Conversion errors by schema feature

| XML scenario | Relevant XSD | Client symptom |
| --- | --- | --- |
| `GetOrderResponse` root in v2 namespace | `targetNamespace` | Unexpected element / unmarshal mismatch |
| Missing `orderId` | Default `minOccurs=1` | XSD validation error or null Java field if unvalidated |
| `status=PROCESSING` | `xs:enumeration` | JAXB enum mapping/validation error or unhandled value |
| `status` precedes `orderId` | `xs:sequence` | XSD validation error or provider-specific unmarshal behavior |
| New required element added | Schema evolution | Older client fails to understand or satisfy contract |
| Response is a SOAP Fault | SOAP envelope Fault | `FaultMessageResolver`, not `GetOrderResponseType` |

### 10.5. Never substitute a WSDL download for a runtime test

A successful `GET /ws/orders.wsdl` proves only that the server publishes metadata. It **never proves** runtime responses carry the right QName, JAXB serialization, or SOAP Fault details.

To catch mapping bugs early, run real operations and keep a **redacted sample response** to compare against the schema and generated model.

## 11. Reading Fault details by QName and contract error code

A SOAP Fault may include custom details:

```xml
<detail>
    <err:OrderError xmlns:err="urn:example:orders:fault:v1">
        <err:code>ORDER_NOT_FOUND</err:code>
        <err:requestId>req-42</err:requestId>
    </err:OrderError>
</detail>
```

To classify errors reliably, the client should:

1. Confirm the SOAP Fault version and fault code.
2. Locate the **exact Fault detail entry QName** `{urn:example:orders:fault:v1}OrderError`.
3. Enforce **exactly one entry** if the contract specifies a singleton.
4. Parse the XML detail via XSD/JAXB binding or a namespace-aware XML parser.
5. Validate `code` against supported error codes and `requestId` format.
6. Handle unknown codes with a safe fallback rather than throwing a secondary error that hides all context.

### 11.1. Accessing Fault detail entries

```java
import java.util.Iterator;
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapFaultDetail;
import org.springframework.ws.soap.SoapFaultDetailElement;
import org.springframework.ws.soap.client.SoapFaultClientException;

public final class OrderFaultDetailLookup {

    private static final QName ORDER_ERROR = new QName(
        "urn:example:orders:fault:v1", "OrderError"
    );

    public static SoapFaultDetailElement findOrderError(
            SoapFaultClientException faultException) {

        SoapFault soapFault = faultException.getSoapFault();
        SoapFaultDetail detail = soapFault.getFaultDetail();
        if (detail == null) {
            return null;
        }

        SoapFaultDetailElement match = null;
        Iterator<SoapFaultDetailElement> entries =
            detail.getDetailEntries();

        while (entries.hasNext()) {
            SoapFaultDetailElement entry = entries.next();
            if (!ORDER_ERROR.equals(entry.getName())) {
                continue;
            }
            if (match != null) {
                throw new IllegalArgumentException(
                    "Duplicate OrderError fault detail"
                );
            }
            match = entry;
        }
        return match;
    }
}
```

This helper **locates the element** without unmarshalling or validating its contents. Never match only `getLocalPart().equals("OrderError")` while ignoring the namespace, as another partner may share the local name. Never assume the entire `Detail` is valid just because the root QName matched.

### 11.2. Using JAXB for Fault details when the contract defines an XSD

If the schema defines global element `OrderError`, XJC can generate:

```text
OrderErrorType
ObjectFactory.createOrderError(OrderErrorType value)
```

With JAXB you can unmarshal `SoapFaultDetailElement.getSource()` using a dedicated `Jaxb2Marshaller` or a JAXB context containing `OrderError`. Depending on the binding, the result may be `JAXBElement<OrderErrorType>`; verify **QName and type**.

Never cast a Fault detail to business response DTO `GetOrderResponseType`: they are **two separate global elements and contracts**.

### 11.3. Unknown Fault details and evolution

An older client might receive:

```xml
<err:code>ORDER_RATE_LIMITED</err:code>
```

while its generated JAXB enum only knows `INVALID_ORDER_ID` and `ORDER_NOT_FOUND`. That is a schema/version compatibility issue. The client should handle unknown codes per an agreed policy:

- Record safe public metadata and request ID;
- Classify as `UNKNOWN_PARTNER_FAULT` rather than treating as success;
- Never retry blindly;
- Flag the WSDL/XSD discrepancy for partner compatibility review.

If a strict enum causes Fault-detail unmarshalling to fail, preserve the **top-level SOAP Fault** alongside transport/operation context so detail-parsing failure never obscures the original fault.

### 11.4. Fault text can contain untrusted data

Even when a Fault arrives over TLS from a partner, its text may echo user-supplied input upstream. Never render raw fault reasons into HTML, emails, or public logs; escape, cap length, and redact.

An enterprise client should log only:

```text
partnerFaultCode={http://schemas.xmlsoap.org/soap/envelope/}Client
partnerErrorCode=INVALID_ORDER_ID
requestId=req-42
operation=GetOrder
```

Never log tokens, credentials, full `wsse:Security` blocks, or SOAP payloads containing PII.

## 12. Scenario classification and handling decisions

| Scenario | Error category | Fix request? | Auto-retry? |
| --- | --- | --- | --- |
| SOAP Fault `INVALID_ORDER_ID` | Business fault from client input | Yes | **No** with identical data |
| SOAP Fault `ORDER_NOT_FOUND` | Business fault | Depends on client/authorization | Not by default |
| SOAP Fault `INTERNAL_ERROR` | Server fault | Unknown | Possibly per policy/idempotency |
| SOAP Fault `ACCESS_DENIED` | Security fault | Check permissions/credentials | Never retry identically |
| Wrong DNS | Transport config | Fix host/DNS | Never retry infinitely |
| Untrusted TLS certificate | Transport security | Fix trust/certificate | Never bypass security |
| Connect timeout | Transport/connectivity | Not necessarily | Only when retry budget and operation allow |
| Read timeout after sending `CancelOrder` | Uncertain transport | Unknown | **No** without idempotency/status check |
| HTTP 502 HTML | Gateway error | Unknown | Per upstream retry policy and idempotency |
| Wrong JAXB marshal request root | Pre-send mapping | Fix client model | No |
| Wrong JAXB unmarshal response root | Post-receive mapping | Fix WSDL/client/server | Not by default |
| Unknown enum in response | Version compatibility | Upgrade contract/client | No |
| SOAP version mismatch | Protocol/config | Fix binding/message factory | No |
| Client interceptor throws exception | Client pipeline | Debug interceptor/callback | Not by default |

**Retry** decisions also depend on operation semantics, SLAs, attempt caps, jitter/backoff, circuit breakers, and partner agreements. This table does not replace business policies.

### 12.1. Never treat every `Server` Fault as transient

A server can emit `Server` for a deterministic programming bug. Immediate retries only add load and risk cascading failures. Retry only when the contract or evidence indicates recoverability, using backoff, caps, and observability.

### 12.2. Never blame every mapping error on the server

If the client marshals the wrong QName, the request may never have been sent. If the server responds with the wrong QName, runtime incompatibility on the partner side is likely. **Pinpointing which conversion direction failed** routes issues to the right team quickly.

### 12.3. Error classifiers should preserve both code and phase

For example:

```text
category = XML_MAPPING
phase = REQUEST_MARSHAL
operation = GetOrder
retry = NEVER
```

differs from:

```text
category = XML_MAPPING
phase = RESPONSE_UNMARSHAL
operation = CancelOrder
retry = UNKNOWN_UNTIL_STATUS_CHECK
```

Never infer `phase` solely from the root cause without clear instrumentation; when uncertain, `UNKNOWN` is far safer than guessing.

## 13. Idempotency: handling timeouts after sending side-effecting requests

### 13.1. A scenario that easily causes duplicate transactions

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as SOAP server
    participant DB as Database
    C->>S: PayOrderRequest (transactionId=tx-42)
    S->>DB: Record payment
    DB-->>S: Commit OK
    S--xC: Response lost to timeout/reset
    Note over C: Client does not know server committed
    C->>S: Uncontrolled retry?
    Note over S,DB: Risk of duplicate processing without idempotency
```

When a client gets `WebServiceIOException` due to a read timeout, there is no basis to assume `PayOrder` never ran. Likewise, if the client hits `UnmarshallingFailureException` after the response arrives, the operation **may already have completed**.

### 13.2. Using transaction IDs or idempotency keys

A side-effecting SOAP contract should include:

- A `transactionId`/`idempotencyKey` kept identical across retries of the same logical request;
- Server-side storage of processing state and result by key to prevent duplicate side effects;
- A status-query operation when the outcome is unknown;
- Explicit retry/backoff rules and key retention windows;
- Policy for handling **same key with different payload**.

For read-only `GetOrder` queries, retries carry lower risk of side effects, though load, rate limits, and consistency still apply.

### 13.3. Three useful outcome states

Instead of merely `success`/`failed`, a gateway can return:

```text
SUCCESS:          response received and contract checks passed
KNOWN_FAILURE:    explicit business Fault received or blocked before send
OUTCOME_UNKNOWN:  sent or possibly sent; cannot prove whether server committed
```

For `OUTCOME_UNKNOWN`, the right action is typically querying status first rather than retrying immediately.

### 13.4. Do not stack retries across multiple layers

If the HTTP sender retries, a `WebServiceTemplate` wrapper retries again, a message queue consumer redelivers, and a scheduler re-runs the job, a single failure multiplies into many requests. Maintain **one unified retry budget**, an end-to-end idempotency key, and clear observability.

## 14. Customizing client Fault handling

Not every application wants raw `SoapFaultClientException` propagating into business layers. A custom `FaultMessageResolver` can translate SOAP Faults into **gateway-domain errors**.

### 14.1. When is a custom resolver useful?

- The partner defines an XSD Fault detail with stable error codes.
- Many operations share the same error-classification policy.
- Service/REST layers should remain decoupled from `SoapFaultClientException`.
- You want consistent safe logging, correlation, and error-tagged metrics.
- You need to translate exceptions at the adapter boundary while retaining the SOAP Fault in controlled internal logs.

### 14.2. Handling at the catch boundary instead of replacing the resolver

A less invasive option is **keeping the default resolver** and catching `SoapFaultClientException` inside `PartnerGateway`:

```text
SoapFaultClientException
    -> extract code + QName-matched detail
    -> construct PartnerBusinessException / PartnerTemporaryException
    -> preserve internal cause
    -> never leak raw Fault XML to end clients
```

This keeps `WebServiceTemplate` defaults intact. Avoid changing the resolver globally if only one partner uses a custom Fault format.

### 14.3. Configuring a custom `FaultMessageResolver`

`WebServiceTemplate` exposes the setter:

```java
import org.springframework.ws.client.core.FaultMessageResolver;

FaultMessageResolver resolver = message -> {
    // 1. Runs only when the message is recognized as a Fault.
    // 2. Verify whether message is a SoapMessage.
    // 3. Read SoapFault code/detail by QName.
    // 4. Throw a gateway exception with the classified error code.
    throw new PartnerSoapFaultException(
        "Partner returned a SOAP Fault"
    );
};

template.setFaultMessageResolver(resolver);
```

This is an **illustrative API skeleton**: `PartnerSoapFaultException` is application-defined, and the snippet omits real Fault parsing. Never copy it verbatim into production as a Fault classifier. Once you replace the resolver, existing `catch (SoapFaultClientException)` blocks may stop firing because Faults now throw your custom exception.

Some Spring-WS versions have specific behavior when **no** `FaultMessageResolver` is set; never set it to `null` to ignore SOAP Faults when expecting a JAXB response. If a contract treats SOAP Faults as returnable data, design explicit handling rather than disguising them as normal responses.

### 14.4. Never parse Fault details by string search

Anti-pattern:

```java
if (rawSoapXml.contains("<code>ORDER_NOT_FOUND</code>")) {
    // Vulnerable to namespace mismatches, escaped characters, or nested elements.
}
```

Use a namespace-aware parser, confirm the SOAP Fault and `OrderError` QName, enforce cardinality, unmarshal per XSD, and fall back safely on unknown codes.

### 14.5. A fault resolver cannot fix transport failures

`FaultMessageResolver` only runs when the client receives a message identified as a **Fault**. It never runs when TLS handshakes fail, no HTTP response arrives, or request marshalling fails prior to sending. Never treat it as a global catch-all for every failure.

## 15. `ClientInterceptor`, SOAP Headers, and observability scope

Spring-WS provides `ClientInterceptor` to hook into client-side SOAP sending and receiving. This is **client-side interception**, distinct from server-side `EndpointInterceptor`.

### 15.1. Logical position of interceptors

```text
Java request
    -> marshal into SOAP request
    -> ClientInterceptor.handleRequest
    -> send HTTP(S)
    -> receive SOAP message
         -> ClientInterceptor.handleResponse, if normal response
         -> ClientInterceptor.handleFault, if Fault
    -> unmarshal or fault resolver
    -> client callback/completion cleanup
```

Exact callback order—especially when an interceptor returns `false`/throws or on I/O failures—depends on framework version. A `ClientInterceptor` **does not execute response hooks when DNS/TLS fails before a SOAP message arrives**.

### 15.2. Log safe metadata instead of raw SOAP

An observability interceptor can:

- Generate/read request IDs and populate context or contract SOAP Headers.
- Record sanitized operation, `SOAPAction`, and payload QName.
- Measure duration via meters/tracers.
- Record classified errors: `SOAP_FAULT`, `TRANSPORT`, `XML_MAPPING`.
- Clean up tracing/MDC per verified lifecycle rules.

Never log entire SOAP Envelopes by default, since `soap:Header` may carry `wsse:Security`, tokens, signatures, timestamps, or personal data.

### 15.3. Adding `CorrelationId` via callback

If a partner expects the SOAP Header:

```xml
<meta:CorrelationId xmlns:meta="urn:example:meta:v1">
    corr-42
</meta:CorrelationId>
```

the client can write it via `WebServiceMessageCallback` or JAXB header marshalling. When doing so:

1. Use the exact QName `{urn:example:meta:v1}CorrelationId`.
2. Enforce cardinality if multiple interceptors might add headers.
3. Validate length, characters, and ID source before writing.
4. Never treat HTTP header `X-Correlation-ID` as equivalent to a SOAP Header.
5. Never alter signed SOAP sections after WS-Security signing finishes.

`SoapActionCallback` sets `SOAPAction` only—**it never creates `CorrelationId` or WS-Security Headers**.

### 15.4. Requests rejected by an interceptor before sending

If a client interceptor aborts a request before the message sender transmits HTTP, classify it as **client policy/configuration**, never as a partner SOAP rejection. Depending on whether the interceptor returns `false` or throws, `WebServiceTemplate` behaves differently; test abort semantics rather than inferring a server Fault from a boolean.

### 15.5. Never rely on client interceptors instead of server authorization

Clients can pre-validate inputs to avoid sending bad contracts, yet servers must still authenticate callers, authorize resource access, and verify WS-Security signatures per policy. Client interceptors do not establish a server-side trust boundary.

## 16. WS-Security, certificates, and related errors

### 16.1. Two distinct authentication mechanisms

| Mechanism | Layer | Common error shape |
| --- | --- | --- |
| TLS server identity | TLS handshake | `SSLHandshakeException` / `SSLPeerUnverifiedException` in cause chain |
| mTLS client identity | TLS handshake | Rejected handshake or proxy/server denial |
| HTTP Basic / Bearer | HTTP headers / filter | HTTP 401/403 or error response |
| WS-Security UsernameToken | SOAP Header `wsse:Security` | SOAP security Fault if server reaches SOAP processing |
| XML Signature | SOAP Header / XML Signature processing | Security Fault or rejection on invalid signature/trust |
| Message encryption | SOAP message processing | Decryption failure or WS-Security policy mismatch |

**Never conflate TLS handshake errors with SOAP security Faults.** On TLS failure, the SOAP application may never have received the request. On a WS-Security Fault, the server parsed the SOAP Envelope and rejected its security headers.

### 16.2. Certificates and truststores

When TLS errors happen, inspect:

- Endpoint hostname/SAN on the server certificate;
- Trusted CA chain and certificate expiration;
- Whether the right keystore/truststore is loaded for that profile;
- Client certificate and private key for mTLS;
- TLS protocols, cipher suites, and SNI;
- Whether a reverse proxy terminates TLS and forwards to a different host.

Never disable certificate validation or trust all certificates in production. Fix the **trust configuration** rather than discarding authentication.

### 16.3. WS-Security and client response processing order

When SOAP messages are signed or encrypted, clients must process WS-Security using a dedicated library like WSS4J on supported stacks. Failures verifying response signatures, decrypting, validating message certificates, and checking timestamps/replays occur in **client interceptors/message processing**, prior to business response unmarshalling.

A partner Fault does not automatically prove the Fault itself was signed or protected under the same policy. When message-level integrity is mandated, check **both normal responses and Fault responses** per policy, especially across SOAP intermediaries.

### 16.4. Never infer root cause solely from the word "security"

`AccessDenied` inside a SOAP Fault detail may indicate **business authorization**; HTTP 403 may come from a proxy or CSRF; TLS handshake failure is connection trust; a WS-Security Fault can mean an invalid signature. Fixes differ completely—identify the **exact layer reporting the failure first**.

## 17. Testing the client with `MockWebServiceServer`

Spring-WS provides `MockWebServiceServer` in `spring-ws-test` to simulate a SOAP server **at the client pipeline** without launching a real HTTP server. It verifies outgoing request payloads and returns fixture responses or Faults.

### 17.1. Client test model

```mermaid
flowchart LR
    C["OrdersSoapClient"] --> T["WebServiceTemplate"]
    T --> M["MockWebServiceServer"]
    M -->|"SOAP response"| R["JAXB unmarshal"]
    M -->|"SOAP Fault"| F["FaultMessageResolver"]
    M -->|"Malformed/wrong QName response"| E["Mapping/message error"]
```

**What this test verifies:** whether the client marshals the right request payload root, receives SOAP responses/Faults, and runs JAXB/fault resolvers properly. **What it does not prove:** DNS, TCP, TLS/mTLS, HTTP proxies, sender timeouts, or real transport 502s.

### 17.2. Testing a normal response

JUnit 5 example with a JAXB-configured `WebServiceTemplate`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import static org.junit.jupiter.api.Assertions.*;

class OrdersSoapClientSuccessTest {

    private final WebServiceTemplate template =
        TestSoapClientFactory.createTemplate();

    @Test
    void getOrderReadsCorrectJaxbResponse() {
        MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

        StringSource expectedRequest = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        StringSource response = new StringSource("""
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """);

        server.expect(payload(expectedRequest))
              .andRespond(withPayload(response));

        OrdersSoapClient client = new OrdersSoapClient(template);
        GetOrderResponseType order = client.getOrder("ORD-100");

        assertEquals("ORD-100", order.getOrderId());
        server.verify();
    }
}
```

This is a **test skeleton**: `TestSoapClientFactory` is a hypothetical test helper to implement; JAXB classes, `spring-ws-test`, JUnit, and Java supporting text blocks are required. It also assumes a matching `ObjectFactory` and unwrapping of JAXB responses per section 5.

### 17.3. Testing a SOAP Fault becoming `SoapFaultClientException`

```java
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withServerOrReceiverFault;

class OrdersSoapClientFaultTest {

    @Test
    void serverFaultIsNotMistakenForJaxbResponse() {
        WebServiceTemplate template =
            TestSoapClientFactory.createTemplate();

        MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

        StringSource request = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        server.expect(payload(request))
              .andRespond(withServerOrReceiverFault(
                  "Partner temporarily unable to process request",
                  Locale.forLanguageTag("en-US")
              ));

        OrdersSoapClient client = new OrdersSoapClient(template);
        SoapFaultClientException error = assertThrows(
            SoapFaultClientException.class,
            () -> client.getOrder("ORD-100")
        );

        assertNotNull(error.getFaultCode());
        server.verify();
    }
}
```

This is an **illustrative test fixture** requiring the corresponding helpers and classes to compile. `withServerOrReceiverFault(...)` creates a SOAP Fault matching the SOAP version. Check the exact API for your stack or test library version.

The vital assertion is: **a SOAP Fault is never silently cast/unmarshalled into `GetOrderResponseType`**. If your application swaps `FaultMessageResolver`, update the expected exception type to match your design.

### 17.4. Testing a wrong-QName response

Return XML:

```xml
<GetOrderResponse xmlns="urn:example:orders:v2">
    <orderId>ORD-100</orderId>
    <status>CREATED</status>
</GetOrderResponse>
```

The client uses the v1 JAXB model. Verify:

1. Mock server received the valid v1 request.
2. The response is never mistaken for v1 `GetOrderResponse`.
3. Client reports an appropriate mapping/schema or policy error, never "order not found".
4. Error log captures `expectedQName` and `actualQName` (non-sensitive metadata).
5. Operation is never retried just to resolve a schema mismatch.

### 17.5. Testing `JAXBElement` vs. raw type

When generated classes use global element wrappers, assert the response is `JAXBElement<GetOrderResponseType>` with the expected QName. Avoid tests checking only Java class names, since one type can sit behind multiple global elements.

### 17.6. Testing pre-send errors

Pass an unsupported request type or one missing root binding to `marshalSendAndReceive`. Verify:

- Failure happens during marshalling or client input validation;
- Mock sender never receives a valid SOAP request;
- It is never classified as `SoapFaultClientException`;
- Network retries do not run for client code/schema bugs.

When a marshaller fails **before** sending in a mock-server test, `MockWebServiceServer.verify()` may report an unmet expectation. Structure assertions around the exact stage under test.

### 17.7. Testing Fault details by QName

With a fault fixture containing:

```xml
<err:OrderError xmlns:err="urn:example:orders:fault:v1">
    <err:code>ORDER_NOT_FOUND</err:code>
    <err:requestId>req-42</err:requestId>
</err:OrderError>
```

verify that `OrderError` is matched by QName—not just local name—and that valid code and request ID are extracted. Add a negative test sending `{urn:vendor:legacy}OrderError` with the same local name and prove the client **never treats it as a v1 contract fault detail**.

### 17.8. Testing custom fault resolvers and client interceptors

When using `setFaultMessageResolver(customResolver)` or `setInterceptors(...)`:

- Confirm the resolver runs on SOAP Faults and never on successful responses.
- Confirm interceptors record metadata/traces on the Fault branch.
- Confirm exceptions map into the designed domain gateway errors.
- Confirm requests are never sent repeatedly unintentionally.
- Confirm raw `wsse:Security` and sensitive Fault details are never logged.

Never test only the happy path of `getOrder()` and assume the client adapter is production-ready.

## 18. HTTP/TLS integration testing and failures mocks cannot simulate

`MockWebServiceServer` is essential, yet cannot replace an **HTTP test server/proxy** for reproducing transport failures.

### 18.1. HTTP test cases to cover

| Test | Setup / simulation | Primary assertion |
| --- | --- | --- |
| T01 | Server returns HTTP 500 with valid SOAP 1.1 Fault | Fault resolver maps to SOAP Fault category |
| T02 | Gateway returns HTTP 502 with HTML | Never parses HTML as SOAP Fault or JAXB response |
| T03 | Wrong path returns 404 | Reports transport/config error, not `ORDER_NOT_FOUND` |
| T04 | HTTP 401 without SOAP Envelope | Classified as HTTP authentication error |
| T05 | Expired/untrusted TLS certificate | TLS failure; never disables trust |
| T06 | Connect timeout | Follows timeout policy; no infinite retries |
| T07 | Read timeout after server received request | Outcome `UNKNOWN`; never retries side effects blindly |
| T08 | SOAP 1.2 Envelope with SOAP 1.1 sender | Detects version/media mismatch |
| T09 | Server returns HTTP 200 with non-SOAP XML | Message parse error; never treated as success |
| T10 | Valid SOAP response with v2 Body root namespace | JAXB/contract mismatch |
| T11 | XML response matches QName yet carries new enum | Schema compatibility handling |
| T12 | Proxy terminates TLS and rewrites WSDL address incorrectly | Distinguishes public URL from internal URL |
| T13 | HTTP redirect to HTML login page | Never treats HTML login page as SOAP response |
| T14 | Connection reset after server commit | Idempotency/status-check workflow |

Run these against a controlled integration test server—never intentionally inject failures against a partner's production system.

### 18.2. Using `curl` to inspect exact status, `Content-Type`, and body

Save a SOAP 1.1 request in `get-order.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Send to a deployed **sandbox/local** endpoint:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order.xml
```

This command uses Bash syntax. On Windows PowerShell, use `curl.exe` and adjust quoting/line continuations accordingly. `localhost:8080` and `SOAPAction` here are illustrative, not a live running service.

Verify:

- Does the request reach the **exact URL** from the WSDL `soap:address`?
- Do HTTP status, `Content-Type`, and body align on SOAP version?
- Is there a SOAP Envelope and `Fault`, or an HTML/JSON HTTP error?
- Do Fault detail QNames or response payload root QNames match the XSD?
- Which safe metadata should be logged for server correlation?

### 18.3. Testing timeouts with an intentionally slow server

In a sandbox, run a test server that accepts the SOAP request, records the transaction ID in a mock store, and **delays sending the response** past the client's read timeout. Then verify:

```text
Client:
  receives transport timeout / outcome unknown

Test server:
  received request and persisted transactionId=tx-42

Gateway:
  does not fire a second request without verifying idempotency
```

This test matters more than checking exception classes alone, as it reproduces real business side-effect risk.

### 18.4. Never fix TLS test failures by bypassing verification

In a sandbox, test an untrusted certificate to prove handshake failure, then add the proper CA/truststore and verify success. Never introduce `TrustAll`/`NoopHostnameVerifier` into production clients just to pass tests.

### 18.5. Testing through a public proxy

If the application connects to:

```text
https://partner.example.org/integration/orders
```

while the WSDL advertises `http://internal-host:8080/ws`, the client will call the wrong address if it blindly uses `soap:address` as the default endpoint. Verify public URLs, path rewrites, trust, and actual destinations. Never edit XSD `targetNamespace` to work around hostname/path mismatches.

## 19. Observability: finding root causes without logging secrets

An enterprise SOAP client should emit structured facts such as:

```text
operation       = GetOrder
partner         = OrderPartnerA
requestId       = req-42
endpointAlias   = orders-soap-prod
soapVersion     = 1.1
payloadQName    = {urn:example:orders:v1}GetOrderRequest
outcome         = SOAP_FAULT
faultCode       = {http://schemas.xmlsoap.org/soap/envelope/}Client
partnerCode     = INVALID_ORDER_ID
durationMs      = 136
```

This is an **illustrative log format**, not fields automatically generated by `WebServiceTemplate`. Build correlation/tracing explicitly and adjust detail levels to match security policies.

### 19.1. Fields worth logging

| Field | Benefit | Security note |
| --- | --- | --- |
| Operation | Isolates the failing contract | Use contract names; avoid raw inputs |
| Partner/service alias | Identifies partner/endpoint | Never log credentials or tokenized URLs |
| Request ID | Correlates client/server logs | Validate/truncate if client-supplied |
| Fault code QName | Separates Client/Server/Sender/Receiver | Insufficient alone to decide retries |
| Public partner error code | Business classification per XSD Fault | Handle unknown codes cleanly |
| Internal exception class | Pinpoints failure layer | Log only in access-controlled internal systems |
| Phase | Marshal, connect, exchange, receive, unmarshal | Record `UNKNOWN` when unsure |
| Duration | Tracks timeouts/SLAs | Separate client-side vs. partner latency |
| Retry attempt | Detects retry storms | Keep free of PII |

### 19.2. Data not to log by default

- Usernames/passwords in HTTP Basic or WS-Security UsernameToken.
- Bearer tokens, session cookies, API keys.
- Private keys, keystore passwords, certificate secrets.
- Raw SOAP `Header` blocks containing `wsse:Security`.
- Raw SOAP `Body` payloads containing personal/financial data.
- Unredacted `SoapFaultDetail` blocks.
- JDBC data, SQL params, or stack traces in public logs.

Stack traces belong in protected internal error logs when genuinely needed, with redaction, retention, and strict access control. Never return exception stacks to callers of a SOAP gateway.

### 19.3. HTTP senders and client interceptors see different layers

`ClientInterceptor` sees the SOAP message/context, capturing QNames and Faults. HTTP sender / network instrumentation sees DNS, TLS, and HTTP status—which a SOAP interceptor may miss if failure occurs too early.

To trace end-to-end from client to partner, correlate:

```text
Application/operation log
       |
Client SOAP interceptor
       |
HTTP sender / TLS / proxy metrics
       |
Partner access log (if partner shares correlation)
```

Never conclude "the partner never received the request" solely because `ClientInterceptor.handleResponse` did not run. A timeout can happen after the partner already processed the call.

### 19.4. Alerting by error category rather than raw messages

Suggested metrics:

```text
soap_client_calls_total{partner,operation,outcome}
soap_client_duration_seconds{partner,operation}
soap_client_errors_total{partner,category}
soap_client_faults_total{partner,public_code}
```

These are **suggested metric names**, not built-in Spring-WS metrics. Never put request IDs or user IDs into metric labels due to high cardinality and data exposure risks.

## 20. Quick diagnostic table

| Symptom | Do not jump to conclusions | Verify first |
| --- | --- | --- |
| Caught `SoapFaultClientException` | "Network is broken" | SOAP Fault code/reason/detail and operation |
| Caught `WebServiceIOException` | "Partner never processed it" | Failure phase, write/read timeouts, server correlation |
| Caught `WebServiceTransportException` | "That's a SOAP Fault" | HTTP status, Content-Type/body, proxy |
| Caught `XmlMappingException` pre-send | "Server returned invalid XML" | Request JAXB root/context; whether anything was sent |
| Unmarshal error after HTTP 200 | "Partner lost the order" | Response QName, schema, enum/version |
| `ClassCastException` after `marshalSendAndReceive` | "SOAP parser is broken" | `JAXBElement` wrapper vs. raw JAXB type |
| `getFaultStringOrReason()` changed post-deploy | "Business error code changed" | Never key logic off free-form reason strings |
| HTTP 500 with valid XML Fault | "Gateway completely down" | SOAP Fault resolver and fault code |
| HTTP 500 with HTML body | "Server threw `SoapFaultClientException`" | Likely proxy/servlet error |
| HTTP 200 with SOAP Fault | "Call succeeded" | Partner may violate HTTP binding; verify Fault detection config |
| HTTP 415 | "Wrong JAXB class" | SOAP version, media type, and Envelope |
| TLS handshake exception | "Business endpoint rejected call" | Truststore, mTLS, certificate hostname |
| WSDL loads, POST returns 404 | "Wrong JAXB response" | `soap:address`, servlet path/proxy rewrite |
| Client never hits `handleFault` | "No error happened" | Transport/marshal error may have occurred before SOAP Fault |
| New exception after dependency upgrade | "Server changed WSDL" | Root cause, library versions, sender/JAXB stack |
| Unknown Fault Detail QName | "No Fault occurred" | SOAP Fault exists, yet detail differs from contract |
| Read timeout on `PayOrder` | "Safe to retry" | Check transaction/idempotency first |
| Repeated failures as retries spike load | "Just increase retry count" | Retry budgets, circuit breakers, backlogs, rate limits |

### 20.1. Step-by-step investigation workflow

When `WebServiceTemplate` throws an error, answer in sequence:

1. **Which operation is this?** `GetOrder`, `CancelOrder`, or `PayOrder`? Does it have side effects?
2. **Did it fail before or after sending?** Are there logs/signals confirming request write and response receipt?
3. **Was an HTTP response received?** If so, what status and `Content-Type`?
4. **Is there a valid SOAP Envelope?** Which SOAP version?
5. **Is there a SOAP Fault?** If so, what are Fault code, reason, and detail QName?
6. **If no Fault**, is it a transport error or a normal XML response failing mapping?
7. **If JAXB failed**, what are the expected vs. actual root QNames? Were classes generated from the right XSD version?
8. **Did WS-Security or TLS block it?** Check trust, roles, tokens, and signatures per layer.
9. **Is the outcome certain?** If unknown, is there a transaction ID to query status?
10. **What should the client do?** Fix input, fix config, report to business logic, retry per policy, or raise an incident.

### 20.2. Never "fix" errors by disabling validation

When JAXB rejects a response, a bad workaround is disabling schema validation or switching to namespace-ignoring string parsing "just to make it run." That throws away contract-first guarantees and hides real compatibility drift.

Better options:

- Diff the public XSD/WSDL between both sides.
- Verify QNames and SOAP version.
- Regenerate/update client bindings when contracts evolve.
- Maintain a version compatibility layer when supporting multiple partners.
- Write test cases covering real enum values, missing fields, and extra fields.

### 20.3. Never confuse client exceptions with server Faults

A server may throw `SQLException` and return a `Server` Fault. The client **never receives the server's `SQLException`**; it receives a SOAP message, typically wrapped as `SoapFaultClientException`. If the client process throws an `SQLException`, that exception came from the **client's own application/local database**, not serialized across SOAP.

## 21. Hands-on exercises with answers

### Exercise 1. Identify the error layer

A `WebServiceTemplate` client receives a SOAP 1.1 Envelope containing `soap:Fault`, code `soap:Client`, and detail `INVALID_ORDER_ID`.

**Question:** Is this a network error or a SOAP Fault? How should it be handled?

**Answer:** It is a SOAP Fault. With the standard SOAP resolver, `SoapFaultClientException` is thrown. Extract the code/detail per contract and ask the caller to fix `orderId`; never retry identically since it is an input error.

### Exercise 2. HTTP 502 HTML

The client sends SOAP and receives:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html>Upstream unavailable</html>
```

**Answer:** Based on its content, this is an HTTP/gateway error, not a SOAP Fault. Inspect proxies, endpoint routes, and backend health; classify as transport/protocol rather than forcing HTML into a SOAP `GetOrderResponse`.

### Exercise 3. HTTP 500 carrying a SOAP Fault

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml
```

Body contains a SOAP 1.1 `Server` Fault.

**Answer:** Per SOAP 1.1 HTTP binding, this is a valid Fault. Do not treat every HTTP 500 as a transport exception before running the SOAP Fault resolver. Inspect the Fault code and public details.

### Exercise 4. Connect timeout vs. read timeout

Case A: client fails to open a TCP socket. Case B: server receives `PayOrder`, commits payment, and then the client hits a read timeout.

**Answer:** Case A is a pre-exchange connection/transport failure. Case B is **`OUTCOME_UNKNOWN`** despite the client timeout. Never retry `PayOrder` unconditionally; query status or verify via idempotency key first.

### Exercise 5. SOAP 1.2 Fault

The client sees `env:Sender` inside `env:Code` and `env:Reason`.

**Question:** Does this match the input-error role of SOAP 1.1's `soap:Client`?

**Answer:** At the SOAP classification level, `Sender` corresponds to a sender-side error, yet SOAP 1.2's XML structure and HTTP binding differ. Never parse SOAP 1.2 with SOAP 1.1 logic or match only the string `"Client"`.

### Exercise 6. Wrong JAXB root

The client needs to emit `{urn:example:orders:v1}GetOrderRequest`, yet marshals a `GetOrderRequestType` lacking `@XmlRootElement` directly.

**Answer:** Use `ObjectFactory.createGetOrderRequest(...)` to build a `JAXBElement` with the contract root QName, or configure an `@XmlRootElement` binding appropriately. This is a **pre-send marshalling error**, not proof the partner rejected it.

### Exercise 7. New response namespace

The server returns `{urn:example:orders:v2}GetOrderResponse`, while the client was generated from v1.

**Answer:** This is an unmarshalling QName/schema version mismatch. Check the public WSDL/XSD and generated model. Changing XML prefixes does not fix v1/v2 namespace URI differences; align contracts or add a compatibility adapter.

### Exercise 8. Wrong response cast

`marshalSendAndReceive` returns `JAXBElement<GetOrderResponseType>`, yet code casts directly to `GetOrderResponseType`.

**Answer:** This triggers `ClassCastException` inside the Java application. Unwrap `JAXBElement` and verify both QName and value type. Never change `SOAPAction` or retry over the network to fix a Java cast.

### Exercise 9. SOAP Fault with wrong detail namespace

The client expects `{urn:example:orders:fault:v1}OrderError`, yet the partner returns `{urn:vendor:legacy}OrderError`.

**Answer:** The two detail entries share a local name but have different QNames. Never match solely by local name. Classify as an unknown/non-conforming Fault detail and review the contract with the partner.

### Exercise 10. Fault reason changes language

The partner changes `faultstring` from "Order not found" to "Không tìm thấy đơn hàng" while keeping `OrderError.code=ORDER_NOT_FOUND`.

**Answer:** Clients should rely on the stable `detail.code`, never substrings of `faultstring`. This demonstrates a key advantage of contract-first typed Fault details.

### Exercise 11. Untrusted TLS certificate

The client throws a handshake exception when calling HTTPS.

**Answer:** Inspect the certificate chain, truststore, SAN/hostname, and mTLS policy; never disable certificate validation. Because this fails prior to SOAP, `FaultMessageResolver` cannot handle it.

### Exercise 12. HTTP authentication vs. WS-Security

The client gets HTTP 401 from a gateway; another call receives a SOAP Fault for an invalid XML Signature.

**Answer:** HTTP 401 occurs at the transport/security layer; a WS-Security SOAP Fault occurs during SOAP message processing. Classify, log, and fix them differently. Never treat a `SoapFaultClientException` handler as a complete solution for TLS/HTTP authentication.

### Exercise 13. New XSD enum value

Client JAXB v1 supports only `CREATED`, `SHIPPED`, `CANCELLED`; the server adds `PENDING_REVIEW`.

**Answer:** Expect JAXB mapping/validation errors or business compatibility issues. Handle via versioning, schema diffs, client regeneration, and forward/backward compatibility tests—never retry blindly on an unknown enum.

### Exercise 14. Error after server commit

The server executes `CancelOrder` successfully, yet returns a response with the wrong QName so client unmarshalling fails.

**Answer:** The client must not assume cancellation failed. Query status or reconcile via transaction/idempotency ID, fix the JAXB/contract mismatch, and avoid repeating side effects.

### Exercise 15. Why can't `MockWebServiceServer` test TLS?

`MockWebServiceServer` intercepts request/response messages without opening real HTTP/TLS sockets.

**Answer:** It excels at testing marshalling, SOAP Faults, and unmarshalling. TLS handshakes, proxy 502s, and connect/read timeouts require separate HTTP/TLS integration tests with a real sender or test server.

### Exercise 16. Client interceptor error

`ClientInterceptor.handleRequest` throws an exception before the message sender transmits HTTP.

**Answer:** This is a client pipeline/configuration or policy failure. Never report "the partner returned a SOAP Fault" when no SOAP response was received. Distinguish it from server-side `EndpointInterceptor`.

### Exercise 17. Custom `FaultMessageResolver`

The application replaces the default resolver with one throwing `PartnerSoapFaultException`. One service still catches `SoapFaultClientException`.

**Answer:** That `catch` block will stop matching because the thrown exception type changed. Update gateway error mappings and tests, and ensure the custom resolver runs only on real SOAP Faults rather than turning transport errors into Faults.

### Exercise 18. Does `SoapActionCallback` create WS-Security Headers?

Client uses:

```java
new SoapActionCallback("urn:example:orders:v1:GetOrder");
```

**Answer:** No. This callback sets `SOAPAction` per binding. `CorrelationId`, WS-Addressing Headers, and WS-Security tokens/signatures must be configured separately per policy and SOAP version.

### Exercise 19. Missing request ID in a Fault

The client receives a SOAP Fault with `faultcode=soap:Server` without `OrderError.requestId`.

**Answer:** The server may omit details, or the reply violates the agreed contract. The client can still log its client-side request ID and Fault code for diagnostics; never invent a fake server request ID claiming the server processed it under that ID.

### Exercise 20. Retry storm

The `WebServiceTemplate` caller retries 3 times, the HTTP layer retries 2 times, and the queue redelivers 4 times. `PayOrder` has no idempotency key.

**Answer:** This risks multiple executions, duplicate side effects, and severe load spikes. Unify one retry budget, retry in a single layer with backoff/jitter, enforce an idempotency key, and support status queries. Never simply raise timeouts and assume business safety.

## 22. Production-ready SOAP client checklist

| Area | Verification requirement |
| --- | --- |
| Contract | Public XSD/WSDL verified; request/response QNames and namespaces match? |
| JAXB | Generated classes match contract version; `JAXBElement`/`@XmlRootElement` roots handled properly? |
| SOAP version | SOAP 1.1/1.2 message factory, Envelope namespace, media type, and action binding consistent? |
| Client config | `WebServiceTemplate` wired with right marshaller/unmarshaller, default URI, and message sender? |
| Connections | Connect timeout, response timeout, pool limits, and proxies tuned to SLA? |
| TLS/mTLS | Truststore/keystore, hostname verification, certificate chain, and client certs valid? |
| WS-Security | Headers, tokens, signing/encryption, timestamps/trust, and client interceptor coverage verified? |
| Fault handling | `FaultMessageResolver` active and `SoapFaultClientException` classified separately? |
| HTTP errors | 401/403/404/413/415/502/503/504 and HTML errors separated from SOAP Faults? |
| XML mapping | Request marshal vs. response unmarshal separated; QName and schema mismatches caught? |
| Error model | Captures category, operation, phase, request ID, and internal cause; never returns `null` arbitrarily? |
| Fault details | Read by QName, schema-validated, unknown codes and duplicate/missing details handled? |
| Security boundaries | Client-supplied SOAP/HTTP Headers never trusted as authenticated identity? |
| Retries | Deliberate retry budget, backoff/jitter, circuit breakers, and rate limits? |
| Idempotency | Side-effecting operations carry keys/transaction IDs and status lookup for unknown outcomes? |
| Observability | Logs/metrics record correlation IDs, Fault codes/categories/durations without secrets or raw SOAP? |
| `ClientInterceptor` | Header/response/fault hooks tested without breaking XML signatures? |
| Mock tests | `MockWebServiceServer` tests success, SOAP Fault, wrong QName, unknown enum, and client resolver? |
| HTTP tests | Tests HTTP 500 SOAP Fault, HTTP 502 HTML, TLS, timeouts, paths/proxies, and SOAP 1.2? |
| Compatibility | Tested against real partner WSDL/XSD and deployed client/library versions? |
| Operations | Runbooks distinguish SOAP Faults, transport, mapping, `UNKNOWN` outcomes, and partner escalation? |

### 22.1. Minimal smoke-test suite

Before exposing a SOAP client to live traffic:

1. **Happy path:** send valid `GetOrderRequest`, receive JAXB response with matching QName and data.
2. **Business Fault:** partner returns `ORDER_NOT_FOUND`; client decodes Fault per XSD.
3. **Server Fault:** partner returns `Server/Receiver`; gateway classifies cleanly without leaking internals.
4. **Non-SOAP HTTP error:** gateway returns 502 HTML; client does not treat it as a SOAP Fault.
5. **Mapping error:** v2 response root namespace; client flags contract drift.
6. **Transport failure:** sandbox TLS or timeout; error classifier preserves `unknown` outcome where needed.
7. **Side effects:** simulate post-commit timeout; retry logic creates no duplicate transactions.
8. **Security:** required SOAP headers/tokens verified per policy across requests and responses.

If you test only the happy path, the highest-impact failures in enterprise integration stay hidden until production.

## 23. Summary: classifying by root nature and failure stage

**Never conflate three distinct failure groups**:

- **`SoapFaultClientException`:** the client received a **SOAP Fault** per active Fault resolution; inspect Fault code/detail per XSD/WSDL rather than free-form reason text.
- **Transport/HTTP errors:** DNS, TCP, TLS/mTLS, timeouts, proxy 502, HTTP 401/403/404, or non-SOAP responses. Sometimes the **server never saw the request**, yet other times **the server finished processing and only the reply was lost**.
- **XML/JAXB mapping errors:** client could not marshal the request or unmarshal the response due to root QName, JAXB context, SOAP version, enum, or schema mismatches. **Pre-send failures** differ fundamentally from **post-response failures**.

Processing path to remember:

```text
Java request
   |
   +-- MARSHAL fails
   |      -> XML_MAPPING / BEFORE_SEND
   |
   v
SOAP request -> HTTP(S) exchange
   |
   +-- TLS/DNS/HTTP/timeout
   |      -> TRANSPORT; outcome may be UNKNOWN
   |
   v
SOAP message received
   |
   +-- SOAP Fault
   |      -> FaultMessageResolver
   |      -> SoapFaultClientException (common default)
   |      -> Fault code + detail, retry per contract
   |
   +-- Normal SOAP response
          |
          +-- UNMARSHAL fails
          |      -> XML_MAPPING / AFTER_RECEIVE
          |
          +-- UNMARSHAL succeeds
                 -> Java response + business validation
```

**Most important operational rule:** before retrying or reporting "partner failed," assess **whether the server might already have executed the operation**. A `SoapFaultClientException`, an HTTP timeout, and an `UnmarshallingFailureException` can all leave the client without its expected result, yet **their meaning and recovery actions are completely different**.

A dependable Spring-WS SOAP client combines **contract accuracy**, **correct SOAP/HTTP/TLS configuration**, **security**, **transparent error classification**, **controlled logging**, and **thorough failure-path testing**—far more than getting a single `marshalSendAndReceive` call to succeed.

### References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
- [Spring Framework — OXM/JAXB Reference](https://docs.spring.io/spring-framework/reference/data-access/oxm.html).
- [Spring Framework — Jaxb2Marshaller API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/oxm/jaxb/Jaxb2Marshaller.html).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP Version 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — SOAP Version 1.2 Part 2: Adjuncts](https://www.w3.org/TR/soap12-part2/).
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).
