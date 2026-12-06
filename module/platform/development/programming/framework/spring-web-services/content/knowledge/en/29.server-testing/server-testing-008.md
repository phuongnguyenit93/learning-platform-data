# Testing Interceptors, Mappings, and Endpoint Method Signature Contracts

A Spring Web Services endpoint can work properly when its Java method is invoked directly in a unit test, yet still fail when receiving real SOAP messages. The root cause often lies outside business logic: `EndpointMapping` selects the wrong handler, an interceptor is missing from the invocation chain, a request interceptor blocks messages at the wrong point, security/validation ordering is wrong, or the method signature is no longer compatible with the payload/headers Spring-WS must bind.

SOAP server testing must verify the entire **message path**: SOAP requests are dispatched by QName/SOAPAction, interceptors run in order, endpoint method parameters bind properly, and responses/Faults match the contract. This lesson focuses on the Spring-WS server side—specifically `EndpointMapping`, `EndpointInterceptor`, `EndpointAdapter`, endpoint annotations, and `MockWebServiceClient`.

This lesson belongs to the **Server Testing** chapter of the **SPRING_WEB_SERVICES** module: developing contract-first SOAP services with XSD/WSDL, JAXB/OXM, endpoints, and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. The goal is to build a test suite that catches dispatch bugs, broken interceptor lifecycles, invalid method signatures, and contract regressions before enterprise integration.

## 1. Map of SOAP request processing on the server

Spring-WS `MessageDispatcher` routes requests across these components:

~~~mermaid
flowchart TD
    A["HTTP/JMS transport receives message"] --> B["MessageDispatcher"]
    B --> C["EndpointMapping"]
    C --> D["EndpointInvocationChain"]
    D --> E["EndpointInterceptor.handleRequest"]
    E --> F{"More interceptors?"}
    F -->|Yes| E
    F -->|No| G["EndpointAdapter"]
    G --> H["Resolve method arguments"]
    H --> I["Invoke @Endpoint method"]
    I --> J["Create response payload"]
    J --> K["Interceptor.handleResponse<br/>reverse order"]
    K --> L["Transport sends SOAP response"]
~~~

`EndpointMapping` resolves the endpoint and supplies the interceptor chain inside `EndpointInvocationChain`. Once a chain is chosen, `MessageDispatcher` runs request interceptors sequentially; only if all allow proceeding does `EndpointAdapter` bind method arguments and invoke the endpoint. Response interceptors run in reverse order. Consequently, unit tests calling Java methods directly miss mapping and interceptor lifecycles. [Spring-WS Reference 4.1.4 — Endpoint mappings](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) · [EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html)

### 1.1. Components and responsibilities

| Component | Responsibility | Failures to test |
| --- | --- | --- |
| `MessageDispatcher` | Locates mapping, runs chain and adapter | Handler not found |
| `EndpointMapping` | Selects endpoint by message/metadata | QName/action/path routes to wrong target |
| `EndpointInvocationChain` | Endpoint and applicable interceptors | Missing interceptor / wrong scope |
| `EndpointInterceptor` | Pre-process, block, post-process | Wrong order, fails to block, header leaks |
| `EndpointAdapter` | Binds method args and invokes endpoint | Fails to resolve `RequestPayload`/`SoapHeader` |
| `@Endpoint` method | Processes request and returns response | Wrong params/return type/annotations |
| `EndpointExceptionResolver` | Translates exceptions to SOAP Faults | Fault code/detail violates contract |

### 1.2. Testing levels

| Level | What it proves | What it does not prove |
| --- | --- | --- |
| Endpoint method unit test | Business mapping and Java behavior | SOAP QName, dispatch, interceptors, XML binding |
| Interceptor unit test | Isolated interceptor logic | Registered in mapping chain |
| Mapping test | Endpoint is selected | Adapter binds signature properly without full dispatch |
| `MockWebServiceClient` | Message traverses Spring-WS dispatcher, mappings, interceptors, and endpoint in context | TLS sockets, servlet container, proxies |
| Embedded HTTP/SOAP | HTTP, SOAP envelope, servlet mapping, transport errors | Full gateway topology |
| Partner interoperability | Contract works with partner stacks | Untested partner variants |

A reliable suite pairs fast unit tests with server integration tests via `MockWebServiceClient`, and uses an embedded server when testing HTTP bindings, headers, TLS, or container wiring.

## 2. Endpoint mapping: selecting the right handler

`EndpointMapping` maps an incoming `MessageContext` to an endpoint object and optionally returns an interceptor chain. Common Spring-WS mappings:

