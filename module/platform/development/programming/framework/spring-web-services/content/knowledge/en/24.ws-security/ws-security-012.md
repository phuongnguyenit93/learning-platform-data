# Security Interceptor Scope Must Align with Routing Mechanisms

In Spring Web Services (**Spring-WS**), a SOAP message does not necessarily reach an endpoint through only one mechanism. A server may route by the **QName of the root element in the SOAP Body** using `@PayloadRoot`, by **SOAPAction** using `@SoapAction`, by **WS-Addressing Action** using `@Action`, or by using a custom `EndpointMapping`. If one path strictly enforces WS-Security while another path reaches the same business logic **without going through an equivalent security interceptor**, an attacker can choose the weaker routing path to bypass authentication or signature verification.

Therefore, the scope of `Wss4jSecurityInterceptor`, related `EndpointInterceptor`s, servlets/filters, gateways, and authorization policies must **cover every path that can lead to the protected business logic**. This is not merely a matter of "registering a security bean"; it is the problem of connecting **entrypoint → endpoint selection → interceptor chain → verified data → authorization → application service** consistently.

This lesson belongs to the **WS-Security** chapter in the `SPRING_WEB_SERVICES` module, following a **contract-first** SOAP service approach with XSD/WSDL, JAXB, endpoints, SOAP clients, SOAP Faults, XML security, WS-Security, and certificates. The examples illustrate security principles; in real-world usage, always verify against the API of your Spring-WS/WSS4J version, WSDL/WS-Policy, and deployment topology.

> **Core principle:** **Never let endpoint selection determine whether security is bypassed**, unless it is an explicitly designed, published, and tested policy partition. **An unchecked route must be rejected**, never automatically falling back to a weaker security profile.

## 1. Real-world problem: two entry paths to the same business logic

Suppose an orders service has a `CancelOrder` operation requiring the SOAP Body to be signed by a partner certificate, a valid Timestamp, and a principal authorized to cancel orders in the corresponding tenant.

A legitimate client sends:

- SOAP Body `{https://example.com/orders/v1}CancelOrderRequest`.
- HTTP SOAPAction `urn:example:orders:v1:CancelOrder`.
- `wsa:Action` with the corresponding action under the WS-Addressing profile if used.
- `wsse:Security` containing a Timestamp and an XML Signature matching the signed-parts policy.

The server uses `@PayloadRoot` for endpoint A, but another bean/endpoint mapping allows invoking the same business logic via SOAPAction. If only endpoint A has the security interceptor attached, an **unsigned** request can still reach the business service via the second mapping.

```mermaid
flowchart TD
    A["SOAP request from partner"] --> B["MessageDispatcherServlet"]
    B --> C{"EndpointMapping selects route"}
    C -->|"PayloadRoot"| D["Route A: security interceptor"]
    C -->|"SOAPAction"| E["Route B: missing security interceptor"]
    D --> F{"Valid signature / token?"}
    F -->|"No"| G["Reject before business logic"]
    F -->|"Yes"| H["Authorization"]
    E --> I["Different endpoint calling same business service"]
    H --> J["Cancel order"]
    I -. "BYPASS" .-> J
```

**The danger is not having multiple mapping mechanisms.** The danger is having **at least one path to a business effect** that does not satisfy the corresponding security requirements. Therefore, you must inspect the **set of all effective routes**, including new routes added during upgrades or refactoring.

## 2. The Spring-WS pipeline and interceptor placement

An HTTP SOAP request typically passes through the following components, though the exact ordering of parsing, security/validation, and endpoint adapters depends on the actual configuration:

```mermaid
flowchart TD
    A["TLS / Gateway / Servlet Filter"] --> B["MessageDispatcherServlet"]
    B --> C["SOAP MessageFactory / XML parser"]
    C --> D["EndpointMapping resolves endpoint"]
    D --> E["Interceptor chain is applied"]
    E --> F{"WS-Security verification / policy"}
    F -->|"Fail"| G["SOAP Fault or appropriate error"]
    F -->|"Pass"| H["@RequestPayload / JAXB argument resolution"]
    H --> I["Business authorization"]
    I --> J{"Authorized?"}
    J -->|"No"| K["Access denied Fault"]
    J -->|"Yes"| L["Endpoint invokes application service"]
    L --> M["Response / outbound security"]
```

**Critical boundary:** For endpoint interceptors attached to an endpoint mapping's chain, **the endpoint has usually already been selected before `handleRequest` runs**. That leads to two conclusions:

1. An interceptor **can reject a request before the endpoint executes**, but it cannot be assumed to protect earlier steps such as TLS handshake, HTTP parsing, XML parsing, and certain mapping decisions.
2. If **no endpoint is found**, if the request fails before dispatch, or if the request goes through another dispatcher/transport, the endpoint's interceptor **may never be invoked**.

A `Wss4jSecurityInterceptor` only intercepts requests that **actually traverse the interceptor chain containing it**. Defining a bean in the application context does not guarantee on its own that every SOAP route, every servlet, or every transport is protected.

### Different failure stopping points

| Stage | Error example | Primary handling mechanism |
| --- | --- | --- |
| Before TLS/HTTP | Untrusted client certificate | TLS endpoint/gateway; there may be no SOAP Fault |
| HTTP filter | Size limit, rate limit, authentication | Servlet filter/gateway; may return an HTTP error |
| SOAP message factory | Malformed XML, blocked XXE/DTD, wrong SOAP version | Parser/message factory and protocol rules |
| Endpoint mapping | No `@PayloadRoot`/`@SoapAction` match | Mapping/dispatcher; not a WS-Security fault by default |
| Security interceptor | Invalid signature, timestamp, token | WS-Security Fault per profile/configuration |
| Authorization | Valid signature but lacks tenant/order permission | Access-denied/business fault |
| Endpoint + application | Business rule, database, downstream | Business fault or server fault |

**Do not use a security interceptor to "patch" an earlier parser.** The initial parser must be hardened independently with byte/depth limits and disabled external XML access.

## 3. Three routing mechanisms commonly confused

Spring-WS supports endpoint mapping options based on information in the SOAP message. The class/annotation names below are representative APIs; actual configuration and mapping order must be verified against the version in use.

