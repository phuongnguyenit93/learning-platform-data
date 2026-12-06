# SOAP Faults, HTTP Status Codes, and Connection Errors

## 1. Context: A SOAP Call Can Fail at Multiple Layers

When integrating enterprise systems with **Spring Web Services (Spring-WS)** using a **contract-first** approach, the client sends a SOAP Envelope over HTTP(S) to an endpoint defined in WSDL. When the expected result is not returned, you must identify which layer failed before changing code, reporting an error to users, or retrying the request.

Three easily confused scenarios:

1. **SOAP Fault:** the receiver generated a SOAP message describing an error; the error has `Code`/`Reason` or `faultcode`/`faultstring`, and optionally contract-defined details.
2. **HTTP error:** the client receives an HTTP response with an unexpected status code, such as `401`, `404`, `415`, or `503`; the body may contain a SOAP Fault, HTML, JSON, plain text, or nothing at all.
3. **Connection error:** no valid HTTP response is available to read, such as DNS failure, TCP connection failure, TLS handshake failure, or timeout.

**You cannot look at HTTP 500 alone and conclude a SOAP Fault is present; nor can you see a timeout and conclude the server did not process the request.**

This lesson in the **SOAP Protocol** chapter helps you read Faults in SOAP 1.1/1.2, understand their relationship to HTTP, handle exceptions in Spring-WS endpoints and SOAP clients, and establish sound rules for diagnostics, testing, and safe retries.

## 2. Identifying the Error Layer in Processing Order

A SOAP call over HTTPS can traverse these steps:

~~~mermaid
flowchart TD
    A[SOAP client application] --> B[DNS and TCP connection]
    B --> C[TLS handshake if HTTPS]
    C --> D[HTTP proxy / gateway / web server]
    D --> E[Read and validate SOAP Envelope]
    E --> F[XML / WS-Security verification]
    F --> G[Spring-WS endpoint]
    G --> H[Business logic / downstream systems]
    H --> I[SOAP response or SOAP Fault]
    I --> J[HTTP response to client]
~~~

Failures at **DNS, TCP, or TLS** normally leave no SOAP Envelope on the client because execution never reached the SOAP message layer. Errors at a **gateway** may produce an HTTP response without a SOAP Fault. Errors in **SOAP processing, security, endpoint, or business logic** can be represented as a SOAP Fault if the receiver is able to construct a valid SOAP response.

| Observation at Client | Valid Conclusion | What Cannot Yet Be Confirmed |
| --- | --- | --- |
| Received SOAP Envelope with valid `Fault` element | A SOAP error response was returned | Not certain the error is business-level; could be security or SOAP infrastructure |
| HTTP 500 and HTML body | HTTP server/proxy reported an error | No evidence this is a SOAP Fault |
| HTTP 404 | URL/route did not match a resource | Unknown whether the SOAP endpoint was ever reached |
| HTTP 200 and normal SOAP Body | SOAP-layer exchange appears successful | Business result may still be an error if the application uses custom error conventions |
| Connect timeout, DNS failure, TLS handshake failure | No complete HTTP response exists | Cannot infer an HTTP status code or SOAP Fault |
| Read timeout after sending request | Client did not receive response in time | Server may already have executed the operation |

Diagnostic rule: **check whether an HTTP response was received → check HTTP status and Content-Type → check if the body is a valid SOAP Envelope → check for a SOAP Fault → read business error details and system traces**.

## 3. SOAP Fault Structure in SOAP 1.1

SOAP 1.1 uses the envelope namespace:

`http://schemas.xmlsoap.org/soap/envelope/`

Example error response for a customer lookup operation:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8
~~~

~~~xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:err="urn:example:customer:fault:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Customer ID is invalid</faultstring>
            <detail>
                <err:ValidationFault>
                    <err:code>CUSTOMER_ID_INVALID</err:code>
                    <err:field>customerId</err:field>
                    <err:message>Customer ID must not be blank</err:message>
                </err:ValidationFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

In SOAP 1.1, `Fault` sits directly inside `soap:Body` and typically contains:

