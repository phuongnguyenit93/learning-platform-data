# SOAPAction in SOAP 1.1 and the action Parameter in SOAP 1.2

## 1. The Role of Action When Sending a SOAP Message

In the SOAP protocol, the **SOAP Envelope** contains the XML message content; when SOAP travels over HTTP, HTTP headers supply additional information to the receiver. One such piece of information is the **intent of the message**, commonly referred to as the **action**.

In **SOAP 1.1**, this value sits in the HTTP request header `SOAPAction`. In **SOAP 1.2**, the equivalent mechanism is the optional `action` parameter of the `application/soap+xml` media type, placed inside the `Content-Type` HTTP header.

This is an essential topic when developing **contract-first** SOAP services with **Spring Web Services (Spring-WS)**: XSD describes XML structure, WSDL describes operations and SOAP bindings, JAXB maps data, and endpoints/clients must emit and receive protocol metadata conforming to the contract. Sending the wrong action can cause the service to fail routing, get rejected by a gateway, or fail interoperability with clients on other platforms, even when the XML inside `Body` is completely valid.

This lesson uses one illustrative operation throughout:

- **Business operation:** `GetOrder` — order lookup.
- **Published action:** `urn:example:orders:GetOrder`.
- **Request element:** `{https://example.org/orders/v1}GetOrderRequest`.
- **Illustrative endpoint URL:** `https://api.example.org/ws/orders`.

The three values—**action URI**, **XML element QName**, and **endpoint URL**—serve different roles. Even if they look similar by name, do not infer one value from another when the contract has not specified it.

### Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish how SOAP 1.1 and SOAP 1.2 transmit actions over HTTP.
2. Read the action value from a WSDL and know when an action can be empty or omitted.
3. Construct valid SOAP requests with HTTP/cURL and a Spring-WS client.
4. Distinguish the HTTP-level action from `wsa:Action` in WS-Addressing.
5. Analyze errors across gateways, endpoint mappings, SOAP versions, and interoperability tests.

## 2. SOAP 1.1: The HTTP Header `SOAPAction`

### 2.1. Location and Meaning

In the **SOAP 1.1 HTTP binding** (typically HTTP POST), the sender must include the `SOAPAction` HTTP request header. Per SOAP 1.1, the header value is a **URI-reference** hinting at the request's intent; this URI **does not need to be network-accessible**.

Illustrative HTTP headers:

```http
POST /ws/orders HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
```

The SOAP Envelope XML is placed in the **HTTP request body**, not inside `SOAPAction`. For SOAP 1.1, the commonly used media type is `text/xml`; the SOAP Envelope namespace is `http://schemas.xmlsoap.org/soap/envelope/`.

In practice, some gateways or SOAP frameworks select the operation based on `SOAPAction`. Others route by the QName of the payload inside the SOAP Body. The server's contract and policy determine which signal the receiver uses.

### 2.2. Three Values to Distinguish

The SOAP 1.1 specification distinguishes:

```http
SOAPAction: "urn:example:orders:GetOrder"
SOAPAction: ""
SOAPAction:
```

| Syntax | Semantics in SOAP 1.1 | Key Takeaway |
|---|---|---|
| `SOAPAction: "urn:example:orders:GetOrder"` | Sends a URI-reference identifying the intent | Should be copied **verbatim** from the WSDL contract |
| `SOAPAction: ""` | Quoted empty string: intent is indicated by the HTTP Request-URI | **Header is present with an empty string value** |
| `SOAPAction:` | Header is present with **no value**; provides no indication of intent | Semantically different from `SOAPAction: ""` |
| Missing `SOAPAction` header | Omits a field required by the SOAP 1.1 HTTP binding | May be rejected by strict services/gateways |

This is especially important for client-generation tools. When a SOAP 1.1 WSDL 1.1 publishes `soapAction=""`, a **WS-I Basic Profile 1.1** client sends `SOAPAction: ""` — it does not invent an action or omit the header altogether.

