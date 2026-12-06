# Checking HTTP Status, SOAP Faults, and Non-XML Responses

## Learning Objectives

In the **SPRING_WEB_SERVICES** module, SOAP clients must handle both successful responses and errors from the HTTP transport, gateway, and SOAP server. This lesson guides HTTP integration testing to distinguish valid SOAP Faults, HTTP errors without a SOAP Envelope, and responses that have bytes but cannot be read or parsed. The focus is on `WebServiceTemplate`, HTTP `WebServiceMessageSender`, embedded test servers, and how the application classifies errors.

After this lesson, you will be able to distinguish HTTP status codes from SOAP Faults; use an embedded HTTP server to return arbitrary status/headers/bodies; test SOAP 1.1/1.2; simulate HTML/JSON/plain text/empty/malformed bodies; test the sender and `FaultMessageResolver`; verify retry/idempotency; and choose the right testing layer.

## 1. Forms of Responses a SOAP Client May Receive

| HTTP Status | Content-Type | Body | Meaning |
| --- | --- | --- | --- |
| 200 | `text/xml` | SOAP 1.1 response | Normal SOAP response. |
| 500 | `text/xml` | SOAP 1.1 Fault | May be a valid Fault. |
| 200/500 depending on binding | `application/soap+xml` | SOAP 1.2 Fault | Fault per SOAP 1.2. |
| 401 | `application/json`/`text/html` | Auth error | Gateway/Security rejected. |
| 403 | `text/plain`/empty | Access denied | Insufficient permissions. |
| 404/405/415 | `text/html`/`plain`/`json` | Route/method/media error | Wrong endpoint or binding. |
| 429 | `application/json` | Rate limit | Quota/rate policy. |
| 502/503/504 | html/empty | Gateway/upstream failure | SOAP response may not have been received. |
| 200 | `text/html` | Login page | Misconfigured redirect/auth integration. |
| 200 | missing `Content-Type` | Arbitrary XML/bytes | Sender/factory may reject. |

HTTP 200 does not guarantee the body is SOAP. HTTP 500 also does not guarantee the body is a SOAP Fault. The client must inspect status, `Content-Type`, SOAP message construction capability, and Body contents.

## 2. Three Error Layers

```mermaid
flowchart TD
 A["WebServiceTemplate"] --> B["HTTP sender + TLS"]
 B --> C["Gateway / reverse proxy / security"]
 C -->|401, 403, 404, 429, 502| H["HTTP error body"]
 C -->|Forward| D["MessageDispatcherServlet"]
 D --> E["@Endpoint / interceptor"]
 E -->|Normal SOAP| N["SOAP response"]
 E -->|SOAP Fault| F["SOAP Fault"]
 H --> X["Sender / message factory"]
 N --> X
 F --> X
 X --> A
```

- **HTTP/edge:** Gateway, proxy, servlet filter, auth, routing, rate limit.
- **SOAP:** `MessageDispatcherServlet`, endpoint, interceptor, JAXB, and Fault.
- **Client:** HTTP sender, message factory, `FaultMessageResolver`, application wrapper.

HTTP 401 is usually generated before the SOAP dispatcher, so there is no SOAP Fault. SOAP validation Faults are produced inside the SOAP pipeline. Malformed bodies can fail when the message factory parses them.

## 3. SOAP Faults Differ from HTTP Errors

A SOAP Fault is a structure inside the SOAP Body, containing code/reason/detail. SOAP 1.1 uses `Client`/`Server` and `faultstring`; SOAP 1.2 uses `Sender`/`Receiver` with `Code`/`Reason`/`Subcode`. HTTP 401/403/404/415/429 are HTTP-layer statuses; their bodies might not be XML.

Do not infer solely from status. HTTP 500 can accompany a SOAP Fault, an HTML proxy page, plain text, or an empty body. Some HTTP senders inspect the status before passing the body to the SOAP message factory; other senders pass it to the Fault resolver to read. Behavior must be verified with the application's actual sender.

## 4. MockWebServiceServer and HTTP Integration Differ

