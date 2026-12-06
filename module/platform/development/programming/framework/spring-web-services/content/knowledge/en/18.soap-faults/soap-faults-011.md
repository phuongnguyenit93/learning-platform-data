# SOAP Faults, HTTP Status Codes, and How Clients Classify Responses

In a **contract-first** **Spring Web Services (Spring-WS)** integration, a client sending a SOAP request needs more than just decoding a JAXB response. It must determine accurately whether it **received a success outcome, received a SOAP Fault, hit an HTTP/transport failure, or cannot know how far the request was processed**. Confusing these cases leads to real bugs: reporting success when the server rejected the call, retrying an already-persisted transaction, or treating a security failure as a business error.

A **SOAP Fault** is an error message at the **SOAP layer**, carried inside `soap:Body` in the structure dictated by the SOAP version. An **HTTP status** belongs to the **HTTP layer**, reporting exchange status at transport/binding. The two layers relate through the HTTP binding, yet **are not synonymous**. An HTTP `500` can hold a standard SOAP Fault, or merely an HTML error page from a reverse proxy. An HTTP `200` usually accompanies a successful SOAP response, yet clients must still verify the SOAP payload matches the contract. A timeout has **no HTTP response at all**.

This lesson belongs to the **SOAP Fault** chapter of the `SPRING_WEB_SERVICES` module. It ties together XSD/WSDL design, JAXB, `@Endpoint`, `WebServiceTemplate`, exception resolvers, interceptors, XML security, WS-Security, TLS/certificates, and enterprise interoperability testing. Examples start with SOAP 1.1 and then contrast SOAP 1.2; namespaces, endpoints, and messages are illustrative.

## 1. Distinguish Three Layers Before Handling Errors

A SOAP-over-HTTP call spans multiple layers:

~~~mermaid
flowchart TD
    A["SOAP client / WebServiceTemplate"] --> B["DNS, TCP, TLS, proxy"]
    B --> C["HTTP request/response: status, headers, body bytes"]
    C --> D["SOAP parser: Envelope, Header, Body"]
    D --> E["EndpointMapping, interceptors, security, validation"]
    E --> F["JAXB adapter + business service"]
    F --> G["SOAP response or SOAP Fault"]
    G --> H["HTTP binding / response bytes"]
    H --> A
~~~

When diagnosing a response, check in order:

1. **Was a connection/HTTP response received?** If DNS, TCP, TLS, or timeout failed, no SOAP message may exist.
2. **What are the HTTP status and `Content-Type`?** Distinguish transport/binding status and verify no proxy/gateway replaced the response.
3. **Is the body a valid SOAP Envelope?** Check SOAP namespace, XML well-formedness, size, and encoding.
4. **Does the SOAP Body contain a Fault?** If so, read Fault code/reason/detail per SOAP version.
5. **If it is a normal SOAP Body**, does the payload match XSD/WSDL and deserialize into DTOs?
6. **If business logic reports rejection inside a valid response**, that may be a business outcome rather than a SOAP Fault or HTTP error.

### 1.1. Four Outcomes Commonly Confused

| Actual outcome | Typical HTTP status | SOAP Body | Meaning for the client |
| --- | --- | --- | --- |
| **SOAP success** | `200 OK` for synchronous response | Output element per WSDL/XSD. | Proceed to validate data/business state. |
| **SOAP Fault** | Usually `500` in SOAP 1.1 HTTP binding; SOAP 1.2 maps by binding and Fault type. | `soap:Fault` or `env:Fault` per SOAP version. | Classify Fault code, detail, retry policy. |
| **HTTP/transport failure** | `404`, `405`, `415`, `502`, `503`, etc., or no response | May be HTML/JSON/empty or a SOAP message. | Do not infer Fault before parsing SOAP; classify as transport. |
| **Business rejection in normal response** | Possibly `200 OK` | Business output, e.g., `status=REJECTED`. | Handle per business contract; do not treat as SOAP Fault. |

**These HTTP values are typical patterns, not universal rules for every endpoint.** SOAP 1.1/1.2 define distinct HTTP bindings and compatibility profiles; frameworks or gateways may deviate. Resilient clients prioritize detecting valid SOAP Fault payloads while logging HTTP/SOAP mismatches to fix interoperability.

## 2. Anatomy of a SOAP 1.1 Fault

A SOAP 1.1 Fault is a **`soap:Fault` element inside `soap:Body`**. Example where the server rejects an invalid input value:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8
~~~

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="urn:example:orders:errors:v1">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring xml:lang="en">Invalid order creation request</faultstring>
      <detail>
        <err:OrderFault>
          <err:code>INVALID_AMOUNT</err:code>
          <err:message>Amount must be greater than 0</err:message>
        </err:OrderFault>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
~~~

This is an **illustrative HTTP response and SOAP XML**, not verbatim output from a specific Spring-WS version. Note `faultstring` carries an approved public message without stack traces, tokens, or internal database structure.

### 2.1. Meaning of the Components

| SOAP 1.1 Component | Role | How clients should use it |
| --- | --- | --- |
| `faultcode` | SOAP error code as a QName. | Separate request, server, version, and header failures; never compare unnamespaced strings alone. |
| `faultstring` | Human-readable error description. | Display safely; **never use as a business decision key** since wording/language can change. |
| `faultactor` | URI describing the actor/processor that detected the Fault (if present). | Useful when messages traverse intermediaries. |
| `detail` | Error data tied to Body processing, usually with its own schema. | Parse **per contract** and QName to extract structured business codes. |
| `soap:Envelope/Body` | Valid SOAP wrapper. | Confirms this is a SOAP Fault, not an arbitrary HTTP error page. |

**`faultcode` does not replace business error codes.** `soap:Client` can have many causes (bad schema, unsupported operation, unacceptable business values). To give clients precise branching, publish durable codes like `INVALID_AMOUNT` inside an XSD/WSDL-defined `detail` rather than parsing `faultstring` prose.

### 2.2. Basic SOAP 1.1 Fault Codes

| Fault code | Typical meaning | Suggested action |
| --- | --- | --- |
| `soap:Client` | Sent message had an issue preventing receiver processing. | Review XML/schema/request/headers; do not retry identically forever. |
| `soap:Server` | Receiver-side processing issue, possibly transient. | Check detail and retry policy; do not assume zero side effects occurred. |
| `soap:VersionMismatch` | Envelope namespace not recognized as a supported SOAP version. | Fix SOAP version, `Content-Type`, WSDL binding. |
| `soap:MustUnderstand` | Mandatory SOAP header was not processed by the receiver. | Check QName, actor/role, `mustUnderstand`, and processors. |

Some Fault codes may carry custom business sub-categorization; clients may rely only on codes with **agreed namespaces, semantics, and stability**. Never build blanket rules like "retry every `soap:Server` 3 times" while ignoring idempotency and transaction consequences.

### 2.3. Business Errors Do Not Automatically Require SOAP Faults

Two contract design options exist for "out of stock":

- **Normal response with business status:** `CreateOrderResponse` carries `status=REJECTED`, `reasonCode=OUT_OF_STOCK`. Fully valid per XSD if defined in the contract.
- **SOAP Fault with typed `OrderFault` detail:** contract declares a Fault on the operation; clients handle it through a dedicated error model.

Either can make sense depending on agreed semantics. Avoid **simultaneously returning a normal response on HTTP `500` and defining a separate SOAP Fault for the same case without clear rules**. That leaves clients and gateways confused over which layer is the source of truth.

## 3. How Does a SOAP 1.2 Fault Differ from SOAP 1.1?

SOAP 1.2 uses the Envelope namespace:

~~~text
http://www.w3.org/2003/05/soap-envelope
~~~

and a different Fault structure:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:err="urn:example:orders:errors:v1">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
        <env:Subcode>
          <env:Value>err:InvalidOrder</env:Value>
        </env:Subcode>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">Invalid order</env:Text>
      </env:Reason>
      <env:Detail>
        <err:OrderFault>
          <err:code>INVALID_AMOUNT</err:code>
        </err:OrderFault>
      </env:Detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