- `PayloadRootAnnotationMethodEndpointMapping`: selects methods by SOAP Body root QName, typically via `@PayloadRoot`.
- `SoapActionAnnotationMethodEndpointMapping`: selects methods by SOAPAction, typically via `@SoapAction`.
- `PayloadRootQNameEndpointMapping`: maps QNames to configured endpoints.
- `SoapActionEndpointMapping`: maps SOAPAction to configured endpoints.

`@EnableWs`/annotation-driven infrastructure registers annotation mappings per Spring-WS defaults. Never assume a custom mapping automatically takes the same precedence as default mappings; verify ordering and real requests. [Spring-WS Reference 4.1.4 — Endpoint mappings](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) · [EndpointMapping API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointMapping.html)

### 2.1. QName, not prefix, determines the payload root

Two requests with identical QNames:

~~~xml
<a:GetOrderRequest xmlns:a="urn:example:orders:v1">
    <a:orderId>O-100</a:orderId>
</a:GetOrderRequest>
~~~

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>O-100</ord:orderId>
</ord:GetOrderRequest>
~~~

Changing prefixes does not change namespace URI or local name. Same local name with a different URI is a different message:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v2">
    <ord:orderId>O-100</ord:orderId>
</ord:GetOrderRequest>
~~~

Tests must use exact namespace URIs and include negative cases for wrong namespaces, rather than merely matching the string `GetOrderRequest`.

### 2.2. Endpoint methods via @PayloadRoot

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public OrderEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return service.find(request.getOrderId());
    }
}
~~~

Spring-WS selects the method by matching `@PayloadRoot` against the payload root QName. `@RequestPayload` binds the parameter from the SOAP Body; `@ResponsePayload` marks the return value as the response payload. Request/response classes are JAXB/OXM models generated or configured by the project. [PayloadRoot API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/annotation/PayloadRoot.html)

### 2.3. SOAPAction mapping

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.server.endpoint.annotation.SoapAction;

@Endpoint
public class LegacyOrderEndpoint {
    private final OrderService orderService;

    public LegacyOrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @SoapAction("urn:example:orders:action:GetOrder")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return orderService.find(request.getOrderId());
    }
}
~~~

When the contract requires `SOAPAction`, test the exact value, missing action, and mismatched action. In SOAP 1.1, `SOAPAction` is usually an HTTP header; SOAP 1.2 uses an `action` parameter in `Content-Type` per binding. Do not treat raw HTTP headers and QNames as the same mechanism.

### 2.4. Mapping conflicts

When two mappings can both match a request:

- Verify the `order` of each mapping.
- Confirm which mapping actually gets picked first.
- Test requests with conflicting QName and `SOAPAction`.
- Avoid using `defaultEndpoint` to mask routing mistakes.
- Assert the intended endpoint is called once and others are not called.

An endpoint mapping can return `null` when it does not match; `MessageDispatcher` queries the next mapping. Dispatch fails only when no mapping resolves an endpoint. [EndpointMapping API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointMapping.html)

## 3. EndpointInterceptor: request, response, and Fault lifecycles

`EndpointInterceptor` is the workflow interface for adding pre/post-processing without duplicating code across endpoints:

- `handleRequest(MessageContext, Object)`: runs before the adapter. Returns `true` to continue; `false` to short-circuit the invocation chain.
- `handleResponse(MessageContext, Object)`: processes the response after the endpoint executes.
- `handleFault(MessageContext, Object)`: handles the SOAP Fault path.
- `afterCompletion(MessageContext, Object, Exception)`: cleanup after the chain finishes.

`handleResponse` runs only if the corresponding `handleRequest` completed successfully. Response/Fault post-processing executes in reverse request order. If `handleRequest` returns `false`, the endpoint is never invoked. [EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html)

### 3.1. Interceptor example

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public class CorrelationInterceptor implements EndpointInterceptor {
    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        // Read/validate correlation header and sanitize characters/length.
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context, Object endpoint) {
        // Attach correlation response header if required by contract.
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context, Object endpoint) {
        // Record sanitized fault category; do not inject stack traces.
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        // Clean up ThreadLocal/resources if allocated.
    }
}
~~~

If using `ThreadLocal`, cleanup in `afterCompletion` is mandatory and must be tested under thread-pool reuse. Never retain `MessageContext` or request data in singleton interceptor fields after a request finishes.

### 3.2. Testing request blocking before the endpoint

An interceptor can reject a request by populating a response/Fault and returning `false`:

