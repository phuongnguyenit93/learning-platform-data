# mustUnderstand, actor, role, and Header Processing Responsibility in SOAP

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **SOAP Header**, **header block**, and **SOAP Body**, and explain why intermediaries need to process headers separately from the business payload.
- Accurately understand the meaning of `mustUnderstand` in SOAP 1.1 and SOAP 1.2: **a receiving node matching the target role must understand and process a mandatory header**, or else generate a SOAP Fault.
- Distinguish SOAP 1.1's `actor` attribute from SOAP 1.2's `role`; recognize predefined role URIs and default values.
- Identify the responsibilities of the **sender**, **intermediary**, and **ultimate receiver** when a message traverses multiple systems.
- Know the meaning of `relay` in SOAP 1.2 and the limitations of header forwarding mechanisms.
- Apply these rules to **Spring Web Services (Spring-WS)** services developed **contract-first** with XSD/WSDL, JAXB, interceptors, WS-Security, and SOAP Faults.

## 1. Why Does SOAP Need Headers?

SOAP is an XML-based message exchange protocol. **Body** carries the primary business data (e.g., `GetOrderRequest`), whereas **Header** contains supplementary blocks that support message processing: security, routing, request correlation, transactions, policies, or flow tracking.

Example of a SOAP 1.1 message:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:trk="urn:example:tracking:v1">
    <soap:Header>
        <trk:CorrelationId soap:mustUnderstand="0">req-2026-001</trk:CorrelationId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

In this example:

- `soap:Envelope` is the root element of the message.
- `soap:Header` is where **header blocks** reside. `trk:CorrelationId` is a header block because it is a *direct child element* of `Header`.
- `soap:Body` contains the business payload `ord:GetOrderRequest`.
- `soap:mustUnderstand="0"` indicates that the `CorrelationId` header is not mandatory to understand under `mustUnderstand` rules.

Do not confuse **SOAP Header** with **HTTP header**. `soap:Header` resides *inside the XML Envelope*, whereas fields like `Content-Type` or `SOAPAction`, when used, belong to the HTTP transport layer. Also do not confuse a header block with elements nested deeper inside it: SOAP processing attributes attach to the **header block**, not automatically to every child element.

### Message Flow with an Intermediary

```text
Caller Application
        |
        v
SOAP client ----[Envelope + Header + Body]----> Gateway
                                             (intermediary)
                                                    |
                                           process targeted headers
                                                    |
                                                    v
                                              SOAP endpoint
                                           (ultimate receiver)
                                                    |
                                              process business logic
```

The gateway and the final endpoint may **not share the same responsibilities**. A header containing a security policy for the gateway does not necessarily need to be interpreted by the business endpoint, and vice versa. The `actor`/`role` attribute specifies **which node type or role** the header targets, while `mustUnderstand` specifies the **understanding/processing obligation** of that targeted node.

## 2. Header Blocks, Namespaces, and SOAP Processing Attributes

SOAP control attributes must belong to the **namespace of the corresponding SOAP version**. They appear on the header block element, for example:

```xml
<sec:Security
    xmlns:sec="urn:example:security:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:mustUnderstand="1"
    soap:actor="http://schemas.xmlsoap.org/soap/actor/next">
    <sec:Token>example-token</sec:Token>
</sec:Security>
```

This is a **custom security header illustration**; `sec:Security` in this example is not standard WS-Security syntax. Note that `soap:mustUnderstand` and `soap:actor` belong to the **SOAP 1.1** Envelope namespace, not the `sec` namespace. Using the same attribute names without the SOAP prefix changes the meaning:

```xml
<!-- Not equivalent: mustUnderstand here is not in the SOAP namespace -->
<sec:Security xmlns:sec="urn:example:security:v1"
              mustUnderstand="1"/>
```

A SOAP node must inspect the **qualified name** of the attribute (namespace URI and local name), not just the displayed string. Similarly, the header name `sec:Security` is identified by the namespace URI + `Security` pair; the prefix `sec` can change without altering the element's identity.

## 3. mustUnderstand: Requiring Header Understanding and Processing

`mustUnderstand` is an attribute on a **header block** that lets the sender tell the targeted SOAP node: *This header is a mandatory precondition for properly processing the message*.

