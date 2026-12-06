# WS-Addressing Versions and Bilateral Compatibility Requirements

In an enterprise integration system, two services may both use **SOAP 1.1**, exchange **XSD/WSDL**-valid XML, and even use the exact same `CreateOrder` URI, yet still fail because of **different WS-Addressing versions**. The client sends `wsa:Action` in the August 2004 namespace while the server handles only WS-Addressing 1.0 in the August 2005 namespace; the result can be no endpoint found, a SOAP Header processing failure, or an addressing-related SOAP Fault.

That is the central topic of **“WS-Addressing Versions and Bilateral Compatibility Requirements”**, belonging to the **WS-Addressing** chapter of the `SPRING_WEB_SERVICES` module. The topic is framed within **contract-first** SOAP service development using XSD/WSDL, JAXB mapping, `@Endpoint` and SOAP clients, interceptors, SOAP Faults, XML security, WS-Security, certificates, and interoperability testing.

**Learning goals:** learners will identify WS-Addressing versions via namespaces; distinguish them from SOAP/WSDL/HTTP versions; configure Spring-WS clients and endpoint mappings consistently; interpret `Action`, `To`, `MessageID`, `RelatesTo`, `ReplyTo`, and `FaultTo` accurately; handle differences in response policies, security, and Faults; and build a two-way test matrix before deployment.

The Java/XML examples below use hypothetical domains and orders. They illustrate APIs documented in **Spring-WS 4.1.4** and do not guarantee identical signatures across every Spring-WS/Java/JAXB version. If your project runs another version, check its actual Javadoc and JARs before applying.

## 1. What Is WS-Addressing and What Problem Does It Solve?

**WS-Addressing (WS-A)** is a set of rules for representing **destination addresses**, **action semantics**, **message identifiers**, and **request–response relationships** in a form independent of a specific HTTP connection. Instead of letting only the HTTP URL or HTTP `SOAPAction` govern processing flow, WS-Addressing expresses **Message Addressing Properties (MAPs)** as SOAP Headers.

For example, a SOAP request may carry:

~~~xml
<wsa:To>https://orders.example.test/ws</wsa:To>
<wsa:Action>urn:example:orders:v1/CreateOrder</wsa:Action>
<wsa:MessageID>urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321</wsa:MessageID>
~~~

Summary of meanings:

| Message Addressing Property | Typical SOAP Header form | Question it answers |
| --- | --- | --- |
| Destination | `wsa:To` | Which logical endpoint is this message sent to? |
| Action | `wsa:Action` | Which action/operation does this message represent? |
| Message ID | `wsa:MessageID` | Which message is this? |
| Relationship | `wsa:RelatesTo` | Which message does this message reply/relate to? |
| Reply endpoint | `wsa:ReplyTo` | When there is a response, where should it be sent? |
| Fault endpoint | `wsa:FaultTo` | If there is a Fault, where should it be sent? |
| Reference parameters | `wsa:ReferenceParameters` in an EPR and corresponding headers when used | Additional identification/routing for a specific endpoint reference? |

SOAP headers do not replace `soap:Body`: order data still belongs to the business XSD. Nor do they automatically provide **idempotency**, sender authentication, or asynchronous delivery. Each capability requires its own contract and implementation components.

### 1.1. A Request Has Multiple Metadata Layers

~~~mermaid
flowchart LR
    A["JAXB CreateOrderRequest"] --> B["SOAP Body per XSD"]
    C["WS-A Action/To/MessageID/ReplyTo"] --> D["SOAP Header"]
    E["WS-Security token/signature"] --> D
    B --> F["SOAP Envelope 1.1 or 1.2"]
    D --> F
    F --> G["HTTP POST + Content-Type/SOAPAction"]
    G --> H["TLS/mTLS, proxy, gateway"]
    H --> I["Spring-WS server"]
~~~

**WS-A compatibility testing** cannot be isolated from the rest of the pipeline. Still, you must pinpoint exactly which axis is wrong: SOAP version, addressing namespace, `Action` URI, HTTP `SOAPAction`, WSDL/WS-Policy, `To` address, or WS-Security.

### 1.2. WS-Addressing Is Not Mandatory for Every SOAP Service

A Spring-WS endpoint using only `@PayloadRoot` and SOAP Body QNames can operate **without WS-Addressing**. WS-A becomes necessary when the contract/policy requires `Action`-based routing, message identification, endpoint references, or reply/fault destination control.

Therefore, do not add WS-A Headers to every SOAP client just because the framework supports it. The right practice is for **both sides to agree on whether WS-A is used, which version, which Headers are mandatory, and what the reply policy is**.

## 2. Version Lineage: August 2004 vs. W3C WS-Addressing 1.0

Technical specs and SOAP stacks may refer to **WS-Addressing 2004/08**, **WS-Addressing 1.0**, **W3C WS-A 2005/08**, **May 2006**, or vaguely **WS-A enabled**. Some labels refer to the same specification, while others refer to versions incompatible at the XML QName level.

### 2.1. Two Versions You Must Clearly Distinguish

| Criterion | WS-Addressing August 2004 | W3C WS-Addressing 1.0 |
| --- | --- | --- |
| History | **W3C Member Submission**, dated **10 August 2004**. | **W3C Recommendation**, Core/SOAP Binding dated **9 May 2006**. |
| SOAP Addressing elements namespace | `http://schemas.xmlsoap.org/ws/2004/08/addressing` | `http://www.w3.org/2005/08/addressing` |
| Spring-WS implementation name | `Addressing200408` | `Addressing10` |
| Header example | `wsa:Action` in the 2004/08 namespace. | `wsa:Action` in the 2005/08 namespace. |
| Anonymous reply URI | `http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous` | `http://www.w3.org/2005/08/addressing/anonymous` |
| Where commonly seen | Legacy SOAP stacks/clients such as WSE 3.0. | Modern WS-A 1.0 / W3C-compliant stacks. |
| Compatibility risk | A 1.0-only server may fail to process 2004 Headers. | A legacy 2004-only client may reject 1.0 Headers. |