> **Base spec vs. interoperability rules:** SOAP 1.1 allows a header with no value, but **WS-I Basic Profile** requires the HTTP request to contain a **double-quoted** value matching `soapAction` in the WSDL if present, or `""` if the WSDL omits or leaves it empty. In enterprise integrations, prioritize the stricter rules of the applicable partner contract/profiles.

### 2.3. Action Is an Identifier, Not Necessarily a Service Endpoint URL

All of the following values can appear in SOAP 1.1 contexts:

```text
SOAPAction: "urn:example:orders:GetOrder"
SOAPAction: "https://example.org/orders/actions/GetOrder"
SOAPAction: ""
```

The URI inside the action is **not** the HTTP endpoint. Both `urn:...` and `https://...` can act as intent identifiers. Clients do not automatically send the request to the action URI; they still call the actual configured address or the one specified in the WSDL's `soap:address location`.

Action also does not carry business data. Do not pass `orderId`, passwords, tokens, or personal information by appending them to the action URI.

## 3. SOAP 1.2: The `action` Parameter of `application/soap+xml`

### 3.1. New Location in the HTTP Request

SOAP 1.2 changes how intent is represented at the HTTP layer. Instead of requiring a separate `SOAPAction` HTTP header as in SOAP 1.1, SOAP 1.2 uses the **optional `action` parameter of the `application/soap+xml` media type**:

```http
POST /ws/orders HTTP/1.1
Host: api.example.org
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:GetOrder"
```

In this example, `Content-Type` is **one** HTTP header. `charset` and `action` are **two parameters of that same media type**; `action` is not a separate HTTP header, a URL query parameter, or a child element of the SOAP Body.

SOAP 1.2 uses the envelope namespace `http://www.w3.org/2003/05/soap-envelope`. Sending `Content-Type: application/soap+xml` with a SOAP 1.1 Envelope can cause version errors or data misinterpretation.

### 3.2. Rules per RFC 3902 and SOAP 1.2

