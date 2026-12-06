# SOAP Version, Content-Type, Charset, and HTML-from-Proxy Errors

> **Chapter:** Observability and Diagnostics  
> **Module:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, and building endpoints alongside SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in stable enterprise integrations.

## 1. Why Does a SOAP Client Receive Content-Type or HTML Errors?

A SOAP client normally expects an HTTP response containing a SOAP Envelope. In practice, however, the response may be HTTP 415, 404, 502, or 503; a `Content-Type` for the wrong SOAP version; an incompatible charset; or a body containing an HTML page from a reverse proxy, WAF, load balancer, SSO gateway, or servlet container error page.

These failures commonly surface as:
- The SOAP message factory cannot recognize the response.
- The client reports it cannot parse the message or cannot find the SOAP Envelope.
- The XML parser encounters `<` where the root is `html` instead of `Envelope`.
- A SOAP 1.1 client receives a SOAP 1.2 response or vice versa.
- HTTP 415 because the request `Content-Type` does not match the endpoint binding.
- The XML parser reports malformed character/encoding or invalid characters at the start of the file.
- The WSDL works in a browser, yet SOAP POST requests redirect to a login page.
- A proxy returns HTML 502/504 even though the upstream SOAP server never received the request.

Crucially, do not treat all these failures as "SOAP Faults". HTTP errors, transport responses, XML parsing failures, SOAP protocol faults, and business faults belong to different layers. Preserve sufficient raw evidence to identify the failing layer before changing configuration.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish SOAP 1.1 and SOAP 1.2 on the wire.
2. Cross-reference HTTP `Content-Type`, `SOAPAction`, and `action` parameters against WSDL bindings.
3. Diagnose charset, XML declaration, BOM, and encoding mismatches.
4. Recognize gzip/decompression issues and truncated body errors.
5. Distinguish SOAP XML from HTML returned by proxies/gateways/WAF/SSO.
6. Safely collect HTTP status, headers, and bodies to reproduce errors.
7. Inspect Spring-WS `WebServiceTemplate`, `MessageSender`, and SOAP `MessageFactory`.
8. Design retries, timeouts, and error mappings based on root cause.
9. Create a test matrix and observability so failures are caught early.

**Principle:** Before parsing the body as SOAP, determine the HTTP status, `Content-Type`, charset, and actual content type. An HTML response does not become a SOAP Fault merely because the original request was SOAP.

## 2. Layer Errors Before Investigating

A SOAP request/response crosses many layers. Identifying the first layer that introduces a discrepancy shortens investigation time.

| Layer | Symptoms | Diagnostic Question |
|---|---|---|
| DNS/TCP/TLS | Connection refused, reset, handshake failure | Did we connect to the right host/certificate? |
| HTTP routing | 301/302/404/401/403/407/502/503/504 | Did the request reach the right proxy/upstream/path? |
| HTTP representation | 400/415, wrong `Content-Type` | Do media type and SOAP version match? |
| Compression/charset | Gzip error, invalid byte sequence, mojibake | Was the body decompressed/decoded properly? |
| XML parsing | Malformed XML, unexpected character | Are the bytes well-formed XML? |
| SOAP protocol | VersionMismatch, MustUnderstand, SOAP Fault | Are the Envelope namespace/headers valid? |
| XSD/JAXB | Unmarshal/schema validation failure | Do payload QName/types/sequence match the contract? |
| Business | Modeled fault or domain rejection | Does a contract-valid request violate a business rule? |

An HTTP 500 does not by itself prove the upstream SOAP endpoint was invoked. Proxies can also return 500/502 with HTML. Likewise, an HTTP 200 does not prove the body is SOAP: an SSO portal or misconfigured proxy can return login HTML with status 200.

### 2.1. Triage Diagram

~~~mermaid
flowchart TD
  A["SOAP client receives response"] --> B["Inspect status and headers"]
  B --> C{"Content-Type indicates SOAP/XML?"}
  C -->|No| D["Classify HTTP/proxy/auth response"]
  C -->|Yes| E["Inspect raw bytes and charset"]
  E --> F{"XML well-formed?"}
  F -->|No| G["Encoding/truncation/compression diagnosis"]
  F -->|Yes| H{"SOAP Envelope namespace matches client?"}
  H -->|No| I["SOAP version/binding mismatch"]
  H -->|Yes| J{"SOAP Fault present?"}
  J -->|Yes| K["Map protocol/security/business fault"]
  J -->|No| L["Validate payload and JAXB mapping"]