### 3.1. Valid Values by Version

| Detail | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope Namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Attribute | `env:mustUnderstand` | `env:mustUnderstand` |
| Value meaning mandatory | `"1"` | `"true"` or `"1"` |
| Value meaning optional | `"0"` | `"false"` or `"0"` |
| When omitted | Equivalent to optional | Equivalent to optional |
| When target node does not understand a mandatory header | Generates SOAP Fault with code `MustUnderstand` | Generates SOAP Fault with `env:Code/env:Value` set to `env:MustUnderstand` |

**Do not use `mustUnderstand="true"` in SOAP 1.1**: SOAP 1.1 specifies `"0"` or `"1"`. In SOAP 1.2, this attribute follows the XML Schema boolean representation and accepts `true`/`false` or `1`/`0`.

### 3.2. Conditions Triggering Mandatory Processing

The core rule consists of two **simultaneous** conditions:

1. The header block is **targeted at** the current SOAP node (via `actor` or `role`).
2. The header block has `mustUnderstand` set to **true**.

When both hold, the node must **understand and process the header according to its defined semantics**, or generate a `MustUnderstand` SOAP Fault. It must not silently ignore the header and continue processing the body as if the header were absent.

If `mustUnderstand` is false or absent, SOAP does not force the node to understand that header under this rule. However, *optional at the protocol level* does not mean *unimportant to business logic*: application policies may still require processing, checking, or rejecting the message for their own reasons.

If a mandatory header is addressed to **another node**, it does not force the current node to throw a `MustUnderstand` Fault merely because the current node does not understand its contents. Message forwarding must still follow the SOAP processing model.

### 3.3. "Understanding" Is More Than Reading XML

"Understanding" a header is not merely being able to parse its XML or allowing the element in a schema. The node must have software that enforces the **processing semantics of the header**.

For example, a header requiring signature verification is not considered processed simply because the gateway read the `Security` element name. The gateway must perform the corresponding verification step. If the node does not support that type of mandatory header, a `MustUnderstand` error is appropriate; if it supports it yet the signature is **invalid**, that is a processing or security error per the applicable specification, and should not be misclassified by default as "did not understand header."

> `mustUnderstand="1"` does not make a header more secure. The attribute only expresses a **processing obligation**; real security depends on verifying signatures, tokens, timestamps, certificates, trust policies, and appropriate safeguards.

## 4. SOAP 1.1: actor Identifies the Node Receiving the Header

In **SOAP 1.1**, the `soap:actor` attribute indicates the intended SOAP actor to process the header. Its value is a URI; the system must have a way of identifying which roles each node fulfills.

### 4.1. Three Common Scenarios

**No `actor`:** the header is targeted at the **ultimate receiver**, the final destination node of the SOAP path.

```xml
<trk:CorrelationId
    xmlns:trk="urn:example:tracking:v1"
    soap:mustUnderstand="1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    req-2026-001
</trk:CorrelationId>
```

**`actor="http://schemas.xmlsoap.org/soap/actor/next"`:** the header is targeted at the **next SOAP node** along the message processing path. This is a special actor URI defined by SOAP 1.1.

```xml
<gw:GatewayPolicy
    xmlns:gw="urn:example:gateway:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:actor="http://schemas.xmlsoap.org/soap/actor/next"
    soap:mustUnderstand="1">
    enforce-policy-v1
</gw:GatewayPolicy>
```

**`actor="urn:example:roles:audit-gateway"`:** the header is targeted at a node fulfilling an application-defined actor. This URI does not create a network route by itself; only a node designed/configured to act in that role is an appropriate processor.

```xml
<aud:AuditContext
    xmlns:aud="urn:example:audit:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:actor="urn:example:roles:audit-gateway"
    soap:mustUnderstand="1">
    order-read
</aud:AuditContext>
```

### 4.2. Responsibilities of an Intermediary in SOAP 1.1

An intermediary processes header blocks **targeted at itself**. If such a header has `mustUnderstand="1"` and the intermediary cannot understand and process it, it must return a SOAP Fault. When the intermediary forwards the message, headers it has already consumed for itself are not automatically kept as if unprocessed; if results need to be passed downstream, the protocol mechanism may generate appropriate headers for the next hop.

