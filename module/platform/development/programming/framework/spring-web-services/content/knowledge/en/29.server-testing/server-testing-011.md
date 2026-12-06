# Limitations of Mocks Without Going Through a Real HTTP Server and Filters

A test using `MockWebServiceClient` to send a SOAP request to the Spring-WS dispatcher can verify endpoint mappings, JAXB conversion, and SOAP Faults. However, that request typically **bypasses the HTTP network, servlet container, and full Spring Security `FilterChain` that a real client traverses**. Thus, a passing test does not prove that the endpoint URL is mapped properly, HTTP authentication executed, CSRF policies are sound, mTLS/TLS works, proxy headers are handled safely, or response statuses and media types are right on the wire.

Mocks are not inferior tools; they isolate a specific layer for fast verification. Problems arise when results at the mock layer are interpreted more broadly than the scope the test actually exercised.

This lesson belongs to the **Server Testing** chapter of the **SPRING_WEB_SERVICES** module. The module teaches contract-first SOAP with Spring Web Services, XSD/WSDL design, JAXB mapping, building endpoints and SOAP clients, SOAP Fault handling, interceptors, XML security, WS-Security, certificates, and interoperability testing. This lesson clarifies the boundary between **mock message dispatchers** and **real HTTP/server integration**, covering servlet mappings, filter chains, authentication, transport, TLS, proxies, and writing tests that exercise the real server.

Examples use Java 17+, JUnit 5, Spring Boot 3, Spring Security 6, and Spring-WS Test. Specific test client APIs may vary by version; adjust illustrative code to your project's dependencies.

## 1. Which layers does a SOAP request traverse?

```mermaid
flowchart TD
    C["SOAP Client"] --> N["Network / TLS / reverse proxy"]
    N --> S["Servlet container / connector"]
    S --> F["Servlet Filter Chain"]
    F --> D["Servlet mapping"]
    D --> W["MessageDispatcherServlet"]
    W --> I["Spring-WS interceptors"]
    I --> M["Endpoint mapping / JAXB"]
    M --> E["@Endpoint"]
    E --> A["Application service"]
    A --> R["Repository / downstream"]
    E --> O["SOAP response / Fault"]
    O --> S
```

Not every application separates every piece (a gateway may terminate TLS, or transport may be JMS), yet this diagram helps establish test boundaries.

| Layer | Example responsibilities | Verified automatically by `MockWebServiceClient`? |
| --- | --- | --- |
| Network/TLS | TCP, TLS handshakes, hostnames, mTLS | No |
| Reverse proxy/gateway | Public paths, forwarded headers, header stripping | No |
| Servlet container | Context paths, servlet registration, connectors | No |
| Servlet filters | Spring Security, CORS, tracing, request limits | Usually no |
| Servlet mapping | URL routing to `MessageDispatcherServlet` | No if calling dispatcher directly |
| Spring-WS dispatcher | Message dispatching, endpoint adapters | Yes |
| Spring-WS interceptors | Interceptors registered in test context | Yes within context scope |
| JAXB/`MessageFactory` | Parsing/marshalling SOAP messages | Yes if test uses matching config |
| Business service | Business rules | Only if test calls the real service |

**Test results are valid only within the scope of layers that actually executed.**

## 2. MockWebServiceClient, MockWebServiceServer, and HTTP integration tests

### 2.1. MockWebServiceClient

Spring-WS Test provides `MockWebServiceClient` to send messages into Spring-WS `MessageDispatcher` inside a Spring `ApplicationContext`. It is suited for checking:

- Endpoint mappings by payload QName/`SOAPAction`.
- Unmarshalling SOAP Bodies into JAXB requests.
- Endpoints invoking application services with converted inputs.
- Spring-WS interceptors registered in the test context.
- Schema validation and SOAP Fault mapping in the tested pipeline.
- SOAP responses containing contract-compliant payloads and Headers.

It does not prove that a real HTTP server or servlet `FilterChain` received the request.

### 2.2. MockWebServiceServer

`MockWebServiceServer` is primarily for the **SOAP client** side, verifying requests sent by `WebServiceTemplate` and returning mocked responses. It is useful for client adapters, not as a server HTTP integration test, and does not test server-side Spring Security.

### 2.3. HTTP integration tests