~~~

## 3. SOAP 1.1 and SOAP 1.2 Have Different Wire Formats

You cannot turn SOAP 1.1 into SOAP 1.2 merely by changing HTTP headers. The two versions differ in Envelope namespace, HTTP media type, action convention, and Fault model.

| Component | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | http://schemas.xmlsoap.org/soap/envelope/ | http://www.w3.org/2003/05/soap-envelope |
| Common HTTP Content-Type | text/xml | application/soap+xml |
| Action | `SOAPAction` HTTP header | `action` parameter of `application/soap+xml` per binding |
| Fault code | `faultcode` | `Code` and `Subcode` |
| Fault reason | `faultstring` | `Reason`/`Text` |
| Detail | `detail` | `Detail` |

SOAP 1.1 typically uses `text/xml` and `SOAPAction`; SOAP 1.2 uses `application/soap+xml`, where `action` can be passed as a media type parameter. Exact rules depend on the binding and protocol version in use.

### 3.1. Identifying the Envelope Namespace

SOAP 1.1:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Header/>
  <soap:Body>
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

SOAP 1.2:

~~~xml
<soap:Envelope
    xmlns:soap="http://www.w3.org/2003/05/soap-envelope">
  <soap:Header/>
  <soap:Body>
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

The `soap` prefix can vary; the namespace URI determines the version. Never string-compare prefixes to determine the SOAP version.

### 3.2. VersionMismatch

If the server/client does not support the received Envelope namespace, SOAP may return `VersionMismatch` or the framework may reject the message at the message factory layer. Do not manually rewrite the namespace and resend without checking the WSDL binding, partner configuration, and endpoint message factory.

## 4. Content-Type Must Match the SOAP Binding

`Content-Type` describes the kind of message HTTP is carrying. Common scenarios include:

| Request/Response | Indicator |
|---|---|
| Valid SOAP 1.1 | `text/xml; charset=UTF-8` (valid variants exist) |
| Valid SOAP 1.2 | `application/soap+xml; charset=UTF-8` |
| Server returns plain XML | `application/xml` or `text/xml` without a SOAP Envelope in body |
| Server returns HTML | `text/html` |
| Proxy returns JSON error | `application/json` |
| Request sent with wrong SOAP version | HTTP 415 or SOAP protocol error |
| MIME/MTOM | `multipart/related` with parameters describing root SOAP part and type |

Do not inspect only the media type prefix. With MTOM, `Content-Type` can be `multipart/related`; the client must understand MIME parameters, root part, and SOAP subtype. Never force every response `Content-Type` to `text/xml`.

### 4.1. HTTP 415 Unsupported Media Type

Possible causes:
- A SOAP 1.1 client sends `application/soap+xml` to an endpoint accepting only SOAP 1.1.
- A SOAP 1.2 client sends `text/xml` to an endpoint accepting only SOAP 1.2.
- A gateway route enforces a different `Content-Type` allowlist.
- Multipart/MTOM is not enabled or the proxy does not support it.
- Charset/media type parameters are misparsed by a gateway.
- A client sends JSON/plain XML payloads to a SOAP path.

Procedure:
1. Capture the actual HTTP request.
2. Inspect method, path, and `Content-Type`.
3. Cross-check SOAP version against the Envelope namespace.
4. Inspect the WSDL binding and endpoint address.
5. Check proxy/ingress `Content-Type` allowlist configuration.
6. Reproduce with a minimal request along the same route.
7. Compare the direct-upstream response with the response through the gateway.

### 4.2. SOAPAction Does Not Replace Content-Type

`SOAPAction` is often important for SOAP 1.1 operation routing. This header does not convert a message to SOAP 1.2 and does not specify charset. Verify the action against the WSDL binding, and never treat `SOAPAction` as authentication evidence.

## 5. Charset, XML Declaration, and Encoding Mismatches

XML bytes must be decoded using their actual encoding. Sources of encoding info include the HTTP `charset` parameter and the XML declaration. If they conflict, parsers can fail or misinterpret characters.

UTF-8 XML example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:customerName>Nguyễn An</ord:customerName>
</ord:GetOrderRequest>
~~~

