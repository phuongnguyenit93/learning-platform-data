# Trust Boundaries of Sender-Supplied Header Data

In a **contract-first** SOAP service built with Spring Web Services (Spring-WS), a message contains more than just a `SOAP Body`. The sender can also supply **SOAP Headers**, **HTTP headers**, and context fields such as tenant codes, correlation IDs, operation actions, callback addresses, or security tokens. This data is useful for routing, tracing, and cross-system integration, yet it sits right on a **trust boundary**: a caller can craft, alter, omit, or duplicate headers at will.

This lesson belongs to the **Headers and Context** chapter. Its goal is to identify sender-declared data, distinguish it from authenticated identities, decide which fields are merely *hints* versus which require cryptographic proof or server-side policies. It connects SOAP Headers to XSD/WSDL, JAXB, Spring-WS endpoints/clients, HTTP transport, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

> **Overarching principle:** A value appearing in a header **never becomes trustworthy merely because it is named `UserId`, `TenantId`, `Role`, `Authenticated`, or `Security`**. The server must know *who* supplied the value, *what proof* verifies its origin/integrity, *what purpose* it may serve, and *whether it binds to the current request*.

## 1. Trust Boundary of a SOAP Request

Consider receiving a request over HTTPS:

```mermaid
flowchart TD
    A["Calling application / partner"] -->|"HTTP headers + SOAP Envelope"| B["Gateway / TLS termination"]
    B --> C["MessageDispatcherServlet"]
    C --> D["SOAP parser + WS-Security / validation interceptors"]
    D --> E["Endpoint + MessageContext"]
    E --> F["Authenticate principal / tenant policy"]
    F --> G["Application service + internal data"]
    A -. "Free to self-declare headers" .-> H["Untrusted headers"]
    D -. "Verify proof and scope" .-> I["Verified info in server context"]
    F -. "Authorization decision" .-> J["Allow or deny business action"]
```

The crucial fact is that **the sender owns the request content**. HTTPS protects the wire up to TLS termination, yet does not mean every sender-declared field is truthful about identity, privileges, or business data. Any caller allowed to connect to the API can still send `<ctx:Role>ADMIN</ctx:Role>` despite not being an administrator.

Separate at least four categories of data sources:

| Source | Example | Initial Trust Level |
| --- | --- | --- |
| Client-set HTTP headers | `X-Tenant-Id`, `X-User`, `X-Correlation-ID` | **Untrusted** for security decisions |
| Client-sent SOAP Headers | `ctx:TenantId`, `wsa:MessageID`, `wsa:ReplyTo` | **Untrusted** until properly verified |
| Verified security assertions | WS-Security signature verified with trusted key; token with verified claims/audience | Trusted **strictly within what was actually verified** |
| Server-established data/attributes | Principal from trusted authn mechanism; tenant membership from authorization store | Usable for authorization after checking policies and freshness |

"Signature verified" does not mean "permitted to invoke every operation". Authentication answers **who the sender is**; authorization answers **whether that caller is permitted to perform this action on this resource/tenant**. Both differ from XML being valid against XSD.

## 2. Distinguishing HTTP Headers, SOAP Headers, WS-Addressing, and WS-Security