| Mechanism | Decision source | Example | Missing security condition |
| --- | --- | --- | --- |
| **PayloadRoot** | QName of SOAP Body root element | `@PayloadRoot(namespace=..., localPart=...)` | QName does not authenticate the sender |
| **SOAPAction** | SOAPAction value per SOAP binding | `@SoapAction("urn:...:CancelOrder")` | Header/action can be self-asserted by the client |
| **WS-Addressing** | `wsa:Action` in SOAP Header | `@Action("urn:...:CancelOrder")` | WS-A Header is not signed by default |
| **Custom EndpointMapping** | Custom logic, possibly by tenant/path/header | Application mapping bean | Policy must bind strictly to the path |
| **Transport/servlet route** | HTTP path, gateway route, JMS destination | `/soap/orders`, `/soap/admin` | Can bypass an entire dispatcher/chain |

`@PayloadRoot`, `@SoapAction`, and `@Action` **are not security annotations**. They are metadata for locating an endpoint. A syntactically valid string named `CancelOrder` does not prove a valid token or that the caller is authorized to cancel an order.

### SOAPAction and WS-Addressing Action differ

- SOAP 1.1 has the HTTP `SOAPAction` header; SOAP 1.2 uses the `application/soap+xml` media type and binding action mechanisms.
- WS-Addressing uses the `wsa:Action` SOAP Header with its own namespace/profile.
- The SOAP Body root QName identifies the request payload according to XSD.
- `WebServiceTemplate` provides `SoapActionCallback` for SOAPAction and `ActionCallback` for WS-Addressing in supported versions.

**Do not assume the three values must always have identical syntax**, but if **the operation contract requires them to be compatible**, enforce consistency in a trusted validation/policy step. Never treat endpoint selection by one value as proof that the other values have been verified.

## 4. Contract-first example: an operation requiring a signed SOAP Body

Example orders service namespace:

```text
https://example.com/orders/v1
```

An abbreviated XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

  <xs:element name="CancelOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:positiveInteger"/>
        <xs:element name="reason" type="xs:string"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CancelOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:positiveInteger"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

WSDL 1.1 can describe the operation's binding/action, and WS-Policy/SecurityPolicy or an integration agreement specifies **signing the Body + Timestamp + valid certificate**. The fragment below only illustrates the action in SOAP 1.1:

```xml
<!-- Fragment inside a wsdl:binding with declared namespaces -->
<wsdl:operation name="CancelOrder">
    <soap:operation
        soapAction="urn:example:orders:v1:CancelOrder"/>
    <wsdl:input><soap:body use="literal"/></wsdl:input>
    <wsdl:output><soap:body use="literal"/></wsdl:output>
</wsdl:operation>
```

**XSD only constrains XML shape**, WSDL defines operations/bindings, while **WS-SecurityPolicy/runtime policy** must specify and enforce which parts are signed/verified. Just because `CancelOrderRequest` conforms to the XSD does not mean the sender signed it or is authorized.

### Illustration of an unsigned SOAP request

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
  <soap:Header/>
  <soap:Body>
    <ord:CancelOrderRequest>
      <ord:orderId>42</ord:orderId>
    </ord:CancelOrderRequest>
  </soap:Body>
</soap:Envelope>
```

The request above is **well-formed and may be XSD-valid**, but it must be rejected if the operation requires a WS-Security signature. Do not use successful routing as a reason to skip signature verification.

## 5. Security model: Route × Policy × Business effect

You should build an inventory table in the following form:

| Effective route | Where does the mapping lead? | Minimum policy | Business effect |
| --- | --- | --- | --- |
| `/soap/orders` + QName `CancelOrderRequest` | `OrdersEndpoint.cancel` | Signature + Timestamp + authorization | Cancel order, possibly refund |
| `/soap/orders` + SOAPAction CancelOrder | Corresponding endpoint, if any | **Same policy** | Cancel order |
| `/soap/orders` + WS-A Action CancelOrder | Corresponding endpoint, if any | **Same policy** | Cancel order |
| `/soap/orders` + QName `GetOrderRequest` | `OrdersEndpoint.get` | Authentication/authorization per contract | Read data |
| `/soap/admin` + privileged operation | Administrative endpoint | Strong identity + signed parts + admin authorization | Modify sensitive data |
| `/soap/public` + publicly designed Health/ping | Dedicated public diagnostics endpoint | Clear public policy limits, no secret disclosure | No side effects |

**An operation should not receive a weaker policy simply because the route selecting it changes.** If the business effect is "CancelOrder", changing `SOAPAction` or a namespace alias must not turn that business action into an anonymous operation.

### Expressing the security invariant as a formula

Let `R` be the set of routes that can dispatch a request into operation `O`, `P(r)` be the actual security checks enforced on route `r`, and `Required(O)` be the required policy for that operation:

```text
For every route r that can invoke operation O:
    EffectivePolicy(r) satisfies Required(O)
    AND actor is authorized for (O, tenant, resource)
    AND the application consumes the verified payload
```

Testing only `P(primary route)` is insufficient. Tests must cover all of `R`, including custom mappings, aliases, secondary servlet paths, and gateway routes after deployment changes.

## 6. `WsConfigurer#addInterceptors`: a common registration point

With annotation-based Spring-WS configuration, `@EnableWs` and `WsConfigurer` allow registering `EndpointInterceptor` instances into the infrastructure managed by Spring-WS configuration.

