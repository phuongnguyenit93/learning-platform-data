# Distinguishing Routing Keys from Authentication or Authorization Evidence

## Learning objectives

In the **Message Routing** chapter of the **SPRING_WEB_SERVICES** module, this lesson focuses on a vital security principle of enterprise SOAP integration: **data used to select a processing target does not itself prove who sent the message or what the sender is allowed to do**.

After this lesson, you will be able to:

1. Distinguish **routing**, **authentication**, and **authorization** in Spring Web Services (Spring-WS).
2. Identify SOAP routing keys: payload root QName, HTTP `SOAPAction`, WS-Addressing Action/To, endpoint paths, and contract metadata.
3. Explain why `tenantId`, `customerId`, `userId`, `correlationId`, custom SOAP Headers, or `mustUnderstand` are **not** authentication evidence even when useful for routing, lookup, or logging.
4. Understand the conceptual order of `MessageDispatcherServlet`, `EndpointMapping`, `EndpointInvocationChain`, `EndpointInterceptor`, `EndpointAdapter`, and security components.
5. Design contract-first endpoints using `@PayloadRoot` while obtaining the **authenticated caller** from a trusted mechanism and enforcing tenant/resource authorization in the application service.
6. Recognize when **TLS/mTLS**, **WS-Security**, XML signatures, tokens, timestamps, anti-replay, and certificates provide meaningful evidence, and what else must be verified.
7. Analyze attacks such as spoofing `SOAPAction`, WS-Addressing, tenant IDs, forwarded headers, cross-tenant access, and XML Signature Wrapping.
8. Design a test matrix proving requests route properly **and** are rejected when unauthenticated or unauthorized.

## 1. Three distinct questions for a SOAP request

A client sends a request to view an invoice:

```xml
<inv:GetInvoiceRequest xmlns:inv="urn:example:invoices:v1">
    <inv:tenantId>tenant-a</inv:tenantId>
    <inv:invoiceId>INV-000042</inv:invoiceId>
</inv:GetInvoiceRequest>
```

From this XML, the application learns the **operation type** and **requested object**. Yet it still does not know who actually sent it or whether that caller is permitted to view the invoice.

| Question | Concept | Typical Outcome |
| --- | --- | --- |
| "Which operation should handle this message?" | **Routing** | Selects the `GetInvoice` endpoint from payload QName or `SOAPAction`. |
| "Who is the actual sender?" | **Authentication** | Establishes a verified identity, such as `partner-service-a` or an authenticated user. |
| "Is that identity allowed to view this invoice?" | **Authorization** | Checks `invoice:read` permission, tenant scope, and access to `INV-000042`. |

### 1.1. Routing does not prove identity

A routing key like `GetInvoiceRequest` is a **handler selection signal**, not a password or signature. Any caller who can send data to the endpoint can construct XML with that QName.

Similarly, an HTTP request carrying:

```http
SOAPAction: "urn:example:invoices:v1/GetInvoice"
```

is merely **self-declaring operational intent**. That header does not prove `invoice:read` permission, nor does it prove the tenant belongs to the sender.

### 1.2. Authentication does not automatically imply authorization

Even if TLS/mTLS or WS-Security proves the sender is `partner-service-b`, that gives no basis to assume they may read `tenant-a`'s data. Authentication answers **who**; authorization answers **what they may do, on which object, within what scope**.

### 1.3. One field can serve routing while still needing permission checks

In a multi-tenant service, `tenantId` may indicate **which data partition to target**. Still, before reading or returning data, the application service must check `tenantId` against **verified identity and permissions**.

Minimum rule:

> Never turn a client-supplied value into a "trusted identity" just by naming a field `authenticatedUser`, `role`, `tenantId`, or `securityContext`.

## 2. Common routing keys in Spring-WS

The data sources below can help a system pick a handler, yet their trustworthiness and security significance differ.

| Field / Key | Where Read | Purpose | Proves Identity / Permission? |
| --- | --- | --- | --- |
| **Payload root QName** | Direct business element in SOAP Body | Maps `GetInvoiceRequest` operation with `@PayloadRoot`. | **No**. |
| **SOAPAction** | SOAP 1.1 HTTP header per binding | Selects operation or aids dispatch with `@SoapAction`. | **No**. |
| **WS-Addressing Action** | `wsa:Action` SOAP Header | Expresses message action; may drive routing. | **No**, if only reading the value. |
| **WS-Addressing To** | `wsa:To` SOAP Header | Identifies logical target per WS-Addressing. | **No**; must check against endpoint/policy. |
| **HTTP URL/path** | HTTP request target | Selects service/servlet or gateway route. | **No**. |
| **Host/X-Forwarded-Host** | HTTP/gateway metadata | Virtual host or public URL. | **No**; trust forwarded metadata only from configured proxies. |
| **tenantId/customerId** | SOAP Body or custom SOAP Header | Selects data domain, partner, or business branch. | **No**; requires authorization check. |
| **MessageID/correlationId** | WS-Addressing/custom Header | Request tracking, log correlation, sometimes deduplication. | **No**; does not replace anti-replay. |
| **actor/role** | SOAP Header attribute | Designates SOAP node expected to process header. | **No**. |
| **mustUnderstand** | SOAP Header attribute | Requires target node to understand/process a mandatory header. | **No**. |
| **Verified certificate/token** | TLS or WS-Security/security stack | Establishes trusted identity and attributes per policy. | Can serve as **authentication input**; does not itself grant per-resource permissions. |

A piece of data **becomes security evidence only** after proper verification, binding to a trusted principal within the right trust scope, and evaluation by application policy. For example, a `tenantId` inside a **signed Body** has integrity once the signature verifies, yet being signed **still does not authorize** the caller to read that tenant's invoices.

## 3. What does SOAP routing read from XSD/WSDL?

In **contract-first** design, XSD defines business elements while WSDL 1.1 describes operations, messages, bindings, and service ports.

Abbreviated XSD example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:invoices:v1"
    targetNamespace="urn:example:invoices:v1"
    elementFormDefault="qualified">

    <xs:element name="GetInvoiceRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="tenantId" type="xs:string"/>
                <xs:element name="invoiceId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetInvoiceResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="invoiceId" type="xs:string"/>
                <xs:element name="amount" type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

In WSDL 1.1, `wsdl:message` can reference the element:

```xml
<wsdl:message name="GetInvoiceInput">
    <wsdl:part name="parameters" element="inv:GetInvoiceRequest"/>
</wsdl:message>
```