A single SOAP 1.1 request can carry multiple header types simultaneously:

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
X-Correlation-ID: trace-5741
X-Tenant-ID: tenant-b
```

The SOAP message portion:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="https://example.com/soap/context/v1"
    xmlns:ord="https://example.com/orders/v1"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <soap:Header>
        <ctx:TenantId soap:mustUnderstand="1">tenant-b</ctx:TenantId>
        <ctx:CorrelationId>trace-5741</ctx:CorrelationId>
        <wsa:MessageID>urn:uuid:11111111-2222-4333-8444-555555555555</wsa:MessageID>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

This is an **illustrative XML example**, not a complete message conforming to a full WS-Addressing profile with all mandatory headers. If the service requires WS-Security, the SOAP Header may also hold `wsse:Security` with tokens, timestamps, signatures, or encryption metadata.

| Component | Location | Typical Meaning | Mistake to Avoid |
| --- | --- | --- | --- |
| `SOAPAction` (SOAP 1.1) | HTTP header | Operation routing signal | Treating the action as proof of permission to execute the operation |
| `X-Tenant-ID` | HTTP header | Tenant scope hint | Using it as the effective tenant without authorization checks |
| `ctx:TenantId` | SOAP Header | Client-proposed business context | Treating it as an authenticated tenant simply because it is in the Envelope |
| `ctx:CorrelationId` | SOAP Header | Cross-system log correlation | Treating it as a unique/server-certified request ID |
| `wsa:MessageID` | SOAP Header | Message ID for addressing/correlation | Assuming it guarantees replay or duplicate-transaction protection |
| `wsa:ReplyTo` | SOAP Header | Reply address in addressing model | Sending callbacks to unapproved URLs |
| `wsse:Security` | SOAP Header | Holds WS-Security structures | Assuming merely seeing `Security` means signatures were verified |
| `soap:mustUnderstand` | Attribute on SOAP Header block | Requires targeted receiver to understand/process header | Treating it as an authentication flag or trust elevation |

**Location does not create trust.** A header inside a SOAP Envelope is no safer than an HTTP header if both were constructed by the same untrusted client.

## 3. Trust Levels That Should Be Kept Separate

In endpoint design, interpret data across distinct stages:

1. **Raw/received:** raw XML bytes and headers just received. Syntax, size, namespaces, and origin are not yet verified.
2. **Parsed:** XML/HTTP successfully read by a parser; QName and text strings are known. This **only says the data is readable**, not valid or honest.
3. **Schema-valid:** element or payload conforms to XSD/WSDL within the validated scope. This **does not authenticate the sender**.
4. **Cryptographically verified:** signature/token/certificate verified against truststore, policy, audience, validity window, and scope. Only the data **actually protected and verified** carries integrity/origin guarantees.
5. **Authorized/business accepted:** verified identity and claims are checked by the server against permissions, tenant membership, and current business state.

For instance, `tenant-b` contains only lowercase letters and a hyphen, so it passes an `xs:string` XSD pattern. That does not prove the caller belongs to tenant B. Even if `TenantId` is signed with Partner A's key, the application must still check **whether Partner A is authorized to act on behalf of tenant B**.

### Decision Matrix by Trust Level

| Data | After Parsing | After XSD Validation | After Credential Verification | After Authorization |
| --- | --- | --- | --- | --- |
| `TenantId` | String is readable | Format valid | Sender identity may be known if credential actually verified | **Only now safe to select tenant resources** |
| Client-sent `Role=ADMIN` | Readable | May match enum | Signature only proves the signer sent that string | Never self-grant ADMIN; check roles in trusted authority store |
| `MessageID` | ID string present | Valid identifier type if schema enforces | Integrity guaranteed if covered by signature | Deduplication/replay prevention still needs server state |
| `ReplyTo` | URI present | Syntactically valid URI | Shows sender proposed this URI | Callback allowed only if network policy and destination are approved |

Name variables by provenance in code: `rawTenantHint`, `verifiedPrincipal`, `authorizedTenant` rather than reusing one `tenantId` variable whose trust level silently mutates across stages.

## 4. `mustUnderstand`, `actor`, and `role` Are Not Security Proof

SOAP Headers include a mechanism requiring a participating node to understand headers targeted at it:

```xml
<ctx:TenantId
    xmlns:ctx="https://example.com/soap/context/v1"
    soap:mustUnderstand="1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    tenant-b
</ctx:TenantId>
```

In SOAP 1.1, `mustUnderstand="1"` requires the targeted node to process the header; SOAP 1.2 has an equivalent attribute and the `role` concept. If the relevant node does not understand a mandatory header, it must follow the SOAP version's **MustUnderstand Fault** rules. Yet a malicious sender can still write `mustUnderstand="1"` itself.

Three things to distinguish:

- **`mustUnderstand`**: a protocol processing rule, *not* a flag certifying truthful content.
- **`actor` (SOAP 1.1) / `role` (SOAP 1.2)**: identifies which SOAP node is targeted to handle the header, *not* a grant of system access.
- **Authorization**: access decisions based on verified identity/claims and server policies, *never* derived from SOAP Header attributes.

If `TenantId` is marked mustUnderstand, the server may need to parse it and execute header-handling policy. That **does not permit** the server to trust `TenantId` and skip membership verification.

## 5. Contract-First: Declaring Headers in WSDL and the Limits of XSD

XSD can define an explicit header structure:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ctx="https://example.com/soap/context/v1"
           targetNamespace="https://example.com/soap/context/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="TenantCode">
        <xs:restriction base="xs:string">
            <xs:pattern value="[a-z][a-z0-9-]{1,31}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="TenantId" type="ctx:TenantCode"/>
    <xs:element name="CorrelationId" type="xs:string"/>
</xs:schema>
```

In WSDL 1.1, you can bind the header to an operation with `soap:header` in the binding:

```xml
<!-- Fragment assuming tns:ContextHeaderMessage is already declared -->
<wsdl:input>
    <soap:body use="literal"/>
    <soap:header
        message="tns:ContextHeaderMessage"
        part="tenant"
        use="literal"/>
</wsdl:input>
```

`tns:ContextHeaderMessage` must be an existing `wsdl:message`, with part `tenant` referencing global element `ctx:TenantId` in XSD. This is only a **fragment** of `wsdl:binding`; a complete WSDL also requires `definitions`, `types`, `messages`, `portType`, `service`, and corresponding bindings. Some profiles also express security requirements using WS-Policy/WS-SecurityPolicy.