The HTTP response may declare:

~~~http
Content-Type: text/xml; charset=UTF-8
~~~

### 5.1. Common Mistakes

- UTF-8 bytes while the HTTP header declares `ISO-8859-1`.
- XML declaration says `UTF-16` while the body is UTF-8 encoded.
- Client converts bytes into a `String` using the system default charset and then re-encodes.
- A proxy decodes/re-encodes the body and corrupts byte sequences.
- Server sends a BOM or byte order conflicting with the declaration.
- Body is truncated mid-multibyte character.
- A logging filter reads `InputStream` and re-wraps it with the wrong encoding.

### 5.2. Handling Rules

- Standardize on UTF-8 for the contract if all parties agree to support it.
- Serialize XML directly from the marshaller/message factory to bytes; avoid unnecessary intermediate `String` conversions.
- When reading the body is required, use the charset specified by protocol/headers and verify consistency with the XML declaration.
- Never rely on `Charset.defaultCharset()` for wire protocols.
- Never blindly strip a BOM or leading bytes without knowing the source and encoding.
- Inspect raw bytes in hex view inside a safe environment.
- Maintain test fixtures for Vietnamese characters, valid XML emojis, combining characters, and truncated payloads.

### 5.3. Double-Encoding Example

A client receives UTF-8 bytes, mis-decodes them into a `String` using a single-byte charset, and then marshals again as UTF-8. The result displays mojibake, turning accented characters into garbled symbols. Fix this by preserving raw bytes/encoding end-to-end or decoding once using the exact declared charset.

## 6. BOM and Leading Bytes of XML

Some XML documents carry a Byte Order Mark (BOM). A BOM can be valid depending on encoding, yet handling must align with the parser/provider and message factory. Never unconditionally strip the first three bytes because:
- The body might not be UTF-8.
- A BOM can convey byte order for UTF-16/UTF-32.
- Truncated data can produce a byte pattern mimicking a BOM by coincidence.
- Multipart MIME has boundaries/headers before the XML root part.

If parse errors occur only behind a gateway, compare raw bytes before and after the gateway in a test environment. Check `Content-Type` charset, XML declaration, BOM, and byte length. Never write sensitive raw bodies to logs.

## 7. Compression and Truncated Bodies

HTTP compression may use `Content-Encoding: gzip` or `deflate`. Errors occur when:
- The server sends compressed bytes without `Content-Encoding`.
- A proxy decompresses the body yet leaves the `Content-Encoding` header intact.
- The response is cut off mid-gzip stream.
- The client disabled compression, yet a gateway compressed it.
- The decompressed body is too large or exceeds a limit at one hop.

Check separately:
- `Content-Encoding`.
- `Content-Length` if present.
- `Transfer-Encoding`/chunking.
- Actual bytes received after decompression.
- Timeouts/resets during read.
- Gateway max body size and buffering limits.

Do not infer body completeness from `Content-Length` alone when transfer encoding/compression changes. If the body is truncated, the XML parser may report unexpected EOF while the root cause is transport/proxy rather than XSD.

## 8. When the Body Is HTML from a Proxy, WAF, or SSO

This is a critical symptom: the client calls a SOAP endpoint yet receives a document whose root is `html`, a login page title, or an error page. Common sources:

- Reverse proxy cannot reach upstream and returns 502/503.
- Gateway routes the wrong path and returns an HTML 404.
- WAF blocks the request due to rules/size/content patterns.
- SSO gateway redirects unauthenticated requests to a login page.
- Proxy returns a session expired or maintenance page.
- Load balancer routes to a web frontend instead of the SOAP backend.
- Upstream times out and the proxy generates an HTML 504.
- Authentication challenges are handled by a portal rather than the SOAP endpoint.

### 8.1. Why Can Status 200 Still Be HTML?

A gateway/login portal may redirect and ultimately serve a login page with HTTP 200. The SOAP client sees status 200 and feeds the HTML into the SOAP message factory, triggering a parse error. Therefore check status **and** `Content-Type`/body root, not status code alone.

### 8.2. Clues in the Body

Common indicators:
- `<!DOCTYPE html>`
- `<html>`, `<head>`, `<title>`
- Login/SSO page.
- Proxy branding or request/reference ID.
- WAF block/captcha page.
- Web server stack page.

