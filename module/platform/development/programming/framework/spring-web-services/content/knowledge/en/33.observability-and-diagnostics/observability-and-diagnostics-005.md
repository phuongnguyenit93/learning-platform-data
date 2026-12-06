# Endpoint Not Found: Checking URL, QName, Mapping, and Action

## 1. Understanding "Endpoint Not Found" Errors

In the **SPRING_WEB_SERVICES** module, SOAP services are developed **contract-first**: WSDL describes operations and bindings, XSD defines payloads, JAXB/OXM maps XML to Java objects, and Spring-WS selects an endpoint to process the request. When a client calls the right server but Spring-WS cannot find a matching endpoint, the request may end with errors such as *No endpoint mapping found*, *No endpoint found*, HTTP 404/500, or a SOAP Fault depending on where the failure occurs and how exception resolvers are configured.

Do not rush to edit `@PayloadRoot` or change URLs by guesswork. Diagnostics should follow the proper order:

1. Did the HTTP request reach the right host, port, context path, and servlet mapping?
2. Did `MessageDispatcherServlet` receive the SOAP message?
3. Were the SOAP version and Envelope accepted by the message factory?
4. Does the root element inside the SOAP Body have the right **QName** (namespace URI + local name)?
5. Does the endpoint mapping use `@PayloadRoot`, SOAPAction, WS-Addressing Action, or another mapping?
6. Is there an endpoint bean and an adapter supporting the corresponding method signature?
7. Did the client send the action/headers matching the WSDL binding?

These questions distinguish errors across HTTP routing, message parsing, endpoint mapping, and endpoint invocation. An HTTP 404 usually only indicates the path was not routed; an endpoint mapping error usually indicates the SOAP request went further but failed to match a mapping. Inspect actual logs and responses to pinpoint the failing layer.

### Learning Objectives

After this lesson in the **Observability and Diagnostics** chapter, you will be able to:

- Distinguish URL/servlet mapping from Spring-WS endpoint mapping.
- Read the QName of a SOAP Body root element and identify namespace mismatches.
- Inspect `@PayloadRoot`, `@SoapAction`, and other endpoint mapping types.
- Distinguish SOAP 1.1 SOAPAction from WS-Addressing Action.
- Cross-reference WSDL bindings/operations with actual requests.
- Inspect endpoint beans, adapters, and method signatures.
- Use logs, breakpoints, `MockWebServiceClient`, and HTTP integration tests to find the exact failure point.
- Write regression tests proving requests route to the expected endpoint.

## 2. Routing Flow from HTTP to Endpoint Method

Spring-WS does not route requests based solely on URL. The URL brings the HTTP request to the servlet; once the SOAP message is read, `MessageDispatcher` uses endpoint mappings to locate an endpoint. Mappings may evaluate payload root QName, SOAPAction, WS-Addressing Action, or other criteria.

~~~mermaid
flowchart TD
    A["SOAP client"] --> B["HTTP host / port / context path"]
    B --> C["Servlet mapping: /ws/*"]
    C -->|No match| D["HTTP 404 or servlet/container error"]
    C -->|Match| E["MessageDispatcherServlet"]
    E --> F["SOAP parsing / MessageFactory"]
    F -->|Parse / SOAP version error| G["Protocol or SOAP Fault"]
    F -->|Valid message| H["MessageDispatcher"]
    H --> I["EndpointMapping"]
    I --> J{"Matching criteria"}
    J -->|PayloadRoot QName| K["Namespace URI + local name"]
    J -->|SOAPAction| L["SOAPAction value"]
    J -->|WS-Addressing| M["wsa:Action URI"]
    K --> N["Selected endpoint"]
    L --> N
    M --> N
    J -->|No mapping| O["No endpoint / EndpointNotFound"]
    N --> P["EndpointAdapter"]
    P --> Q["Endpoint method"]
    Q --> R["SOAP response or Fault"]
~~~

### 2.1. Four Non-Interchangeable Address/Identifier Layers