~~~

### 3.1. Structural Comparison

| SOAP 1.1 | SOAP 1.2 | Notes |
| --- | --- | --- |
| `faultcode` | `env:Code/env:Value` | SOAP 1.2 supports QName-based `Subcode` for granular classification. |
| `faultstring` | `env:Reason/env:Text` | `Text` carries `xml:lang`; multiple translations possible. |
| `faultactor` | `env:Node`/`env:Role` | Identifies node/role under SOAP 1.2 processing model. |
| `detail` | `env:Detail` | Structured error data, aligned with contract. |
| `Client` | `Sender` | Closest semantic match, not literal name replacement. |
| `Server` | `Receiver` | Closest semantic match, not literal name replacement. |

SOAP 1.2 also defines `MustUnderstand`, `VersionMismatch`, and `DataEncodingUnknown`. Producing/consuming specific codes depends on the binding and stack. **Never parse SOAP 1.2 Faults with SOAP 1.1 XPaths** or assume an unnamespaced `<faultstring>` belongs to SOAP 1.2.

### 3.2. SOAP 1.2 HTTP Binding Depends on Fault Type

In the SOAP 1.2 HTTP binding, status mappings differ from SOAP 1.1: for example, `400 Bad Request` can accompany an `env:Sender` Fault, while `500 Internal Server Error` accompanies `env:Receiver` Faults per binding; request-response success uses `200 OK`. Cases with no SOAP response may return `202 Accepted` when matching the message-exchange pattern.

**Never hardcode a rule that "every SOAP Fault has HTTP 500".** At the same time, HTTP `400` alone does not prove the Body is a SOAP 1.2 Fault; gateways can emit `400` with HTML/JSON too. Clients must inspect `Content-Type` and the SOAP Envelope rather than status codes alone.

## 4. What Do HTTP Status Codes Indicate in SOAP Integrations?

HTTP statuses belong to transport/binding. They are vital signals for routing, authentication, proxy, and overload issues, yet **never replace SOAP Fault codes or contracted data**.

| HTTP status | Common cause | Might contain a SOAP Fault? | Client handling direction |
| --- | --- | --- | --- |
| `200 OK` | Request-response completed at HTTP layer. | Normally a regular SOAP response; a Fault here flags an interoperability quirk. | Parse SOAP Body to distinguish Fault vs. normal response; do not assume business success. |
| `202 Accepted` | Request accepted for processing / no synchronous payload per binding. | Not necessarily a SOAP response body. | Treat as valid only if WSDL/MEP and API support it; do not assume business completion. |
| `204 No Content` | No HTTP response body. | No SOAP Envelope in body. | Accept only when contracted; do not try unmarshalling required output. |
| `400 Bad Request` | Bad HTTP request; with SOAP 1.2 may carry a Sender Fault. | Possibly. | Check XML/binding/headers; parse SOAP if a valid Envelope exists. |
| `401 Unauthorized` | Missing/invalid HTTP authentication. | Often a non-SOAP response. | Fix transport auth/credentials; do not retry verbatim. |
| `403 Forbidden` | HTTP authorization/WAF rejection. | Often a non-SOAP response. | Check policy and permissions; do not retry endlessly. |
| `404 Not Found` | Wrong SOAP POST URL, missing route/proxy. | Usually not. | Distinguish GET WSDL URL from POST SOAP URL. |
| `405 Method Not Allowed` | Wrong HTTP method (e.g., GET on POST-only SOAP endpoint). | Usually not. | Fix HTTP method. |
| `408 Request Timeout` | HTTP/proxy layer timeout. | Probably not. | Treat outcome as unknown; retry only if safe. |
| `413 Content Too Large` | Request body exceeded limit. | Usually non-SOAP. | Reduce size, or use MTOM/attachments if contracted. |
| `415 Unsupported Media Type` | `Content-Type` mismatches SOAP binding. | Probably not. | Align SOAP 1.1/1.2, charset, and transport headers. |
| `429 Too Many Requests` | Rate limiting. | Usually non-SOAP. | Backoff, honor `Retry-After` if present, enforce idempotency. |
| `500 Internal Server Error` | SOAP 1.1 Fault or non-SOAP server/proxy failure. | **Yes or no**. | Inspect SOAP Envelope/Fault; never classify by status alone. |
| `502 Bad Gateway` | Proxy/gateway received broken upstream response. | Usually not a reliable SOAP Fault. | Inspect gateway/request ID; conditional backoff. |
| `503 Service Unavailable` | Overload, maintenance, upstream unavailable. | Possibly non-SOAP. | Bounded backoff; honor `Retry-After` when appropriate. |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream. | Usually no reliable SOAP result. | Treat business outcome as unknown; query/idempotency before retry. |

These statuses describe **typical scenarios**, not an exclusive official mapping for every SOAP/HTTP binding. A misconfigured reverse proxy might return `200` with an HTML login page, or HTTP `500` with an empty body. Never coerce those into `SoapFaultClientException` when **no valid SOAP Fault exists**.

### 4.1. HTTP Status and SOAP Fault Can Conflict

Some legacy systems return:

~~~http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8
~~~

yet the SOAP Body holds `soap:Fault`. That generally **violates SOAP 1.1 HTTP binding expectations**. Some SOAP clients catch the Fault while parsing the message; others rely on connection-level status or custom settings. Never "fix" this by treating every `200` as success: log the mismatch and work with the endpoint owner to fix the binding.

Conversely, `500` with a **normal SOAP response** or `Content-Type: text/html` can cause `WebServiceTemplate` to classify a transport error before unmarshalling. Toggling flags like `checkConnectionForFault` (where supported by API/version) is a **conditional compatibility workaround**, never a blanket fix to mask non-standard systems.

## 5. Response Classification Algorithm: From Network to Business

A SOAP client should classify responses based on **what was actually observed**, not by scanning exception message keywords. Treat it as a pipeline of gates:

~~~mermaid
flowchart TD
    A["Send SOAP request"] --> B{"HTTP response received?"}
    B -- "No" --> C["TRANSPORT_UNCERTAIN: DNS/TLS/timeout/I-O"]
    B -- "Yes" --> D{"Body has valid SOAP Envelope?"}
    D -- "Yes" --> E{"Is SOAP Body a Fault?"}
    E -- "Yes" --> F["SOAP_FAULT: code/reason/detail, SOAP version"]
    E -- "No" --> G{"Matches operation, WSDL/XSD, and output?"}
    G -- "Yes" --> H{"Business status?"}
    H -- "Accepted" --> I["SUCCESS"]
    H -- "Rejected" --> J["BUSINESS_REJECTED"]
    G -- "No" --> K["CONTRACT_OR_DESERIALIZATION_ERROR"]
    D -- "No" --> L{"Error HTTP status?"}
    L -- "Yes" --> M["HTTP_TRANSPORT_ERROR"]
    L -- "No" --> N["INVALID_OR_UNEXPECTED_RESPONSE"]
    C --> O["Retry/lookup per idempotency"]
    F --> O
    M --> O
~~~

Note: this diagram is simplified for reasoning. Inside client frameworks, an HTTP `500` carrying a SOAP Fault goes straight through **fault detection/resolvers** without reaching normal output readers; that does not alter the Fault's nature. For **one-way** operations with no WSDL SOAP output, the `BUSINESS_REJECTED` branch may not exist; outcomes rely on asynchronous confirmation.

### 5.1. Internal Error Enums Should Have Distinct Semantics

One way to model outcomes in the application:

~~~java
public enum SoapOutcomeCategory {
    SUCCESS,
    BUSINESS_REJECTED,
    SOAP_SENDER_FAULT,
    SOAP_RECEIVER_FAULT,
    SOAP_OTHER_FAULT,
    HTTP_TRANSPORT_ERROR,
    NETWORK_OR_TLS_ERROR,
    INVALID_SOAP_RESPONSE,
    CONTRACT_UNMARSHALLING_ERROR,
    OUTCOME_UNKNOWN
}
~~~