Do not paste the entire HTML response into tickets/logs if it contains cookies, CSRF tokens, internal hostnames, or request details. Record status, `Content-Type`, `Server`/`Via`/request IDs, and a redacted snippet or body hash.

### 8.3. Do Not Parse HTML as a SOAP Fault

A SOAP Fault must reside inside a SOAP Envelope and have a `Fault` element matching the SOAP version. An HTML proxy error is not a SOAP Fault, even with status 500. Client adapters should separate transport/non-SOAP responses from parsed SOAP faults.

## 9. Workflow for Collecting HTTP Evidence

When a failure occurs, gather a minimal evidence set with timestamps and correlation IDs:

1. Target URL with credentials/query secrets redacted.
2. HTTP method/path.
3. Status code and redirect chain.
4. Request/response `Content-Type` and charset.
5. `Content-Encoding` and transfer headers.
6. Expected SOAP version and actual Envelope namespace.
7. `SOAPAction`/`action` parameter.
8. Response body classification: SOAP XML, non-SOAP XML, HTML, JSON, binary, or empty.
9. Proxy/gateway request ID, `Server`/`Via` headers if present.
10. Timestamp, operation, client version, and partner environment.
11. Request/response byte counts and duration.
12. Correlation ID linking client, gateway, and server logs.

### 9.1. Using curl to Inspect the Gateway

You can send a fixture request along the same route:

~~~bash
curl --include --verbose   --request POST   --header 'Content-Type: text/xml; charset=UTF-8'   --header 'SOAPAction: "urn:example:orders:v1/GetOrder"'   --data-binary @get-order-soap11.xml   https://soap.example.test/ws
~~~

For SOAP 1.2, replace `Content-Type`/`action` per the published binding. Protect output since verbose mode can print headers/cookies. Never put passwords/tokens directly in command history or share unredacted captures.

To check the WSDL:

~~~bash
curl --include --verbose   https://soap.example.test/ws/orders.wsdl
~~~

A successful WSDL GET does not prove SOAP POST routes reach the same upstream. Test both WSDL GET and operation POST.

### 9.2. Comparing Direct-Upstream and Gateway

In an authorized test environment:
- Call the upstream service directly via a valid internal URL.
- Call through the public gateway.
- Compare status, `Content-Type`, charset, body hash, and request ID.
- If direct upstream returns SOAP while the gateway returns HTML, isolate proxy/auth/WAF/routing.
- If both fail similarly, inspect server binding/message factory/endpoint.

Never bypass production security or access internal networks outside authorized permissions. Comparisons must use approved test endpoints/accounts.

## 10. Checking Spring-WS Client Configuration

`WebServiceTemplate` uses a `MessageSender` to execute HTTP exchanges and a message factory to create SOAP messages. Check:
- SOAP version/message factory used by the client.
- Default URI/endpoint URL.
- HTTP message sender implementation/version.
- Connect/read/connection-request timeouts.
- HTTP authentication/proxy configuration.
- `SOAPAction` callbacks and custom headers.
- Compression/decompression support.
- MTOM/MIME support if used by the contract.
- Client interceptors/error handling.
- Whether the client follows redirects automatically.

In particular, redirects can divert a SOAP POST to a login page or alter method/body depending on redirect status/client behavior. Never automatically follow redirects to another host without reviewing security implications.

### 10.1. Consistent SOAP 1.1/1.2 Configuration

In Spring-WS, the message factory must match the target SOAP version; client and endpoint bindings must align with the WSDL. Exact configuration depends on implementation (SAAJ or another message factory) and Spring-WS version. Verify actual Envelope namespace and HTTP `Content-Type` on the wire, not just bean properties.

### 10.2. Error Mapping in the Adapter

The adapter can classify:
- HTTP/transport errors.
- Non-SOAP body or `Content-Type` mismatch.
- Parsed SOAP Faults.
- XML/JAXB response mapping failures.
- Business errors.

Never catch all exceptions and return null or an empty response. Preserve the cause, correlation ID, and partner request ID for diagnostics.

## 11. Checking Spring-WS Server and Servlet Mapping

When a client receives HTML, the SOAP server may never have been reached. Check:
- `MessageDispatcherServlet` mapping.
- Context path and endpoint path.
- WSDL `soap:address`.
- Reverse proxy path rewriting.
- Upstream service/port mapping.
- Authentication filters and SSO exclusions for machine-to-machine routes.
- WAF body size/rule matching.
- Ingress request/response buffering and timeouts.