| Component | Role |
| --- | --- |
| `faultcode` | SOAP-level error classification code, e.g., `Client` or `Server` |
| `faultstring` | Human-readable description; do not parse it to drive business logic |
| `faultactor` | Optional element identifying the actor associated with the fault |
| `detail` | Detailed error information, typically carrying XML conforming to a service-defined namespace and schema |

Key standard `faultcode` values in SOAP 1.1:

- `VersionMismatch`: The Envelope version is unsupported by the receiver.
- `MustUnderstand`: A SOAP Header marked `mustUnderstand` could not be processed by the target node as required.
- `Client`: The sender's message has invalid syntax or lacks required information for processing.
- `Server`: The receiver encountered an error while processing the message.

`Client`/`Server` describe the **origin of the fault at the SOAP layer**, not HTTP 4xx/5xx numbers. For instance, a SOAP 1.1 Fault with code `soap:Client` still typically accompanies **HTTP 500** per the SOAP 1.1 HTTP binding—not HTTP 400 by default.

`detail` allows representing business/validation errors as structured XML publishable in XSD/WSDL. Integrated systems should rely on **structured error codes** like `CUSTOMER_ID_INVALID` when specified by the contract, rather than matching literal `faultstring` text that may vary across languages or versions.

## 4. SOAP Fault in SOAP 1.2

SOAP 1.2 uses a different envelope namespace:

`http://www.w3.org/2003/05/soap-envelope`

Equivalent Fault example in SOAP 1.2:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/soap+xml; charset=utf-8
~~~

~~~xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:err="urn:example:customer:fault:v1">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:Sender</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Customer ID is invalid</env:Text>
            </env:Reason>
            <env:Detail>
                <err:ValidationFault>
                    <err:code>CUSTOMER_ID_INVALID</err:code>
                    <err:field>customerId</err:field>
                </err:ValidationFault>
            </env:Detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
~~~

Primary components:

| SOAP 1.1 | SOAP 1.2 | Meaning |
| --- | --- | --- |
| `faultcode` | `env:Code/env:Value` | Primary fault code |
| Custom subcodes by convention | `env:Code/env:Subcode` | Hierarchical fault code, nestable |
| `faultstring` | `env:Reason/env:Text` | Descriptive text with language tag via `xml:lang` |
| `faultactor` | `env:Role` / `env:Node` | Role and node information involved |
| `detail` | `env:Detail` | Application-specific error details |

In SOAP 1.2, the two primary fault codes corresponding to SOAP 1.1's `Client`/`Server` become **`Sender`/`Receiver`**. In addition to `VersionMismatch` and `MustUnderstand`, there is `DataEncodingUnknown`. Differences in element names, namespaces, and fault codes mean a **SOAP 1.1 client cannot automatically parse a SOAP 1.2 Fault**.

The SOAP 1.2 HTTP binding differentiates fault types by HTTP status, where **400** can pair with a `Sender` Fault and **500** can pair with a `Receiver` Fault. Check the binding and SOAP product in use; do not blindly enforce one HTTP status code for all SOAP 1.2 Faults.

## 5. How Does a SOAP Fault Differ from an HTTP Status Code?

**HTTP status** describes the request outcome at the HTTP layer. **SOAP Fault** is an XML structure inside the SOAP Body conveying error information at the SOAP layer. When SOAP runs over HTTP, both layers coexist and must be read together.

### 5.1. Practical Reference Table

| HTTP Status | When It May Occur | Guaranteed to Contain a SOAP Fault? |
| --- | --- | --- |
| `200 OK` | Normal SOAP response returned; sometimes non-standard systems use custom error conventions | No |
| `202 Accepted` | Request accepted without a synchronous result; depends on MEP/binding | No |
| `400 Bad Request` | Malformed HTTP/XML request; SOAP 1.2 may use this for Sender Faults | No |
| `401 Unauthorized` | Unauthenticated at the HTTP/proxy layer | No |
| `403 Forbidden` | Authenticated but unauthorized, or blocked by an HTTP-layer policy | No |
| `404 Not Found` | Wrong endpoint URL, reverse proxy route, or path | No |
| `405 Method Not Allowed` | E.g., sending GET to an endpoint that only accepts POST | No |
| `415 Unsupported Media Type` | `Content-Type` does not match the SOAP version/binding | No |
| `500 Internal Server Error` | SOAP 1.1 Fault, server processing error, or error page generated by framework/proxy | No |
| `502 Bad Gateway` | Gateway received an invalid response from upstream | No |
| `503 Service Unavailable` | Service temporarily unavailable, overloaded, or under maintenance | No |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | No |

