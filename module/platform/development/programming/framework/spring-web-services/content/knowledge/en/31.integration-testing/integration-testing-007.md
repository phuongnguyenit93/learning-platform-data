# Verifying Rejection of Security-Invalid Messages Before Business Logic Runs

## 1. Objective: Proving Rejected Requests Never Reach Business Logic

In the **SPRING_WEB_SERVICES** module, SOAP services are designed **contract-first** with XSD/WSDL, JAXB, and Spring-WS endpoints. An enterprise integration service typically has multiple protection layers: HTTPS and HTTP authentication at the Servlet layer, WS-Security in the SOAP Header, and partner, operation, and resource authorization at the application layer.

A test that merely asserts an invalid request receives HTTP 401, HTTP 403, or a SOAP Fault does not yet prove security works properly. You must prove simultaneously:

1. The request is rejected at the right security layer.
2. The endpoint/business service is not invoked when the request fails requirements.
3. Zero side effects occur, such as database writes, event emission, external system calls, or transaction creation.
4. Valid requests still pass through the full check chain and execute business logic normally.
5. Retries, replays, invalid signatures, and identity mismatches also produce zero side effects.

The core criterion is **verifying both the rejection outcome and that the business service did not execute**. Checking an exception or status code alone is insufficient.

### Learning Objectives

After this lesson in the **Integration Testing** chapter, you will be able to:

- Distinguish HTTP authentication, WS-Security message validation, and service-layer authorization.
- Determine whether a request was rejected before the endpoint, before the service method, or after business logic started.
- Use spies/mocks, invocation counters, and database assertions to prove business code did not execute.
- Test `UsernameToken`, `Timestamp`, `Signature`, replay, and identity mismatch per security policy.
- Test the HTTP filter chain together with SOAP interceptors on a running HTTP server.
- Distinguish HTTP 401/403 from SOAP Faults and business Faults.
- Verify custom `EndpointInterceptor` implementations stop endpoint invocation properly.
- Design paired negative and positive tests, avoiding tests that pass only because the request never reached the server.

## 2. Three Security Boundaries to Test Separately

A SOAP request typically traverses multiple layers. Each layer can reject the request, though the rejection point and response differ.

~~~mermaid
flowchart TD
    A["SOAP client"] --> B["HTTPS / Servlet container"]
    B --> C["Spring Security FilterChain"]
    C -->|HTTP auth fail| D["HTTP 401 / 403"]
    C -->|Pass| E["MessageDispatcherServlet"]
    E --> F["SOAP parsing / endpoint mapping"]
    F --> G["EndpointInterceptor / WSS4J"]
    G -->|WS-Security fail| H["SOAP Security Fault"]
    G -->|Pass| I["Endpoint adapter"]
    I --> J["Spring-managed application service"]
    J --> K["Method authorization"]
    K -->|Denied| L["AccessDeniedException / mapped Fault"]
    K -->|Allowed| M["Business transaction and side effects"]
~~~

### 2.1. HTTP Authentication and Authorization

The Spring Security Servlet filter chain runs before `MessageDispatcherServlet`. If the HTTP Basic/Bearer/mTLS policy fails, the request can receive HTTP 401/403 before the SOAP message is dispatched.

At this layer, tests must verify the HTTP status and matching challenge/headers; the SOAP dispatcher or interceptors were not invoked; the business service was not invoked; and no transaction or side effects occurred.

This is **HTTP security rejection**, which does not necessarily include a SOAP Envelope or SOAP Fault. Do not write tests expecting a SOAP Fault when the request was already blocked by a Servlet filter.

### 2.2. WS-Security Validation at the SOAP Interceptor

Once HTTP authentication succeeds, the SOAP request is parsed and routed through the endpoint mapping/interceptor chain. `EndpointInterceptor.handleRequest(...)` runs **after endpoint mapping identifies the endpoint, but before the endpoint adapter invokes the endpoint**. An interceptor returns `true` to continue or `false` to halt the chain.

`Wss4jSecurityInterceptor` can validate `UsernameToken`, `Timestamp`, `Signature`, and configured security actions. When WS-Security validation fails, the server typically creates a SOAP Fault or returns an error per the interceptor/message stack policy.

At this layer, tests must prove the request passed HTTP authentication; the SOAP interceptor actually ran; security validation rejected the request; the endpoint adapter/business service was not invoked; and zero business side effects occurred.

### 2.3. Service-Layer Authorization

A valid token does not mean the caller has permission to view or update a resource. Authorization typically checks the verified principal, partner/tenant, operation, record ownership, and data permissions.

With Spring Security method security, `EnableMethodSecurity` activates annotations such as `PreAuthorize`. The method-security interceptor checks permissions before the method body executes. If denied, `AccessDeniedException` is thrown; when outside an HTTP filter request context, the application may need to explicitly map that exception into a safe SOAP Fault.

Tests at this layer must prove the caller was authenticated yet lacked permission, the business method was blocked before its body ran, and zero side effects occurred.

### 2.4. Rejection Layer Comparison Matrix