**Contracts align both parties on format, not truthfulness.** XSD states `TenantId` matches a string pattern, not which tenant currently belongs to the sender. WSDL states the operation accepts a header, without turning that header into a principal. Moreover, `PayloadValidatingInterceptor` normally focuses on the **SOAP Body payload**; never assume it validates every SOAP Header.

To enforce header structure, use appropriate mechanisms: controlled QName/content handling, dedicated header schema validation when required, SOAP `mustUnderstand` policies, and independent security interceptors verifying tokens/signatures.

## 6. HTTP Headers and Reverse Proxies: Never Trust an `X-` Prefix

In architectures with gateways or TLS termination, the application may see:

```http
X-Forwarded-For: 203.0.113.12
X-Forwarded-Proto: https
X-Forwarded-Host: partner.example.com
X-Authenticated-User: alice
```

These fields can be useful when a **trusted proxy** generates or normalizes them. If the proxy forwards raw headers injected by clients, the application can be tricked into thinking the request came from another IP, over HTTPS, or as a different authenticated user.

Proper policy must establish **where the trust boundary sits**:

1. The gateway accepts requests only on permitted public routes.
2. The gateway **strips/overwrites** internal identity headers rather than merely appending after client-supplied values.
3. The application server trusts metadata only from proxies authenticated/isolated at the network layer, mTLS, or an equivalent mechanism.
4. Servlet container/Spring `Forwarded`/`X-Forwarded-*` handling must match the **trusted proxy hop count**, avoiding blind trust of client-injected IP lists.
5. Authentication/authorization still relies on a security principal minted by trusted system components; never consume `X-Authenticated-User` without proving its origin.

In Spring Boot, forwarded-header settings vary across versions/environments; for example `server.forward-headers-strategy`, yet **enabling a header-processing option does not make the header source trustworthy**. Design gateway rules and test spoofing resistance before enabling.

With HTTP headers, also watch for **multiple headers with the same name**, case sensitivity, and how proxies merge headers. Without duplicate-handling rules, gateway and backend may interpret `X-Tenant-ID` differently. For access-affecting fields, reject ambiguous duplicates rather than randomly choosing first or last.

## 7. Reading SOAP Headers with Spring-WS: Structure First, Permissions Second

In Spring-WS, `MessageContext` provides access to the active request/response messages. When the request is a `SoapMessage`, retrieve `SoapHeader` and iterate `SoapHeaderElement` blocks by QName.

Illustrative helper reading **at most and at least one** `ctx:TenantId` header. It guards against common structural issues: missing header, duplicate headers, wrong QName, unwanted nested XML, oversized values, or invalid formats.

```java
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class TenantHeaderReader {
    private static final String NS =
            "https://example.com/soap/context/v1";
    private static final QName TENANT =
            new QName(NS, "TenantId");

    private TenantHeaderReader() {}

    public static String readUntrustedTenantHint(
            MessageContext context) throws Exception {
        if (!(context.getRequest() instanceof SoapMessage soapMessage)) {
            throw new IllegalArgumentException("SOAP request expected");
        }
        SoapHeader header = soapMessage.getSoapHeader();
        if (header == null) {
            throw new IllegalArgumentException("Missing SOAP header");
        }

        String found = null;
        Iterator<SoapHeaderElement> elements =
                header.examineAllHeaderElements();
        while (elements.hasNext()) {
            SoapHeaderElement item = elements.next();
            if (!TENANT.equals(item.getName())) {
                continue;
            }
            if (found != null) {
                throw new IllegalArgumentException(
                        "Duplicate TenantId header");
            }
            found = simpleText(item);
        }
        if (found == null) {
            throw new IllegalArgumentException("Missing TenantId header");
        }
        return found; // DOES NOT YET mean caller may access this tenant.
    }

    private static String simpleText(
            SoapHeaderElement headerElement) throws Exception {
        TransformerFactory tf = TransformerFactory.newInstance();
        tf.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        tf.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

        Document doc = DocumentBuilderFactory
                .newInstance().newDocumentBuilder().newDocument();
        tf.newTransformer().transform(
                headerElement.getSource(), new DOMResult(doc));
        Element root = doc.getDocumentElement();
        if (root == null
                || !NS.equals(root.getNamespaceURI())
                || !"TenantId".equals(root.getLocalName())) {
            throw new IllegalArgumentException("Invalid header QName");
        }
        for (Node n = root.getFirstChild(); n != null;
             n = n.getNextSibling()) {
            if (n.getNodeType() == Node.ELEMENT_NODE) {
                throw new IllegalArgumentException(
                        "Nested XML is not allowed for TenantId");
            }
        }
        String value = root.getTextContent();
        if (value == null
                || !value.matches("[a-z][a-z0-9-]{1,31}")) {
            throw new IllegalArgumentException("Invalid TenantId format");
        }
        return value;
    }
}
```

