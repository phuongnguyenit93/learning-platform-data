# Matrix of SOAP 1.1, SOAP 1.2, Content-Type, and Action

When integrating SOAP between a Spring-WS client and server, the XML Body may be valid yet the request still gets rejected due to the wrong SOAP version, HTTP `Content-Type`, or action metadata. Failures can occur before the endpoint is ever invoked—at the HTTP message converter, SOAP message factory, dispatcher, or endpoint mapping.

Integration testing must simultaneously verify **SOAP Envelope version**, **HTTP media type**, **SOAP 1.1 `SOAPAction` header**, **SOAP 1.2 `action` media-type parameter**, and **WS-Addressing Action** if the application enables WS-Addressing. All of these values can participate in operation routing, yet they belong to different protocol layers.

In the **SPRING_WEB_SERVICES** module, this matrix helps verify interoperability between Spring-WS clients/servers and partner SOAP stacks. Messages must be verified on the real HTTP wire, not only by checking JAXB objects or calling endpoints directly.

> **Principle:** SOAP 1.1 typically uses HTTP `Content-Type: text/xml` together with HTTP `SOAPAction`; SOAP 1.2 uses `application/soap+xml`, where `action` can be expressed as a media-type parameter. WS-Addressing Action is a separate SOAP Header. Do not interchange these three types of action metadata.

## 1. Three Layers to Distinguish

| Layer | SOAP 1.1 | SOAP 1.2 | Meaning |
| --- | --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` | Determines the SOAP version |
| HTTP Content-Type | `text/xml` | `application/soap+xml` | SOAP formatting over HTTP |
| HTTP action metadata | `SOAPAction` header | `action` parameter in `Content-Type` when used | Action per HTTP binding |
| WS-Addressing Action | SOAP Header `wsa:Action` if enabled | SOAP Header `wsa:Action` if enabled | Action at the WS-Addressing layer |

The SOAP version is determined by the Envelope namespace and binding, not merely by inspecting `Content-Type`. The layers must be consistent. A `Content-Type` stating SOAP 1.1 while the Body uses a SOAP 1.2 Envelope is a version mismatch that can be rejected before endpoint mapping.

## 2. SOAP 1.1: text/xml and SOAPAction

SOAP 1.1 over HTTP typically looks like:

```http
POST /services/orders HTTP/1.1
Host: soap.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.test/orders/GetOrder"
Content-Length: ...

<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.test/orders/v1">
  <soap:Header/>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Points to verify:
- Media type is `text/xml`; charset must match the actual byte encoding.
- `SOAPAction` is a separate HTTP header, not an XML element inside the Envelope.
- The action URI must match the WSDL binding/client/server configuration.
- The SOAP 1.1 HTTP binding defines the `SOAPAction` header; many stacks require the header to be present, even when its value is empty per the contract.
- Do not arbitrarily add or remove quotes; verify the exact header syntax that the stack emits and accepts.

An empty action value has the form `SOAPAction: ""`. Empty, missing, and specific URI are three distinct scenarios that must be differentiated.

### Testing SOAPAction

Verify that the client emits the exact `SOAPAction` per the WSDL binding; the URI is not mis-encoded; empty action is handled per the contract; unknown action does not misroute to another operation; and a valid request body with the wrong `SOAPAction` does not silently dispatch to another operation if action is a mapping criterion.

## 3. SOAP 1.2: application/soap+xml and the action Parameter

SOAP 1.2 over HTTP uses the media type `application/soap+xml`:

```http
POST /services/orders HTTP/1.1
Host: soap.example.test
Content-Type: application/soap+xml; charset=utf-8;
              action="https://example.test/orders/GetOrder"

<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="https://example.test/orders/v1">
  <env:Header/>
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Points to verify:
- Media type is `application/soap+xml`.
- `action` is a `Content-Type` parameter, not the HTTP `SOAPAction` header.
- The `action` parameter may be absent under the SOAP 1.2 HTTP binding; if the contract/client stack requires emitting it, the URI must be exact.
- Do not assume SOAP 1.1 `SOAPAction` and SOAP 1.2 `action` parameter behave identically across all servers/libraries.
- Parsers must handle `Content-Type` parameters independent of order and distinguish `charset` from `action`.

Actual Spring-WS behavior also depends on the message factory, HTTP sender/receiver, and endpoint mapping. Wire-level tests should capture the full `Content-Type` and SOAP Envelope namespace.

## 4. WS-Addressing Action Is a SOAP Header

WS-Addressing defines Action inside the SOAP Header, typically using namespace `http://www.w3.org/2005/08/addressing`:

```xml
<soap:Header
    xmlns:soap="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Action>https://example.test/orders/GetOrder</wsa:Action>
  <wsa:MessageID>urn:uuid:8c7d5d30-3b71-4cf6-a1f6-22d157acd251</wsa:MessageID>
</soap:Header>
```

WS-Addressing Action is not synonymous with HTTP `SOAPAction`, the SOAP 1.2 `action` parameter, or the SOAP Body root QName. The same URI may be used across all three layers, but that is a contract-level mapping, not an automatic rule. If a binding/profile mandates a specific relationship, test against the exact WSDL/policy.

| Metadata | Location | Consumer |
| --- | --- | --- |
| `SOAPAction` | HTTP header | SOAP 1.1 HTTP binding |
| `action` parameter | HTTP `Content-Type` parameter | SOAP 1.2 HTTP binding |
| `wsa:Action` | SOAP Header | WS-Addressing processing |
| Body QName | SOAP Body | Payload-based endpoint mapping |

## 5. Two SOAP Envelope Namespaces Cannot Be Mixed

SOAP 1.1:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Header/>
  <soap:Body>
    <m:GetOrderRequest xmlns:m="https://example.test/orders/v1"/>
  </soap:Body>
</soap:Envelope>
```

SOAP 1.2:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope">
  <env:Header/>
  <env:Body>
    <m:GetOrderRequest xmlns:m="https://example.test/orders/v1"/>
  </env:Body>
</env:Envelope>
```

The prefix `soap` or `env` does not determine the version; the namespace URI determines it. A server using a SOAP 1.1 message factory should not be expected to process a SOAP 1.2 Envelope simply because the Body QName matches.

If the application supports both versions, configure the appropriate message factory/transport and test each version separately. Do not claim dual-version support just because a test for one version passes.

## 6. Valid and Invalid Matrix

| Envelope | Content-Type | Action Metadata | Expected Outcome |
| --- | --- | --- | --- |
| SOAP 1.1 | `text/xml` | Valid `SOAPAction` | Valid request |
| SOAP 1.1 | `text/xml` | Empty `SOAPAction` if allowed by contract | Valid empty-action policy |
| SOAP 1.2 | `application/soap+xml` | Valid `action` or absent if permitted | Valid request |
| SOAP 1.1 | `application/soap+xml` | `action` parameter | Version/media mismatch, rejected per policy |
| SOAP 1.2 | `text/xml` | `SOAPAction` | Version/media mismatch, rejected per policy |
| SOAP 1.1 | `text/xml` | `SOAPAction` for wrong operation | Reject/Fault, no misrouting |
| SOAP 1.2 | `application/soap+xml` | Wrong `action` | Reject/Fault per policy |
| SOAP 1.2 | `application/soap+xml` | `SOAPAction` present but missing `action` parameter | Do not assume `SOAPAction` substitutes |
| Any | Missing/unsupported `Content-Type` | Any | HTTP/message parsing failure |
| Any | Valid media type, wrong Envelope namespace | Any | Version mismatch |

Exact status/Fault behavior depends on the SOAP binding, Spring-WS version, message factory, and exception resolver. Tests should assert the chosen behavior rather than forcing one generic status code across all implementations.

## 7. Charset and Encoding: Headers Must Match Bytes

`Content-Type` may declare a charset, and the XML declaration may also specify an encoding. Tests should not merely inspect a Java string before sending; they must verify the actual bytes on HTTP.

Scenarios:
- UTF-8 header and UTF-8 payload bytes: valid round-trip.
- Header declares UTF-8 while bytes use another charset: receiver may misparse or reject.
- XML declaration conflicts with HTTP charset: verify parser behavior and policy.
- Non-ASCII characters in names/notes: test round-trip to catch mojibake.
- `Content-Type` missing charset: verify default/actual encoding.
- Unsupported charset: client/server reports a clear error.

Do not verify encoding using a string before serialization. Capture HTTP bytes/headers at the integration boundary and re-parse the response.

## 8. Message Factory and Spring-WS Version

Spring-WS recognizes the SOAP version via the message factory/configuration. Items to verify:
- Whether a SOAP 1.1 or 1.2 factory/`soapVersion` is selected.
- HTTP sender/receiver selects the matching media type.
- Servlet/message dispatcher accepts the right `Content-Type`.
- Which SOAP version the WSDL binding advertises.
- `WebServiceTemplate` uses the matching message factory.
- Tests use the exact production factory configuration.
- If dual-version is supported, routing/factory resolution is unambiguous.