This is an **application enum**, not a Spring-WS class. It gives the whole system a shared vocabulary for logs/metrics, retry decisions, user messages, and dead-letter queues. Never lump `NETWORK_OR_TLS_ERROR` and `SOAP_SENDER_FAULT` into one `RuntimeException` and retry both identically.

Some cases cannot be disambiguated from received bytes—such as a client timeout while the server is still working. Keep `OUTCOME_UNKNOWN` rather than guessing `FAILED` or `SUCCESS`.

### 5.2. Checklist Order When Going Through Gateways

1. **DNS/TLS:** did the client connect to the endpoint with valid hostname/certificate/trust?
2. **HTTP layer:** did a reverse proxy, load balancer, API gateway, or WAF intercept and return a status?
3. **Media type:** does `text/xml` (SOAP 1.1) or `application/soap+xml` (SOAP 1.2) match the agreed binding?
4. **SOAP layer:** does the Envelope have the right namespace and a well-structured Body?
5. **Fault:** is there a `Fault` in Body with code/detail read per SOAP version?
6. **Business contract:** does a normal response carry the right output elements and declared business status codes?

If a proxy returns an HTML `502 Bad Gateway` page, that is a gateway/transport failure even if the HTML text contains the word "fault". If a server returns `<error>...</error>` outside any SOAP Envelope, it is **not a standard SOAP Fault** unless the real integration contract drops SOAP on that branch.

## 6. Spring-WS Client Side: How `WebServiceTemplate` Handles Faults

Spring-WS applications commonly use `WebServiceTemplate` with `Jaxb2Marshaller` or `sendSourceAndReceiveToResult`. Normally, the template sends the SOAP message, receives the response, checks for errors/Faults, and invokes a **fault resolver**. On a SOAP Fault, the default typically throws `SoapFaultClientException`; HTTP/transport or marshalling errors throw different exceptions.

### 6.1. Contract-First Client Configuration

Assuming JAXB classes were generated from `orders.xsd` into `com.example.orders.contract` for an illustrative SOAP 1.1 endpoint URL:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.contract");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setDefaultUri("https://orders.example.test/ws");
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        return template;
    }
}
~~~

**Scope:** `orders.example.test` is not a live endpoint; the package must contain valid JAXB metadata; and the Spring-WS runtime must configure compatible SOAP message factories/HTTP senders. This snippet shows beans only; production also requires TLS trust, timeouts, WS-Security, connection pooling, retry policies, and monitoring.

### 6.2. Catching SOAP Faults Ahead of Other Transport Errors

A SOAP client wrapper separating exception groups clearly:

~~~java
import org.springframework.ws.client.WebServiceClientException;
import org.springframework.ws.client.WebServiceTransportException;
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersSoapGateway {

    private final WebServiceTemplate template;

    public OrdersSoapGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public CreateOrderResponse createOrder(
            CreateOrderRequest request) {

        try {
            Object value = template.marshalSendAndReceive(
                request,
                new SoapActionCallback(
                    "urn:example:orders:v1/CreateOrder"));

            if (!(value instanceof CreateOrderResponse response)) {
                throw new UnexpectedSoapResponseException(
                    "Unexpected JAXB response type");
            }
            return response;

        } catch (SoapFaultClientException fault) {
            // SOAP Fault detected by framework.
            // Translate into permitted domain/contract error.
            throw translateSoapFault(fault);

        } catch (WebServiceTransportException transport) {
            // HTTP transport error: never assume this is a SOAP Fault.
            throw new DownstreamTransportException(transport);

        } catch (WebServiceIOException network) {
            // I/O, connect timeout, TLS/connectivity (depends on cause).
            throw new DownstreamConnectivityException(network);

        } catch (WebServiceClientException other) {
            // Other SOAP client issues: resolver/adapter,
            // message creation, etc. Classify root cause.
            throw new DownstreamSoapClientException(other);
        }
    }

    private RuntimeException translateSoapFault(
            SoapFaultClientException fault) {
        // Illustrative method; production safely parses code/detail.
        return new RemoteSoapFaultException(fault);
    }
}
~~~

`UnexpectedSoapResponseException`, `DownstreamTransportException`, `DownstreamConnectivityException`, `DownstreamSoapClientException`, and `RemoteSoapFaultException` are **application-defined exceptions**, not built into Spring-WS. `CreateOrderRequest`/`CreateOrderResponse` assume `@XmlRootElement`; if your schema generates `JAXBElement`, adjust request/response handling accordingly.

Branching by exception type prevents mixing SOAP Faults with HTTP transport errors, yet **exact exception classes and catch clauses must be verified for your Spring-WS version**. Some serializer/unmarshaller failures may wrap differently than shown. When translating exceptions, inspect root causes safely without relying purely on message wording or leaking sensitive content.

### 6.3. Reading Fault Code, Reason, and Detail Safely

`SoapFaultClientException` exposes Fault information at the Spring-WS level. Pattern for reading classification data:

~~~java
catch (SoapFaultClientException fault) {
    QName code = fault.getFaultCode();
    String reason = fault.getFaultStringOrReason();

    // reason is human-readable text only:
    // NEVER match localized strings to decide retries.
    logger.warn(
        "Downstream SOAP fault code={} reasonPresent={}",
        code,
        reason != null && !reason.isBlank());

    throw translateSoapFault(fault);
}
~~~

`QName` is `javax.xml.namespace.QName` (Java SE); never replace it with `jakarta.xml.namespace.QName`. These APIs expose **SOAP Fault code and reason**, while granular business handling requires reading `Fault Detail` by **QName and schema**. Never dump `SoapFaultClientException#toString()` into logs if messages might hold unredacted data.

When a SOAP Fault carries an XSD-defined `detail`, build a dedicated parser/mapper for permitted error elements with size bounds and namespace-aware validation. Avoid message-matching logic like:

~~~java
// Avoid: faultstring text can be translated or reworded.
if (fault.getFaultStringOrReason().contains("timeout")) {
    retry();
}
~~~

**Why:** prose descriptions are not stable API contracts; localization changes them, servers/proxies may rewrite them, and Java/.NET/legacy stacks format them differently.

### 6.4. Fault Resolvers and Connection-Level Checks

`WebServiceTemplate` uses a `FaultMessageResolver`; the default typically turns SOAP Faults into `SoapFaultClientException`. You can swap or configure it explicitly:

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapFaultMessageResolver;

// template is an injected/pre-configured bean.
// Default typically handles SOAP Faults via this resolver.
void configureFaultResolver(WebServiceTemplate template) {
    template.setFaultMessageResolver(
        new SoapFaultMessageResolver());
}
~~~

This snippet illustrates the **setter only**, not extra config needed by default. Never pass a `null` template in real apps; inject the bean via DI. When writing a custom resolver, account for SOAP 1.1/1.2, Fault details, parsing errors, logging, correlation, and WSDL compatibility. Never convert every Fault to `null` or ignore a Fault and try unmarshalling it as a success response.

In some versions, the template provides connection-level error/fault flags (such as `setCheckConnectionForError`, `setCheckConnectionForFault`). These help when integrating legacy endpoints with non-standard HTTP/SOAP status codes, yet **are not magic switches to "fix all 500 errors"**. Adjust them only after documenting partner behavior, testing real success/Fault payloads, and confirming HTML errors or non-SOAP responses are still caught.

## 7. WSDL/XSD: Fault Detail Is Part of the Contract

A **contract-first** design specifies exactly which error payload clients receive, rather than merely saying "on failure, the server returns 500". For example, `orders-faults.xsd` defines a global element:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:errors:v1"
    xmlns:err="urn:example:orders:errors:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="OrderErrorCode">
    <xs:restriction base="xs:string">
      <xs:enumeration value="INVALID_AMOUNT"/>
      <xs:enumeration value="ORDER_NOT_FOUND"/>
      <xs:enumeration value="ORDER_CONFLICT"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="OrderFault">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="code"
                    type="err:OrderErrorCode"/>
        <xs:element name="message"
                    type="xs:string"
                    minOccurs="0"/>
        <xs:element name="correlationId"
                    type="xs:string"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