Rules to remember:

1. **SOAP 1.1 over HTTP:** when SOAP processing fails and returns a SOAP Fault, the SOAP 1.1 binding specifies **HTTP 500** alongside the Envelope containing the Fault. Thus, `soap:Client` does not equate to HTTP 400.
2. **SOAP 1.2 over HTTP:** differs from SOAP 1.1; sender errors can accompany HTTP 400, and receiver errors can accompany HTTP 500. Errors occurring before Envelope creation still yield HTTP-only errors.
3. **Any version:** HTTP 500 does not guarantee the body contains a SOAP Fault; inspect `Content-Type` and parse the body.
4. **Any version:** a SOAP Fault can travel over non-HTTP transports/bindings, so a SOAP Fault cannot be defined by a specific HTTP code.

### 5.2. Content-Type and SOAP Version

Typical SOAP 1.1 HTTP request:

~~~http
POST /ws/customers HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:getCustomer"
~~~

SOAP 1.2 example:

~~~http
POST /ws/customers HTTP/1.1
Host: api.example.test
Content-Type: application/soap+xml; charset=utf-8; action="urn:getCustomer"
~~~

`SOAPAction` is an HTTP header defined by the SOAP 1.1 HTTP binding; SOAP 1.2 can carry action as a parameter of the `application/soap+xml` media type. Action values must match the WSDL and endpoint configuration. Sending the wrong `Content-Type`, envelope namespace, or action can trigger `415`, routing errors, or a SOAP Fault depending on the stack.

**Do not infer the SOAP version solely from an operation name:** inspect the SOAP binding in the WSDL, the Envelope namespace, and the actual `Content-Type` on the wire.

## 6. Connection Errors: When No HTTP Response Exists to Parse

Transport errors occurring at DNS, TCP, TLS, sockets, or timeouts are typically observed by clients as exceptions. In such cases, there is no guarantee an HTTP status or SOAP Fault exists.

| Symptom | Common Causes | What to Check |
| --- | --- | --- |
| DNS lookup failure | Wrong hostname, DNS resolution failure | Host in URL/WSDL, internal DNS, network |
| Connection refused | No process listening on host:port, firewall rejection | Port, service process, network policy |
| Connect timeout | TCP handshake did not complete in time | Firewall, routing, load balancer, timeout settings |
| TLS handshake failure | Cipher/protocol mismatch, untrusted certificate chain, hostname mismatch, missing mTLS client cert | Truststore, keystore, certificate chain, hostname, TLS protocol |
| Read timeout / socket timeout | Request sent, yet response data did not arrive in time | Processing time, gateway timeout, long-running job, backend |
| Connection reset / EOF | Connection closed abruptly | Proxy, server restart, idle timeout, keep-alive |
| HTTP 502/504 | Gateway returned an error on behalf of upstream | Proxy logs/traces, upstream health, timeout policies |

**Distinguish connect timeout from read timeout:** a connect timeout typically happens before sending the payload over a new connection; a read timeout can happen **after the receiver has already accepted or processed the request**. Neither alone proves whether the server ran business logic without reconciliation.

Money transfer example: the client sends a SOAP request, the server commits the transfer, and the response is dropped; the client sees a read timeout. If the client resends the exact request without deduplication, the server could transfer the funds a second time. Therefore, **a timeout never automatically permits unconditional retries**.