| Layer | Request Reached | Typical Outcome | Observable Signal |
| --- | --- | --- | --- |
| HTTP filter | Servlet container | HTTP 401/403 | Filter/dispatcher/interceptor counters |
| SOAP interceptor | `MessageDispatcher` and endpoint mapping | SOAP Security Fault or processing error per policy | Interceptor count, endpoint count |
| Method authorization | Endpoint invoked, before protected business method body | SOAP Fault/error mapping per config | Service method body count |
| Business validation | Business code ran | Business Fault | Business invocation and domain outcome |

The endpoint adapter may have been selected before the interceptor rejects. What matters is that **the endpoint method and application service do not execute**. If you need to prove rejection occurred before the endpoint adapter, instrument at that exact point.

## 3. Test Design Rule: Assert Both Denial and Zero Side Effects

A good negative test has two groups of assertions.

**Rejection assertions:** verify HTTP status, SOAP Fault category/code, or exception received by the client per contract.

**Non-execution assertions:** verify zero service interactions, invocation counter equals 0, database unchanged, no events published, and no outbound collaborator calls.

Mockito example:

~~~java
verify(orderApplicationService, never())
    .cancelOrder(any(CancelOrderCommand.class));
~~~

Use `verifyNoInteractions(service)` when the test scenario expects the request never to touch any method on that collaborator:

~~~java
verifyNoInteractions(orderApplicationService);
~~~

Do not use `verifyNoInteractions` on a bean whose legitimate methods are called during setup/health checks. Spy/mock the exact business boundary being protected.

### 3.1. Counting Invocations with a Counter

In a Spring context integration test, a spy bean can be verified with `verify`. If you need to prove order and invocation count, use an `AtomicInteger` in a test fixture or a recording collaborator:

~~~java
final class InvocationRecorder {
    private final AtomicInteger calls = new AtomicInteger();

    void record() {
        calls.incrementAndGet();
    }

    int count() {
        return calls.get();
    }
}
~~~

Negative tests must assert count equals `0`. Positive tests must assert the exact count, such as `1`. Counters are supplementary evidence; they do not replace database assertions or outbox/event checks.

### 3.2. Checking Database and Events

For operations with side effects, verify no records were inserted/updated; order/invoice status is unchanged; no outbox events exist; no messages were sent to the broker; no outbound HTTP/payment calls occurred; and no success business audit entries were created.

You can use a test database transaction and query state before/after. Ensure assertions observe real commits/rollbacks: a test that always rolls back at the end can hide an accidental commit unless state is read within the transaction or queried through the right connection.

## 4. Building an Example: Cancelling an Order via SOAP

Suppose the system exposes the operation:

~~~xml
<ord:CancelOrderRequest
    xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-1001</ord:orderId>
    <ord:reason>CUSTOMER_REQUEST</ord:reason>
</ord:CancelOrderRequest>
~~~

Callers must satisfy these conditions:

1. Valid HTTP Basic or Bearer token per deployment policy;
2. Valid WS-Security `UsernameToken`/`Signature` per partner policy;
3. HTTP identity and SOAP identity map consistently if combined identity is required;
4. Partner has permission to cancel orders belonging to its tenant;
5. Order is in a cancellable state.

| Scenario | HTTP | WS-Security | Resource Permission | Expected Outcome |
| --- | --- | --- | --- | --- |
| Missing HTTP credentials | Fail | Not reached | Not reached | HTTP 401; no SOAP dispatch. |
| Wrong HTTP credentials | Fail | Not reached | Not reached | HTTP 401; no business execution. |
| Valid HTTP, missing `UsernameToken` | Pass | Missing | Not reached | SOAP security rejection; no endpoint/service. |
| Valid HTTP, wrong digest | Pass | Invalid | Not reached | SOAP security rejection; no business execution. |
| Valid HTTP, expired `Timestamp` | Pass | Expired | Not reached | SOAP security rejection; no business execution. |
| Valid HTTP, invalid `Signature` | Pass | Invalid signature | Not reached | SOAP security rejection; no business execution. |
| HTTP A, SOAP B | Pass | Valid token | Identity mismatch | Security/identity rejection; no business execution. |
| HTTP A, SOAP A | Pass | Valid token | B's order | Authorization denial; no side effects. |
| HTTP A, SOAP A | Pass | Valid token | A's order | Success if order state allows. |

Tests must be separated by layer. Wrong HTTP credentials cannot prove WSS4J rejected the request because the interceptor never ran. SOAP security rejection is only meaningful once the request is allowed past the HTTP filter.

## 5. Configuring EndpointInterceptor and WS-Security

### 5.1. EndpointInterceptor Runs Before the Endpoint Adapter

Spring-WS invokes `EndpointInterceptor.handleRequest(...)` after endpoint mapping and before the adapter invokes the endpoint. An interceptor can inspect Headers/correlation metadata/identity; validate WS-Security; reject requests by returning `false` or creating a Fault; attach verified identity to `MessageContext`; and avoid repeating preprocessing in every endpoint.