A document/literal WSDL 1.1 can declare the fault message and operation fault:

~~~xml
<!-- WSDL excerpt, not a standalone WSDL. -->
<wsdl:message name="OrderFaultMessage">
  <wsdl:part name="fault"
             element="err:OrderFault"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
  <wsdl:operation name="CreateOrder">
    <wsdl:input message="tns:CreateOrderRequestMessage"/>
    <wsdl:output message="tns:CreateOrderResponseMessage"/>
    <wsdl:fault
        name="OrderFault"
        message="tns:OrderFaultMessage"/>
  </wsdl:operation>
</wsdl:portType>

<!-- Binding must also declare matching wsdl:fault/soap:fault,
     along with service/port and all related namespaces. -->
~~~

This snippet omits `definitions`, `types`/XSD imports, full SOAP bindings, and `service`. When using JAX-WS clients generated from WSDL, operations declaring `wsdl:fault` often generate specific **checked exceptions**; with Spring-WS `WebServiceTemplate`, default handling does not automatically turn detail into those exception classes. Implement client-side mapping per contract.

### 7.1. What Needs to Stay Stable?

- **Fault QName and `detail` structure:** clients parse by namespace and XSD, never matching literal `err` prefixes.
- **Error codes:** stable per enum/documented values; adding codes requires a compatibility strategy.
- **Descriptive messages:** may be translated or updated; never a logic key.
- **`correlationId`:** aids investigation, yet is not proof of authentication and never an idempotency key.
- **Separating business rejections from SOAP Faults:** WSDL/XSD and API docs must follow one consistent rule.
- **Versioning:** breaking changes to `detail` require coordinating across Java, .NET, and gateway clients.

### 7.2. Avoid Leaking Internals in Fault Details

Never put SQL statements, stack traces, internal hostnames, file paths, tokens, private keys, or unauthorized PII into `faultstring`/`Reason`/`detail`. Clients should receive **actionable safe error codes** and a correlation ID so operations teams can check access-controlled logs.

When the server hits an unclassified failure, return a generic binding-compliant Fault and log details internally; never auto-serialize arbitrary `Throwable#getMessage()` values into public responses.

## 8. Spring-WS Server Side: How Exceptions Map to Faults

On a Spring-WS server, an `@Endpoint` processes SOAP Bodies through endpoint mappings and adapters. If a method or interceptor throws, an **exception resolver** can translate the failure into a SOAP Fault. Merely throwing `RuntimeException` does not guarantee WSDL-compliant `faultcode`, `faultstring`, and `detail`.

### 8.1. Separating Validation Errors from Infrastructure Failures

An order-creation service may throw layered exceptions:

~~~java
@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderApplicationService orderService;

    public OrdersEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse create(
            @RequestPayload CreateOrderRequest request) {

        if (request.getAmount().signum() <= 0) {
            throw new InvalidOrderException("INVALID_AMOUNT");
        }

        return orderService.createOrder(request);
    }
}
~~~

**Example scope:** Spring-WS annotations and JAXB request/response imports are omitted to focus on flow; `OrderApplicationService` and `InvalidOrderException` are application-defined; `request.getAmount()` needs a null check before calling `signum()`; actual XSD and handler adapters must align. Never use manual validation here alone as a substitute for XSD validation, `PayloadValidatingInterceptor`, or deeper domain checks.

A clean grouping:

| Exception category | Origin layer | Usually appropriate contract Fault | What to avoid |
| --- | --- | --- | --- |
| Wrong QName/type/XSD facet | SOAP parser/validator/adapter. | Fault indicating invalid request; SOAP version dictates code/structure. | Returning raw failing XML, stack traces, or validator internals. |
| Invalid business data | Business service. | `Client/Sender` or normal rejection per WSDL. | Automatically treating every business error as `Server/Receiver`. |
| Order does not exist | Business service. | Fault detail `ORDER_NOT_FOUND` if contracted. | Emitting HTTP `404` like REST when SOAP binding does not declare it. |
| DB infrastructure unavailable | Server/infrastructure. | `Server/Receiver` or matching internal fault. | Exposing JDBC/SQL/hostnames. |
| Invalid WS-Security signature | Security interceptor. | Fault per WS-Security/SOAP policy or transport HTTP auth error. | Skipping signature checks just to reach the endpoint. |
| Unhandled `mustUnderstand` SOAP Header | SOAP processor. | `MustUnderstand` Fault. | Replacing with business rejection or pretending the Header was handled. |

### 8.2. `@SoapFault` Annotation on Exceptions

Spring-WS provides an annotation to attach Fault metadata onto exception classes in supported versions:

~~~java
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid order request"
)
public class InvalidOrderException extends RuntimeException {

    public InvalidOrderException(String errorCode) {
        super(errorCode);
    }
}
~~~

For the annotation to take effect, **register `SoapFaultAnnotationExceptionResolver`** in your configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.server.endpoint.SoapFaultAnnotationExceptionResolver;

@Bean
public SoapFaultAnnotationExceptionResolver soapFaultResolver() {
    SoapFaultAnnotationExceptionResolver resolver =
        new SoapFaultAnnotationExceptionResolver();
    resolver.setOrder(1);
    return resolver;
}
~~~

When using SOAP 1.2, how Fault codes/reasons are serialized depends on the SOAP version runtime and resolver; never interpret `CLIENT` in the Java annotation as literal SOAP 1.2 XML `env:Client`. **Test against the real binding**, especially with multi-language clients and the published WSDL.

This annotation alone only emits **basic** Faults. If the WSDL requires `detail` like `err:OrderFault`, you must build `SoapFaultDetail` via a custom exception resolver or supported Spring-WS Fault API—never assume annotations auto-marshal exception fields into `detail`.

### 8.3. `SoapFaultMappingExceptionResolver`

When you prefer not to annotate every exception directly or want class-based mapping, use `SoapFaultMappingExceptionResolver` with `SoapFaultDefinition`:

~~~java
import java.util.Properties;

import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.SoapFaultDefinition;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Bean
public SoapFaultMappingExceptionResolver mappingFaultResolver() {
    SoapFaultMappingExceptionResolver resolver =
        new SoapFaultMappingExceptionResolver();

    Properties mappings = new Properties();
    mappings.setProperty(
        "com.example.orders.InvalidOrderException",
        "CLIENT,Invalid order request"
    );
    resolver.setExceptionMappings(mappings);

    SoapFaultDefinition fallback = new SoapFaultDefinition();
    fallback.setFaultCode(SoapFaultDefinition.SERVER);
    fallback.setFaultStringOrReason("Internal service error");
    resolver.setDefaultFault(fallback);

    resolver.setOrder(2);
    return resolver;
}
~~~

**Directional example:** exception class keys, `CLIENT,reason` syntax, resolver ordering, and APIs must be verified on your Spring-WS version. Never register multiple resolvers mapping the same exception without explicit precedence. The `SERVER` fallback emits a safe public message while internal systems still log technical root causes under access control.

### 8.4. Adding Schema-Valid `detail` Is Not Appending Free-Form Text

When WSDL defines `err:OrderFault`, the server creates `SoapFaultDetail` via Spring-WS SOAP APIs or uses an XML/JAXB serializer inside a custom resolver. Logical flow:

~~~text
Business exception
   → Error classification: INVALID_AMOUNT
   → SoapFaultDefinition: Client/Sender
   → Fault detail element:
       {urn:example:orders:errors:v1}OrderFault
       code = INVALID_AMOUNT
       correlationId = trusted server-side correlation ID
   → SOAP Fault serialized by message factory
~~~

Never return a raw string `"<soap:Fault>..."` through `@ResponsePayload`. That creates a **fake Fault inside a normal Body** or binding-invalid XML. Use SOAP Fault APIs/exception resolvers so fault code, reason, detail, and Envelope match the SOAP version.