TLS failures can prevent an HTTP request entirely; in that case, you cannot expect the Spring-WS endpoint to return a SOAP Fault. An HTTP `401` from Basic Auth or HTTP `403` from a reverse proxy can also occur before the message reaches the SOAP layer. Conversely, a WS-Security signature check inside the SOAP Header can be rejected by a SOAP security interceptor with a SOAP Fault once the message enters SOAP processing.

## 7. Distinguishing SOAP Errors from Headers, Schemas, and Business Logic

Not every SOAP Fault originates from code inside `@Endpoint`. In Spring-WS, multiple steps may execute before the `@Endpoint` method is called:

| Detection Point | Example | Possible Outcome |
| --- | --- | --- |
| SOAP processor | Wrong Envelope namespace, unhandled `mustUnderstand` header | `VersionMismatch` or `MustUnderstand` Fault |
| XML parser | Malformed XML | Parse error; returned as Fault or HTTP error depending on stack |
| XSD validator/interceptor | Missing required element or wrong data type | Sender-side SOAP Fault if payload validation and fault mapping are configured |
| WS-Security interceptor | Bad signature, expired token, invalid timestamp | Typically a security Fault, depending on library and config |
| Endpoint/service | Invalid customer ID, missing record, downstream unavailable | Business Fault or receiver-side Fault per contract |
| Reverse proxy/web server | Wrong route, request size limit, HTTP auth, upstream disconnect | May be a plain HTTP error with no SOAP Fault |

With **contract-first**, business error structures should be defined as XML elements/types in XSD and explicitly linked to `wsdl:fault` when typed fault messages are required. Runtime Fault generation must match the WSDL contract; adding arbitrary `<detail>` elements without publishing their schema can prevent generated clients from decoding them.

Note: `wsdl:fault` does not cover every network failure or HTTP error. WSDL describes service-level messages/operations; dropped connections or HTML gateway errors fall outside the business Faults that WSDL-generated clients anticipate.

## 8. Returning SOAP Faults in Spring Web Services

### 8.1. Mapping Exceptions to Faults

Spring-WS provides `EndpointExceptionResolver` implementations to map endpoint exceptions to SOAP Faults, including **`SoapFaultAnnotationExceptionResolver`** and **`SoapFaultMappingExceptionResolver`**. The specific choice and resolver ordering depend on application configuration.

Illustrative example of an input error annotated with `@SoapFault`:

~~~java
import org.springframework.ws.soap.server.endpoint.annotation.SoapFault;
import org.springframework.ws.soap.server.endpoint.annotation.FaultCode;

@SoapFault(
    faultCode = FaultCode.CLIENT,
    faultStringOrReason = "Invalid customer identifier"
)
public class InvalidCustomerIdException extends RuntimeException {
    public InvalidCustomerIdException(String message) {
        super(message);
    }
}
~~~

If the application has **registered `SoapFaultAnnotationExceptionResolver`**, this exception can be translated into a sender-side SOAP Fault. In SOAP 1.1, the typical Fault code is `Client`; with a SOAP 1.2 message factory, the corresponding code is `Sender`. A SOAP 1.1 response over the HTTP binding may still carry **HTTP 500** even though the problem lies in the request data.