Example:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class SoapInterceptorConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor security;

    public SoapInterceptorConfiguration(
            Wss4jSecurityInterceptor security) {
        this.security = security;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(security);
    }
}
```

This establishes a **centralized configuration point**. However, **do not infer from this snippet alone** that:

- Every `MessageDispatcherServlet` in the system uses the same application context.
- A custom `EndpointMapping` that differs from the default configuration automatically inherits the interceptor chain.
- An HTTP controller or JMS listener outside the dispatcher is still protected.
- Messages failing before mapping also run the interceptor.
- The interceptor enforces the right signing policy for **all operations** with varying security levels.

**You must inspect the effective configuration and run runtime tests.** If there are multiple dispatchers, mappings, SOAP versions, or transports, audit every path. That is the essence of "interceptor scope aligned with routing."

## 7. Server-side `Wss4jSecurityInterceptor` configuration

In Spring-WS versions providing the Apache WSS4J `wss4j2` integration package, a typical inbound configuration might declare Timestamp and Signature requirements:

```java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class OrdersSecurityBeans {

    @Bean
    public Wss4jSecurityInterceptor ordersInboundSecurity(
            Crypto trustedPartnerVerificationCrypto) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        interceptor.setValidationActions("Timestamp Signature");
        interceptor.setValidationSignatureCrypto(
                trustedPartnerVerificationCrypto);

        return interceptor;
    }
}
```

`trustedPartnerVerificationCrypto` must be configured from approved trust material; the sample snippet does not construct a truststore or set all signed-parts/algorithm assertions. **`setValidationActions` is not by itself sufficient proof that the SOAP Body, Timestamp, and required headers are all signed by an authorized partner.** You need signed-parts/algorithm/token policy enforcement in your actual version's configuration and node-level tests.

**Specifically:** An interceptor that verifies signatures does not replace **authorization**. A valid certificate may belong to partner A while the request attempts to cancel partner B's order.

### Pitfall of merely registering a bean

```java
@Bean
public Wss4jSecurityInterceptor security() {
    return new Wss4jSecurityInterceptor();
}
```

A bean like the one above lacks a validation policy and does not prove the interceptor is in the executed chain. If the endpoint still returns success when a request omits `wsse:Security`, check **both possibilities**: the bean is not running, or the policy/configuration does not require the mandatory elements.

## 8. Custom EndpointMapping: treat the interceptor chain as part of the contract

When using a custom `EndpointMapping`, you may create a high-priority routing path or handle part of a message in a way not covered by default mappings. If that mapping has its own interceptor chain, the security interceptor must not be omitted.

Checklist when adding a mapping:

1. **Which mapping is called first?** Check `Ordered`/`order` and competition among mappings.
2. **What does the mapping use to select an endpoint?** Payload QName, action, Header, transport URI, tenant, message source?
3. **Which interceptor chain protects the route?** Verify using runtime introspection/testing of the active mapping, not just checking that a bean exists.
4. **Is there a fallback path?** For example, an unsigned mapping still selecting a default endpoint.
5. **Which service does the target endpoint call?** Two different endpoints might call the **same** state-mutating application service.
6. **Is the interceptor restricted by a path/header/endpoint matcher?** Matcher conditions can omit aliases or new endpoints.
7. **Which application context hosts the new mapping?** Avoid another servlet bypassing the security chain.
8. **Which parser/gateway/filter layer blocks requests failing before mapping?**

Never ship a "quick" custom mapping to production before verifying **equivalent security to the primary path**, especially for operations that write data or return sensitive data.

## 9. When does `EndpointInterceptor` run and how does it stop business execution?

The `EndpointInterceptor` interface typically provides these callbacks:

| Callback | Purpose | Meaning in the security flow |
| --- | --- | --- |
| `handleRequest(context, endpoint)` | Before endpoint processing | Can verify/intercept the request, returning `false` when rejecting |
| `handleResponse(context, endpoint)` | After normal response | Do not use as a substitute for inbound verification |
| `handleFault(context, endpoint)` | When the response is a SOAP Fault | Observe/apply outbound policy when appropriate |
| `afterCompletion(context, endpoint, ex)` | After the corresponding processing lifecycle | Clean up context/resources per callback contract |

**Inbound security enforcement should happen before any business effect.** In Spring-WS, returning `false` from `handleRequest` can halt endpoint execution according to interceptor chain semantics. However:

- Returning `false` **does not automatically generate a standard SOAP Fault**; the interceptor/handler must create an appropriate response/fault.
- If security validation throws an exception, inspect the resolver and fault policy actually applied.
- If the application has side effects in an interceptor ordered **before** the security interceptor, a bad request can still cause effects.
- Response/fault callbacks cannot "undo" committed business effects when inbound authorization was skipped.

### Interceptor ordering: security and validation

A conceptual pipeline example:

```mermaid
flowchart TD
    A["Request parse / EndpointMapping"] --> B["WS-Security verification"]
    B -->|"Reject"| X["Security fault"]
    B --> C["Schema validation / contract"]
    C -->|"Reject"| Y["Validation fault"]
    C --> D["Principal/resource authorization"]
    D -->|"Reject"| Z["Access denied"]
    D --> E["JAXB endpoint / business service"]
```

**No single order is right for every SOAP profile.** If the Body is encrypted, it may need to be decrypted before schema validation; if there is an XML Signature requiring node verification, no arbitrary transformer may modify signed data. The invariant is: **never execute business logic before all mandatory checks for the operation have completed**.

## 10. `SmartEndpointInterceptor` and endpoint-scoped filtering

Spring-WS provides the `SmartEndpointInterceptor` abstraction to decide whether an interceptor applies to a specific endpoint/message via `shouldIntercept(...)` logic in supported configurations.

Scoping by endpoint can be useful, but **a flawed predicate creates a bypass**:

```text
shouldIntercept(request, endpoint) = false
    if endpoint is in package *.public.*
```

If a team later moves a sensitive operation into a `public` package, or the endpoint gets proxied/wrapped causing the class comparison to fail, the route will no longer be checked.

A safer approach is to:

- Use **default-deny** for every endpoint on a sensitive dispatcher.
- Exempt only operations **explicitly reviewed as public** with no private effects.
- Check the exemption allowlist by **stable operation identifier**, not by client-supplied substrings/headers.
- Classify operations using server-managed metadata; never let a request choose its profile via `SecurityLevel=NONE`.
- Test from every mapping and every servlet path to verify exemptions do not expand unexpectedly.

**Pay special attention:** `shouldIntercept` is evaluated with the endpoint already chosen by mapping. If endpoint mapping chose wrongly due to a client-asserted header/action, endpoint-based predicates must be designed carefully; **never treat route selection as proof of authorization**.

## 11. Separating two policy types: identity verification and authorization

A deployment may define these operation categories:

| Operation group | Authentication/integrity | Authorization |
| --- | --- | --- |
| `GetOrder` | Verify token/signature per profile | Caller is authorized to read that specific order/tenant |
| `CancelOrder` | Mandatory signature and Timestamp | Caller is authorized to cancel that owned order |
| `SubmitPayment` | Sign/encrypt sensitive parts per contract | Caller is authorized to use that payment account/merchant |
| Public `HealthProbe` | May not require WS-Security if separately designed | Must not return sensitive data |
| Administrative operation | Published strong policy | Specific admin privilege, not self-asserted roles |

**A valid signature does not grant permission by itself.** A signed Body proves the content was signed by a key under the trust policy; the application must still check the verified principal against the operation, tenant, and resource.

### Why must security profiles not be selected by the request?

An anti-pattern:

```text
if SOAP Header SecurityLevel == "PUBLIC":
    skip WS-Security validation
else:
    require signature