## 9. Interceptors Can Emit Faults Before Business Endpoints Run

In contract-first systems, the SOAP processing pipeline has several early rejection points:

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as Servlet + SOAP parser
    participant M as EndpointMapping
    participant I as Security / Validation Interceptors
    participant E as @Endpoint
    participant R as Exception / Fault Resolver

    C->>S: HTTP + SOAP message
    S->>M: Match handler by QName / SOAPAction
    M->>I: Request routed
    alt Security/Validation rejects
        I->>R: Security/Schema exception
        R-->>C: SOAP Fault if pipeline supports
    else Valid
        I->>E: JAXB request
        E-->>C: Normal SOAP response
    end
~~~

Key observations:

- `@Endpoint` may **never be invoked** when security/validation rejects a request. Never check only method logs and conclude the request never reached the server.
- `PayloadValidatingInterceptor` enforces XSD when configured. JAXB unmarshalling **does not automatically enforce all XSD facets** like `pattern`/`enumeration`.
- `Wss4jSecurityInterceptor` enforces WS-Security Headers/signatures/certificates per policy. A schema-valid request is still rejected if it lacks a `UsernameToken` or carries a bad signature.
- `SoapEnvelopeLoggingInterceptor` and `MessageTracing` aid debugging, yet logging raw Envelopes risks leaking tokens/PII and increases memory pressure or breaks streaming.
- `EndpointMapping` failing to find a handler can produce errors bypassing the method's interceptor chain.

**The exact ordering of mapping, interceptors, exception resolvers, and fault delivery depends on Spring-WS config**; the sequence diagram shows logical cases, not a guarantee every error in every layer auto-converts into a SOAP Fault. Errors occurring before the SOAP message factory (such as TLS handshake failures) cannot be turned into Faults by endpoint resolvers.

### 9.1. SOAP Headers and `MustUnderstand`

SOAP 1.1/1.2 allow requiring the recipient to process headers marked `mustUnderstand`. If a WS-Addressing/WS-Security header or custom context header is not recognized for the target role/actor, the server can return a `MustUnderstand` Fault.

This is a **SOAP Header processing error**, not a validation failure on SOAP Body business elements. Clients should inspect WSDL/policies, SOAP version, role/actor, QNames, and registered interceptors—never fix it by stripping security headers or disabling `mustUnderstand` where policy requires compliance.

### 9.2. TLS and WS-Security Are Distinct

- **TLS/mTLS:** belongs to the transport connection layer. Truststore errors, expired certificates, or hostname verification failures happen **before any HTTP response**, producing network/TLS exceptions rather than SOAP Faults.
- **WS-Security:** belongs to SOAP Header/message policies. Once a request is parsed and the security interceptor detects a bad token/signature, the server can emit a **SOAP security Fault** per stack.
- **HTTP authentication:** may return `401/403` at the servlet/proxy, sometimes lacking any SOAP Envelope.

A `wsse:FailedAuthentication` SOAP Fault or equivalent security fault code does not mean TLS connections are failing. Clients and monitoring must separate **application-level SOAP replies** from **transport authentication failures**.

## 10. Retry Rules Must Consider Faults, HTTP, and Side Effects Together

You cannot build a retry policy from HTTP status codes alone. What matters is **whether the operation is idempotent, whether the server might have committed, and whether the client can query status**.

### 10.1. Why a Timeout Is Not Guaranteed Failure

~~~mermaid
sequenceDiagram
    participant C as SOAP Client
    participant S as Orders SOAP
    participant DB as Database

    C->>S: CreateOrder(key=op-42)
    S->>DB: Commit order ORD-000184
    DB-->>S: Success
    Note over C,S: Connection drops / client timeout
    C->>S: Retry same operation, key=op-42
    S->>DB: Check idempotency key
    DB-->>S: Order already exists
    S-->>C: Return stored result
~~~

If a client assumes timeout means "the server did nothing", retrying can create duplicate orders or double charges. Use a stable **idempotency key** for the same business intent, stored and enforced atomically by the server, or **query status** before retrying. Correlation IDs are strictly for tracing, **never idempotency keys**.

### 10.2. Baseline Retry Matrix

| Scenario | Automatic retry? | Safety conditions |
| --- | --- | --- |
| `soap:Client` / `env:Sender` from bad input/schema | **Do not** retry verbatim. | Fix payload/headers/contract first. |
| WS-Security `FailedAuthentication`/bad signature | **Do not** retry verbatim. | Fix credentials/certificates/policy; never retry blindly. |
| `soap:Server` / `env:Receiver` | **Conditionally**. | Check fault detail, idempotency, and possible side effects. |
| HTTP `429` or `503` | Possibly with backoff. | Honor valid `Retry-After`, cap attempts, ensure idempotency. |
| HTTP `502/504` | Conditionally. | Separate proxy failure from unknown upstream state; query/idempotency. |
| HTTP `404/405/415` | Usually **no**. | Fix URL/method/`Content-Type` first. |
| Connection refused before sending bytes | May retry if endpoint briefly unavailable. | Check actual network stack; obey bounded retry policy. |
| Timeout after sending request | **Not safe by default**. | Outcome unknown; requires lookup, idempotency, or business compensation. |
| Business rejection `OUT_OF_STOCK` | Usually no immediate retry. | Follow ordering workflow and inventory refresh schedule. |
| Valid SOAP response with `status=REJECTED` | Not a transport retry. | Handle per business/XSD logic. |

Never assume `soap:Server` is always transient. Server faults can stem from persistent bugs, misconfiguration, or partially committed transactions. When retrying, apply exponential backoff, jitter, time/attempt caps, circuit breakers, and observability to avoid retry storms against struggling backends.

### 10.3. Which IDs Stay Constant vs. Change Across Attempts

| ID | On retrying the same operation |
| --- | --- |
| `correlationId` | Usually kept to link one workflow. |
| `idempotencyKey` | **Kept** for the same business intent. |
| `requestId`/attempt ID | **Regenerated** to distinguish each attempt. |
| WS-Addressing `MessageID` | Per retransmission/contract model; align between both sides. |
| Trace/span IDs | Per propagation/tracing semantics; do not assume identical spans per attempt. |

When using `WebServiceTemplate`, implement retries in a clean wrapper/application layer rather than wrapping every `marshalSendAndReceive` in `catch(Exception) { retry(); }`.

## 11. Designing Stable Error Categories for Users and Operations

Enterprise projects should define an "error contract" separating **machine-readable codes** from **display messages**. Example:

~~~json
{
  "category": "SOAP_SENDER_FAULT",
  "code": "INVALID_AMOUNT",
  "retryable": false,
  "correlationId": "corr-27a",
  "message": "Invalid order creation request"
}
~~~

This is an **illustrative internal outcome format** for client wrappers/monitoring—**not a standard SOAP Fault** or JSON returned automatically by Spring-WS. On the wire, SOAP Faults must conform to SOAP 1.1/1.2; Fault details follow XSD/WSDL.

Principles:

1. Classify by error layer (SOAP, HTTP, network, security, contract, business).
2. Use stable QName/XSD codes or signed-off enums—never match localized `faultstring`s.
3. Expose only safe data to users; keep technical details in access-controlled logs.
4. Record `correlationId`/`requestId` to trace across service hops.
5. Never put raw SOAP Envelopes, WS-Security tokens, credentials, or PII into metric labels/logs.
6. Ensure new error codes do not crash older clients; include an `UNKNOWN_REMOTE_FAULT` or `UNCLASSIFIED` fallback.

### 11.1. Classifying Security Faults Without Leaking Secrets

Log events like `WS_SECURITY_SIGNATURE_INVALID`, `TOKEN_EXPIRED`, `TLS_CERTIFICATE_REJECTED`, or `HTTP_AUTH_FORBIDDEN` matching the true failure source. Avoid logging raw tokens, private keys, passwords, or entire XML signature references unnecessarily.