| Value | Example | Role |
| --- | --- | --- |
| HTTP URL/path | `https://api.example.com/app/ws` | Delivers the request to the servlet/container. |
| Payload root QName | `{https://example.com/orders/v1}GetOrderRequest` | Identifies the payload operation with `PayloadRootAnnotationMethodEndpointMapping`. |
| SOAPAction | `https://example.com/orders/GetOrder` | Action in SOAP 1.1 HTTP binding; can be used by `SoapActionAnnotationMethodEndpointMapping`. |
| WS-Addressing Action | `https://example.com/orders/GetOrder` | Value in the `wsa:Action` Header; can be used by WS-Addressing endpoint mapping. |

The URIs in the examples are illustrative. A WSDL may specify different action URIs, or an operation may not use a separate action mapping. Never infer payload QNames from URLs or assume SOAPAction always equals WS-Addressing Action.

### 2.2. Right URL Does Not Guarantee Right Endpoint

Multiple operations often share a single servlet endpoint:

~~~text
/ws
  ├── GetOrderRequest
  ├── CancelOrderRequest
  └── SubmitOrderRequest
~~~

HTTP routing only brings the request to `/ws`. Spring-WS then selects the method via mapping. If `GetOrderRequest` has the wrong namespace, the server still receives the right URL yet cannot find an endpoint method.

Conversely, the QName might be right while the URL points to the wrong servlet or application. Therefore, verify both the URL and the mapping.

## 3. Step 1 — Verify URL and Servlet Mapping

### 3.1. Check Host, Port, Context Path, and Servlet Path

An endpoint might be deployed at:

~~~text
https://orders.example.com/integration/ws
~~~

Here, the host is `orders.example.com`; the context path is `/integration`; the servlet mapping is `/ws/*`. The URL the client calls must combine the right context path and servlet mapping. If the application's context path changes during deployment, hard-coded URLs in clients can become invalid.

Check the actual endpoint URI used by the client; the application's context path; which URL pattern `MessageDispatcherServlet` is registered under; whether reverse proxy/ingress rewrites paths or adds prefixes; whether the HTTP method is POST; and whether host/port point to the right service/version.

### 3.2. Configuring Servlet Mapping

With explicit servlet registration in Spring Boot:

~~~java
@Bean
ServletRegistrationBean<MessageDispatcherServlet> messageDispatcherServlet(
        ApplicationContext applicationContext) {
    MessageDispatcherServlet servlet =
        new MessageDispatcherServlet();
    servlet.setApplicationContext(applicationContext);
    servlet.setTransformWsdlLocations(true);

    ServletRegistrationBean<MessageDispatcherServlet> registration =
        new ServletRegistrationBean<>(servlet, "/ws/*");
    registration.setName("spring-ws");
    return registration;
}
~~~

This is one configuration pattern; if using Spring Boot auto-configuration or another servlet setup, avoid registering duplicate servlets. `transformWsdlLocations` adjusts addresses in WSDLs to match the request/deployment context in supported setups; it does not fix QNames or endpoint mappings.

### 3.3. Distinguishing HTTP 404 from an Endpoint Mapping Miss

| Symptom | Likely Cause | Check Step |
| --- | --- | --- |
| HTTP 404 from ingress | Host/path does not exist at proxy | Proxy routes, upstreams, and rewrite rules |
| HTTP 404 from servlet container | Missing servlet mapping or wrong context path | Servlet registration and deployment path |
| HTTP 405 | HTTP method unsupported by route | Request method, SOAP binding |
| HTTP 415 | Incompatible Content-Type/media type | SOAP 1.1 `text/xml`, SOAP 1.2 media type per binding |
| SOAP Fault or HTTP 500 after servlet receives message | Parsing, mapping, interceptor, endpoint, or exception resolution | Application logs and dispatcher trace |
| No endpoint mapping found | No mapping selected an endpoint for the message | QName, SOAPAction, WS-Addressing, and mapping registrations |

Response statuses can vary depending on container, proxy, and exception resolver. Use response bodies, server logs, and request traces as evidence rather than relying solely on HTTP status codes.