Note: `actor/next` means **the next processing node**, not "only the first gateway in every system" or "the final endpoint." When a message traverses multiple hops, an `actor/next` header left on the forwarded message would target the subsequent hop.

## 5. SOAP 1.2: role Replaces actor, Adding relay

SOAP 1.2 uses the `env:role` attribute (not `env:actor` as in SOAP 1.1). Target node identification is clearer thanks to **standard role URIs**:

| SOAP 1.2 Role | URI | Meaning |
| --- | --- | --- |
| `next` | `http://www.w3.org/2003/05/soap-envelope/role/next` | Any SOAP node receiving and processing the message along the path can play this role, including intermediaries and the ultimate receiver. |
| `ultimateReceiver` | `http://www.w3.org/2003/05/soap-envelope/role/ultimateReceiver` | The final destination node. This is also the default role when a header block omits `role`. |
| `none` | `http://www.w3.org/2003/05/soap-envelope/role/none` | No SOAP node is permitted to process the header in this role. Useful for carrying data across hops without targeting any node for processing. |
| Custom role | E.g., `urn:example:roles:security-gateway` | Only nodes fulfilling the system-defined role are intended processors. |

SOAP 1.2 **does not define** an `actor` attribute on headers in the SOAP 1.1 sense. Conversely, SOAP 1.2's `role` and `relay` are not equivalent control attributes in SOAP 1.1.

### 5.1. Custom Role Example

```xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:gw="urn:example:gateway:v1"
    xmlns:ord="urn:example:orders:v1">
    <env:Header>
        <gw:Policy
            env:role="urn:example:roles:security-gateway"
            env:mustUnderstand="true">policy-v1</gw:Policy>
    </env:Header>
    <env:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </env:Body>
</env:Envelope>
```

If the gateway is configured to act in the `urn:example:roles:security-gateway` role, it must understand and process `gw:Policy`. If the gateway does not fulfill that role, `mustUnderstand="true"` alone **does not obligate the gateway to process** the header.

### 5.2. relay in SOAP 1.2

SOAP 1.2 introduces the `env:relay` attribute on header blocks to control **forwarding of unprocessed headers** at an intermediary. This attribute takes a boolean value, typically written `"true"` or `"false"` (also `"1"` or `"0"`). When omitted, the default is false.

Example:

```xml
<diag:TraceContext
    xmlns:diag="urn:example:diagnostics:v1"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:role="urn:example:roles:observability"
    env:mustUnderstand="false"
    env:relay="true">
    trace-abc
</diag:TraceContext>
```

An intermediary that is targeted yet **does not process** this optional header may be required to forward it under the `relay` rules so downstream hops still have a chance to use it. For headers not targeted at the current intermediary, forwarding also depends on general SOAP relay and path rules.

Keep these distinctions clear:

- `mustUnderstand` determines **when a targeted node is required to understand/process**.
- `role` determines **who the header is targeted at**.
- `relay` governs **retaining/forwarding an unprocessed header** as the message passes through an intermediary.

`relay="true"` **does not remove the obligation** to process a `mustUnderstand="true"` header targeted at the current node. An intermediary cannot arbitrarily forward a mandatory header it does not understand just to avoid a `MustUnderstand` error.

## 6. Decision Workflow for Processing a SOAP Header

Each SOAP node must determine its own roles and select the header blocks targeted at it. You can follow this mental model:

```mermaid
flowchart TD
    A[Receive SOAP Envelope] --> B[Identify SOAP version and node's roles/actors]
    B --> C[Read a header block]
    C --> D{Header targeted at current node?}
    D -- No --> E[Do not process as target header; apply forwarding rules]
    D -- Yes --> F{Does node understand and support header?}
    F -- Yes --> G[Process according to header semantics]
    F -- No --> H{mustUnderstand = true?}
    H -- Yes --> I[Generate MustUnderstand SOAP Fault]
    H -- No --> J[May ignore; if forwarding, follow SOAP rules]
    E --> K[Continue with next header]
    G --> K
    J --> K
    K --> L{More headers?}
    L -- Yes --> C
    L -- No --> M[Continue processing message once mandatory requirements are met]
```