~~~java
public class PartnerGuardInterceptor implements EndpointInterceptor {
    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        if (!hasTrustedPartnerHeader(context)) {
            addClientFault(context, "Partner is not authorized");
            return false;
        }
        return true;
    }

    // Implement remaining lifecycle methods per policy.
}
~~~

This is pseudocode: `hasTrustedPartnerHeader` and `addClientFault` are application helpers to implement with the proper SOAP APIs. Tests must assert the response is the expected Fault and verify the mocked domain service is never called. Checking only for a Fault does not prove the endpoint was blocked prior to side effects.

### 3.3. Ordering multiple interceptors

~~~text
1. CorrelationInterceptor
2. SecurityValidationInterceptor
3. PayloadValidationInterceptor
4. AuditInterceptor
5. Endpoint
~~~

The request phase executes in registration order. Response/Fault phases unwind in reverse chain order per the Spring-WS lifecycle. This sample order is illustrative, not a universal security configuration; WS-Security interceptors must match policy and be verified with real signed messages.

Test ordering using probe interceptors recording events to an isolated list:

~~~text
correlation.request
security.request
audit.request
...
audit.response
security.response
correlation.response
~~~

Do not rely on framework log text to prove ordering; record events and assert the exact sequence. When a Fault occurs, test the fault path sequence separately since `handleResponse` does not substitute for `handleFault`.

## 4. Endpoint signature contract: method parameters and return values

`DefaultMethodEndpointAdapter` supports multiple parameter types. Method signatures form part of the server contract implementation: if XML/headers fail to bind to parameters, the adapter fails before the business method runs.

### 4.1. Common binding types

| Message source | Parameter type | Annotation |
| --- | --- | --- |
| SOAP Body | `Source`/`DOMSource`/`SAXSource`/`StreamSource` | `@RequestPayload` |
| SOAP Body | W3C DOM `Element` | `@RequestPayload` |
| SOAP Body | JAXB `@XmlRootElement` object/`JAXBElement` | `@RequestPayload` |
| SOAP Body | Spring OXM supported type | `@RequestPayload` |
| SOAP Body | XPath scalar/`Node`/`NodeList` | `@XPathParam` |
| SOAP Header | `SoapHeader` | `SoapHeader` parameter binds entire header |
| SOAP Header | `SoapHeaderElement`/`List<SoapHeaderElement>` | `@SoapHeader` with header element QName |
| Message-level | `MessageContext` | No `@RequestPayload` needed |
| Full SOAP message | `SoapMessage`/`SoapEnvelope`/`SoapBody` | Per supported method argument resolver |

Exact support depends on classpath and adapter/unmarshaller configuration. Check endpoint handling methods and `DefaultMethodEndpointAdapter` for your project's version. [Spring-WS Reference 4.1.4 — Endpoint handling methods](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)

### 4.2. JAXB payload and SOAP Header in the same method

~~~java
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class SecureOrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public SecureOrderEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            SoapHeader soapHeader) {
        // Read headers via SoapHeader API.
        return service.find(request.getOrderId());
    }
}
~~~

JAXB payload and SOAP header are two distinct binding sources. A `SoapHeader` parameter receives the entire SOAP Header; if you only need a single header element, use `SoapHeaderElement` with `@SoapHeader` by QName. Tests must supply valid Body and Header QNames, cover missing/wrong-namespace Headers, and verify whether headers are optional or required.

Example binding a specific Header element:

~~~java
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request,
        @SoapHeader("{urn:example:headers:v1}PartnerContext")
        SoapHeaderElement partnerContext) {
    String partnerId = partnerContext.getText();
    return service.findForPartner(request.getOrderId(), partnerId);
}
~~~

This shows the method signature/body pattern. The QName in the annotation uses `{namespace-uri}localPart`; the resolver locates that exact header element. If the header can repeat, bind it as `List<SoapHeaderElement>` and verify cardinality per contract.

### 4.3. @XPathParam and @Namespace

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.Namespace;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.XPathParam;

@Endpoint
public class LightweightOrderEndpoint {
    private final OrderService orderService;

    public LightweightOrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(localPart = "GetOrderRequest",
                 namespace = "urn:example:orders:v1")
    @Namespace(prefix = "o", uri = "urn:example:orders:v1")
    public GetOrderResponse getOrder(
            @XPathParam("/o:GetOrderRequest/o:orderId") String orderId) {
        return orderService.find(orderId);
    }
}
~~~