## 4. Step 2 — Inspect the SOAP Envelope and Identify the Payload Root QName

### 4.1. QName Consists of Namespace URI and Local Name

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1001</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

The root QName is:

~~~text
{https://example.com/orders/v1}GetOrderRequest
~~~

The prefix `ord` is not an identifier. Namespace URI and local name together define the QName. Changing the prefix from `ord` to `o` while keeping the same namespace URI does not change the QName.

### 4.2. Common Namespace Mistakes

**Wrong namespace URI:**

~~~xml
<!-- Client sends -->
<ord:GetOrderRequest
    xmlns:ord="https://example.com/order/v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

~~~xml
<!-- Endpoint expects -->
<ord:GetOrderRequest
    xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

The difference between `order/v1` and `orders/v1` produces two distinct QNames despite identical local names.

**Element without a namespace:**

~~~xml
<GetOrderRequest>
    <orderId>ORD-1001</orderId>
</GetOrderRequest>
~~~

If the endpoint expects the root element to belong to `https://example.com/orders/v1`, the XML above will not match.

**Default namespace applies only to elements, not automatically to unprefixed attributes:**

~~~xml
<GetOrderRequest
    xmlns="https://example.com/orders/v1"
    version="1">
    <orderId>ORD-1001</orderId>
</GetOrderRequest>
~~~

Root and child elements belong to the default namespace; the unprefixed `version` attribute does not belong to that namespace. This usually does not affect root mapping, but can affect XSD validation or attribute processing.

### 4.3. Using @PayloadRoot

~~~java
@Endpoint
public class OrderEndpoint {
    private static final String NAMESPACE =
        "https://example.com/orders/v1";

    private final OrderApplicationService orderService;

    public OrderEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(
        namespace = NAMESPACE,
        localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return orderService.getOrder(request.getOrderId());
    }
}
~~~

`PayloadRootAnnotationMethodEndpointMapping` uses the payload's root QName to locate the method. Compare the namespace with the URI on the SOAP Body root; check case sensitivity of `localPart`; verify the annotation is on a Spring-managed endpoint method; and verify the method is in a component-scanned `@Endpoint` bean.

Do not use the namespace of child `orderId` or the SOAP Envelope namespace in place of the application payload namespace.

## 5. Step 3 — Inspect Registered Endpoint Mappings

### 5.1. PayloadRootAnnotationMethodEndpointMapping

~~~java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "CancelOrderRequest")
@ResponsePayload
public CancelOrderResponse cancel(
        @RequestPayload CancelOrderRequest request) {
    // ...
}
~~~

This mapping is suitable when each operation has a uniquely named request root element defined in XSD.

### 5.2. SoapActionAnnotationMethodEndpointMapping

~~~java
@SoapAction("https://example.com/orders/GetOrder")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // ...
}
~~~

Use this mapping only when the corresponding endpoint mapping is registered and the client actually sends `SOAPAction` per the binding. `@SoapAction` has no effect if the corresponding mapping bean is not created in the application.

### 5.3. WS-Addressing Action Mapping

WS-Addressing uses the `wsa:Action` Header inside the SOAP Envelope. This is different from HTTP `SOAPAction`. The service may use `AnnotationActionEndpointMapping` or the corresponding WS-Addressing mapping for your Spring-WS version.

~~~xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Action>
        https://example.com/orders/GetOrder
    </wsa:Action>
</soap:Header>
~~~

If the service uses WS-Addressing, verify the namespace version; the Action URI; whether the Header is actually serialized; whether the endpoint mapping is registered; and whether the Action matches the operation in WSDL/WS-Addressing policy.

Do not add a `wsa:Action` Header just to work around a `@PayloadRoot` failure if the service does not use WS-Addressing.

### 5.4. URI Mapping or Custom Endpoint Mapping

Spring-WS allows custom `EndpointMapping` implementations. With a custom mapping, endpoint selection can depend on URI, Headers, tenant metadata, or application rules. When diagnosing, identify which mappings are actually registered and their order/priority.

If multiple mappings can match, endpoint selection depends on mapping order and implementation. Avoid configuring two ambiguous mappings that both claim to handle the same request.