| Tool | Tests | Limitations |
| --- | --- | --- |
| `MockWebServiceServer` | SOAP requests, payloads, SOAP responses/Faults, JAXB client path. | No sockets, TLS, proxies, or full raw HTTP errors. |
| Mock `WebServiceConnection` | Stubbed I/O/status/body. | Does not prove real HTTP sender behavior. |
| Embedded HTTP server | Status, headers, bytes, and real sender over HTTP. | Does not replace production gateway/partner topology. |
| Staging/partner tests | TLS/mTLS, proxies, WSS4J, bindings, and interoperability. | Does not replace load/resilience testing. |

Use `MockWebServiceServer` for message-level tests. Use an embedded HTTP server to verify how the real HTTP sender reads status, headers, and bytes. Use staging/partner tests for certificates, gateways, and network topology.

## 5. Embedded HTTP Server for Client Tests

You can use OkHttp's `MockWebServer` as a loopback HTTP server. Combine it with the real `WebServiceMessageSender` used by the application, such as a JDK-based or Apache HttpComponents-based sender matching your BOM.

Example test dependencies:

```groovy
dependencies {
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    testImplementation("org.springframework.ws:spring-ws-test")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Select versions according to your dependency policy/BOM. This is an example dependency list, not a guarantee that this version is compatible with every project.

Creating the test server:

```java
MockWebServer server = new MockWebServer();
server.start();
String endpoint = server.url("/ws/orders").toString();

try {
    // Create template using the real HTTP sender and call endpoint.
} finally {
    server.shutdown();
}
```

Use the JUnit lifecycle or `try`/`finally` to close the server and avoid holding sockets/ports across tests.

## 6. WebServiceTemplate Using a Real Sender

```java
SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
factory.setSoapVersion(SoapVersion.SOAP_11);

WebServiceTemplate template = new WebServiceTemplate(factory);
template.setMarshaller(jaxbMarshaller);
template.setUnmarshaller(jaxbMarshaller);
template.setMessageSender(realHttpSender);
template.setDefaultUri(endpoint);
```

This is a skeleton: the marshaller must configure JAXB classes/context from the XSD; the sender is the desired production/test HTTP implementation; timeouts and TLS are explicitly configured. Do not hardcode production URLs or credentials.

For SOAP 1.2, use `SoapVersion.SOAP_12`, the matching binding, and verify `application/soap+xml`. Do not only swap the XML Envelope in a fixture while ignoring the HTTP media type.

## 7. Normal SOAP Response over HTTP

SOAP 1.1 fixture:

```xml
<soap:Envelope
 xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
 xmlns:ord="urn:example:orders:v1">
 <soap:Body>
  <ord:GetOrderResponse>
   <ord:orderId>ORD-42</ord:orderId>
   <ord:status>ACCEPTED</ord:status>
  </ord:GetOrderResponse>
 </soap:Body>
</soap:Envelope>
```

Enqueue the response:

```java
server.enqueue(new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "text/xml; charset=utf-8")
    .setBody(soapResponseXml));

GetOrderResponse response =
    (GetOrderResponse) template.marshalSendAndReceive(
        endpoint, new GetOrderRequest("ORD-42"));

assertEquals("ORD-42", response.getOrderId());

RecordedRequest request = server.takeRequest();
assertEquals("POST", request.getMethod());
assertEquals("/ws/orders", request.getPath());
```

This code assumes JAXB types and a marshaller are available. Also check the request `Content-Type`, `SOAPAction`, and payload bytes. HTTP 2xx is insufficient if the body is empty or unparseable.

## 8. HTTP 500 with a SOAP Fault

SOAP 1.1 Fault fixture:

```xml
<soap:Envelope
 xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
 xmlns:ord="urn:example:orders:faults:v1">
 <soap:Body>
  <soap:Fault>
   <faultcode>soap:Client</faultcode>
   <faultstring>Invalid order identifier</faultstring>
   <detail>
    <ord:OrderFault>
     <ord:code>ORDER_ID_INVALID</ord:code>
    </ord:OrderFault>
   </detail>
  </soap:Fault>
 </soap:Body>
</soap:Envelope>
```

```java
server.enqueue(new MockResponse()
    .setResponseCode(500)
    .addHeader("Content-Type", "text/xml; charset=utf-8")
    .setBody(clientFaultXml));

SoapFaultClientException fault = assertThrows(
    SoapFaultClientException.class,
    () -> template.marshalSendAndReceive(endpoint, request));