If the proxy exposes `/api/orders` while the servlet listens on `/ws`, ingress rewrites must align. `GET` WSDL may route properly to a static page while `POST` routes to a frontend due to differing method/path rules.

### 11.1. Correlating Logs Across Hops

Use a correlation/request ID propagated across proxies, HTTP headers, and application logs. Server logs should record the request ID when the message is dispatched. If the gateway has its own request ID, log the mapping between the gateway ID and the application trace ID.

Never log `Authorization`, cookies, WS-Security `UsernameToken`, `BinarySecurityToken`, `SignatureValue`, or raw sensitive SOAP Bodies.

## 12. Checking MTOM/MIME Content-Type

When a SOAP contract uses MTOM, requests/responses may use `multipart/related`. Common fields to inspect:
- `boundary`.
- `type`.
- `start`.
- `start-info`.
- `Content-ID` of the root part.
- `Content-Type` of the SOAP root part.
- `Content-ID` referenced by `xop:Include`.
- `Content-Transfer-Encoding`/attachment metadata if used by the implementation.

Proxies may:
- Remove/normalize MIME headers.
- Buffer multipart bodies and rewrite boundaries.
- Truncate bodies due to max request size.
- Lack support for `Content-Type: multipart/related`.
- Alter `Content-Length` or chunked transfer.

Never manually edit boundaries or parse MIME by naive string splitting. Use a MIME parser and test across the same HTTP route. Verify attachment bytes via length/checksum on both sides.

## 13. Safe Code Classification for HTML Responses

You do not need to log the full body. Classify by status, `Content-Type`, and a very short redacted prefix before entering error handling. Conceptual illustration:

~~~java
public enum ResponseKind {
    SOAP_XML,
    OTHER_XML,
    HTML,
    JSON,
    EMPTY,
    UNKNOWN
}
~~~

A production classifier must handle:
- Missing/invalid `Content-Type`.
- Parameters/charset.
- `multipart/related`.
- Empty body.
- BOM/whitespace before root.
- Gzip already decompressed by the sender.
- Byte limits for diagnostic prefixes.
- Redaction of HTML/body snippets.
- Never parsing untrusted XML without disabling DTDs/external entities.

Never use a simple regex across the entire body as a parser. `Content-Type` is a hint; body bytes and SOAP envelope QName must be verified within safe bounds.

## 14. SOAP Fault vs. HTTP Error vs. Proxy Error

| Type | Representation | Client Handling |
|---|---|---|
| Transport failure | No valid response/connection exception | Timeout/retry policy |
| HTTP HTML error | HTTP status + `text/html` | Gateway/proxy/auth/routing diagnosis |
| HTTP SOAP Fault error | Status + SOAP Envelope/Fault | Parse Fault and map codes |
| SOAP Fault in response | SOAP Envelope containing Fault | Protocol/security/business fault mapping |
| XML parse failure | Malformed/charset/truncated XML | Encoding/transport/parser diagnosis |
| XSD/JAXB failure | Valid Envelope yet payload fails to map | Contract/schema/version diagnosis |

SOAP bindings have their own status/Fault rules; never assume every SOAP Fault returns the same HTTP status. Check SOAP version, server framework, and WSDL binding.

## 15. Retries, Redirects, and Authentication

### 15.1. Do Not Blindly Retry HTML Proxy Responses

An HTML 502/503 may be a transient gateway issue, whereas an HTML login page/403/404 is usually a configuration/auth/routing error. Classify using status, `Content-Type`, gateway request ID, and retry policy. Never repeatedly retry login redirects or WAF blocks.

### 15.2. Redirects

A SOAP POST redirect can cause:
- 301/302/303: clients may change POST to GET depending on implementation/policy.
- 307/308: typically preserve method/body, yet verify client behavior.
- Redirect to an SSO host: final response may be HTML.

For machine-to-machine SOAP, use dedicated service endpoint URLs and appropriate authentication, not browser login sessions/cookies. Never blindly follow cross-host redirects.

### 15.3. HTTP Authentication and WS-Security