The diagram illustrates decisions regarding **header comprehension**. If a node understands the header yet **processing fails** (e.g., invalid token, mismatched signature), the message may still need to halt and emit another appropriate SOAP Fault depending on the specification and policy.

### 6.1. Quick Decision Table

| Targeted at Current Node? | `mustUnderstand` | Node Understands and Can Process? | Outcome per mustUnderstand Rules |
| --- | --- | --- | --- |
| Yes | True | Yes | Must perform mandatory processing; proceed if successful. |
| Yes | True | No | **Must generate a `MustUnderstand` Fault.** |
| Yes | False/omitted | No | SOAP does not force `MustUnderstand`; may ignore per policy. |
| Yes | False/omitted | Yes | May process as needed or per application rules. |
| No | True | No | Does not raise `MustUnderstand` just because current node doesn't understand it; route/forward per protocol. |
| No | False/omitted | Any | No processing obligation under `mustUnderstand` at this node. |

Never infer that **any header with mustUnderstand=true must be processed by every node**. Being targeted via `actor`/`role` is essential.

## 7. Real-World Example: client → gateway → endpoint

Suppose an application sends an order-lookup request through a security gateway before reaching the business endpoint.

### 7.1. SOAP 1.1: Mandatory Header for the Next Hop

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:gw="urn:example:gateway:v1"
    xmlns:ord="urn:example:orders:v1"
    xmlns:trk="urn:example:tracking:v1">
    <soap:Header>
        <gw:GatewayPolicy
            soap:actor="http://schemas.xmlsoap.org/soap/actor/next"
            soap:mustUnderstand="1">validate-client</gw:GatewayPolicy>
        <trk:CorrelationId soap:mustUnderstand="0">req-001</trk:CorrelationId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Explanation:

1. **Client:** marks `gw:GatewayPolicy` with `actor/next` and `mustUnderstand="1"` because the gateway policy is a mandatory precondition before processing the request. `trk:CorrelationId` has no actor, so it defaults to targeting the ultimate receiver.
2. **Gateway:** is the next SOAP node, so `gw:GatewayPolicy` targets it. If it does not support `GatewayPolicy`, the gateway must generate a `MustUnderstand` SOAP Fault. If it understands it, the gateway enforces the policy; if validation fails, it returns an appropriate error.
3. **Forwarding:** once the gateway has processed `GatewayPolicy` successfully, the forwarded message should not accidentally force the backend to reprocess the same mandatory header as an unresolved `actor/next`. Removing or replacing headers must obey SOAP forwarding rules and system policies.
4. **Final endpoint:** receives the `ord:GetOrderRequest` payload and the `trk:CorrelationId` header addressed to it. Since `mustUnderstand="0"`, the endpoint not understanding the correlation ID does not automatically trigger a `MustUnderstand` error; the application can still require this header under its own policy.

The `gw:GatewayPolicy` header is a custom training example. In real integrations implementing WS-Security, use the proper header structure and token/signature standards from the applicable WS-Security profile.

### 7.2. SOAP 1.2: Explicit Role and Relay Header

```xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:gw="urn:example:gateway:v1"
    xmlns:obs="urn:example:observability:v1"
    xmlns:ord="urn:example:orders:v1">
    <env:Header>
        <gw:GatewayPolicy
            env:role="urn:example:roles:security-gateway"
            env:mustUnderstand="true">validate-client</gw:GatewayPolicy>
        <obs:Trace
            env:role="urn:example:roles:observability"
            env:mustUnderstand="false"
            env:relay="true">trace-001</obs:Trace>
    </env:Header>
    <env:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </env:Body>
</env:Envelope>
```

In this example, the gateway **must be configured to act in** the `urn:example:roles:security-gateway` role so the policy header targets it. The Trace header uses a different role and `relay=true` to support forwarding if unprocessed. Whether the header reaches an observability node still depends on the SOAP path, the roles each node assumes, and each intermediary's processing rules; `role` is not an HTTP routing address.

## 8. When Is a MustUnderstand SOAP Fault Generated?

A node targeted by a mandatory header that does not understand the header's semantics must **halt the corresponding processing flow** and generate a `MustUnderstand` SOAP Fault. Fault syntax differs between SOAP 1.1 and SOAP 1.2.