and the SOAP 1.1 operation binding can declare:

```xml
<wsdl:operation name="GetInvoice">
    <soap:operation
        soapAction="urn:example:invoices:v1/GetInvoice"/>
    <wsdl:input>
        <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
        <soap:body use="literal"/>
    </wsdl:output>
</wsdl:operation>
```

These WSDL snippets are **excerpts only**; a complete WSDL document also contains `definitions`, `types`, `portType`, `binding`, `service`, and valid namespace declarations.

### 3.1. What do XSD/WSDL guarantee?

XSD validation checks that `tenantId` and `invoiceId` exist and are strings; with pattern, enumeration, or length facets, it checks syntax further.

WSDL tells clients which request/response and `SOAPAction` `GetInvoice` expects. However:

- XSD **does not verify** who the caller is.
- Declaring an operation in WSDL **does not authorize** calling that operation.
- Successful JAXB unmarshalling **does not prove** any request field is trustworthy.
- Generating a client proxy from WSDL **does not guarantee** the client configured WS-Security or mTLS properly.
- Presence of `tenantId` does not prove the principal may access that tenant.

Contract documentation must include a **security profile**: authentication method, trusted keys/certificates, signing scope, timestamps, anti-replay, and authorization policies.

## 4. Payload QName: a syntactically reliable routing key, untrusted for provenance

A SOAP 1.1 request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:invoices:v1">
    <soap:Body>
        <inv:GetInvoiceRequest>
            <inv:tenantId>tenant-a</inv:tenantId>
            <inv:invoiceId>INV-000042</inv:invoiceId>
        </inv:GetInvoiceRequest>
    </soap:Body>
</soap:Envelope>
```

`@PayloadRoot` maps by **QName** `{urn:example:invoices:v1}GetInvoiceRequest`, i.e., namespace URI and local name. Changing prefix `inv` to `i` while pointing to the same namespace **does not alter** the QName.

Spring-WS can route:

```java
@Endpoint
public class InvoiceEndpoint {

    private static final String NAMESPACE =
            "urn:example:invoices:v1";

    @PayloadRoot(
        namespace = NAMESPACE,
        localPart = "GetInvoiceRequest")
    @ResponsePayload
    public GetInvoiceResponse getInvoice(
            @RequestPayload GetInvoiceRequest request) {
        // ...
    }
}
```

This is an **endpoint skeleton**, assuming JAXB classes and Spring-WS configuration exist. It describes only **handler selection**, not authentication or authorization.

### 4.1. An exact QName is not integrity proof

An attacker can copy a valid QName and change `invoiceId`. If the server relies solely on `@PayloadRoot`, it still selects the exact same method.

Consider:

```text
SOAP request A:
{urn:example:invoices:v1}GetInvoiceRequest
  tenantId = tenant-a
  invoiceId = INV-000042

SOAP request B:
{urn:example:invoices:v1}GetInvoiceRequest
  tenantId = tenant-b
  invoiceId = INV-999999

Both A and B match the same @PayloadRoot.
Whether the caller may access each invoice is a SEPARATE question.
```

**If an application treats a "routed" QName as authenticated**, it becomes vulnerable to access-control flaws. That is a **trust-boundary** mistake, not a bug in `@PayloadRoot`.

## 5. SOAPAction and WS-Addressing: describing the action, not proving the caller

### 5.1. HTTP SOAPAction in SOAP 1.1

SOAP 1.1 over HTTP typically carries:

```http
POST /ws/invoices HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:invoices:v1/GetInvoice"
```

`SOAPAction` can be mapped via `SoapActionAnnotationMethodEndpointMapping`/`@SoapAction`. Because it is an HTTP header supplied by the sender or an intermediary hop, it **can be spoofed or altered** without proper protection/checks.

**Common pitfall:** treating `SOAPAction="AdminExportInvoices"` as meaning the caller holds an admin role. Any client can set that string. `SOAPAction` itself carries zero authentication or authorization evidence.

### 5.2. WS-Addressing Action is a SOAP Header, not SOAPAction

WS-Addressing uses headers such as `wsa:Action`, `wsa:To`, `wsa:MessageID`, and `wsa:ReplyTo` per the agreed WS-Addressing version.

Illustrative example:

```xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:invoices:v1/GetInvoice
</wsa:Action>
```

`wsa:Action` also expresses the **action**, yet lives inside the **SOAP Header**, not HTTP `SOAPAction`. Unless signed and verified under policy, this header can be modified.

Even when a signature protects `wsa:Action`, the system must still verify the signer **is authorized to perform** that action.

### 5.3. Checking consistency across indicators

Suppose a request carries:

```text
SOAPAction: urn:example:invoices:v1/DeleteInvoice
WS-Addressing Action: urn:example:invoices:v1/DeleteInvoice
SOAP Body payload QName: {urn:example:invoices:v1}GetInvoiceRequest
```

The indicators **disagree**. A system with multiple mappings might choose different endpoints depending on `EndpointMapping` order, or reject per policy.

Safe design approach:

1. Pick the primary routing rule per WSDL, usually **payload QName** for contract-first document/literal.
2. If using `SOAPAction` or WS-Addressing Action, define the expected Action–QName relationship for every operation.
3. **Reject or raise a Fault** when indicators conflict per policy; never silently let a seemingly "higher-privilege" action bypass permissions.
4. Enforce authorization by **authenticated caller + operation + resource/tenant** regardless of which mapping chose the endpoint.

Rejecting contradictions may require a dedicated interceptor or protocol check; merely placing multiple annotations on a method does not enforce consistency automatically.

## 6. Spring-WS mechanics and where trust boundaries sit

A typical processing path:

```mermaid
flowchart TD
    C["SOAP client / caller"] --> T["TLS / reverse proxy / HTTP transport"]
    T --> D["MessageDispatcherServlet / MessageDispatcher"]
    D --> M["EndpointMapping selects endpoint from QName/Action"]
    M --> CH["EndpointInvocationChain + interceptors"]
    CH --> V["Configured schema / WS-Security checks"]
    V -->|Fail| F["Reject / SOAP Fault or transport error"]
    V -->|Pass| A["EndpointAdapter and JAXB"]
    A --> E["@Endpoint"]
    E --> P["Authenticated caller from trusted security context"]
    E --> U["Application use case"]
    P --> U
    U --> Z{"Caller authorized for tenant + resource?"}
    Z -->|No| R["Deny safely"]
    Z -->|Yes| DB["Tenant-scoped repository"]
    DB --> O["SOAP response"]