~~~java
public final class PartnerIdentityInterceptor
        implements EndpointInterceptor {

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        if (!identityMatches(context.getRequest())) {
            createSafeSecurityFault(context);
            return false;
        }
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint,
            Exception exception) {
    }
}
~~~

This is an illustrative skeleton: `identityMatches` and `createSafeSecurityFault` must be implemented according to the project's SOAP version, security policy, and APIs. When `handleRequest` returns `false`, the chain stops and the endpoint is not invoked. If it returns `true`, processing continues.

For exceptions thrown inside an interceptor, the response/Fault depends on the exception resolver and SOAP message stack. Tests should verify the actual behavior of the configuration rather than assuming every exception maps to the same fault code.

### 5.2. Registering the Interceptor

In Spring-WS, interceptors can be registered via endpoint mappings or `WsConfigurer`:

~~~java
@Configuration
@EnableWs
class SoapWebServiceConfiguration implements WsConfigurer {
    private final EndpointInterceptor securityInterceptor;

    SoapWebServiceConfiguration(
            EndpointInterceptor securityInterceptor) {
        this.securityInterceptor = securityInterceptor;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(securityInterceptor);
    }
}
~~~

Real applications may use `Wss4jSecurityInterceptor` or custom interceptors. Verify that the interceptor belongs to the right mapping/endpoint group; an interceptor declared as a bean but not registered with a mapping will not protect the endpoint.

### 5.3. WSS4J Security Interceptor

Spring-WS provides `Wss4jSecurityInterceptor`. Inbound validation configuration can require actions such as `UsernameToken`, `Timestamp`, and `Signature` per policy. A callback handler checks credentials/tokens; trust material and keystores/truststores verify signatures.

Illustrative configuration example:

~~~java
@Bean
Wss4jSecurityInterceptor wss4jSecurityInterceptor(
        CallbackHandler partnerCallbackHandler) {
    Wss4jSecurityInterceptor interceptor =
        new Wss4jSecurityInterceptor();
    interceptor.setValidationActions(
        "UsernameToken Timestamp Signature");
    interceptor.setValidationCallbackHandler(
        partnerCallbackHandler);
    // Configure truststore, signature verification, and
    // timestamp/replay policy per actual profile.
    return interceptor;
}
~~~

This snippet is not a complete configuration for every WSS4J version or Signature profile. Configure the proper verification crypto, certificate alias/trust, signed parts, callback behavior, and clock/replay policy according to your WSDL/WS-Policy and actual dependencies. For `UsernameToken` `PasswordDigest`, the callback must be able to verify digests as required by WSS4J; do not assume one-way password hashes work for every callback strategy.

**Do not equate security actions:** `UsernameToken` validates tokens per policy; `Timestamp` blocks stale messages when validated; `Signature` protects integrity/authenticity of signed parts; `Encryption` protects confidentiality. Enabling one action does not automatically guarantee the remaining properties.

## 6. Preparing Test Fixtures and Business Spies

### 6.1. Using a Production-Like Application Context

Tests should load real configuration or test configuration equivalent to production for `MessageDispatcherServlet` and endpoint mappings; SOAP message factory; `Wss4jSecurityInterceptor` and callback/trust material fixtures; exception resolvers; method security if testing authorization; business service spy/mock; and database/outbox test resources if side effects exist.

Never build a test context containing only the endpoint directly without interceptors and then conclude the production security policy works.

### 6.2. Injecting a Spy into the Application Service

Example business boundary:

~~~java
@Service
public class OrderApplicationService {
    public CancelOrderResult cancelOrder(
            CancelOrderCommand command) {
        // Check domain state and write transaction.
        return performCancellation(command);
    }
}
~~~

In a Spring Boot integration test, you can wrap the bean with a spy:

~~~java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class SoapSecurityIntegrationTest {
    @SpyBean
    OrderApplicationService orderApplicationService;

    @Test
    void invalidSoapSecurityDoesNotInvokeBusinessService() {
        // Send SOAP request over HTTP to the running server.
        // Verify Fault/status per policy.
        verifyNoInteractions(orderApplicationService);
    }
}
~~~

The `@SpyBean` annotation and declaration style may differ across Spring Boot generations; for newer versions, use the corresponding test bean override API. The spy must replace the exact bean injected into the endpoint. If the endpoint calls another instance or a service method self-invokes internally bypassing the proxy, assertions fail to prove the intended boundary.

### 6.3. Using Test Credentials/Certificates

Create test-only users, passwords, keys, and certificates:

- Never reuse production secrets;
- Place fixtures in test resources or a test secret mechanism;
- Use separate certificates for Partner A and Partner B;
- Cover trusted, untrusted, expired, wrong-key, and wrong-signature certificate cases;
- Control test time so timestamp expiry does not depend on wall-clock time;
- Never write `UsernameToken`, private keys, or passwords into failure logs.

## 7. Testing WS-Security Rejection over a Real HTTP Server

### 7.1. Why Is a Real Server Needed?

`MockWebServiceClient` is a server-side testing tool for the dispatcher, endpoints, mappings, and SOAP response expectations. It does not execute the Servlet container HTTP filter chain, perform a real TLS handshake, or test a reverse proxy.