| Mapping | Primary Criterion | Data to Inspect |
| --- | --- | --- |
| Payload root | Body root QName | Namespace URI + local part |
| SOAPAction | SOAPAction value | HTTP header or SOAP message action |
| WS-Addressing | `wsa:Action` | SOAP Header and Action URI |
| Custom mapping | Application logic | Code, priority, and request metadata |

## 6. SOAPAction and WS-Addressing Action Are Not the Same

### 6.1. SOAP 1.1 SOAPAction

~~~http
POST /ws HTTP/1.1
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.com/orders/GetOrder"
~~~

The `SOAPAction` value is specified by the WSDL binding/operation. Depending on the binding, it may be a URI, an empty string, or another convention; never infer it from the Java method name.

### 6.2. SOAP 1.2 action Parameter

SOAP 1.2 typically uses `application/soap+xml`, and the action may be expressed as a media-type parameter:

~~~http
Content-Type: application/soap+xml; charset=utf-8; action="https://example.com/orders/GetOrder"
~~~

Do not blindly send a SOAP 1.1 `SOAPAction` header to every SOAP 1.2 endpoint. Check the binding and HTTP sender/client implementation.

### 6.3. WS-Addressing Action

WS-Addressing Action is the SOAP Header element `wsa:Action`, not the HTTP `SOAPAction` header. An integration can use both HTTP binding action and WS-Addressing, but they must follow the contract/policy. The two values may be related or identical, yet are not automatically the same field.

### 6.4. How to Compare Actions

When a request fails to map:

1. Obtain the action from the WSDL operation/binding or WS-Addressing policy;
2. Record the `SOAPAction` HTTP header or SOAP 1.2 `action` parameter;
3. Read `wsa:Action` in the SOAP Header if using WS-Addressing;
4. Compare with the mapping annotation/configuration;
5. Check quotes, whitespace, trailing slashes, version suffixes, and case of the URI string.

Action URIs are usually compared as strings by the mapping/framework. Do not normalize or strip path segments on your own unless the contract permits it.

## 7. Step 4 — Check the Endpoint Bean and Endpoint Adapter

### 7.1. Was the Endpoint Bean Discovered by Spring?

A method annotated with `@PayloadRoot` in a class not managed by Spring will not be discovered by endpoint mappings.

Verify that the class has `@Endpoint` or an appropriate bean definition; its package is included in component scanning; profiles/conditions did not prevent bean creation; `ApplicationContext` has the right configuration; and no bean was unexpectedly replaced by a test/mock profile.

### 7.2. Does EndpointAdapter Support the Method Signature?

Once a mapping selects an endpoint method, Spring-WS needs an `EndpointAdapter` that supports invoking the method and handling its parameter/return types. For annotated endpoints, applications typically use `DefaultMethodEndpointAdapter` with argument resolvers and return value handlers.

If the mapping found the endpoint but the adapter does not support the signature, the error differs from "no endpoint mapping found". Check:

- `@RequestPayload` and `@ResponsePayload` annotations are placed properly where needed;
- JAXB marshaller/unmarshaller or message converters are configured;
- The request Java type matches the XSD/JAXB model;
- The return type has a suitable handler;
- There are no conflicting annotations/parameter mappings.

### 7.3. Mapping Miss vs. Adapter Failure

| Stage | Common Error | Where to Check |
| --- | --- | --- |
| Endpoint mapping | No matching endpoint | QName/action/mapping registry |
| Endpoint adapter | No adapter supports endpoint method | Adapter and method signature |
| Argument resolution | Cannot convert request into parameter | JAXB/OXM/message converters |
| Endpoint invocation | Exception inside method | Business logs/exception resolver |
| Return value handling | Cannot serialize response | Marshaller/return handler/schema |

Do not tweak QNames when logs show the endpoint was already selected and the failure occurred during JAXB conversion or method invocation.

## 8. Cross-Referencing WSDL and Actual Requests

### 8.1. Verify Operation, Binding, and Message