```

The diagram shows the conceptual architecture. TLS/mTLS at a gateway can authenticate the caller before Spring-WS runs, whereas **WS-Security header processing in a Spring-WS interceptor typically runs after `EndpointMapping` has selected the chain**.

### 6.1. Impact on custom routing

Spring-WS invokes `EndpointMapping` from `MessageDispatcher` to locate the endpoint and `EndpointInvocationChain`. Only then does the chain run `EndpointInterceptor`s. Consequently:

- A custom `EndpointMapping` **reading raw `tenantId` or `wsa:Action` before security interceptors** is reading data *not yet verified by security interceptors*.
- If the mapping only selects **one functional handler** where subsequent checks still apply, risk is manageable.
- If the mapping picks **a path with a weaker security policy**, or selects a tenant database/secret prior to verification, a spoofed value creates a vulnerability.
- You cannot fix this by saying "there's a `Wss4jSecurityInterceptor` somewhere" if that interceptor **is not attached to every path needing protection**.

**Design rule:** mappings should depend on **stable contracts** (QName/Action) and every protected endpoint must pass through mandatory security checks. If you must select backends using a trusted principal, do so **after authentication**, at an authenticated gateway or a security-aware application/routing layer—never from raw headers.

### 6.2. EndpointInterceptor is not always a "filter before everything"

`EndpointInterceptor.handleRequest` runs **after mapping resolves an endpoint/chain**, before `EndpointAdapter` calls the method. It is the right spot for schema validation, WS-Security, and shared policies, yet does not run by default for requests with **no endpoint mapping**.

Therefore, add transport/gateway protections for unmapped requests, malformed XML, oversized payloads, or requests attempting to hit an interceptor-free branch. Never rely on an interceptor attached to a few QNames to guard all published or future operations.

### 6.3. Choose a "fail closed" policy

A system should deny requests when:

- Required authentication evidence is missing.
- Signatures are invalid, miss critical signed parts, or fail to bind to a trusted principal.
- The requested tenant lies outside the caller's permitted scope.
- The operation requires special permissions the principal lacks.
- A security interceptor is missing or misconfigured for a sensitive endpoint.
- Routing indicators contradict each other per published policy.

"Fail closed" does not mean returning one identical HTTP status for all errors; it means **no business side effects execute and no protected data is returned unless prerequisites are verified**.

## 7. Table distinguishing claims from evidence

Values that look like proof are often just **claims**:

| Observed Input | Possible Use | Required Before Trusting? |
| --- | --- | --- |
| `userId=admin` in Body | Business data or acting-on-behalf-of request | Authenticate caller and verify delegation authorization; never trust self-asserted strings. |
| `tenantId=tenant-a` in Body | Select requested tenant | Verify caller has access to `tenant-a` and the specific invoice. |
| `role=MANAGER` in custom Header | Client-supplied metadata | Meaningful only if asserted/signed by a trusted system per policy. |
| `SOAPAction=GetInvoice` | Select operation | Requires operation/resource authn and authz. |
| `wsa:Action=GetInvoice` | WS-Addressing routing | Check consistency; if security-sensitive, require integrity protection per policy. |
| `wsa:MessageID` | Correlation, deduplication | Replay prevention needs authenticated identity, timestamps/nonces, and state cache. |
| `X-Forwarded-Client-Cert` | May forward identity through gateway | Trust only when trusted gateway **strips/overwrites** external headers over a protected channel with direct backend access blocked. |
| `wsse:Security` present | Indicates client sent a security header | Must validate structure, tokens/signatures, certificate trust, timestamps, and signed parts. |
| Valid XML signature | Integrity/authenticity of **actually signed** parts under trusted key | Still requires key-to-identity mapping, policy, anti-replay, and authorization. |
| Trusted mTLS certificate | Peer authentication on TLS hop | Must map certificate identity to operation/tenant permissions; check proxy hops. |

A valid signature is **evidence about the signed data under a specific key** within a trust context—not an "all-access pass." If the SOAP Body is signed while routing/identity-critical headers are unsigned, those headers may still be tampered with depending on setup and security profile. If the validator verifies a signature on one element while the endpoint reads an unsigned duplicate, the system faces **XML Signature Wrapping**.

## 8. Cross-tenant attack: case study

Suppose `partner-b` is validly authenticated and authorized only for `tenant-b` data. An endpoint does:

```java
// Anti-pattern: never use in production!
@PayloadRoot(
    namespace = "urn:example:invoices:v1",
    localPart = "GetInvoiceRequest")
@ResponsePayload
public GetInvoiceResponse getInvoice(
        @RequestPayload GetInvoiceRequest request) {

    // tenantId comes straight from client input with zero permission checks.
    Invoice invoice = repository.findByTenantIdAndInvoiceId(
            request.getTenantId(), request.getInvoiceId());

    return mapper.toResponse(invoice);
}
```

The caller simply changes:

```xml
<inv:tenantId>tenant-b</inv:tenantId>
```

to:

```xml
<inv:tenantId>tenant-a</inv:tenantId>
```

Routing still matches `GetInvoiceRequest` and the repository can retrieve `tenant-a` data. This is **Broken Object Level Authorization (BOLA)/IDOR**, not a missing WSDL or wrong QName.

### 8.1. Fix with post-authentication authorization checks

Proper flow:

```text
Authenticated caller: partner-b
  |
  | request tenantId = tenant-a, invoiceId = INV-000042
  v
Application service
  |
  +-- does caller have invoice:read for tenant-a?  ---> NO
  |
  +-- Do not read or return tenant-a data.
  +-- Return policy-compliant access error without revealing invoice existence.
```

Verify permissions on both **tenant** and **resource**. Comparing `caller.tenantId == request.tenantId` alone can fall short when:

- One caller is authorized for multiple tenants.
- A user belongs to a tenant yet may view only their assigned invoices.
- Caller has `invoice:read` yet lacks permission for sensitive invoices.
- A service account may call read operations yet not download attachments.

### 8.2. Queries must also be scoped

Beyond authorization, the repository should query by verified tenant:

```java
Optional<InvoiceSummary> findByTenantIdAndInvoiceId(
        String tenantId, String invoiceId);