**Limitations of this snippet:**

- This is a **structural reading step**, not authentication/authorization; the method name deliberately includes `UntrustedTenantHint`.
- Uses modern Java `instanceof` pattern matching and assumes the endpoint supports a `MessageContext` argument. XML packages belong to Java SE JAXP; JAXB `jakarta.xml.bind` is a separate layer.
- Calling `getSource()` and transforming may **consume a stream** in some XML backends. Never read signed headers or perform arbitrary transforms before WS-Security interceptors complete verification; follow framework-supported ordering.
- Transformer configuration adopts a *fail-closed* stance when providers lack required restrictions. For untrusted XML, also enforce size/depth limits and confirm parsers/message factories block XXE and external entities.
- Duplicate QName checks apply only to elements traversed by this helper. When supporting multiple header namespace versions or roles/actors, explicitly specify which elements are accepted and test node-targeted header selection.

## 8. From Untrusted `TenantId` to Authorized Tenant Access

After reading `TenantId`, **never pass that value straight into data queries**. Obtain the system-authenticated identity from the security context and verify tenant permissions.

```java
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private final TenantAuthorizationService authorization;
    private final OrdersService orders;

    public OrdersEndpoint(
            TenantAuthorizationService authorization,
            OrdersService orders) {
        this.authorization = authorization;
        this.orders = orders;
    }

    @PayloadRoot(namespace = "https://example.com/orders/v1",
                 localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            MessageContext messageContext) throws Exception {

        Authentication principal = SecurityContextHolder
                .getContext().getAuthentication();
        if (principal == null || !principal.isAuthenticated()
                || principal instanceof AnonymousAuthenticationToken) {
            throw new AccessDeniedException("Authentication required");
        }

        String requestedTenant =
                TenantHeaderReader.readUntrustedTenantHint(messageContext);

        if (!authorization.canReadOrders(
                principal.getName(), requestedTenant)) {
            throw new AccessDeniedException("Tenant access denied");
        }

        // Only from here on is the tenant accepted for this operation.
        return orders.getOrder(requestedTenant, request.getOrderId());
    }
}
```

`TenantAuthorizationService`, `OrdersService`, `GetOrderRequest`, and `GetOrderResponse` are hypothetical pre-defined application/JAXB components. This example highlights **trust verification ordering**, omitting repositories and complete SOAP Fault mapping.

Two critical conditions for this code to be secure:

1. `Authentication` must come from a **server-verified authentication mechanism**, such as valid mTLS/tokens or verified WS-Security integrated into the security context. Reading an arbitrary object from `SecurityContextHolder` is useless if security filters trust client-spoofed headers.
2. `canReadOrders` must evaluate the **principal–tenant–operation** tuple against real policies, not just check that the tenant string exists. If access is per-order, verify **principal–tenant–orderId** before returning data.

Never let `ctx:Role` override `principal.getAuthorities()`. If partners support delegation or acting-on-behalf-of, enforce explicit **delegation proof and policies**, never a plain `ActingUser=admin` header.

## 9. WS-Security: From `wsse:Security` Element to Usable Proof

WS-Security allows carrying security data inside the SOAP Header: tokens, timestamps, XML signatures, encrypted payloads, and related structures. Conceptual shape:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
    <wsse:Security>
        <!-- Timestamp, token, Signature ... per agreed profile -->
    </wsse:Security>