`@XPathParam` resolves values via XPath; XPath prefixes must be bound to namespace URIs with `@Namespace` at the method, class, or package level. Tests should verify changing prefixes with an unchanged namespace URI yields identical results. `@PayloadRoot` routes by payload QName independently of the XPath expression.

### 4.4. Return types and one-way behavior

- `@ResponsePayload` on the return value indicates the object/`Source` becomes the SOAP Body payload.
- A `void` method or absent response payload can represent a one-way operation returning no body by design.
- `SoapMessage`/`MessageContext` enables message-level control while shifting serialization/header responsibility onto the endpoint.
- Exceptions can be mapped to SOAP Faults via `EndpointExceptionResolver`.

Never infer WSDL MEP from a single `void` method alone: cross-check WSDL bindings, SOAP HTTP behavior, and endpoint adapters. Test one-way and request-response operations per contract.

## 5. Signature errors to catch

| Error | Consequence | Test |
| --- | --- | --- |
| Missing `@RequestPayload` on JAXB/DOM arg | Adapter fails to bind as intended | Application context + request integration test |
| JAXB class lacks root element / wrong `JAXBElement` mapping | Unmarshalling or argument resolution fails | Test generated bindings with XML fixtures |
| Unsupported payload parameter / ambiguous resolver | Invocation setup fails | Assert context startup or dispatch failure |
| `@PayloadRoot` wrong namespace/localPart | Method not found | Negative QName test |
| Wrong `@SoapAction` or missing `SOAPAction` | Mapping fails to match | Test SOAP 1.1/1.2 bindings |
| Header parameter lacks matching annotation/resolver | Header fails to bind | Valid/absent/wrong-QName tests |
| Undeclared XPath prefix | XPath fails to match/resolve | Prefix and namespace tests |
| Unsupported return type for adapter | Response fails to serialize | Response mapping integration test |
| Missing `@ResponsePayload` on return payload | Response body violates contract | Assert response QName/contents |
| Exception not mapped by resolver | Generic SOAP Fault / wrong code | Fault mapping tests |
| Ambiguous overloaded method mappings | Dispatch/startup failure | Context load + request routing test |

Do not check context startup alone. Some binding errors surface only when the endpoint adapter resolves method arguments for a concrete message; send fixtures through `MessageDispatcher`.

## 6. MockWebServiceClient: server-side integration tests

`MockWebServiceClient` resides in `org.springframework.ws.test.server`. It creates SOAP request messages, dispatches them through `WebServiceMessageReceiver`/`MessageDispatcher` in a Spring-WS application context, and verifies responses with `ResponseMatcher`. It is the primary tool for testing mappings, interceptors, and the endpoint pipeline without opening an HTTP socket. [MockWebServiceClient API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/MockWebServiceClient.html)

### 6.1. Creating the client and sending payloads

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;
import javax.xml.transform.Source;

class OrderEndpointIntegrationTest {
    private final MockWebServiceClient client;

    OrderEndpointIntegrationTest(ApplicationContext applicationContext) {
        this.client = MockWebServiceClient.createClient(applicationContext);
    }