SOAP 1.2 example with SAAJ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
class Soap12MessageConfiguration {
    @Bean
    SaajSoapMessageFactory soap12MessageFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_12);
        return factory;
    }
}
```

Check the classes/packages and SAAJ provider for your version. If the application has auto-configuration or a custom factory bean, test that exact bean instead of instantiating a different factory just to make tests pass.

## 9. Testing Client Wire Format with HTTP Integration

`MockWebServiceServer` is useful for testing requests/messages and client behavior at the Spring-WS abstraction level. To prove actual HTTP headers, send requests through an embedded server or an HTTP test endpoint capable of capturing raw requests.

Record:
- HTTP method and request URI.
- `Content-Type` media type.
- `charset`/`action` parameters.
- `SOAPAction` header presence/value.
- SOAP Envelope namespace.
- WS-Addressing Action if enabled.
- Response status, `Content-Type`, and Envelope version.
- Payload parsed correctly.

A mock matcher at the message layer does not prove that the reverse proxy, servlet container, and HTTP transport emit headers on the wire as in production. An integration path through the real HTTP stack is required.

## 10. SOAP Client: Checking Content-Type and Action

A client typically invokes operations via `WebServiceTemplate`. The message factory and sender determine the wire representation. Tests should build the client with the production template, send a request to a mock or embedded HTTP server, capture headers/raw bytes, compare `Content-Type`/action against the binding, parse the Envelope namespace/Body QName, return a version-matched response/Fault, and assert unmarshalling/error handling.

If the client supports multiple SOAP versions, create separate fixtures for each version. Do not just change headers on the same XML payload; change the Envelope namespace and message factory accordingly.

## 11. SOAP Responses and Faults by Version

| Property | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | SOAP 1.1 URI | SOAP 1.2 URI |
| HTTP Content-Type | `text/xml` | `application/soap+xml` |
| Fault element | `soap:Fault` in 1.1 structure | `env:Fault` in 1.2 structure |
| Fault code | `faultcode` | `Code/Value` and `Subcode` |
| Reason/detail | `faultstring`, `detail` | `Reason/Text`, `Detail` |

A SOAP 1.2 Fault is not merely a namespace prefix swap from SOAP 1.1; the child structure differs. Client tests must verify the SOAP version, Fault code/reason/detail, and how the exception resolver maps to a client exception.

The HTTP status of a Fault must be tested against the supported SOAP binding/server configuration. Do not hardcode 500 for every case without checking version/profile; nor treat HTTP 200 as proof that a response is not a Fault if a profile allows Faults in another form.

## 12. Action and Endpoint Mapping

Spring-WS can route by payload root, `SOAPAction`, or WS-Addressing Action depending on mapping/configuration:

| Mechanism | What to Verify |
| --- | --- |
| `@PayloadRoot` | Namespace URI and `localPart` |
| `@SoapAction` | Action URI per `SOAPAction` mapping |
| `@Action` | WS-Addressing Action if enabled |
| Custom `EndpointMapping` | Priority, fallback, and route coverage |

Do not assume HTTP `SOAPAction` automatically generates a WS-Addressing Action. Do not assume the Body QName compensates for a wrong action if the mapping prioritizes action. Use the application's real dispatcher/configuration in tests.

## 13. Dual-Version Support and Version Mismatch

A server may support only SOAP 1.1, only SOAP 1.2, both via explicit factory/config, or expose two separate bindings/ports in the WSDL.

If both are supported, verify:
- The WSDL publishes the right binding for each version.
- The client selects the right port/binding.
- Both media types are accepted per policy.
- The Envelope namespace matches `Content-Type`.
- Action mapping is not mixed up between bindings.
- Fault responses match the request version.
- Security interceptors work on both message types.
- Requests with the wrong version do not route via an uncontrolled fallback.

## 14. Security and Action Routing

The Action URI is routing metadata, **not a credential**. Do not use action to authenticate callers or authorize operations. A caller can set any action value; the server must still verify authentication/authorization and the payload.

Verify that action cannot bypass HTTP Security; WS-Addressing Action is signed in the SOAP Header if required by the integrity policy; the HTTP `SOAPAction` header sits outside the Envelope so it is not protected by XML Signature; unknown actions do not leak stack traces; and duplicate/conflicting HTTP headers are handled per policy. If integrity of HTTP metadata is required, evaluate TLS or appropriate transport protection.

## 15. Organizing the Test Matrix by Dimensions

| Dimension | Values |
| --- | --- |
| SOAP version | 1.1 / 1.2 |
| Content-Type | `text/xml` / `application/soap+xml` / unsupported |
| Action location | `SOAPAction` / media-type `action` / `wsa:Action` / none |
| Action value | Expected / empty / unknown / mismatch |
| Envelope namespace | 1.1 / 1.2 / wrong |
| Charset | UTF-8 / supported alternative / unsupported / mismatch |
| Body QName | Expected / unknown / wrong namespace |
| Fault | Success / Sender-Client / Receiver-Server |
| Transport | HTTP / HTTPS / proxy |
| Client stack | Spring-WS version / partner fixture |

You do not need to run the entire Cartesian product if many combinations are meaningless; you can use pairwise coverage plus explicit negative cases. However, you must have positive cases for every supported version and test high-risk mismatches.

## 16. Separate Test Fixtures per Version

```text
src/test/resources/soap/
  soap11/
    get-order-request.xml
    get-order-response.xml
    get-order-fault.xml
  soap12/
    get-order-request.xml
    get-order-response.xml
    get-order-fault.xml
  invalid/
    soap11-envelope-with-soap12-content-type.txt
    soap12-envelope-with-soap11-content-type.txt
    unknown-action.txt