Authoritative specifications to verify against: [WS-Addressing Member Submission 2004](https://www.w3.org/submissions/ws-addressing/) and [WS-Addressing 1.0 SOAP Binding Recommendation](https://www.w3.org/TR/ws-addr-soap/).

**Naming note:** **“2005/08”** in the WS-A 1.0 namespace **does not mean the Recommendation was published in August 2005**. It is the 1.0 specification's namespace URI; Core/SOAP Binding officially became a W3C Recommendation in **May 2006**. Spring-WS names the class `Addressing10` and documentation refers to the “May 2006 edition.”

### 2.2. What About Other Historical Namespaces?

During standardization, earlier working drafts used other namespaces, for example:

~~~text
http://www.w3.org/2004/12/addressing
~~~

That was the namespace in the December 2004 W3C Working Drafts, **not** the August 2004 Member Submission or the final W3C 1.0 Recommendation. Never assume Spring-WS supports every working draft just because docs say “supports WS-Addressing.”

For Spring-WS 4.1.4, documentation/Javadoc explicitly lists two implementations—`Addressing200408` and `Addressing10`—in `org.springframework.ws.soap.addressing.version`. If you encounter another namespace, **verify supported adapters/versions** rather than thinking renaming a prefix or editing one URI suffices.

### 2.3. Same Local Name, Different QName

~~~xml
<!-- WS-Addressing August 2004 -->
<a:Action xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing">
  urn:example:orders:v1/CreateOrder
</a:Action>
~~~

~~~xml
<!-- W3C WS-Addressing 1.0 -->
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:example:orders:v1/CreateOrder
</wsa:Action>
~~~

Both elements share the local name `Action` and identical URI text, yet their **QNames differ**:

~~~text
{http://schemas.xmlsoap.org/ws/2004/08/addressing}Action
{http://www.w3.org/2005/08/addressing}Action
~~~

A server accepting only `Addressing10` must not treat an August 2004 Header as valid merely because it contains the word `Action`. Conversely, prefixes `a`/`wsa` **do not affect compatibility**: changing a prefix while keeping the namespace leaves the QName unchanged.

### 2.4. Distinguishing Four Independent “Versions”

| Axis | Examples | Primary responsibility |
| --- | --- | --- |
| **SOAP version** | SOAP 1.1 / SOAP 1.2. | SOAP Envelope namespace, `Content-Type`, Fault structure, and binding. |
| **WS-Addressing version** | August 2004 / W3C 1.0. | Namespace and semantics of `Action`/`To`/`ReplyTo`, EPRs, addressing Faults. |
| **WSDL/XSD contract version** | `orders:v1` / `orders:v2`. | XML Body QNames, schemas, operations, Fault details. |
| **HTTP version** | HTTP/1.1 / HTTP/2. | Transport, connection management, proxies. |

For instance, SOAP **1.1** can carry WS-Addressing **1.0**; W3C WS-A 1.0 SOAP Binding supports SOAP 1.2 and is compatible with SOAP 1.1. Never invent rules like “SOAP 1.1 must use WS-A 2004” or “SOAP 1.2 automatically enables WS-A 1.0.”

## 3. Comparing SOAP Requests Between the Two Versions

Suppose a client wants to call `CreateOrder` with the exact same business payload.

### 3.1. WS-Addressing 1.0 in SOAP 1.1

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header>
    <wsa:To>https://orders.example.test/ws</wsa:To>
    <wsa:Action>urn:example:orders:v1/CreateOrder</wsa:Action>
    <wsa:MessageID>
      urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321
    </wsa:MessageID>
    <wsa:ReplyTo>
      <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
    </wsa:ReplyTo>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
      <ord:currency>VND</ord:currency>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

In a standard HTTP request-response model, the **anonymous** URI expresses returning the response over the request connection channel without the server opening a separate HTTP request to the client. This uses sample data; a real XSD must also declare the elements inside the Body.

### 3.2. August 2004 in SOAP 1.1

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa04="http://schemas.xmlsoap.org/ws/2004/08/addressing"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header>
    <wsa04:To>https://orders.example.test/ws</wsa04:To>
    <wsa04:Action>urn:example:orders:v1/CreateOrder</wsa04:Action>
    <wsa04:MessageID>
      urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321
    </wsa04:MessageID>
    <wsa04:ReplyTo>
      <wsa04:Address>
        http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous
      </wsa04:Address>
    </wsa04:ReplyTo>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
      <ord:currency>VND</ord:currency>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

**The two examples do not differ in the `CreateOrderRequest` XSD**, yet they **differ in SOAP Header namespace** and **anonymous reply URI**. This exact difference can decide whether endpoint mapping and response dispatch work.

### 3.3. Why “Just Edit the Prefix” Is Wrong

| Change | Does it change the WS-A version? | Consequence |
| --- | --- | --- |
| Rename `wsa` to `a` while keeping the 2005/08 URI. | **No**. | QName is unchanged; valid XML namespace usage. |
| Change namespace from 2004/08 to 2005/08. | **Yes**. | Must re-evaluate all headers, EPRs, anonymous URIs, Faults, and WSDL/policy. |
| Change HTTP `SOAPAction` while keeping `wsa:Action`. | **No**. | May introduce action mismatch instead of changing WS-A version. |
| Switch SOAP Envelope from 1.1 to 1.2. | **Not automatically**. | Must also update `Content-Type`, SOAP Faults, and message factory/binding. |
| Change payload namespace from `orders:v1` to `orders:v2`. | **No**. | Business contract change, not a WS-A Header change. |

## 4. `MessageID`, `RelatesTo`, and Responses Must Share the Same Version

Beyond **routing the request properly**, both sides must agree on how **responses** and **Faults** are produced. A server that parses `wsa:Action` 2004/08 yet responds in 2005/08 can prevent the client from recognizing `RelatesTo`, even when the business Body is completely XSD-valid.

### 4.1. A 1.0 Response Has a New `MessageID` and `RelatesTo` Pointing to the Request

Suppose the request in Section 3.1 has `MessageID`:

~~~text
urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321
~~~

A SOAP 1.1 response under WS-A 1.0 might be:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header>
    <wsa:To>http://www.w3.org/2005/08/addressing/anonymous</wsa:To>
    <wsa:Action>urn:example:orders:v1/CreateOrderResponse</wsa:Action>
    <wsa:MessageID>
      urn:uuid:547b192a-ae0a-4b9f-8f6b-24882e12f457
    </wsa:MessageID>
    <wsa:RelatesTo>
      urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321
    </wsa:RelatesTo>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderResponse>
      <ord:orderId>ORD-000184</ord:orderId>
      <ord:status>ACCEPTED</ord:status>
    </ord:CreateOrderResponse>
  </soap:Body>
</soap:Envelope>
~~~

**This is an illustrative sample**, assuming the contract specifies output action `urn:example:orders:v1/CreateOrderResponse` and an anonymous response model. Do not assume Spring-WS emits every element identically to this sample, because exact headers depend on WS-A spec, exchange pattern, version, endpoint mapping, client/server config, and policy.

Key rules to keep distinct:

- The response's new **`MessageID`** identifies the **response message**; do not reuse the request MessageID when creating a distinct message.
- **`RelatesTo`** links the response to the request `MessageID`. In WS-A 1.0, the default reply relationship IRI is `http://www.w3.org/2005/08/addressing/reply`.
- A business **`CorrelationId`**, if present as a custom header in the contract, can stay constant across multiple SOAP calls; it does not replace `RelatesTo`.
- The **response** `wsa:Action` usually differs from the request action. Verify against WSDL/WS-A metadata and mapping `output`.

### 4.2. When the Receiver Accepts Only August 2004

A legacy client may require response headers in the namespace:

~~~text
http://schemas.xmlsoap.org/ws/2004/08/addressing
~~~

and use the anonymous reply URI:

~~~text
http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous
~~~

If the server returns `RelatesTo` in the 2005/08 namespace, the client may ignore or reject it depending on SOAP processing policy. **Supporting two versions on inbound requests is not enough** if the response serializer is hardcoded to a single version.

This creates a two-way testing requirement: **client sends the right version → server parses/routes → server returns response/Fault with matching addressing semantics → client verifies the message relationship**.

### 4.3. `MessageID` Is Not an Idempotency Key

An order-creation request that times out may already have committed on the server. WS-Addressing `MessageID` identifies a message; under some retransmission models, the version/protocol may permit resending the same ID. However, **this does not mean Spring-WS automatically prevents duplicate orders**.

For side-effecting operations:

~~~text
CorrelationId:    corr-27a       (workflow)
MessageID:        urn:uuid:...   (SOAP message)
IdempotencyKey:   create-op-42   (one order-creation intent)
AttemptId:        attempt-02     (new attempt)
~~~

Each ID has distinct semantics. The server must enforce an **idempotency store / atomic checks** on retry; never rely on `MessageID` or `RelatesTo` as duplicate-transaction protection unless explicitly contracted.

## 5. WSDL, WS-Policy, and Action: Explicit Contractual Requirements

A contract-first service typically publishes WSDL 1.1 with XSD describing request/response payloads. WS-Addressing adds **metadata/bindings/policies** so client generators know which Headers to emit and which action values are valid.

### 5.1. `SOAPAction`, WS-A Action, and Operation Name Are Related Yet Distinct

| Concept | Example | Where it appears |
| --- | --- | --- |
| WSDL operation name | `CreateOrder` | `wsdl:portType/wsdl:operation` and `wsdl:binding`. |
| SOAP 1.1 HTTP `SOAPAction` | `"urn:example:orders:v1/CreateOrder"` | HTTP `SOAPAction` header. |
| WS-A Action | `urn:example:orders:v1/CreateOrder` | SOAP Header `wsa:Action` in the selected WS-A namespace. |
| Body root QName | `{urn:example:orders:v1}CreateOrderRequest` | XML element in SOAP Body. |

They can be designed consistently, yet they are **not synonymous** and do not live at the same layer.

WS-Addressing 1.0 Metadata and SOAP Binding define rules relating actions to WSDL and SOAP actions. When a contract requires WS-A, mismatches among `wsa:Action`, WSDL `wsam:Action`, and HTTP `SOAPAction` can cause interoperability failures—even when the SOAP Body QName matches.

**Do not set `wsa:Action` to a Java method name like `"createOrder"` if the contract uses a different absolute URI.**

### 5.2. WSDL 1.1 Explicitly Declaring WS-A Input/Output Actions

A WSDL 1.1 excerpt using the **WS-Addressing 1.0** metadata namespace:

~~~xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:wsam="http://www.w3.org/2007/05/addressing/metadata"
    xmlns:tns="urn:example:orders:wsdl:v1"
    targetNamespace="urn:example:orders:wsdl:v1">

  <wsdl:portType name="OrdersPortType">
    <wsdl:operation name="CreateOrder">
      <wsdl:input
          message="tns:CreateOrderInput"
          wsam:Action="urn:example:orders:v1/CreateOrder"/>
      <wsdl:output
          message="tns:CreateOrderOutput"
          wsam:Action="urn:example:orders:v1/CreateOrderResponse"/>
      <wsdl:fault
          name="OrderFault"
          message="tns:OrderFaultMessage"
          wsam:Action="urn:example:orders:v1/OrderFault"/>
    </wsdl:operation>
  </wsdl:portType>

  <wsdl:binding name="OrdersSoapBinding"
                type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="CreateOrder">
      <soap:operation
          soapAction="urn:example:orders:v1/CreateOrder"/>
      <wsdl:input><soap:body use="literal"/></wsdl:input>
      <wsdl:output><soap:body use="literal"/></wsdl:output>
      <wsdl:fault name="OrderFault">
        <soap:fault name="OrderFault" use="literal"/>
      </wsdl:fault>
    </wsdl:operation>
  </wsdl:binding>
</wsdl:definitions>
~~~

This is an **excerpt**, not a standalone WSDL: it omits `wsdl:message`, `wsdl:types`/XSD imports, `wsdl:service`/`soap:address`, policy attachments, and XSD namespaces. It focuses on `wsam:Action` on input/output/fault and `soapAction` in the binding.

**Key detail:** having `wsam:Action` does not automatically mean the endpoint **mandates** WS-A. Under W3C WS-A 1.0 Metadata, the action attribute alone is informational unless accompanied by an addressing policy assertion. Declare/agree on **support/requirement** via WS-Policy, such as `wsam:Addressing`, or an external contract when needed.

### 5.3. Distinguish `wsam` from `wsaw`; Do Not Confuse Them with Message Versions

Commonly encountered namespaces:

~~~text
WS-A message headers (1.0):
  http://www.w3.org/2005/08/addressing

WS-A 1.0 Metadata (WSDL/Policy):
  http://www.w3.org/2007/05/addressing/metadata

WS-A WSDL Binding from earlier specification stages:
  http://www.w3.org/2006/05/addressing/wsdl
  http://www.w3.org/2006/02/addressing/wsdl
~~~

Prefixes like `wsa`, `wsam`, and `wsaw` can appear across **different specifications or metadata revisions**. Always inspect the namespace URI and document purpose rather than comparing prefixes. `wsam:Action` in WSDL is **not a SOAP Header element** sent on the wire; 1.0 SOAP Headers use `wsa:Action` in the 2005/08 namespace.

Legacy systems may use `wsaw:UsingAddressing`, older WS-Policy dialects, or different WCF policy assertions. **Do not search-and-replace metadata namespace strings and assume the WSDL is now compatible.** Verify client generation, profile compliance, and policy parsers on both sides.

### 5.4. Policy Expressing Anonymous and Non-Anonymous Responses

In WS-Addressing 1.0 Metadata, policy assertions can express addressing requirements, including:

- `wsam:Addressing`: the endpoint uses/requires WS-Addressing as expressed in the policy.
- `wsam:AnonymousResponses`: anonymous response policy.
- `wsam:NonAnonymousResponses`: policy permitting or requiring non-anonymous responses per the assertion's nesting.

**Never assume every server supports non-anonymous replies** just because it recognizes `wsa:ReplyTo`. If a request-response service runs only synchronously over HTTP without dedicated callbacks, the contract should explicitly state anonymous responses. When gateways/partners use callbacks, specify addresses, transports, security, and routing per policy.

For WSDLs from other technology stacks, inspect the **effective policy after imports/attachments**, not just a few lines in the root WSDL.

### 5.5. WSDLs Generated from XSD Do Not Automatically Include Full WS-A Policies

`DefaultWsdl11Definition` can generate WSDLs from XSD and operation naming conventions. However, **never assume it automatically generates all partner-required WS-Addressing WSDL metadata/WS-Policy**. For contracts mandating WS-A, you may need a versioned, mutually verified static WSDL.

When client tools like JAX-WS `wsimport`, Apache Axis, or WCF/.NET read a WSDL, they can infer or configure WS-A policies **differently**. Contractual docs must confirm required settings rather than relying on untested defaults.

## 6. Compatibility Between HTTP `SOAPAction` and `wsa:Action`

A frequent integration failure is sending the right `wsa:Action` while HTTP `SOAPAction` is wrong or empty compared to the WSDL.

### 6.1. Example of Both Action Types on One SOAP 1.1 Request

~~~http
POST /ws HTTP/1.1
Host: orders.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/CreateOrder"
~~~

Inside the SOAP Header:

~~~xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:example:orders:v1/CreateOrder
</wsa:Action>
~~~

The two values match in this sample because the contract chose them so. Nevertheless:

- **HTTP `SOAPAction`** is an HTTP header in the SOAP 1.1 binding, which may be checked by gateways/WAFs or `@SoapAction` mapping.
- **WS-A Action** is a SOAP Header used by `AnnotationActionEndpointMapping` and `@Action`.
- **Body QName** remains governed by JAXB/XSD and may be used by `@PayloadRoot` for endpoint mapping.

Endpoint mappings have distinct precedence orders; never assume all three handler-selection strategies always resolve to the same method. Keep them consistent with the WSDL and check for conflicts.

### 6.2. When Only `SOAPAction` Is Present Without WS-A Action

If a SOAP endpoint uses only `@SoapAction`/`@PayloadRoot`, requests may succeed normally. However, if the server has WS-A routing enabled and **requires** `wsa:Action`, a valid HTTP `SOAPAction` **is not enough**.

Conversely, if a client adds `wsa:Action` while sending the wrong HTTP `Content-Type`/SOAP version, the server may reject the call before addressing runs. Trace in order from transport to SOAP parser to addressing.

### 6.3. SOAP 1.2 Does Not Interpret HTTP Headers Like SOAP 1.1

SOAP 1.2 over HTTP typically uses the media type:

~~~http
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/CreateOrder"
~~~

The `action` parameter in the media type is **not** a `wsa:Action` SOAP Header. Under a binding/policy requiring WS-A, clients must still emit the proper message addressing properties. Never blindly copy SOAP 1.1's `SOAPAction` header onto a SOAP 1.2 service without checking the WSDL.

**Diagnostic table:**

| Symptom | Check first |
| --- | --- |
| `ActionNotSupported` | Is the WS-A namespace right? Does the action URI match operation/policy? |
| SOAP `VersionMismatch` | Are the SOAP Envelope namespace and `Content-Type` consistent? |
| Server never invokes endpoint | Do Action mapping, `SOAPAction` mapping, and Body QName mapping conflict? |
| HTTP `415` | SOAP 1.1/1.2 `Content-Type`/binding mismatch before WS-A. |
| `MustUnderstand` | Which role/actor is the WS-A Header targeted to, and is a processor handling it? |
| Client receives response yet ignores headers | Did response use a different addressing namespace than request? Are output Action/`RelatesTo` right? |

## 7. Spring-WS Client: Which Version Does `ActionCallback` Choose?

Spring-WS supports client-side WS-Addressing via `org.springframework.ws.soap.addressing.client.ActionCallback`. It is a **callback adding Message Addressing Properties**, distinct from `SoapActionCallback`, which sets HTTP `SOAPAction`.

**Spring-WS 4.1.4** Javadoc lists these constructors:

~~~java
ActionCallback(String action)
ActionCallback(URI action)
ActionCallback(URI action, AddressingVersion version)
ActionCallback(URI action, AddressingVersion version, URI to)
~~~

In constructors **taking only action**, the default version is **`Addressing10`**. This is a common pitfall when talking to legacy partners using WS-A 2004/08.

### 7.1. Client Using WS-Addressing 1.0

~~~java
import java.net.URI;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

public final class OrdersClient {
    private static final URI CREATE_ACTION =
        URI.create("urn:example:orders:v1/CreateOrder");

    private final WebServiceTemplate template;

    public OrdersClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object createOrder(Object request) {
        ActionCallback callback =
            new ActionCallback(CREATE_ACTION, new Addressing10());

        return template.marshalSendAndReceive(request, callback);
    }
}
~~~

This example assumes `template` already has a JAXB marshaller/unmarshaller, message factory, and sender/TLS/WS-Security configured, and that `request` is a valid JAXB root object. In real projects, replace `Object` with XSD-generated DTOs and handle `JAXBElement` when schemas use named complex types.

**Important result:** the callback creates WS-A Headers in `http://www.w3.org/2005/08/addressing`. With this two-argument constructor, `To` defaults to the **connection URI** per Spring-WS docs unless configured otherwise.

### 7.2. Legacy Client Using August 2004

A partner may require the August 2004 WS-A namespace. Select the version **explicitly** rather than expecting the framework to guess from responses:

~~~java
import java.net.URI;

import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing200408;

URI action = URI.create("urn:example:orders:v1/CreateOrder");

ActionCallback legacyCallback =
        new ActionCallback(action, new Addressing200408());

// Invoke only when WebServiceTemplate has matching transport/contract configured.
// Object response = template.marshalSendAndReceive(request, legacyCallback);
~~~

This is an illustrative excerpt. **The key difference is `new Addressing200408()`**: it selects the namespace and semantics of August 2004. **Do not merely alter HTTP `SOAPAction`** or rename prefix `wsa` to `wsa04` to simulate it.

### 7.3. When `To` Is a Logical Address Different from the Transport URL

Suppose a SOAP request travels through a gateway:

~~~text
HTTP POST transport URI: https://gateway.example.test/integration/orders
WS-A To logical URI:    https://orders.example.test/ws
~~~

If partner policy requires `wsa:To` to be the logical endpoint URI, use the constructor accepting `to`:

~~~java
import java.net.URI;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

ActionCallback callback = new ActionCallback(
    URI.create("urn:example:orders:v1/CreateOrder"),
    new Addressing10(),
    URI.create("https://orders.example.test/ws")
);
~~~

Success depends on server-side WSDL/policy/routing: `@Address` or `To` validation may match `To` against the declared logical address. **Never set `To` arbitrarily to bypass routing**, and never use unvalidated user input to build endpoint targets.

When there is no need for `To` to differ from the physical connection URI, the **default configuration** is usually simpler and easier to interoperate with.

### 7.4. HTTP `SOAPAction` Still Requires Separate Handling

Even though `ActionCallback` adds WS-A `Action`, some SOAP 1.1 servers or gateways still inspect HTTP `SOAPAction` per WSDL. Both can be combined in a single `WebServiceMessageCallback` when required by contract:

~~~java
import java.net.URI;

import org.springframework.ws.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

URI addressingAction = URI.create(
    "urn:example:orders:v1/CreateOrder"
);

WebServiceMessageCallback callback = message -> {
    // Emit WS-Addressing Headers per version 1.0.
    new ActionCallback(addressingAction, new Addressing10())
        .doWithMessage(message);

    // SOAP 1.1 HTTP SOAPAction per WSDL.
    ((SoapMessage) message).setSoapAction(
        "urn:example:orders:v1/CreateOrder"
    );
};

// template.marshalSendAndReceive(createOrderRequest, callback);
~~~

This snippet assumes `message` is a `SoapMessage` (real SOAP client), and `ActionCallback#doWithMessage(...)` may throw the checked exceptions declared by `WebServiceMessageCallback`. Do not apply this manual combination if SOAP 1.2 binding/policy specifies different rules.

**Never confuse the two callback classes:**

| Callback | Package | Modifies |
| --- | --- | --- |
| `ActionCallback` | `org.springframework.ws.soap.addressing.client` | WS-A `Action` and related MAPs. |
| `SoapActionCallback` | `org.springframework.ws.soap.client.core` | SOAP Action on SOAP message transport/binding. |

### 7.5. `ReplyTo`, `FaultTo`, and `MessageID` Strategy Must Match the Version

`ActionCallback` Javadoc also exposes `setReplyTo(...)`, `setFaultTo(...)`, and `setMessageIdStrategy(...)`. By default, Spring-WS uses `UuidMessageIdStrategy` per documentation.

Still, do not enable non-anonymous `ReplyTo` or install a custom `MessageID` strategy just to “fill out all Headers.” When setting alternative callback addresses:

- Align with **anonymous/non-anonymous policy**, message exchange pattern, and HTTP sender.
- `ReplyTo`/`FaultTo` addresses can cause the server to send **new requests to a client-supplied URL**; enforce clear security boundaries.
- With WS-Security, ensure headers are signed/verified per policy where required.
- `MessageID` is neither an idempotency key nor a security token.
- Check Javadoc constructors of `EndpointReference` and setters for your exact version instead of guessing APIs.

## 8. Spring-WS Server: Which Versions Does `AnnotationActionEndpointMapping` Support?

Spring-WS implements server-side WS-Addressing via endpoint mappings, notably **`AnnotationActionEndpointMapping`**. It routes on the **WS-A `Action` SOAP Header**, not the HTTP `SOAPAction` transport header.

In Spring-WS **4.1.4**, the reference docs and `AbstractAddressingEndpointMapping` Javadoc confirm that the mapping supports **`Addressing200408` and `Addressing10`** by default. That is a **supported capability**, not a guarantee that every SOAP request uses WS-A if the application has not wired the mapping/policy properly.

### 8.1. Endpoint Using `@Action`

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.addressing.server.annotation.Action;

@Endpoint
public class OrdersEndpoint {

    private final OrderApplicationService orderService;

    public OrdersEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @Action(
        value = "urn:example:orders:v1/CreateOrder",
        output = "urn:example:orders:v1/CreateOrderResponse",
        fault = "urn:example:orders:v1/OrderFault"
    )
    @ResponsePayload
    public CreateOrderResponse createOrder(
            @RequestPayload CreateOrderRequest request) {
        return orderService.createOrder(request);
    }
}
~~~

`CreateOrderRequest`, `CreateOrderResponse`, and `OrderApplicationService` are **assumed application types**. To run, the project needs JAXB models from XSD, endpoint adapters, a message factory, and matching endpoint mappings. The `@Action` API with `value`, `output`, and `fault` is documented in the 4.1.4 Javadoc.

Purpose of the three URIs in the annotation:

- `value`: request Action.
- `output`: Action attached to the response when supported by the mapping and the operation returns a response.
- `fault`: Action attached to SOAP Fault responses per mapping/resolver capabilities.

Do not omit response/fault actions if **WSDL/partner contracts require exact values**. A server might route the request cleanly while the client rejects the response because the output action violates the contract.

### 8.2. Constraining `@Address` by `To`

Alongside `@Action`, Spring-WS provides class-level `@Address` to match against the `To` destination:

~~~java
import org.springframework.ws.soap.addressing.server.annotation.Address;
import org.springframework.ws.server.endpoint.annotation.Endpoint;

@Endpoint
@Address("https://orders.example.test/ws")
public class OrdersEndpoint {
    // @Action methods omitted for brevity.
}
~~~

Do not declare `@Address` with a public hostname if a gateway rewrites `To` to an internal URI unless routing is explicitly aligned. If the client sends a different `wsa:To`, the method may fail to match even with valid `Action` and Body.

Across dev/staging/prod environments, manage the `To` address consistently with contracts, reverse proxies, and endpoint references rather than hardcoding a production hostname everywhere.

### 8.3. Restricting Server-Accepted Versions

`AbstractAddressingEndpointMapping` Javadoc defines `setVersions(AddressingVersion[])`. If a partner uses only W3C 1.0 and you want to reject legacy WS-A, restrict it as follows:

~~~java
import org.springframework.ws.soap.addressing.server.AnnotationActionEndpointMapping;
import org.springframework.ws.soap.addressing.version.Addressing10;
import org.springframework.ws.soap.addressing.version.AddressingVersion;

AnnotationActionEndpointMapping mapping =
        new AnnotationActionEndpointMapping();

mapping.setVersions(
    new AddressingVersion[]{ new Addressing10() }
);
~~~

**This shows object configuration, not a standalone runnable application.** You must wire this object **properly into your Spring `ApplicationContext`/WS config**. Configurations like `@EnableWs`/`WsConfigurationSupport` may already create an `AnnotationActionEndpointMapping`. **Do not register a second mapping bean** that causes duplicate mappings or conflicting priorities; customize the active mapping using the mechanism supported by your framework version.

To accept only August 2004, use `Addressing200408` where supported. To support both, keep the default on Spring-WS versions that document dual support. Never try to enable an unsupported Working Draft namespace by stuffing a raw URI string into an array: `setVersions` accepts **`AddressingVersion` implementations**, not plain strings.

### 8.4. Do Not Confuse Routing by Action with Routing by Body QName

An endpoint class can be mapped via `@PayloadRoot`, `@SoapAction`, or `@Action` depending on active endpoint mappings:

| Annotation | Routes based on | Used when |
| --- | --- | --- |
| `@PayloadRoot` | SOAP Body root QName. | Payload-centric contract-first services. |
| `@SoapAction` | Transport/binding SOAP Action. | Operations dispatched by `SOAPAction`. |
| `@Action` | WS-Addressing `Action` SOAP Header. | WS-A contract requires Action-based routing. |

Never assume the Java method `createOrder` governs all mappings. When a bean uses multiple annotations, verify the **order/priority** of endpoint mappings and test which handler actually gets selected. In `@EnableWs` Spring-WS configurations, 4.1.4 docs note `annotationActionEndpointMapping()` as the dedicated mapping for `@Action`; verify your live application context rather than inferring from imports.

### 8.5. Implicit Interceptor of the Addressing Mapping

`AbstractAddressingEndpointMapping` Javadoc notes that it embeds an **internal WS-A interceptor** in the `EndpointInvocationChain`. Hence the mapping does not use a plain `interceptors` property in the usual way, instead offering **`preInterceptors`** and **`postInterceptors`** along with ordering rules for auto-detected interceptors.

For services using WS-Security, validation, and logging:

- Never guess whether security interceptors run **before** or **after** WS-A from `List` order alone without checking the implementation.
- Verify real execution order in your deployed framework version.
- Ensure **security validation executes before any sensitive action**, especially with non-anonymous `ReplyTo`/`FaultTo`.
- Never log raw Headers containing `UsernameToken`, SAML assertions, or signature data without a clear security policy.

## 9. Version Negotiation: There Is No Default “Auto-Negotiation”

WS-Addressing does not perform HTTP-style content negotiation between two namespaces. The client must emit a valid versioned message, and the server must accept it and return responses/Faults with matching semantics. A server's ability to **support two versions** does not tell a client which version to pick on each call.

### 9.1. Minimal Client–Server Compatibility Matrix

| Client sends | 2004/08-only server | 1.0-only server | Dual-version server |
| --- | --- | --- | --- |
| **August 2004** | Potentially compatible; must test policy. | **Incompatible** WS-A namespace without an adapter. | Potentially compatible; verify 2004 response version. |
| **W3C 1.0** | **Incompatible** WS-A namespace without an adapter. | Potentially compatible; must test policy. | Potentially compatible; verify 1.0 response version. |
| **No WS-A Header** | Depends on whether contract mandates WS-A. | Depends on whether contract mandates WS-A. | Dual-version support **does not mean** WS-A is optional. |
| **Other WS-A Working Draft namespace** | Not supported by default. | Not supported by default. | Not supported unless a custom implementation/adapter exists. |

The phrase **“potentially compatible”** is intentional: matching addressing namespaces alone **is not enough**. Both sides must also align Action URIs, WSDL/WS-Policy, anonymous response rules, `mustUnderstand` headers, EPR/reference parameters, SOAP version, TLS/WS-Security, and Fault mappings.

### 9.2. How to Determine a Partner's Version

Do not ask vaguely, “Do you use WS-A?” Gather:

1. **A real SOAP request or test fixture**, including `wsa:Action`/`To` namespaces.
2. **The WSDL**, `wsam:Action` or `wsaw:Action`, WS-Policy assertions, and profile docs.
3. **SOAP version, HTTP headers, and `soap:address`**.
4. **`ReplyTo`/`FaultTo` rules**: anonymous only, non-anonymous callback, or `none`.
5. **The list of Action URIs** for input, output, and Fault.
6. **`MessageID`/`RelatesTo` rules** and retry/correlation policy.
7. **WS-Security/mTLS requirements** and whether signatures cover WS-A Headers.
8. **SOAP client stack/version** (Spring-WS, JAX-WS/Metro, Apache CXF, Axis, WCF) and actual WS-A configuration.

Only after gathering evidence from **both sides**, choose `Addressing10` or `Addressing200408` on the client and constrain server mappings. **Product names alone are insufficient**: WCF or Apache CXF can be configured for different profiles.

### 9.3. Do Not Try Sending Two Header Versions in One Envelope

A workaround people sometimes suggest is putting both:

~~~xml
<wsa04:Action xmlns:wsa04="http://schemas.xmlsoap.org/ws/2004/08/addressing">
  urn:example:orders:v1/CreateOrder
</wsa04:Action>
<wsa10:Action xmlns:wsa10="http://www.w3.org/2005/08/addressing">
  urn:example:orders:v1/CreateOrder
</wsa10:Action>
~~~

into the same SOAP Header. **Not recommended**: it causes version ambiguity, duplicate addressing semantics, `mustUnderstand` Faults, and unmanageable signature policies.

Prefer a **single explicit version contract per connection/partner**, or a **verified gateway adapter** translating full WS-A metadata across versions—including EPRs, responses, and Faults. Never treat version translation as a simple namespace string swap.

## 10. Anonymous `ReplyTo`, Non-Anonymous `ReplyTo`, and `FaultTo`

**One of the most easily missed cross-version differences** lies not in `wsa:Action` but in **Endpoint References (EPRs)** for the return path. Both versions define a reply endpoint concept, yet their **anonymous URIs differ**, and systems may enforce policies allowing replies only on the original HTTP connection.

### 10.1. Anonymous Response: Standard Request-Response Model

In WS-A 1.0:

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
</wsa:ReplyTo>
~~~

In August 2004:

~~~xml
<wsa04:ReplyTo
    xmlns:wsa04="http://schemas.xmlsoap.org/ws/2004/08/addressing">
  <wsa04:Address>
    http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous
  </wsa04:Address>
</wsa04:ReplyTo>
~~~

**Do not change only the namespace of `ReplyTo` while keeping the old version's anonymous URI.** Both the element QName and the `Address` value must follow the addressing version.

In the standard anonymous model, the SOAP server returns the response or Fault on the **original request's HTTP response**. When `ReplyTo` is omitted, verify default semantics per specification/binding and framework behavior; do not force clients to insert every Header manually if the library handles defaults properly.

### 10.2. Non-Anonymous `ReplyTo`: The Server May Send a New Message

WS-A 1.0 example:

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>https://callback.partner.example.test/soap/replies</wsa:Address>
</wsa:ReplyTo>
~~~

With this address, the server may need to open a **separate outbound connection** to the callback endpoint rather than writing the normal response to the initial HTTP response. That changes the architecture:

~~~mermaid
sequenceDiagram
    participant C as Partner SOAP Client
    participant S as Orders SOAP Server
    participant O as Outbound Message Sender
    participant R as Partner Callback Endpoint

    C->>S: SOAP request / non-anonymous wsa:ReplyTo
    Note over S: Validate addressing + security + policy
    S-->>C: HTTP acknowledgement per binding/policy
    S->>O: Build reply SOAP message
    O->>R: POST SOAP response / wsa:RelatesTo
    R-->>O: HTTP acknowledgement
~~~

This diagram illustrates **one callback implementation pattern**, not fixed HTTP statuses or timing. In many SOAP stacks, the server rejects non-anonymous `ReplyTo` by policy; adding `ReplyTo` does not automatically enable callbacks. Out-of-band server delivery requires a message sender, egress permission, TLS trust, retry/reliability strategy, and an available callback endpoint.

### 10.3. `FaultTo` Is a Separate Destination

`wsa:FaultTo` can specify a destination for SOAP Faults different from `ReplyTo`. If omitted, default Fault destination depends on the spec/policy and active reply properties. Always test **both success responses and Faults**.

Example:

~~~xml
<wsa:FaultTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>https://callback.partner.example.test/soap/faults</wsa:Address>
</wsa:FaultTo>
~~~

A partner might support success callbacks while lacking a Fault receiver endpoint. Or the server might allow only anonymous Faults, rejecting requests with a non-anonymous `FaultTo` by policy. Compatibility requires **agreeing on both the success path and the error path**.

### 10.4. WS-A 1.0's `none` URI Differs from `anonymous`

WS-A 1.0 defines a special URI:

~~~text
http://www.w3.org/2005/08/addressing/none
~~~

**`none`** is not an ordinary callback URL and is **not equivalent to `anonymous`**. Its use depends on the message exchange pattern and WS-A Metadata policy. Do not set `ReplyTo=none` on an operation with mandatory output and still expect an HTTP response containing `CreateOrderResponse`.

Likewise, do not copy 1.0's `none` URI into August 2004 when a legacy partner does not support that semantic.

## 11. Security Boundaries: `ReplyTo`/`FaultTo` Can Cause SSRF

An incoming SOAP request from the network may specify an unintended `ReplyTo` or `FaultTo` address:

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>http://127.0.0.1:9999/internal</wsa:Address>
</wsa:ReplyTo>
~~~

**This is an example address that must be rejected**, not a target to test against a live system. If a server automatically sends SOAP responses/Faults to arbitrary client-supplied URIs, it can be exploited to reach internal networks, metadata services, loopback interfaces, or unrelated systems—causing **server-side request forgery (SSRF)** and data leakage.

### 11.1. Security Policy for Callback Addresses

| Control | Purpose |
| --- | --- |
| Hostname/scheme/port allowlist | Send callbacks only to approved contractual endpoints. |
| HTTPS and hostname/certificate verification | Protect the connection and prevent delivering responses to spoofed peers. |
| IP/resolution/redirect checks | Block loopback, private/link-local ranges, DNS rebinding, and redirects to forbidden targets. |
| Authentication/authorization | Only authorized partners may request callbacks; sender holds proper identity. |
| Outbound connection/timeout limits | Prevent resource exhaustion or DoS. |
| Isolated `FaultTo` handling | Never send Fault details containing sensitive data to untrusted targets. |
| `MessageID`/`RelatesTo` tracing | Match async responses to the right request; never treat IDs as credentials. |
| Egress firewall/network policy | An independent defense layer beyond XML validation. |

Per Spring-WS 4.1.4 Javadoc, `AbstractAddressingEndpointMapping` exposes **`messageSenders`** for out-of-band replies. Senders evaluate `WebServiceMessageSender.supports(URI, UriSource.REMOTE)` when handling externally supplied `ReplyTo`/`FaultTo`. Reference 4.1.4 also documents **`DestinationPolicy`** to combine application rules with default sender checks where appropriate.

**Never disable remote URI checks just to “make callbacks work.”** If default rules do not match your environment, design an explicit allowlist, test all cases, and only then configure the destination policy.

### 11.2. WS-Security Must Run Before Sensitive Out-of-Band Replies

An unauthenticated request may contain an attacker-chosen `ReplyTo`/`FaultTo`. If the server attempts to send a SOAP Fault or response to that address before checking identity and permissions, it can be abused as an outbound proxy.

Spring-WS 4.1.4 Reference specifically notes the interaction between **WS-Security interceptors** and the **WS-Addressing interceptor** when out-of-band senders are enabled; processing order must ensure security runs before triggering outbound sends to peer-supplied destinations.

Additionally:

- **TLS/mTLS** authenticates peers at the transport layer; it does not verify that all SOAP Headers were signed.
- **WS-Security XML Signature** protects only elements covered by signed references/policy. `ReplyTo`, `FaultTo`, and `To` must be protected if the application bases sensitive decisions on them.
- **`MessageID`** is message-identification metadata; never use it alone as a credential or authorization.
- **XML parsers** must block XXE/external entities/oversized messages; callback addresses also require **network egress controls**, which XSD alone cannot enforce.

### 11.3. Changing WS-A Versions Must Not Break XML Signatures

If a SOAP Header is signed under WS-Security, changing:

~~~text
{http://schemas.xmlsoap.org/ws/2004/08/addressing}To
~~~

to:

~~~text
{http://www.w3.org/2005/08/addressing}To
~~~

alters the signed data, breaking canonicalization and signature verification. **Do not insert a namespace-rewriting filter after signing** and expect the signature to stay valid.

A gateway translating WS-A versions must be an **authorized component**: understanding semantics, intentionally preserving/mapping `MessageID` and `RelatesTo`, verifying the inbound message, rebuilding the outbound message, and re-signing/protecting it per the next hop's policy if needed. Never let logging/transform layers accidentally mutate signed XML.

## 12. SOAP Faults Caused by WS-Addressing Versions and Routing

Not all WS-A failures produce the exact same Fault code. SOAP version, addressing version, endpoint mapping, security interceptors, and rejection point determine the response shape.

### 12.1. Fault Categories in WS-A 1.0

Under W3C WS-Addressing 1.0 SOAP Binding, possible faults include:

| Fault category | Meaning | Causes to inspect |
| --- | --- | --- |
| `wsa:InvalidAddressingHeader` | Invalid addressing header. | Malformed syntax, duplicate/missing properties per policy, namespace/EPR mismatch. |
| `wsa:MessageAddressingHeaderRequired` | Required addressing Header missing. | Client omitted WS-A or Header stripped by gateway/handler. |
| `wsa:ActionNotSupported` | Action not supported at endpoint. | Wrong action URI, mapping, WSDL/policy, or WS-A namespace. |
| `wsa:DestinationUnreachable` | Destination cannot be routed to target. | `To`, callback URI, resolver/transport; some Faults are optional. |
| `wsa:EndpointUnavailable` | Endpoint temporarily or permanently unavailable. | Availability, policy; Fault may carry `RetryAfter` depending on implementation. |

Some standard Faults are marked **optional** to implement. Therefore, never write clients assuming every Spring-WS server returns these exact Fault codes in every case. If failure happens before addressing mapping (HTTP proxy, XML parser, TLS), the client may receive only an HTTP error or network exception.

### 12.2. SOAP 1.2 `ActionNotSupported` Example

~~~xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
        <env:Subcode>
          <env:Value>wsa:ActionNotSupported</env:Value>
        </env:Subcode>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">
          WS-Addressing Action is not supported
        </env:Text>
      </env:Reason>
      <env:Detail>
        <wsa:ProblemAction>
          <wsa:Action>urn:example:orders:v1/Unknown</wsa:Action>
        </wsa:ProblemAction>
      </env:Detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
~~~

This is an **educational SOAP 1.2 sample**, not guaranteed Spring-WS output. SOAP 1.1 uses `faultcode`/`faultstring`/`detail`; WS-A August 2004 uses different Fault semantics/namespaces. Never force a SOAP 1.1 client to read SOAP 1.2 `env:Subcode`.

### 12.3. When Version Mismatches Do Not Report `ActionNotSupported`

Suppose a client sends an August 2004 `wsa04:Action` Header to a 1.0-only server:

- The server may fail to construct version-matched **Message Addressing Properties**.
- Endpoint mapping may fail to locate any handler.
- The SOAP processor may return `MustUnderstand` if a mandatory Header goes unhandled.
- The security stack may reject the request prior to mapping.
- The client may receive a generic SOAP Fault or HTTP error rather than a specific WS-A Fault.

Thus, **the absence of `ActionNotSupported` does not rule out a version mismatch**. Inspect actual namespaces, mapping/version policy, and where in the pipeline failure occurs.

### 12.4. Reading Faults on the Spring-WS Client

Spring-WS `WebServiceTemplate` uses a fault resolver to handle SOAP Faults, typically raising `SoapFaultClientException` by default. Illustrative pattern:

~~~java
import javax.xml.namespace.QName;
import org.springframework.ws.soap.client.SoapFaultClientException;

try {
    Object response = template.marshalSendAndReceive(
        request,
        callback
    );
    // Validate JAXB response and business status.
} catch (SoapFaultClientException ex) {
    QName code = ex.getFaultCode();

    // Log controlled QName code; avoid dumping raw SOAP
    // containing WS-Security tokens or sensitive data.
    logger.warn("SOAP Fault code={}", code);

    // Application mapper classifies WS-A / security /
    // business Faults by declared QName + detail.
    throw mapRemoteFault(ex);
}
~~~

`template`, `request`, `callback`, `logger`, and `mapRemoteFault` are assumed application components. `javax.xml.namespace.QName` remains a Java SE API—there is no `jakarta.xml.namespace.QName`.

Do not compare `faultstring`/`Reason` English or Vietnamese prose to determine versions; **Fault code QNames, namespaces, and detail schemas** are far more reliable. Likewise, do not treat every HTTP `500` as a SOAP Fault: gateways may return HTML or empty bodies, and TLS failures yield no HTTP response.

## 13. Interoperability with Other SOAP Client Stacks

Spring-WS integrates with JAX-WS/Metro, Apache CXF, Axis, WCF/.NET, and other SOAP clients, yet **each stack has its own WS-A configuration**.

| Partner stack | What you must verify | What not to assume |
| --- | --- | --- |
| JAX-WS/Metro | WS-A feature/annotations, WSDL policy, addressing version, input/output/Fault Actions. | Using JAX-WS guarantees WS-A 1.0 is enabled on every operation. |
| Apache CXF | WS-A interceptors/features and policies, EPRs, SOAP version, security chain. | Automatic support for every working draft namespace. |
| Apache Axis 1/2 | Addressing module/version and serializer. | Same `Action` local name implies same QName. |
| WCF/.NET | `MessageVersion`/`AddressingVersion`, binding type, WS-Policy, anonymous callbacks. | WCF naming guarantees matching Spring-WS defaults. |
| Legacy WSE 3.0 | August 2004 support, reply/address behavior, WS-Security configuration. | Setting `SOAPAction` alone is enough. |
| Spring-WS client | Which `ActionCallback` version, transport, WS-Security interceptors. | Default callback auto-negotiates with the server. |
| Spring-WS server | `AnnotationActionEndpointMapping`, `setVersions`, `@Action`/`@Address`, interceptor order. | Presence in library means it is registered/selected in the app. |

### 13.1. Documentation Saying “Supported” Does Not Prove Wire-Level Interop

Two vendors may both claim “supports WS-Addressing 1.0” yet differ on:

- Whether `MessageID` and `ReplyTo` are mandatory per MEP.
- Published Action URIs or default Action derivation patterns.
- Anonymous/non-anonymous response policy.
- `ReferenceParameters` and `EndpointReference` metadata.
- SOAP 1.1/1.2 and HTTP `SOAPAction` handling.
- Fault codes/details and WS-Security signatures.

Always exchange **real SOAP request/response/Fault samples** and run two-way tests. Compatibility cannot be verified just because `new Addressing10()` compiles.

## 14. Bilateral Compatibility Test Matrix

**One valid SOAP Body with HTTP `200` does not prove WS-A compatibility.** Your suite must test **request namespaces**, **routing**, **output Action**, **`RelatesTo`**, **anonymous/non-anonymous semantics**, **Faults**, SOAP versions, and WS-Security.

### 14.1. Mandatory Test Cases

| Test case | Request / condition | Expected outcome to verify |
| --- | --- | --- |
| Valid WS-A 1.0 | Valid `{http://www.w3.org/2005/08/addressing}Action`, `To`, `MessageID`. | Server picks endpoint; response/Fault uses 1.0 if contracted. |
| Valid August 2004 | `{http://schemas.xmlsoap.org/ws/2004/08/addressing}Action`. | Accepted only if mapping supports 2004; response obeys 2004 semantics. |
| 2004 client → 1.0-only server | 2004 Header with accurate Action URI. | **Not mistakenly processed** as WS-A 1.0; returns error per pipeline/policy. |
| 1.0 client → 2004-only server | 2005/08 Header. | Not misaccepted by local name alone. |
| Prefix change | `wsa` changed to `a`, namespace kept. | Still same QName; routing is prefix-independent. |
| Missing header | Valid SOAP Body, no WS-A Action. | Rejected if WS-A is required; handled per contract if optional. |
| Two Action versions | Both 2004 and 1.0 Headers in one Envelope. | Never picks randomly; duplicate/unsupported policy handles cleanly. |
| Wrong Action URI | Valid WS-A version, `UnknownOperation` URI. | Contractual Fault / no endpoint found; wrong business method never runs. |
| Wrong `To` URI | Right Action, `To` differs from allowed address. | `@Address`/`To` validation rejects or routes per policy. |
| Conflicting `SOAPAction` | HTTP `SOAPAction` differs from WS-A Action. | Behavior matches WSDL/SOAP binding; no silent misroute. |
| Wrong SOAP version | SOAP 1.2 Envelope sent to SOAP 1.1-only binding. | Proper version/transport error; not confused with WS-A 2004. |
| 1.0 anonymous `ReplyTo` | `.../2005/08/addressing/anonymous`. | Response returns on same HTTP exchange per contract. |
| 2004 anonymous `ReplyTo` | `.../2004/08/addressing/role/anonymous`. | 2004-compliant response when supported. |
| Valid non-anonymous `ReplyTo` | Allowlisted callback URI, authenticated peer. | Callback sent to right target with `RelatesTo` and expected action. |
| Invalid non-anonymous `ReplyTo` | Loopback/private host, disallowed redirect. | Server sends no outbound request; returns policy Fault/error. |
| `FaultTo` differs from `ReplyTo` | Both declared. | Fault goes to allowed Fault address, never misdelivered. |
| `MessageID`/`RelatesTo` | Request ID A, response ID B. | Response `RelatesTo` = A; B differs from A for new message. |
| WS-Security signs WS-A Headers | Signature covers Action/`To`/`ReplyTo` per policy. | Passes untampered; fails if signed data is altered. |
| Bad WS-Security | Invalid signature/token/tenant identity. | No business execution or sensitive callbacks. |
| Valid XSD response | XSD-compliant JAXB Body, valid WS-A Headers. | Client unmarshals output and correlates reply. |
| SOAP Fault | Wrong Action/`To` or business exception. | Client classifies SOAP 1.1/1.2 Fault properly without keying on `faultstring`. |
| Retries/timeouts | Side-effecting request with lost response. | No duplicate orders; idempotency handled separately from WS-A. |
| Load/concurrency | Multiple requests with distinct MessageIDs. | No cross-request mixing of `RelatesTo`/`ReplyTo` or metadata. |

**Pass criteria must be defined per partner.** Do not assume 2004/08 tests should pass when a server intentionally accepts only WS-A 1.0, or vice versa. Proper testing proves the server **accepts and rejects according to its published policy**, rather than forcing every version to pass.

### 14.2. Testing the Server with `MockWebServiceClient` and Full SOAP Envelopes

Tests using only `withPayload(...)` normally omit WS-A Headers. When testing **Action namespaces and MessageIDs**, construct full SOAP Envelopes with Spring-WS Test's `RequestCreators.withSoapEnvelope(...)` (available in the 4.1.4 API).

~~~java
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withSoapEnvelope;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

// applicationContext must contain @Endpoint, AnnotationActionEndpointMapping,
// JAXB adapter, SOAP message factory, and any required service stub.
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

String soapXml = """
    <soap:Envelope
        xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
        xmlns:wsa="http://www.w3.org/2005/08/addressing"
        xmlns:ord="urn:example:orders:v1">
      <soap:Header>
        <wsa:To>http://localhost/ws</wsa:To>
        <wsa:Action>urn:example:orders:v1/CreateOrder</wsa:Action>
        <wsa:MessageID>urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321</wsa:MessageID>
      </soap:Header>
      <soap:Body>
        <ord:CreateOrderRequest>
          <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
          <ord:amount>1250000.00</ord:amount>
          <ord:currency>VND</ord:currency>
        </ord:CreateOrderRequest>
      </soap:Body>
    </soap:Envelope>
    """;

client.sendRequest(withSoapEnvelope(new StringSource(soapXml)))
      .andExpect(noFault());
~~~

This is an **illustrative test snippet** using Java text blocks (JDK 15+), Spring-WS Test, JUnit/test context, and contractual JAXB DTOs; it is not a standalone program. `noFault()` verifies only the absence of a SOAP Fault. Add assertions for **response Header QNames, output Action, `RelatesTo`, and Body schema** to confirm full compatibility.

Specifically, `<wsa:To>http://localhost/ws</wsa:To>` must align with your test's `@Address`/mapping. If the server enforces a different `To` policy, supply the agreed URI instead of disabling `To` checks to make tests green.

To test August 2004, create a dedicated fixture updating **both header namespaces and the anonymous URI** whenever `ReplyTo` is present. Never run a global string replace on XML and claim you tested the other version's semantics.

### 14.3. Testing the Client with `MockWebServiceServer`

On the client side, `MockWebServiceServer` verifies that `WebServiceTemplate` produces the expected WS-A `Action`. Spring-WS Test matchers support checking SOAP Header presence by QName.

~~~java
import java.net.URI;
import javax.xml.namespace.QName;

import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

import static org.springframework.ws.test.client.RequestMatchers.soapHeader;
import static org.springframework.ws.test.client.RequestMatchers.anything;

// template and JAXB request are already configured in the test.
MockWebServiceServer server =
    MockWebServiceServer.createServer(template);

server.expect(soapHeader(new QName(
    "http://www.w3.org/2005/08/addressing", "Action"
)));

// Must configure .andRespond(...) with a valid SOAP response
// before executing the request; this shows only the matcher.
~~~

**Do not run this snippet standalone**: a real test requires a response creator (`withPayload` or `withSoapEnvelope`), callback, execution call, and `server.verify()`. `soapHeader(QName)` verifies only that the Header exists; to assert the Action URI value, use a namespace-aware XPath matcher or full XML inspection rather than checking only the local name.

**Important note:** `MockWebServiceServer` replaces the real sender with a mock sender, so it does not prove HTTP/TLS/proxies or non-anonymous callback networking work. Those require real transport integration tests.

### 14.4. Testing Real HTTP and SOAP Messages

For a test SOAP service exposed at `http://localhost:8080/ws`, save the **complete** message from Section 3 to a UTF-8 `request.xml` file and run:

~~~powershell
curl.exe --include --request POST --header 'Content-Type: text/xml; charset=utf-8' --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' --data-binary '@request.xml' "http://localhost:8080/ws"
~~~

The URL, `SOAPAction`, and SOAP Envelope are all **illustrative**; verify against your test server's WSDL `soap:address`, SOAP binding, and XSD. `curl` does not generate WS-A headers: they must already be **inside the SOAP Header of `request.xml`**.

Inspect **HTTP status, SOAP Envelope, response/Fault headers, and correlation logs**. On HTTP `500` with a SOAP Fault, classify by Fault QName; HTML `502`/`504` from a gateway is not a SOAP Fault. On mTLS/TLS handshake failures, there may be no SOAP response at all.

### 14.5. Testing Non-Anonymous `ReplyTo` Requires Real Egress Verification

For out-of-band callbacks, mock endpoint tests are insufficient. Stand up a test-controlled callback receiver, restrict destinations via an allowlist, and verify:

1. Non-anonymous `ReplyTo` is accepted **only when** policy permits.
2. The server makes an outbound call to the exact agreed URI.
3. The SOAP callback carries the right addressing version, output Action, and `RelatesTo`.
4. The callback receiver verifies WS-Security/TLS properly and receives the expected payload schema.
5. `FaultTo` takes its separate path when business/validation Faults occur.
6. Loopback, private, link-local URIs, and prohibited redirects are **never sent**.
7. Outbound failures when the callback network is down are logged and retried/queued per contract without duplicate side effects.

**Never use a third-party external Internet address for callback tests**; use a test-controlled receiver and synthetic data.

## 15. Troubleshooting: Catch Version Mismatches Before Changing Code

| Symptom | Likely cause | Concrete check |
| --- | --- | --- |
| `@Action` method never invoked | WS-A namespace version mismatch, Action URI mismatch, unregistered mapping. | Capture Header QName; inspect `AnnotationActionEndpointMapping` and `setVersions`. |
| Client sends 1.0 Action when partner wants 2004 | Used `new ActionCallback(String)` defaulting to `Addressing10`. | Pass `new Addressing200408()` explicitly and inspect outgoing Headers. |
| Editing prefix still fails | Prefix does not change namespace URI. | Compare `{namespace}Action`, not prefix `wsa`. |
| Valid SOAP Body yet WS-A Fault | Wrong Action/`To`/`MessageID`/`ReplyTo` or policy requires Header. | Inspect SOAP Header, WSDL action metadata, and response policy. |
| HTTP `SOAPAction` right, WS-A Action missing | Two action mechanisms at different layers. | Check `ActionCallback`, not just `SoapActionCallback`. |
| 2004 Header parsed, response ignored by client | Server emitted 1.0 output Headers or wrong `RelatesTo`. | Capture response SOAP Envelope; compare namespace + output Action. |
| `MustUnderstand` Fault | Receiver did not process mandatory Header/role. | QName, actor/role, endpoint mapping, security processors. |
| `ActionNotSupported` Fault | Action URI unmapped or wrong WS-A version. | Compare exact URI, `SOAPAction`, WSDL/policy, and mapping order. |
| `DestinationUnreachable` | Wrong `To`/callback EPR URI or network/policy block. | Separate logical `To` from HTTP address; check egress. |
| Callback sent to unwanted URI | Trusted unvalidated non-anonymous `ReplyTo`/`FaultTo`. | Halt outbound sends; check policy allowlist, security, and audit logs. |
| Server returns success XML, client times out | Non-anonymous policy vs. sync expectation, or dropped response. | Check `ReplyTo`, HTTP status, callback logs, and message correlation. |
| `RelatesTo` fails to find request | New `MessageID` not recorded or mismatched namespace versions. | Compare request `MessageID` and response `RelatesTo` in same version. |
| SOAP 1.2 Fault parser error | Client parsing SOAP 1.1 `faultcode`. | Check SOAP message factory, `Content-Type`, and Fault Code/Subcode. |
| WSDL has `wsam:Action` yet client omits Headers | Action attribute alone does not make WS-A mandatory. | Check WS-Policy `wsam:Addressing`, generator config/features. |
| WCF/Axis interoperability failure | Different vendor default WS-A version or metadata dialect. | Capture full wire SOAP messages; never guess from stack names. |
| WS-Security fails after WS-A upgrade | Signed Header changed QName/URI; WS-Security references broken. | Verify signed parts/policy; re-sign at the right trust boundary. |
| HTTP `404/415` before SOAP mapping | Wrong URL, `Content-Type`, or SOAP version. | Check WSDL `soap:address` and HTTP transport before touching WS-A. |
| Retry creates duplicate orders | Confused `MessageID`/correlation with idempotency key. | Enforce deduplication at business layer with transaction store. |

### 15.1. Outside-In Debugging Procedure

~~~text
1. HTTP endpoint, TLS/certificate, Content-Type, and SOAP version
2. Can the SOAP Envelope be parsed?
3. Is WS-A Header namespace 2004/08 or 2005/08?
4. Do Action URI and To match WSDL/policy/server mapping?
5. Are MessageID, ReplyTo, FaultTo, and anonymous URI in the right version?
6. Check @Action/@Address/AnnotationActionEndpointMapping and precedence
7. Did WS-Security/validation/interceptors reject before the method?
8. Which version, output Action, and RelatesTo do response/Fault use?
9. Can the client parse the response and correlate it to the request?
10. For retries/async: verify callbacks, idempotency, and tracing
~~~

Record **the last layer that still worked** instead of randomly editing HTTP `SOAPAction`, SOAP Body QNames, WS-A Action, and WSDL policies all at once. Changing one group of factors at a time isolates the true root cause.

## 16. Scenario-Based Practice Exercises

### Scenario A — Same Action URI, Different Namespaces

Client A sends:

~~~xml
<a:Action xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing">
  urn:example:orders:v1/CreateOrder
</a:Action>
~~~

Client B sends:

~~~xml
<b:Action xmlns:b="http://www.w3.org/2005/08/addressing">
  urn:example:orders:v1/CreateOrder
</b:Action>
~~~

**Question:** Do the two clients send the same WS-A Action Header?

**Answer:** No, because a QName consists of **namespace + local name**, even though the action URI text and local name are identical. Client A uses August 2004; Client B uses W3C 1.0. Renaming prefixes `a`/`b` does not make them compatible; choose the right `AddressingVersion` on the client and ensure the server supports it.

### Scenario B — Spring-WS Client Using Default Callback

Code:

~~~java
new ActionCallback("urn:example:orders:v1/CreateOrder")
~~~

The WSE 3.0 partner requires namespace `http://schemas.xmlsoap.org/ws/2004/08/addressing`.

**Answer:** Per Spring-WS 4.1.4 Javadoc, the action-only constructor **defaults to `Addressing10`**, producing W3C 1.0 Headers. Change it to `new ActionCallback(URI.create(action), new Addressing200408())`, then test the wire Header XML and response headers. Do not edit only HTTP `SOAPAction`.

### Scenario C — SOAP 1.1 + WS-A 1.0

One team claims “SOAP Envelope 1.1 must use WS-A 2004.” Another proposes a SOAP 1.1 Envelope with `http://www.w3.org/2005/08/addressing` Headers.

**Answer:** WS-A 1.0 SOAP Binding is designed for both SOAP 1.1 and SOAP 1.2; these are **two independent version axes**. Check the actual WSDL SOAP binding, media type, and WS-A policy rather than inferring WS-A version from the Envelope namespace.

### Scenario D — WSDL Has `wsam:Action`, Yet Client Omits Headers

The WSDL has:

~~~xml
<wsdl:input
    message="tns:CreateOrderInput"
    wsam:Action="urn:example:orders:v1/CreateOrder"/>
~~~

but no policy indicates WS-A is mandatory. A JAX-WS client sends a valid Body with no WS-A Headers.

**Answer:** `wsam:Action` alone does not automatically mean WS-A is **required**. Check the **WS-Policy assertion `wsam:Addressing`**, binding profile, and agreed contract. If the server genuinely requires WS-A, publish/configure that requirement explicitly and test the client generator.

### Scenario E — `ReplyTo` Carries the Old Version's Anonymous URI

A client emits a 2005/08 `wsa:ReplyTo` QName, yet child `wsa:Address` still contains:

~~~text
http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous
~~~

**Answer:** This **mixes semantics across two versions**. The WS-A 1.0 anonymous URI is `http://www.w3.org/2005/08/addressing/anonymous`. Never change only the Header QName; update the EPR address and related parts for the new version.

### Scenario F — Response Returned in the Wrong Version

The server supports both versions in inbound mapping. An August 2004 client sends a valid request, and the server returns a valid XML Body, yet `RelatesTo` uses the 2005/08 namespace.

**Answer:** **Incomplete compatibility.** Verify outbound WS-A version, output Action, `RelatesTo`, anonymous URI, and client correlation. Test with a real legacy client or partner SOAP response fixture to catch outbound mapping bugs.

### Scenario G — Out-of-Band Callback to an Internal Address

An unauthenticated request carries:

~~~xml
<wsa:FaultTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>http://127.0.0.1:8081/private</wsa:Address>
</wsa:FaultTo>
~~~

**Answer:** Never send a Fault to that address. It is an **untrusted destination** posing an SSRF risk. Authenticate/authorize first and enforce allowlists and URL/IP/redirect/egress policies per your Spring-WS implementation before sending out-of-band messages. XML schema validation alone is insufficient.

### Scenario H — Retry After Timeout

A `CreateOrder` request is sent with `MessageID=A`; the server creates the order, but the response is lost. The client wants to retry with `MessageID=B` and a **new idempotency key**, assuming “new message means new business request.”

**Answer:** Separate **message identity** from **business intent**. Retrying the same intent must keep the idempotency key and look up/store results server-side to avoid duplicate orders. Whether `MessageID` changes or stays the same follows retransmission/contract rules, but it never replaces idempotency protection.

## 17. Upgrade Plan from August 2004 to W3C 1.0

Upgrading WS-A versions in a live system is not a one-line namespace edit on SOAP XML. Proceed in stages:

### 17.1. Audit Current State

Inventory everything:

- Which clients send August 2004 and which already send WS-A 1.0.
- Which backends require anonymous responses and which use callbacks.
- Published input/output/Fault Action URIs, WSDL bindings, and WS-Policy dialects.
- `@Action`, `@Address`, `AnnotationActionEndpointMapping`, and `setVersions` on Spring-WS servers.
- Client `ActionCallback` constructors/configs, WCF bindings, and partner SOAP handlers.
- WS-Security/WS-A interceptor ordering and which Headers are in XML Signature references.
- Both **success and Fault** message fixtures for both versions.
- Correlation/`MessageID`/`RelatesTo` logs used in incident triage.

Do not rely on a stale WSDL saved on a developer's laptop; pull the **deployed environment's published WSDL** and its attached policies/imports.

### 17.2. Define a Rollout Strategy

| Strategy | When appropriate | Risks |
| --- | --- | --- |
| Server temporarily supports both 2004 and 1.0 | Clients migrate in waves; mapping supports both versions. | Response version/policy must match each client; security must not be weakened. |
| Two logical endpoints or gateway routes | Need strict separation of legacy and modern clients. | More configuration, WSDLs, certificates, and monitoring to manage. |
| Verified WS-A translating gateway | Legacy clients cannot be updated immediately. | Must translate EPRs, `MessageID`, `RelatesTo`, signatures, and non-anonymous callbacks; high security risk if doing naive XML rewrites. |
| Big-bang single-version cutover | All partners tested and able to switch together. | Causes downtime if even one client remains unmigrated. |

Choose based on partner count, legacy coupling, WS-Security policies, callbacks, and acceptable risk.

### 17.3. Pre-Cutover Testing

Concrete steps:

1. Preserve snapshots of WSDL/XSD contracts and **redacted** captured SOAP fixtures.
2. Add W3C 1.0 tests covering input/output/Fault Actions, `MessageID`/`RelatesTo`, `To`, and `ReplyTo`.
3. Add negative tests confirming the 2004 namespace is accepted only when policy permits.
4. Test Spring-WS, JAX-WS/Metro, CXF, and WCF/.NET clients against real WSDLs/Policies.
5. Test SOAP 1.1/1.2 and HTTP status/Fault classification.
6. Verify WS-Security signs the right Headers after version upgrade; never modify signed XML.
7. Test out-of-band callbacks, egress allowlists, TLS/mTLS, and `FaultTo`.
8. Preserve timeout/retry/idempotency semantics so WS-A upgrades never cause duplicate side effects.
9. Deploy canary/partner opt-in where appropriate; monitor Fault rates and endpoint mapping errors.
10. Keep a tested version/route rollback path ready.

### 17.4. Migration Completion Criteria

A migration is **complete only when**:

- All clients under the new contract emit the WS-A 1.0 namespace accurately.
- The server parses requests and returns responses/Faults with the right version, output Action, and `RelatesTo`.
- Published WSDLs/policies match live behavior without contradicting HTTP `SOAPAction`.
- No security path permits untrusted `ReplyTo`/`FaultTo` URIs.
- Legacy clients are migrated, isolated on dedicated routes, or scheduled with clear sunset dates.
- Logs/metrics distinguish WS-A version mismatches from business SOAP Faults and transport failures.
- XSD/WSDL/JAXB/WS-Security/certificate/interoperability suites all pass in representative environments.

## 18. Final Checklist and Reference Specs

### 18.1. Bilateral Compatibility Verification Checklist

| Check | Pass condition |
| --- | --- |
| WS-A version agreed? | Explicitly **2004/08** or **W3C 1.0**, never vague “WS-A enabled.” |
| Header namespaces exact? | `Action`/`To`/`MessageID`/`RelatesTo`/`ReplyTo`/`FaultTo` have version-matched QNames. |
| No prefix confusion? | Parsers/mappings match QName namespace URIs, not prefix `wsa`. |
| WSDL/WS-Policy matches contract? | Input/output/fault Actions, addressing requirement, and reply policy are explicit. |
| SOAP version kept independent? | SOAP 1.1/1.2, `Content-Type`, and Fault structure match binding. |
| HTTP `SOAPAction` consistent? | Checked against `wsa:Action` and WSDL SOAP binding where required. |
| Spring-WS client picks version? | `ActionCallback` explicitly uses `Addressing10`/`Addressing200408`. |
| Spring-WS server picks version? | `AnnotationActionEndpointMapping` and `setVersions` match partner needs. |
| No competing mappings? | `@Action`, `@PayloadRoot`, and `@SoapAction` cannot misroute due to precedence. |
| `To` and endpoint address valid? | Logical `To` matches policy/reverse proxy/`@Address` if used. |
| Message correlation works? | Reply carries output Action/`RelatesTo`; `MessageID` differs per message identity. |
| Anonymous URI matches version? | 2004/08 and 1.0 URIs never mixed. |
| Callbacks sent only to trusted targets? | Allowlist/destination policy, egress controls, TLS/mTLS, and auth enforced. |
| WS-Security protects critical Headers? | Signatures verified with right scope; signed Headers never mutated post-signing. |
| SOAP Faults classified properly? | Fault QName/Code/Detail per version, not keyed on `faultstring`. |
| Idempotency independent of WS-A? | Timeouts/retries do not duplicate transactions thanks to business logic. |
| Bilateral tests executed? | Request, response, Fault, negative version, and cross-stack client tests pass. |
| Migration/rollback plan ready? | Version changes include canary rollout, monitoring, and rollback path. |

### 18.2. Authoritative References

These official sources verify namespaces, semantics, and version-specific APIs:

- **W3C — [WS-Addressing Member Submission, 10 August 2004](https://www.w3.org/submissions/ws-addressing/)**: August 2004 namespace, anonymous URI, and historical message properties.
- **W3C — [WS-Addressing 1.0 Core](https://www.w3.org/TR/ws-addr-core/)**: endpoint references and Message Addressing Properties.
- **W3C — [WS-Addressing 1.0 SOAP Binding](https://www.w3.org/TR/ws-addr-soap/)**: SOAP Header representation, processing rules, and addressing Faults.
- **W3C — [WS-Addressing 1.0 Metadata](https://www.w3.org/TR/ws-addr-wsdl/)**: `wsam:Action`, WSDL 1.1/2.0, `wsam:Addressing`, and response policies.
- **Spring-WS — [Reference 4.1.4, WS-Addressing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)**: `AnnotationActionEndpointMapping`, `@Action`, `ActionCallback`, and out-of-band replies.
- **Spring-WS — [ActionCallback API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/addressing/client/ActionCallback.html)**: constructors, default version, `To`/`ReplyTo`/`FaultTo`, and `MessageID` strategy.
- **Spring-WS — [AddressingVersion package 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/version/package-summary.html)**: `Addressing10` and `Addressing200408`.
- **Spring-WS — [AbstractAddressingEndpointMapping API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/server/AbstractAddressingEndpointMapping.html)**: `setVersions`, callback `messageSenders`, and interceptor ordering.
- **Spring-WS — [RequestCreators API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/RequestCreators.html)**: `withSoapEnvelope` for testing full SOAP Headers.

Reference links specify the Spring-WS version because APIs and defaults can evolve. For any live system, the **actual JARs, WSDL, and runtime SOAP messages** determine what must be verified.

### Key Takeaways

- **WS-Addressing August 2004** uses `http://schemas.xmlsoap.org/ws/2004/08/addressing`; **W3C WS-Addressing 1.0 (May 2006)** uses `http://www.w3.org/2005/08/addressing`. Two `wsa:Action` QNames from different versions **are not equivalent**.
- **SOAP 1.1/1.2, WS-A 2004/1.0, WSDL/XSD, and HTTP are four independent axes**. Never infer WS-A version from SOAP version, HTTP status, or operation name.
- **Compatibility must be bilateral**: the client sends matching `Action`/`To`/`MessageID`/`ReplyTo`, and the server handles them properly and returns outputs/Faults with version-consistent `Action`/`RelatesTo`, anonymous URIs, and security policies.
- **Spring-WS `ActionCallback` defaults to `Addressing10`** when given only an action; pass `new Addressing200408()` explicitly for August 2004 partners. Server `AnnotationActionEndpointMapping` in documented versions supports both, though active configuration must be verified.
- **`wsam:Action` in WSDL does not automatically make WS-A mandatory**; verify WS-Policy, HTTP `SOAPAction`, binding, and client generator settings.
- **Non-anonymous `ReplyTo`/`FaultTo` is a trust boundary**: enforce destination allowlists, WS-Security/TLS, egress controls, and SSRF protection before sending callbacks.
- **`MessageID`/`RelatesTo` assist message correlation without replacing idempotency or authorization**. Testing responses, SOAP Faults, timeouts/retries, and cross-stack clients is mandatory during version upgrades.