In the WSDL, check the operation name in `portType`; input/output messages and referenced elements; binding SOAP version/style/use; `soap:operation soapAction` or action per SOAP 1.2 binding; service/port address; and imported WSDL/XSD namespaces and schema locations.

An operation name does not necessarily match the local name of the request element, even though many contracts name them identically.

### 8.2. WSDL Location May Be Right While Contract Version Is Wrong

A WSDL URL may point to a different service version or a reverse proxy may cache an outdated WSDL. Verify namespace versions, imported XSDs, and the actual SOAP address used by the client.

~~~text
/orders/v1 -> namespace https://example.com/orders/v1
/orders/v2 -> namespace https://example.com/orders/v2
~~~

Do not send a v1 payload to an endpoint accepting only the v2 namespace, even if the HTTP URL remains the same. Versioning must be reflected clearly in namespace/binding/endpoint deployment.

### 8.3. Use Contract Fixtures as the Comparison Baseline

When writing tests, request fixtures should be built from versioned XSD/WSDL files. Do not simply copy XML from production logs and treat it as canonical; logs may contain invalid messages, redacted data, or requests from older client versions.

## 9. Observing and Logging to Pinpoint Where Requests Drop

### 9.1. Enable Targeted Logging

In development/integration environments, you can raise log levels for relevant Spring-WS packages:

~~~yaml
logging:
  level:
    org.springframework.ws.server.MessageDispatcher: DEBUG
    org.springframework.ws.server.endpoint.mapping: TRACE
    org.springframework.ws.server.endpoint.adapter: DEBUG
~~~

Specific logger categories and verbosity may vary by version. Do not keep `TRACE` payload logging enabled indefinitely in production because SOAP messages may contain PII, credentials, WS-Security tokens, or sensitive business data.

### 9.2. What to Record

Useful diagnostic logs/traces should include correlation ID; HTTP path/servlet mapping; SOAP version/content type; payload root QName; mapping type or selected endpoint bean/method if available; normalized/bounded action value; parse, mapping, adapter, and interceptor outcomes; Fault code/error category; and processing duration.

Avoid logging the entire SOAP Envelope. Log the QName and payload size instead of the body; if a sample is unavoidable, use synthetic data and redaction.

### 9.3. Breakpoints in the Proper Order

1. Set a breakpoint in `MessageDispatcherServlet` or servlet entry to confirm the request arrived.
2. Inspect `MessageContext`/SOAP message after parsing.
3. Inspect the payload root QName in the Body.
4. Inspect which endpoint mapping was invoked and its matching criteria.
5. Verify the selected endpoint object/method.
6. If mapping succeeded, move on to adapter, argument resolver, marshaller, and endpoint method.

Setting a breakpoint inside the business service right away can be misleading: if mapping misses, that breakpoint will never fire.

## 10. Symptom-Based Diagnostic Checklist

| Symptom | First Cause to Check | Evidence |
| --- | --- | --- |
| HTTP 404 | Host, context path, servlet mapping, proxy rewrite | Access logs, servlet registration |
| HTTP 405 | Incompatible HTTP method or binding | Request method, WSDL binding |
| HTTP 415 | Wrong Content-Type/SOAP version | Content-Type and Envelope namespace |
| SOAP parse Fault | Malformed XML or unsupported SOAP version | Message factory logs, Envelope QName |
| No endpoint mapping found | QName/action/custom mapping mismatch | Body root QName, action, and mappings |
| Changed prefix yet error persists | Namespace URI/local name may still be wrong | Expanded QName |
| `@PayloadRoot` not invoked | Endpoint bean not registered or wrong annotation | Context beans, mapping registry |
| Endpoint selected but invocation fails | Adapter/argument resolver/signature | Adapter logs, parameter types |
| Request reaches right operation then Faults | Interceptor/business exception/validation | Fault code and server stack trace |
| WSDL client calls wrong address | WSDL service/port address or proxy transform | Runtime WSDL and actual URI |
| SOAP 1.1 works, SOAP 1.2 fails | Binding, message factory, or media type/action | Envelope namespace, Content-Type |
| SOAPAction matches yet mapping fails | Service may map by payload/WS-Addressing instead | Endpoint mapping registrations |