    void returnsOrder() throws Exception {
        Source request = new StringSource("""
            <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
                <ord:orderId>O-100</ord:orderId>
            </ord:GetOrderRequest>
            """);
        Source response = new StringSource("""
            <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
                <ord:orderId>O-100</ord:orderId>
                <ord:status>READY</ord:status>
            </ord:GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
                .andExpect(payload(response));
    }
}
~~~

This is an illustrative JUnit/TestNG skeleton; context bootstrapping depends on your test framework. `MockWebServiceClient.createClient(ApplicationContext)` uses the receiver/message factory from the context if present, otherwise creating defaults per API. In real tests, use the `MessageDispatcherServlet` context containing endpoints, mappings, adapters, interceptors, and exception resolvers.

### 6.2. Verifying responses with matchers

You can chain `andExpect(...)`. Built-in matchers live in `ResponseMatchers`; custom `ResponseMatcher` implementations can inspect request/response, SOAP version/header/Fault, or specialized properties. When comparing payloads, match XML by namespace and structure rather than serialized strings when prefixes/whitespace are not part of the contract.

### 6.3. Testing SOAP Faults

~~~java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

client.sendRequest(withPayload(invalidRequest))
        .andExpect(clientOrSenderFault());
// verify(orderService, never()).createOrder(any());
~~~

`clientOrSenderFault()` fits client/sender-class faults; choose the matching matcher for server/receiver Faults or write a custom matcher to assert fault codes and details. Never check HTTP 500 instead of a SOAP Fault: the mock server performs no real HTTP exchange.

### 6.4. Testing SOAP Headers

When an endpoint method binds a SOAP Header, the request fixture must build a real envelope/header. `withPayload(...)` focuses on the payload and is usually insufficient to prove header binding. Use a custom `RequestCreator` with the message factory or your version's envelope creator to add SOAP Headers, then assert the endpoint receives the expected header QName and value.

## 7. Testing interceptors across their lifecycle

Build a test probe interceptor that appends events to a dedicated list:

| Test | Setup | Assertion |
| --- | --- | --- |
| Request order | Two or three interceptors | `handleRequest` runs in registration order |
| Response order | Request completes the chain | `handleResponse` runs in reverse order |
| Blocking | First interceptor returns `false` | Endpoint is never called |
| Request exception | Interceptor throws exception | Endpoint not called; resolver path executes |
| Endpoint exception | Endpoint throws | Fault path executes; verify `handleFault` |
| Cleanup | Success and fault requests | `afterCompletion` cleans up properly |
| Mapping scope | Requests to mapping A and B | Interceptor runs only on configured chain |
| Concurrent requests | Parallel requests | No mixed state or correlation IDs |

### 7.1. Probe interceptor

~~~java
import java.util.List;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public class RecordingInterceptor implements EndpointInterceptor {
    private final String name;
    private final List<String> events;

    public RecordingInterceptor(String name, List<String> events) {
        this.name = name;
        this.events = events;
    }

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        events.add(name + ".request");
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context, Object endpoint) {
        events.add(name + ".response");
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context, Object endpoint) {
        events.add(name + ".fault");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        events.add(name + ".complete");
    }
}
~~~

In tests, keep `events` non-static and unshared across parallel runs. Register two probes, send a SOAP request via `MockWebServiceClient`, and assert the event order. When an error occurs mid-chain, do not assume subsequent interceptors ran.

### 7.2. Mapping scope and SmartEndpointInterceptor

`SmartEndpointInterceptor` lets you decide whether an interceptor applies to a specific message or endpoint. Implementations like `PayloadRootSmartSoapEndpointInterceptor` or `SoapActionSmartEndpointInterceptor` fit cases where security or auditing applies only to specific namespaces or actions. Test both positive and negative scope:

- QName V1: interceptor is invoked.
- QName V2: not invoked if policy only covers V1.
- Different `SOAPAction`: skipped if action is out of scope.
- Default endpoint: verify interceptor scope explicitly so security is not accidentally bypassed.

Never use `SmartEndpointInterceptor` as a substitute for authorization policy; matching a routing condition does not prove the caller is authorized to execute the operation.

## 8. Testing WS-Security and interceptor ordering

If an endpoint uses `Wss4jSecurityInterceptor`, testing that `@Endpoint` returns the expected output is not enough. Test that:

1. Valid messages with `UsernameToken`/Signature/Encryption are accepted.
2. Missing or invalid Security Headers are rejected before the endpoint runs.
3. Signature validation runs before business logic.
4. Signed Body/Headers cover the exact data consumed.
5. SOAP Faults on validation failure match the SOAP version.
6. No alternate mapping bypasses the interceptor.

### 8.1. Negative test: missing security header

~~~java
String requestXml = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>O-100</ord:orderId>
    </ord:GetOrderRequest>
    """;

client.sendRequest(withPayload(new StringSource(requestXml)))
        .andExpect(clientOrSenderFault());
~~~

This snippet builds only the Body and intentionally omits `wsse:Security`, suited for testing required security when inbound validation is active. Pair it with `verify(orderService, never()).find(...)`. Note that if the request fails to match an endpoint mapping, the Fault may come from dispatch rather than WSS4J; a positive control must prove the same QName/route reaches the endpoint when a valid security header is present.

### 8.2. Positive test with a real signed SOAP message

Never create an empty `wsse:Security` element and call it a protected request. Positive integration tests require a client signing the message with a test keystore/private key:

~~~text
Test SOAP sender:
  WebServiceTemplate + WSS4J outbound signature
  test private key + signer certificate

Spring-WS server context:
  same endpoint mapping + Wss4jSecurityInterceptor
  validationSignatureCrypto trusts the test signer

Assertions:
  valid signature -> endpoint called exactly once
  modified Body/signature -> SOAP Fault, endpoint not called
~~~

Response and Fault tests must verify signed parts and trusted identity, not merely the presence of `ds:Signature`.

### 8.3. Message protection ordering

If an interceptor mutates the SOAP payload after signature verification, the business data consumed may differ from what was signed. Tamper tests and probe ordering must prove the verified payload is what gets consumed, and outbound signatures apply to the final response.

TLS/mTLS and WS-Security are independent layers. `MockWebServiceClient` does not open TLS sockets; test trust, hostnames, and mTLS with an embedded HTTPS server or dedicated staging tests.

## 9. Payload validation and endpoint mapping

`PayloadValidatingInterceptor` validates requests and responses against a schema. When registering it, specify:

- Schema used per version/namespace.
- Whether validation runs before or after transformations or other interceptors.
- Proper `validateRequest`/`validateResponse` flags.
- Fault path on invalid XML.
- Zero domain invocations when request validation fails.

Systems serving multiple versions may require per-version mappings or scoped interceptors. Never register a single global schema validator assuming every payload follows the same XSD.

### 9.1. Contract tests by namespace and SOAP version

| Case | Request | Expected outcome |
| --- | --- | --- |
| V1 valid | V1 QName, V1 XSD | V1 endpoint / compatibility chain |
| V2 valid | V2 QName, V2 XSD | V2 endpoint |
| Wrong namespace | Right local name, wrong URI | Not misrouted |
| Unknown operation | Unregistered QName/action | Dispatch Fault |
| Wrong `SOAPAction` | Valid payload, wrong action | Mapping/Fault per contract |
| SOAP 1.1 | SOAP 1.1 Envelope | SOAP 1.1 semantics |
| SOAP 1.2 | SOAP 1.2 Envelope | SOAP 1.2 semantics or clear rejection |
| Malformed XML | Unparseable | Parser/transport error; endpoint not called |
| XSD violation | Parseable XML violating contract | Validation Fault, no side effects |

`MockWebServiceClient` exercises message-level behavior, while HTTP `Content-Type`, wire `SOAPAction` headers, and servlet paths must be tested at the HTTP integration layer.

## 10. Exception resolvers and the Fault contract

`EndpointExceptionResolver` converts server-processing exceptions into SOAP Faults. Tests must distinguish:

- Validation/input faults: invalid request.
- Security faults: failed WS-Security or authentication.
- Authorization faults: valid identity lacking permissions.
- Business faults: domain rejection per contract.
- Receiver/server faults: internal or dependency failures.

Never expose stack traces, SQL, keystore aliases, or secret data inside Fault details. Verify SOAP 1.1 `faultcode`/`faultstring` and SOAP 1.2 `Code`/`Reason`/`Detail` if the server supports both versions.

### 10.1. Testing zero side effects on Faults

~~~text
Given: mocked endpoint service + transaction-aware repository test
When: invalid SOAP message is sent through MockWebServiceClient
Then:
  expected Fault is returned
  service method is never invoked
  repository writes = 0
  no outbox/event is emitted
~~~

For request validation and security failures, domain logic must not run. For business faults raised after endpoint execution, transaction semantics depend on design; do not assume rollback if the operation intentionally persists an audit or rejection record.

## 11. Test fixtures and avoiding false positives

Mistakes that produce false-positive passes:

1. Wrong QName causes endpoint lookup to fail; test sees any Fault and assumes the interceptor blocked it.
2. Mismatched `SOAPAction` routes the request to a different mapping.
3. Interceptor is not registered on the mapping chain.
4. Mocked domain service is not the bean actually injected into the endpoint.
5. `@Endpoint` is excluded from component scan while tests call its Java method directly.
6. SOAP 1.1/1.2 mismatch causes parser failure before interceptors run.
7. Overly broad Fault matcher fails to assert fault code or detail.
8. Test checks only HTTP 500 without reading the SOAP Fault.

### 11.1. Positive controls and negative variants

| Positive control | Negative variant |
| --- | --- |
| Valid QName, endpoint invoked | Wrong QName URI |
| Valid `SOAPAction` | Wrong/missing `SOAPAction` |
| Valid Security Header/Signature | Missing header / broken signature |
| Schema-valid payload | Wrong datatype/cardinality |
| Valid Header | Missing header / wrong namespace |
| Valid JAXB response | Unserializable endpoint return type |

Change only one condition at a time. Assert the response, endpoint identity, service invocation count, and interceptor event trace.

### 11.2. Source-of-truth fixture layout for endpoint signatures

~~~text
src/test/resources/soap/
  v1/
    get-order-valid.xml
    get-order-missing-id.xml
    get-order-wrong-namespace.xml
    get-order-missing-header.xml
  v2/
    get-order-valid.xml
    get-order-unknown-status.xml
  fault/
    sender-fault.xml
    receiver-fault.xml
~~~

This folder/file layout is illustrative. Fixtures should represent real SOAP Bodies/Headers cross-checked against XSD/WSDL. Do not generate all request fixtures from the same JAXB classes under test, since a single model defect would corrupt both producer tests and expected fixtures identically.

## 12. When is an embedded HTTP server needed?

`MockWebServiceClient` tests dispatching and the Spring-WS message pipeline; it does not test:

- HTTP route/context path in a servlet container.
- Wire `Content-Type` and `SOAPAction` headers.
- HTTP authentication, TLS/mTLS, and reverse proxies.
- Connection errors/timeouts and HTTP status codes.
- Container filters or compression if configured.

Use an embedded servlet container or dedicated test environment for these transport contracts. Send real SOAP bytes and HTTP headers, assert response `Content-Type` and status, and parse the SOAP envelope/Fault.

### 12.1. Test boundaries

| What to test | Right tool |
| --- | --- |
| Endpoints, interceptors, mappings | `MockWebServiceClient` |
| Client template request XML | `MockWebServiceServer` |
| JAXB/XSD binding | Marshal/unmarshal/schema tests |
| HTTP `SOAPAction`/`Content-Type`/path | Embedded HTTP server |
| TLS/mTLS/certificate chains | Embedded HTTPS test setup |
| WS-Security signatures/encryption | WSS4J test keys + SOAP integration |
| Reverse proxy headers | Staging/contract topology tests |

Never use a mock message context to claim TLS or proxy behavior has been verified.

## 13. Concurrency, state, and transactions in server tests

Spring endpoints and interceptors are typically singleton beans. Therefore:

- Never store request-specific mutable state in endpoint or interceptor fields.
- `MessageContext` lives only for a single exchange.
- `ThreadLocal` values must be cleaned up across success, Fault, and exception paths.
- Test concurrent requests to catch state leaks or correlation mix-ups.
- Clarify transaction boundaries: interceptors before the endpoint may run outside the transaction; post-processing may run after the service transaction commits depending on proxies/lifecycle.
- If an interceptor emits events, use an outbox/transaction strategy; never assume an interceptor Fault rolls back already committed side effects.

Concurrency tests can use executors/latches with bounded request counts, a service stub with barriers, and per-request-ID assertions. Avoid static event lists that cause flakiness under parallel execution.

## 14. Comprehensive server test matrix

| ID | Scenario | Outcome to prove |
| --- | --- | --- |
| MAP-01 | Valid V1 QName | Routes to V1 handler |
| MAP-02 | Valid V2 QName | Routes to V2 handler |
| MAP-03 | Wrong namespace, same `localPart` | Not misrouted |
| MAP-04 | Valid/invalid `SOAPAction` | Action mapping behaves accurately |
| MAP-05 | Conflicting QName/`SOAPAction` | Clear conflict policy; no arbitrary endpoint |
| INT-01 | Interceptor request order | Follows chain registration order |
| INT-02 | Response reverse order | Unwinds in reverse order |
| INT-03 | Interceptor returns `false` | Endpoint never runs |
| INT-04 | Interceptor request throws | Endpoint skipped; resolver path runs |
| INT-05 | Endpoint throws | Fault chain and cleanup execute |
| INT-06 | Mapping scope | Interceptor runs only on targeted endpoints |
| SIG-01 | JAXB `@RequestPayload` | DTO binds properly |
| SIG-02 | SOAP Header parameter | Header QName/value binds properly |
| SIG-03 | `@XPathParam` | Namespace binding works |
| SIG-04 | Unsupported signature/return | Clear dispatch/adapter failure |
| SEC-01 | Missing WS-Security | Fault, zero domain invocations |
| SEC-02 | Valid signature | Endpoint called exactly once |
| SEC-03 | Tampered signature | Fault, zero side effects |
| VAL-01 | XSD valid | Endpoint proceeds |
| VAL-02 | XSD invalid | Validation Fault, zero side effects |
| FAULT-01 | Business Fault | Right SOAP fault code/detail |
| FAULT-02 | Server exception | Generic receiver Fault, no leaks |
| SOAP-01 | SOAP 1.1 | Contract behavior accurate |
| SOAP-02 | SOAP 1.2 | Contract behavior accurate or clearly rejected |
| HTTP-01 | Wrong `Content-Type`/`SOAPAction` | Proper transport/binding response |
| HTTP-02 | TLS/mTLS | Embedded HTTPS validation |
| CONC-01 | Concurrent requests | Zero state/context leakage |

## 15. Hands-on exercises

1. Build V1/V2 endpoints with the same `localPart` and different namespaces; send requests with varying prefixes and valid vs unknown URIs.
2. Create a `@SoapAction` method; test valid, wrong, and missing `SOAPAction`; compare SOAP 1.1 and 1.2 behavior.
3. Register two `RecordingInterceptor`s, assert forward request and reverse response order, then throw from the endpoint to verify the fault path.
4. Build a partner guard interceptor returning `false` when a Header is missing; assert the Fault and that the service method is never invoked.
5. Write a method combining JAXB `@RequestPayload`, `SoapHeader`, and `@XPathParam`; test changing prefixes and namespaces.
6. Have an endpoint return an object unsupported by the adapter; inspect the response serialization error and resulting Fault.
7. Send valid signed and tampered requests; verify valid calls the service while invalid returns a Fault with no side effects.
8. Send well-formed XML violating the XSD; confirm the validation interceptor blocks the endpoint.
9. Trigger business Faults and receiver Faults for SOAP 1.1/1.2; assert code/reason/detail and zero leaked stack traces.
10. Register an interceptor scoped only to the V1 namespace; test V1 and V2 requests to verify scoping.
11. Start an embedded server on a random port; send real HTTP SOAP requests with varying `Content-Type` and `SOAPAction` headers.
12. Send concurrent requests with distinct correlation IDs; verify headers, principals, `MessageContext`, and event traces never bleed across requests.

## 16. Endpoint and test suite review checklist

| Group | Acceptance criteria |
| --- | --- |
| **Mapping** | QName/SOAPAction/path mappings explicit with negative tests |
| **Precedence** | Mapping order/default endpoint never masks routing errors |
| **Interceptor registration** | Chains bound to the right mapping/endpoint scope |
| **Lifecycle** | Request, response, Fault, and `afterCompletion` tested separately |
| **Blocking** | `handleRequest=false` genuinely prevents endpoint invocation |
| **Signature** | `RequestPayload`, `SoapHeader`, `XPathParam`, and return types match adapter |
| **JAXB/OXM** | Generated models/unmarshaller configured and tested with XML fixtures |
| **SOAP version** | SOAP 1.1/1.2 behaviors documented and tested |
| **Security** | WS-Security validation runs before business logic; signed parts cover used data |
| **Validation** | XSD source/target match mapping and validation scope |
| **Fault handling** | Fault code/detail match contract with zero internal leaks |
| **Side effects** | Invalid/security failures never call domain logic or commit changes |
| **Test realism** | `MockWebServiceClient` for message pipeline; embedded HTTP/TLS for transport |
| **Concurrency** | Singleton endpoints/interceptors hold no mutable request state |
| **Observability** | Correlation/mapping/endpoint/error categories logged safely |
| **Fixtures** | XML fixtures independent of DTOs, namespace-aware, versioned per contract |

## 17. References

- [Spring Web Services Reference 4.1.4 — Endpoint mappings](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `EndpointMapping`, `EndpointInvocationChain`, `@PayloadRoot`, `@SoapAction`, and interceptor chains.
- [Spring-WS Reference 4.1.4 — Server-side Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `MockWebServiceClient`, `RequestCreators`, `ResponseMatchers`, and integration tests.
- [MockWebServiceClient API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/MockWebServiceClient.html): creating clients from `ApplicationContext` or receiver/message factory.
- [EndpointInterceptor API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html): request/response/Fault/`afterCompletion` lifecycle.
- [EndpointMapping API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointMapping.html): endpoint selection and invocation chains.
- [PayloadRoot API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/annotation/PayloadRoot.html): QName-based method mapping.
- [W3C SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): Envelope, Header, Body, processing model, and Fault.

**Conclusion:** Spring-WS server testing must verify the entire dispatch path, not just direct endpoint method calls. `EndpointMapping` selects the handler and interceptor chain; interceptors follow a deterministic request/response/Fault lifecycle; `EndpointAdapter` binds method signatures from payloads, SOAP Headers, or XPath. `MockWebServiceClient` is the core tool for testing the message pipeline, while embedded HTTP/TLS tests remain essential for transport behavior. When a suite covers positive and negative cases for QNames, `SOAPAction`, interceptor ordering/blocking, JAXB/header binding, WS-Security, XSD, and Faults, teams catch misrouted endpoints, missing interceptors, and signature contract drift early—before partner integration.
