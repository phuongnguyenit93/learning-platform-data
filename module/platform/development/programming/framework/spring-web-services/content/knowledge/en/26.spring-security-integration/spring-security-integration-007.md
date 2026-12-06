# Never Use Unverified Business Headers as an Authorization Source

Suppose a SOAP system serves multiple partners exchanging orders. A SOAP client invokes `GetOrder` with Headers `tenantId=TENANT-A` and `userRole=ADMIN`. If the endpoint reads those two values and decides the caller may view every order in TENANT-A, any client can simply swap the Header to `tenantId=TENANT-B` or `userRole=ADMIN` to access data they do not own. The fact that the XML is well-formed, arrived over HTTPS, matches the XSD, or contains `wsse:Security` **does not turn those self-declared values into verified permissions**.

**Core principle of this lesson:** caller-supplied business info can serve as **request data**, such as the target tenant, branch code, or report type; however, **access permissions must originate from a verified identity and server-managed policies**. A `role`, `tenantId`, `userId`, or `clientId` sitting in a SOAP Header or HTTP Header must never elevate privileges merely because it carries a security-sounding name.

This lesson belongs to the **Spring Security Integration** chapter of the **SPRING_WEB_SERVICES** module. Along the **contract-first** SOAP track with Spring Web Services (Spring-WS), we design XSD/WSDL, use JAXB/Spring OXM to map payloads, build endpoints and SOAP clients, and handle SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing. This lesson connects those pieces to **Spring Security authentication, authorization, and trust boundaries for SOAP/HTTP Headers**.

Examples use Java 17+, Spring Boot 3/Spring Security 6, and Jakarta-based Spring-WS. URIs, tenant IDs, and endpoints are illustrative. The main model illustrates **HTTP Bearer JWT verified by Spring Security Resource Server**, alongside dedicated guidance for **mTLS or WS-Security/X.509**. Never assume these three authentication methods integrate automatically with one another or populate the exact same `Authentication`.

## 1. Distinguishing Request Data From Authorization Evidence

A SOAP application may receive:

```xml
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="https://example.org/soap/context/v1"
    xmlns:o="https://example.org/orders/v1">
    <s:Header>
        <ctx:RequestedTenant>TENANT-B</ctx:RequestedTenant>
        <ctx:RequestedRole>ADMIN</ctx:RequestedRole>
        <ctx:ClientId>preferred-partner</ctx:ClientId>
    </s:Header>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-2002</o:orderId>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

All the server **knows for sure from this XML alone** is that the client **claimed** the strings `TENANT-B`, `ADMIN`, `preferred-partner`, and `ORD-2002`. The server **has not yet proved** which identity sent them, whether they are authorized, or whether the client may act on order `ORD-2002`.

### 1.1. Four Concepts That Must Not Be Mixed

| Concept | Question | Valid Source Example | Untrustworthy Source |
| --- | --- | --- | --- |
| **Authentication** | Who is calling? | JWT verified for issuer/signature/audience; verified mTLS client cert; validated WS-Security token/signature | Self-declared `userId`, `role`, `clientId` in SOAP Header |
| **Authorization** | What may the caller do? | Server policy per principal, partner registry, authorities, tenant/resource ACL | `RequestedRole=ADMIN` in the request |
| **Business context** | Which scope does the caller want? | `RequestedTenant`, store code, requested order ID after syntax validation | Must never be converted directly into principal/authority |
| **Integrity** | Was part of the message altered? | XML Signature verifying exact signed parts; TLS protecting a transport hop | "A signature exists somewhere" or "HTTPS is on" does not cover every Header |

**Authentication** and **authorization** are two independent decisions. Even when a partner signs the entire SOAP Body and Headers with a trusted certificate, that proves **the partner sent those values** (per signing policy)—it **does not prove every value inside is permitted**. A valid partner may still send another partner's `RequestedTenant`; the server must still enforce scope.

### 1.2. Two Very Different Roles for the Same Field

```text
RequestedTenant = TENANT-B
  ├── Valid: "I want to view TENANT-B data"
  └── Invalid: "I hereby prove I am an admin of TENANT-B"
```

When a caller is permitted to serve multiple tenants, the Header can serve as a **tenant selection parameter**, cross-checked against the caller's authorized tenants. When each caller belongs to a single tenant, it is even safer to **derive the effective tenant from the verified principal** and reject conflicting Headers.

## 2. Trust Boundary Map of a SOAP Request

```mermaid
flowchart TD
    U["SOAP sender: untrusted data source"] --> H["HTTP Headers, SOAP Header, SOAP Body"]
    H --> A{"Authentication via configured mechanism"}
    A -->|Fails| R["Reject: 401 / security Fault per layer"]
    A -->|Succeeds| I["Verified principal + authorities from trusted source"]
    I --> S["Spring-WS parse & validate contract"]
    S --> B["RequestedTenant / orderId = unprivileged input"]
    B --> P{"Server-side tenant + resource policy"}
    I --> P
    P -->|Not allowed| D["Access denied; no data read/written"]
    P -->|Allowed| Q["Repository query scoped by tenant + object ID"]
    Q --> E["Contract SOAP response"]
```

This diagram shows the **logical chain of responsibility**. In real apps, Spring Security servlet filters run **before** `MessageDispatcherServlet`; Spring-WS WS-Security interceptors typically run **after SOAP parsing and before the endpoint**. Extracting a verified principal from WS-Security into `SecurityContextHolder` may need a dedicated integration adapter. Never assume identical ordering across every transport or security profile.

| Layer | What Clients Can Control | What the Server Must Verify |
| --- | --- | --- |
| HTTP headers | `X-Tenant-Id`, `X-User-Role`, `Authorization`, forwarded headers | Protocol credentials/tokens, origin/proxy boundaries, and authentication config |
| SOAP Header | `RequestedTenant`, `ClientId`, `wsa:From`, `wsa:Action`, `wsse:Security` | Syntax, signature/token covering right parts, signer trust, SOAP node roles; **never self-grants permissions** |
| SOAP Body | `GetOrderRequest.orderId`, amount, account | XSD/JAXB and business validation; resource-level authorization |
| Security context | `Authentication` built by a trusted authentication mechanism | Never load authorities from self-declared request data |
| Data access | Tenant ID, order ID, business filters | Scope by principal/tenant to prevent Insecure Direct Object Reference |
| Response/Fault | Results or access denials | Never expose other tenants' data, tokens, or auth internals |

## 3. Anti-Pattern: Treating SOAP Headers as Identity or Authority

Bad code can show up right inside an endpoint:

```java
// WRONG: conceptual anti-pattern; never implement this.
String tenantId = headerReader.readTenant(messageContext);
String role = headerReader.readRole(messageContext);

if ("ADMIN".equals(role)) {
    return repository.findByOrderId(orderId);
}
return repository.findByTenantIdAndOrderId(tenantId, orderId);
```

There are two flaws here:

1. `role` is a **caller-supplied string**, so `"ADMIN".equals(role)` allows **privilege escalation**.
2. Even on the non-admin branch, `tenantId` is arbitrary; a caller can simply switch tenants for **cross-tenant access** if the backend fails to authorize.

### 3.1. A Worse Anti-Pattern: Forging `Authentication`

```java
// NEVER DO THIS: turning a self-declared role into Spring Security authorities.
var forgedAuthentication =
        new UsernamePasswordAuthenticationToken(
                headerUserId,
                null,
                List.of(new SimpleGrantedAuthority(headerRole)));

SecurityContextHolder.getContext()
        .setAuthentication(forgedAuthentication);