```

Separate fixtures make SOAP version review clear and prevent tests from swapping headers while forgetting the Envelope. Each fixture should document its purpose, expected status/message result, and WSDL/contract version.

## 17. SOAP 1.1 Wire Test

```http
POST /ws/orders HTTP/1.1
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.test/orders/GetOrder"

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="https://example.test/orders/v1">
  <soap:Body>
    <ord:GetOrderRequest><ord:orderId>42</ord:orderId></ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Verify that the server accepts the exact version/action and returns a SOAP 1.1 response `Content-Type`. Add negative fixtures for missing header, unknown action, and wrong Envelope namespace. Expected status/Fault depends on the HTTP binding/application mapping; write assertions according to the chosen behavior.

## 18. SOAP 1.2 Wire Test

```http
POST /ws/orders HTTP/1.1
Content-Type: application/soap+xml; charset=utf-8;
              action="https://example.test/orders/GetOrder"

<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:ord="https://example.test/orders/v1">
  <env:Body>
    <ord:GetOrderRequest><ord:orderId>42</ord:orderId></ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Verify the `action` parameter if the binding uses it; the response must use a SOAP 1.2 Envelope/`Content-Type` and a 1.2 Fault structure. Negative cases include 1.1 content type, `SOAPAction`-only, wrong action, and a SOAP 1.1 Envelope.

## 19. Content Negotiation Does Not Automatically Switch SOAP Version

HTTP `Accept` describes the response media types the client can accept; request `Content-Type` describes the body being sent. Changing `Accept` from `text/xml` to `application/soap+xml` does not automatically convert the SOAP Envelope or binding.

Verify that request `Content-Type` matches the bytes; `Accept` matches the response version; the server does not silently convert the Envelope; unsupported media types have defined behavior; proxies do not rewrite/drop `Content-Type`; and charsets are not altered erroneously.

## 20. Spring-WS Server Integration Tests

To test the server at the HTTP boundary:
1. Start the application and test HTTP server.
2. Send raw SOAP 1.1/1.2 to the exact servlet mapping.
3. Capture status, `Content-Type`, and body.
4. Check Envelope namespace and response payload.
5. Check action mapping to the right endpoint.
6. Send mismatched/unknown actions and confirm the wrong business service is not called.
7. Send malformed/unsupported content types and confirm errors occur before the endpoint.
8. Test HTTP security/filters along the real server path.

`MockWebServiceClient` tests message processing but is insufficient to verify HTTP headers/wire transport. `MockWebServiceServer` tests client exchanges but does not prove the server servlet handles headers as in production.

## 21. Diagnosing Content-Type and Action Issues

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| HTTP 415 | Unsupported `Content-Type` | Media type, factory, proxy |
| XML parse/version fault | Envelope namespace mismatch | SOAP version/message factory |
| Client calls wrong operation | Action mapping drift | WSDL binding/endpoint mapping |
| Body QName matches but no match | Action mapping takes priority | `PayloadRoot`/`SoapAction`/`Action` |
| SOAP 1.2 treated as SOAP 1.1 | Wrong client factory/sender | `Content-Type` and Envelope bytes |
| Missing `SOAPAction` | HTTP sender config | Capture raw headers |
| `action` parameter lost after gateway | Proxy rewrite | Compare before/after proxy |
| `wsa:Action` differs from HTTP action | Two-layer mapping unclear | Contract/policy |
| Charset garbles non-ASCII characters | Header/bytes/XML declaration mismatch | Capture bytes/decode |
| Fault parse fails | Response version/content type mismatch | Fault namespace/structure |
| Local passes, partner fails | Partner stack/profile differs | Raw request/response |
| Duplicate action header | Proxy/client sends multiple values | HTTP parser/policy |

Procedure:
1. Safely capture the raw HTTP request/response, redacting credentials.
2. Read the method, URI, and full `Content-Type`.
3. Check the Envelope namespace from the body bytes.
4. Check `SOAPAction` or the `action` parameter per version.
5. Check `wsa:Action` separately inside the SOAP Header.
6. Compare the action against the WSDL binding and endpoint mapping.
7. Determine whether the failure is in the HTTP parser, message factory, or mapping.
8. Check response `Content-Type`, Envelope, and Fault.
9. Compare the direct path vs. through the proxy if applicable.
10. Create a regression fixture for the failing combination.

## 22. Matrix of 40 Test Cases for SOAP Version, Content-Type, and Action

| ID | Scenario | Result to Verify |
| --- | --- | --- |
| A01 | SOAP 1.1 + `text/xml` + valid `SOAPAction` | Dispatches to right operation |
| A02 | SOAP 1.1 + empty `SOAPAction` per contract | Empty-action behavior right |
| A03 | SOAP 1.1 missing `SOAPAction` | Rejected or per profile |
| A04 | SOAP 1.1 + unknown `SOAPAction` | Does not misroute |
| A05 | SOAP 1.1 + `SOAPAction` of another operation | Mapping mismatch detected |
| A06 | SOAP 1.2 + `application/soap+xml` | Parses SOAP 1.2 |
| A07 | SOAP 1.2 + valid `action` parameter | Action mapping right |
| A08 | SOAP 1.2 without `action` parameter | Valid behavior when optional |
| A09 | SOAP 1.2 + unknown `action` | Reject/Fault per policy |
| A10 | SOAP 1.2 + `SOAPAction`, missing `action` parameter | Does not assume substitution |
| A11 | SOAP 1.1 Envelope + `application/soap+xml` | Version/media mismatch rejected |
| A12 | SOAP 1.2 Envelope + `text/xml` | Version/media mismatch rejected |
| A13 | `Content-Type` 1.1, Envelope 1.2 | Factory handles mismatch properly |
| A14 | `Content-Type` 1.2, Envelope 1.1 | Factory handles mismatch properly |
| A15 | Unsupported `Content-Type` | Proper HTTP/message error |
| A16 | Missing `Content-Type` | Clear reject/default behavior |
| A17 | `Content-Type` parameters reordered | Parser is order-independent |
| A18 | UTF-8 header and bytes | Accurate round-trip |
| A19 | Charset header mismatches bytes | Clear reject/behavior |
| A20 | XML declaration mismatches HTTP charset | No mojibake |
| A21 | Non-ASCII/Unicode payload | Proper marshal/unmarshal |
| A22 | SOAP 1.1 response `Content-Type` | Client receives `text/xml` |
| A23 | SOAP 1.2 response `Content-Type` | Client receives `application/soap+xml` |
| A24 | SOAP 1.1 Fault | Parses `faultcode`/`faultstring`/`detail` |
| A25 | SOAP 1.2 Fault | Parses `Code`/`Reason`/`Detail` |
| A26 | Fault HTTP status | Consistent with binding/policy |
| A27 | Valid `wsa:Action` | Valid WS-A mapping |
| A28 | `wsa:Action` differs from `SOAPAction` | Clear two-layer mapping |
| A29 | Missing required `wsa:Action` | Proper Reject/Fault |
| A30 | Valid action but wrong Body QName | Does not misdispatch |
| A31 | Valid `SOAPAction` but wrong WS-A | Does not confuse metadata |
| A32 | Two action URIs with same value | Both layers processed independently |
| A33 | SOAP 1.1-only server receives SOAP 1.2 | Clear rejection |
| A34 | Dual-version endpoint | Both versions work properly |
| A35 | SOAP through reverse proxy | Headers not rewritten |
| A36 | SOAP over HTTPS | Headers/body preserved |
| A37 | WSDL binding snapshot | Version/action accurate |
| A38 | Unsupported action | Zero business side effects |
| A39 | Duplicate/conflicting action headers | Handled clearly by parser/policy |
| A40 | Java and partner stacks | Proper interoperability |

Negative cases must assert both status/Fault and side effects: a request with the wrong version/action must never invoke another operation.

## 23. Exercise: Partner Sends Wrong Action

**Context:** The Orders server publishes SOAP 1.1 and 1.2 bindings. A partner sends a SOAP 1.1 Envelope with `Content-Type: application/soap+xml`; the Body QName is `GetOrderRequest`, yet HTTP `SOAPAction` is `CancelOrder`. Another client uses SOAP 1.2 with the right media type, yet `wsa:Action` differs from the URI in the `action` parameter.

**Requirement:** Classify the errors by layer and design tests.

**Solution Approach:**
1. The first request has a version/media mismatch; verify the parser/factory rejects it before the endpoint.
2. `SOAPAction` also points to a different operation than the Body QName; if the message were parsed, mapping must reject/route per contract and never mistakenly invoke `CancelOrder`.
3. The second request has differing SOAP 1.2 `action` and WS-Addressing Action; check whether the WSDL/policy specifies a mapping rule.
4. If the profile requires the two actions to match, reject the mismatch. If the two layers are independent, test the published semantics.
5. Capture raw HTTP headers/bytes.
6. Assert the business service is not invoked for mismatches.
7. Create positive SOAP 1.1/1.2 fixtures.
8. Check response version, `Content-Type`, and Fault structure.
9. Run tests through the reverse proxy if production uses a proxy.
10. Record regression cases and partner interoperability results.

**Passing Criteria:** Media type, Envelope version, and action metadata are verified against the binding; mismatches do not invoke the wrong operation; client/server handle responses/Faults in the matching SOAP version.

## 24. Release Checklist for the SOAP 1.1/1.2 Matrix

1. **Document the SOAP version/binding** of each endpoint and WSDL port.
2. **SOAP 1.1 uses `text/xml`** and checks `SOAPAction` per binding.
3. **SOAP 1.2 uses `application/soap+xml`** and checks the `action` parameter if used by the contract.
4. **Verify the Envelope namespace**, not relying on prefixes or Body QNames.
5. **Separate `SOAPAction`, media-type `action`, and `wsa:Action`** in code/logs/tests.
6. **Do not assume the three action URIs are always equal**; document the mapping.
7. **Check empty/missing/unknown actions** per profile.
8. **Test mismatches** between `Content-Type` and Envelope.
9. **Check consistency across charset header, XML declaration, and bytes**.
10. **Test responses and SOAP Faults** in the matching version.
11. **Verify endpoint mapping** does not misdispatch when action and Body QName conflict.
12. **Use HTTP wire integration** to capture headers and bytes.
13. **Use `MockWebServiceClient`/`MockWebServiceServer`** within message-level boundaries.
14. **Verify the WSDL binding** publishes the right version/action.
15. **Test WS-Addressing** separately when enabled.
16. **Check WSS signed parts** if action headers require integrity.
17. **Never use action to authenticate callers**.
18. **Test reverse proxies/gateways** do not rewrite/drop `Content-Type`/action.
19. **Check HTTPS/TLS** at the integration layer.
20. **Pin Spring-WS/SAAJ/JDK versions** and message factory configuration.
21. **Test Java and partner stacks** against the contract.
22. **Assert zero business side effects** when version/action is invalid.
23. **Document expected HTTP status/Fault policy**, avoiding assumptions.
24. **Store fixtures and the test matrix** alongside the contract version.

**Conclusion:** SOAP interoperability depends on more than the XML Body. SOAP 1.1 and SOAP 1.2 have different Envelope namespaces and HTTP media types; action also lives in different places: SOAP 1.1 uses the `SOAPAction` header, SOAP 1.2 has the `action` parameter inside `application/soap+xml`, and WS-Addressing Action sits inside the SOAP Header. Spring-WS clients/servers must use the matching message factory and binding, while testing positive/negative combinations at the HTTP wire boundary. When version, `Content-Type`, action, and Body QName are verified together, the system catches partner, proxy, or configuration mismatches early without misdispatching operations.