## 11. Example: Fixing a QName Mismatch

Suppose the endpoint is:

~~~java
@Endpoint
public class CustomerEndpoint {
    @PayloadRoot(
        namespace = "https://example.com/customers/v1",
        localPart = "FindCustomerRequest")
    @ResponsePayload
    public FindCustomerResponse find(
            @RequestPayload FindCustomerRequest request) {
        // ...
    }
}
~~~

The client actually sends:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:c="https://example.com/customer/v1">
    <soap:Body>
        <c:FindCustomerRequest>
            <c:customerId>C-100</c:customerId>
        </c:FindCustomerRequest>
    </soap:Body>
</soap:Envelope>
~~~

The request's root QName is:

~~~text
{https://example.com/customer/v1}FindCustomerRequest
~~~

The endpoint expects:

~~~text
{https://example.com/customers/v1}FindCustomerRequest
~~~

The difference is between `customer` and `customers`. The proper fix is to align the client/XSD/WSDL with the agreed contract or fix the annotation if the annotation was wrong. Do not change `localPart`, the servlet URL, or `SOAPAction` if they are already correct.

## 12. Example: SOAPAction Mapping Mismatch

~~~java
@SoapAction("https://example.com/orders/GetOrder")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    // ...
}
~~~

But the HTTP request sends:

~~~http
SOAPAction: "https://example.com/orders/GetOrderV2"
~~~

If action mapping is used to select the endpoint, the two values do not match. Fix the action per the binding contract or update the mapping to the right version. If the service also has `@PayloadRoot`, do not assume `@PayloadRoot` will rescue the request: the outcome depends on the actual registered endpoint mappings and which mapping the request matches.

For SOAP 1.2, inspect the `action` parameter in `Content-Type` rather than looking only at the HTTP `SOAPAction` header. For WS-Addressing, inspect `wsa:Action` separately.

## 13. Tests to Reproduce Endpoint Mapping

### 13.1. Server-Side Test with MockWebServiceClient

`MockWebServiceClient` tests dispatcher/endpoint mappings without requiring an HTTP listener:

~~~java
@SpringJUnitConfig(OrderSoapTestConfiguration.class)
class OrderEndpointMappingTest {
    @Autowired
    ApplicationContext applicationContext;

    private MockWebServiceClient client;

    @BeforeEach
    void setUp() {
        client = MockWebServiceClient.createClient(
            applicationContext);
    }

    @Test
    void mapsGetOrderByPayloadRootQName() {
        Source request = new StringSource("""
            <ord:GetOrderRequest
                xmlns:ord="https://example.com/orders/v1">
                <ord:orderId>ORD-1001</ord:orderId>
            </ord:GetOrderRequest>
            """);

        Source expected = new StringSource("""
            <ord:GetOrderResponse
                xmlns:ord="https://example.com/orders/v1">
                <ord:orderId>ORD-1001</ord:orderId>
            </ord:GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
            .andExpect(noFault())
            .andExpect(payload(expected));
    }
}
~~~

This test requires a test context containing the endpoint, mapping, adapter, and service fixture. If you change the request namespace to another URI, the test should fail at mapping. Add negative tests for wrong root QNames to document the configuration's Fault/error behavior.

### 13.2. Client-Side Test for URI and Request Payload

`MockWebServiceServer` verifies requests sent by the client via `WebServiceTemplate`:

~~~java
mockServer.expect(connectionTo(
        "https://partner.example.com/ws"))
    .andExpect(payload(expectedRequest))
    .andRespond(withPayload(expectedResponse));

orderClient.getOrder("ORD-1001");
mockServer.verify();
~~~

This test verifies the client's outbound URL and payload, not that the real server has registered the mapping. Combining client-side and server-side tests pinpoints which side holds the contract mismatch.

### 13.3. HTTP Integration Test

When you need to verify servlet mappings, reverse proxy paths, or the `SOAPAction` HTTP header, send requests through a running server:

~~~java
ResponseEntity<String> response = restTemplate.exchange(
    baseUrl + "/ws",
    HttpMethod.POST,
    new HttpEntity<>(soapEnvelope, headers),
    String.class);
~~~

Specific assertions must match the binding, SOAP version, and error contract. This test covers the HTTP/servlet boundary that `MockWebServiceClient` does not cover.

## 14. A Concise, Repeatable Diagnostic Workflow

When receiving an "endpoint not found" ticket, collect a redacted request and proceed in order:

1. **URL:** record actual scheme/host/port/context path/servlet path.
2. **HTTP:** verify POST, Content-Type, SOAP version, and proxy rewrites.
3. **Envelope:** verify valid XML and correct SOAP Envelope namespace.
4. **Body QName:** record the namespace URI and local name of the root element.
5. **Mapping:** identify configured mapping types (`@PayloadRoot`, SOAPAction, WS-Addressing, or custom).
6. **Action:** compare the exact action source read by the mapping.
7. **Bean:** verify the `@Endpoint` bean was created in the application context.
8. **Adapter:** if mapping succeeded, check argument/return handlers and marshalling.
9. **Regression test:** write a small test for the fixed request and keep the fixture as evidence.
10. **Deploy verification:** verify WSDL/address/mapping in the target environment after deployment.

Record clear pass/fail and evidence at each step. This prevents multiple teams from simultaneously changing URLs, WSDLs, annotations, and proxies without knowing which change resolved the issue.

## 15. Prevention Checklist

### Contract and Namespace

- [ ] Version WSDLs/XSDs and namespace URIs.
- [ ] Document request/response QNames for every operation.
- [ ] Verify `elementFormDefault` and local element namespaces.
- [ ] Never treat prefixes as identifiers.
- [ ] Synchronize WSDL actions with client/server mappings.

### HTTP and Servlet

- [ ] Document endpoint URL, context path, and servlet mapping.
- [ ] Check reverse proxy/ingress rewrites.
- [ ] Use the right HTTP method and SOAP Content-Type/version.
- [ ] Ensure WSDL addresses match the environment.

### Endpoint Mapping

- [ ] `@Endpoint` beans are scanned/registered.
- [ ] `@PayloadRoot` namespace/localPart are accurate.
- [ ] If using SOAPAction/WS-Addressing, corresponding mappings are registered.
- [ ] No ambiguous mappings or unintended custom priorities.
- [ ] Adapter supports method signature, JAXB types, and return handler.

### Testing and Observability

- [ ] Server-side tests exist for each payload root QName.
- [ ] Client-side tests exist for actual URIs and payloads.
- [ ] HTTP integration tests exist when needed to verify servlet/proxy/action headers.
- [ ] Safely log QName, mapping decisions, and correlation IDs.
- [ ] Never log raw SOAP tokens, credentials, or PII by default.

## 16. Self-Check Questions

1. How do an HTTP URL and a payload root QName differ?
2. Why can a request hitting the right `/ws` URL still fail to find an endpoint?
3. What parts compose a QName?
4. Does changing an XML prefix change the QName?
5. When is `@PayloadRoot` used to select an endpoint?
6. Which endpoint mapping is required to support `@SoapAction`?
7. How does SOAP 1.1 `SOAPAction` differ from WS-Addressing `wsa:Action`?
8. Where does SOAP 1.2 typically express the action in HTTP `Content-Type`?
9. How does an endpoint mapping miss differ from an endpoint adapter failure?
10. Why might a `@PayloadRoot` method fail to appear in the mapping registry?
11. How does `MessageDispatcherServlet` mapping relate to the context path?
12. Do HTTP 404 and "No endpoint mapping found" originate from the same layer?
13. What information does a WSDL binding provide for checking actions?
14. Why should an action URI not be inferred from a Java method name?
15. Which two sides do `MockWebServiceClient` and `MockWebServiceServer` test?
16. When is an HTTP integration test needed instead of only mock client/server tests?
17. What information is safe and useful to log on a mapping miss?
18. How can you tell the request reached the adapter but failed in JAXB?

## 17. Hands-On Exercise

**Context:** You have a Spring-WS service with three operations—GetOrder, CancelOrder, and SubmitOrder—all sharing the `/ws` HTTP endpoint. Clients report intermittent successes and "endpoint not found" errors after upgrading the WSDL/XSD version.

### Part A — Map the Contract

1. List the request root QNames of the three operations.
2. List the SOAP version, Content-Type, SOAPAction, and WS-Addressing Action if applicable.
3. Cross-check WSDL service/port addresses against URLs in each environment.
4. Record the servlet context path and `MessageDispatcherServlet` mapping.

### Part B — Induce Controlled Failures

5. Change the namespace URI of `GetOrderRequest` to an older namespace.
6. Change `localPart` to `GetorderRequest` to trigger a case-sensitivity error.
7. Send an incorrect SOAP 1.1 `SOAPAction`.
8. Send an incorrect WS-Addressing `wsa:Action` while keeping the payload QName valid.
9. Call an outdated context path `/integration-old/ws`.
10. Remove or alter component scanning so the endpoint bean is not registered.

### Part C — Diagnose and Fix

11. Enable targeted mapping logs and record where each request stops.
12. Use QName (namespace URI + local part) to locate namespace mismatches.
13. Inspect the mapping registry, endpoint bean, and adapter.
14. Fix only the failing layer; do not simultaneously alter URL/QName/action without evidence.

### Part D — Regression Tests

15. Write `MockWebServiceClient` tests for each payload root QName.
16. Write `MockWebServiceServer` tests for client URIs and payloads.
17. Write HTTP integration tests for servlet paths and action headers.
18. Add negative tests for invalid root QNames/actions.
19. Verify response/error contracts for each case and record correlation IDs.
20. Re-run after deploying to an environment behind a reverse proxy to confirm actual WSDL addresses and servlet mappings.

**Acceptance criteria:** An operation -> QName -> action -> URL mapping table exists; endpoint misses are pinpointed across HTTP, parser, or mapping; tests reproduce invalid namespace/action/path cases; valid tests route to the expected endpoint method; unrelated layers remain untouched.

## 18. Official References

- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): MessageDispatcher, endpoint mappings, annotated endpoints, and MessageDispatcherServlet.
- [PayloadRootAnnotationMethodEndpointMapping API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/mapping/PayloadRootAnnotationMethodEndpointMapping.html): mapping by payload root QName.
- [SoapActionAnnotationMethodEndpointMapping API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/server/endpoint/mapping/SoapActionAnnotationMethodEndpointMapping.html): mapping by SOAPAction.
- [EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html): interceptor lifecycle after mapping selects an endpoint.
- [W3C SOAP 1.1](https://www.w3.org/TR/SOAP/): SOAP Envelope, HTTP binding, and SOAPAction.
- [W3C SOAP 1.2 Part 2](https://www.w3.org/TR/soap12-part2/): SOAP 1.2 HTTP binding and action media-type parameter.
- [W3C WS-Addressing Core](https://www.w3.org/TR/ws-addr-core/): `wsa:Action` and message addressing properties.

Javadoc links follow Spring-WS 4.1.x/4.1.4. When a project uses a different version, verify actual dependencies, endpoint mapping registrations, and SOAP bindings before applying.

## 19. Summary

**"Endpoint not found" errors must be diagnosed from the outside in:** verify host/context path/servlet mapping; parse the SOAP Envelope; read the root QName; identify whether endpoint mapping uses payload root, SOAPAction, WS-Addressing Action, or custom criteria; only then inspect endpoint beans and adapters.

URL, QName, SOAPAction, and WS-Addressing Action are identifiers at different layers. They are not interchangeable and do not always appear together. Cross-check each value against the WSDL/XSD and mapping configuration, use targeted logs/breakpoints, and write regression tests for realistic requests.

**Remember:** a request reaching the right URL does not prove Spring-WS found an endpoint. The decisive proof is that the payload/action matches a registered mapping and the expected endpoint method is selected.