An HTTP integration test boots the application with a real server inside the test process (usually on a random port) and uses an HTTP client to send SOAP Envelopes to the published URL. It can verify:

- Servlet mappings and context paths.
- Servlet filter chains and Spring Security.
- HTTP authentication and authorization.
- HTTP status codes, response headers, `Content-Type`, and SOAP Envelopes on the wire.
- `MessageDispatcherServlet` and endpoints inside the booted application.
- TLS/mTLS when the test setup enables HTTPS with test certificates.

It still does not automatically verify production proxies, firewalls, or production certificate chains unless those components are present in the test environment.

### 2.4. Choosing the right tool

| Question | Tool |
| --- | --- |
| Does the endpoint receive the right QName? | `MockWebServiceClient` |
| Is JAXB mapping accurate? | JAXB unit test + endpoint test |
| Are Headers/interceptors handled properly? | `MockWebServiceClient` in context with interceptors |
| Does POST to `/ws/orders` reach the servlet? | HTTP integration test |
| Is a missing Bearer token rejected? | HTTP integration test |
| Does `JwtDecoder` verify signature/issuer? | HTTP test with signed JWT fixture and decoder |
| Are HTTP 401/403/status/headers accurate? | HTTP integration test |
| Do TLS hostname/mTLS handshakes work? | HTTPS integration test with test PKI |
| Does the proxy strip spoofed headers? | Gateway/proxy integration test |
| Does WSS4J verify XML Signatures? | WS-Security test with key/cert fixtures; add HTTP test to check full pipeline |

## 3. Why can MockWebServiceClient give "false greens"?

Suppose an application maps `MessageDispatcherServlet` at `/ws/*`, Spring Security requires a Bearer JWT, the `GetOrder` endpoint uses `@PayloadRoot`, and a WSS4J interceptor verifies signatures. `MockWebServiceClient` can send payloads straight to the dispatcher. When the endpoint returns the expected response, the test verifies part of the Spring-WS pipeline. Yet it may never have:

1. Posted HTTP to `/ws/orders`.
2. Traversed servlet registration and URL mapping.
3. Executed `DelegatingFilterProxy` and Spring Security filters.
4. Checked the `Authorization` header or `JwtDecoder`.
5. Checked `Content-Type`, `SOAPAction`, HTTP status, or transport errors.
6. Run a TLS handshake or checked client certificates.
7. Traversed a production-like reverse proxy or gateway.

Thus, mock tests can pass while the deployed application returns 404 from servlet mapping, 401 from security configuration, 415 from media type mismatches, or fails TLS handshakes before any SOAP message exists.

## 4. HTTP integration tests with a random port