To verify WS-Security rejection before business invocation, send requests over HTTP to a running application (an embedded server on a random port in tests or an integration environment). The request then passes through the real `MessageDispatcherServlet`, endpoint mappings, and `EndpointInterceptor`s.

### 7.2. Client Test via WebServiceTemplate

A SOAP client integration test can configure `WebServiceTemplate` pointing to the random port:

~~~java
WebServiceTemplate template =
    createTemplateForTestServer(baseUrl + "/ws");

SoapFaultClientException fault =
    assertThrows(
        SoapFaultClientException.class,
        () -> template.marshalSendAndReceive(
            invalidUsernameTokenRequest));

assertThat(fault.getFaultCode()).isNotNull();
verifyNoInteractions(orderApplicationService);
~~~

This is an illustrative skeleton. In practice, WS-Security errors may translate into a SOAP Fault or a protocol error depending on the message factory, WSS4J, and exception resolver. Assert the status/Fault contract committed by the application while also confirming the service did not execute.

If the client uses HTTP Basic, configure valid Basic credentials for the test case. The test is then specifically checking **WS-Security rejection after HTTP authentication passes**.

### 7.3. Testing the HTTP Filter and SOAP Interceptor Separately

For a request missing HTTP credentials:

~~~java
ResponseEntity<String> response = restTemplate.exchange(
    endpointUrl,
    HttpMethod.POST,
    new HttpEntity<>(soapEnvelope, soapHeadersWithoutBasic),
    String.class);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.UNAUTHORIZED);
verifyNoInteractions(orderApplicationService);
~~~

For a request with valid HTTP credentials but missing `UsernameToken`, send the SOAP message via `WebServiceTemplate` or an HTTP client with Basic auth added, then assert SOAP rejection and `verifyNoInteractions(...)`.

These two tests prove two distinct layers. Do not combine them into one test missing all credentials and seeing only 401, because that test reveals nothing about whether the WS-Security interceptor is configured.

## 8. Proving Execution Order with Counters and Probes

A stronger technique is adding lightweight probes inside the test configuration:

~~~java
final class SecurityProbe {
    final AtomicInteger httpRequestPasses = new AtomicInteger();
    final AtomicInteger soapInterceptorPasses = new AtomicInteger();
    final AtomicInteger endpointInvocations = new AtomicInteger();
}
~~~

Probes can be incremented by a test filter placed after the authentication filter; a custom endpoint interceptor placed after WSS4J; and a test spy on the endpoint/application service.

| Request | HTTP Pass | SOAP Security Pass | Business Invocation |
| --- | ---: | ---: | ---: |
| Missing HTTP credentials | 0 | 0 | 0 |
| Valid HTTP, missing `UsernameToken` | 1 | 0 | 0 |
| Valid HTTP, wrong token digest | 1 | 0 | 0 |
| Valid HTTP, expired `Timestamp` | 1 | 0 | 0 |
| Valid HTTP, identity mismatch | 1 | 1* | 0 |
| Valid HTTP, lacking order permission | 1 | 1 | 0 |
| Valid HTTP, WS-Security, and authorization | 1 | 1 | 1 |

*Identity mismatch may be rejected right inside the security interceptor after cryptographic validation or during the identity binding stage. Place the probe right after the exact identity check to reflect the desired position.

Do not add probes into production code just for tests. You can use test-only filters/interceptors, spies, or listeners. Avoid changing interceptor ordering compared to production solely for test convenience.

## 9. Testing UsernameToken and Timestamp

### 9.1. UsernameToken Matrix

| Case | Expected Outcome |
| --- | --- |
| Header missing `UsernameToken` | Reject |
| Non-existent username | Reject |
| Wrong password/digest | Reject |
| Password type unaccepted by policy | Reject |
| Missing/malformed `Nonce` when required by policy | Reject |
| Missing `Created` when required by policy | Reject |
| Valid token | Pass to authorization step |

Every rejection case must verify `businessInvocationCount` equals 0 and zero side effects.

### 9.2. Timestamp and Time Windows

Timestamp validation must consider valid `Created`/`Expires`; clock skew; overly stale messages; timestamps in the future beyond tolerance; missing timestamp if mandated by policy; and a replay cache storing nonces/message identifiers for the required duration.

Never use `Thread.sleep(...)` to test expiry. Construct timestamp fixtures relative to a controlled clock or configure a fixed clock/time if supported by the stack. Tests must verify `timeToLive`, `futureTimeToLive`, and allowed clock skew.

### 9.3. Replay

Resend the exact same `UsernameToken`/`Nonce` or signed message per the replay cache policy. Expect:

1. The first valid request succeeds if all other policies pass;
2. The second request is rejected per replay policy;
3. Business invocation occurs only for the valid attempt;
4. Rejected replays create no extra order transitions/outbox events.

If the server runs multiple instances, the replay cache must have shared semantics designed for that topology. A single-instance test does not prove distributed replay protection works.

## 10. Testing XML Signature and Encryption

### 10.1. Signature