```

The constructor accepting authorities creates a token marked **authenticated**; when sourced from an unverified Header, the application has **authenticated the attacker itself**. Spring Security cannot tell that application code populated identity and authorities improperly.

**Never instantiate `UsernamePasswordAuthenticationToken` or any authenticated `Authentication` to "mark as checked" when you only read a Header.** Only a trusted authentication processor after verifying credentials/tokens/certificates and mapping server policies may produce a trustworthy result.

### 3.2. Adding `@PreAuthorize` Does Not Rescue a Bad Authority Source

Suppose:

```java
@PreAuthorize("hasAuthority('ORDER_READ')")
public OrderView readOrder(String orderId) { /* ... */ }
```

If `ORDER_READ` was assigned from `RequestedRole=ORDER_READ` without verification, method security is merely checking **fake permissions**. The provenance of `Authentication` and authorities matters **just as much as having the annotation**.

### 3.3. Is Treating a Signed Tenant Code as Permission Valid?

Not by default. If `RequestedTenant=TENANT-B` is **signed by partner A** with a valid key, the signature proves **A requested B**, not that A holds rights to B. **Integrity is not authorization.** Authorization still must query the server's registry/policy to verify whether A may access TENANT-B.

## 4. Easily Misunderstood Headers

| Header or Metadata | What It Can Be Used For | Never Infer Directly |
| --- | --- | --- |
| SOAP `RequestedTenant` | Suggests business tenant for data filtering | Caller owns or administers that tenant |
| SOAP `RequestedRole` | Display/context option if permitted by contract | Role/authority inside `Authentication` |
| SOAP `UserId` | Target object identifier requiring verification | Authenticated caller identity |
| SOAP `ClientId` | Correlation/tenant mapping *once verified* | Proof of client identity from string alone |
| HTTP `X-User-Id` | Internal context between trusted hops when verified | Authenticated Internet caller |
| HTTP `X-Tenant-Id` | Tenant request or separately verified delegation | Granted permission without checks |
| `wsa:From` | Logical sender address in WS-Addressing | Verified identity or principal |
| `wsa:ReplyTo`/`FaultTo` | Response/Fault destination per policy | Authorized callback URL or identity proof |
| `wsa:MessageID` | Message ID/correlation | Auth token or replay-free proof |
| `wsse:BinarySecurityToken` | Carries cert/token for security processor | Trusted certificate merely by being in the Header |
| HTTP `Authorization: Bearer ...` | Input credential for resource server to verify | Trusted token before checking signature/issuer/audience/lifetime |

Vocabulary to use in code reviews: **"caller-declared Header X"**, **"verified principal Y"**, **"policy Z grants permission"**. Avoid calling every Header with `auth`/`role` in its name "authentication data" unless it passes through a real security processor.

## 5. Two Safe Design Patterns: Select Tenant vs. Derive Tenant From Principal

### 5.1. Pattern A — Tenant as a Business Parameter, Always Checked Against Policy

When a partner operates across multiple tenants:

```text
Verified principal: partner-A
Allowed tenants:    {TENANT-A, TENANT-C}

SOAP RequestedTenant=TENANT-A  → may proceed
SOAP RequestedTenant=TENANT-B  → access denied
SOAP RequestedTenant=TENANT-C  → may proceed
```

Condition to read an order:

```text
CanReadOrder(principal, tenantId, orderId)
    = Authenticated(principal)
  AND PartnerCanReadTenant(principal, tenantId)
  AND OrderBelongsToTenant(orderId, tenantId)
  AND PrincipalMayReadOrder(principal, orderId)
```

Enforce object/tenant scope in both **service policies and data queries**, such as `findByTenantIdAndOrderId(tenantId, orderId)`. Checking tenant upfront and then calling an unscoped `findById(orderId)` leaves a leak if another layer slips.

### 5.2. Pattern B — Tenant Derived From Verified Identity

If each service account belongs to **only one tenant**, you do not need a `tenantId` Header to determine the tenant:

```text
Verified identity: partner-A
Server registry:   partner-A → TENANT-A

SOAP RequestedTenant = TENANT-A → accept as consistency check (per contract)
SOAP RequestedTenant = TENANT-B → reject mismatch
SOAP missing tenant             → use TENANT-A if contract allows
```

In this pattern, the **effective tenant** comes from the server's principal/registry. The Header may be ignored or checked for consistency; it never overrides the trusted value.

### 5.3. Never Take a Tenant List From an `AllowedTenants` Header

Suppose a client sends:

```xml
<ctx:AllowedTenants xmlns:ctx="https://example.org/soap/context/v1">
    <ctx:Tenant>TENANT-A</ctx:Tenant>
    <ctx:Tenant>TENANT-B</ctx:Tenant>