With Spring Boot, you can start the application on a random port:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class SoapHttpIntegrationTest {
    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate http;

    @Test
    void reachesPublishedSoapUrl() {
        String envelope = """
                <?xml version="1.0" encoding="UTF-8"?>
                <s:Envelope
                    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
                    xmlns:o="https://example.org/orders/v1">
                    <s:Body>
                        <o:GetOrderRequest>
                            <o:orderId>ORD-1001</o:orderId>
                        </o:GetOrderRequest>
                    </s:Body>
                </s:Envelope>
                """;
        HttpHeaders headers = new HttpHeaders();
        headers.set("Content-Type", "text/xml; charset=UTF-8");
        headers.set("SOAPAction", "\"urn:example:orders:GetOrder\"");

        ResponseEntity<String> response = http.exchange(
                "http://localhost:" + port + "/ws/orders",
                HttpMethod.POST,
                new HttpEntity<>(envelope, headers),
                String.class);

        assertEquals(200, response.getStatusCode().value());
        assertNotNull(response.getBody());
        assertTrue(response.getBody().contains("GetOrderResponse"));
    }
}
```

This illustrates the structure. The application must map `MessageDispatcherServlet` to `/ws/*` with the endpoint address `/ws/orders`. SOAP 1.1 typically uses `text/xml` and `SOAPAction` per binding; SOAP 1.2 typically uses `application/soap+xml` with an `action` parameter. Never use identical headers for both versions without checking the contract.

`TestRestTemplate` error handling varies across versions and configurations. For 4xx/5xx responses, inspect response status and body explicitly rather than assuming every error throws an exception. You can also use `RestClient`, `WebClient`, or Java `HttpClient` to inspect wire details.

## 5. Checking servlet mappings, Content-Type, and WSDL paths

| Request | Expected outcome |
| --- | --- |
| POST to right path + SOAP 1.1 media type | Enters `MessageDispatcherServlet` |
| POST to right path + SOAP 1.2 media type | Enters SOAP 1.2 endpoint if binding supports it |
| POST to wrong path | 404 or another handler |
| POST to right path with unsupported media type | 415 / protocol error per stack |
| GET WSDL at public path | Returns WSDL if published and permitted by policy |
| POST to WSDL URL | Not treated as a SOAP endpoint by default |
| Malformed Envelope | Parse/protocol error at the appropriate layer |

Inspect HTTP status, `Content-Type`/charset, SOAP version, Faults, `SOAPAction`/Action, public URLs, and context paths. A 404 on WSDL can stem from servlet mapping/publication paths; a 415 can stem from `Content-Type` before endpoint dispatch—not necessarily a JAXB or business validation bug.

## 6. Testing the real Spring Security FilterChain

Spring Security servlet integration wires security filters through `DelegatingFilterProxy`. When an HTTP request enters the servlet container, `FilterChainProxy` selects a `SecurityFilterChain`, runs authentication/authorization, and populates `SecurityContext`.

`MockWebServiceClient` calls the dispatcher at a test abstraction layer and therefore does not prove this HTTP mechanism. To verify the filter chain, send HTTP requests to the booted application.

### 6.1. Request without credentials

If the endpoint requires a Bearer token, an HTTP test omitting `Authorization` expects `401`:

```java
@Test
void rejectsRequestWithoutBearerToken() {
    ResponseEntity<String> response = http.exchange(
            soapUrl(),
            HttpMethod.POST,
            new HttpEntity<>(validSoapEnvelope(), soapHeaders()),
            String.class);

    assertEquals(401, response.getStatusCode().value());
}
```

`soapUrl()`, `validSoapEnvelope()`, and `soapHeaders()` are test helpers. Valid XML missing a token must be rejected before the endpoint if policy requires HTTP authentication.

In the test context, you can inject a spy/mock application service to verify requests never leak down to the business layer:

```java
import static org.mockito.Mockito.verifyNoInteractions;
import org.springframework.boot.test.mock.mockito.SpyBean;

@SpyBean
OrderQueryService orderQueryService;

@Test
void unauthenticatedHttpRequestNeverInvokesBusinessService() {
    ResponseEntity<String> response = http.exchange(
            soapUrl(),
            HttpMethod.POST,
            new HttpEntity<>(validSoapEnvelope(), soapHeaders()),
            String.class);

    assertEquals(401, response.getStatusCode().value());
    verifyNoInteractions(orderQueryService);
}
```

This is a fragment; `@SpyBean` is deprecated in some newer Spring Boot lines and may be replaced by `@MockitoSpyBean` depending on version. If the test context has startup or background calls, reset the spy or narrow assertions to specific methods. What needs proving is that **unauthenticated requests never invoke business operations**, not that no bean in the context was ever touched.

### 6.2. Valid tokens, invalid tokens, and missing permissions

Resource server tests should use a test signing key and a real `JwtDecoder` enforcing issuer, audience, and lifetime policies. Test:

- Valid signature, issuer, audience, and lifetime.
- Missing token, bad signature, expired token, or not-yet-valid token.
- Untrusted issuer.
- Audience not targeting the SOAP API.
- Valid token lacking required scope.
- Valid scope yet partner/tenant unauthorized for the resource.

Never use production JWTs or production private signing keys in tests. Spring Security Test can supply mock JWTs to test authorization, yet mock JWTs do not prove signature, issuer, or JWK decoding.

| Fixture | Proves | Does not prove |
| --- | --- | --- |
| Mock JWT / principal | Authorization logic with mocked claims | JWT signature, issuer/JWK retrieval |
| JWT signed with test key + real decoder | Decoder, signature, and validators in test config | Production IdP / key rotation unless integrated |
| Staging IdP token | Staging interoperability | Untested production configurations |

### 6.3. Access denied

A valid principal lacking required authorities may be rejected at the filter layer or by method security depending on design. If policy lives in the service and exceptions map to SOAP Faults, tests must verify whether the actual contract specifies HTTP 403 or a SOAP Fault inside the HTTP response. Do not force every app into one style; verify consistent, documented behavior.

## 7. CSRF, CORS, and session policy are HTTP concerns

SOAP endpoints are not automatically exempt from servlet security:

| Credential | CSRF concern |
| --- | --- |
| Bearer token in `Authorization` attached explicitly by client, not auto-sent by browsers | Threat model differs from cookies; configure according to credential transport |
| Cookie/session auto-sent by browsers | Subject to CSRF risk on cross-site browser requests |
| mTLS client certificate | Does not automatically rule out all browser CSRF scenarios |
| WS-Security token | Evaluate how tokens are issued and whether browsers auto-send credentials |

Never disable CSRF globally simply because URLs end in `/soap`. If endpoints rely on cookies/sessions or browser auto-sent credentials, keep appropriate CSRF protection.

CORS controls only browser cross-origin policies; it is not authentication or authorization. If browser SOAP clients are a use case, test `OPTIONS`/preflight requests and response headers; a passing `curl` or Java HTTP client test does not prove CORS works.

## 8. TLS/mTLS: mock messages have no handshake

`MockWebServiceClient` opens no TCP/TLS connections, so it cannot verify server certificate chains/validity, hostnames/SANs, TLS protocol/cipher policies, mTLS client certificates, real truststores, or reverse proxy TLS termination.

To test mTLS, configure an HTTPS server/container requiring client certificates alongside a test client holding a test keystore and a truststore containing the test CA/certificate. Test untrusted certificates, expired certificates, wrong `clientAuth` EKU if required by policy, and valid clients.

If TLS terminates at a production gateway, local HTTPS tests do not prove gateway configuration. Run gateway integration/staging tests or equivalent boundary tests in your test environment.

## 9. Reverse proxies and forwarded headers

Applications behind proxies often use `Forwarded`/`X-Forwarded-*` headers to reconstruct public scheme, host, and client address. Mock dispatchers do not test:

- Whether the proxy strips spoofed headers sent by clients.
- Whether the proxy injects forwarded headers only from trusted sources.
- Whether the backend can be reached directly, bypassing the proxy.
- Whether hosts/schemes used in generated WSDL/public URLs are accurate.
- Whether TLS identity assertions from the gateway are protected and verified.

If using `X-Verified-Client`/`X-Forwarded-User` as identity, the gateway must strip incoming headers of the same name from the Internet, generate assertions itself, secure the channel to the backend, and the backend must accept them only from trusted proxies. Never treat a header name alone as proof of authentication.

## 10. Extracting HTTP helpers and verifying side effects

HTTP tests can share request-building helpers:

```java
private String soapUrl() {
    return "http://localhost:" + port + "/ws/orders";
}

private HttpHeaders soapHeaders() {
    HttpHeaders headers = new HttpHeaders();
    headers.set("Content-Type", "text/xml; charset=UTF-8");
    headers.set("SOAPAction", "\"urn:example:orders:GetOrder\"");
    return headers;
}

private String validSoapEnvelope() {
    return """
            <?xml version="1.0" encoding="UTF-8"?>
            <s:Envelope
                xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:o="https://example.org/orders/v1">
                <s:Body>
                    <o:GetOrderRequest>
                        <o:orderId>ORD-1001</o:orderId>
                    </o:GetOrderRequest>
                </s:Body>
            </s:Envelope>
            """;
}
```

When sending authenticated requests, attach tokens per your resource-server test setup. Tests should check not only `401` but also that services/repositories are never invoked and zero side effects occur when credentials are missing or invalid.

For endpoints using WS-Security instead of HTTP Bearer tokens, send signed SOAP Envelopes through the real HTTP server to prove `MessageDispatcher` and security interceptors are wired properly into the live application pipeline.

## 11. Distinguishing HTTP errors, SOAP Faults, and transport failures

| Layer | Example | Observable outcome |
| --- | --- | --- |
| DNS/TCP | Unresolved host, connection refused | Transport exception |
| TLS | Certificate/hostname/mTLS failure | `SSLHandshakeException` |
| Proxy/gateway | 404/413/429/502 | HTTP response, possibly not SOAP |
| Spring Security filter | Missing/bad token | HTTP 401/403, possibly without a SOAP Envelope |
| Servlet mapping | Wrong URL | HTTP 404 |
| `MessageFactory`/parser | Malformed Envelope | Protocol fault or HTTP error depending on stack |
| Spring-WS interceptor | Signature/schema/role failure | SOAP Fault per configuration |
| Endpoint/application | Domain rule rejection | SOAP Fault or business response per contract |

Clients should never assume every response body is SOAP XML. Check status code and `Content-Type` before parsing; non-SOAP HTTP error bodies must be handled at the transport layer.

## 12. SOAP 1.1 and SOAP 1.2

| Aspect | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical HTTP media type | `text/xml` | `application/soap+xml` |
| Action | `SOAPAction` header per binding | `action` parameter/`Content-Type` per binding |
| Fault structure | `faultcode`/`faultstring`/`detail` | `Code`/`Subcode`/`Reason`/`Detail` |

A dispatcher test can use the corresponding message factory version; HTTP tests must also send the matching media type and headers. Never send a SOAP 1.1 Envelope with a SOAP 1.2 media type and blame JAXB mapping if protocol parsing failed first.

## 13. MessageDispatcherServlet and test contexts

HTTP integration tests must load the real configurations used by the application:

- `@EnableWs` and WS configuration.
- `MessageDispatcherServlet` registration and mapping.
- Endpoint beans and endpoint mappings.
- `Jaxb2Marshaller` or matching marshaller/unmarshaller.
- XSD schema validation and interceptors.
- WSS4J/security interceptors in the test profile.
- Exception resolvers and SOAP Fault mappings.
- Spring Security `FilterChain`.

Avoid stripped-down test configurations that accidentally drop interceptors or filters and then get labeled as production integration tests. Whenever a test profile substitutes an IdP or database, document explicitly which dependencies are mocked or faked.

Two context styles complement each other: **focused context tests** loading only endpoint configs and service mocks for fast mapping checks; and **application HTTP integration tests** booting the real servlet, filters, endpoints, and adapters while substituting external dependencies in a controlled way. Not every test needs full HTTP; only boundaries that depend on HTTP do.

## 14. Databases, downstream services, and Testcontainers

HTTP integration tests can wire a test database or Testcontainers to verify transactions, repository queries, tenant data scoping, migrations, database-error-to-Fault mappings, and downstream timeouts/retries.

Never call production partner SOAP services in regular test suites. Use fakes, container stubs, or a dedicated staging contract suite. When TLS trust or mTLS is the boundary under test, fake downstream services cannot replace real test certificates.

## 15. Scope-based testing matrix

| Scenario | `MockWebServiceClient` | HTTP integration | TLS/proxy E2E |
| --- | --- | --- | --- |
| QName/endpoint mapping | Yes | Possible | Possible |
| JAXB mapping | Yes | Yes | Possible |
| Headers/interceptors | Yes | Yes | Possible |
| XSD validation/Faults | Yes | Yes | Possible |
| Servlet URL mapping | No | Yes | Yes |
| Spring Security `FilterChain` | Not automatically | Yes | Yes |
| HTTP 401/403 | No | Yes | Yes |
| `Content-Type`/`SOAPAction` | Limited to message context | Yes | Yes |
| TLS hostname verification | No | If HTTPS test server enabled | Yes |
| mTLS client cert | No | If HTTPS server configured | Yes |
| Gateway stripping spoofed headers | No | Only if gateway included | Yes |
| WSS4J signature | Possible with interceptor | Yes if configured | Yes |
| DNS/firewall/egress | No | Only when testing real network | Yes |
| Partner interoperability | Fixtures/messages | Possible | Best in staging/partner suite |

## 16. Common misinterpretations of mock results

| Claim | Why wrong | Test to add |
| --- | --- | --- |
| `MockWebServiceClient` passed so `/ws` URL is right | Never checked servlet mapping | Random-port HTTP POST |
| Endpoint test passed so JWT is verified | May have skipped `FilterChain` | HTTP test with signed token |
| Mock JWT passed so issuer is trusted | Never verified signature or JWK | Signed JWT + real decoder |
| SOAP Fault test passed so HTTP status is right | Fault and status can diverge | Check wire status and content type |
| TLS test via mock is enough | No handshake occurred | HTTPS/mTLS integration test |
| `X-Forwarded-User` works in mock so proxy is safe | No proxy executed | Gateway integration test |
| `MockWebServiceServer` proves server authorization | It is a client-side mock | Server endpoint / HTTP test |
| Test context booted so production wiring matches | May have omitted filters, interceptors, or profiles | Application integration near real config |

## 17. Designing an effective test suite

1. Write many business unit tests for pure logic and edge cases.
2. Write endpoint tests for mappings, JAXB, Headers, interceptors, and Faults.
3. Write targeted HTTP integration tests for servlet URLs, filter chains, statuses, content types, and security boundaries.
4. Write TLS/mTLS/proxy tests for deployment boundaries local code cannot prove.
5. Write contract/interoperability tests for partner-specific SOAP/WSDL/WS-* variations.

Keep fixtures small and deterministic; mock only external boundaries; share no mutable state; use dedicated test certificates; avoid production network dependencies. If HTTP integration tests feel slow, optimize test count and context reuse rather than deleting the entire verification layer.

## 18. Self-check exercises

**Question 1.** `MockWebServiceClient` sends a payload through the dispatcher successfully. Does that prove the `/ws/orders` servlet mapping is right?

**Answer:** No. You must boot an HTTP server and POST to the actual URL.

**Question 2.** Why does `MockWebServiceClient` normally skip the Spring Security `FilterChain`?

**Answer:** It dispatches messages at the dispatcher/test-abstraction level, bypassing the servlet container and `DelegatingFilterProxy` used by real HTTP requests.

**Question 3.** Does a passing test using mock `Jwt` returning 200 prove JWT signatures are verified?

**Answer:** No. `MockJwt` fakes the principal; you need a test-key-signed token passing through the real decoder.

**Question 4.** Which layer does `MockWebServiceServer` test?

**Answer:** Primarily outbound SOAP client/`WebServiceTemplate` request-response interactions, not the server-side filter chain.

**Question 5.** An endpoint returns the right SOAP Fault in mock tests, yet an HTTP client receives 401. Is this a contradiction?

**Answer:** No. The HTTP security filter may reject the request before it ever reaches the SOAP dispatcher.

**Question 6.** How do you prove SOAP 1.1 `Content-Type` is handled properly?

**Answer:** Send a real HTTP request with the binding's media type/`SOAPAction` and assert status, body, and headers.

**Question 7.** Does passing local HTTPS prove production gateway mTLS is configured properly?

**Answer:** No. The gateway is a separate boundary; run gateway/staging tests.

**Question 8.** Does a passing Java HTTP client test prove CORS is configured properly?

**Answer:** No. CORS is enforced by browsers; test `OPTIONS`/preflight requests, response headers, and optionally browser tests.

**Question 9.** An HTTP test returns 200, yet the service should never be called when the token is missing. What else should be asserted?

**Answer:** Assert that the service/repository was never invoked and no side effects occurred.

**Question 10.** Should every business edge case be converted into an HTTP integration test?

**Answer:** No. Pick the smallest layer that proves the behavior; reserve HTTP tests for servlet, filter, and transport-dependent behavior.

**Question 11.** A SOAP 1.2 Envelope sent with `text/xml` fails. Can you conclude JAXB mapping is broken?

**Answer:** No. Protocol/media-type parsing may fail before JAXB runs.

**Question 12.** Why must the test context load the real interceptors and filters?

**Answer:** Omitting them lets tests pass without proving those protections exist in the production pipeline.

## Key takeaways

- **`MockWebServiceClient` tests the Spring-WS dispatcher**, not the HTTP server, servlet mappings, or servlet filter chain.
- **`MockWebServiceServer` tests the SOAP client side**, and does not prove server-side authentication or authorization.
- To test the **Spring Security `FilterChain`**, send HTTP requests to a live booted application and check status codes, principals, side effects, and responses.
- Mock JWTs test authorization against fake principals; test-key-signed JWTs passed through a real decoder verify signatures, issuers, and audiences under test config.
- **TLS/mTLS, proxies, forwarded headers, DNS, and egress** require integration tests at those exact boundaries; mock dispatchers perform no network handshakes.
- Test SOAP 1.1/1.2 with matching Envelope namespaces, media types, and action bindings; distinguish protocol errors from JAXB/business errors.
- Test contexts must wire the real servlet, filters, endpoints, interceptors, and Fault resolvers, documenting any faked dependencies clearly.
- Choose the smallest test layer capable of proving each behavior, and add HTTP/TLS tests for guarantees that depend on real transport.