Create separate fixtures for a valid signature from a trusted certificate; an invalid signature where the body/header was tampered with after signing; a certificate absent from the truststore; an expired or revoked certificate if supported by PKI policy; reference URIs/signed parts violating policy; and disallowed signature/digest algorithms.

**Verify the business service is not called** for every failing signature fixture. Do not merely edit an arbitrary XML string and assume the test proves signature verification; modify content inside a signed part or use a different key/certificate to produce an invalid signature.

### 10.2. Encryption

For XML Encryption, test an undecryptable encrypted key; mismatched certificate/private key; cipher/algorithm rejected by policy; encrypted SOAP Body that violates XSD after decryption; and successful decryption followed by resource authorization denial.

Distinguish decryption/security validation failures from XML validation errors and business Faults. These layers may return different Faults/errors.

### 10.3. Truststore Test Fixtures

| Fixture | Server Trust | Expected Outcome |
| --- | --- | --- |
| Partner A certificate | Trusted | Signature may pass if content is valid. |
| Partner B certificate | Untrusted under Policy A | Reject |
| Expired certificate | Invalid by time | Reject if certificate validity is checked. |
| Wrong private key | Does not yield valid signature for Certificate A | Reject |

Never treat a PKI-valid certificate chain as business access permission. Partner/tenant authorization must still execute after authentication.

## 11. Testing Identity Binding Between HTTP and SOAP

In a combined authentication model, there are two authenticated identities:

- The HTTP principal from the Servlet security context;
- The SOAP principal from WS-Security validation/callback and application mapping.

Do not map identities by trusting arbitrary plain-text headers. Construct a verified identity from validated security contexts/tokens and compare them per policy.

| HTTP Principal | SOAP Principal | Expected Outcome |
| --- | --- | --- |
| Partner A | Partner A | Identity binding passes |
| Partner A | Partner B | Rejected before business logic |
| Partner B | Partner A | Rejected before business logic |
| Anonymous | Partner A | Rejected by HTTP chain or combined policy |
| Partner A | Missing SOAP identity | Rejected by WS-Security/identity policy |

When binding fails, service invocation is 0. If the token was cryptographically validated yet identities mismatched, the SOAP validation probe may increment while the business counter remains 0.

An authenticated model can be represented as:

~~~java
public record VerifiedPartnerIdentity(
        String partnerId,
        String subject,
        Set<String> authorities) {
}
~~~

Construct this object only after HTTP/SOAP credentials are verified. Pass it via a trusted context or explicitly into the application service. Never construct `partnerId` from an unverified SOAP Body/Header.

## 12. Method Authorization and Ensuring the Proxy Is Invoked

### 12.1. Enabling Method Security

Spring Security does not automatically enable method authorization merely because the security starter is present. Configuration can enable it:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

Protected service method:

~~~java
@Service
public class OrderApplicationService {
    @PreAuthorize(
        "@orderAuthorization.canCancel(authentication, #command.orderId())")
    public CancelOrderResult cancelOrder(
            CancelOrderCommand command) {
        return performCancellation(command);
    }
}
~~~

`orderAuthorization` is the permission-checking bean; the expression is illustrative. In practice, pass/read the verified partner identity and verify tenant/owner against persisted data. Never take the owner solely from the request payload.

### 12.2. Testing Before the Method Body

When the Spring AOP method-security proxy is active, `PreAuthorize` is evaluated before method invocation. If denied, the interceptor throws `AccessDeniedException` and the protected method body does not execute.

~~~java
@Test
void partnerCannotCancelAnotherPartnersOrder() {
    assertThrows(
        AccessDeniedException.class,
        () -> orderApplicationService.cancelOrder(
            commandForAnotherPartnerOrder));

    verify(orderRepository, never())
        .markCancelled(anyString());
    verify(eventPublisher, never())
        .publishEvent(any());
}
~~~

In unit/integration tests, you must call the real Spring-managed proxy rather than `new OrderApplicationService(...)`. If instantiated directly, the AOP interceptor does not run and the test fails to test method security.

### 12.3. Self-Invocation and Class Proxies

If one method in the same bean directly calls another method annotated with `PreAuthorize`, the internal call can bypass the proxy in proxy-based AOP. Extract the protected method into a separate bean or invoke via the proxy by explicit design. Tests must invoke along the real path from the SOAP endpoint to the Spring-managed bean.

Method security can throw `AccessDeniedException` outside an HTTP filter request. A SOAP application must define an exception resolver/adapter to translate it into a safe Fault contract if the client expects a SOAP response.

## 13. Distinguishing SOAP Faults and HTTP Statuses

| Layer | Possible Response | Appropriate Test |
| --- | --- | --- |
| HTTP authentication | HTTP 401 + `WWW-Authenticate` | HTTP integration test |
| HTTP authorization | HTTP 403 | HTTP integration test |
| WS-Security validation | SOAP Security Fault or protocol error per policy | SOAP-over-HTTP integration test |
| Method authorization | Typed SOAP Fault or resolver-mapped error | End-to-end SOAP test |
| Business validation | Business SOAP Fault | Contract test + business integration test |