</soap:Header>
```

This is **not a valid signature example**; it merely shows header placement. In a real deployment, Spring-WS can use a WS-Security interceptor such as `Wss4jSecurityInterceptor` for the target Spring-WS branch to verify signatures, timestamps, or tokens per configuration.

**What a valid signature can and cannot prove:**

| Check | Can Conclude When Done Properly | Cannot Automatically Conclude |
| --- | --- | --- |
| XML Signature verification | Actually signed nodes/references were not altered without the matching key | Every node in the Envelope was signed |
| Trust chain / key policy | Signer matches a key/certificate trusted by policy | Signer is permitted to act on every tenant |
| Timestamp verification | Message falls within the policy's allowed time window | Message was never sent before |
| Token / audience / issuer check | Claims come from the expected token issuer and scope | All other header values are truthful |
| Replay cache / nonce / ID check | Specific replay attempts detected within cache window and scope | Absolute protection outside retention window or across unshared nodes |

If policy signs only the **SOAP Body** without signing `ctx:TenantId`, an intermediary can alter the tenant header without breaking the Body signature. If policy signs the tenant header yet fails to bind identity to tenant, a valid keyholder could still request a tenant outside its permissions. Design **signature coverage**, key identity, authorization, and replay protection as complementary layers.

### Defending Against XML Signature Wrapping

An attack class exploits the mismatch when signature verification inspects **one node** while the endpoint reads **another node** with a similar local name. Defenses:

- Use a maintained WS-Security library configured per profile; never verify signatures manually by searching for `<ds:Signature>`.
- Verify ID references, positions of signed nodes, scopes, and the exact Body/Header elements the application consumes.
- Disallow multiple security headers, duplicate IDs, or anomalous structures that bypass policy.
- Never alter, copy, or replace signed nodes between verification and business execution.

Seeing `<wsse:Security>` is not proof of authentication. Rely strictly on **verification outcomes placed into server context by a trusted mechanism**.

## 10. `SOAPAction`, WS-Addressing, and Client-Declared Routing Values

`SOAPAction` (SOAP 1.1), the `action` media-type parameter (SOAP 1.2), and `wsa:Action` (WS-Addressing) can help the server select an operation. They differ in location and rules, yet share one trait: **action values are not authorization tokens**.

For example, a sender might write:

```http
SOAPAction: "urn:example:orders:v1:CancelOrder"
```

or set the corresponding `wsa:Action`. If Spring-WS routes by `@SoapAction`, `SoapActionAnnotationMethodEndpointMapping` may select the cancel-order method. Even so, authorization must still check whether the caller is permitted to cancel **that specific order**.

Similarly, when routing via `@PayloadRoot`, a valid request QName is not proof of client authorization. If the service requires action and QName consistency, implement explicit validation/tests for it; two mapping annotations do not automatically form an **AND** check.

### `wsa:MessageID`, `RelatesTo`, and Correlation IDs

Message identifiers link requests, responses, and logs. Because they are typically **chosen by the sender**:

- Never treat `MessageID` as a **system-certified** transaction ID without duplicate/replay checks.
- If used to prevent duplicate transactions, persist state/nonces or idempotency keys **scoped by principal + operation + data scope**, with appropriate TTL and rules.
- To prevent log injection, cap lengths, enforce formats, strip control characters, and never use client IDs directly in filenames or unparameterized queries.
- The server should mint its own trusted **internal correlation ID**, optionally recording a sanitized *external correlation ID* for partner reconciliation.

A resent request sharing the same `MessageID` is not necessarily a malicious replay: it may be a client retrying after a timeout. Handle via idempotency policies, business state, and expiration rather than blindly re-executing.

## 11. `wsa:ReplyTo` and SSRF Risks with Callbacks

WS-Addressing can specify where replies should go. In normal synchronous request-response, the server replies over the same HTTP connection; `ReplyTo` is meaningful only when contracts and infrastructure genuinely support asynchronous callbacks.

Suppose a sender supplies:

```xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>http://127.0.0.1:8080/admin</wsa:Address>
</wsa:ReplyTo>
```

If a server blindly opens an HTTP connection to that URI, it can be abused for **SSRF** to reach internal services or metadata endpoints. This is a prime example of a **syntactically valid header value that is dangerous if treated as a trusted directive**.

For callbacks, enforce:

1. Permit callbacks only on operations/profiles designed for them.
2. Prefer mapping **authenticated partner identity → pre-registered callback URL**, rather than accepting arbitrary URIs from requests.
3. If dynamic URIs are permitted by policy, enforce scheme/host/port allowlists, control DNS resolution, block internal/loopback/link-local IPs, re-validate on connect/redirect, and restrict redirects and egress networks.
4. Authenticate to the callback endpoint, enforce TLS policies, and manage error/retry/idempotency separately.
5. Never transmit full SOAP Bodies or security tokens to an arbitrary client-supplied address.

A `ReplyTo` header can match XSD/WS-Addressing namespaces and still be rejected by **egress policy**. XSD validation is not an SSRF filter.

## 12. SOAP Headers, Transport Context, and Trusted Sources

Spring-WS exposes context across multiple layers:

| API / Information Layer | Content | Trust Evaluation Required |
| --- | --- | --- |
| `MessageContext#getRequest()` | SOAP/XML message inside Spring-WS | Sender-created content; not guaranteed authenticated |
| `SoapMessage#getSoapHeader()` | SOAP Header blocks | Raw XML; verify QName/role/security |
| `TransportContextHolder` / HTTP transport | HTTP/Servlet connection metadata | URLs, IPs, and forwarded headers depend on proxies; never self-authenticate actors |
| Spring Security `SecurityContextHolder` | `Authentication` set by security infrastructure | Trusted only if filters/interceptors built it via proper verification |
| Verified WS-Security results | Verified credentials, signatures/timestamps/tokens | Cross-check scope, signer, permissions, and freshness |
| Application authorization service | Tenant membership, operation/resource permissions | Authoritative access decision per active policy |

**Never equate `HttpServletRequest.getRemoteAddr()` with user identity.** Behind proxies, that address can be the gateway IP, and headers like `X-Forwarded-For` can include multiple hops. IP addresses may serve as an additional defense-in-depth signal, never replacing authentication/authorization.