assertNotNull(fault.getFaultCode());
```

This is a behavior to verify, not a guarantee that every HTTP sender parses Faults inside HTTP 500. A sender might throw a transport exception before the Fault resolver. If so, check the implementation/version and determine the behavior supported by the application; do not blindly change expectations.

If the Fault is parsed, verify the Fault code/detail QName via the API or a custom resolver. Do not rely solely on the English reason text when the detail code is the stable part of the contract.

## 9. HTTP 500 Without SOAP XML

A proxy may return HTML:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/html; charset=utf-8

<html><body><h1>Upstream unavailable</h1></body></html>
```

Tests must ensure:
- HTML is not unmarshalled into a business DTO.
- The error is not mapped into `OrderNotFound` or a fake business Fault.
- Diagnostics preserve status/content type/correlation.
- Raw HTML bodies are not logged if they contain internal traces.
- Retries follow only the status/error category policy.

## 10. HTTP 401/403 from Gateway or Security Filter

Examples:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"unauthorized","message":"Bearer token required"}
```

```http
HTTP/1.1 403 Forbidden
Content-Type: text/plain

access denied
```

These are not SOAP Faults. The client wrapper must distinguish authentication from authorization, preserve status/cause if exposed by the sender, and not map them to a validation Fault.

If the filter rejects the request before `MessageDispatcherServlet`, the endpoint is not called. Server-side HTTP integration tests can verify the service invocation count is zero. Client-side tests verify application exception mapping for 401/403.

## 11. HTTP 404/405/415

| Status | Cause | How to Check |
| --- | --- | --- |
| 404 | Wrong context path, servlet mapping, proxy route, or endpoint. | WSDL `soap:address` and effective URL. |
| 405 | Wrong method. | HTTP binding typically uses `POST` for SOAP operations. |
| 415 | Incompatible SOAP media type. | SOAP 1.1 `text/xml`; SOAP 1.2 `application/soap+xml`. |

Do not retry these configuration errors. Check external prefix, context path, and gateway rewrite rules.

## 12. HTTP 429/502/503/504

- 429: read `Retry-After` and obey quota.
- 502: gateway did not receive a valid upstream response.
- 503: service unavailable/maintenance.
- 504: gateway timeout; upstream may have processed the request while the response arrived late.

Use retry budgets, exponential backoff, jitter, and deadlines. For write operations, status 502/504 does not prove the transaction did not commit. You need an idempotency key, status lookup, or reconciliation.

## 13. Redirects and Login Pages

An HTTP sender may follow redirects depending on configuration. For machine-to-machine SOAP, redirecting to an HTML login page must not be treated as success. Test 301/302, 307/308, login redirects, redirect loops, and cross-origin redirects. Do not arbitrarily forward `Authorization`/certificate identity to another host. Configure a canonical HTTPS endpoint and fail clearly when redirects violate policy.

## 14. Content-Type and Charset

SOAP 1.1 HTTP binding typically uses `text/xml`; SOAP 1.2 uses `application/soap+xml`. Test:
- `text/html` or `application/json` instead of SOAP.
- `text/xml` with an HTML/malformed body.
- SOAP content type with XML that lacks a SOAP Envelope.
- Missing `Content-Type` or charset mismatching the bytes.
- SOAP 1.1 media type sent to a SOAP 1.2 client and vice versa.

Do not fall back by trying JSON/HTML/XML parsers until one succeeds unless the contract defines it. `Content-Type` is a signal; bytes must still satisfy the SOAP grammar.

## 15. Empty Bodies, Truncated XML, and Malformed XML

```java
server.enqueue(new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "text/xml; charset=utf-8")
    .setBody(""));

server.enqueue(new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "text/xml; charset=utf-8")
    .setBody("<soap:Envelope"));

server.enqueue(new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "text/xml; charset=utf-8")
    .setBody("""
        <soap:Envelope
          xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
          <soap:Body><ord:Response></soap:Body>
        </soap:Envelope>
        """));