### 8.1. SOAP 1.1 Fault

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:MustUnderstand</faultcode>
            <faultstring>Mandatory GatewayPolicy header is not supported</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

In SOAP 1.1, `faultcode` holds the QName `soap:MustUnderstand`; `faultstring` provides a textual reason. A SOAP Fault belongs inside **Body**, never directly inside Header. This error concerns the header comprehension obligation and **does not directly imply** that a token or signature failed verification.

### 8.2. SOAP 1.2 Fault

```xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">
    <env:Body>
        <env:Fault>
            <env:Code>
                <env:Value>env:MustUnderstand</env:Value>
            </env:Code>
            <env:Reason>
                <env:Text xml:lang="en">Mandatory header is not supported</env:Text>
            </env:Reason>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

SOAP 1.2 uses `env:Code` and `env:Reason` instead of `faultcode` and `faultstring`. SOAP 1.2 can also include the standard `env:NotUnderstood` header to pinpoint which header block was not understood per the spec. For compatibility, clients must parse Faults according to the **exact Envelope version**, rather than applying a single XPath extracting `faultcode` across both versions.

### 8.3. Distinguishing MustUnderstand from Other Errors

| Scenario | Appropriate Classification |
| --- | --- |
| Mandatory header targets the node, yet the node does not implement its semantics. | SOAP `MustUnderstand`. |
| Node understands the signature header, yet signature verification fails. | Security error per policy/WS-Security (corresponding SOAP Fault), not `MustUnderstand` by default. |
| Malformed header XML, wrong SOAP Envelope version, or unparseable message. | Syntax/version/message error; do not equate with `MustUnderstand`. |
| Body violates the contract XSD after reading the message. | Validation/payload error per service mechanism, not necessarily `MustUnderstand`. |
| Endpoint processes the header cleanly, yet business data does not exist. | Business error or business SOAP Fault depending on the contract. |

## 9. Connection to Spring Web Services and Contract-First

In the `SPRING_WEB_SERVICES` module, we build SOAP services using a **contract-first** approach: designing XSDs for payloads, publishing or maintaining WSDLs, mapping XML via JAXB, and handling requests with Spring-WS endpoints. Recognize the responsibility boundaries:

| Layer | Typical Responsibility for SOAP Headers |
| --- | --- |
| **XSD/WSDL contract** | Describes payload elements and data types; WSDL can describe headers carried by the binding and how parties exchange messages. WSDL/XSD alone does not replace runtime header processing rules. |
| **SOAP message/stack** | Recognizes Envelope version, Header/Body sections, and SOAP processing rules, including `mustUnderstand` requirements when applicable. |
| **Intermediary/gateway** | Assumes configured actors/roles, processes headers targeted at it, generates Faults, or forwards per protocol. |
| **Spring-WS interceptor** | Processes requests before/after the endpoint; well-suited for security checks, logging/correlation, header inspection, and shared policies. |
| **Spring-WS endpoint** | Processes the business payload once message preconditions are met; may access headers when business logic genuinely needs them. |
| **JAXB** | Maps the XML payload (and configured types) to Java objects; does not automatically verify that all SOAP headers were understood/processed. |
| **SOAP client** | Constructs the Envelope and required headers per the agreed contract, SOAP version, role/actor, and security policy. |

### 9.1. Endpoints and Headers Are Not the Same Problem

Example of an endpoint mapped by payload root:

```java
@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        // Process business logic after required message validation/processing steps.
        GetOrderResponse response = new GetOrderResponse();
        // Populate return data according to the project's JAXB model.
        return response;
    }
}
```

This Java snippet only illustrates **endpoint routing by payload**, assuming corresponding JAXB types are defined. `@PayloadRoot` does not guarantee that all mandatory SOAP headers have been processed, nor does it replace security mechanisms. Never equate "routed to the right endpoint" with "header requirements satisfied."

### 9.2. Where Headers Are Handled in an Application

A practical Spring-WS design typically divides work as follows:

1. **SOAP client** builds headers with the right namespace and `mustUnderstand` value, without mixing SOAP 1.1/1.2 attributes.
2. **Gateway (if present)** identifies the actors/roles it actually fulfills, validates mandatory headers targeting it, and forwards the message securely.
3. **Security interceptor** (e.g., an interceptor using WSS4J when implementing WS-Security) verifies requirements such as signatures, timestamps, or tokens before permitting business operations. Verify configuration for version, validators, keys/certificates, and Fault handling.
4. **Custom interceptor** or SOAP message processor handles specialized headers such as correlation, transactions, or custom policies. Ensure it matches exact namespace/local name and behaves explicitly when unsupported.
5. **Endpoint** focuses on the authorized payload; if header data is needed, use the header-access API suitable for your Spring-WS version.
6. **Client and server** test cases with/without headers, wrong roles, wrong namespaces, unrecognized mandatory headers, and invalid security headers.

Whether `mustUnderstand` is handled **automatically** in a specific application depends on the SOAP stack, message handlers, interceptors, and deployment configuration. Do not assume that merely configuring a WSDL or registering any interceptor causes Spring-WS to automatically enforce every custom header.

### 9.3. WS-Security Is Not Just a Header Label

In security integrations, the WS-Security header carries standard structures such as tokens, timestamps, signatures, or reference elements to verify. If the sender marks the security header as mandatory for the receiving node, the node cannot simply recognize the header name and treat it as understood.

Checks typically include: allowed algorithms/policies, token validity, certificates and trust chains, signature integrity, time bounds, and replay prevention per policy. **Security verification failures** must be handled via the corresponding security error mechanism; `MustUnderstand` is strictly for cases where the node cannot understand/process the semantics of a mandatory header.

Thus, the three mechanisms serve distinct purposes: **XSD validation** ensures contract data validity; **mustUnderstand** forces the target node to handle a header; **WS-Security** verifies actual security requirements.

## 10. Common Misconceptions That Cause Integration Failures

### "If a header has mustUnderstand=true, every hop must understand it"

False. Only SOAP nodes **targeted** by `actor`/`role` carry that obligation. A security header intended for a custom gateway role does not automatically have to be understood by the downstream business endpoint.

### "Renaming actor and role to each other is enough"

Incorrect. `actor` is a SOAP 1.1 attribute; `role` is a SOAP 1.2 attribute. The Envelope namespace, valid `mustUnderstand` values, standard role URIs, and SOAP Fault structures all differ.

### "Putting a role URI in XML makes the gateway receive the message"

No. `actor`/`role` designates **SOAP-level header processing responsibility**; they do not replace DNS, URLs, HTTP routing, or gateway configuration. A custom role only takes effect when a node is configured to act in that role.

### "A header with mustUnderstand=false must be ignored"

No. It simply does not mandate processing under the `mustUnderstand` mechanism. A node can still understand/process the header, and the application may enforce its own policies.

### "relay=true removes the need to understand a mandatory header"

No. If the current node is targeted by a mandatory header it does not understand, it cannot use `relay` as a way to dodge the error. SOAP 1.2's `relay` governs forwarding of **unprocessed** headers under protocol rules.

### "Declaring a header in WSDL guarantees safety"

No. WSDL describes the contract; runtime execution must still validate namespaces, roles, `mustUnderstand` values, forwarding rules, and actual security mechanisms.

## 11. SOAP Header Interoperability Testing

When testing Spring-WS endpoints or integrated systems, construct **real SOAP messages** and inspect both responses and intermediary behavior. Invoking the endpoint's Java method directly bypasses many SOAP processing mechanisms.

| Test Scenario | What to Observe |
| --- | --- |
| Mandatory header, matching role, node supports it. | Header is processed; request only continues when mandatory conditions succeed. |
| Mandatory header, matching role, node does not support it. | Emits `MustUnderstand` SOAP Fault; does not silently ignore. |
| Mandatory header targeting a different role. | Current node does not emit `MustUnderstand` merely for not understanding it; observe forwarding. |
| Optional header, matching role, node does not support it. | Not forced to return `MustUnderstand`; application behavior must be intentional. |
| SOAP 1.1 using `actor/next`. | Next node assumes processing duty; inspect forwarding behavior after processing. |
| SOAP 1.2 using role `none`. | No node processes it as a header targeting that role; observe relay rules. |
| SOAP 1.2 with `relay=true` on unprocessed header. | Verify whether the header is forwarded per SOAP rules at each relevant hop. |
| Sending header with wrong SOAP namespace or version. | Verify parser/stack rejects it or does not treat it as a valid control attribute; never silently misinterpret. |
| WS-Security header recognized, yet verification fails. | Proper security error returned, not `MustUnderstand` by default. |
| Mismatched SOAP 1.1 service and SOAP 1.2 client. | Clear version/binding error instead of misprocessing content. |

During testing, record at minimum: **SOAP version**, Envelope and header namespaces, **actors/roles assumed by each node**, `mustUnderstand`/`relay` values, processing node/hop, SOAP Fault response, and business status. If using mock SOAP messages, add integration tests over real gateways/HTTP to verify the forwarding path.

## 12. Practice Exercises and Answers

### Exercise 1. Does mustUnderstand Trigger an Error at the Gateway?

A client sends SOAP 1.2 with the header:

```xml
<cust:Context
    xmlns:cust="urn:example:customer:v1"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:role="http://www.w3.org/2003/05/soap-envelope/role/ultimateReceiver"
    env:mustUnderstand="true">VIP</cust:Context>