You may log approved certificate fingerprints or internal trust policy names, yet never treat logged fingerprints as authorization proof and guard privacy. **Classification must never weaken WS-Security validation.**

### 11.2. Separating End Users from Operations Teams

A `Server/Receiver` SOAP Fault can show users "Service temporarily unavailable, reference corr-27a", while internal logs record technical exceptions and HTTP statuses. Never forward raw upstream `faultstring`s directly to public UIs if they might carry unsafe or unstable text.

For clearly schema-defined business rejections, clients can show vetted business codes/explanations; for instance, insufficient inventory is a **handleable outcome**, not necessarily a "system crash".

## 12. Testing Response Classification: Check Both HTTP and SOAP Body

Unit testing `@Endpoint` methods directly or asserting only `CreateOrderResponse` does not prove clients classify **HTTP `500` with SOAP Fault**, HTML `502` pages, or response-less timeouts properly. Test across multiple layers.

### 12.1. Mandatory Test Matrix

| Test case | Observed HTTP | SOAP Body / transport | Expected client outcome |
| --- | --- | --- | --- |
| SOAP 1.1 success | `200`, `text/xml` | XSD-valid `CreateOrderResponse`. | `SUCCESS` or business result. |
| Business rejection | `200` per contract | `CreateOrderResponse` with `REJECTED`. | `BUSINESS_REJECTED`, no transport retry. |
| SOAP 1.1 Client Fault | Usually `500` | `soap:Fault/faultcode=soap:Client`. | `SOAP_SENDER_FAULT`, parse detail. |
| SOAP 1.1 Server Fault | Usually `500` | `soap:Fault/faultcode=soap:Server`. | `SOAP_RECEIVER_FAULT`, retry per policy. |
| SOAP 1.2 Sender Fault | Per binding, possibly `400` | `env:Fault/env:Code/env:Value=env:Sender`. | `SOAP_SENDER_FAULT`, not confused with HTML 400. |
| SOAP 1.2 Receiver Fault | Per binding, possibly `500` | `env:Fault/env:Code/env:Value=env:Receiver`. | `SOAP_RECEIVER_FAULT`. |
| `MustUnderstand` | Per SOAP version/binding | SOAP Fault with `MustUnderstand`. | Classified as SOAP Header processing error. |
| HTTP 404 | `404` | HTML or empty. | `HTTP_TRANSPORT_ERROR`, fix SOAP URL. |
| HTTP 405 | `405` | HTML or empty. | Wrong method; check POST vs. GET WSDL. |
| HTTP 415 | `415` | HTML or empty. | Fix `Content-Type`/SOAP version. |
| Gateway 502 | `502` | HTML page from gateway. | `HTTP_TRANSPORT_ERROR`, do not fabricate Fault. |
| Gateway timeout | `504` or dropped connection | No trustworthy SOAP result. | `OUTCOME_UNKNOWN` if request has side effects. |
| TLS failure | No HTTP response | SSL handshake exception. | `NETWORK_OR_TLS_ERROR`. |
| Malformed XML | Possibly `400/500` or local parse error | Cannot build valid Envelope. | `INVALID_SOAP_RESPONSE` or request parse error. |
| HTTP 200 + SOAP Fault | Non-standard `200` | Body is SOAP Fault. | Flag mismatch, still classify Fault if runtime supports. |
| HTTP 500 + HTML | `500` | Not SOAP XML. | Do not try parsing into `SoapFaultClientException`. |
| HTTP 200 + WSDL-invalid XML | `200` | Valid Envelope yet wrong output QName/type. | `CONTRACT_UNMARSHALLING_ERROR`. |
| Invalid WS-Security signature | SOAP Fault or HTTP auth error | Depends on security stack. | Classify using evidence from failing layer. |
| Response correlation header | Depends on outcome | Header has valid ID or pre-SOAP error. | Correlate logs/cases; never use ID as credential. |
| One-way message | Possibly `202`/no SOAP output | Contract requires no synchronous payload. | Do not try JAXB-unmarshalling `CreateOrderResponse`. |

**Never force every mock case onto one HTTP status.** A core goal of testing is catching mismatches between HTTP statuses and SOAP contents, especially through reverse proxies. Even if production behaves cleanly today, tests keep clients from silently relying on fragile assumptions.

### 12.2. Testing Client SOAP Fault Handling with `MockWebServiceServer`

Spring-WS Test provides `MockWebServiceServer` to mock SOAP servers returning responses or SOAP Faults, verifying the `WebServiceTemplate` wrapper. Abbreviated example:

~~~java
import java.util.Locale;
import org.springframework.ws.test.client.MockWebServiceServer;

import static org.springframework.ws.test.client.RequestMatchers.anything;
import static org.springframework.ws.test.client.ResponseCreators.withServerOrReceiverFault;
import static org.junit.jupiter.api.Assertions.assertThrows;

// template already configured with marshaller, SOAP version, and sender.
MockWebServiceServer server =
    MockWebServiceServer.createServer(template);

server.expect(anything())
      .andRespond(withServerOrReceiverFault(
          "Temporary service failure", Locale.ENGLISH));

assertThrows(
    SoapFaultClientException.class,
    () -> template.marshalSendAndReceive(validJaxbRequest)
);

server.verify();
~~~

This assumes JUnit 5, matching Spring-WS Test version, imported `SoapFaultClientException`, and a contract-compliant `validJaxbRequest` JAXB root. If a project installs a **custom `FaultMessageResolver`**, the thrown exception may differ and tests should assert that resolver's behavior. `MockWebServiceServer` focuses on the client pipeline; gateway HTTP behaviors are not simulated as fully as real transport.

To test **HTTP `502` + HTML**, TLS handshakes, and proxy timeouts, use an embedded HTTP server, test proxy, or controlled end-to-end environment rather than relying solely on fault-response creators.

### 12.3. Testing the Server with `MockWebServiceClient`

On the Spring-WS server side, `MockWebServiceClient` sends XML payloads through an `ApplicationContext` containing endpoint mappings, interceptors, and exception resolvers. Example:

~~~java
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

// applicationContext contains @Endpoint, validator, fault resolver.
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

String invalidXml =
    "<ord:CreateOrderRequest " +
    "xmlns:ord=\"urn:example:orders:v1\">" +
    "<ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>" +
    "<ord:amount>-1</ord:amount>" +
    "</ord:CreateOrderRequest>";

// Assumes resolver maps input error to Client/Sender Fault.
client.sendRequest(withPayload(new StringSource(invalidXml)))
      .andExpect(clientOrSenderFault());
~~~

**This example assumes a resolver maps input errors into a Client/Sender Fault.** Never assume all validation errors share one Fault code: schema interceptors, endpoint adapters, and exception resolvers may route them differently per contract. Tests must verify SOAP version, `detail`, and live config.

`clientOrSenderFault()` illustrates matching that Fault category; matchers and failure reporting can vary by Spring-WS version. Verify APIs, compilation, and behavior against your exact dependency version.

### 12.4. Testing Raw HTTP + SOAP in Test Environments