```

Avoid querying solely by an `invoiceId` that may not be globally unique and accidentally leaking cross-tenant rows. Tenant-scoped queries are defense-in-depth; they **do not replace** caller permission checks.

## 9. Designing a Spring-WS endpoint separating routing and access control

Components used:

- `GetInvoiceRequest` and `GetInvoiceResponse`: XSD-generated JAXB classes.
- `InvoiceEndpoint`: SOAP adapter with fixed `@PayloadRoot`.
- `VerifiedCallerProvider`: abstraction supplying the **verified identity**, never read from request payloads.
- `InvoiceQueryUseCase`: application service deciding whether the invoice may be read.
- `InvoiceRepository`: fetches data by tenant and invoice ID.
- `InvoiceSoapMapper`: maps permitted business results to JAXB responses.

### 9.1. Defining the verified caller

```java
package com.example.invoice.application;

import java.util.Set;

public record VerifiedCaller(
        String subject,
        Set<String> tenantIds,
        Set<String> permissions) {

    public boolean hasTenant(String tenantId) {
        return tenantIds.contains(tenantId);
    }

    public boolean hasPermission(String permission) {
        return permissions.contains(permission);
    }
}
```

**Important:** this record is merely a data type. Calling `new VerifiedCaller("admin", ..., ...)` **does not perform authentication**. Only code inside the trust boundary may construct it after verifying mTLS/tokens/WS-Security or an approved organizational mechanism.

In production systems, enforce immutability, null checks, and principal provenance—e.g., via compact constructors and `Set.copyOf(...)`. This short example illustrates dependency flow, not a complete security framework.

### 9.2. Abstraction to retrieve verified identity

```java
package com.example.invoice.application;

public interface VerifiedCallerProvider {
    VerifiedCaller requireVerifiedCaller();
}
```

A proper implementation retrieves the authenticated principal from **Spring Security context**, verified WS-Security results, or mTLS identity passed by infrastructure **over a trusted channel**. It must **fail** when no verified principal exists.

Never write an implementation like:

```java
// WRONG: a header name does not turn it into verified identity.
return new VerifiedCaller(
        request.getHeader("X-User-Id"),
        Set.of(request.getHeader("X-Tenant-Id")),
        Set.of("invoice:read"));
```

This bad snippet only illustrates the risk. Behind a gateway, the backend must block direct bypass access, the gateway must strip/overwrite caller-sent headers of the same name, and identity must travel over a secured connection or verified internal token/signature. Never trust "gateway headers" unless you can prove **only** the trusted gateway can set them.

### 9.3. Application use case enforcing authorization

```java
package com.example.invoice.application;