```

The gateway is not the ultimate receiver and does not understand `cust:Context`. Is the gateway required to return a `MustUnderstand` Fault?

**Answer:** No, not merely for failing to understand this header. The header targets the ultimate receiver, so the `mustUnderstand` obligation rests on the final node. The gateway must still obey SOAP rules for forwarding headers not targeted at itself.

### Exercise 2. Mandatory Yet Unsupported

A SOAP 1.1 gateway receives `gw:GatewayPolicy` with `soap:actor="http://schemas.xmlsoap.org/soap/actor/next"` and `soap:mustUnderstand="1"`. The gateway does not implement the semantics of this header. May it forward the request directly to the endpoint?

**Answer:** No. The header is targeted at the gateway and is mandatory to understand/process. The gateway must generate a `MustUnderstand` SOAP Fault and must not ignore it to continue down the normal path.

### Exercise 3. Identifying a Version Error

A client sends a SOAP 1.1 Envelope yet specifies `soap:mustUnderstand="true"` and `soap:role="urn:example:roles:gateway"`. Why does this message fail its intended purpose?

**Answer:** SOAP 1.1 requires `mustUnderstand` values to be `"0"` or `"1"` and uses the `actor` attribute to identify the target node, not SOAP 1.2's `role`. Both the value and the attribute must be fixed to match SOAP 1.1; if `role` is desired, the entire contract/Envelope must use SOAP 1.2.

### Exercise 4. Distinguishing Understanding from Verification

An endpoint supports WS-Security, recognizes and parses the security header, yet the XML signature is invalid. Should it automatically return `MustUnderstand`?

**Answer:** No. The endpoint already understands the header type; the issue is a **failed security verification**. The response must follow the corresponding security error and policy.

### Exercise 5. Designing Headers for an Enterprise Service

A system needs (a) the gateway to enforce a policy before forwarding, and (b) the target endpoint to read a correlation ID if present. Choose how to represent these at the SOAP level.

**Suggested Answer:** For SOAP 1.1, send the gateway policy header with `actor/next` and `mustUnderstand="1"` if the gateway is the next SOAP node; send the correlation header without `actor` (defaulting to the ultimate receiver) and `mustUnderstand="0"` if optional. For SOAP 1.2, use an appropriate custom role for the gateway (on a node configured to assume that role), mark the policy `mustUnderstand="true"`, and let the correlation header use the default `ultimateReceiver` role with `mustUnderstand="false"`. Test both the happy path and the error path when mandatory headers are unsupported.

## Key Takeaways

**`actor` (SOAP 1.1) and `role` (SOAP 1.2) answer the question "which node is responsible for processing this header?". `mustUnderstand` answers "when targeted, is the node required to understand/process this header?". `relay` in SOAP 1.2 governs forwarding unprocessed headers across intermediaries.**

These three mechanisms work together so every party enforces its proper responsibilities as a SOAP message travels across clients, gateways, and endpoints. In Spring Web Services, realizing this requires clear contract design, appropriate interceptors, proper WS-Security configuration, accurate Fault handling, and interoperability testing over real wire traffic.