Likewise, `messageContext.getProperty("user")` or any custom property is trustworthy only when you know **exactly which component wrote it** and whether it verified the data. Never name a property `authenticatedUser` if it was copied verbatim from a client-sent SOAP Header.

## 13. XML-Specific Risks When Handling Headers

Even without WS-Security, SOAP Headers are **structured XML** requiring parser-layer defenses:

- **XXE / external entities:** disable DTDs and external resource loading from client XML; configure parsers/transformers securely per implementation.
- **Entity expansion or overly complex XML:** cap request size, nesting depth, node counts, and processing time.
- **Namespace spoofing:** checking only local name `TenantId` is insufficient; compare **`QName` including namespace URI**.
- **Duplicate header elements:** taking the first element without checking cardinality can cause interceptors and endpoints to read two different values.
- **SOAP actor/role and mustUnderstand:** apply processing rules only when targeted at the current node per SOAP version; never bypass protocol obligations, yet never elevate content trust either.
- **Streaming / caching:** `SoapHeaderElement.getSource()` may not support re-reading if the backend uses a one-shot stream; logging interceptors and endpoints should avoid parsing the same source repeatedly.
- **Signature wrapping:** avoid selecting the "first XML node with a matching name" when processing signed headers.

When reading a header's text value, verify it is **simple content** as required by the contract. If a partner sends:

```xml
<ctx:TenantId xmlns:ctx="https://example.com/soap/context/v1">
    <ctx:TenantId>tenant-a</ctx:TenantId>
    tenant-b
</ctx:TenantId>
```

`getTextContent()` can produce an ambiguous string. A header defined as a simple string should be rejected if nested elements appear, rather than arbitrarily grabbing text or letting components interpret it differently.

## 14. Error Classification and Appropriate SOAP Faults

| Case | Primary Classification | Response Strategy |
| --- | --- | --- |
| Malformed XML in Header | XML/SOAP parsing | Reject request; return Fault if a SOAP response can still be formed |
| Required Header missing / invalid format | Contract/header validation | Client/Sender SOAP Fault per SOAP version and policy |
| `mustUnderstand` Header unhandled by target node | SOAP protocol | `MustUnderstand` Fault per SOAP rules |
| Invalid token/signature or stale timestamp | Authentication/WS-Security | Policy-compliant Security Fault/rejection; leak no internal details |
| Format-valid Tenant yet user lacks permission | Authorization | Contract/policy-compliant access-denied Fault |
| `ReplyTo` rejected by allowlist/egress policy | Policy validation | Reject callback request; open no connection to that URL |
| SOAPAction disagrees with operation or QName | Routing/contract consistency | Reject mismatch per published integration rules |
| Response missing required header | Server contract | Server error; do not blame a valid client |
| Network error before SOAP Envelope creation | HTTP/TLS/transport | May lack a SOAP Fault; never assume client receives XML |

In SOAP 1.1, request errors commonly map to `soap:Client`, and in SOAP 1.2 to `Sender`; server errors use `Server` or `Receiver`. However, **`MustUnderstand` has its own fault code**, and WS-Security profiles specify their own fault rules. Never turn every header error into `Internal Server Error` or leak Java exceptions to partners.

In Spring-WS, use `EndpointExceptionResolver` or service fault mappers to emit consistent business/authorization faults. Errors blocked by interceptors before reaching endpoints may generate Faults via interceptor-specific paths, so tests must inspect **actual responses** rather than assuming a single resolver handles everything.

### Avoid Leaking Details Through Faults

External fault messages should use stable codes like `INVALID_TENANT_CONTEXT`, `ACCESS_DENIED`, `INVALID_SECURITY_TOKEN`, with concise descriptions. Never return private keys, certificate paths, tokens, stack traces, server paths, internal role groups, or tenant existence details to unauthorized callers.

A "tenant does not exist" error sometimes must be returned as a generic access-denied fault so unauthorized callers cannot enumerate tenants. Exact behavior depends on product policy and the SOAP Fault contract.

## 15. System Observability: Keep Two Versions of Correlation IDs

Integration tracking often preserves a partner-supplied identifier. Separate:

```text
externalCorrelationId = value from client's HTTP/SOAP Header
internalTraceId       = value generated and managed by gateway/server
authenticatedActor    = verified identity from security context
authorizedTenant      = tenant verified against policy
```

Never use `externalCorrelationId` as a security key, globally unique idempotency key, or unsanitized log filename. A client can send the exact same ID across thousands of messages; it may also contain control characters, newlines, or sensitive strings.

When logging, record the **link** between the internal trace ID and the sanitized external correlation ID, operation QName, authentication/authorization outcomes, and fault category. Avoid logging full SOAP Headers—especially `wsse:Security`, passwords/tokens, signatures, certificates, or personal data.