Do not hardcode one status/SOAP fault across every dependency version. Inspect the exact security interceptor, `SoapFaultMessageResolver`, exception resolver, and SOAP version. The critical invariant in negative tests is that **no business side effects occur**.

Faults must never contain passwords, tokens, digests, private keys, truststore paths, stack traces, or internal details that aid system enumeration. Public fault codes/messages should be sufficient for clients to handle without leaking internals.

## 14. Verifying Custom Interceptors Stop the Chain Properly

For a custom `EndpointInterceptor`, separate unit/integration tests can verify that when a request lacks required metadata, `handleRequest` returns `false`; the interceptor builds a response/Fault per policy; the endpoint adapter does not invoke the endpoint method; `afterCompletion`/fault handling produces no unintended side effects; and valid requests return `true` so the chain continues.

Pseudo-test example:

~~~java
boolean proceed = interceptor.handleRequest(
    messageContext,
    endpoint);

assertThat(proceed).isFalse();
assertThat(messageContext.hasResponse()).isTrue();
verifyNoInteractions(orderApplicationService);
~~~

This tests the interceptor directly and does not prove it is registered in the endpoint mapping. You need at least one integration test sending a SOAP request through `MockWebServiceClient` or an HTTP server to verify wiring.

For the WSS4J interceptor, do not simulate cryptographic validation by invoking private methods. Send a SOAP message with real test-fixture tokens/signatures so WSS4J executes the full validation pipeline.

## 15. Testing with MockWebServiceClient vs. HTTP Server: Using the Right Tool

### 15.1. MockWebServiceClient

`MockWebServiceClient` tests `MessageDispatcher`, endpoint mappings, endpoint interceptors, and responses in server-side tests:

~~~java
mockWebServiceClient
    .sendRequest(withPayload(requestPayload))
    .andExpect(serverOrReceiverFault());
~~~

It is suitable for verifying that interceptors are wired into the dispatcher; invalid security requests yield a Fault; endpoints/business services are not invoked; and responses/Faults follow the SOAP contract. However, it does not run the Servlet filter chain or real HTTP TLS.

### 15.2. Embedded HTTP Server

Use Spring Boot `RANDOM_PORT`, `TestRestTemplate`, `WebTestClient`, or an appropriate HTTP client to send SOAP Envelopes to the running HTTP endpoint. This is the right choice for HTTP Basic/Bearer filters; HTTP 401/403 and challenges; `MessageDispatcherServlet` mapping; WS-Security interceptors on real SOAP messages; TLS/mTLS if SSL is configured in the test environment; and SOAP Faults over real HTTP responses.

### 15.3. Cross-Layer Integration Tests

A complete suite should include:

1. **HTTP filter test:** requests missing/invalid HTTP credentials are blocked before the SOAP dispatcher.
2. **SOAP security test:** valid HTTP credentials with invalid WS-Security token/signature are blocked before the endpoint/business service.
3. **Authorization test:** valid HTTP and SOAP credentials where the caller lacks resource permission are blocked before the service method body/side effects.
4. **Success test:** all layers pass and business logic executes exactly once.

A passing mock test proves dispatcher behavior within the test context; a passing HTTP test proves the path to the servlet inside the embedded server. Each test has its own scope of proof.

## 16. Matrix of Rejection and Non-Execution Tests

| ID | HTTP Auth | WS-Security | Authorization | Expected Outcome | Business Calls |
| --- | --- | --- | --- | --- | ---: |
| SEC-01 | Missing | N/A | N/A | HTTP 401 | 0 |
| SEC-02 | Invalid | N/A | N/A | HTTP 401 | 0 |
| SEC-03 | Valid | Missing token | N/A | SOAP security reject | 0 |
| SEC-04 | Valid | Wrong password/digest | N/A | SOAP security reject | 0 |
| SEC-05 | Valid | Expired `Timestamp` | N/A | SOAP security reject | 0 |
| SEC-06 | Valid | Invalid `Signature` | N/A | SOAP security reject | 0 |
| SEC-07 | Valid A | Valid B | Identity mismatch | Identity rejection | 0 |
| SEC-08 | Valid A | Valid A | No permission for order | Authorization denial | 0 |
| SEC-09 | Valid A | Valid A | Permission granted | SOAP success | 1 |
| SEC-10 | Valid A | Replayed token | Previously seen nonce | Replay rejection | 0 on replay attempt |
| SEC-11 | Valid | Malformed SOAP/XML | N/A | Parser/protocol rejection | 0 |
| SEC-12 | Valid | Valid | Valid but business state conflict | Business Fault | 1 business entry |

SEC-12 distinguishes **pre-business security rejection** from **post-business-execution business rejection**. Not every Fault implies the business method was never called.

## 17. Testing Concurrency and Retries

### 17.1. Two Requests with the Same Token

If the replay policy mandates single-use nonces, send the same token concurrently from two clients. Expect at most one request to authenticate successfully, or the policy to reject both on race/ambiguous processing; never allow both to execute side effects.

Tests should use a barrier/latch to trigger concurrently instead of arbitrary sleeps. After completion, verify each request's outcome; business invocation count; database transition count; outbox/event count; and replay cache state if observable through a test adapter.