If the WSDL publishes the SOAP endpoint at `http://localhost:8080/ws`, save a test Envelope in `create-order.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>-1</ord:amount>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Using PowerShell:

~~~powershell
curl.exe --include --request POST --header 'Content-Type: text/xml; charset=utf-8' --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' --data-binary '@create-order.xml' "http://localhost:8080/ws"
~~~

`SOAPAction` and URL here are **illustrative**; take real values from `wsdl:binding/soap:operation` and `soap:address`. When a client receives `500`, check **`Content-Type` and Body**. If Body holds a standard SOAP Fault, classify by Fault code/detail; if HTML `500` or empty Body, classify as HTTP/transport—not a business Fault.

Test multiple variants:

- Change XML root namespace from `v1` to `v2` to verify endpoint mapping.
- Send a SOAP 1.2 Envelope to a SOAP 1.1-only endpoint (and vice versa).
- Omit WS-Security Headers when contracted.
- Target the GET WSDL path `/ws/orders.wsdl` instead of the SOAP endpoint URL to observe contract retrieval vs. SOAP POST.
- Simulate upstream returning HTML `502`/`504` via a test proxy instead of forcing the SOAP server to emit fake Faults.
- Drop connections/induce timeouts in a controlled environment to test `OUTCOME_UNKNOWN` and idempotency.

## 13. Troubleshooting: From Symptom to Error Layer

| Symptom | Possible cause | Where to check |
| --- | --- | --- |
| Client throws `SoapFaultClientException` | Server returned a valid SOAP Fault. | Fault QName/code/reason/detail, SOAP version, WSDL. |
| Client throws `WebServiceTransportException` | HTTP error not handled as SOAP Fault or transport rejected call. | Status, `Content-Type`, sanitized raw response, proxy logs. |
| Client throws I/O or SSL exception | DNS, connect timeout, TLS cert/trust, socket reset. | Network, TLS, JVM truststore, timeouts; any HTTP response? |
| HTTP `500` with no Fault | Server/proxy error, HTML/empty body, or binding mismatch. | Inspect `Content-Type`/Envelope; never force into SOAP. |
| HTTP `200` yet triggers Fault | Partner emits SOAP Fault with status 200 or fault-detection config. | Check binding spec, response Body, template settings. |
| HTTP `400` + SOAP 1.2 Fault | Likely Sender Fault per HTTP binding. | Parse SOAP 1.2 Code/Subcode/Reason/Detail. |
| HTTP `415` | Wrong media type or SOAP version. | `text/xml` vs. `application/soap+xml`, `SOAPAction`/action parameter. |
| HTTP `404` | POSTing to WSDL URL or wrong context path/reverse proxy. | Compare `soap:address`, servlet mapping, host/port/context. |
| HTTP `405` | Sending GET/POST to wrong endpoint. | Check HTTP method and WSDL retrieval path. |
| `MustUnderstand` Fault | Mandatory header unhandled by SOAP processor. | QName, actor/role, WSDL/policy, WS-Addressing/security interceptors. |
| `VersionMismatch` Fault | Client and server disagree on SOAP Envelope version. | WSDL binding, namespace, `Content-Type`. |
| Fault message shows localized text | Client matches `faultstring` with fixed strings. | Use code/QName and detail schema; never string-match. |
| JAXB failure on HTTP `200` | Normal SOAP Body mismatches expected output QName/XSD. | Generated classes, `JAXBElement`, JAXB package, schema version. |
| Timeout followed by duplicate orders | Retried non-idempotent request on unknown outcome. | Idempotency key/store, correlation/attempt IDs, status lookup. |
| SOAP Fault lacks correlation | Server omitted header echo / Fault path differs from success. | Interceptor chain, Fault resolver, trust boundary. |
| No Envelope log despite HTTP arrival | Parser/endpoint mapping failed before logging interceptor. | Gateway/servlet traces, message factory, mapping logs. |
| Logs expose credentials | Raw Envelope/message tracing enabled. | Disable debug tracing, redact data, log metadata only. |

### 13.1. When HTTP Status and SOAP Body Conflict

Diagnostic steps:

1. Verify whether the body is a valid SOAP Envelope matching version and namespace.
2. Check whether `Fault` exists inside SOAP Body, never relying solely on `500` or `200`.
3. Cross-check WSDL binding and client/runtime behavior.
4. Check whether a gateway/proxy altered HTTP status or `Content-Type`.
5. If a legacy endpoint is non-compliant, document the exception and build a tested compatibility adapter rather than ignoring HTTP errors across all SOAP calls.

### 13.2. When All You Know Is a Timeout

Timeouts occur at many points: before sending, mid-send, after sending, post-commit, or while reading the response. Knowing only "client timed out" is **insufficient to conclude the server had no side effects**.

Reasonable options: query status by authorized business/correlation ID, use an idempotency key for safe retries, or apply business compensation per design. Never classify an uncertain timeout as `BUSINESS_REJECTED` or `SUCCESS`.

## 14. Client Design Mistakes to Avoid

### 14.1. Checking Only HTTP Status Codes

~~~java
// Wrong when calling SOAP over HTTP:
if (httpStatus == 200) {
    return SUCCESS;
}
if (httpStatus == 500) {
    return SERVER_FAULT;
}
~~~

This misses valid SOAP Faults paired with non-standard HTTP statuses (interoperability) and treats every HTML `500` as a SOAP Fault. **Use a SOAP-aware client** and separate Faults, messages, and transport clearly.

### 14.2. Turning Every Exception Into a Retry

~~~java
// Wrong: may replay an already-committed payment.
try {
    submitPayment();
} catch (Exception exception) {
    submitPayment();
}
~~~

Evaluate operation side effects, which layer failed, and whether idempotency is enforced. On `SoapFaultClientException` from validation or security, retrying verbatim merely adds load. On network timeouts, you lack evidence of transaction outcome.

### 14.3. Depending on `faultstring` Instead of Contracted Error Codes

The phrase `"Invalid amount"` can be translated, rephrased, or rewritten by another backend. Using the SOAP Fault QName and `detail` codes defined in XSD is far more durable.

### 14.4. Returning REST-Style HTTP `404` for SOAP Business Errors

Suppose SOAP operation `GetOrder` reports a missing order. If contract-first design specifies a SOAP Fault with detail `ORDER_NOT_FOUND`, the server should emit that **Fault contract**—never switch arbitrarily to an Envelope-less HTTP `404` just because REST uses `404`.

This **does not contradict HTTP `404`** when the SOAP endpoint URL itself does not exist: HTTP routing failure differs from business "order not found".

### 14.5. Putting `Throwable#getMessage()` Into Fault Detail

Exception messages can contain SQL, table names, server paths, tenants, tokens, or customer data. Map to safe published error codes, log technical details in protected systems, and link via correlation ID.

## 15. Case Exercises

### Scenario A — HTTP `500` from Gateway with HTML

Client POSTs `CreateOrder` and receives HTTP `500`, `Content-Type: text/html`, body containing a proxy error page.

**Answer:** classify as HTTP/transport error; **cannot call this a SOAP Fault** since no SOAP Envelope/Fault exists. Inspect proxy/upstream and gateway correlation/request ID. Retry only if idempotency and business state allow.

### Scenario B — SOAP 1.1 Fault from Negative Amount

Client receives HTTP `500` + SOAP 1.1 `soap:Fault/faultcode=soap:Client`, detail `INVALID_AMOUNT`.

**Answer:** this is a request-related SOAP Sender/Client Fault. Fix inputs; do not resend the identical request. The client can translate `INVALID_AMOUNT` into a structured validation error for users.

### Scenario C — SOAP 1.2 Sender Fault with HTTP `400`

Endpoint uses SOAP 1.2, returning `env:Fault/env:Code/env:Value=env:Sender` and HTTP `400`.

**Answer:** parse the **SOAP 1.2 Fault** by namespace/Code/Reason/Detail rather than dismissing it as a generic "HTTP Bad Request". Inspect `Subcode` and published detail for the specific failure.

### Scenario D — HTTP `200`, Body Contains a Fault

A legacy partner returns HTTP `200` carrying a `soap:Fault`.

**Answer:** behavior violates typical SOAP 1.1 HTTP binding expectations; the client should still detect the SOAP Fault if its stack allows, while logging an interoperability mismatch and prioritizing fixing the partner/binding. Never treat `200` alone as proof of business success.

### Scenario E — Payment Timeout

Client gets no response after sending `ReservePayment`. It does not know whether the server recorded the transaction.

**Answer:** `OUTCOME_UNKNOWN`. Never automatically send a new payment command with a different key. Use the idempotency key of the same intent, query transaction status, or invoke the contracted compensation workflow.

### Scenario F — TLS Error vs. WS-Security Fault

Case 1: Java client throws `SSLHandshakeException` before receiving any HTTP status. Case 2: client receives a SOAP Fault reporting an expired `UsernameToken`.