public interface InvoiceQueryUseCase {
    InvoiceSummary getInvoice(
            VerifiedCaller caller,
            String requestedTenantId,
            String invoiceId);
}
```

Implementation:

```java
package com.example.invoice.application;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DefaultInvoiceQueryUseCase implements InvoiceQueryUseCase {

    private final InvoiceRepository repository;
    private final InvoiceAuthorization authorization;

    public DefaultInvoiceQueryUseCase(
            InvoiceRepository repository,
            InvoiceAuthorization authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    @Override
    @Transactional(readOnly = true)
    public InvoiceSummary getInvoice(
            VerifiedCaller caller,
            String requestedTenantId,
            String invoiceId) {

        if (caller == null
                || !caller.hasTenant(requestedTenantId)
                || !caller.hasPermission("invoice:read")) {
            throw new InvoiceAccessDeniedException();
        }

        InvoiceSummary invoice = repository
                .findByTenantIdAndInvoiceId(
                        requestedTenantId, invoiceId)
                .orElseThrow(InvoiceNotAvailableException::new);

        if (!authorization.canRead(caller, invoice)) {
            throw new InvoiceAccessDeniedException();
        }

        return invoice;
    }
}
```

`InvoiceRepository`, `InvoiceAuthorization`, `InvoiceSummary`, and the exceptions are assumed to exist in the application module. **This is an architectural skeleton**, not a standalone compilable project.

Points to preserve in production:

1. **Never trust `requestedTenantId`** just because it passes XSD validation.
2. Check operation/tenant permissions **before querying** whenever possible.
3. Scope queries by tenant to avoid accidental cross-tenant leakage.
4. Check authorization on the **specific invoice** before returning the response.
5. To prevent leaking resource existence, design access-denied/not-found errors per policy; keep internal logs separate from client-visible messages.
6. Domain logic can add further controls by data source, time window, invoice type, status, and rate limits.

### 9.4. SOAP endpoint acts strictly as an adapter

```java
package com.example.invoice.soap;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class InvoiceEndpoint {

    private static final String NS = "urn:example:invoices:v1";

    private final VerifiedCallerProvider callers;
    private final InvoiceQueryUseCase useCase;
    private final InvoiceSoapMapper mapper;

    public InvoiceEndpoint(
            VerifiedCallerProvider callers,
            InvoiceQueryUseCase useCase,
            InvoiceSoapMapper mapper) {
        this.callers = callers;
        this.useCase = useCase;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetInvoiceRequest")
    @ResponsePayload
    public GetInvoiceResponse getInvoice(
            @RequestPayload GetInvoiceRequest request) {

        VerifiedCaller caller = callers.requireVerifiedCaller();

        InvoiceSummary result = useCase.getInvoice(
                caller, request.getTenantId(), request.getInvoiceId());

        return mapper.toResponse(result);
    }
}
```

This snippet assumes imports for project application/JAXB/mapper types. Meaning:

- `@PayloadRoot` handles **routing**.
- `VerifiedCallerProvider.requireVerifiedCaller()` requires **authentication** to have completed.
- `InvoiceQueryUseCase` enforces **authorization** bound to tenant and resource.
- `InvoiceSoapMapper` converts only the authorized result into JAXB XML.

This design does not create security by itself: you must wire a **trusted provider**, security interceptors/gateway, and safe exception resolvers. Its goal is **preventing confusion between responsibilities**.

### 9.5. Why not authorize inside `@PayloadRoot`?

`@PayloadRoot` has only `namespace` and `localPart`, not "whether the signer can access this invoice." Use it to map a **message type**, not as an RBAC/ABAC engine.

Putting all permission checks inside a custom `EndpointMapping` before security interceptors risks inspecting unverified data or accidentally creating interceptor-bypass paths. Select the **functional** endpoint first, while forbidding business effects until **authentication + authorization** succeed.

## 10. At which layers does authentication happen?

### 10.1. TLS and mTLS

**TLS** secures the transport channel; **mTLS** authenticates the peer via certificates on the current TLS hop. Still, holding a trusted certificate does not prove access rights to a specific tenant or resource.

A system with path:

```text
Client --mTLS--> Gateway --TLS/mTLS--> Spring-WS backend
```

must define:

- Where does the gateway authenticate the client?
- How does the gateway pass the **verified identity** to the backend?
- Can the backend be reached directly bypassing the gateway?
- Does the gateway strip/overwrite client-sent identity headers?
- Does the backend verify connections from the gateway and bind the principal?
- Are additional permissions or message-level security policies enforced between hops?

**Never treat `X-Forwarded-Client-Cert` or `X-User-Id` as automatically safe** if clients can supply those headers. Headers are just metadata transport; trust depends on network architecture and sender verification.

### 10.2. WS-Security

In SOAP, a `wsse:Security` header can carry tokens, timestamps, signatures, and encryption info. When using Spring-WS with WSS4J, interceptors validate according to policy.

Key requirements:

1. Validate tokens/signatures with the right keys and **certificate trust chain**.
2. Verify which parts were signed and **which parts the application actually uses**.
3. When routing uses `wsa:Action`/`wsa:To` or other security-relevant headers, ensure policy requires signing them too.
4. Validate timestamps/validity windows and anti-replay per policy—never rely on `MessageID` alone as proof.
5. Defend against XML Signature Wrapping and mismatches between principal, action, and resource.
6. Prevent bypasses via missing `mustUnderstand` or modified `role` attributes.
7. Map verification results to a trusted **authenticated principal** for authorization.

Example SOAP header with `wsse:Security`:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
    <wsse:Security soap:mustUnderstand="1">
        <!-- Token / Timestamp / Signature following the active profile -->
    </wsse:Security>
</soap:Header>
```

This is **purely a structural placeholder**, not a complete valid WS-Security message. Never treat `soap:mustUnderstand="1"` or the mere presence of `wsse:Security` as proof a signature was verified.

### 10.3. Authentication does not replace authorization

A certificate may authenticate `partner-a`, yet the application service still enforces policies like:

```text
principal = partner-a
operation = invoice:read
requestedTenant = tenant-b
invoiceId = INV-000042

policy:
  partner-a is allowed invoice:read on tenant-a
  partner-a is NOT authorized for tenant-b

=> DENY, even though signature and mTLS are both valid.
```

Even more critical with **delegation**: if a partner calls on behalf of an end user, require verified **delegation/acting-on-behalf-of** evidence and permission scoping. Never read `endUserId` from the Body and treat it as an authorized identity.

## 11. SOAP Header actor, role, and mustUnderstand do not grant permissions

SOAP Headers have three commonly misunderstood attributes:

| Attribute | SOAP Version | Actual Meaning | Does NOT Mean |
| --- | --- | --- | --- |
| `actor` | SOAP 1.1 | Designates the SOAP actor expected to process the header. | "This actor has been authenticated." |
| `role` | SOAP 1.2 | Designates the SOAP node role expected to process the header. | "A node with this role has business permissions." |
| `mustUnderstand` | SOAP 1.1/1.2 | Target node must understand/process the mandatory header or return a `MustUnderstand` Fault. | "Header is signed," "token is valid," or "caller is authorized." |

A client could send:

```xml
<roles:Manager
    xmlns:roles="urn:example:roles:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:mustUnderstand="1">
    true
</roles:Manager>
```

If this is a **client-supplied custom header**, `mustUnderstand=1` merely imposes a SOAP processing requirement. It **does not make** `Manager=true` trustworthy evidence. Verify claim semantics and provenance per policy; without a trusted verification mechanism, never use it for authorization.

### 11.1. Gateways and the ultimate receiver

If a gateway processes headers aimed at itself, the backend endpoint should not blindly trust every metadata header the gateway appends. Verify:

- What trust relationship exists between gateway and backend?
- Is the next hop secured?
- Is the header emitted post-authentication, or can clients send the same header name?
- Are internal identity assertions signed or logged?
- Are tracing, expiration bounds, and replay protection enforced?

Just because a SOAP message travels through a "secure gateway" does not mean all paths to the backend go through it. Block direct bypass paths.

## 12. Configuring interceptors: avoid policy gaps

Spring-WS provides `WsConfigurer` to register `EndpointInterceptor` beans in annotation-driven configs. Illustrative example attaching a pre-configured WS-Security interceptor:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class InvoiceSoapConfiguration implements WsConfigurer {

    private final Wss4jSecurityInterceptor security;

    public InvoiceSoapConfiguration(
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

**Crucial caveat:** this is not a complete WSS4J configuration. The `Wss4jSecurityInterceptor` bean must be configured with validation actions (e.g., Signature/Timestamp per profile), truststores/crypto, callback handlers, and required signed parts. Creating a bare interceptor with no security settings gives **no guarantee** authentication occurred.

### 12.1. Mapping-scoped interceptors must be audited

Because interceptors can attach to specific endpoint mappings or filter by payload QName/`SOAPAction`, verify:

- Every sensitive endpoint passes through the security interceptor.
- Adding a new operation never opens a "new path" bypassing validation.
- Multiple `EndpointMapping` beans never create an unprotected chain.
- The interceptor actually validates the **right message/headers** and fails when signatures are missing.
- No custom endpoint or bypass exists outside policy.
- Gateways reject raw oversized/invalid requests before hitting the pipeline when needed.

When a policy applies to **all** SOAP operations, attach the security interceptor globally and test every route; never assume an interceptor configured solely for `GetInvoiceRequest` protects `ExportInvoicesRequest`.

### 12.2. Verification order and authenticated context

Never let domain code execute before required security checks finish. In a proper chain, security interceptors validate and reject invalid requests before `EndpointAdapter` invokes the business method.

However, **mapping ran before the chain**. Therefore `VerifiedCallerProvider` in the endpoint must know which authentication source to read the principal from. When multiple authentication mechanisms exist (mTLS, UsernameToken, X.509 signature), standardize **identity mapping**, conflict handling, and precedence policies.

If mTLS yields principal A while a signed token yields principal B, the application must never silently pick whichever principal grants higher privileges; enforce a binding policy or reject conflicting identities.

## 13. Tenant-based routing: when is it acceptable, when is it dangerous?

Not every pre-authentication use of `tenantId` is invalid. Distinguish intent and impact:

### 13.1. Conditionally acceptable

- Selecting **the same** multi-tenant endpoint without elevating privileges; authorization **must** still verify the tenant afterward.
- Routing across branches with **equivalent** security policies, never allowing a "signature-free" branch.
- Selecting a shard that **returns no data** until the authenticated principal and resource permissions are verified.
- Using controlled routing hints for performance without letting them decide trust or grant permissions.

In these cases, the routing key is merely a **hint**; all security decisions happen downstream.

### 13.2. Unacceptable

- Reading `tenantId` from an unsigned Header to pick a sensitive DB connection and returning data without checking permissions.
- Self-asserted `role=admin` selecting an admin endpoint without a security interceptor.
- `SOAPAction=ExportAll` bypassing permission checks because it "already routed to the admin handler."
- Spoofed `wsa:To` directing traffic to internal backends or unallowlisted external services.
- Trusting client-sent `Host`/`X-Forwarded-Host` to switch trust zones or tenants without proxy verification.
- Choosing keystores/truststores or weak security algorithms by client-supplied tenant name without controlled policy.

For strong multi-tenant isolation, consider mapping **authenticated client identity → tenant policy → backend** at an authenticated gateway instead of letting requests self-select arbitrary tenants.

### 13.3. "Confused deputy" risk

A Spring-WS service holds privileges to read data across multiple tenants. A low-privilege client can trick the service into exercising its higher privileges to read another tenant via a `tenantId` parameter.

This is a **confused deputy** attack: the service acts "on behalf of" a requester without verifying the requester's permissions. The fix is not banning routing keys, but **binding the caller's verified permissions to the exact object the service accesses**.

## 14. Routing, authentication, and authorization errors need distinct responses

When handling errors, classify clearly instead of returning a generic "Internal Error" SOAP Fault for everything.

| Case | Usually Detected At | Principled Handling |
| --- | --- | --- |
| Unsupported payload QName | `EndpointMapping`/dispatcher | Reject unknown operation or routing error per contract. |
| `SOAPAction`/WS-A Action conflicts with payload | Binding/policy/interceptor | Reject per consistency rule; never let spoofed action unlock permissions. |
| Missing required token/signature | Security interceptor/transport | Reject before endpoint with appropriate security error. |
| Signature present but invalid | WSS4J/security stack | Integrity/authenticity verification failure; never treat as authenticated. |
| Invalid mTLS client certificate | TLS handshake/gateway | Close connection or return HTTP error before SOAP Fault creation. |
| Valid principal lacks operation permission | Authorization layer | Deny safely without executing business logic. |
| Principal has operation permission, lacks invoice access | Application service | Deny per resource/tenant policy; avoid leaking resource existence. |
| Unrecognized `mustUnderstand` Header aimed at node | SOAP protocol processing | SOAP `MustUnderstand` Fault; distinct from authentication failure. |
| Schema-invalid XML data | Validation interceptor | Contract data error, not authentication error. |
| Invoice does not exist for authorized caller | Domain/application | Business Fault or response per WSDL, leaking no extra info. |

### 14.1. A SOAP Fault does not itself prove safe enforcement

A system could return `soap:Client` for an authorization error while still **writing data before throwing**. That is unsafe. Always verify **no protected side effects occur before the authorization decision**.

SOAP 1.1 uses `faultcode`/`faultstring`; SOAP 1.2 uses `Code`/`Reason`. HTTP gateways may return 401, 403, or 413 depending on detection layer and deployment profile, so never assume every security error produces a SOAP Fault.

### 14.2. Do not leak resources through Fault details

If a caller lacks permission for `INV-000042`, a detailed response like:

```text
Invoice exists, owned by tenant-a, amount 999999.00, but you are denied.
```

is inappropriate. Even when the protocol supports Fault details, limit information to what clients need to handle the error without leaking tenants, permissions, resource state, or internal query details.

## 15. Testing with a route × identity × resource matrix

Separating **route matched** from **caller authorized** catches bugs missed by ordinary endpoint unit tests.

| Case | Route / Payload | Authentication | Authorization | Expectation |
| --- | --- | --- | --- | --- |
| A | Valid `GetInvoiceRequest` | Valid `partner-a` | Has `invoice:read` on `tenant-a` and invoice | Returns contract response. |
| B | Same QName as A | Unauthenticated | Indeterminate | Rejected; protected read/write use cases never called. |
| C | Same QName as A | Forged signature/token | Invalid | Security rejection before business logic. |
| D | Same QName as A | Valid `partner-b` | Requests `tenant-a` out of scope | Denied; invoice not disclosed. |
| E | Same QName as A | Valid `partner-a` | Has tenant access, lacks access to specific invoice | Resource access denied. |
| F | `SOAPAction` changed to `ExportInvoices`, Body stays `GetInvoiceRequest` | Valid low-privilege caller | No export permission | Rejected if action/QName mismatch policy applies; never escalates privileges. |
| G | WS-A Action altered, signature omits header | Body signature may still pass | Different security-sensitive action | Rejected per signed-parts/action-consistency policy. |
| H | QName absent from WSDL | Valid caller | N/A | Routing error; never falls back to sensitive default handler. |
| I | Spoofed `tenantId` in custom Header | Valid caller | Header is not tenant proof | Permissions checked against principal; denied if unauthorized. |
| J | Replayed `MessageID` from old request | Valid caller | Valid permissions | Replay/idempotency policy blocks or handles safely. |
| K | Client-supplied `X-Forwarded-Client-Cert` | No trusted gateway proof | N/A | Never accepted as authenticated principal. |
| L | Unrecognized `mustUnderstand=true` Header targeting node | Any | Never reaches business logic | SOAP `MustUnderstand` Fault per protocol. |

Important: tests checking only HTTP 200 or "schema-valid SOAP response" miss **cross-tenant access bugs**. Assert that repositories/services **receive zero sensitive calls** in denied cases.

## 16. Unit testing authorization without a SOAP runtime

Because `InvoiceQueryUseCase` takes `VerifiedCaller`, you can test access rules independently of XML/SOAP. Java-like Mockito pseudocode example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.Set;
import org.junit.jupiter.api.Test;

class InvoiceAuthorizationTest {

    @Test
    void rejectsCrossTenantBeforeRepositoryLookup() {
        VerifiedCaller partnerB = new VerifiedCaller(
                "partner-b",
                Set.of("tenant-b"),
                Set.of("invoice:read"));

        // Construct use case with mocked repository and policy.
        InvoiceQueryUseCase useCase = testFixtureUseCase();

        assertThrows(
                InvoiceAccessDeniedException.class,
                () -> useCase.getInvoice(
                        partnerB, "tenant-a", "INV-000042"));

        verifyNoInteractions(repositoryMock());
    }
}
```

This is a **test blueprint**, not a standalone compilable class since `testFixtureUseCase()` and `repositoryMock()` are placeholder helpers. In real tests, inject the exact mock repository into the use case and call `verifyNoInteractions(repository)` to prove no cross-tenant read occurred.

Add tests for:

- Principal with matching tenant and permission → service queries that `tenantId`.
- Principal with matching tenant but missing `invoice:read` → repository never called.
- Principal with operation permission but denied on specific invoice → data never returned.
- Null principal / missing trusted identity → denied.
- Repository returns wrong-tenant invoice due to adapter bug → application service refuses to return it if domain models carry tenant IDs and policy enforces double-checking.

## 17. SOAP dispatch tests and integration security

Spring-WS `MockWebServiceClient` tests `MessageDispatcher`, `EndpointMapping`, `EndpointAdapter`, interceptors, and resolvers **registered in the `ApplicationContext`**. You can verify:

1. QName `{urn:example:invoices:v1}GetInvoiceRequest` maps to the right endpoint.
2. `SOAPAction`/WS-A Action consistency if enforced by policy.
3. Schema-invalid requests are rejected when `PayloadValidatingInterceptor` is active.
4. Configured security interceptors reject missing/invalid WS-Security.
5. The use case receives the principal from the context's provider, never a forged principal from the SOAP Body.
6. Authorization errors map to safe SOAP Faults per profile.

However, `MockWebServiceClient` **does not test TLS handshakes**, reverse proxies, HTTP header rewriting, mTLS trust, or gateway network rules. Add integration tests over real transport to verify **authenticated inputs reach the backend across the actual trust boundary**.

### 17.1. Layer-by-layer testing suggestions

| Layer | Test | Does NOT Prove |
| --- | --- | --- |
| Unit: `InvoiceQueryUseCase` | Tenant/resource authorization and use-case logic. | SOAP QName, headers, interceptors. |
| Unit: `InvoiceEndpoint` | Calls `VerifiedCallerProvider` and use case with right args; maps via mapper. | That the principal provider itself is trustworthy. |
| Spring-WS dispatch: `MockWebServiceClient` | Annotation mappings, JAXB, interceptors/resolvers in context. | mTLS/gateway/network paths. |
| HTTP/TLS integration | Certificate trust, `SOAPAction`/`Content-Type`, proxy stripping, public endpoint URL. | Partner compatibility until tested with them. |
| Security conformance | Signatures/tokens/timestamps/signed parts, replay, and Faults. | Business resource authorization without cross-tenant cases. |
| Partner end-to-end | Client → gateway → backend → response/Fault. | Future configs if versions/certs change without re-testing. |

### 17.2. Deliberate spoofing tests

A strong security test suite should attempt:

- Valid SOAP Body with missing WS-Security Header.
- "Properly named" WS-Security Header with an invalid signature.
- Signed Body with modified `wsa:Action`/`wsa:To` if policy requires protecting those headers.
- Altered `tenantId` inside an unsigned element; confirm validator and use case are not fooled.
- XML with duplicate element names to test binding between XML Signature and the payload actually processed by the endpoint.
- Spoofed `X-Forwarded-User` or `X-Forwarded-Client-Cert` sent from outside the trusted gateway network.
- Replaying the same `MessageID`/timestamp repeatedly to test anti-replay.
- Calling backend URLs directly instead of through the gateway, if reachable; production networks must block bypasses.
- Sending a low-privilege operation's payload QName with a privileged operation's `SOAPAction`.
- Sending a valid request for another tenant using an authenticated principal.

Run tests only in authorized test environments; never send destructive loads to production. Ensure every negative test asserts **zero side effects and zero data disclosure**.

## 18. Anti-patterns to avoid

### 18.1. "With `@PayloadRoot`, the operation is secure"

False. `@PayloadRoot` only chooses a handler by QName. It performs zero credential or permission checks.

### 18.2. "`SOAPAction=AdminExport` means admin"

False. That is a client-supplied action description string. Independent authentication and policy authorization are mandatory.

### 18.3. "I have mTLS, so no tenant authorization is needed"

False. mTLS authenticates a peer, yet the service must still verify that peer has permissions on the specific tenant and resource.

### 18.4. "Header has `mustUnderstand=1`, so it must be signed"

False. `mustUnderstand` is a SOAP Header processing rule, not signature or certificate verification.

### 18.5. "Because the Body is signed, all Headers are safe"

False. Signatures protect only the parts signed per policy and verified by the validator. Critical headers may need separate signing; avoid reading unsigned duplicates by mistake.

### 18.6. "A security interceptor is enabled on one endpoint, so all endpoints are protected"

False. Interceptors can bind per mapping/chain; audit coverage across all operations, especially new endpoints and custom mappings.

### 18.7. "The gateway authenticates, so the backend trusts all `X-Forwarded` headers"

False. Block bypasses, secure the gateway-to-backend hop, strip caller-sent values, and verify the source of identity assertions.

### 18.8. "Checking `tenantId` alone is enough"

Not necessarily. Also check **operation permissions**, **resource ownership/visibility**, and role/state policies. One tenant can contain multiple actors with differing rights.

### 18.9. "A valid signature means the caller intends this action right now"

Not sufficient. Bind the signature to identity, the exact processed message/payload, the right action/endpoint, and anti-replay protection. A previously valid message can be **replayed** without proper safeguards.

## 19. Practice exercises and answers

### Exercise 1 — Identify responsibilities

A request carries payload `GetInvoiceRequest`, `SOAPAction` `GetInvoice`, a valid mTLS certificate for `partner-c`, and asks to view an invoice in `tenant-d`. Which components answer routing, authentication, and authorization?

**Answer:** `EndpointMapping` uses QName/`SOAPAction` to pick the handler; the mTLS layer (or security framework) authenticates peer `partner-c`; application authorization verifies `partner-c` holds `invoice:read` on `tenant-d` and the specific invoice. Neither routing nor mTLS grants access to `tenant-d`.

### Exercise 2 — Spoofing `SOAPAction`

A caller without export privileges sets `SOAPAction="AdminExport"`. Why must this never be treated as admin permission?

**Answer:** `SOAPAction` is sender-supplied routing metadata, not a verified certificate, token, or policy assertion. The export endpoint must still require an authenticated principal and explicit export permissions.

### Exercise 3 — Routing before security interceptors

A custom `EndpointMapping` reads `tenantId` from the Body to pick between two backends: one with a security interceptor and one without. What is the risk?

**Answer:** Mapping normally runs before `EndpointInterceptor`; a client can forge an unverified `tenantId` to enter the weaker branch. Ensure every branch enforces mandatory security policies and post-authentication authorization; never use routing hints to choose trust levels.

### Exercise 4 — Signed Body with modified header

A SOAP request has a valid signature covering only the Body. A partner alters `wsa:Action` to invoke a privileged operation. What must be checked?

**Answer:** Check WS-SecurityPolicy signed parts, require signing Action/To headers if they influence processing, verify Action matches Body QName/WSDL, and authorize the operation against the authenticated caller. Never assume signing the Body protects all headers.

### Exercise 5 — Verified certificate

A client presents a valid mTLS certificate mapped to `partner-a`. The request contains `tenantId=tenant-b`. Should the invoice be read?

**Answer:** Only if policy confirms `partner-a` is authorized for `tenant-b` and that specific invoice. If unauthorized, deny even though mTLS is valid.

### Exercise 6 — SOAP role/`mustUnderstand`

A client sends custom header `<x:AdminRole soap:mustUnderstand="1">true</x:AdminRole>`. Can it grant permissions?

**Answer:** No. `mustUnderstand` requires a node to process the header under SOAP semantics; it does not prove the `AdminRole` claim is true. Obtain verified principals/claims from the security stack and enforce authorization.

### Exercise 7 — Gateway-forwarded identity

A backend trusts `X-User-Id` if the gateway already authenticated the client. What minimum conditions are required?

**Answer:** The backend must accept traffic only from the trusted gateway or verify an internal identity assertion; the gateway must strip/overwrite caller-supplied headers; the gateway-to-backend hop must be secured; and identity mapping plus bypass prevention must exist. Otherwise, never use the header as a principal.

### Exercise 8 — Unit test catching BOLA

State the test expectation when `partner-b` is authorized only for `tenant-b` yet requests `tenant-a`.

**Answer:** The application service throws access denied, returns no `InvoiceSummary`, and the repository is never queried for `tenant-a` data. The test should assert both the exception/response and **zero data disclosure or side effects**.

### Exercise 9 — `MessageID` is not complete anti-replay

Why should an unauthenticated `wsa:MessageID` never serve as proof a request is fresh?

**Answer:** Clients can set or change `MessageID` arbitrarily. Anti-replay must bind messages to an authenticated principal/credential, timestamp/nonce or proper identifier, enforce validity windows, and maintain replay-state caches per policy.

### Exercise 10 — Distinguish contract validation from security

XSD confirms a request has `tenantId` and `invoiceId` as `xs:string`. Why is that test insufficient to claim security?

**Answer:** XSD only validates structure and schema types—not signatures, identity, or permissions. You still need WS-Security/TLS, resource/tenant authorization, and corresponding integration tests.

## 20. Checklist before exposing a SOAP routing path

- [ ] Every operation has a payload QName and `SOAPAction`/WS-A Action consistent with XSD/WSDL.
- [ ] Routing rules are explicitly documented, never relying on accidental mapping order.
- [ ] No sensitive route or default endpoint is selected by self-asserted headers bypassing security.
- [ ] Every sensitive endpoint is covered by appropriate interceptors/policies, including handling of unmapped paths.
- [ ] TLS/mTLS is configured properly across hops; direct backend bypass around the gateway is blocked.
- [ ] WS-Security verifies tokens/signatures/timestamps/certificates and signed parts per contract.
- [ ] Any header used for security decisions has verified provenance and integrity, hardened against signature wrapping.
- [ ] Principals are built from a trusted security context, **never from client-sent `tenantId/userId/role`**.
- [ ] Application services enforce operation permissions, tenant scope, and per-resource authorization before returning data or mutating state.
- [ ] Repositories use tenant-scoped queries where appropriate rather than relying solely on guessable IDs.
- [ ] Anti-replay and idempotency bind to the principal and operation policy.
- [ ] Tests cover both valid traffic and forged `SOAPAction`, WS-A Action, tenant, and forwarded headers.
- [ ] SOAP Faults and transport errors never leak resources, internal identities, tokens, or security secrets.
- [ ] Logs safely record route type, verified principal, outcome, and correlation without logging secrets.
- [ ] Security coverage and interoperability tests are re-run whenever adding endpoints or changing WSDL/XSD.

## 21. Official references

Links for checking APIs against your Spring-WS version:

1. [Spring Web Services 4.1.4 — Reference](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — `MessageDispatcher`, endpoint mappings, annotation-driven endpoints, interceptors, and WS-Security.
2. [Spring-WS — EndpointMapping API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointMapping.html) — `getEndpoint(MessageContext)` and `EndpointInvocationChain`.
3. [Spring-WS — EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html) — pre/post-endpoint ordering and request interception.
4. [Spring-WS — PayloadRoot API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/annotation/PayloadRoot.html) — payload root QName mapping.
5. [Spring-WS — Wss4jSecurityInterceptor](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html) — WS-Security validation per action/policy.
6. [W3C SOAP 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/) — header roles, `mustUnderstand`, and processing model.
7. [W3C WS-Addressing Core](https://www.w3.org/TR/ws-addr-core/) — `Action`, `To`, `MessageID`, and message addressing.
8. [OASIS WS-Security 1.1](https://docs.oasis-open.org/wss/v1.1/wss-v1.1-spec-os-SOAPMessageSecurity.pdf) — token, signature, and message security models.
9. [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — unauthorized resource access risks.
10. [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — principals, authentication, authorization, and security context in Java applications.

**Implementation note:** sample APIs and conceptual ordering in this lesson follow Spring-WS 4.1.x design. When using Spring-WS 5.x or another Spring Boot major release, verify exact APIs/configurations for that branch. Highlighted code fragments are architectural skeletons to wire with real security providers, repositories, JAXB, and exception resolvers—not a complete project.

## Summary

A **routing key** answers "which endpoint handles this message?"; **authentication evidence** answers "who is the verified sender?"; and **authorization** answers "what may that sender do with a specific tenant and resource?" **Payload QName, `SOAPAction`, WS-Addressing Action, URL, `tenantId`, `correlationId`, `actor/role`, and `mustUnderstand` never automatically establish permissions or trusted identity.**

In **contract-first** Spring Web Services, use `EndpointMapping` to pick the **functional handler**, protect messages with transport/security stacks per policy, supply an **authenticated principal** across trust boundaries, and let the **application service enforce operation + tenant + resource authorization** before any business side effects occur. Testing must prove **accurate routing**, **proper authentication**, **enforced authorization**, and **zero bypass paths** when SOAP Headers, `SOAPAction`, or tenant data are spoofed.