Example endpoint raising the error:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class CustomerEndpoint {
    private static final String NS = "urn:example:customer:v1";
    private final CustomerService service;

    public CustomerEndpoint(CustomerService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetCustomerRequest")
    @ResponsePayload
    public GetCustomerResponse getCustomer(
            @RequestPayload GetCustomerRequest request) {
        if (request.getCustomerId() == null
                || request.getCustomerId().isBlank()) {
            throw new InvalidCustomerIdException("customerId is blank");
        }
        return service.findCustomer(request.getCustomerId());
    }
}
~~~

`GetCustomerRequest`, `GetCustomerResponse`, and `CustomerService` in this example are hypothetical application types, not built-in Spring-WS classes; the two DTOs are typically generated from XSD/JAXB. The example uses `String.isBlank()` (Java 11+).

**Caution:** annotating an exception or using `throw` does not guarantee a SOAP Fault if the resolver is unregistered, the exception is intercepted earlier, or the error occurs outside the SOAP endpoint. For errors with WSDL-defined details, add a mechanism to build a schema-compliant `Detail` rather than setting only a message string.

### 8.2. Choosing Appropriate Fault Codes

- **Client/Sender:** contract-violating request, such as missing required fields, bad formats, or unsupported values. Do not retry with the same unfixed payload.
- **Server/Receiver:** the service could not complete processing, such as a temporarily unavailable backend; retryability depends on operation nature and safety policies.
- **VersionMismatch/MustUnderstand:** SOAP Envelope/Header rule violation, usually requiring compatibility configuration fixes or sender changes.
- **Business detail codes:** placed inside `detail`/`Detail` per XSD so clients can distinguish `CUSTOMER_NOT_FOUND`, `BUSINESS_RULE_VIOLATION`, etc.

Never expose stack traces, connection strings, certificate internals, tokens, secret keys, or personal data in external Faults. Internal logs may store bounded diagnostic details with sensitive data masked, alongside correlation IDs for tracing.

## 9. Receiving and Classifying Errors in a Spring-WS SOAP Client

`WebServiceTemplate` handles sending/receiving SOAP messages (typically using `Jaxb2Marshaller` to convert Java objects ↔ XML). When a partner returns an error or connectivity fails, watch for these exception groups:

| Spring-WS Exception Group | Typical Scenario | Recommended Handling |
| --- | --- | --- |
| `SoapFaultClientException` | Recognized SOAP Fault from partner | Read fault code, reason, and contract details |
| `WebServiceTransportException` | HTTP transport reported an error not handled as a successful SOAP Fault | Record transport status/details, inspect body if available |
| `WebServiceIOException` | I/O error, timeout, reset, DNS, handshake… | Identify connection phase and send status; apply cautious retry policy |
| `WebServiceClientException` | Base class for Spring-WS client exceptions | Keep as a fallback handler after more specific types |

Example classification in an integration layer:

~~~java
try {
    Object response = webServiceTemplate.marshalSendAndReceive(request);
    return (GetCustomerResponse) response;
} catch (SoapFaultClientException ex) {
    // SOAP Fault present: inspect fault code/detail per contract.
    log.warn("Partner SOAP Fault: {}", ex.getFaultStringOrReason());
    throw new PartnerSoapFaultException("Partner returned SOAP Fault", ex);
} catch (WebServiceTransportException ex) {
    // HTTP code / transport error not mapped as a SOAP Fault.
    log.warn("Partner HTTP transport error: {}", ex.getMessage());
    throw new PartnerTransportException("Partner HTTP error", ex);
} catch (WebServiceIOException ex) {
    // Could be timeout, reset, DNS, or TLS: business outcome unknown.
    log.warn("Partner I/O error: {}", ex.getMessage());
    throw new PartnerConnectivityException("Partner connection failed", ex);
}
~~~

This is an **illustrative error-handling snippet**, with project-defined `Partner...Exception` classes and `request`/`webServiceTemplate` variables. With `WebServiceTemplate`, Fault recognition also depends on the SOAP message factory, HTTP sender, SOAP version, and connection settings. In particular, write integration tests for **SOAP 1.2 Faults over HTTP 400** and partners returning non-standard statuses; never assume every Fault arrives under the same single exception.

A sound handling strategy separates three paths:

1. **Contract/validation errors:** return a meaningful error to the caller with enough detail to fix the payload.
2. **Business faults:** map structured error codes into the application's domain error model; do not parse descriptive strings.
3. **Transient transport/backend errors:** evaluate retries based on idempotency, execution deadlines, and whether the operation may already have executed.

## 10. Retries: Avoiding Turning Network Errors into Data Corruption

There is no universal rule saying "HTTP 5xx means retry immediately" for all SOAP operations. Retry decisions depend on **root cause**, **whether the operation has side effects**, and **whether the previous call's outcome can be determined**.

| Scenario | Auto-Retry? | Reason |
| --- | --- | --- |
| SOAP Sender/Client Fault due to invalid data | Usually no | Resending the same payload still fails |
| HTTP 401/403 | Not until credentials/config are fixed | Repeating does not solve auth |
| HTTP 404/415 | Not until URL/Content-Type are fixed | Usually a config or contract issue |
| HTTP 503/502/504 for read-only queries | Possible, bounded attempts | May be transient; use backoff |
| SOAP Receiver/Server Fault | Depends on operation | May be transient, yet not necessarily safe to retry |
| Read timeout during order creation/payment | Do not blindly retry | Server may already have committed the transaction |
| Connect failure before sending request | Possible depending on evidence and operation | Still requires bounding retries and attempt counts |

For state-mutating operations, apply one or more safeguards: **unique request IDs / idempotency keys**, server-side deduplication, querying transaction status before resending, reconciliation jobs, or designing operations to be idempotent. Using a correlation ID solely for tracing is **not enough** to prevent double execution; the server must actively detect and reject duplicates.

When retries are allowed, enforce a maximum attempt count, exponential backoff with jitter, an overall timeout budget, and monitor partner impact. Never retry endlessly when a partner is overloaded. For HTTP `Retry-After` headers, weigh the partner's guidance and operation safety before retrying.

## 11. Workflow for Diagnosing a Real SOAP Failure

Suppose a client invokes `CreateOrder` over HTTPS and reports "server error." Rather than immediately assuming a business bug, follow these steps:

**Step 1 — Determine whether an HTTP response arrived.** If the exception is DNS/TLS/connect timeout, focus on host/port/certificate/connectivity config. If it is a read timeout, mark processing status as **unknown** until reconciled.

**Step 2 — Record the HTTP status and non-sensitive metadata.** Verify the actual URL called, POST method, `Content-Type`, SOAP version, action header, and HTTP code. HTTP 404 or 415 usually points to misconfiguration; HTTP 502/504 usually requires gateway logs.

**Step 3 — Inspect the body before parsing a Fault.** If the body starts with proxy HTML or is not a SOAP Envelope, do not parse it as a SOAP Fault. If the body is SOAP XML, check the namespace and `Fault` element inside Body.

**Step 4 — Read the Fault code and detail.** SOAP 1.1: `faultcode`, `faultstring`, `detail`. SOAP 1.2: `Code`, `Reason`, `Detail`. Cross-check structured error codes against XSD/WSDL and integration docs.

**Step 5 — Reconcile on server/gateway.** Use the request ID/transaction ID, timestamp, endpoint, processing duration, and per-request logs to determine whether the operation started or committed. Never log raw bodies containing WS-Security tokens, certificates, user PII, or payment details.

**Step 6 — Choose the remediation.** Fix the request for Sender/Client Faults; fix endpoint/config for 404/415; inspect auth for 401/403; investigate infrastructure for gateway/timeouts; only retry after assessing business safety.

Example contrasting two HTTP 500 responses:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Server</faultcode>
      <faultstring>Backend temporarily unavailable</faultstring>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
~~~

This is a **SOAP 1.1 Fault**, which can be handled under the SOAP contract.

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/html; charset=utf-8

<html><body><h1>Internal Server Error</h1></body></html>
~~~

This is simply an **HTTP error with an HTML body**; a SOAP client must not try to force HTML into a `SoapFault` or JAXB response.

## 12. Interoperability Testing for Contract-First SOAP

Testing Java code in isolation is not enough: you must test **XML on the wire, HTTP status codes, and client behavior**. In Spring-WS, use `MockWebServiceClient` to test endpoints, `MockWebServiceServer` to test clients, and real integration tests over HTTP(S), proxies, and TLS when validating the full delivery path.

| Test Case | Outcome to Verify |
| --- | --- |
| Valid request | Normal SOAP response; HTTP status matches binding |
| XSD-invalid data | Validator/interceptor handles cleanly; Fault generated when application is configured to produce Faults |
| Business error published in WSDL | Fault code/detail matches namespace and XML type |
| SOAP 1.1 `Client` Fault | Client still recognizes the Fault even though HTTP status is normally 500 |
| SOAP 1.2 `Sender` Fault over HTTP 400 | Client recognizes and classifies properly per config/version |
| HTTP 500 with HTML | Classified as transport/server error; does not parse HTML as SOAP Fault |
| HTTP 401/403/404/415 | Surfaces the appropriate auth/route/media error category |
| HTTP 502/503/504 from gateway | Classified as infrastructure error with appropriate retry policy applied |
| Connection refused, bad DNS | Does not assume an HTTP status or SOAP Fault exists |
| Untrusted TLS cert, hostname mismatch | Reports handshake error; does not invoke endpoint successfully |
| Read timeout after server commit | Does not repeat side-effecting action; reconciles via transaction ID |
| Unhandled `mustUnderstand` header | Corresponding Fault emitted when detected by SOAP processor |
| Mismatched SOAP version/Content-Type | Interoperability error detected accurately |
| Fault with business code and sensitive context | Code preserved accurately; no stack trace, secrets, or PII leaked |

Note that some cases cannot be fully simulated using in-memory mocks alone. For example, **TCP resets, TLS handshake failures, and 502 HTML gateways** must be tested against real infrastructure or an appropriate mock HTTP sender, since standard endpoint mocks focus on SOAP payloads and in-app behavior.

When comparing SOAP XML, assert against **namespace URI, element structure, and values**, independent of `soap` or `env` prefixes; two different prefixes can still point to the same namespace. Check element ordering when the schema uses `xs:sequence`. Separate assertions for HTTP status and SOAP Fault codes to avoid conflating the two layers.

## 13. Scenario Exercise

A partner publishes a `CreateInvoice` operation over SOAP 1.1. The client observes four outcomes:

**A.** HTTP 500, body is a SOAP Envelope with `faultcode=soap:Client` and `detail` containing `INVALID_TAX_CODE`.

**B.** HTTP 500, body is HTML reading "upstream service unavailable".

**C.** No HTTP response; the client records a read timeout after sending the request.

**D.** HTTP 415 when sending `application/soap+xml` to an endpoint requiring `text/xml`.

Determine on your own: which case is a SOAP Fault, in which cases can you conclude the invoice was not created, which cases need payload/config fixes, and which case is dangerous to retry immediately?

**Answer hints:**

- **A** is a SOAP 1.1 Fault indicating a sender error. Check `INVALID_TAX_CODE` against the contract and fix the data before resending.
- **B** is a server/gateway HTTP error; there is no evidence the body is a SOAP Fault. Reconcile logs and transaction status.
- **C** is a connection error with an **unknown business outcome**. The server may already have created the invoice; reconcile or enforce deduplication before retrying.
- **D** is a media type / SOAP version compatibility configuration error. Fix `Content-Type`, Envelope, and binding instead of retrying the same message.

Neither **B** nor **C** allows you to conclude with certainty that the invoice was **not** created based solely on what the client currently sees.

## 14. Key Takeaways

- **A SOAP Fault is a structure inside the SOAP Body**, whereas HTTP status is a transport-layer response. Both can coexist yet never replace one another.
- **SOAP 1.1:** `faultcode`/`faultstring`/`detail` with `Client`/`Server` codes; SOAP Faults over HTTP are typically returned with **500** per the SOAP 1.1 binding.
- **SOAP 1.2:** `Code`/`Reason`/`Detail` with `Sender`/`Receiver` codes; HTTP binding rules differ from SOAP 1.1, so **400** or **500** may accompany a SOAP Fault.
- **HTTP 500 does not prove a SOAP Fault exists; HTTP 404/415/502/504 are not automatically SOAP business errors either.** Always inspect XML, namespaces, and `Content-Type`.
- **DNS/TCP/TLS/timeout errors provide no reliable HTTP status or SOAP Fault.** A read timeout can occur after the server has completed the work.
- In **contract-first Spring-WS**, define fault details in XSD/WSDL, configure exception handling on endpoints, classify client exceptions in `WebServiceTemplate`, and test infrastructure failure modes as well.
- For operations with side effects, **retries are only safe when idempotency/deduplication rules exist or business state has been verified**.