HTTP Basic/Bearer/mTLS is transport/HTTP-layer authentication; WS-Security is message-level policy. Never conflate them during debugging:
- 401/407 may be HTTP auth/proxy auth.
- 403 may be authorization/WAF.
- A security SOAP Fault may come from WS-Security validation in the service.
- An HTML login page is typically portal/SSO/proxy behavior.

Ensure credentials are sent only to the intended host; never forward tokens to redirected hosts outside the trust boundary.

## 16. Test Matrix for Version, Header, Charset, and Proxy Errors

| Test Case | Request/Response Setup | Expectation |
|---|---|---|
| SOAP 1.1 happy path | `text/xml` + SOAP 1.1 Envelope | Client parses response |
| SOAP 1.2 happy path | `application/soap+xml` + SOAP 1.2 Envelope | Client parses response |
| Version mismatch | `Content-Type` and Envelope differ in version | Clear rejection |
| HTTP 415 | Proxy/server rejects media type | Classified as HTTP error |
| Wrong SOAPAction | Action differs from binding | Routing/dispatch error diagnosed |
| UTF-8 Vietnamese | UTF-8 bytes/declaration/header | Text preserved accurately |
| Charset mismatch | Header conflicts with bytes/declaration | Parse failure classified |
| BOM | Fixtures with/without valid BOM | Consistent parser behavior |
| Truncated body | Cut XML/MIME before EOF | Transport/XML failure |
| Gzip response | Valid/invalid `Content-Encoding: gzip` | Proper decompression or clear error |
| HTML 200 | Login page with status 200 | Non-SOAP response |
| HTML 502/504 | Proxy error page | Gateway error, not SOAP Fault |
| Redirect | 302 to login portal | Redirect/auth classification |
| MTOM multipart | Valid boundary/root part/Content-ID | Attachment parses cleanly |
| Wrong MIME boundary | Malformed multipart | MIME parse failure |
| Empty response | Empty body | Non-SOAP/empty response |
| XML SOAP Fault | Envelope + Fault | Proper fault mapping |

## 17. Case Study: SOAP Client Receives HTML Despite Working Endpoint

### 17.1. Symptoms

A Spring-WS client calls the `GetOrder` operation. The WSDL loads in a browser, yet the client fails to parse the SOAP response. HTTP capture shows status 200, `Content-Type: text/html`, and the body is an SSO login page.

### 17.2. Hypotheses

- The endpoint URL points to a browser-facing gateway.
- The gateway requires a session cookie instead of a service credential.
- A 302 redirect to SSO was automatically followed by the HTTP client.
- The SOAP POST route is missing from the machine-to-machine allowlist.
- The client sent authentication to the initial host and got redirected to another host.
- Ingress routes `GET` WSDL and `POST` operation differently.

### 17.3. Investigation Procedure

1. Record the final URL after redirects and the request method.
2. Capture status, `Content-Type`, `Location`, `Server`/`Via`, and gateway request ID.
3. Confirm the actual body is HTML instead of parsing it as SOAP.
4. Call the official contract service URL from an authorized test environment.
5. Compare direct-upstream and gateway routes.
6. Confirm service authentication (mTLS/HTTP auth/WS-Security) matches policy.
7. Update ingress routes/SSO exclusions/service identities with the infrastructure owner.
8. Add an integration test verifying the response is a SOAP Envelope.
9. Track both gateway ID and application trace ID in logs.

### 17.4. Closure Criteria

- Client calls the proper machine-to-machine SOAP URL.
- Redirects do not send SOAP POSTs into an HTML login flow.
- HTTP `Content-Type` and Envelope SOAP version match the binding.
- Authentication is enforced at the proper trust boundary.
- Responses/Faults parse properly.
- Logs include correlation IDs and no secrets.
- Regression tests traverse the actual configured route.

## 18. Self-Practice Exercises

**Exercise 1 — SOAP 1.2:** A client sends a SOAP 1.1 Envelope with `Content-Type: application/soap+xml`. What is the problem?

**Answer:** HTTP media type and Envelope version mismatch. Synchronize the client message factory, binding, and server endpoint.

**Exercise 2 — HTTP 415:** What should you check first?

**Answer:** Capture method/path/`Content-Type`/SOAP version, and cross-check the WSDL binding and gateway allowlist.

**Exercise 3 — HTML 200:** The client gets status 200 yet the SOAP parser fails. Why?