```

An attacker can craft that header, and it is typically unsigned at the moment you decide whether verification is needed. This is a **request-driven downgrade mechanism**.

Instead, define profiles **server-side** by path/operation/contract and prove every route to the operation enforces that profile. If a public operation exists, it must be **isolated and constrained** so it cannot invoke sensitive business effects.

## 12. Multiple annotations do not mean an AND requirement

An endpoint method might be annotated with metadata such as:

```java
@PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
@SoapAction("urn:example:orders:v1:CancelOrder")
@ResponsePayload
public CancelOrderResponse cancel(
        @RequestPayload CancelOrderRequest request) {
    return application.cancel(request);
}
```

This snippet is a fragment: `NS`, JAXB classes, and `application` are application-defined dependencies; Spring-WS annotation imports are also omitted.

**Never infer that the framework requires both PayloadRoot and SOAPAction to match simultaneously just because a method carries both annotations.** Different `EndpointMapping` beans may select the method by individual criteria and priority order. When the contract requires consistency:

1. A mapping may use one criterion to locate the endpoint.
2. A **consistency validator** running before business logic compares the payload QName, SOAPAction, and WS-Addressing Action against the contract.
3. WS-Security verifies that **the data needing protection was actually signed**; if an action header is an input to authorization decisions, apply an appropriate protection policy.
4. Authorization verifies that the principal is permitted to perform **the resolved business operation**.

Putting two annotations on a method does not replace any of the steps above.

## 13. Do not treat action or headers as proof of identity

A SOAP 1.1 request:

```http
POST /soap/orders HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:CancelOrder"
```

If a layer uses SOAPAction to select `CancelOrder`, that only tells you **the client claimed that action value**. It does not prove it was signed or that the caller has permission on order 42.

Similarly, a WS-Addressing Header:

```xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:CancelOrder
</wsa:Action>
```

cannot be treated as authentication evidence. If the profile requires `wsa:Action` to be in **signed parts**, you must verify the XML Signature reference covers that exact Header, along with checking consistency with the operation.

**HTTP SOAPAction is typically not an XML element inside the SOAP Envelope**, so an XML Signature on the SOAP Body **does not protect the HTTP SOAPAction header**. Comparing the action against the verified Body and checking version/binding must be stated explicitly in policy.

## 14. Verification results must bind to the **node actually consumed**

A notable risk is **XML Signature Wrapping**:

- SOAP Body A has `wsu:Id="body-1"` and is properly signed.
- An attacker adds/injects an XML region B with the same local name or structure that the endpoint code reads.
- The security processor verifies A, but the endpoint reads B.

Even if the interceptor is properly registered on every mapping, the application remains **insecure** if "signature verified" is wrongly applied to an unsigned node.

Minimum requirements:

1. Properly verify XML Signature reference URIs, IDs, transforms, and trust/algorithm policies.
2. Verify that **mandatory Body/Headers** are actually in signed parts.
3. Reject duplicate IDs, ambiguous SOAP structures, and policy-violating variants.
4. Ensure the node consumed by the endpoint/JAXB is the node verified by the security processor.
5. Do not serialize XML to a string, log/transform, and re-parse in a way that loses node/ID correlation while keeping a "verified" flag.
6. Test forged namespaces, multiple Body-like nodes, duplicate Headers, and references pointing to a node other than the operation Body.

**Did the interceptor run?** and **was the right data verified?** are two separate questions that must both be proven by tests.

## 15. An unprotected entrypoint can exist **outside** the SOAP dispatcher

Paths to the same application service may include more than Spring-WS endpoints:

```mermaid
flowchart LR
    A["Partner sends request"] --> B{"Gateway route"}
    B --> C["/soap/orders → MessageDispatcherServlet"]
    B --> D["/legacy/orders → DispatcherServlet/Controller"]
    B --> E["JMS receiver"]
    C --> F["WS-Security interceptor"]
    F --> G["Application service: cancel order"]
    D -. "Equivalent policy?" .-> G
    E -. "Equivalent policy?" .-> G