```

Cases: empty body, truncated Envelope, mismatched XML nesting, well-formed XML that is not SOAP, SOAP Envelope missing Body, and malformed Fault detail. Exact exceptions depend on SAAJ/Axiom/parser; assert exception category/cause based on the actual message factory without locking tests to parser message text.

## 16. FaultMessageResolver

`WebServiceTemplate` uses `FaultMessageResolver` to handle Faults after the response is parsed into a SOAP message. The default `SoapFaultMessageResolver` typically throws `SoapFaultClientException`. It can be configured explicitly:

```java
template.setFaultMessageResolver(new SoapFaultMessageResolver());
```

A custom resolver should inspect the SOAP 1.1/1.2 code, Fault detail QName/code, version v1/v2, and redaction. Do not swallow Faults and return `null`/empty results.

If the sender throws `WebServiceTransportException` before the body is converted into a SOAP message, the Fault resolver cannot inspect a body it never received. Place HTTP status handling logic in the corresponding transport/application layer.

## 17. Status/Body Handling Depends on the Sender

JDK senders, Apache HttpComponents senders, and custom senders may differ in:
- Reading bodies on 4xx/5xx statuses.
- Throwing a transport exception before parsing a SOAP Fault.
- Exposing status/headers/cause.
- Following redirects.
- Buffering bodies.
- Connect/read timeouts.

Do not assume `WebServiceTemplate` has one uniform callback for all HTTP statuses across all senders. If the application needs raw status/body, build a clear sender/connection adapter or test HTTP exchanges directly alongside it. Use the exact sender deployed in production.

## 18. Inspecting Outbound Requests and HTTP Responses

An embedded server lets you inspect method/path/request headers/body:

```java
RecordedRequest request = server.takeRequest();
assertEquals("POST", request.getMethod());
assertEquals("/ws/orders", request.getPath());
assertTrue(request.getHeader("Content-Type").contains("text/xml"));
assertNotNull(request.getBody().readUtf8());
```

This verifies the request the client sent to the mock HTTP server. To assert raw status on the application side, the wrapper must expose error metadata or test HTTP exchanges directly; do not infer the exact status from the exception class if the sender does not preserve status.

## 19. Testing the Application Wrapper

Error classification example:

```java
public OrderResult getOrder(String orderId) {
    try {
        return (OrderResult) template.marshalSendAndReceive(
            endpoint, new GetOrderRequest(orderId));
    } catch (SoapFaultClientException ex) {
        throw faultTranslator.translate(ex);
    } catch (WebServiceTransportException ex) {
        throw transportTranslator.translate(ex);
    } catch (WebServiceMessageException ex) {
        throw new InvalidUpstreamMessageException(ex);
    }
}
```

This is illustrative. Check the exception hierarchy for your version to ensure proper catch ordering; add I/O and `UnknownContentTypeException` handling per actual behavior. Do not catch every `RuntimeException` as an upstream failure because that hides programming defects.

## 20. Retry and Idempotency

| Error | Handling Strategy |
| --- | --- |
| 400/401/403/404/405/415 | Do not auto-retry; fix request/credentials/route/binding. |
| SOAP Client/Sender Fault | Do not retry as-is. |
| SOAP business Fault | Based on code; usually no retry. |
| 429 | Obey `Retry-After`/quota/budget. |
| 502/503/504 | May retry read-only operations with backoff. |
| Connect timeout before send | Bounded retry. |
| Read timeout after write | Outcome unknown; idempotency/reconciliation. |
| Malformed response | Do not blindly retry; investigate upstream/parser. |
| TLS validation fail | Do not retry; fix trust/certificate. |

For `SubmitOrder`, the server may commit before the response is lost. Use an idempotency key/business request ID, status lookup, or reconciliation before retrying to avoid duplicate transactions.

## 21. Security and Safe Logging

An HTTP error body may contain internal hosts, stack traces, customer data, or proxy details. Headers may contain `Authorization`, cookies, and identity metadata. Log at minimum status, `Content-Type`, endpoint alias, correlation ID, and exception category. Redact tokens, cookies, certificates, WS-Security headers, and PII. Do not dump raw SOAP requests/responses in production. If diagnostic snippets are needed, cap byte length, allowlist content types, and apply redaction.

Test with a fake sentinel secret in the body/header and verify public exceptions/logs do not leak the sentinel. Never use production secrets in fixtures.

## 22. SOAP 1.1/1.2 Compatibility

| Criterion | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| HTTP media type | `text/xml` | `application/soap+xml` |
| Action | `SOAPAction` per binding | `action` parameter/binding |
| Fault format | `faultcode`/`faultstring`/`detail` | `Code`/`Reason`/`Subcode`/`Detail` |

Test message factory, WSDL binding, media type, and Fault structure separately. Do not merely swap the namespace in XML fixtures while leaving the transport setup unchanged.

## 23. HTTP/SOAP Integration Test Matrix

| ID | Response | Expected Outcome |
| --- | --- | --- |
| H01 | 200 + normal SOAP response | Successful unmarshal. |
| H02 | 500 + SOAP Client Fault | Fault resolver/domain translation. |
| H03 | 500 + SOAP Server Fault | Category/retry policy. |
| H04 | SOAP 1.2 Sender Fault | Proper `Code`/`Reason`/`Subcode`. |
| H05 | SOAP 1.2 Receiver Fault | Proper server category. |
| H06 | 200 + HTML | Not treated as SOAP success. |
| H07 | 500 + HTML | Non-SOAP upstream error. |
| H08 | 500 + JSON | No JAXB unmarshal. |
| H09 | 401 + JSON | Authentication failure. |
| H10 | 403 + text | Authorization failure. |
| H11 | 404 + HTML | Route/context error. |
| H12 | 405 | Method mismatch. |
| H13 | 415 | Binding/media type mismatch. |
| H14 | 429 + `Retry-After` | Quota-aware retry. |
| H15 | 503 + empty body | Upstream unavailable. |
| H16 | 504 after POST | Outcome uncertain/idempotency. |
| H17 | Redirect to login | Reject HTML login page. |
| H18 | 200 + empty body | Message unavailable. |
| H19 | Truncated XML | Parser error. |
| H20 | Malformed SOAP | SOAP parse failure. |
| H21 | SOAP Content-Type + HTML bytes | Parser rejects. |
| H22 | Missing `Content-Type` | Defined sender/factory behavior. |
| H23 | Wrong charset | Decode/parser error. |
| H24 | Oversized body | Size limit enforced. |
| H25 | Connection reset | I/O failure and cleanup. |
| H26 | Read timeout after write | No blind retry. |
| H27 | Malformed Fault detail | No false business mapping. |
| H28 | Sensitive data in body | Redaction applied. |

## 24. Practice Questions and Answers

1. **Is HTTP 500 always a SOAP Fault?** No; it could be HTML, JSON, plain text, or empty.
2. **Is HTTP 200 always SOAP?** No; it could be a login page or JSON.
3. **401 from a Security filter?** HTTP authentication error, typically before the SOAP dispatcher.
4. **Does a SOAP Client Fault mean HTTP 400?** No; Fault is SOAP content, status is HTTP semantics.
5. **Does `MockWebServiceServer` prove TLS?** No; you need a real sender and HTTP/TLS integration.
6. **500 Fault not parsed?** Check whether the sender rejects the status before reading the body.
7. **500 HTML?** Non-SOAP upstream error; do not map to a business Fault.
8. **415 on SOAP 1.2?** Check `application/soap+xml`, WSDL binding, and message factory.
9. **504 after `SubmitOrder`?** Outcome is unknown; use idempotency/status lookup.
10. **429?** Obey `Retry-After` and quota.
11. **302 to login?** Do not treat the final HTTP 200 HTML as SOAP success.
12. **Specific exception for malformed XML?** Depends on the message factory/parser; assert category/cause.
13. **Missing `Content-Type`?** Verify sender/factory behavior via integration tests.
14. **Fault detail contains PII?** Redact from logs/public exceptions.
15. **Log entire raw bodies?** Not in production.
16. **Need to assert raw status?** Use an embedded server and inspect observable response/error metadata.
17. **Difference between HTTP 401 and SOAP Fault?** Different boundaries: HTTP authentication vs. SOAP Body Fault.
18. **Is a single 200 test enough?** No; you need negative, Fault, transport, and non-XML cases.

## 25. Troubleshooting

| Symptom | Cause | Investigation |
| --- | --- | --- |
| HTTP 500 always becomes a transport exception | Sender checks status before Fault. | Sender implementation and body handling. |
| Local parses Fault, staging does not | Different gateway/sender or Fault body modified. | Status, headers, `Content-Type` in staging. |
| HTTP 200 but unmarshal fails | HTML/JSON/malformed/wrong namespace. | Body and media type. |
| 401 despite valid token | Token not forwarded, issuer/audience, or gateway policy. | Auth path, scopes, and header redaction. |
| 403 after SOAP POST | Authority/CSRF/route policy. | Did request reach SOAP servlet? |
| 404 | Context path/servlet mapping/proxy rewrite. | WSDL address and effective URL. |
| 415 | SOAP version/media type mismatch. | WSDL binding/message factory. |
| Fault resolver does not run | Sender rejects status/content type before parsing. | `FaultResolver` call path. |
| HTML login returns 200 | Auto-follow redirects. | Redirect policy/final URL. |
| Retry creates duplicate order | Timeout after commit. | Idempotency/reconciliation. |
| Error logs leak internal info | Raw body/header logging. | Redaction/bounded diagnostics. |

## 26. Pre-Production Checklist

- [ ] Use the exact production HTTP sender.
- [ ] Test SOAP 1.1/1.2 factory, binding, and media type.
- [ ] Test HTTP 2xx normal SOAP.
- [ ] Test HTTP 500 SOAP Fault and Fault resolver.
- [ ] Test HTTP 500 HTML/JSON/text/empty bodies.
- [ ] Test 401/403 auth paths.
- [ ] Test 404/405/415 route/method/media mismatches.
- [ ] Test 429/502/503/504 and `Retry-After`.
- [ ] Test redirects/login page/cross-origin policy.
- [ ] Test missing/wrong `Content-Type` and charset.
- [ ] Test empty/truncated/malformed/oversized bodies.
- [ ] Test timeouts/resets and cleanup.
- [ ] Test idempotency when response is lost after a write commit.
- [ ] Test Fault code/detail per contract.
- [ ] Error translator does not swallow Fault/transport exceptions.
- [ ] HTML/JSON is never mapped into business DTOs.
- [ ] Log correlation/status/type, not secrets/raw bodies.
- [ ] Include both HTTP integration and partner/staging tests.
- [ ] Do not treat `MockWebServiceServer` as proof of TLS/gateway behavior.
- [ ] Configure retry budget, deadline, circuit breaker, and alerting.

## 27. Official References

1. [Spring Web Services 4.1.4 Reference — Client-side testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#client-side-testing) — `MockWebServiceServer` and client tests.
2. [WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceTemplate.html) — sender, message factory, response/fault handling.
3. [WebServiceMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/WebServiceMessageSender.html) — sender contract.
4. [WebServiceConnection API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/WebServiceConnection.html) — lifecycle/status.
5. [SoapFaultMessageResolver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/client/SoapFaultMessageResolver.html) — Fault handling.
6. [SoapFaultClientException API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/client/SoapFaultClientException.html) — Fault accessors.
7. [OkHttp MockWebServer](https://square.github.io/okhttp/5.x/mockwebserver/) — embedded HTTP server for tests; use docs matching dependency version.
8. [W3C SOAP 1.1](https://www.w3.org/TR/SOAP/) — Envelope/Fault.
9. [W3C SOAP 1.2](https://www.w3.org/TR/soap12-part1/) — Code/Reason/Subcode.
10. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) — HTTP status and semantics.
11. [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — safe error handling.
12. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — redaction and safe logging.
13. [Apache WSS4J Documentation](https://ws.apache.org/wss4j/) — message security verification, distinct from HTTP status handling.

**Example Scope:** Targets Spring-WS 4.1.4, Java 17+, and JUnit 5; `MockWebServer` is only one example of an embedded HTTP server. Snippets require dependencies, JAXB classes, senders, and timeout settings matching your actual BOM. STEP 4 did not run Maven/Gradle/JUnit and did not verify runtime sender behavior. Check your deployed implementation before concluding how status/error bodies are wrapped.

## Summary

**HTTP status, SOAP Faults, and non-XML responses are distinct result types.** A SOAP Fault only exists when the client receives and parses a SOAP message containing a Fault. HTTP 401/403 are usually blocked by a gateway/security layer before the SOAP dispatcher; HTTP 500 may contain a Fault or HTML/JSON/plain text; empty, malformed, or wrong-`Content-Type` bodies can fail in the sender/message factory. Exact handling depends on the actual HTTP sender, SOAP version, and `FaultMessageResolver`.

Use `MockWebServiceServer` for message contracts, but use an embedded HTTP server with the real sender to verify status, headers, and bytes. Test both success and failure paths, classify exceptions at the right layer, bound retries, protect idempotency for write operations, and redact sensitive data. That ensures the SOAP client responds properly to errors from the SOAP application, gateway, proxy, and network in enterprise integration.
