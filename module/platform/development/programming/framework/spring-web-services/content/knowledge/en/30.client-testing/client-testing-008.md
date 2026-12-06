# Expectation Ordering, Confirming Calls Occurred, and Detecting Missing Calls

When testing SOAP clients using **Spring Web Services (Spring-WS)**, asserting only on the response object is not enough. A client might return the expected result after calling the wrong operation, sending a payload missing fields, skipping a mandatory step, or sending a request multiple times. A solid test must verify **the sent request, send order, invocation count, and the response handled by the client**.

Spring-WS provides **MockWebServiceServer** to simulate a SOAP service on the client side. The test binds the mock server to **WebServiceTemplate**, registers request and response expectations, executes the client, and calls **verify()**. This mechanism catches missing calls, extra calls, or requests sent out of order.

This lesson belongs to the **Client Testing** chapter of the **SPRING_WEB_SERVICES** module. The focus is organizing expectations, using sufficiently strict request matchers, confirming all expectations were consumed, and testing negative paths/retries without tying tests to brittle details.

> **Principle:** registering an expectation only describes what the test expects; it does not prove the call happened. You must execute the client and call `verify()` to confirm required expectations were met.

## 1. Three Questions Every SOAP Client Test Must Answer

1. **What did the client send?** Verify payload QName/fields, SOAP Headers, `SOAPAction`, WS-Addressing Action, and destination if in scope.
2. **In what order and how many times did the client send it?** Verify operation sequences, retries, duplicates, or disallowed requests.
3. **How did the client handle the response?** Verify JAXB unmarshalling, response mapping, SOAP Faults, transport errors, and client-side side effects.

Example order-creation client sequence:

```mermaid
sequenceDiagram
    participant A as Order client
    participant M as MockWebServiceServer
    A->>M: ValidateCustomerRequest
    M-->>A: ValidateCustomerResponse
    A->>M: CreateOrderRequest
    M-->>A: CreateOrderResponse
    A->>M: GetOrderRequest
    M-->>A: GetOrderResponse
    A->>A: Return confirmed order
    Note over M: verify() confirms every expectation
```

If a test only asserts the final result, the client could skip the validation step or call the wrong operation and the test would still pass. Expectations expose the actual protocol the client uses.

## 2. Where MockWebServiceServer Sits

`MockWebServiceServer` is a test utility for the SOAP client side. It binds to `WebServiceTemplate` and replaces the message send/receive path so requests are checked against registered expectations and mock responses are returned.

```text
Test method
  |
  v
OrderSoapClient
  |
  v
WebServiceTemplate
  |
  v
MockWebServiceServer
  |-- RequestMatcher
  |-- Expected order
  |-- ResponseCreator
  v
SOAP response -> JAXB/unmarshaller -> client result
```

It is well suited for verifying properly marshalled request payloads, request order, SOAP Headers/actions, response/Fault handling, retries, and missing/extra calls. It does **not** verify DNS, TCP, HTTP connection pools, TLS handshakes, proxies, certificate chains, servlet servers, or real servers.

## 3. Creating the Mock Server on the Exact WebServiceTemplate

Example test binding the mock server to a Spring-injected template:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;

class OrderSoapClientTest {
    @Autowired
    private WebServiceTemplate webServiceTemplate;

    private MockWebServiceServer mockServer;

    @BeforeEach
    void setUp() {
        mockServer = MockWebServiceServer.createServer(webServiceTemplate);
    }
}
```

Factory overloads and imports should be checked against your Spring-WS test module version. If the mock server binds to template A while the client uses template B, requests bypass the mock server and may hit the real network depending on configuration.

Verify that the client receives the exact same injected template, does not instantiate another template inside methods, the mock server has its own lifecycle, and `verify` runs after context/client readiness.

## 4. Registering Expectations and Responses

A basic test verifies the request payload and returns a response:

```java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.springframework.xml.transform.StringSource;