```

A Spring-WS interceptor **does not automatically apply** to a REST controller, gRPC endpoint, scheduled job, JMS listener, or another SOAP servlet with a different mapping. If those channels can trigger **the same business effect**, equivalent controls must exist according to **each channel's trust boundary**.

Examples:

- A legacy SOAP adapter may use a separate message parser/security layer.
- An old gateway route still points to a different servlet after a service migration.
- An internal JMS listener has permission to execute `CancelOrder`, but broker ACLs are overly broad.
- An internal controller trusts `X-User` from an HTTP Header instead of a verified principal.
- A health/status endpoint accidentally invokes a business method via a shortcut.

**You do not necessarily attach WSS4J to every non-SOAP entrypoint.** What is mandatory is that every path to a business effect performs **authentication, authorization, and data protection equivalent to that route's policy**. WS-Security makes sense on SOAP messages; other entrypoints may use mTLS/OAuth2/JMS ACLs, provided an "internal" path is never implicitly trusted.

## 16. Multiple `MessageDispatcherServlet` instances and multiple application contexts

An application may have servlet mappings such as:

```text
/soap/orders/*    → MessageDispatcherServlet A
/soap/billing/*   → MessageDispatcherServlet B
/legacy/soap/*    → MessageDispatcherServlet C
```

If A uses Spring-WS config with `WsConfigurer#addInterceptors`, while C loads a different context or uses a custom `EndpointMapping`, C is not guaranteed to be protected. Likewise, servlet B might use a different SOAP version/message factory.

You should check:

1. **The actual HTTP path** after proxy rewrites, context-path, and servlet mapping.
2. Which `MessageDispatcherServlet` bean processes the request.
3. Which application context contains the `EndpointMapping` and interceptors.
4. Which mapping wins when multiple mappings match.
5. Which operation/endpoint is selected and which chain actually runs.
6. Whether other transports (e.g., JMS) go through this dispatcher.
7. Whether response/fault policy is enforced across every path.

**Do not infer the number of protected entrypoints from the count of `Wss4jSecurityInterceptor` beans.** Instead, obtain runtime evidence for **all possible entry paths**.

### Internal paths are also boundaries

A request from an internal cluster is not automatically safe just because it stays off the Internet. Network policy, mTLS, service identity, gateway header propagation, and authorization must be defined. Compromising one internal service or misconfiguring a proxy can exploit a weaker internal path to invoke protected business logic.

## 17. Multiple SOAP versions and namespaces: disallow downgrades

A system may support SOAP 1.1 and SOAP 1.2 or multiple business contract versions:

```text
SOAP 1.1 + orders/v1 + SOAPAction
SOAP 1.2 + orders/v2 + action parameter / WS-A Action
Legacy partner + orders/v0 + custom mapping
```

Each combination may require a **different WS-Security profile**. The danger is "v2 requires signatures, yet v1 still has an unsigned route handling CancelOrder with broad permissions."

| Scenario | Risk | Prevention |
| --- | --- | --- |
| SOAP 1.1 route and SOAP 1.2 route for same business logic | One version accidentally omits the policy | Test both versions and message factories |
| `CancelOrderRequest` QName in `orders/v1`, `orders/v2` | Older version has weaker rules | Contract/version migration with explicit policy |
| Legacy SOAPAction still accepted | Bypass via high-priority endpoint mapping | Audit route aliases and policies per business operation |
| Older WS-A Action namespace/version | Mapping routes to an unintended handler | Profile version pinning/validation |
| Client sends v2 Body with v1 Action | "Mix-and-match" metadata to pick a weaker route | Check consistency per published binding |
| Fallback mapping when no route matches | Strange requests reach a default handler | Fail closed, never dispatch to sensitive business logic |

**Do not delete v1 arbitrarily just because legacy is disliked**; if the contract requires compatibility, define an appropriate minimum policy and sunset schedule. Never **let compatibility become an authentication/authorization bypass**.

## 18. WS-Security Signed Parts and routing via SOAPAction/WS-A

A SOAP Body signing policy often needs to include routing-related fields when they carry security significance:

| Information | Where does it live? | Impact if tampered with? |
| --- | --- | --- |
| Payload QName | SOAP Body root | Can alter the operation selected by mapping |
| `wsa:Action` | SOAP Header | Can alter request routing/semantics |
| `wsa:To` | SOAP Header | Can alter logical destination, tenant/service |
| `wsa:ReplyTo`/`FaultTo` | SOAP Header | Can redirect response/Fault to an unintended target |
| Tenant/resource hint | Header or Body | Can alter target data scope |
| HTTP SOAPAction | HTTP metadata | Can alter mapping if the server relies only on headers |
| `wsu:Timestamp` | SOAP Security Header | Affects time window and replay policy |

**Key distinction:** HTTP `SOAPAction` is not an XML element that can be protected by a standard XML Signature. When SOAPAction is used for routing, there must be a **consistency check** against verified information in the SOAP Body/Header per profile, or another policy protecting equivalent integrity within the trust boundary.

Example business rule:

```text
Effective operation = CancelOrder
AND verified SOAP Body root = {orders/v2}CancelOrderRequest
AND expected action for this binding = urn:orders:v2:CancelOrder
AND client authenticated by approved certificate
AND signed parts include required Body and WS-A headers
AND principal authorized to cancel referenced order
```

If even one condition fails, the server must reject with the appropriate error type; **never fall back to an operation with a lighter security policy**.

### Is a valid signature enough when the route is chosen before verification?

Mapping based on an untrusted action/Body may select a candidate endpoint **before** verification; that is normal in dispatcher architectures. However, when an operation requires strong security, that candidate **must not execute** until the security processor and authorization have validated the message. The selected route is only a **processing candidate**, not a trust verdict.

## 19. Multi-tenant routing and the "confused deputy" risk

Suppose the backend holds service credentials for all tenants; the client only has access to tenant A. If the server uses a SOAP Header `TenantId=B` to pick a database/schema or endpoint mapping before authentication, it can become a **confused deputy**.

Wrong pattern:

```java
// Anti-pattern: client-asserted header becomes access scope.
String tenant = soapHeader.readText("TenantId");
ordersApplication.cancelOrder(tenant, request.getOrderId());
```

Safer conceptual pattern:

```java
// Types below are abstractions the application must define.
VerifiedActor actor = securityContext.requireVerifiedActor();
RequestedTenant tenant = requestContext.requestedTenant();
AuthorizedScope scope =
        authorization.requirePermission(actor, tenant, "CancelOrder");

ordersApplication.cancelOrder(
        scope.tenantId(), request.getOrderId());
```

Four concerns must be separated:

1. A **routing hint** may be read from a header/request to locate an endpoint group.
2. **Verified identity** comes from an authenticated token/signature/mTLS policy.
3. **Authorization** checks the identity against operation/tenant/resource.
4. **Business effect** uses the authorized scope, never reusing the untrusted header directly.

If a tenant header is a **security-routing decision source**, the profile may require it in signed parts; even when signed, the tenant must still be authorized. **A signed claim does not automatically become an authorized claim.**

## 20. Designing per-operation profiles without creating fake "public" paths

Some services genuinely expose both public and private operations. The clearest design is usually to **separate endpoints/dispatchers or transport paths** by policy and never expose sensitive business effects to the public group.

Example:

```text
/soap/public/health      → No WS-Security required; minimal response
/soap/partner/orders     → Signature + Timestamp + partner authorization
/soap/admin/billing      → Strong authentication + signed/encrypted parts
```

This is an **illustrative architectural partition**, not a recommendation that URL paths alone provide security. You must have:

- **Server-managed** route mapping/policy, not chosen by client Headers.
- Public endpoints incapable of calling internal state-changing services out of scope.
- No fallback from private to public when a signature is missing.
- Separate servlet filter/gateway limits and security interceptors on the right chains.
- Unit/integration tests ensuring URL/Action/QName cannot be combined to hit the wrong endpoint.
- Published WSDL and security policy consistent with actual endpoints.

### Security decision table

| Group | Signed Body? | Authentication? | Authorization? | Fallback on mismatch? |
| --- | --- | --- | --- | --- |
| Constrained public status | Per public policy | Optional | Public data only | **Never** to private operation |
| Partner read | Per contract | Required | Per order/tenant | Fail closed |
| Partner write | Usually signed per policy | Required | Per operation/resource | Fail closed |
| Administrative | Dedicated strong policy | Required | Admin permission + audit | Fail closed |

A safe practice is for all private operations to share **the same minimum ingress requirements**, after which specific operations can require **additional** signed parts, encryption, or roles. Never downgrade security based on a client-chosen action.

## 21. SOAP Faults and behavior when a request is rejected

A good security control must not only reject, but **reject before business effects** and respond at the right layer.

| Failure | Where detected? | Response direction |
| --- | --- | --- |
| TLS handshake/mTLS certificate fail | Transport/gateway | May have no SOAP Envelope; usually connection/HTTP error |
| Non-well-formed XML or blocked DTD | SOAP parser | Parser/protocol rejection; may not produce a Fault |
| No endpoint mapping found | Dispatcher | Routing/protocol failure; not a security Fault by default |
| Action/Body QName incompatible with contract | Consistency validation | Request/contract Fault per SOAP version |
| Missing `wsse:Security` when required by policy | WS-Security interceptor | Security Fault; endpoint does not run |
| Invalid signature, wrong certificate | WS-Security processor | Security Fault without leaking key/trust internals |
| Valid signature but missing signed parts | Policy check | Security Fault/policy rejection |
| Valid signature but missing tenant permission | Application authorization | Access-denied business Fault |
| Business rule forbids cancellation | Application service | Published business Fault |
| Response marshal/outbound signature error | Server | Server/Receiver Fault or transport error depending on stage |

SOAP 1.1 typically uses `Client/Server`; SOAP 1.2 uses `Sender/Receiver`, and WS-Security profiles may add specific fault codes/subcodes. Do not map every error to `Server` and prevent clients from classifying failures.

**Note:** A Fault generated by a security interceptor may **not pass through the same outbound interceptor lifecycle as a normal response** in all configurations. If policy requires signing SOAP Faults, **actually test** pre-endpoint failures and exception-resolver errors. Never assume that because normal responses are signed, all Faults are signed too.

### Never let Faults reveal which checks succeeded

External messages should conform to the security profile and avoid exposing private key aliases, truststore paths, stack traces, SQL, user/tenant existence, or token values. An internal trace ID helps operations investigate without putting sensitive details in `faultstring`/`Reason`.

## 22. Spring-WS clients must also align by destination

Server routing is not the only place where security can break down. On the client side, `WebServiceTemplate` can use a default URI or per-call URI overloads. If the same template attaches a WSS4J outbound interceptor signing requests with partner A's certificate, yet code switches the URI to partner B, you risk:

- Sending identity/tokens to an unauthorized endpoint.
- Signing the Body with a profile-incompatible key, causing partner B to reject it.
- Using the wrong recipient encryption certificate so partner B cannot decrypt.
- Sending a legacy SOAPAction/WS-A Action to a new URL.
- Producing an XSD-valid request that violates the receiver's security policy.

Client code example:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersPartnerClient {
    private final WebServiceTemplate ordersTemplate;

    public OrdersPartnerClient(WebServiceTemplate ordersTemplate) {
        this.ordersTemplate = ordersTemplate;
    }

    public Object cancel(
            CancelOrderRequest request) {
        // Default URI, JAXB, and WS-Security interceptors
        // are configured consistently for this partner.
        return ordersTemplate.marshalSendAndReceive(
            request,
            new SoapActionCallback(
                "urn:example:orders:v1:CancelOrder"));
    }
}
```

`CancelOrderRequest` is assumed to be generated from XSD; the template bean must actually have the marshaller/unmarshaller, URI, sender, and security interceptors configured for the partner. This code **does not generate signatures on its own**.

**How to organize:** If targets differ in TLS/mTLS policy, truststores, signing keys, WS-Security actions, or SOAP versions, use **separate templates/gateways per security profile** or a well-designed server-side policy/credential resolver. Never mutate `template.setDefaultUri(...)` per request on a singleton expecting the security interceptor to pick the right certificate automatically.

## 23. Coverage testing: start from the real route table

To prove there are no bypasses, build a **route × policy matrix** based on:

1. HTTP path, servlet mapping, and gateway route.
2. SOAP version/Content-Type.
3. SOAP Body QName (namespace URI + local name).
4. HTTP SOAPAction.
5. WS-Addressing Action and any routing headers, if used.
6. Selected `EndpointMapping` and mapping order.
7. Actual `EndpointInterceptor` chain.
8. Verified signed parts and actor identity.
9. Business authorization and side effects.
10. Fault/response behavior.

Every entry in the table must have **both with-security and without-security tests**. Do not test only happy paths with valid signatures.

### Tests should observe three independent outcomes

```text
1. Effective route:
   Which endpoint/operation was selected?

2. Security enforcement:
   Was the required WSS policy actually enforced,
   and which message parts were verified?

3. Business outcome:
   Was the application service invoked or side effect committed?
```

An unsigned request receiving HTTP 500 **does not prove** there were no side effects: the endpoint might still have canceled the order before an outbound interceptor threw an error. Tests must assert that the repository/application service **did not execute** or no policy-violating effect was committed.

### How to construct test requests?

- Generate XSD-valid JAXB requests per WSDL and marshal through a configured client.
- For negative tests, construct SOAP Envelope fixtures with deliberate Headers/Body/QName/actions.
- Use `MockWebServiceClient` to verify endpoints/mappings/interceptors when the mock runs the same context.
- Use `MockWebServiceServer` to verify outbound `WebServiceTemplate` and SOAP Action/headers as needed.
- Include **real HTTP/TLS integration tests** to verify servlet mappings, proxy rewrites, certificates, Content-Type, and pre-interceptor failures.
- For WSS4J, use **non-production** test certificates/private keys, signing messages per profile to compare positive and negative signatures.

**Never embed a fake `<ds:Signature>` XML string and conclude you have tested valid signatures.** Use an actual WS-Security signer with tested key/trust selection and signed references.

## 24. Matrix of 48 security coverage and routing test cases

| ID | Scenario | What must be proven |
| --- | --- | --- |
| C01 | `@PayloadRoot` CancelOrder + valid signature/Token | Right endpoint; interceptor verifies; business logic runs only if authorized |
| C02 | `@PayloadRoot` CancelOrder missing Security Header | Rejected before application service |
| C03 | `@PayloadRoot` CancelOrder with invalid signature | Business logic does not run |
| C04 | SOAPAction CancelOrder on another route without signature | No bypass via SOAPAction mapping |
| C05 | SOAPAction CancelOrder with valid signature | Same policy and permissions as PayloadRoot |
| C06 | WS-A Action CancelOrder without signature | No bypass via WS-A mapping |
| C07 | WS-A Action CancelOrder with valid signature | Correct signed parts and authorization |
| C08 | SOAPAction CancelOrder, Body QName GetOrder | Consistency check rejects per contract |
| C09 | WS-A Action CancelOrder, Body QName GetOrder | Does not select a weaker permitted route |
| C10 | HTTP SOAPAction differs from WS-A Action | Rejected if binding/policy requires consistency |
| C11 | SOAPAction tampered in transit while Body stays signed | Action not trusted as a signed claim |
| C12 | WS-A Action modified when omitted from signed parts | Action not treated as verified |
| C13 | SOAP 1.1 and SOAP 1.2 for the same operation | Each binding enforces full security policy |
| C14 | Wrong SOAP Envelope version | Protocol rejection before business logic |
| C15 | Matching local name QName but wrong namespace | Does not route to a valid endpoint |
| C16 | Legacy `orders/v1` QName with legacy mapping | Does not bypass current business operation policy |
| C17 | High-priority custom `order` mapping | Does not skip the interceptor chain |
| C18 | Fallback mapping for any action | Does not route unmatched requests to sensitive operations |
| C19 | `SmartEndpointInterceptor` skips public health | Only health is exempted, never sensitive endpoints |
| C20 | Sensitive endpoint moved across packages/classes | Policy still protects it, not fragile package matching |
| C21 | Endpoint aliases sharing a business method | All aliases share equivalent policy |
| C22 | Custom `EndpointMapping` in secondary context | Has security chain or fails closed |
| C23 | Separate dispatcher servlet under `/legacy/*` | No bypass path exists |
| C24 | REST adapter calling same cancel-order service | Equivalent authentication/authorization |
| C25 | JMS listener calling same cancel-order service | Broker identity/ACLs and business policy enforced |
| C26 | Public HTTP path accidentally pointing to private endpoint | Protected operation is not handled |
| C27 | Client mTLS fails at gateway | No business execution; possibly no SOAP Fault |
| C28 | Forged gateway `X-Authenticated-User` header | Not promoted to a verified principal |
| C29 | TLS terminated at gateway, backend HTTP disallowed | Misconfigured topology rejected per policy |
| C30 | Missing/expired Timestamp | Security rejects before endpoint |
| C31 | Untrusted certificate | Signature verification/trust rejects |
| C32 | Valid signature covering only Timestamp | Signed Body policy rejects |
| C33 | Valid Body signature, tampered TenantId header | Header not promoted to trusted/authorized |
| C34 | Duplicate `wsu:Id`/wrapping node | Ambiguity rejected or verified node strictly used |
| C35 | Partner A certificate, tenant B request | Authorization denies unless explicitly granted |
| C36 | XSD-valid Body for order outside caller's tenant | Denied, no cross-tenant data read |
| C37 | Fake Security Header without proof | Not treated as authenticated |
| C38 | SOAP message with DTD/XXE | First XML parser blocks external entities |
| C39 | Payload exceeding byte/depth limits | Resource limits reject before business logic |
| C40 | Schema validator reading one-shot Source | Endpoint still reads Body properly or fails safely |
| C41 | Fault generated by security interceptor | No secret leakage, proper SOAP version/profile |
| C42 | Business Fault after endpoint | No unauthorized data leak; correct outbound policy |
| C43 | SOAP response missing signature when policy requires | Client rejects or test detects violation |
| C44 | WS-Security signs response but not Fault | Test detects outbound Fault gap |
| C45 | Client switches URI to another partner | Credentials/trust/keys/policy do not leak to wrong host |
| C46 | Client sends right SOAPAction but signs with wrong key | Partner rejects; signing requirement not dropped |
| C47 | Concurrent requests across tenants/mappings | No cross-contamination of principal, signed metadata, or authorization |
| C48 | Java/.NET client generated from WSDL/WS-Policy | Interoperable security actions/mapping/Faults |

This matrix does not claim the framework enforces every policy automatically. It identifies **behaviors that must be verified on a specific deployment**. Cases C17–C26 check **interceptor scope versus routing**, C32–C35 check **which XML parts are actually protected**, C41–C44 check **response/error paths**, and C45–C48 check **interoperability and shared state**.

## 25. Investigation sequence when suspecting a security bypass

An incident may surface via logs showing "unsigned request still canceled an order." Do not look solely inside WSS4J code; first determine **the actual execution path**.

| Symptom | Hypothesis | What to inspect |
| --- | --- | --- |
| Unsigned request succeeds at one URL | Another servlet/mapping lacks the chain | Paths, dispatchers, endpoint mappings |
| Only unsigned SOAPAction route succeeds | Action mapping skips security | Mapping order/interceptor bindings |
| Adding custom mapping stops security checks | Not inherited/interceptor bypassed | Actual mapping configuration |
| WSS4J bean exists yet endpoint still runs | Unregistered or actions not enforced | Interceptor chain and negative tests |
| Signature PASSES yet another tenant's order is read | Missing authorization | Principal → tenant/resource permission |
| Signature PASSES yet Body was tampered | XML Signature Wrapping/weak signed parts | References/IDs/node identity |
| SOAPAction and `wsa:Action` conflict | Missing consistency check | Binding/profile mapping |
| Legacy namespace reaches v2 handler | Alias/fallback route | WSDL/XSD versions and endpoint map |
| Fault is unsigned | Fault path traverses a different outbound chain | Exception resolver/WS-Security outbound |
| SOAP client switches URI and leaks token | Shared template/sender credentials | Destination allowlist and per-target profiles |
| Gateway reports authenticated yet backend trusts spoofed header | Identity header spoofing | Proxy strip/rewrite, mutual trust |
| Huge XML request overloads server before WSS4J | Missing parser/transport limits | Body size, DTD, initial XML parser |

### 9-step investigation workflow

1. Identify the **HTTP/JMS entrypoint** and environment (gateway route, servlet, message receiver).
2. Record the request's SOAP version, root QName, SOAPAction, and WS-Addressing Action as sanitized metadata.
3. Determine exactly **which EndpointMapping selected the handler** and the mapping order.
4. Verify the **actual interceptor chain** applied to that endpoint, not just bean existence.
5. Check WS-Security actions, trust material, signed parts, encryption, and Timestamp policy.
6. Check the verified **principal** and authorization by operation–tenant–resource.
7. Verify whether the endpoint/application ran or committed a transaction before rejection.
8. Verify that Faults/responses leak no data and apply appropriate outbound security.
9. Add a regression test along **the exact bypassed path**, including unsigned and invalid-signature requests.

**Investigation logs** should not capture raw SOAP Bodies, UsernameToken passwords, private keys, certificate secrets, full SAML tokens, or sensitive customer data. Use internal trace IDs and status/route/policy telemetry instead of secrets.

## 26. Case study: upgrading SOAPAction mapping breaks security

**Context:** An orders system used `@PayloadRoot` for `CancelOrderRequest` with `Wss4jSecurityInterceptor`. A legacy partner only sent SOAPAction, so the team added a separately configured `SoapActionAnnotationMethodEndpointMapping`. Initially SOAPAction requests worked fine, but later it was discovered that requests **with no Security Header** could still cancel orders.

**Likely structural causes:**

1. The new mapping had higher priority and **did not share the secure interceptor chain**.
2. The new endpoint method called `OrderApplication.cancel` directly without separate authorization.
3. The SOAPAction route accepted Body QNames/namespaces violating the contract.
4. A legacy servlet path was publicly exposed by the gateway without being inventoried.
5. Previous negative tests only exercised the **PayloadRoot route** and never measured business side effects.

**Principled remediation:**

- Inventory every endpoint mapping/servlet and identify all routes selecting the cancel operation.
- Place security requirements **on every path leading to the operation**, not only on one annotation.
- If a separate mapping is required, configure an appropriate interceptor chain or move it into shared infrastructure with proven coverage.
- Add SOAPAction/Body QName consistency checks per WSDL; verify exact required signed Body/signed headers.
- Enforce authorization in the application service using the verified principal and order/tenant scope.
- Ensure SOAP Faults are produced before side effects; prevent un-idempotent retries.
- Test missing signature, invalid signature, action mismatch, XML wrapping, and redirects to legacy paths.
- Observe all outcomes: route selected, security executed, domain service not invoked on rejection.

**Key takeaway:** The safe fix is not always "disable SOAPAction mapping", but rather **restoring the security coverage invariant across all routes** and preventing new implementations from breaking it.

## 27. Exercise: build a policy table for three operations

**Prompt:** A SOAP application has `GetPublicStatus`, `GetOrder`, and `CancelOrder`. The server supports routing by `@PayloadRoot` and SOAPAction; some clients also send WS-Addressing. Requirements:

- `GetPublicStatus` may be called without WS-Security, but must not access private data.
- `GetOrder` requires a valid partner certificate/token and permission for that specific order.
- `CancelOrder` requires signing the SOAP Body + Timestamp plus permission to cancel the order.
- A custom mapping `LegacyCancelOrder` invokes the same application service as `CancelOrder`.

Complete the table:

| Operation / route | Authentication | Signed parts | Authorization | Outcome on failure |
| --- | --- | --- | --- | --- |
| `GetPublicStatus` / QName | Public profile per design | Per public profile | No private resource reads | No private business access |
| `GetOrder` / QName | Required | Per WSDL/policy | Principal authorized to read order/tenant | Access/contract/security rejection |
| `GetOrder` / SOAPAction | **Same as GetOrder operation** | **Same as GetOrder operation** | **Same as GetOrder operation** | No bypass |
| `CancelOrder` / QName | Required | Body + Timestamp, and required Headers per policy | Principal authorized to cancel order | Security/access/business Fault |
| `CancelOrder` / SOAPAction | **Same as CancelOrder operation** | **Same as CancelOrder operation** | **Same as CancelOrder operation** | No bypass |
| `LegacyCancelOrder` / custom | Required | At minimum satisfies CancelOrder | **No weaker than CancelOrder** | Reject if unsatisfied |
| `CancelOrder` / WS-A Action | Required | Signed parts per profile | **No weaker than CancelOrder** | No bypass |

**Practice requirement:** design tests comparing pass/fail on the **same payload** while varying the mapping mechanism, not merely changing Java methods. For negative tests, assert **no order was canceled**. For positive tests, assert the certificate/actor was authorized and only owned resources changed. Also test SOAP 1.1/1.2, legacy namespaces, conflicting SOAPAction/WS-A Action, and a WS-Security signature covering only the Timestamp.

**Core solution:** The public group is **isolated and functionally bounded**; every route to a private operation must share **at least the same minimum security requirements**; and the application service must enforce authorization itself so security never depends on a single routing convention.

## 28. Checklist when releasing or upgrading a SOAP endpoint

1. **List all entrypoints**: gateway URLs, `MessageDispatcherServlet`, other contexts/dispatchers, and non-HTTP transports.
2. **List all effective `EndpointMapping` beans**, including custom ones, order/priority, and fallbacks.
3. **Identify all aliases of the same business operation**, including SOAPAction/WS-A Action/legacy QNames.
4. **Assign security policies by operation and trust boundary**, never choosing via client-craftable Headers.
5. **Configure `WsConfigurer#addInterceptors`** and audit custom mappings to verify the actual interceptor chain.
6. **Test missing/invalid WS-Security on every route**, asserting the business service does not execute.
7. **Verify required Signed Parts**, not merely any arbitrary signature.
8. **Bind the verified Body/Header to the data read by the endpoint**, preventing XML Signature Wrapping.
9. **Validate SOAPAction, Payload QName, and WS-A Action consistency** per WSDL/binding.
10. **Do not trust HTTP SOAPAction as a signed SOAP Header**; apply consistency/policy at the right boundary.
11. **Never treat client-asserted tenant/role/action as permission**; always use verified principal + authorization.
12. **Protect operations with the same side effect via REST/JMS/legacy entrypoints**, not only the SOAP dispatcher.
13. **Test SOAP 1.1/1.2 and distinct schema/namespace versions**, avoiding policy downgrades via v1/legacy.
14. **Harden the initial parser**, enforcing request size/depth, DTD/XXE blocks, and resource limits before interceptors.
15. **Ensure outbound security for responses and Faults** per contract, especially security faults.
16. **Separate SOAP Faults, parser errors, and TLS/HTTP rejections**; do not expect every error to be an XML Fault.
17. **Organize partner certificate/truststore configs per target**, never redirecting credentials to out-of-policy URIs.
18. **Control callbacks/ReplyTo/redirects** with allowlists/authorization/egress rules to prevent SSRF.
19. **Avoid broad `SmartEndpointInterceptor` exemptions** by class name, prefix, or unverified Headers.
20. **Measure route, policy, and business outcomes**, avoiding raw SOAP/token/private data in logs.
21. **Run integration tests through the real gateway and dispatcher**, since mocks do not verify external TLS/routing.
22. **Add regression tests whenever modifying `@Endpoint`/`EndpointMapping`/interceptors**, not just business methods.
23. **Keep contract-first XSD/WSDL/WS-Policy aligned** with SOAP client and server runtime security.
24. **Never infer security from HTTP 200/500**: prove validation and authorization complete before side effects.
25. **For state-changing operations, add idempotency/reconciliation**, as security alone does not prevent duplicate effects on timeouts.

**Conclusion:** **The scope of `Wss4jSecurityInterceptor` must never be narrower than the set of routing paths that can trigger a protected operation.** In Spring-WS, `@PayloadRoot`, `@SoapAction`, `@Action`, and custom `EndpointMapping` beans can select the same business logic using different signals; they **do not authenticate** the sender on their own. A secure system must inventory every route, ensure interceptor chains and signed-parts policies are enforced consistently, bind verified data to the data the endpoint reads, and enforce authorization by principal–operation–tenant–resource. All of this must be proven with **negative tests on every entrypoint**, including legacy URLs/namespaces, WS-Addressing, SOAPAction, and error/Fault paths. Only then will routing changes never inadvertently become security policy changes.