</ctx:AllowedTenants>
```

That list is also **self-declared data**. For multi-tenant models, obtain the list from a policy server, partner registry, or verified claims **authorized for authorization use**, then check resource ownership rather than trusting self-asserted lists.

## 6. Spring Security: Authenticating Identity at the HTTP Filter Boundary

For partners using **HTTP Bearer JWT**, `SecurityFilterChain` can verify the JWT **before** the SOAP request enters `MessageDispatcherServlet`. On success, Spring Security places `Authentication` into `SecurityContextHolder` for the current HTTP processing thread.

Example:

```java
package com.example.soap.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class SoapHttpSecurityConfiguration {

    @Bean
    @Order(1)
    public SecurityFilterChain soapApi(
            HttpSecurity http) throws Exception {

        http.securityMatcher("/ws/**");

        http.authorizeHttpRequests(authorize ->
                authorize.anyRequest().authenticated());

        http.oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));

        http.sessionManagement(session ->
                session.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS));

        // Appropriate only for SOAP APIs using HTTP Header Bearer tokens,
        // without browser cookies/sessions as authentication credentials.
        http.csrf(csrf ->
                csrf.ignoringRequestMatchers("/ws/**"));

        return http.build();
    }
}
```

**Mandatory preconditions for this sample configuration:**

1. The application has Spring Security and OAuth2 Resource Server/JWT dependencies.
2. A `JwtDecoder` is configured with **issuer, signature/JWK, audience, and lifetime** per trust policy; `oauth2ResourceServer().jwt(...)` alone does not prove all claims are validated properly.
3. Partners genuinely send HTTP `Authorization: Bearer ...`; this snippet does not authenticate `UsernameToken` in SOAP Headers.
4. `/ws/**` matches Spring-WS's **actual Servlet mapping**. If WSDL GET at `/ws/orders.wsdl` is also covered, decide metadata publication policy explicitly.
5. Separate filter chains exist for non-`/ws/**` URLs if the app also exposes REST or an admin UI.
6. **Never disable CSRF globally**: this example exempts CSRF solely on a stateless API not relying on cookie credentials. If browser cookies/sessions can authenticate the SOAP endpoint, CSRF still applies.

**This is one specific authentication model, not mandatory for every SOAP service.** Some partners use mTLS or WS-Security instead of Bearer tokens; choose the matching security integration rather than assuming a `JwtAuthenticationToken` always exists.

### 6.1. A Verified JWT Does Not Mean Every Claim Is a Permission

A token may carry `sub`, `partner_id`, `roles`, or `tenant_id`. The server must verify:

- Signature and allowed algorithms; reject `alg=none` and arbitrary keys.
- Trusted issuer; audience targeting the SOAP API; `exp`, `nbf`/clock skew, and related constraints.
- Mapping from claims to **principal and authorities** via trusted rules, rather than turning every `roles` string into a `GrantedAuthority` if the issuer is not authoritative for that decision.
- Tenant claims carry **agreed semantics** and are checked against server policy if needed.
- Per-operation/resource authorization never relies solely on a validly signed token.

A validly signed JWT issued by **another issuer** is not automatically allowed to call the API. When accepting multiple issuers, identify principals by **issuer + subject** or a server-managed stable ID mapping to prevent `sub` collisions across issuers.

### 6.2. SOAP Headers and HTTP Bearer Tokens Do Not Synchronize Automatically

Example:

```text
HTTP Authorization: Bearer <verified JWT for partner-A>
SOAP RequestedTenant: TENANT-B
SOAP RequestedRole: ADMIN
```

Spring Security identifies the principal as **partner-A**, yet the `TENANT-B` request still requires an explicit check. Spring-WS has no built-in rule promoting `RequestedRole` to a `GrantedAuthority`, and we **must never add that dangerous rule ourselves**.

## 7. A Policy Layer Built on Verified `Authentication`

Instead of letting endpoints inspect `RequestedRole`, define a clear domain boundary. Suppose the system stores tenant permissions in a database/partner registry.

```java
package com.example.soap.orders;

public interface PartnerRegistry {
    boolean canReadTenant(
            String authenticatedPartnerKey,
            String tenantId);
}
```

`authenticatedPartnerKey` is a **normalized identifier from the verified `Authentication`**, never a SOAP Header value. With multiple JWT issuers, this key can be an internal ID mapped from issuer + subject; with mTLS, a registry ID mapped from the verified certificate.

### 7.1. Policy Object Invoked by Spring Method Security

```java
package com.example.soap.orders;

import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

@Service("orderAccess")
public final class OrderAccess {
    private final PartnerRegistry partners;

    public OrderAccess(PartnerRegistry partners) {
        this.partners = partners;
    }

    public boolean canRead(
            Authentication authentication, String requestedTenant) {

        if (authentication == null
                || !authentication.isAuthenticated()
                || authentication instanceof AnonymousAuthenticationToken) {
            return false;
        }

        if (requestedTenant == null
                || !requestedTenant.matches("[A-Z0-9_-]{1,64}")) {
            return false;
        }

        // Authority comes from verified token / server-side mapping,
        // never from SOAP Header RequestedRole.
        boolean canReadOrders = authentication.getAuthorities()
                .stream()
                .anyMatch(authority ->
                        "SCOPE_orders.read".equals(
                                authority.getAuthority()));
        if (!canReadOrders) {
            return false;
        }

        // Safe only if authentication.getName() was mapped by
        // security configuration to a stable internal partner ID.
        String authenticatedPartnerKey =
                authentication.getName();

        return partners.canReadTenant(
                authenticatedPartnerKey, requestedTenant);
    }
}
```

This example uses `authentication.getName()` for illustration. If in your real app `getName()` is an unmapped `JWT.sub` or a potentially colliding certificate `CN`, **never use it directly as the partner key**. Use a `PartnerIdentityResolver` taking the **verified `Authentication`** and resolving the internal ID via issuer + subject or verified certificate identity.

The example uses `SCOPE_orders.read` per the common OAuth2 Resource Server convention for `orders.read`. With mTLS or WS-Security, a **trusted identity mapper must issue this authority from server policy** (or an equivalent authority), never copying it from `RequestedRole`. Permissions are checked alongside tenant lists and object policies.

### 7.2. Enforcing Authorization on Service Methods

```java
package com.example.soap.orders;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {
    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
            "@orderAccess.canRead(authentication, #tenantId)")
    public OrderView findOrder(String tenantId, String orderId) {
        // Query remains scoped by tenant to prevent IDOR/cross-tenant leaks.
        return orders.findByTenantIdAndOrderId(tenantId, orderId)
                .orElseThrow(OrderNotFoundException::new);
    }
}
```

Domain types to define:

```java
public record OrderView(
        String orderId, String tenantId, String status) {
}

public interface OrderRepository {
    java.util.Optional<OrderView> findByTenantIdAndOrderId(
            String tenantId, String orderId);
}

public final class OrderNotFoundException
        extends RuntimeException {
}
```

Each `public` type above belongs in **its own Java file**. `OrderRepository` must execute tenant-aware queries at the datastore/ORM. If per-order checks (owner, department, status) are needed, extend the policy or query for object-level checks; `canReadTenant` is necessary **but not full object authorization** in every product.

**Note on `@PreAuthorize`:** Spring Method Security typically runs via proxies. Calling a protected method via `this.findOrder(...)` inside the same bean can skip the proxy. Invoke through a Spring-managed bean or split services cleanly, and write tests confirming the annotation runs.

### 7.3. Never Rely Solely on `hasRole("ADMIN")`

A partner holding `ROLE_ADMIN` **inside tenant A** is not automatically an admin of tenant B. Multi-tenant systems generally must check:

```text
authenticated principal
  + scoped authority/role
  + allowed requested tenant
  + actual resource belongs to that tenant
  + business preconditions of the operation
  = authorization decision
```

Unscoped roles invite privilege escalation. Consider scoped authorities like `TENANT_A:ORDER_READ`, registry mappings, or a dedicated policy engine rather than a global `ADMIN` string.

## 8. Reading SOAP Headers as Data, Never Granting Permissions in the Parser

Suppose the WSDL/contract defines a SOAP Header block:

```xml
<ctx:RequestedTenant
    xmlns:ctx="https://example.org/soap/context/v1">TENANT-A</ctx:RequestedTenant>
```

A reader should check:

- Exact **QName**, never matching arbitrary prefixes.
- Proper Header placement and SOAP actor/role if specified by contract.
- Header appears **exactly once**, preventing ambiguous/duplicate values.
- Value is plain text, disallowing arbitrary nested XML/CDATA unless permitted by contract.
- Length and format limits.

Then the reader **returns only `requestedTenant`**, never an `Authentication` or `GrantedAuthority`.

### 8.1. Reading Headers via `MessageContext`

```java
package com.example.soap.headers;

import java.util.Iterator;
import javax.xml.namespace.QName;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class RequestedTenantHeaderReader {
    private static final QName TENANT_QNAME = new QName(
            "https://example.org/soap/context/v1",
            "RequestedTenant");

    public String readRequestedTenant(MessageContext context) {
        WebServiceMessage request = context.getRequest();
        if (!(request instanceof SoapMessage soap)) {
            throw new InvalidSoapContextException(
                    "SOAP request required");
        }

        Iterator<SoapHeaderElement> it =
                soap.getSoapHeader().examineAllHeaderElements();
        String tenant = null;
        int count = 0;

        while (it.hasNext()) {
            SoapHeaderElement header = it.next();
            if (!TENANT_QNAME.equals(header.getName())) {
                continue;
            }

            count++;
            if (count > 1) {
                throw new InvalidSoapContextException(
                        "Duplicate tenant header");
            }
            tenant = SimpleHeaderText.read(header.getSource());
        }

        if (count != 1 || tenant == null
                || !tenant.matches("[A-Z0-9_-]{1,64}")) {
            throw new InvalidSoapContextException(
                    "Invalid requested tenant");
        }

        // Never create Authentication or permissions here!
        return tenant;
    }
}
```

This snippet assumes the `SimpleHeaderText` utility defined below and a custom input exception. The reader intentionally **ignores `RequestedRole`, `UserId`, and `ClientId` for granting permissions**.

### 8.2. Constraining XML When Reading Header Values

```java
package com.example.soap.headers;

import javax.xml.XMLConstants;
import javax.xml.transform.Source;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;

public final class SimpleHeaderText {
    private SimpleHeaderText() { }

    public static String read(Source source) {
        try {
            TransformerFactory factory =
                    TransformerFactory.newInstance();
            factory.setFeature(
                    XMLConstants.FEATURE_SECURE_PROCESSING, true);
            factory.setAttribute(
                    XMLConstants.ACCESS_EXTERNAL_DTD, "");
            factory.setAttribute(
                    XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

            Transformer transformer = factory.newTransformer();
            DOMResult result = new DOMResult();
            transformer.transform(source, result);

            Node root = result.getNode();
            if (root instanceof Document document) {
                root = document.getDocumentElement();
            }
            if (!(root instanceof Element element)
                    || element.getChildNodes().getLength() != 1
                    || element.getFirstChild().getNodeType()
                        != Node.TEXT_NODE) {
                throw new InvalidSoapContextException(
                        "Expected simple tenant header text");
            }
            return element.getTextContent().trim();
        } catch (InvalidSoapContextException ex) {
            throw ex;
        } catch (Exception ex) {
            throw new InvalidSoapContextException(
                    "Unable to read tenant header", ex);
        }
    }
}
```

Custom exception:

```java
package com.example.soap.headers;

public final class InvalidSoapContextException
        extends RuntimeException {
    public InvalidSoapContextException(String message) {
        super(message);
    }

    public InvalidSoapContextException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
```

This example receives a `Source` from a SOAP Header **already parsed by Spring-WS's message factory**. It does not replace XXE hardening on the inbound message factory/parser. Depending on the message provider, `Source` may be a `DOMSource`, `SAXSource`, or another implementation; test in production against your **actual message factory**, and never enable external access just to read a Header.

For simple headers, JAXB/schema mapping or built-in message adapters may be cleaner than a manual DOM helper. Either way, **the reader is not a security authenticator**. Every client-supplied Header still requires authorization after being read.

## 9. The SOAP Endpoint Only Forwards Requests to an Authorized Service

Suppose the XSD publishes `GetOrderRequest` and `GetOrderResponse`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/orders/v1"
           xmlns:o="https://example.org/orders/v1"
           elementFormDefault="qualified">
    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Endpoint:

```java
package com.example.soap.orders;

import com.example.soap.headers.RequestedTenantHeaderReader;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class GetOrderEndpoint {
    private static final String NS =
            "https://example.org/orders/v1";

    private final RequestedTenantHeaderReader tenantHeaders;
    private final OrderQueryService orderQueries;

    public GetOrderEndpoint(
            RequestedTenantHeaderReader tenantHeaders,
            OrderQueryService orderQueries) {
        this.tenantHeaders = tenantHeaders;
        this.orderQueries = orderQueries;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            MessageContext context) {

        // Caller-requested data; NOT authentication.
        String requestedTenant =
                tenantHeaders.readRequestedTenant(context);

        // OrderQueryService bean applies @PreAuthorize and tenant-scoped query.
        OrderView order = orderQueries.findOrder(
                requestedTenant, request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.orderId());
        response.setStatus(order.status());
        return response;
    }
}
```

`GetOrderRequest`/`GetOrderResponse` are assumed contract-generated JAXB classes; `RequestedTenantHeaderReader` must be declared as a Spring bean. Each `public` Java type belongs in its own file under the specified package. Deployment requires the corresponding WSDL, JAXB marshaller, exception resolver, registry, repository, and security configuration.

### 9.1. Decision Sequence at the Endpoint

```text
Verified HTTP Bearer token:
  partnerIdentity = PARTNER-A
SOAP Header RequestedTenant:
  requestedTenant = TENANT-B    ← unprivileged data
SOAP Body:
  orderId = ORD-2002            ← unprivileged data

OrderAccess.canRead(principal PARTNER-A, TENANT-B)
  ├── false → AccessDenied; repository never called
  └── true  → OrderRepository.findByTenantIdAndOrderId(
                    TENANT-B, ORD-2002)
                    → object-level rules → Response
```

Never call `repository.findById(orderId)` **before** authorization and use the result to "explain the error" in a way that reveals an object exists in another tenant. Scope the query by tenant and return a policy-compliant public error.

### 9.2. `@PayloadRoot` Is Not Authorization

`@PayloadRoot(namespace=..., localPart=...)` only helps Spring-WS dispatch requests by payload QName. It **does not** verify principals, roles, tenants, or signed parts. `@ResponsePayload` and JAXB marshaling add no permissions either.

Even if the XSD restricts tenant codes to an enum `TENANT-A`/`TENANT-B`, a client can still send a schema-valid value **they are unauthorized to access**. Schema validation checks the **data contract**, not authorization.

## 10. When Using WS-Security: Verify the Signer Before Taking Identity

A SOAP client does not always use HTTP Bearer tokens. In B2B integrations, clients may use:

- `wsse:UsernameToken` with password proof per profile and appropriate TLS.
- `wsse:BinarySecurityToken` carrying an X.509 certificate.
- XML Signatures over the SOAP Body, Timestamp, WS-Addressing Headers, and critical business Headers.
- XML Encryption when the contract requires confidentiality for message parts.

Spring-WS can use **Apache WSS4J** via `Wss4jSecurityInterceptor` to verify security actions. Still, **WS-Security validation and Spring Security `Authentication` are two responsibilities that require explicit integration**. Never infer that a valid `wsse:Security` Header automatically puts the needed principal into `SecurityContextHolder.getContext().getAuthentication()`.

### 10.1. Trusted Pipeline With WS-Security

```mermaid
flowchart TD
    H["SOAP Header with WS-Security / business Headers"] --> V["WSS4J: verify XML Signature / token / Timestamp"]
    V --> C{"Signer certificate + key trusted?"}
    C -->|No| REJ["Security Fault: reject"]
    C -->|Yes| P{"Required SOAP parts actually signed?"}
    P -->|No| REJ
    P -->|Yes| M["Trusted identity mapper: signer → registered partner"]
    M --> A["Authentication / principal / authorities from server policy"]
    A --> B["RequestedTenant remains input requiring verification"]
    B --> Z{"Partner + tenant + order authorization"}
    Z -->|No| REJ2["Access denied"]
    Z -->|Yes| E["Endpoint processes request"]
```

**Preconditions for the flow above:** signatures must be verified by a proper security processor, signer chain/trust/identity verified per policy, and signed-parts enforcement must prove **the exact Body/Headers consumed by the app** were covered. Never read `wsse:BinarySecurityToken` manually and pull `Subject CN` as the principal before WSS4J proves the certificate is trusted.

### 10.2. Example WS-Security Verification Configuration

```java
package com.example.soap.security;

import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class SoapMessageSecurityConfiguration {

    @Bean
    public Wss4jSecurityInterceptor inboundSoapSecurity(
            Crypto partnerSignatureTrustCrypto) {
        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();
        interceptor.setValidationActions("Timestamp Signature");
        interceptor.setValidationSignatureCrypto(
                partnerSignatureTrustCrypto);
        return interceptor;
    }
}
```

This is a **partial configuration**; you still must register the interceptor in `WsConfigurer#addInterceptors(...)` or the endpoint dispatcher. `partnerSignatureTrustCrypto` must come from trusted truststore and X.509 policy configuration—never treat an attacker-attached certificate as a trust anchor.

**`setValidationActions("Timestamp Signature")` alone does not prove all mandatory business Headers and the SOAP Body were signed.** Enforce signed-parts policies, trust, certificate purpose, freshness/replay, algorithm policies, and partner permissions. Never use this bean as proof that `RequestedTenant` is authorized.

### 10.3. Signed Headers Can Still Request Unauthorized Tenants

```text
Certificate signer: partner-A, PKIX verified + valid signature
SOAP Body:          GetOrderRequest(ORD-2002), signed
SOAP Header:        RequestedTenant=TENANT-B, signed
Server registry:    partner-A is allowed only TENANT-A

Cryptographic integrity = PASS
Signer authentication   = PASS
Business authorization  = DENY
```

Never write a dangerous rule like `if (isHeaderSigned("RequestedTenant")) allow`. **A signature binds who sent the value**, not whether server policy permits that value.

### 10.4. Bridging Verified Identity Into Spring Security

When WS-Security serves as the authentication source, a **controlled integration adapter** can:

1. Accept the **verification result** from WSS4J, never raw self-declared SOAP Headers.
2. Confirm the signer/token passed trust, validity, required signed parts, and anti-replay policies.
3. Map the verified signer to an internal `partnerId` via the registry.
4. Look up authorities/tenant scopes from server policy, never from self-declared `RequestedRole`.
5. Build an authenticated `Authentication` through a trusted authentication provider/integration.
6. Attach the security context for **this request** before `@PreAuthorize` services execute, then clean/restore per lifecycle.

Never write an interceptor that reads `wsse:Username` and directly calls:

```java
// WRONG — token or certificate has not actually been verified:
SecurityContextHolder.getContext().setAuthentication(
        new UsernamePasswordAuthenticationToken(
                soapHeaderUsername, null,
                List.of(new SimpleGrantedAuthority(
                        soapHeaderRole))));
```

This remains privilege escalation even when `soapHeaderRole` sits inside `wsse:Security`. A **custom security bridge** must read only trusted verification results and fail closed on verification errors rather than "falling back" to self-declared identity.

**Lifecycle note:** Spring Security servlet filters may clear `SecurityContext` at the end of a request. If a WS-Security interceptor sets the context itself, it must guarantee **no `Authentication` leaks to another request**, including on Faults/exceptions. Use framework-supported integration or an explicit `try/finally` scoped adapter; never store `Authentication` in a singleton field on `@Endpoint`.

### 10.5. Never Mix HTTP and SOAP Authentication Arbitrarily

A request might simultaneously carry HTTP Bearer principal A and WS-Security signer B. Policy must specify:

- Are **both** authentication sources mandatory?
- If so, how must the two identities correlate?
- Which source determines the primary business partner?
- Is delegated identity allowed, and which token/claim proves delegation?
- When A ≠ B, reject or handle per documented policy?

Never pick whichever source is more permissive on conflict, and never let an HTTP `X-User` Header overwrite the signer principal. Ambiguous identity precedence invites **confused deputy** bugs: a privileged component acting on instructions from an under-privileged caller.

## 11. mTLS: TLS-Layer Identity vs. SOAP Headers

With **mutual TLS (mTLS)**, the TLS endpoint requires a client certificate. TrustManager/JSSE/gateway must verify chain, validity, `clientAuth` KeyUsage/EKU, and identity policy.

Yet mTLS authenticates **the TLS connection peer**, not granting automatic authorization to every SOAP Header that peer sends:

```text
TLS verified client certificate:
  subject/registry → partner-A
SOAP RequestedTenant:
  TENANT-B
Server policy:
  partner-A allowed tenants = {TENANT-A}
Authorization result:
  DENY
```

### 11.1. Spring Security X.509 Authentication and Identity Mapping

Spring Security supports X.509 authentication at the servlet layer in suitable deployments. Ensure:

1. The TLS endpoint genuinely **requires and verifies client certificates**.
2. The servlet/container reliably passes the verified certificate chain to Spring Security.
3. X.509 mapping builds the principal from the **verified** certificate identity, linked to server-managed registries and authorities.
4. Do not merely extract `CN` with a regex as a unique partner ID unless PKI guarantees uniqueness and scope.
5. Never allow external HTTP requests to supply certificate data via headers like `X-SSL-Client-Cert` trusted directly by the backend.

`http.x509(...)` by itself **does not turn on mTLS in your load balancer, servlet container, or reverse proxy**. Verify the real TLS termination point and identity handoff.

### 11.2. TLS Terminating at a Gateway

```mermaid
flowchart LR
    C["B2B SOAP client"] -->|"mTLS"| G["API Gateway verifies client cert"]
    G -->|"Mutually trusted backend channel"| S["Spring-WS backend"]
    G -.->|"Verified identity assertion (controlled)"| S
    C -.->|"Untrusted X-Tenant-Id if self-sent"| G
    S --> P["Server-side partner/tenant policy"]
```

When the gateway authenticates clients and passes identity to the backend:

- **Strip and overwrite** same-named internal headers sent by external clients.
- Only **trusted gateways** may produce identity assertions; protect backend links with mTLS/internal auth or signed assertions per policy.
- The backend verifies **issuer/gateway identity**, integrity, freshness, and assertion scope.
- Block direct access to the backend bypassing the gateway.
- Separate **verified identity assertions** from client-declared `X-Tenant-Id`: never merge them.
- Explicitly define the principal/authorities Spring Security creates from the backend verification result.

Never conclude "we are behind a reverse proxy so every header is trustworthy." A misconfiguration allowing direct backend access or letting `X-Verified-User` pass through from the Internet is a critical authentication flaw.

## 12. HTTP Headers, SOAP Headers, and WS-Addressing Are Distinct Layers

A SOAP request may carry multiple metadata layers:

```text
HTTP POST /ws/orders
  Authorization: Bearer <token>          → authentication once verified
  X-Tenant-Id: TENANT-A                  → user input without a trust policy
  X-Forwarded-Proto: https               → proxy metadata, only if proxy trusted

SOAP Envelope
  SOAP Header
    ctx:RequestedTenant = TENANT-B       → business input
    wsa:Action = urn:example:GetOrder    → WS-A action/routing
    wsa:From = https://caller.example    → logical sender address
    wsse:Security = Signature, Token     → must be verified by security processor
  SOAP Body
    GetOrderRequest(orderId=ORD-2002)    → business input
```

| Field | Key Distinction |
| --- | --- |
| `Authorization` (HTTP) | **Input credential to verify**, not a principal by itself |
| `X-Tenant-Id` (HTTP) | Still unprivileged if caller-supplied; no safer than a SOAP Header |
| `ctx:RequestedTenant` (SOAP) | Request context, not a role/authority |
| `wsa:From` | Logical source address per WS-Addressing, **not a verified identity** |
| `wsa:To` | Logical destination address; never use as an arbitrary URL to fetch/proxy |
| `wsa:ReplyTo`/`FaultTo` | Callback EPR; needs allowlists and SSRF/data-leak protections |
| `wsa:MessageID` | Correlation ID, neither an auth token nor an idempotency guarantee |
| `wsse:BinarySecurityToken` | Can carry a certificate; must verify trust/signature |
| `wsu:Timestamp` | Message freshness when verified properly; not an access right |

**A SOAP Header with `mustUnderstand="1"` is not automatically authenticated.** `mustUnderstand` requires the targeted node to understand/process the Header; it does not replace signatures, token validation, or authorization.

### 12.1. Forwarded Headers Serve Routing, Not Identity

`Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` help reconstruct public URLs/schemes behind reverse proxies. They are **not role/tenant claims**. Process them only when traffic comes from trusted proxies with stripping/overwriting configured; never treat raw IPs/headers as partner permission proof.

### 12.2. Routing Actions Must Be Controlled

When endpoint mappings use `@SoapAction`, `@Action`, or `@PayloadRoot`:

- Action/QName selects a handler; it **does not decide whether the caller may run it**.
- WS-A `Action`/`To` may need signing and exact signed-parts verification if they influence routing.
- Operation authorization still must execute against the verified principal.
- Never use a client-supplied HTTP `X-Operation-Role` to bypass authorization for a specific action.

## 13. A Signature on a SOAP Header Still Does Not Grant Permissions

Consider a message with WS-Security XML Signature covering `s:Body` and `ctx:RequestedTenant`. Such a contract lets the server verify **integrity** of both parts, yet the server still must check **who signed** and **which tenants they may access**.

### 13.1. Attack Example With a Signed Role Header

```text
Verified signer: Partner-A
Signed SOAP Header RequestedRole: ADMIN
Signed SOAP Header RequestedTenant: TENANT-B
Signed SOAP Body: DeleteOrder(ORD-2002)

Security:
  Signer trusted? YES
  Signature valid? YES
  Required parts signed? YES

Authorization:
  Partner-A can delete order in TENANT-B? NO

Expected outcome: DENY, order not deleted
```

**None of the three security checks above answers the final question.** A self-declared role, even signed, proves only that the caller claimed that role, not that the system granted it.

### 13.2. Conversely: An Unsigned Critical Header Is Also a Risk

If policy uses `RequestedTenant` for routing, an attacker/intermediary can alter an unsigned Header even if the Body is signed. Hence two checks apply:

1. **Integrity/authenticity:** when a Header carries security-relevant context, verify it is signed/protected per contract, matching the **exact DOM node read by the endpoint** against signed parts.
2. **Authorization:** even when signed by a trusted signer, check whether the value falls within **server-granted permissions**.

Skipping check (1) exposes Headers to tampering in transit; skipping check (2) lets valid callers escalate privileges.

### 13.3. Defending Against XML Signature Wrapping

**XML Signature Wrapping (XSW)** occurs when the signature verifier checks one element while the endpoint/JAXB/reader processes a **different** element with the same name or lookalike ID.

Conceptual example:

```text
Signature verifies:
  <ctx:RequestedTenant wsu:Id="tenant-signed">TENANT-A</...>

Application mistakenly reads:
  <ctx:RequestedTenant>TENANT-B</...>  (not signed)
```

The system must:

- Reject **duplicate `wsu:Id`** values and ambiguous Header blocks per policy.
- Verify exact **node, position, QName, and signed coverage** via WSS4J/security processor.
- Never run broad XPath queries like `//*[local-name()='RequestedTenant']` after security validation.
- Never let the app pick a "first/last header" other than the Header verified by the security engine.
- Enforce SOAP actor/role and multiple `wsse:Security` Header rules per policy.

A valid signature over **one copy of a Header** is not enough to trust the copy the endpoint reads. For integrity-sensitive Header decisions, bind the **actual verified node** to the data the application consumes rather than matching by tag name or `wsu:Id` string alone.

### 13.4. Signed-Parts Policy Is Not Business Policy

| Check | What Flaw Does It Block? |
| --- | --- |
| Valid XML Signature algorithm/digest | Tampering with signed content |
| Valid X.509/trust/token identity | Impersonating untrusted signers |
| Exact signed-parts coverage | Processing unsigned Body/Headers |
| Tenant/object authorization | Valid signers accessing out-of-scope data |
| Server-side repository scoping | Reduces IDOR or data-filtering bugs |
| Replay/idempotency policy | Replaying/duplicating side-effecting calls |

**Every layer required by the contract must pass before accepting a request.**

## 14. Business Headers Can Live in WSDL/XSD—Authorization Is Still Needed

SOAP with Headers can be modeled in WSDL 1.1 via `soap:header` referencing a `wsdl:message`.

Example XSD:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/soap/context/v1"
           xmlns:ctx="https://example.org/soap/context/v1"
           elementFormDefault="qualified">
    <xs:element name="RequestedTenant">
        <xs:simpleType>
            <xs:restriction base="xs:string">
                <xs:pattern value="[A-Z0-9_-]{1,64}"/>
            </xs:restriction>
        </xs:simpleType>
    </xs:element>
</xs:schema>
```

WSDL binding fragment:

```xml
<!-- Fragment: requires wsdl:definitions and valid prefixes/parts. -->
<wsdl:message name="RequestedTenantHeaderMessage">
    <wsdl:part
        name="tenant"
        element="ctx:RequestedTenant"/>
</wsdl:message>

<wsdl:binding name="OrdersSoapBinding"
              type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation
            soapAction="urn:example:orders:GetOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
            <soap:header
                message="tns:RequestedTenantHeaderMessage"
                part="tenant"
                use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

A complete WSDL needs `wsdl`, `soap`, `tns`, `ctx` namespaces, `wsdl:portType`, request/response messages, and service/port definitions. This fragment merely shows how a Header is part of the **contract**, not a runnable application configuration.

### 14.1. XSD Validation Does Not Verify Permissions

`TENANT-B` easily matches `[A-Z0-9_-]{1,64}`. XSD confirms only that the value is **well-formatted**, not that principal A **may access TENANT-B**.

Even with `PayloadValidatingInterceptor`, check **which Body, Headers, and schemas** it validates per config. Do not assume all SOAP Headers or MIME attachments are validated simply because the Body passed XSD.

### 14.2. If a Business Header Is Unnecessary, Omit It

Many operations put `tenantId` in the SOAP Body for contract clarity, yet that **does not turn it into permission**. When the tenant can be derived reliably from the principal, dropping unnecessary Headers makes the API less ambiguous:

```xml
<o:GetOrderRequest xmlns:o="https://example.org/orders/v1">
    <o:orderId>ORD-1001</o:orderId>
</o:GetOrderRequest>
```

The server resolves the tenant from the identity registry, scopes the query by tenant, and still verifies object-level access on `orderId`. When a partner spans multiple tenants, passing the requested tenant in Body or Header works fine as **data**, never as a substitute for authorization.

## 15. Managing SecurityContext Across Requests, Async, and Batches

`SecurityContextHolder` typically holds context bound to the **current thread**. With a servlet filter chain, Spring Security manages lifecycle per request. Never store `Authentication` or `tenantId` in singleton fields:

```java
// WRONG: @Endpoint is a singleton serving concurrent requests.
@Endpoint
public class UnsafeOrderEndpoint {
    private String currentTenant;
    private Authentication currentCaller;
}
```

Two requests from different tenants can run concurrently; mutable fields mix data and contexts. Use local variables, immutable commands/contexts, or proper request-scoped mechanisms.

### 15.1. Async Tasks Do Not Inherit Identity Context Automatically

If an endpoint dispatches to a queue or executor:

```text
SOAP request thread:
  Authentication = partner-A
  RequestedTenant = TENANT-A

Async worker thread:
  SecurityContextHolder may be empty or unrelated
```

Never "fix" this by reading `RequestedTenant` from the message and fabricating an authenticated principal in the worker. Instead:

- Authenticate and authorize **before enqueuing**.
- Record **server-generated job ownership**, tenant scope, and permitted action in an integrity-protected job record.
- Have the worker authenticate its own service identity and verify job ownership/required permissions before acting; avoid trusting raw queue metadata.
- When internal Spring Security context propagation is genuinely needed, use controlled mechanisms like `DelegatingSecurityContextExecutor`/`DelegatingSecurityContextRunnable` with clear lifecycles and zero cross-job reuse.
- Enforce idempotency/replay controls on side-effecting commands.

A principal authorized at enqueue time may lose permissions before the job executes. Policy must decide whether to re-check permissions at execution time; never treat a stale Header snapshot as permanent authorization.

### 15.2. SecurityContext Must Be Cleaned Up Even on SOAP Faults

If a custom WS-Security adapter places `Authentication` into `SecurityContextHolder`, clean/restore it in `finally` or a framework-managed lifecycle hook. A mid-flight SOAP Fault must never leave request A's principal on a thread-pool thread for request B.

## 16. When Verified Data Gets Mistaken for Authorized Data

Some systems fall into subtler traps than trusting raw Headers:

| State | What Can Be Trusted? | What Still Requires Checks |
| --- | --- | --- |
| Valid JWT signature/issuer/audience | Token was minted by a trusted issuer for the expected target | Scopes, resources, tenants, and operation permissions |
| Valid WS-Security signature on Body/Header | Signer sent the signed content | Partner identity and tenant/object rights |
| Trusted mTLS client certificate | TLS peer authenticated at that boundary | Partner account mapping and operation rights |
| Signed `RequestedRole=ADMIN` | Signer claimed ADMIN without transit tampering | Did the server actually grant ADMIN in that tenant? |
| Verified gateway assertion | Trusted gateway issued an identity assertion per contract | Delegation scope, expiry, audience, and resource |
| XSD-valid `RequestedTenant` Header | Syntactically valid string | Is the caller authorized for that tenant? |

### 16.1. Delegation and Impersonation

In B2B flows, a gateway may call a SOAP service **on behalf of an end user**. For example, partner-A acting for user-42:

```text
Authenticated client: partner-A
Claimed on-behalf-of: user-42
RequestedTenant: TENANT-B
```

Simply attaching `user-42` as the principal and checking user-42's permissions is insufficient. You need **verified delegation proof**: a token with valid issuer/audience/scopes, or a contract-approved signed delegation/authorization model. Policy must validate **both the acting partner and the represented user**, bounded by tenant and operations.

Without a delegated authorization model, treat `OnBehalfOfUser` as **unprivileged business input**. A valid partner cannot impersonate arbitrary users on a whim.

### 16.2. Confused Deputy

A SOAP gateway with access to a multi-tenant datastore becomes a **confused deputy** if it acts on self-declared `RequestedTenant` values without checking caller identity. This is not unique to SOAP: any privileged service taking control parameters from a lower-privilege caller must enforce policy.

Solution: keep **caller identity** and **target resource** separate; evaluate `canAct(caller, action, resource)` server-side and enforce it during datastore access.

## 17. Handling SOAP Faults / HTTP Errors Without Leaking Data

Authentication or authorization failures can occur across multiple layers, so clients must not assume every failure produces a SOAP Fault:

| Origin | Example | Typical Response |
| --- | --- | --- |
| Spring Security HTTP filter | Missing/invalid HTTP Bearer token | HTTP 401/403 per entry point / access-denied handler; **may have no SOAP Envelope** |
| TLS/mTLS handshake | Invalid client/server certificate | TLS/transport exception, usually no SOAP Fault |
| WS-Security interceptor | XML Signature, trust, or Timestamp fails | SOAP Security Fault per config/policy |
| SOAP Header reader | Missing, duplicate, or malformed `RequestedTenant` | SOAP Client/Sender Fault or contract error |
| Spring Method Security | Principal unauthorized for tenant | `AccessDeniedException`; requires safe mapping if a SOAP Fault is desired |
| Repository/object policy | Unauthorized or absent in tenant | Public business Fault, optionally hiding resource existence |
| API Gateway/proxy | Rate limit, oversized request | HTTP 429/413/502... not necessarily a SOAP Fault |

### 17.1. Do Not Reveal Resource Existence Through Faults

Suppose partner-A requests `TENANT-B/ORD-2002`. Returning "Order ORD-2002 exists but belongs to TENANT-B" leaks tenant B's data. Policy may return **the exact same public error** for nonexistent objects and unauthorized objects, depending on business requirements.

Never expose raw certificate subjects, JWT claims, allowed-tenant lists, policy expressions, SQL queries, stack traces, or full SOAP Headers in responses.

### 17.2. Never Use "Authentication Failed" for Every Error Kind

A valid token denied access to tenant B is **authorization denied**, not "caller unauthenticated." Maintaining this distinction matters for metrics, audits, client behavior, and debugging. Still, **public messages** may be kept deliberately opaque per security policy to avoid revealing internal state.

To emit SOAP Faults from endpoints, configure `SoapFaultMappingExceptionResolver` or a contract-aligned resolver for `InvalidSoapContextException`, `AccessDeniedException`, and business errors. Remember that the **HTTP `SecurityFilterChain`** can reject requests before the SOAP exception resolver runs; never configure a resolver and assume HTTP 401 is always wrapped in SOAP.

### 17.3. Controlled Audit Logs

A clean log entry:

```text
event=SOAP_AUTHORIZATION_DENIED
operation=GetOrder
authenticatedPartner=partner-A
requestedTenant=TENANT-B
decision=DENY
reason=TENANT_NOT_ALLOWED
correlationId=req-2026-901
```

This is an example, not real data. Tenant codes can be sensitive and should be logged only when policy permits, with strict access controls and retention. **Never log passwords, private keys, raw JWTs, raw SOAP Headers, WS-Security tokens, or full PII.** Sanitize correlation IDs before logging to curb log injection, and never put unique IDs into high-cardinality metric labels.

## 18. Testing Policies: Fake Headers Cannot Mint Permissions

Start by testing **authorization rules independently of SOAP transport**. Prove partner A cannot access tenant B merely by putting TENANT-B or `ADMIN` in a Header.

### 18.1. Unit-Testing `OrderAccess` With a Mock Registry

```java
package com.example.soap.orders;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.junit.jupiter.api.Assertions.*;

class OrderAccessTest {
    private final PartnerRegistry partners =
            (authenticatedKey, requestedTenant) ->
                    "issuer-A|partner-A".equals(authenticatedKey)
                    && "TENANT-A".equals(requestedTenant);

    private final OrderAccess access = new OrderAccess(partners);

    @Test
    void allowsRegisteredTenantOnly() {
        Authentication verifiedTestPrincipal =
                authenticatedTestPartner();

        assertTrue(access.canRead(
                verifiedTestPrincipal, "TENANT-A"));
        assertFalse(access.canRead(
                verifiedTestPrincipal, "TENANT-B"));
    }

    @Test
    void rejectsAnonymousOrAbsentPrincipal() {
        assertFalse(access.canRead(null, "TENANT-A"));
    }

    @Test
    void rejectsMissingTrustedScope() {
        Authentication noReadScope =
                new UsernamePasswordAuthenticationToken(
                        "issuer-A|partner-A",
                        "test-only",
                        List.of(new SimpleGrantedAuthority(
                                "SCOPE_orders.write")));

        assertFalse(access.canRead(noReadScope, "TENANT-A"));
    }

    private static Authentication authenticatedTestPartner() {
        return new UsernamePasswordAuthenticationToken(
                "issuer-A|partner-A",
                "test-only",
                List.of(new SimpleGrantedAuthority(
                        "SCOPE_orders.read")));
    }
}
```

**Important:** this unit test intentionally creates an authenticated `Authentication` as a **test double**. In production, only a trusted authentication mechanism after verifying JWT/mTLS/WS-Security and mapping identity may construct such a principal. Never treat `UsernamePasswordAuthenticationToken` in this test as a runtime "recipe" for turning SOAP Headers into principals.

`rejectsMissingTrustedScope` assumes `OrderAccess` requires `SCOPE_orders.read`, derived from a **verified JWT scope** or server-issued authority after authentication. If your app uses mTLS/WS-Security with another authority scheme, align policies and tests accordingly.

### 18.2. Independent Tests for the SOAP Header Reader

Scenarios:

| SOAP Header | Expectation |
| --- | --- |
| Single `RequestedTenant=TENANT-A` with matching QName | Returns `"TENANT-A"`, **grants no permission** |
| Missing Header when contract mandates it | Input error |
| Two Headers with same QName and different tenants | Reject duplicate; never pick "first" or "last" |
| Different XML prefix, identical namespace URI | Matches QName properly |
| Same local name, different namespace URI | Ignored as non-contract Header |
| String exceeding length limit | Rejected |
| Unexpected XML characters / nested elements | Rejected per schema/policy |
| `RequestedRole=ADMIN` alongside tenant | Reader never promotes it to `GrantedAuthority` |
| `RequestedTenant` on another SOAP role/actor | Handled per profile; never blindly trust another node's Header |
| Unverified dummy WS-Security Header | Produces no verified principal |

**A passing Header parser does not mean authorization passed.** Parser tests should assert normalized output or input exceptions; policy tests determine permissions separately.

### 18.3. Testing Services With Real `@PreAuthorize`

Unit tests calling `new OrderQueryService(...)` directly **do not run method-security proxies**. Test inside a **Spring context with `@EnableMethodSecurity`** or a real integration test:

1. Populate a controlled `Authentication` in `SecurityContextHolder` via test support or `@WithMockUser` with exact authorities; clean up afterward.
2. Call `OrderQueryService` retrieved from the Spring container through its proxy.
3. With principal A + TENANT-B, assert `AccessDeniedException` is thrown and a repository spy confirms **it was never called**.
4. With principal A + TENANT-A, confirm the query executes.
5. Test internal/self-invocation paths to detect proxy bypasses.
6. Verify the real repository returns only objects belonging to the authorized tenant.

Never use `@WithMockUser(username="ADMIN")` to claim production JWT/PKIX/WS-Security verification works—it is a principal-mocking fixture testing only the authorization layer.

## 19. SOAP and Security Integration Test Matrix

### 19.1. HTTP Authentication and Principal Boundaries

| Case | Expected Result |
| --- | --- |
| Missing JWT when filter requires Bearer | HTTP 401 or entry-point denial; never reaches endpoint |
| JWT with invalid signature | Rejected before business logic |
| Expired or not-yet-valid JWT | Rejected |
| JWT with wrong issuer/audience | Rejected when decoder/validator configured properly |
| Valid JWT missing `orders.read` scope | Rejected by method security |
| Valid JWT partner-A, SOAP Header `RequestedRole=ADMIN` | Zero privilege escalation |
| Valid JWT partner-A, SOAP `RequestedTenant=TENANT-B` | Rejected if partner-A is limited to tenant A |
| Valid JWT partner-A, SOAP `RequestedTenant=TENANT-A` | Proceeds to object-level checks |
| HTTP `X-User-Id=admin` sent from Internet | Does not create an admin principal |
| HTTP `X-Tenant-Id=TENANT-B` sent from Internet | Does not bypass registry/policy |
| Two JWT issuers sharing the same `sub` | Never collides partners when policy uses issuer + subject |
| Valid JWT, object belongs to another tenant | Repository/object authorization rejects |

### 19.2. WS-Security and Header Integrity

| Case | What Must Be Proven |
| --- | --- |
| `wsse:Security` has token but invalid signature | Rejected |
| Self-signed signer outside trust policy | Rejected despite mathematically valid XML Signature |
| Signature covers Timestamp only, Body unsigned | Rejected if policy mandates Body |
| Signature covers Body, critical Header unsigned | Rejected if policy mandates that Header |
| Valid signature on Body plus signed `RequestedRole=ADMIN` | Does **not** grant admin unless server policy grants it |
| Partner-A validly signs `RequestedTenant=TENANT-B` | Rejected if unauthorized for tenant B |
| `RequestedTenant` altered after signing | Detected when signed-parts policy covers the Header |
| Duplicate `wsu:Id` / lookalike Header | Rejected or strictly constrained per policy; never reads an unsigned node |
| SOAP Header with `mustUnderstand=1` | Processed by a policy-aware handler rather than merely skipping Faults |
| WS-A `Action` changed while Body stays unchanged | Rejected when mapping/policy requires matching signed Action |
| WS-A `ReplyTo` targeting external host | Callback refused unless allowlisted/authorized |
| SOAP client receives response from wrong signer | Client rejects when response signatures are required by contract |

### 19.3. mTLS and Reverse Proxies

| Case | Expected Result |
| --- | --- |
| Untrusted mTLS client certificate | TLS handshake rejects |
| Trusted client cert belonging to partner B | Zero access to partner A's data |
| Expired cert or wrong `clientAuth` EKU | Rejected per TLS policy |
| Client sends `X-Verified-Client-Cert` | Gateway strips/overwrites; backend ignores client input |
| Direct request to backend bypassing gateway | Blocked by firewall/network/security boundary |
| Gateway sends expired or wrong-audience verified assertion | Backend rejects |
| WSDL/public URL via valid proxy | Endpoint mapping works without altering authorization |
| Spoofed Host/forwarded headers | Never alters tenant/role/identity |
| Unprotected network between gateway and backend | Test flags risk; asserted Headers never trusted blindly |

### 19.4. Business Behavior and Faults

| Case | Expectation |
| --- | --- |
| Request missing mandatory contract tenant | Input Fault; DB never queried |
| Request carrying two conflicting `RequestedTenant` Headers | Fault; never picks arbitrarily |
| Right tenant, order owned by another tenant | Returns no unauthorized data |
| Partner A has read but not delete | `DeleteOrder` rejected |
| Request denied after entering service | Zero write side effects |
| Authz SOAP Fault | Leaks no tenant lists, SQL, JWTs, or cert secrets |
| HTTP 401/403 before SOAP | SOAP client handles HTTP/transport error without forcing Fault parsing |
| 100 concurrent requests across different tenants | Zero principal/tenant mixing across threads |
| Post-request async job | Identity/tenant ownership managed safely without reading stale Headers |
| Retried write operation with arbitrary Headers | Preserves idempotency, replay, and authorization policies |

**Tests must verify both rejection and zero side effects.** A rejected request that already read sensitive data, updated the DB, fired a callback, or recorded an unauthorized event is still a security vulnerability.

### 19.5. Choosing Test Tools by Boundary

| Tool | Best Suited For | Does Not Prove Alone |
| --- | --- | --- |
| JUnit + mock `PartnerRegistry` | Principal–tenant–authority rules | JWT/signature verification |
| Spring Method Security tests | `@PreAuthorize` proxies and repository calls | TLS, HTTP auth, WS-Security |
| `MockWebServiceClient` | SOAP endpoint/Header reader/interceptors in test context | HTTP FilterChain/JWT 401 and real TLS handshakes |
| `MockWebServiceServer` | SOAP client request/response payloads and Headers | Server-side authorization or mTLS |
| HTTP integration test + Spring Security | JWT resource server/filter mapping, 401/403 | WSS4J signed-parts enforcement |
| WSS4J signed-message tests | Signature/token/trust and actual signed Body/Headers | Tenant permissions unless paired with policy tests |
| TLS/reverse-proxy E2E tests | Client certs, trusted proxies, hosts, header stripping | Object-level authorization without DB checks |

In particular, `MockWebServiceClient` typically invokes `MessageDispatcher` directly inside the test context; it **does not prove** servlet HTTP security filters run over the network. Always include real tests hitting `/ws/**` when verifying `SecurityFilterChain`.

## 20. Review and Implementation Checklist

**Before accepting a request:**

1. Pick **one primary verified authentication source** (JWT, mTLS, WS-Security) or define explicit rules when combining them.
2. Construct `Authentication` and authorities **solely** from trusted verification results and server mappings/policies; never take `role`/`tenantId`/`userId` from self-declared Headers.
3. When SOAP Headers carry business context, treat them as **requested context** needing validation and authorization, never verified identity.
4. In multi-tenant systems, check `principal + requestedTenant + operation + resource`, never a global role alone.
5. Keep data queries **tenant-scoped** with object-level policies to reduce IDOR risk.
6. Register `@EnableMethodSecurity`, test proxies, and prevent self-invocation bypasses.
7. With WS-Security, verify **signer trust, timestamp, exact signed parts, and XML Signature Wrapping**, then still enforce tenant permissions.
8. With mTLS via a gateway, protect verified-identity assertions, strip forged Headers, and block direct backend access.
9. With JWT, validate issuer, audience, lifetime, algorithms, and authority mappings; never blindly trust arbitrary custom claims.
10. Distinguish HTTP Headers, SOAP Headers, and WS-Addressing; `wsa:From`/`ReplyTo` are not authentication.
11. Never let SOAP Header input manually construct an authenticated `Authentication`.
12. Never hold principal/tenant in singleton fields; manage `SecurityContext` across request/thread/async lifecycles.
13. Separate security/input/authz SOAP Faults and HTTP/TLS errors without leaking credentials, internal schemas, or unauthorized data.
14. Write negative tests for spoofed `ADMIN`/tenant Headers, valid signers acting out of scope, duplicate Headers, unsigned Headers, and concurrent requests.

**When a legacy contract already misused `RequestedRole` as permission:** do not leave it unchecked for backwards compatibility. You may retain the field during a transition window **strictly as a requested view/mode**, with independent server-side permission checks; version WSDL/XSD, update clients, add anti-spoofing tests, and deprecate the old permission semantics.

## 21. Self-Check Exercises

**Q1.** A SOAP Header contains `RequestedRole=ADMIN` and the Body is completely XSD-valid. Can we allow an administrative operation?

**A:** No. XSD checks syntax, and the Header is caller-declared data. Admin rights must be granted server-side from a verified principal, scope, and resource/tenant policy.

**Q2.** The client uses HTTPS, so `RequestedTenant` is encrypted in transit; can it be treated as access permission?

**A:** No. TLS secures a channel/hop; it does not prove the client is permitted to access the declared tenant. Server-side authentication and authorization are still required.

**Q3.** A request contains `wsse:BinarySecurityToken` with cert `Subject=partner-A`. Is that enough to create principal A?

**A:** No. A security processor must verify the XML Signature/token, certificate trust/purpose, and actual signed parts, then map the verified signer to an internal identity.

**Q4.** Partner-A validly signs the entire SOAP Body and `RequestedTenant=TENANT-B`. Does B belong to A?

**A:** You cannot infer that from the signature. The signature proves only that signer A sent request B. Server registry/policy must confirm A has access to tenant B.

**Q5.** Does `@PreAuthorize("hasRole('ADMIN')")` protect the endpoint if the app builds `GrantedAuthority(ROLE_ADMIN)` from `RequestedRole`?

**A:** No. The authority came from untrusted data, so method security is enforcing fake rights. Fix the **source of principal/authorities**.

**Q6.** Why query `findByTenantIdAndOrderId` even when `@PreAuthorize` is present?

**A:** To constrain data at the datastore layer and mitigate gaps or missing authorization, especially IDOR. For complex object ownership, pair with object-level rules.

**Q7.** `SecurityContextHolder#getContext().getAuthentication().isAuthenticated()` returns `true`. Does that guarantee it isn't anonymous?

**A:** Not yet. `AnonymousAuthenticationToken` can return `true` under that API. Policy must reject anonymous tokens and trust only appropriate authentication mechanisms.

**Q8.** A JWT has a valid signature, yet its `issuer` is not in the trusted issuer set. Can we use `roles` inside the JWT to authorize?

**A:** No. Verify issuer, audience, lifetime, signature/keys, and authority mappings before trusting claims.

**Q9.** An API gateway verifies mTLS and forwards `X-Verified-User` to the backend. When may the backend trust it?

**A:** Only when the gateway is a trusted source, caller-supplied Headers were stripped/overwritten, the backend accepts traffic solely over a trusted channel, and the assertion is verified per policy. Never trust raw forwarded Headers from the Internet.

**Q10.** `wsa:From` claims the client is partner-A. Can it be used as `Authentication#getName()`?

**A:** No. WS-Addressing `From` is a logical sender address, not authentication proof.

**Q11.** A SOAP Signature covers the Body, yet `RequestedTenant` is unsigned and the endpoint uses that Header to pick the tenant. What is the risk?

**A:** An intermediary can modify the unsigned Header. If a Header drives routing/business context, protect its integrity per policy, match the exact signed node, and still enforce tenant permissions.

**Q12.** A SOAP Header contains two `RequestedTenant` elements—one inside the signed region and one unsigned. Should we pick the first value?

**A:** No. Reject duplicate/ambiguous Headers per policy; ensure the endpoint consumes the exact verified node. This is part of defending against XML Signature Wrapping.

**Q13.** Why doesn't a `MockWebServiceClient` test prove the JWT filter on `/ws/**` works?

**A:** Because it typically calls Spring-WS `MessageDispatcher` directly in tests, bypassing the servlet HTTP `FilterChain`. Write an HTTP integration test with real security filters.

**Q14.** A valid token lacks `orders.read`, yet the partner registry allows tenant A. Should the order be read?

**A:** No, when policy requires both operation scope and tenant access. Authority, tenant, and object permissions must **all** be satisfied.

**Q15.** Why shouldn't `currentTenant` be stored in an `@Endpoint` field for other methods to read?

**A:** Endpoints are normally singletons serving concurrent requests; mutable fields mix tenants/identities across requests. Use local state, request scope, or lifecycle-managed contexts.

**Q16.** A client omits the HTTP token and receives HTTP 401 from Spring Security. Will it always receive a SOAP Fault?

**A:** No. Filters can reject before the SOAP message is parsed, returning an HTTP error with no SOAP Envelope. Clients must handle both transport/HTTP errors and SOAP Faults.

**Q17.** Partner-A has access to TENANT-A but tries to read `ORD-9009` owned by TENANT-B; why isn't checking `RequestedTenant=TENANT-A` alone enough?

**A:** Because the order ID can point to another tenant's object. Repositories must scope by both tenant and object ID, alongside object-level ownership/permission checks.

**Q18.** A SOAP request includes `OnBehalfOfUser=user-42`. Is that enough to assign principal `user-42` and act with their permissions?

**A:** No. You need an authenticated and authorized delegation/impersonation mechanism, scoped by tenant/operation. A self-declared field is just request data.

## Takeaways

- **Never promote self-declared business SOAP/HTTP Headers into `Authentication` or `GrantedAuthority`.** `tenantId`, `role`, `userId`, and `clientId` are plain request data until verified/authorized by a trusted source.
- **Authentication identifies the caller; authorization decides what the caller may do with tenants and resources.** A valid signature, token, or certificate does not grant blanket permissions.
- **Spring Security `SecurityFilterChain` and `@PreAuthorize` must rely on verified principals/authorities.** You cannot secure a system if the app mints permissions from fake Headers.
- **Even a signed Header can request unauthorized access.** WS-Security provides integrity and signer authentication; pair it with signed-parts policies, XSW defenses, and independent business authorization.
- **Query by both tenant and object ID** to prevent cross-tenant leaks/IDOR; never rely solely on Headers or global roles.
- **mTLS, JWT, WS-Security, HTTP Headers, and WS-Addressing are distinct boundaries.** Gateways must strip spoofed Headers, protect identity assertions, and enforce backend authorization.
- **SOAP Faults and HTTP 401/403/TLS errors arise at different layers.** Never leak secrets, and verify that denied requests create zero side effects.
- **Test spoofed roles/tenants, valid signers acting out of scope, duplicate Headers, unsigned Headers, and concurrent requests.** Happy-path tests alone never prove protection works.