**Answer:** It may have followed a redirect to an SSO/login page. Check `Content-Type`, final URL, redirect chain, and body classification.

**Exercise 4 — Charset:** Bytes are UTF-8 while the header says `ISO-8859-1`. What symptom can occur?

**Answer:** Mojibake or parse/decode inconsistencies. Standardize encoding and avoid multiple decode/encode passes.

**Exercise 5 — BOM:** Should bytes `EF BB BF` always be stripped?

**Answer:** No. Handle strictly according to encoding and parser policy; multipart or UTF-16 cannot be handled under a UTF-8 assumption.

**Exercise 6 — SOAP Fault:** Is an HTML 502 a Receiver Fault?

**Answer:** No. It is an HTTP/proxy response, not a SOAP Envelope/Fault.

**Exercise 7 — GET WSDL:** Does a passing WSDL GET prove the SOAP POST route works?

**Answer:** No. GET and POST can traverse different ingress rules/upstreams.

**Exercise 8 — SOAPAction:** Can a wrong `SOAPAction` be fixed by changing `Content-Type`?

**Answer:** No. `Content-Type` only describes media type/SOAP version; action must match the binding.

**Exercise 9 — MTOM:** A multipart response fails with 415; what should be checked?

**Answer:** Partner/proxy support for `multipart/related`, MIME parameters, boundary, root part, and MTOM configuration.

**Exercise 10 — Retry:** Should an HTTP 200 HTML login page be retried?

**Answer:** No. Treat it as an authentication/routing/configuration failure unless proven transient.

## 19. Observability and Diagnostics Checklist

### HTTP and Transport
- [ ] Capture status, method, path, and redirect chain.
- [ ] Record `Content-Type`, charset, `Content-Encoding`, and transfer headers.
- [ ] Check TLS hostname/certificate and proxy authentication when relevant.
- [ ] Save request IDs from gateway/proxy/load balancer.
- [ ] Compare direct upstream vs. gateway in authorized environments.

### SOAP Protocol
- [ ] Verify actual Envelope namespace.
- [ ] Align SOAP 1.1/1.2 with the WSDL binding.
- [ ] Check `SOAPAction`/`action` parameter.
- [ ] Check SOAP Header/body QNames and Fault structure.
- [ ] Check MIME multipart/MTOM if used.

### XML Encoding
- [ ] Lock down UTF-8/encoding contract.
- [ ] Compare HTTP charset with XML declaration and byte stream.
- [ ] Check BOM and double-encoding.
- [ ] Check body truncation and compression.
- [ ] Maintain fixtures for Vietnamese and multibyte characters.

### Proxy/Gateway
- [ ] Verify whether body is HTML/JSON instead of SOAP.
- [ ] Check SSO redirects, login pages, and final host.
- [ ] Check WAF blocks, body size, timeouts, and path rewrites.
- [ ] Separate GET WSDL errors from POST operation errors.
- [ ] Never infinitely retry HTML auth/config failures.

### Spring-WS and Client Behavior
- [ ] `MessageFactory` matches SOAP version.
- [ ] `WebServiceTemplate` uses the right `MessageSender`/URI.
- [ ] Redirect policy is controlled.
- [ ] Timeout/error mappings distinguish HTTP, SOAP Fault, and XML errors.
- [ ] Never catch every `Exception` and return null/fake success.

### Observability and Security
- [ ] Correlation IDs propagate across client/gateway/server.
- [ ] Logs store only metadata and redacted/size-capped prefixes.
- [ ] Never log `Authorization`, `Cookie`, `UsernameToken`, signatures, or sensitive raw payloads.
- [ ] Parsers disable DTDs/external entities per policy.
- [ ] Metric labels have low cardinality.
- [ ] Test matrix covers SOAP version/charset/proxy/MTOM.

**Remember:** SOAP version, `Content-Type`, charset, and HTML-from-proxy errors must be classified using wire evidence. Determine HTTP status, redirect chain, media type, encoding, and body content type first; only then inspect SOAP Envelope/Fault, WSDL binding, JAXB, or business logic. When the body is HTML, investigate gateway, authentication, routing, and WAF instead of trying to parse it as SOAP. Use correlation IDs, redacted captures, and regression tests over the actual route so failures are reproducible without leaking credentials or SOAP data.