Logical log example (illustrative values):

```text
traceId=svc-7e4f
externalCorrelationId=trace-5741
operation={https://example.com/orders/v1}GetOrderRequest
authenticatedActor=partner-service-A
authorizedTenant=tenant-a
decision=DENY
reason=TENANT_SCOPE_MISMATCH
```

When denied, `authorizedTenant` in logs should reflect the **system-established tenant** (if any), not accidentally echo the requested tenant and mislead investigators into thinking that tenant was authorized.

## 16. SOAP Clients Can Send Headers, Yet Servers Must Still Verify

With Spring-WS `WebServiceTemplate`, a caller can attach SOAP Headers via `WebServiceMessageCallback`. Illustrative example of a **client explicitly sending a tenant hint**:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.xml.transform.StringSource;
import javax.xml.transform.TransformerFactory;

WebServiceMessageCallback addTenantHeader = (WebServiceMessage message) -> {
    if (!(message instanceof SoapMessage soapMessage)) {
        throw new IllegalStateException("SOAP message required");
    }
    String xml = """
        <ctx:TenantId xmlns:ctx="https://example.com/soap/context/v1">
            tenant-a
        </ctx:TenantId>
        """;
    TransformerFactory.newInstance().newTransformer()
            .transform(new StringSource(xml),
                       soapMessage.getSoapHeader().getResult());
};
```

This is **illustrative client code** using a modern Java text block. `getResult()` provides a target for writing XML into the SOAP Header on supported API versions; if using `addHeaderElement(QName)` and writing content via its API, preserve the exact QName. In real applications, use an XML serializer or JAXB for dynamic values rather than string concatenation from inputs, and harden XML transformers.

If the client must also set SOAPAction, combine operations in one callback: on the same `SoapMessage`, call `setSoapAction(...)` per contract and add context headers, or use an equivalent framework-supported callback. When signing headers, order SOAP message construction and WS-Security signing appropriately.

**Key takeaway:** This example only proves the sender can emit `TenantId`. It does not prove the sender is permitted to access `tenant-a`. The server must verify principal and tenant membership/authorization as in section 8.

## 17. Header Trust-Boundary Test Matrix

| Case | Scenario / Input Variation | Outcome to Verify |
| --- | --- | --- |
| H01 | SOAP Header `TenantId=tenant-a`, principal authorized for tenant A | Request processed for tenant A |
| H02 | `TenantId=tenant-b`, principal authorized only for tenant A | Rejected before accessing tenant B data |
| H03 | Client-crafted Header `Role=ADMIN` | No privilege escalation; authorization uses server policy |
| H04 | Missing `TenantId` when required by contract | Explicit header/contract Fault |
| H05 | Two `ctx:TenantId` elements | Reject ambiguous input; never pick first/last arbitrarily |
| H06 | Header with matching local name but spoofed namespace | Not accepted as `ctx:TenantId` |
| H07 | `TenantId` has nested XML despite simple-type XSD | Rejected at structural validation |
| H08 | Oversized tenant or invalid characters | Rejected before executing queries |
| H09 | `mustUnderstand` Header sent to node that does not understand it | MustUnderstand handled per SOAP version |
| H10 | SOAPAction picks `CancelOrder`, principal has read-only rights | Order not cancelled; per-operation authorization enforced |
| H11 | Tampered WS-Security signature or invalid credentials | Rejected by security validation |
| H12 | Valid signature **omitting TenantId** and tenant tampered | Tenant never treated as signed/authorized |
| H13 | Valid signature covering TenantId yet principal lacks tenant access | Still rejected per policy |
| H14 | Stale timestamp/nonce or duplicate MessageID per replay policy | Replay blocked within defined window |
| H15 | `wsa:ReplyTo` points to loopback/internal IP | No outbound callback opened to that target |
| H16 | Client injects `X-Authenticated-User` on public API call | Stripped/overwritten by gateway; server rejects spoofed identity |
| H17 | Proxy forwards conflicting `X-Tenant-ID` headers | Rejected or normalized by a single safe rule |
| H18 | Spoofed `X-Forwarded-Proto/Host` | Never alters identity/authorization source or builds malicious URLs |
| H19 | Correlation ID contains newlines/control chars | Rejected/sanitized prior to logging |
| H20 | XSD-valid SOAP Body, invalid security SOAP Header | Rejected by security validation despite valid Body |
| H21 | Valid SOAP Header, XSD-invalid Body | Rejected by payload validation |
| H22 | HTTP connection fails TLS/mTLS policy | Rejected at transport before business SOAP processing |
| H23 | Java client and .NET client both send header per WSDL | Both sides agree on QName/format and policy |
| H24 | Logging interceptor enabled on one-shot payload | Never prematurely consumes source before security/endpoint; leaks no tokens |

Cases H11–H14 must run with **certificates, tokens, signature policies, timestamp windows, and replay caches** matching the target environment. Pure XSD tests cannot prove valid signatures or tenant authorization. Cases H16–H18 must run through a real gateway/proxy path or equivalent test harness, not just direct Java method calls.

### What Must Be Asserted?

For every case, beyond SOAP Fault/HTTP status, verify:

1. **Which identity the server actually used** and the verification source of that identity.
2. **Which tenant/resource was accessed**, not just error vs non-error.
3. **Whether the application service ran** after authorization failed.
4. **Which headers were signed/verified**, along with replay and policy checks.
5. **Whether logs preserve trust boundaries** and omit tokens or sensitive data.

Combine `MockWebServiceClient` for SOAP endpoints/interceptors, `MockWebServiceServer` for client behavior, and HTTP integration tests through the gateway to verify forwarded headers, TLS, and real WS-Security.

## 18. Case Study: Cross-Tenant Access Bug from Trusting SOAP Headers

**Context:** A middleware application calls `GetOrder`. The backend executes:

```text
tenant = SOAP Header ctx:TenantId
order  = ordersRepository.findByTenantAndId(tenant, orderId)
```

This looks safe because the query filters by `tenant`. Yet if a tenant A user sends `TenantId=tenant-b`, the query can return tenant B's data **without a membership verification step**.

**Root-cause analysis:**

- `TenantId` came solely from client XML yet was promoted to the **authoritative access-control input**.
- XSD validation only verified `tenant-b` matches the format.
- SOAPAction and request QName only identified the operation.
- Even over HTTPS, an authenticated caller can send a spoofed tenant.

**Redesign:**

1. Authenticate the client using an appropriate mechanism (token/certificate/WS-Security), producing a verified principal.
2. Parse `TenantId` checking QName, format, and cardinality.
3. Verify `principal` is authorized to read orders for that `TenantId`.
4. If the client has multi-tenant access, treat the header as a **scope selector** within already-authorized tenants, never as self-granted permission.
5. Enforce **resource-level** policies when needed, as tenant access does not guarantee access to every order.
6. Emit audit logs recording the internal trace ID, principal, authorized tenant, and outcome—never client-declared `Role`.
7. Write tests H01/H02/H03 and test swapping tokens/headers before publishing the WSDL.

**Lesson:** Even a tenant-filtered query is insecure if the tenant filter comes from an untrusted source without being bound to the principal's permissions.

## 19. Header Design Checklist for Spring-WS Services

1. **Classify headers**: HTTP, SOAP application headers, WS-Addressing, WS-Security, and server-generated values; never conflate trust levels.
2. **Default to untrusted** for every sender-supplied value, including `TenantId`, `Role`, `UserId`, `MessageID`, and `ReplyTo`.
3. **Match QNames and contracts**: namespace URI, local name, header structure, cardinality, and format; never string names alone.
4. **Understand `mustUnderstand`/actor/role** as SOAP processing rules, never as authentication proof.
5. **Verify identity origin**: tokens, certificates, or WS-Security credentials verified by trusted systems, never unverified custom identity headers.
6. **Bind permissions** across principal–tenant–operation–resource; never use tenant hints as final authorization.
7. **Define signature coverage**: verify which XML parts are actually protected, defending against signature wrapping, duplicate IDs, and spoofed headers.
8. **Design replay/idempotency** with proper scope and TTL; never treat `MessageID` as automatic replay protection.
9. **Never call arbitrary URLs in `ReplyTo`**; use pre-registered endpoints or egress checks/allowlists against SSRF.
10. **Configure trusted proxies**: strip/overwrite client identity headers and handle forwarded headers across an explicit trust boundary.
11. **Harden XML parsers** against XXE, entity expansion, overload, and interceptors consuming one-shot streams.
12. **XSD/WSDL is a structural contract**, while authentication/authorization and WS-Security are independent checks.
13. **Categorize SOAP Faults cleanly** for contract, MustUnderstand, authentication, authorization, routing, and server errors.
14. **Log minimally**: sanitized external correlation ID, internal trace ID, and verified actor/tenant; never log secret tokens or SOAP Headers.
15. **Test end-to-end** with clients, gateways, Spring-WS interceptors, JAXB, schema validation, WS-Security, and authorization at target deployment versions.

**Conclusion:** SOAP Headers and HTTP Headers carry useful metadata yet begin as **sender self-declared data**. Spring-WS helps read, route, validate, and verify those structures, but the framework does not turn header names into access rights. For contract-first SOAP services, a secure design must **preserve data provenance, verify required proof, authorize every operation/resource, and constrain header values to permitted scopes**. In doing so, XSD/WSDL, JAXB, SOAP Faults, WS-Security, and client integrations operate within a clear trust boundary.