### 17.2. Client Retry After Timeout

A client can time out after the server already committed. Retries must not cause the operation to execute twice. This is an idempotency and transaction concern, distinct from token replay:

- Security replay detects reuse of a message/token;
- Business idempotency detects the same operation/request key;
- The two mechanisms complement each other.

Tests should verify a request that committed and lost its response, followed by a client retry with the correlation/idempotency key. The returned result may be the prior receipt/result, while the business effect is recorded only once.

### 17.3. Multiple Instances

With multiple replicas, the replay cache must have appropriate synchronized semantics; clock skew/certificate rotation must be consistent; authorization data/tenant caches must not go stale in a way that widens access; side effects are protected by unique constraints/idempotency keys; and tests should send twice across two instances if supported by infrastructure.

A test on a single JVM does not prove distributed replay protection or cluster-wide idempotency.

## 18. Common Security Testing Mistakes

| Mistake | Why It Is Insufficient | Fix |
| --- | --- | --- |
| Asserting HTTP 401 only | Request may never have reached WS-Security. | Separate HTTP filter and SOAP interceptor tests. |
| Asserting SOAP Fault only | Endpoint/service may have executed before Fault creation. | Verify business service was not invoked and check side effects. |
| Using `MockWebServiceClient` for HTTP Basic | Tool does not run Servlet filter chain. | Use an embedded HTTP server test. |
| Using service object created with `new` | Bypasses Spring proxy/method security. | Call the real Spring-managed bean. |
| Checking `@PreAuthorize` via reflection only | Does not verify AOP interceptor runs. | Invoke through the proxy inside the context. |
| Checking only that Security Header exists | Does not verify token/signature validity. | Send real token/signature fixtures through WSS4J. |
| Invalid token test also has invalid HTTP auth | Request blocked at HTTP layer before WSS4J. | Use valid HTTP credentials in WS-Security negative tests. |
| Not checking DB/outbox | Service could trigger side effects through another collaborator. | Assert domain state, outbox, and outbound interactions. |
| Relying on end-of-test rollback | Can mask unintended commits/side effects. | Observe state within transaction/test DB properly. |
| Hardcoding timestamps | Test outcome changes with wall-clock date/time. | Use relative clock/timestamp fixtures and explicit tolerance. |
| Sequential single-instance replay test | Does not prove race handling/shared cache in cluster. | Test concurrent and multi-instance scenarios when needed. |
| Asserting internal exception messages | Brittle across versions and risks leaking secrets. | Assert safe public fault category/code/status. |

## 19. Checklist Before Completing Security Integration Tests

### HTTP Layer

- [ ] Test missing/invalid HTTP credentials through a real Servlet container.
- [ ] Assert 401/403 and challenge/headers per policy.
- [ ] Prove SOAP dispatcher/interceptor did not run when blocked by the HTTP filter.
- [ ] Prove the business service was not invoked.

### SOAP Message Layer

- [ ] Test valid HTTP auth with missing WS-Security Header.
- [ ] Test `UsernameToken` wrong password/digest or profile.
- [ ] Test expired/future `Timestamp` and replay policy.
- [ ] Test invalid `Signature`, untrusted certificate, and signed parts violating policy.
- [ ] Verify endpoint method/application service did not run when SOAP security rejects.
- [ ] Verify Fault/status is safe and leaks no internals.

### Authorization and Business Boundary

- [ ] Test HTTP/SOAP identity mismatch if required by the combined identity model.
- [ ] Test validly authenticated caller lacking resource permission.
- [ ] Verify Spring-managed proxy/method security actually executes.
- [ ] Assert zero changes to database, outbox, events, or outbound calls upon rejection.
- [ ] Test positive case executes business logic exactly once.

### Reliability and Topology

- [ ] Test replay and concurrent duplicates.
- [ ] Test retry after timeout with an idempotency key.
- [ ] Test shared replay cache/multi-instance behavior when deployed with multiple replicas.
- [ ] Test certificate expiry/rotation and clock skew per policy.
- [ ] Maintain separate tests for HTTP, SOAP dispatcher, and application authorization.

## 20. Self-Check Questions

1. Why does HTTP 401 not prove the WSS4J interceptor rejected the request?
2. Does `EndpointInterceptor.handleRequest(...)` run before or after the endpoint adapter?
3. When a custom interceptor returns `false`, what must happen to endpoint invocation?
4. Why must a SOAP Fault test verify the business service was not called?
5. When is `verifyNoInteractions(...)` appropriate, and when can it cause false failures?
6. How do you distinguish WS-Security validation rejection from authorization denial?
7. Why must valid HTTP credentials be used in an invalid `UsernameToken` test?
8. What does `EnableMethodSecurity` enable, and why must calls go through a Spring proxy?
9. How does self-invocation affect `PreAuthorize`?
10. Why do `UsernameToken`, `Timestamp`, `Signature`, and `Encryption` protect different properties?
11. What must a replay test prove besides a SOAP Fault?
12. Why is `MockWebServiceClient` insufficient for HTTP filter/TLS integration?
13. How do you prove HTTP and SOAP identities were bound properly?
14. Why might a response Fault be created after the endpoint method has already run?
15. How do you check that no outbox events or outbound side effects occurred?
16. How does retrying after a timeout differ from token replay?
17. Does a test on a single JVM prove a shared replay cache across multiple instances?
18. Why should you avoid asserting raw exception messages or logging SOAP Security Headers?