According to [RFC 3902](https://www.rfc-editor.org/rfc/rfc3902), the `action` parameter:

- Is **optional** at the media type level: a SOAP 1.2 message can be valid without `action`.
- **If present, its value must be a non-empty absolute URI-reference**, such as `urn:example:orders:GetOrder`.
- Is not a dereferenceable URL; it merely identifies intent, typically established out-of-band via a contract or integration agreement.
- Has no universal rule for automatically deriving the action from an operation name or SOAP Envelope content.
- Can assist routing or processing optimization, yet by itself is not an authentication mechanism.

Distinguishing the cases:

| SOAP 1.2 HTTP Header | Evaluation |
|---|---|
| `Content-Type: application/soap+xml; charset=utf-8` | Valid at media type level; no action |
| `Content-Type: application/soap+xml; action="urn:example:orders:GetOrder"` | Includes action as a non-empty absolute URI |
| `Content-Type: application/soap+xml; action=""` | **Invalid** under the non-empty action requirement |
| `Content-Type: application/soap+xml; action="GetOrder"` | Fails the **absolute URI** requirement |
| `Content-Type: text/xml` with a SOAP 1.2 Envelope | Wrong standard media type for SOAP 1.2/XML |

In SOAP 1.2, the fact that **action may be omitted per the RFC** does not mean every service accepts its omission. A WSDL SOAP 1.2 binding, WS-Addressing, gateway policy, or partner contract may mandate that `action` be present and match the published value. Verify the specific agreement before concluding a request is integration-valid.

### 3.3. Do Not Use SOAP 1.1 SOAPAction as SOAP 1.2's Standard Mechanism

For the SOAP 1.2 HTTP binding, the standard way to convey action is as a `Content-Type` parameter; you should not merely set:

```http
Content-Type: application/soap+xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
```

A custom server or gateway might read the extra header, but that is not the standard SOAP 1.2 mechanism. Clients should emit the exact wire format used by the binding.

## 4. Comparison Table: SOAP 1.1 vs. SOAP 1.2

| Criterion | SOAP 1.1 over HTTP | SOAP 1.2 over HTTP |
|---|---|---|
| SOAP Envelope Namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common XML Media Type | `text/xml` | `application/soap+xml` |
| Location of action | HTTP header **`SOAPAction`** | **`action`** parameter inside `Content-Type` |
| Example | `SOAPAction: "urn:example:orders:GetOrder"` | `Content-Type: application/soap+xml; action="urn:example:orders:GetOrder"` |
| Baseline requirement | SOAP 1.1 HTTP requests must include `SOAPAction` | Media type does not require `action` |
| Empty value | `SOAPAction: ""` has specific semantics | `action=""` is invalid |
| URI type | URI-reference per SOAP 1.1 | Non-empty absolute URI-reference |
| Source in WSDL | SOAP 1.1 `soap:operation@soapAction` | SOAP 1.2 binding/extension, e.g., `soap12:operation@soapAction` |
| Relation to payload | Action does not replace `Body` validation | Action does not replace `Body` validation |
| Security | Not authentication evidence | Not authentication evidence |

An easy rule to remember: **SOAP 1.1 → `SOAPAction` is a separate HTTP header; SOAP 1.2 → `action` sits inside `Content-Type`.** Presence and value constraints must be confirmed via WSDL, WS-I profiles, and deployment policies.

## 5. Example of the Same Operation Across Both SOAP Versions

To see where `action` sits, let's use a `GetOrder` request for order ID `ORD-001`. The business namespace `https://example.org/orders/v1` stays identical across both examples; only the SOAP/HTTP elements change.

### 5.1. SOAP 1.1

Sample file `get-order-soap11.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Send with cURL:

```bash
curl -i -X POST "https://api.example.org/ws/orders" \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "urn:example:orders:GetOrder"' \
  --data-binary @get-order-soap11.xml
```

`curl` must be adapted if using a shell that does not support the quoting syntax above (for example, PowerShell passes arguments under different rules). The domain `example.org` is a placeholder: use the real test URL provided by your system.

### 5.2. SOAP 1.2

Sample file `get-order-soap12.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="https://example.org/orders/v1">
  <env:Header/>
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-001</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Send with cURL:

```bash
curl -i -X POST "https://api.example.org/ws/orders" \
  -H 'Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:GetOrder"' \
  --data-binary @get-order-soap12.xml
```

If the SOAP 1.2 binding allows omitting `action`, you can try:

```bash
curl -i -X POST "https://api.example.org/ws/orders" \
  -H 'Content-Type: application/soap+xml; charset=utf-8' \
  --data-binary @get-order-soap12.xml
```

The outcome depends on the actual endpoint's policy; do not assume every server must accept this request. Likewise, do not assume a single endpoint supports both SOAP versions: the message factory, servlet, and WSDL binding configurations must match.

### 5.3. What Stays the Same vs. What Changes

```mermaid
flowchart TB
    L["Logical operation: GetOrder(ORD-001)"] --> X["Payload QName: {https://example.org/orders/v1}GetOrderRequest"]
    X --> A["SOAP 1.1 Envelope + text/xml + SOAPAction header"]
    X --> B["SOAP 1.2 Envelope + application/soap+xml; action=..."]
    A --> C["Server: decode SOAP → route → validate XSD → service"]
    B --> C
```

Here the **business payload** remains `GetOrderRequest`, while the packaging and protocol metadata change. If errors occur after switching versions, inspect **the envelope namespace, media type, action, and SOAP binding**, not just the operation name.

## 6. Reading Action from WSDL in Contract-First Design

In a contract-first architecture, client and server use the **agreed WSDL/XSD contract** as the starting point. Never guess an action from a Java method name or copy an old value from another service.

### 6.1. WSDL 1.1: `soap:operation@soapAction`

The following WSDL 1.1 snippet illustrates a SOAP 1.1 binding; this is a **fragment**, not a complete WSDL:

```xml
<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType"
              xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
              xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
              xmlns:tns="https://example.org/orders/v1">
  <soap:binding style="document"
                transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="GetOrder">
    <soap:operation
        soapAction="urn:example:orders:GetOrder"
        style="document"/>
    <wsdl:input>
      <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
      <soap:body use="literal"/>
    </wsdl:output>
  </wsdl:operation>
</wsdl:binding>
```

In this example:

- `wsdl:operation@name="GetOrder"` is the operation name in the interface.
- `soap:operation@soapAction="urn:example:orders:GetOrder"` is the action the HTTP client sends.
- `soap:binding@transport` states that SOAP runs over HTTP.
- `soap:body@use="literal"` describes the Body encoding style.
- `soap:address@location`, located in the `service/port` section of a full WSDL, determines the service invocation URL and is **not** the action URI.

If `soapAction` in WSDL 1.1 is an empty string, a WS-I Basic Profile compliant request must send `SOAPAction: ""`. If the WSDL omits this attribute, profile-compliant tooling usually sends the quoted empty string as well. Do not rewrite the action thinking "the operation name is missing."

### 6.2. WSDL 1.1 Describing SOAP 1.2

In a WSDL 1.1 using the **SOAP 1.2 Binding Extension**, you may encounter a fragment like:

```xml
<soap12:operation
    xmlns:soap12="http://schemas.xmlsoap.org/wsdl/soap12/"
    soapAction="urn:example:orders:GetOrder"
    soapActionRequired="true"/>
```

Here, `soapAction` describes **the `action` parameter of `application/soap+xml`**, not that a SOAP 1.2 client must send a separate `SOAPAction` HTTP header. The `soapActionRequired` attribute expresses the binding's requirement on sending the action; in the SOAP 1.2 Binding Extension submission for WSDL 1.1, this attribute defaults to `true` when omitted.

**Key distinction:** RFC 3902 states the media type parameter is **optional** syntactically; a specific WSDL binding can still **require** clients to send the action. Do not equate "optional in the base spec" with "not required in the active integration contract."

### 6.3. Workflow for Reading a Partner's WSDL Contract

1. Locate the `service/port` and `binding` that the client actually uses.
2. Identify SOAP 1.1 vs. 1.2 via the binding namespace, not just the WSDL filename.
3. Find the operation and `soapAction` (or equivalent attribute in the WSDL/binding version).
4. Check whether `action` is required, allowed to be empty, or governed by another profile.
5. Locate `soap:address`, request/response XSDs, SOAP Header/WS-Addressing rules, and WS-Security requirements.
6. Use that WSDL to generate or configure the client; inspect the real HTTP request before deployment.

A WSDL may cover only part of the contract; additional gateway, WS-Security, or action rules may be published via WS-Policy or integration docs. Those requirements must be reviewed alongside the WSDL.

## 7. Spring-WS: Receiving and Sending Contract-Compliant Actions

Spring-WS processes SOAP through `MessageDispatcherServlet`, `EndpointMapping` beans, and a message factory. In a contract-first application, endpoints typically receive JAXB classes generated from XSD; clients send via `WebServiceTemplate`.

### 7.1. Routing by Payload QName with `@PayloadRoot`

The clearest approach for operations with distinct request elements is:

```java
@Endpoint
public class OrdersEndpoint {
    private static final String NS =
        "https://example.org/orders/v1";

    private final OrdersService service;

    public OrdersEndpoint(OrdersService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        var order = service.findOrder(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setStatus(order.status());
        return response;
    }
}
```

This is illustrative code: `OrdersService`, `GetOrderRequest`, and `GetOrderResponse` must be defined or generated from the actual XSD; the return type of `order.status()` must match the JAXB model.

`@PayloadRoot` routes by the **QName of the root element in the SOAP Body**. This mechanism does not require `action` to act as a "method name" and **does not automatically verify whether `action` matches the WSDL**. Therefore, if partners/gateways require a consistent action, you must still test the HTTP-layer action.

### 7.2. Routing by Action with `@SoapAction`

Spring-WS also provides the `org.springframework.ws.soap.server.endpoint.annotation.SoapAction` annotation to mark a method handling a specific SOAP action via `SoapActionAnnotationMethodEndpointMapping`:

```java
@Endpoint
public class OrdersActionEndpoint {
    @SoapAction("urn:example:orders:GetOrder")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        // Look up order and build response per contract.
        return findOrderAndBuildResponse(request);
    }
}
```

This is an **illustrative alternative routing approach** to section 7.1; `findOrderAndBuildResponse` is a placeholder for application logic. Do not register two endpoints for the same operation just to try both annotations without controlling `EndpointMapping` precedence.

`@SoapAction` is primarily documented in terms of SOAP 1.1's `SOAPAction` header. When running SOAP 1.2, do not assume action-based mapping behaves identically to SOAP 1.1; verify the message factory/binding in use, how your exact framework version extracts the action, and test real requests on the wire. When the goal is simply routing by SOAP Body element, `@PayloadRoot` expresses the XML contract directly.

**Important note:** Action-based routing **does not replace** XSD validation, authentication, or authorization checks. A sender can arbitrarily change the action in an HTTP request.

### 7.3. Client: `WebServiceTemplate` and `SoapActionCallback`

When using a Spring-WS client, the action can be set via `SoapActionCallback`:

```java
String endpointUrl = "https://api.example.org/ws/orders";
String action = "urn:example:orders:GetOrder";

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-001");

Object result = webServiceTemplate.marshalSendAndReceive(
    endpointUrl,
    request,
    new SoapActionCallback(action)
);

GetOrderResponse response = (GetOrderResponse) result;
```

This example assumes `webServiceTemplate` has compatible JAXB marshaller/unmarshaller beans configured and that request/response classes are directly marshalable. If XJC generates root elements via `JAXBElement`, use `ObjectFactory` and handle the return type accordingly.

`SoapActionCallback` operates on `SoapMessage`. However, **the SOAP version is the responsibility of the message factory/binding**: the callback alone does not convert a SOAP 1.1 envelope into SOAP 1.2. When switching SOAP versions, the message factory, media type, and endpoint configuration must match; inspect a network trace to confirm the action is serialized properly.

Do not manually wrap extra double quotes in the Java string just because HTTP headers display `"urn:..."`; pass the bare URI string to the API and let the SOAP/HTTP layer serialize it for the active version. This prevents double-quoted headers.

### 7.4. Testing Both Directions and Keeping the Contract Stable

- **Server:** verify the WSDL publishes the correct action and SOAP version; endpoint mapping matches sample requests with the right action.
- **Client:** verify `WebServiceTemplate` produces the exact envelope namespace, media type, and action when sending requests.
- **Interoperability:** test with non-Spring-WS clients (such as .NET/WCF or Apache CXF), since two Spring-WS endpoints/clients might both tolerate a representation incompatible with external systems.
- **Regression:** save sample HTTP requests and re-run checks whenever changing WSDL, SOAP version, gateway, or message factory configuration.

## 8. Do Not Confuse HTTP Action with `wsa:Action` in WS-Addressing

**WS-Addressing** is a supplementary specification for describing routing metadata and message relationships in the **SOAP Header**. One key element is `wsa:Action`. It differs in **location and governing source** from `SOAPAction` / `Content-Type action`.

SOAP 1.2 example with WS-Addressing 1.0:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="https://example.org/orders/v1">
  <env:Header>
    <wsa:Action>urn:example:orders:GetOrder</wsa:Action>
    <wsa:To>https://api.example.org/ws/orders</wsa:To>
  </env:Header>
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-001</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Comparison:

| Value | Location | Who Defines / Configures It? |
|---|---|---|
| SOAP 1.1 `SOAPAction` | HTTP request header | SOAP 1.1 binding + WSDL/policy |
| SOAP 1.2 `action` | Parameter of HTTP `Content-Type` | SOAP 1.2 media type + WSDL/policy |
| `wsa:Action` | Element inside the **SOAP Header** | WS-Addressing and service policy |
| `soap:operation@soapAction` | Attribute inside **WSDL** | SOAP binding contract, used by clients to build requests |

`wsa:Action` is **not automatically the same HTTP header as `SOAPAction`**. In many scenarios, the SOAP/HTTP action and WS-Addressing action must match. For example, the WS-Addressing 1.0 SOAP 1.1 binding requires HTTP `SOAPAction` to equal `wsa:Action` (quoted) or `""` when permitted by the spec. Other profiles/gateways may enforce consistency between `Content-Type action` and `wsa:Action` in SOAP 1.2.

In Spring-WS, **`SoapActionCallback`** handles the SOAP action, whereas **`org.springframework.ws.soap.addressing.client.ActionCallback`** handles the WS-Addressing action. These are two distinct utilities; if the contract requires both, configure and test both explicitly rather than assuming one callback sets everything automatically.

## 9. Routing, SOAP Faults, and Security: Action Is Only a Signal

### 9.1. When Action Disagrees with the SOAP Body

Consider a request containing:

```http
SOAPAction: "urn:example:orders:CancelOrder"
```

while the SOAP Body contains `GetOrderRequest`. This is a **conflict between metadata and content**. Depending on routing rules, a gateway might select `CancelOrder` while a Spring-WS endpoint selects `GetOrderRequest`, resulting in the wrong operation, a SOAP Fault, or unintended execution.

Therefore:

1. Define both `action` and payload QName in the contract for every operation.
2. When the system uses `action` for filtering/routing, verify consistency against the actual operation and payload.
3. Never treat `action` as proof that the sender is authorized to invoke the operation.
4. Proactively test the negative case: "action of operation A, Body of operation B."

In SOAP 1.2, RFC 3902 also warns that `action` is not a security mechanism and recommends validating routing/filtering decisions against the SOAP Envelope.

### 9.2. An Incorrect Action Has No Single HTTP Error Code

Symptoms you may encounter:

| Symptom | Common Hypothesis | What to Check |
|---|---|---|
| HTTP 415 Unsupported Media Type | `Content-Type` mismatches SOAP version | `text/xml` vs. `application/soap+xml`; envelope namespace |
| HTTP 400, 404, or gateway error | Action rejected, wrong route, or wrong endpoint URL | Actual HTTP request, gateway config, WSDL binding |
| HTTP 500 with SOAP Fault | Error during SOAP or business processing | SOAP Fault Code/Reason and safe detail |
| `VersionMismatch` SOAP Fault | SOAP Envelope version unsupported by service | Envelope namespace, message factory, and binding |
| "No endpoint mapping found" | Payload QName or action mapping mismatches config | `@PayloadRoot`, `@SoapAction`, QName, mapping precedence |
| Client runs locally, rejected by partner | Action differs from WSDL, missing SOAP 1.1 quotes, or missing WS-Addressing | Compare wire request against the contract |

These are **diagnostic indicators**, not a mandatory status code mapping table. The exact HTTP code depends on the gateway software, servlet container, SOAP library, and service fault policy. Never rely on status 500 alone to conclude "wrong SOAPAction."

### 9.3. Action Is Not a Security Layer

A sender can arbitrarily set `SOAPAction: "urn:example:orders:GetOrder"` or `action="..."` when making an HTTP call. Therefore, `action` must never be used as an authentication token.

For enterprise services using Spring-WS, combine:

- **TLS/mTLS** to protect the connection and authenticate server/client when required.
- **WS-Security** if the contract mandates signing the SOAP Body/Header, X.509 certificate authentication, timestamps, or message-level protection.
- **Authorization** in business logic to ensure the caller has permission to read or mutate data.
- **XSD validation** to check payload structure; harden XML parsers against XXE/external entities and oversized payloads.
- **Secure logging** to record operation, correlation ID, SOAP version, action (if appropriate), and outcome without leaking tokens, signatures, or sensitive data.

Never equate XML validation with access-control validation, nor equate an action URI with a digital signature.

## 10. Action and Interoperability Test Matrix

During testing, capture **requests on the wire** instead of only asserting that a Java method was invoked. In particular, separate protocol errors from business-data errors.

| # | Test Scenario | Outcome to Verify |
|---|---|---|
| 1 | SOAP 1.1 + `text/xml` + WSDL-compliant `SOAPAction` + valid Body | Request routes to `GetOrder` and returns contract response |
| 2 | SOAP 1.1 + `SOAPAction: ""` when WSDL publishes empty action | Client/server adhere to the agreed empty-action rule |
| 3 | SOAP 1.1 missing `SOAPAction` | Record server/gateway response; evaluate SOAP 1.1 HTTP binding violation |
| 4 | SOAP 1.1 action without double quotes | Test compatibility with WS-I Basic Profile and partner systems |
| 5 | SOAP 1.1 with action differing from WSDL | Must not silently execute wrong operation; log error or enforce contract |
| 6 | SOAP 1.2 + `application/soap+xml; action="urn:..."` + valid Body | Succeeds when binding supports/requires action |
| 7 | SOAP 1.2 without `action` parameter | Verify WSDL/binding policy; do not assume it is always rejected |
| 8 | SOAP 1.2 with `action=""` or relative action | Detected as non-compliant with media type constraints |
| 9 | SOAP 1.2 sending only `SOAPAction`, missing `Content-Type action` | Detect reliance on non-standard SOAP 1.1 header for SOAP 1.2 |
| 10 | `Content-Type` is SOAP 1.2 while Envelope is SOAP 1.1 | Media type / version mismatch is caught |
| 11 | `wsa:Action` differs from HTTP action in WS-Addressing system | Conflict detected or fault returned per WS-Addressing policy |
| 12 | Action of `CancelOrder` while Body is `GetOrderRequest` | Gateway and endpoint handle consistently without mis-execution |
| 13 | Valid SOAP request from a non-Spring-WS stack client | Interoperability test passes for both responses and faults |
| 14 | WSDL changes action or SOAP version | Regression test catches the breaking change before release |

### 10.1. Practical Integration Troubleshooting Workflow

When a client reports "SOAP action mismatch", "Operation not found", or an unexplained HTTP error, investigate in this order:

1. **Confirm the contract:** fetch the WSDL for the target environment, locate the binding and operation used by the client, and inspect the published action.
2. **Confirm the URL:** the endpoint must be `soap:address location` or the equivalent configured URL, not the action URI.
3. **Inspect the actual HTTP request:** method, `Content-Type`, `SOAPAction` or `action` parameter, quotes, and exact URI string.
4. **Inspect the Envelope:** SOAP version, payload root namespace, SOAP Headers, and WS-Addressing if used.
5. **Inspect server configuration:** message factory, QName/action endpoint mapping, validation interceptors, and gateway routes.
6. **Re-test with an isolated sample:** use cURL/SoapUI/another client, keep XML fixed, and vary one factor at a time to isolate the cause.
7. **Add the case to regression tests:** store the versioned WSDL, sample request, and expected result so the bug does not recur.

If an error appears right after migrating from SOAP 1.1 to 1.2, compare **all four elements**: envelope namespace, media type, action location, and WSDL binding. Merely replacing `SOAPAction` with `action` while keeping a SOAP 1.1 Envelope is insufficient.

### 10.2. Practice Exercise

Suppose a WSDL publishes a SOAP 1.1 operation:

```xml
<soap:operation soapAction="urn:example:orders:GetOrder"/>
```

Determine on your own:

1. Which header is sent when using SOAP 1.1? Why is its value enclosed in double quotes?
2. If the WSDL changes to `soapAction=""`, how must the request change per WS-I Basic Profile?
3. When choosing a SOAP 1.2 binding with the same action URI, where will the value sit in the HTTP request?
4. In SOAP 1.2, what happens in terms of standard compliance if you set `action=""`? What if you omit `action` altogether?
5. If the HTTP action is `GetOrder` while the SOAP Body contains `CancelOrderRequest`, can you trust `action` to grant authorization?
6. How does `wsa:Action` differ from `SoapActionCallback` and the HTTP-level action?

**Self-grading hint:** a correct answer must distinguish a "missing header" from an "empty-valued header" in SOAP 1.1; recognize that a SOAP 1.2 action **may be omitted** yet **cannot be empty when present**; and clearly separate `action` from authorization permissions.

## 11. Checklist for Spring Web Services Projects

Before handing off a SOAP integration, you can use the following checklist:

- [ ] Fixed and versioned **XSD/WSDL** artifacts, with sample XML request/response/fault payloads.
- [ ] Confirmed SOAP version via both **binding** and SOAP Envelope namespace.
- [ ] If using SOAP 1.1, verified `SOAPAction` against the WSDL, including quotes and empty-action cases.
- [ ] If using SOAP 1.2, used `application/soap+xml` and a compliant `action` parameter when required by the binding.
- [ ] If using WS-Addressing, verified `wsa:Action` and its consistency with the binding's action.
- [ ] Tested endpoint mapping by QName or action, including conflicting action/Body requests.
- [ ] Confirmed `WebServiceTemplate` and message factory emit the exact expected wire format.
- [ ] Executed negative tests, SOAP Fault tests, XML validation, and TLS/WS-Security checks where applicable.
- [ ] Tested interoperability with at least one independent client and real gateway configuration.
- [ ] Added action rules, SOAP version checks, and WSDL diffs to regression tests.

Once these checks are verified, `action` becomes a well-governed part of the integration interface rather than an arbitrarily set HTTP header. That forms the foundation for Spring-WS endpoints and SOAP clients to interoperate reliably across enterprise systems.

## 12. Standards and API References

- [W3C — SOAP 1.1, Section 6.1.1 SOAPAction HTTP Header Field](https://www.w3.org/TR/soap11/#_Toc478383528): role, requirements, and distinction between empty value and no value.
- [W3C — WSDL 1.1, Section 3.4 soap:operation](https://www.w3.org/TR/wsdl.html#_soap:operation): relationship between `soapAction` and the SOAP HTTP binding.
- [WS-I — Basic Profile 1.1, Section 4.7.25](https://www.ws-i.org/Profiles/BasicProfile-1.1-2004-08-24.html): quoted `SOAPAction` header rules for improved interoperability.
- [IETF — RFC 3902, The "application/soap+xml" Media Type](https://www.rfc-editor.org/rfc/rfc3902): defines the optional `action` parameter, non-empty absolute URI requirement, and security notes.
- [W3C — SOAP 1.2 Part 2, Section 6.5 SOAP Action Feature](https://www.w3.org/TR/soap12-part2/#soapactionfeature): action feature and its relationship to the media type.
- [W3C — WSDL 1.1 Binding Extension for SOAP 1.2](https://www.w3.org/submissions/wsdl11soap12/): `soap12:operation@soapAction` and `soapActionRequired`.
- [W3C — WS-Addressing 1.0 SOAP Binding](https://www.w3.org/TR/ws-addr-soap/): WS-Addressing action rules, including interaction with SOAP 1.1 SOAPAction.
- [Spring-WS — `SoapActionCallback` API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/client/core/SoapActionCallback.html) and [`@SoapAction` API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/soap/server/endpoint/annotation/SoapAction.html): client-side callback and server-side action-based routing.