@Test
void getOrderSendsExpectedRequest() {
    StringSource expectedRequest = new StringSource(
        "<ord:GetOrderRequest xmlns:ord='https://example.com/orders/v1'>" +
        "<ord:orderId>42</ord:orderId>" +
        "</ord:GetOrderRequest>");

    StringSource response = new StringSource(
        "<ord:GetOrderResponse xmlns:ord='https://example.com/orders/v1'>" +
        "<ord:orderId>42</ord:orderId>" +
        "<ord:status>CONFIRMED</ord:status>" +
        "</ord:GetOrderResponse>");

    mockServer.expect(payload(expectedRequest))
              .andRespond(withPayload(response));

    OrderView result = orderSoapClient.getOrder(42L);

    assertThat(result.orderId()).isEqualTo(42L);
    assertThat(result.status()).isEqualTo("CONFIRMED");
    mockServer.verify();
}
```

Static import names and response creators should be verified against your version. `RequestMatcher` decides whether the actual request matches; `ResponseCreator` generates the mock response. A failed matcher reports an error when the client sends the request; an improperly handled response causes result assertions to fail.

## 5. verify() Detects Missing Calls

Suppose a test registers two expectations, yet the client only sends the first request:

```java
@Test
void verifyDetectsMissingSecondCall() {
    mockServer.expect(payload(validateRequest))
              .andRespond(withPayload(validateResponse));

    mockServer.expect(payload(createRequest))
              .andRespond(withPayload(createResponse));

    orderSoapClient.validateOnly(customerId);

    // Second expectation has not been consumed.
    mockServer.verify();
}
```

If the client does not send the second request, `verify()` reports an unfulfilled expectation. Without `verify()`, the test could pass even though the client skipped a required operation.

You can call `verify` at the end of the test or in teardown/after-each. Never call `verify` before the client finishes; never swallow verification exceptions. If teardown adds another failure on top of an original assertion failure, read both errors in the test report.

## 6. Expectation Ordering

When operation order matters, register expectations in the expected sequence:

```java
@Test
void performsWorkflowInExpectedOrder() {
    mockServer.expect(payload(validateRequest))
              .andRespond(withPayload(validateResponse));

    mockServer.expect(payload(createRequest))
              .andRespond(withPayload(createResponse));

    mockServer.expect(payload(getOrderRequest))
              .andRespond(withPayload(getOrderResponse));

    OrderView result = orderSoapClient.createAndLoad(command);

    assertThat(result.status()).isEqualTo("CONFIRMED");
    mockServer.verify();
}
```

With ordered expectations, the next request must match the next expectation. If the client sends `CreateOrder` before `ValidateCustomer`, the matcher fails.

Enforce ordering only when required by business logic or protocol: acquiring a token before an operation, validating before creating a transaction, fetching a reference ID to use in a subsequent call, or a mandatory status check after a command. If two calls are independent and can execute in parallel, do not turn incidental ordering into a contract. Use separate tests or an unordered mechanism supported and verified in your test utility version.

## 7. Distinguishing Missing, Extra, and Wrong Calls

| Scenario | Symptom | How to Catch |
| --- | --- | --- |
| Missing request | Unconsumed expectation | `verify()` |
| Wrong request payload | Matcher fails | Payload/schema matcher |
| Out-of-order request | Does not match next expectation | Ordered expectation |
| Extra request | No matching expectation remaining | Unexpected-request failure |
| Repeated request | Exceeds allowed count | Exact expectations/count |
| Wrong branch | Mandatory operation absent | `verify()` and branch assertions |

Unexpected requests are usually caught immediately at send time when no expectation matches. `verify()` confirms that all registered expectations were satisfied. To enforce exact call counts, register the exact number of corresponding expectations or use a count API if supported and verified for semantics in your version.

## 8. Enforcing Exact Call Counts

If the contract requires two polling calls, register two separate expectations:

```java
@Test
void pollsExactlyTwice() {
    mockServer.expect(payload(statusRequest))
              .andRespond(withPayload(pendingResponse));

    mockServer.expect(payload(statusRequest))
              .andRespond(withPayload(completeResponse));

    OrderStatus status = orderSoapClient.waitForCompletion(orderId);

    assertThat(status.value()).isEqualTo("COMPLETED");
    mockServer.verify();
}
```

If the client calls only once, `verify` catches the missing second call; if it calls a third time, the extra request fails with no remaining expectation. If your version provides a count API, verify exact/at-least/at-most, zero-invocation, and ordering interaction semantics before using it.

Do not import `ExpectedCount` from REST client tests and assume Spring-WS provides the identical API. A custom helper can register repeated expectations, provided it preserves clear order and per-call responses.

## 9. XML Matchers Must Verify Semantics

XML has namespaces, prefixes, attribute ordering, and whitespace. Strict byte/string comparisons are usually too rigid: two documents can be XML-equivalent while differing in prefixes or formatting.

Prefer XML-aware matchers and check what matters:
- Root QName: namespace URI + local name.
- Required children, values, and optional children.
- Element sequence when order is required by the contract.
- Attributes and namespaces.
- SOAP Headers/actions/correlation.
- SOAP Fault code/detail.

Never ignore namespaces just to make tests pass. A wrong namespace can cause an endpoint to reject an operation even when element names look identical.

## 10. SOAP Headers and SOAPAction

A client can marshal the Body properly yet omit a Header or `SOAPAction`. Verify:
- SOAP 1.1/1.2 binding.
- `SOAPAction` per WSDL.
- WS-Addressing Action/To/MessageID if enabled.
- Custom SOAP Headers per contract.
- Correlation/request identifiers per contract.
- WS-Security UsernameToken or signature using appropriate fixtures.

Do not confuse HTTP `Authorization` with WS-Security Headers. HTTP Basic needs separate HTTP transport/filter tests; a message matcher alone does not prove credentials were sent over TLS.

## 11. Multiple SOAP Calls in One Client Operation

One method can invoke multiple remote operations:

```java
@Test
void submitsOrderThenReadsItBack() {
    mockServer.expect(payload(createRequest))
              .andRespond(withPayload(createResponse));

    mockServer.expect(payload(getRequest))
              .andRespond(withPayload(getResponse));

    OrderView result = orderSoapClient.submitAndRead(command);

    assertThat(result.orderId()).isEqualTo(42L);
    assertThat(result.status()).isEqualTo("CONFIRMED");
    mockServer.verify();
}
```

If the second call is skipped, the expectation goes unconsumed and `verify` fails. If `get` is called before `create`, the ordered matcher fails. Never share a mock server with mutable expectations across parallel tests.

## 12. Testing Retries and Attempt Counts

Retry tests must specify the exact attempt count and per-attempt response:

```java
@Test
void retriesOneTransientFailureThenSucceeds() {
    mockServer.expect(payload(createRequest))
              .andRespond(withTransientFailure());

    mockServer.expect(payload(createRequest))
              .andRespond(withPayload(createResponse));

    OrderView result = orderSoapClient.createWithRetry(command);

    assertThat(result.status()).isEqualTo("CONFIRMED");
    mockServer.verify();
}
```

`withTransientFailure()` is an illustrative helper; real response creators must use the Spring-WS test API or a custom `ResponseCreator`. Business SOAP Faults may not be retryable. Tests should distinguish retryable vs. non-retryable errors, max attempts, backoff policy if any, payload/correlation per attempt, exhausted retries, and side effects.

## 13. Verifying Branches That Must Not Call the Service

If input is missing data or a precondition fails, the remote service must not be called:

```java
@Test
void rejectsInvalidInputWithoutCallingSoapService() {
    assertThatThrownBy(() -> orderSoapClient.create(null))
        .isInstanceOf(IllegalArgumentException.class);

    mockServer.verify();
}
```

Register no expectations for requests in that branch. Any unexpected request must still be rejected by the mock server if it occurs. You can also check collaborators or counters to assert zero calls. Tests must assert why the branch stopped and its side effects, rather than relying solely on empty expectations.

## 14. Missing Calls Caused by Exceptions or Short-Circuits

Write separate success and failure paths:
- Success: A succeeds, B must run; `verify` catches missing B.
- Failure: A fails, B must not run; do not register expectation B, assert the client stops properly.

For example, failed token acquisition must not invoke the business operation; a validation SOAP Fault must not invoke `CreateOrder`; a failed `CreateOrder` must not invoke the follow-up `GetOrder`. Avoid reusing success expectations in negative-path tests if doing so produces confusing failure messages.

## 15. Custom Matchers

When built-in matchers are insufficient, create a custom `RequestMatcher` per your API version:

```java
// Pseudocode: exact method signatures depend on Spring-WS version.
RequestMatcher hasExpectedRequestId(String expectedId) {
    return connection -> {
        // Read request payload/header from test connection.
        // Assert namespace, operation and request ID.
    };
}
```

Custom matchers should check only what matters. An overly loose matcher (root element only) lets bad payloads slip through; an overly rigid matcher tied to whitespace/prefixes breaks tests on harmless serializer changes. Craft failure messages with clear business meaning.

## 16. SOAP Faults, Transport Errors, and Responses

Clients can encounter SOAP Faults, non-2xx HTTP statuses, timeouts, malformed XML, JAXB validation errors, wrong QNames, or rejected business responses.

Verify exceptions/domain results, Fault code/detail, retry classification, absence of follow-up calls, and that parse failures never return fake success. Never assume every HTTP 500 is a SOAP Fault; a proxy can return an HTML error body.

## 17. verify and Test Lifecycle

You can call `verify` at the end of a test or in teardown:

```java
@AfterEach
void verifyMockServer() {
    if (mockServer != null) {
        mockServer.verify();
    }
}
```

This snippet illustrates lifecycle handling; behavior when a test does not create a server/expectation depends on version and setup. Never use static/shared fields to hold expectations across tests. Create a server per test, never catch verification exceptions, await async calls before verifying, and verify every mock server when multiple templates exist.

## 18. Multiple WebServiceTemplates and Downstream Services

| Client | Template | Mock server |
| --- | --- | --- |
| `OrderSoapClient` | `ordersTemplate` | `ordersMockServer` |
| `CustomerSoapClient` | `customerTemplate` | `customerMockServer` |
| `PaymentSoapClient` | `paymentTemplate` | `paymentMockServer` |

Create a mock server on each dependency's exact template. If a workflow calls Customer then Orders, verify each server; if global ordering across multiple services is needed, use a recorder at the orchestration boundary or an integration harness. A single mock server does not automatically observe all templates targeting the same URL.

## 19. Concurrency and Asynchronous Calls

If a client dispatches multiple concurrent requests:
- Do not assume completion order matches send order.
- Check the ordering semantics of your Spring-WS test version.
- Distinguish requests by unique payloads or correlation values.
- Verify the invocation count per operation.
- Await all futures before calling `verify`.
- Do not share expectation state across test threads.
- Only assert completion order if required by the contract.

Concurrency tests should prove all required calls happened and results were matched accurately. Test transport thread safety and connection pooling via HTTP integration tests.

## 20. Separating Client Protocol Tests from Network Tests

`MockWebServiceServer` replaces send/receive at the Spring-WS client level. It does not verify HTTP pools, DNS, TCP resets, proxies, TLS/ciphers/hostnames, mTLS, HTTP Basic challenge flows, gateways, or load balancers.

Layer your tests:
1. `MockWebServiceServer` for SOAP requests/responses and call sequences.
2. HTTP integration server for serialization, content type, and headers.
3. HTTPS integration for trust, hostnames, and mTLS.
4. Contract interoperability against server/provider fixtures.
5. Fault injection for connection failures, slow responses, and retries.

Do not set up TLS in every message test; conversely, do not treat the mock server as proof that TLS works.

## 21. Traps That Create the Illusion of Call Verification

| Trap | Consequence | Prevention |
| --- | --- | --- |
| Skipping `verify` | Missing expectations go unnoticed | Verify at end of test/teardown |
| Mocking wrong template | Requests bypass the mock | Verify dependency injection |
| Asserting only response objects | Unknown what request was sent | Add matchers |
| Matcher checks root QName only | Bad payloads still pass | Verify fields/headers |
| Not specifying call counts | Retries/duplicates slip through | Exact expectations |
| Enforcing order on independent calls | Tests break on harmless refactors | Assert order only per contract |
| Shared server across tests | State leaks/races | Server per test |
| Verifying before futures complete | False missing-call failures | Await completion |
| Using mocks to claim TLS works | No handshake occurs | HTTPS integration |
| Treating business Fault as transient | Wrong retry policy | Fault classification |

## 22. Matrix of 40 Test Cases for Call Ordering and Invocation Counts

| Code | Scenario | Outcome to Verify |
| --- | --- | --- |
| C01 | One expected request sent by client | Matcher passes, response handled |
| C02 | Expectation registered but client doesn't call | `verify` catches missing call |
| C03 | Request with wrong payload | Matcher fails |
| C04 | Request with wrong namespace | QName matcher fails |
| C05 | Second mandatory operation skipped | `verify` catches it |
| C06 | Two operations sent out of order | Ordered expectation fails |
| C07 | Unlisted request | Unexpected request fails |
| C08 | Repeated request exceeding policy | Extra invocation fails |
| C09 | Sent exactly twice per contract | Both expectations consumed |
| C10 | Polled only once out of two | `verify` catches missing call |
| C11 | Transient failure retried once | Two attempts in right order |
| C12 | Retries exceed max attempts | Extra request fails |
| C13 | Business Fault not retried | Single request |
| C14 | Validation fails before SOAP call | Zero remote invocations |
| C15 | A fails so B does not run | Branch stops cleanly |
| C16 | A succeeds so B must be called | `verify` catches missing B |
| C17 | Response A feeds input B | Accurate data flow |
| C18 | SOAP Fault response | Client maps Fault properly |
| C19 | Malformed XML response | Proper parse error |
| C20 | Wrong response QName | No fake success |
| C21 | Correct `SOAPAction` | Matcher passes |
| C22 | Wrong `SOAPAction` | Matcher fails |
| C23 | Correct WS-Addressing `Action` | Header matcher passes |
| C24 | Missing mandatory WS-A header | Matcher catches it |
| C25 | Wrong custom SOAP Header | Header matcher fails |
| C26 | Valid Body but missing Header | Test fails |
| C27 | Optional JAXB field absent | Contract-compliant payload |
| C28 | Invalid JAXB field value | Matcher/validation fails |
| C29 | Two separate `WebServiceTemplate`s | Each server receives its own calls |
| C30 | Mock bound to wrong template | Setup/test catches it |
| C31 | Two independent calls finish out of order | Results correlated properly |
| C32 | Verify before futures finish | Test awaits before `verify` |
| C33 | Duplicate request ID | Policy-compliant behavior |
| C34 | Timeout with no retry | No extra attempts |
| C35 | Timeout retry within budget | Exact attempt count |
| C36 | HTTP 500 containing HTML | Transport error, not fake SOAP Fault |
| C37 | Separate HTTP/TLS integration | Real transport verified |
| C38 | Teardown verifies all expectations | Missing invocations never ignored |
| C39 | Parallel test execution | No shared expectation state |
| C40 | Full client workflow | Accurate sequence and final result |

## 23. Diagnosing Expectation and Missing Invocation Issues

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| `verify` reports unconsumed expectation | Client didn't send or took another branch | Call path/conditions |
| Request mismatch immediately on send | Wrong payload/header/action | Matcher failure |
| First request matches, second out of order | Workflow changed | Business dependency/order |
| Mock server receives no requests | Bound to wrong template | Bean wiring |
| Test passes despite missing request | Forgot `verify` or unregistered expectation | Lifecycle/setup |
| Extra request failure | Retry/branch issued unexpected call | Retry count |
| Flaky in parallel | Shared state/race | Per-test scope |
| Response creator won't compile | Different test API version | Dependencies/Javadoc |
| Hard-to-read XML diff | Prefixes/whitespace | XML-aware matcher |
| Test times out | Client hitting real template | Mock template wiring |

Workflow:
1. Identify the actual `WebServiceTemplate` used by the client.
2. Confirm the mock server is bound to that exact instance.
3. Check expectation ordering and unconsumed matchers.
4. Distinguish missing requests from request mismatches.
5. Check branches, exceptions, and retries.
6. Wait for futures to complete.
7. Ensure `verify` executes in every test.
8. Distinguish SOAP Faults from HTTP/TLS errors.
9. Check whether parallel tests share a server.
10. Write the minimal regression test reproducing the issue.

## 24. Exercise: Client Skips Order Confirmation Step

**Scenario:** `submitAndConfirm()` must send `CreateOrderRequest`, receive `CreateOrderResponse` with `orderId`, and then send `GetOrderRequest` to confirm the status. After a refactor, the method returns an object from the create response without calling `GetOrder`. Legacy tests only asserted `orderId`, so they still pass.

**Requirement:** Write a test that catches missing calls and wrong ordering.

**Solution approach:**
1. Create `MockWebServiceServer` on the exact injected `WebServiceTemplate`.
2. Expect `CreateOrderRequest` with the right namespace/payload; return `CreateOrderResponse`.
3. Expect `GetOrderRequest` containing the received `orderId`; return `CONFIRMED`.
4. Call `submitAndConfirm()`.
5. Assert the final result comes from the `GetOrder` response.
6. Call `verify()`; if `GetOrder` was skipped, the second expectation remains unconsumed.
7. Separately test a `CreateOrder` Fault and confirm `GetOrder` is never called.
8. Separately test a `GetOrder` Fault and confirm the error maps accurately.
9. Add a regression test for reversed request order.
10. Verify the mock server is not bound to the wrong template.

**Acceptance criteria:** happy path runs `CreateOrder` then `GetOrder`; missing or reversed requests fail the test; if create fails, `GetOrder` does not run; the final result reflects the confirmation operation's response.

## 25. SOAP Client Test Release Checklist

1. Use the exact `WebServiceTemplate` injected into the production client.
2. Create `MockWebServiceServer` per test or isolated lifecycle.
3. Register expectations before calling the client.
4. Verify payloads by QName and key fields.
5. Verify SOAP Headers/actions per contract.
6. Enforce ordering only when required by business logic or protocol.
7. Register every mandatory invocation to catch duplicates/missing calls.
8. Call `verify()` after client calls/futures finish.
9. Never ignore verification exceptions.
10. Test branches where the remote service must not be called on failed preconditions.
11. Assert responses and side effects, not just return objects.
12. Classify SOAP Faults, HTTP errors, timeouts, and malformed XML.
13. Test retries with exact attempt expectations.
14. Do not retry business Faults unless policy permits it.
15. Use XML-aware matchers; avoid prefix/whitespace coupling.
16. Verify namespaces and `SOAPAction` to prevent misrouting.
17. Do not mock the marshaller when testing serialization.
18. Do not mock an interceptor when tests must prove it runs.
19. Separate `WebServiceTemplate`/mock servers per endpoint.
20. Await asynchronous calls before calling `verify`.
21. Do not share mock server state across parallel tests.
22. Pin the Spring-WS test module to the runtime version.
23. Verify `RequestMatcher`/`ResponseCreator` APIs for your version.
24. Add HTTP/TLS integration tests for transport.
25. Document the limitation: `MockWebServiceServer` proves SOAP client exchange, not real networks or servers.

**Conclusion:** A SOAP client test must prove what request was sent, in what order, and how many times. In Spring-WS, `MockWebServiceServer` combines request expectations, response creators, and `verify()` to catch wrong requests, extra requests, and missing calls. Bind the mock server to the exact `WebServiceTemplate`, write contract-accurate matchers, await all async calls before calling `verify`, and isolate HTTP/TLS/broker integration at their proper layers. Refactors that make a client skip a mandatory operation or retry outside policy will be caught immediately in tests.