## 21. Hands-On Exercise

**Context:** A Spring-WS service exposes the `CancelOrder` operation. To call it successfully, a partner must authenticate via HTTP Basic and WS-Security `UsernameToken`; the caller may only cancel orders belonging to its own tenant. Build an integration test suite proving security-invalid requests are blocked before business processing.

### Part A — Instrumentation and Test Setup

1. Create a test application context with `MessageDispatcherServlet`, endpoint, endpoint mapping, WSS4J interceptor, and application service.
2. Use a test HTTP server on a random port.
3. Attach spies to the application service, repository, and event publisher/outbox.
4. Create independent test partners A/B and SOAP credentials/certificates.
5. Add test-only probes counting HTTP passes, SOAP security passes, and business method entries.

### Part B — HTTP Rejection

6. Send a request missing HTTP Basic; assert 401/challenge per policy.
7. Send a request with a wrong HTTP password; assert 401.
8. Assert the SOAP security interceptor did not run and business invocations equal 0.

### Part C — WS-Security Rejection

9. Send valid HTTP Basic without a `UsernameToken`; assert security rejection.
10. Send a `UsernameToken` with wrong password/digest; assert rejection.
11. Send an expired `Timestamp` or future `Timestamp` beyond tolerance; assert rejection.
12. Send a tampered `Signature`, untrusted certificate, or signed parts violating policy; assert rejection.
13. Send a valid token twice; verify replay is blocked per policy.
14. For every rejection case, assert the service, repository mutations, outbox, and event publisher produce zero side effects.

### Part D — Identity and Authorization

15. HTTP A + SOAP B; assert identity binding rejects before business logic.
16. HTTP A + SOAP A targeting B's order; assert authorization denial and no order update.
17. HTTP A + SOAP A targeting A's order; assert success and business invocation count equals 1.
18. Verify the service is invoked through the Spring proxy with `PreAuthorize`, not a directly instantiated object.

### Part E — Recovery and Reporting

19. Run two concurrent requests with the same replay token; confirm no duplicate business effects occur.
20. Simulate server commit followed by client timeout, then retry with the same idempotency key; confirm side effects occur only once.
21. Run one test through `MockWebServiceClient` for interceptor wiring and one through an embedded HTTP server for the filter + SOAP pipeline.
22. Record a results table with request case, HTTP result, SOAP Fault, probe counters, business calls, DB mutations, outbox events, and replay outcome.

**Passing Criteria:** Every request with missing/wrong credentials, timestamp, signature, identity, or authorization is rejected at the right layer and **the business service does not execute**; zero side effects are created. Valid requests run exactly once. The test suite clearly distinguishes HTTP rejection, SOAP security rejection, method authorization, and business Faults.

## 22. Official References

- [Spring-WS 4.1.4 Reference — Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `MockWebServiceClient` and scope of server-side testing.
- [Spring-WS 4.1.x API — EndpointInterceptor](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html): lifecycle of `handleRequest`, `handleResponse`, `handleFault`, and returning `false` to halt the endpoint invocation chain.
- [Spring-WS 4.1.x API — AbstractWsSecurityInterceptor](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/security/AbstractWsSecurityInterceptor.html): WS-Security interceptor used on the server via endpoint mappings and on the client via `WebServiceTemplate`.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `EnableMethodSecurity`, `PreAuthorize`, before-method authorization, and Spring AOP proxy behavior.
- [OASIS WS-Security UsernameToken Profile](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-UsernameTokenProfile-v1.1.1-os.html): `UsernameToken`, `PasswordDigest`, `Nonce`, `Created`, and security considerations.

Spring-WS APIs are cited from the 4.1.x/4.1.4 releases. Projects using other Spring-WS, WSS4J, Spring Security, or Spring Boot versions should cross-check exact dependencies/APIs and run integration tests against the actual stack.

## 23. Summary

**To prove security-invalid requests are rejected before business logic, tests must verify both the rejection outcome and that the business service and side effects did not occur.** HTTP filters block before the SOAP dispatcher; `EndpointInterceptor`/WSS4J checks SOAP messages before the endpoint adapter; method security checks authorization before protected method bodies. These three layers must be tested individually alongside combined end-to-end tests.

With Spring-WS, `MockWebServiceClient` verifies interceptors and the dispatcher, while embedded HTTP server tests prove the Servlet filter chain and SOAP pipeline work together. Combine spies/counters, database/outbox assertions, token/signature/replay fixtures, and positive cases to avoid drawing false conclusions from a single HTTP status or SOAP Fault.

**Remember:** A Fault only tells you the server returned an error. Complete proof of security rejection demonstrates that the request stopped at the intended boundary, business code never ran, and zero side effects occurred.