**Answer:** Case 1 is a TLS/transport error requiring certificate and trust inspection. Case 2 is a SOAP message security Fault requiring WS-Security policy/clock skew/token review; never lump both into a generic `HTTP 500`.

### Scenario G — Normal Response Reporting `REJECTED`

A WSDL-compliant SOAP response carries `CreateOrderResponse/status=REJECTED` and `reasonCode=OUT_OF_STOCK`.

**Answer:** this is a **business rejection** when modeled that way in the contract. Never convert it into `SoapFaultClientException` or infinitely retry; handle per business workflow and inform the user.

## 16. Application Response-Handling Decision Model

In client adapters, represent outcomes in one of three high-level branches:

~~~text
RemoteCallOutcome
  ├── Completed
  │   ├── Accepted: response matches WSDL/XSD
  │   └── Rejected: valid business response indicating rejection
  ├── Faulted
  │   ├── SoapFault: code/reason/detail
  │   ├── HttpTransportError: sanitized status and metadata
  │   └── ProtocolOrContractError: XML/QName/JAXB mismatch
  └── Uncertain
      └── No authoritative response: timeout, connection lost
~~~

This is an **application model**, not Spring-WS classes. It helps because "completed an HTTP call" and "completed a business transaction" are two distinct statements.

### 16.1. Mapping Outcomes to Next Actions

| Category | Appropriate action | What NOT to do |
| --- | --- | --- |
| `SUCCESS` | Record outcome, process domain response. | Do not skip output contract checks. |
| `BUSINESS_REJECTED` | Report business status, follow workflow. | Do not retry assuming a network glitch. |
| `SOAP_SENDER_FAULT` | Fix inputs/policy, classify detail. | Do not retry identically forever. |
| `SOAP_RECEIVER_FAULT` | Query status, retry conditionally, alert downstream. | Do not assume "not committed". |
| `HTTP_TRANSPORT_ERROR` | Inspect status, `Content-Type`, proxy/gateway. | Do not fabricate a `SoapFault` from HTML. |
| `NETWORK_OR_TLS_ERROR` | Fix connectivity/trust/timeouts, assess outcome. | Do not attribute to business validation. |
| `CONTRACT_UNMARSHALLING_ERROR` | Compare schema, JAXB mapping, WSDL, SOAP version. | Do not silently substitute empty/default objects. |
| `OUTCOME_UNKNOWN` | Query status, use idempotency or compensation per design. | Do not assume hard failure and submit a fresh duplicate action. |

### 16.2. What Should Observability Capture?

To troubleshoot a failed SOAP call, logs might contain:

~~~text
timestamp=2026-11-27T02:00:00Z
service=orders-client
operation=CreateOrder
correlationId=corr-27a
requestId=req-002
soapVersion=1.1
httpStatus=500
faultCode={http://schemas.xmlsoap.org/soap/envelope/}Client
faultDetailCode=INVALID_AMOUNT
outcome=SOAP_SENDER_FAULT
retryable=false
~~~

This is synthetic sample data. Not every error has every field. On TLS failures, `httpStatus` and `faultCode` may be absent. On gateway HTML errors, HTTP status exists without a SOAP Fault. Loggers should **omit or leave null truthfully** rather than inventing a guessed Fault code.

Never log raw SOAP Envelopes holding WS-Security tokens, assertions, PII, or sensitive transaction payloads. When debugging XML, use synthetic fixtures and controlled diagnostic workflows.

## 17. Review Questions

1. Why is `HTTP 500` not synonymous with a SOAP Fault? Give two examples—one with a Fault and one without.
2. In SOAP 1.1, how do `faultcode`, `faultstring`, and `detail` differ in purpose?
3. How does SOAP 1.2's `Code/Subcode/Reason/Detail` differ from SOAP 1.1?
4. Why can a SOAP 1.2 `Sender` Fault pair with HTTP `400` under its HTTP binding?
5. How does a normal SOAP response `status=REJECTED` differ from a SOAP Fault?
6. Why should `SoapFaultClientException` not be handled the same way as a TLS timeout or HTTP `502`?
7. Through what mechanism does `WebServiceTemplate` handle Faults, and what must you verify when integrating an endpoint with non-standard HTTP statuses?
8. When should you use `@SoapFault` on exceptions vs. a custom exception resolver to build XSD-compliant `detail`?
9. Why can `PayloadValidatingInterceptor` reject a request before the `@Endpoint` method runs?
10. Why does a `MustUnderstand` SOAP Fault relate more to SOAP Headers than business-data validation?
11. When a client times out after sending `CreateOrder`, how should the business outcome be classified?
12. How do correlation IDs and idempotency keys differ in retry design?
13. How does HTTP `404` for a nonexistent SOAP URL differ from business error `ORDER_NOT_FOUND`?
14. Which scenarios must be tested through real HTTP/proxies instead of solely `MockWebServiceServer`?
15. Why are multilingual `faultstring`s not stable keys for deciding retries?

## 18. Pre-Deployment Checklist for SOAP Clients

| Question | Completion criteria |
| --- | --- |
| Accurate SOAP version? | SOAP 1.1/1.2, `Content-Type`, Envelope namespace match WSDL binding. |
| HTTP vs. SOAP separated? | Not equating all HTTP 500s with Faults or all HTTP 200s with business success. |
| Proper SOAP Fault parsing? | Reads Code/Reason/Detail per version; namespace-aware QNames. |
| Stable error classification? | Distinct categories for Fault, transport, TLS, invalid XML, contract/JAXB, business, unknown. |
| Published Fault detail? | XSD/WSDL defines structures/error codes parsed by clients if required by business. |
| Clear server exception mapping? | `@SoapFault`/resolvers configured properly with zero internal leaks. |
| Active XSD validation? | Validators/interceptors registered and tested on required requests/responses. |
| WS-Security/TLS handled at right layers? | Header security, certificates, trust, and authorization separate from Fault/transport. |
| Proper client fault resolver? | `WebServiceTemplate` never ignores Faults or swallows failures. |
| Safe retries? | Idempotency or status lookup, plus backoff/limits/circuit breakers. |
| Timeout outcomes represented honestly? | Never assume zero side effects simply because the response was lost. |
| Success vs. rejection separated? | Normal responses validated against XSD and business status. |
| Zero data leaks in monitoring? | Logs track sanitized codes, HTTP status, correlation/trace IDs; never dump secrets. |
| Interoperability tested? | Java/.NET/legacy clients read SOAP Faults and normal responses per WSDL. |
| Gateway failures tested? | HTML HTTP errors, 502/504, TLS timeouts, malformed XML tested separately. |
| SOAP 1.2 and Header Faults tested? | `Sender`/`Receiver`, `MustUnderstand`, `VersionMismatch` tested within supported scope. |
| Versioning strategy defined? | Error codes and detail schemas preserve compatibility or include migration plans. |

### Key Takeaways

- **SOAP Faults reside in the SOAP Body** with SOAP 1.1/1.2 structure; **HTTP statuses belong to transport/binding** and do not replace Faults.
- **SOAP 1.1 HTTP binding commonly pairs SOAP Faults with HTTP 500**, whereas **SOAP 1.2 bindings map statuses more broadly** such as Sender/Receiver Faults. Inspect both HTTP status and actual SOAP XML.
- **`faultstring`/`Reason` is human-readable text**; clients should classify via Fault code/QName and XSD/WSDL `detail`, never prose wording.
- In Spring-WS, **`WebServiceTemplate`/`SoapFaultClientException`** handles SOAP Faults on the client; servers use **`@SoapFault` or exception resolvers** to produce compliant Faults. HTTP/TLS, JAXB, and business responses must be handled separately.
- **A timeout never proves the server did not commit.** Retries must rely on idempotency/status lookups, especially for order creation and payments.
- **XSD validation, WS-Security, certificates, and SOAP Faults belong to different layers.** Test the entire pipeline—including gateways/HTTP and Java or cross-language partner clients—for resilient enterprise integrations.
