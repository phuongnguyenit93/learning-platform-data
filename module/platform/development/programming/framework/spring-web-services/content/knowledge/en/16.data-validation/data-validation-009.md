# Ordering Data Validation, Security Verification, and Business Execution

In a SOAP service, a request can be **XSD-valid yet untrusted**, **validly signed yet business-invalid**, or **validly structured yet submitted by an unauthorized caller**. An endpoint must therefore never receive a JAXB object and immediately write to the database. You must design a clear ordering across **connection controls, safe XML parsing, security verification, contract validation, authentication/authorization, and business execution**.

This lesson belongs to the **Data Validation** chapter of the **SPRING_WEB_SERVICES** module. The module covers building **contract-first** SOAP services with XSD/WSDL, JAXB, endpoints, and SOAP clients; SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing keep enterprise integrations reliable. The focus here is not enabling as many validators as possible, but **placing each check at the right trust boundary, at the right time, with appropriate error responses**.

## 1. Foundational Rule: Never Cause Side Effects from Unverified Data

Consider a `PlaceOrder` operation:

- The SOAP client provides `customerId`, `sku`, and `quantity`.
- The XSD defines `quantity` as an integer within an allowed range.
- WS-Security may require a signature over the SOAP Body and a valid timestamp.
- Caller identity must be verified using an appropriate token or certificate.
- The caller may only place orders for customers they are authorized to act for.
- The product must be active, in stock, and within limits.
- Only when all conditions hold may business logic persist the order or emit events.

An XSD-valid XML snippet like `quantity=10` **does not prove** the caller is permitted to buy or that 10 units are in stock. A cryptographically valid SOAP Body signature **does not prove** the Body conforms to the XSD or that the signer is authorized to place the order. Each check has a distinct responsibility.

| Question to Answer | Responsible Layer | Rejection Examples |
| --- | --- | --- |
| Is the connection/request accepted and within limits? | Gateway, HTTP transport, TLS/mTLS, quotas | Missing required TLS, oversized body |
| Can the XML be parsed safely? | SOAP message factory, XML parser | Malformed XML, forbidden DTD/external entity |
| Is the message trusted per security policy? | WS-Security stack/interceptor, trust policy | Invalid signature, expired timestamp |
| Does the Body match contract structure? | XSD validation, SOAP binding | Missing field, wrong namespace, out-of-range enum |
| Do Java objects map cleanly? | JAXB/OXM, endpoint adapter | Missing matching root binding |
| Is the caller authorized on this resource? | Identity/authorization + domain service | Placing an order for another customer |
| Is the action valid per business rules and live state? | Application/domain service, transaction | Out of stock, locked order |
| Is the response contract-compliant and secure? | Response marshalling, XSD, SOAP Fault, security | Response XML missing field, invalid response signature |

**Safety principle:** one check never replaces another; data passes to side-effecting layers only after **prerequisite conditions** are satisfied. Never route an unverified SOAP message into business logic just to "validate data faster".

## 2. Logical Order vs. Actual Interceptor Invocation Order Are Not Identical

A **recommended responsibility flow** is:

~~~mermaid
flowchart TD
    A["SOAP request from client"] --> T["1. Transport controls<br/>TLS/mTLS, allowlist, quotas"]
    T --> P["2. Safe XML parsing<br/>with resource limits"]
    P --> S["3. WS-Security processing<br/>decrypt / verify signature, token, timestamp"]
    S --> V["4. XSD validation<br/>on accepted content"]
    V --> J["5. JAXB/OXM<br/>map XML to Java"]
    J --> Z["6. Authorization & business rules"]
    Z --> X["7. Transaction / side effects<br/>idempotency, persistence"]
    X --> R["8. Marshal response + validate"]
    R --> O["9. Apply outbound security<br/>sign/encrypt per policy"]
    O --> H["10. Transport sends SOAP response"]
    P -.-> E["SOAP Fault / transport error<br/>no secret leakage"]
    S -.-> E
    V -.-> E
    Z -.-> E
~~~

This diagram shows **security dependency order**, not an immutable callback sequence across every Spring-WS version. Key distinctions:

1. **Minimal XML parsing occurs before WS-Security checks:** the engine must read the Envelope/Header to locate signatures or encrypted payloads. Parser hardening and size limits must therefore apply **even before signature verification**.
2. **Decryption and signature verification order depend on policy:** some systems sign then encrypt; others encrypt then sign. Decrypt/verify steps must follow the agreed order and protection scope rather than one universal sequence for all SOAP messages.
3. **XSD validation must inspect the exact XML version consumed by business logic.** If the Body is encrypted, business content cannot be validated until proper decryption occurs. If signed, avoid modifying signed XML prior to verification.
4. **Authentication and authorization are two distinct decisions:** proving a caller has a valid identity does not mean they may act on `customerId` inside the Body. Business-data authorization often requires inspecting the parsed/validated request.
5. **Endpoint mapping may run before `EndpointInterceptor`s:** Spring-WS must resolve the endpoint and interceptor chain before invoking them. Consequently, an endpoint-scoped interceptor does not protect requests that fail to match any handler.
6. **Responses have their own ordering:** business data must be marshalled and contract-checked before outbound signing/encryption. If response validation or another interceptor mutates a message after signing, the signature breaks.

### An Order That Looks Plausible Yet Is Unsafe

~~~text
Receive SOAP → Unmarshal → Save order → Verify signature → Return response
~~~

This sequence is flawed because it causes **side effects** before establishing message trust. Even if it eventually returns a SOAP Fault saying "invalid signature", the order may already be persisted or events already emitted.

Another dangerous sequence:

~~~text
Receive SOAP → XSD validation → Log full Body → Verify signature
~~~

This can expose contract error details or sensitive data from an unverified request. For encrypted requests, early XSD validation cannot even see the payload. Perform only **minimal protocol/resource-limit checks** prior to security when required to parse the message.

## 3. Example XSD Contract for `PlaceOrder`

Sample `orders.xsd` in a contract-first service:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="SkuType">
        <xs:restriction base="xs:string">
            <xs:pattern value="[A-Z0-9-]{3,30}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="QuantityType">
        <xs:restriction base="xs:int">
            <xs:minInclusive value="1"/>
            <xs:maxInclusive value="1000"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="ACCEPTED"/>
            <xs:enumeration value="REJECTED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="PlaceOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="customerId" type="xs:string"/>
                <xs:element name="clientRequestId" type="xs:string"/>
                <xs:element name="sku" type="ord:SkuType"/>
                <xs:element name="quantity" type="ord:QuantityType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="PlaceOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="ord:OrderStatusType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

The WSDL binds **global elements** `ord:PlaceOrderRequest` and `ord:PlaceOrderResponse` as input/output messages, while defining the SOAP binding, endpoint address, and header/security policies where needed. Endpoints route by the **root QName** in the SOAP Body, e.g., `{urn:example:orders:v1}PlaceOrderRequest`.

Structurally valid SOAP Body:

~~~xml
<ord:PlaceOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:customerId>CUST-001</ord:customerId>
    <ord:clientRequestId>REQ-2026-001</ord:clientRequestId>
    <ord:sku>SKU-42</ord:sku>
    <ord:quantity>3</ord:quantity>
</ord:PlaceOrderRequest>
~~~

This XML passes structural checks, yet is **not sufficient to execute business logic**. You still need to know whether the SOAP message passed security policy, which identity was authenticated, whether the caller is authorized for `CUST-001`, whether `SKU-42` is in stock, and whether `REQ-2026-001` is a duplicate submission.

### Four Requests with Distinct Check Outcomes

| Scenario | Primary Conclusion | Detecting Layer |
| --- | --- | --- |
| `quantity=0` | Fails XSD due to `minInclusive=1` | XML Schema validation |
| `quantity=3` with invalid Body signature | Untrusted despite valid schema | WS-Security |
| `quantity=3`, valid signature, caller unauthorized for `CUST-001` | Not permitted to execute business logic | Authorization |
| `quantity=3`, authorized caller, only 2 units in stock | Contract/security valid, rejected due to business state | Domain/transaction |

A robust API classifies all four cases, returns contract-aligned errors, and **persists no order** whenever any prerequisite fails.

## 4. Protecting Before a SOAP Message Becomes Processable Objects

### 4.1. Transport: TLS/mTLS, Gateways, and Resource Limits

Before Spring-WS receives the Body:

- **TLS** secures the connection between client and endpoint/proxy; verify hostnames and certificates according to each party's role.
- **mTLS**, when required, authenticates client certificates at the transport layer. If TLS terminates at a proxy, the backend should trust forwarded identities only from a controlled proxy over a protected channel.
- **Gateways** must enforce request size caps, rate limits, connection limits, timeouts, and allowed media types.
- **Ingress/servlet mappings** must route SOAP POSTs to `MessageDispatcherServlet`, not only serve GET WSDL requests.
- **Client-supplied headers** such as `X-Forwarded-*` or `X-Client-Cert` are never self-proving security evidence; trust only headers set by a controlled proxy over an authenticated hop.

Failures at TLS/gateways may **not produce a SOAP Fault** because the request never became a SOAP message inside Spring-WS. Never expect an endpoint interceptor to handle a failed TLS handshake.

### 4.2. XML Parsing: Protect on the Very First Read

A SOAP message can declare DTDs, external entities, or massive XML trees to exhaust resources. Harden parsers and message factories:

- Block or restrict DTDs, external entities, and XXE; forbid arbitrary local file, URL, or external DTD reads.
- Cap total bytes, XML depth, node counts, and parse cost.
- Avoid buffering unbounded payloads into DOM; even when streaming, enforce quotas and timeouts.
- When resolving XSD includes/imports, prefer **packaged, trusted** schemas/catalogs rather than letting requests direct `schemaLocation` fetches to the Internet.
- Never log raw XML indiscriminately, especially `wsse:Security`, passwords/tokens, PII, or unverified data.

**Reason:** both signature checks and schema validation require parsing XML. Adding `Wss4jSecurityInterceptor` while leaving the underlying parser vulnerable to external entities leaves an exploitable gap earlier in the pipeline.

## 5. WS-Security Verification: "Signed" Differs from "Message Is Trusted"

WS-Security can use UsernameTokens, timestamps, XML Signatures, X.509 certificates, and SOAP Body/Header encryption. An example enterprise contract requirement:

> The client sends a signed SOAP Body; the send timestamp falls within the allowed window; the signature verifies against a trusted partner certificate; if encrypted, the recipient decrypts before processing business data.

Required checks:

| Check | Question | Risk If Missing |
| --- | --- | --- |
| Cryptographic signature | Does the signature verify over the specified octets/canonicalization? | Undetected Body tampering |
| **Signature scope** | Are **the exact Body and required Headers actually consumed** protected? | XML Signature Wrapping / wrong signed node |
| Trust/identity | Does the certificate/token belong to an accepted partner? | Any valid key could sign |
| Timestamp | Are `Created`/`Expires` within clock-skew policy? | Replay of old messages |
| Replay detection | Was the Message ID/nonce already seen within the active window? | Replaying a valid order-creation command |
| Algorithm policy | Do signing, digest, encryption algorithms, and key sizes meet policy? | Weak algorithms or downgrade attacks |
| Targeting | Are SOAP Header `mustUnderstand`/role/actor attributes honored? | Bypassing mandatory security headers |

**It is insufficient** for endpoint code to see `wsse:Security` and assume `authenticated=true`. Let the WS-Security engine enforce policy first; only then may application components consume a **trusted principal/identity**.

### A Valid Signature Is Still Not Access Permission

Partner A can produce a cryptographically valid signature yet have no right to place orders for Partner B's customers. Signature verification establishes **integrity and key/subject origin per policy**; authorization must still check that identity against `customerId` and the target resource.

### Decryption, Verification, and Validation: Order Depends on Protection Type

Never overgeneralize into "always decrypt before verify" or "always verify before decrypt". If a message was **signed then encrypted**, the engine must decrypt the necessary parts before verifying the inner signature. If **encrypted then signed**, the signature may be verified over ciphertext before decryption. Follow your partners' **WS-SecurityPolicy and WSS4J configuration**, ensuring the application receives only **the decrypted, fully verified, properly scoped Body**.

Never let an interceptor mutate the SOAP Body arbitrarily before/after signature verification; canonicalization and signature references can cause verification to fail—or worse, verify the wrong node.

## 6. Place XSD Checks Before Business Logic, Yet After Necessary Trust Boundaries

XSD answers **structural and datatype** questions, such as:

- Does the root QName match the expected namespace and element name?
- Are required elements present within `minOccurs`/`maxOccurs`?
- Is `xs:sequence` order respected?
- Is `quantity` an integer from 1 to 1000?
- Does `sku` match `xs:pattern`?
- Are `xsi:nil`, default/fixed values, and imports/includes schema-compliant?

XSD **cannot know** which customers a caller may access or how much stock remains. Nor does it cover all anti-abuse bounds (e.g., `clientRequestId` in the sample XSD uses plain `xs:string` with no length cap); services must still enforce policy bounds.

### Schema Validation and JAXB Unmarshalling Are Two Distinct Responsibilities

JAXB converts XML to Java objects, yet **does not enforce every XSD facet by default**. A generated Java setter can accept `quantity=0` even when the schema forbids it. Without validation enabled, the unmarshaller can also turn non-compliant XML into partially populated objects.

| Tool | What Does It Do? | What Not to Expect |
| --- | --- | --- |
| Spring-WS `PayloadValidatingInterceptor` | Validates request/response payloads against XSD in the configured pipeline | Authenticating callers or enforcing business permissions |
| Schema-enabled `Jaxb2Marshaller` | Marshals/unmarshals and can apply XSD validation | Guaranteeing WS-Security was verified |
| `@RequestPayload` / JAXB adapter | Maps payload XML to Java parameters | Turning every XSD facet into setter validation |
| Service validator | Enforces business rules and authorization | Replacing hardened XML parsers or signature verification |

**Depending on operational policy**, validate XML after the security engine supplies adequately trusted content and before executing business logic. Minimal structural checks needed early for message parsing or abuse prevention do not replace authentication.

### XSD Validation May Not Cover Every SOAP Header

`PayloadValidatingInterceptor` is primarily used to validate the **payload** (SOAP Body) against a schema. Never assume enabling it automatically validates all custom SOAP Headers. Custom headers such as `CorrelationId`, `TenantContext`, or business headers require dedicated design and validation; `wsse:Security` must be handled by the WS-Security stack.

## 7. Business Execution: Only After Authentication, Authorization, and Validation

At this stage, the endpoint holds a mapped Java request (or validated XML Source) together with a verified security identity.

A critical rule: **never derive caller identity from a client-supplied field in the SOAP Body**. `customerId` is the business entity the caller wants to act upon; caller identity and permissions must come from the trusted authentication channel.

Example application using a custom `VerifiedCallerProvider` adapter that returns a `VerifiedCaller` only after transport/WS-Security verification succeeds:

~~~java
@Endpoint
public class PlaceOrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderApplicationService orders;
    private final VerifiedCallerProvider verifiedCallerProvider;

    public PlaceOrderEndpoint(
            OrderApplicationService orders,
            VerifiedCallerProvider verifiedCallerProvider) {
        this.orders = orders;
        this.verifiedCallerProvider = verifiedCallerProvider;
    }

    @PayloadRoot(namespace = NS, localPart = "PlaceOrderRequest")
    @ResponsePayload
    public PlaceOrderResponse place(
            @RequestPayload PlaceOrderRequest request) {
        // VerifiedCallerProvider is a CUSTOM abstraction,
        // not a default Spring-WS API.
        VerifiedCaller caller = verifiedCallerProvider.requireVerified();

        // Service checks caller permission for customerId,
        // business constraints, idempotency, and transactions.
        PlaceOrderResult result = orders.place(
                caller, request.getCustomerId(),
                request.getClientRequestId(),
                request.getSku(), request.getQuantity());

        PlaceOrderResponse response = new PlaceOrderResponse();
        response.setOrderId(result.orderId());
        response.setStatus(OrderStatusType.ACCEPTED);
        return response;
    }
}
~~~

This is an **illustrative endpoint snippet**, omitting imports, generated JAXB classes, application types, and security wiring; it cannot run standalone. `VerifiedCallerProvider` is simply an application boundary extracting the verified principal from the security context/identity mechanism. If no trusted principal exists, `requireVerified()` must **reject** rather than returning an anonymous caller.

### Authorization Must Verify Both Input Data and Live State

The business service should proceed in controlled order:

1. Obtain verified identity and tenant; never trust `customerId` as identity.
2. Check permission to invoke `PlaceOrder` and to act on customer `CUST-001`.
3. Validate `sku` and `quantity` against supplemental business rules (beyond XSD).
4. Check order limits, inventory, and time-varying state.
5. Guard against race conditions using appropriate **transactions/concurrency controls**.
6. Enforce idempotency when client retries are permitted, then persist the order and emit events consistently.

### Transactions Cannot Fix Missing Validation

Database transactions can roll back SQL writes, yet **cannot automatically undo** sent emails, outbound HTTP calls, or published events without a transactional outbox or saga design. Avoid calling external systems before authorization and validation succeed; for external side effects, consider an outbox and safe retry mechanics.

## 8. Idempotency and Replay: Two Different Problems

Enterprise SOAP clients retry on timeouts. A valid, signed request carrying the same `clientRequestId` **might be a legitimate retry**, or it might be an unwanted replay attack.

| Concept | What Does It Prevent? | Additional Factors |
| --- | --- | --- |
| **WS-Security replay protection** | Reusing tokens/messages/timestamps beyond policy bounds | Nonce, timestamp, message ID, security cache, clock skew |
| **Business idempotency** | Executing the same business intent twice across retries | Caller/tenant-scoped key, request fingerprint, unique constraints, transactions |
| **Authorization** | Acting on resources outside caller permissions | Verified principal, ownership, scope, policy |

For instance, with `clientRequestId=REQ-2026-001`:

- Two requests from **the same caller, with identical content and idempotency key** can return the same outcome after processing once, if specified by contract.
- Two requests with **different content under the same key** must be rejected or handled per explicit policy—never silently return a stale outcome.
- Two different partners using the same key string must not collide if keys are scoped by identity/tenant.
- An expired WS-Security token or invalid signature **must never bypass security checks simply because the business idempotency cache already holds a prior result**.

**Security checks must run on every incoming request.** Business idempotency applies only after identity and message integrity pass policy. If replay protection forbids reusing **the exact same signed SOAP Envelope**, retrying clients must generate fresh valid WS-Security metadata (e.g., new timestamp/nonce/message ID per policy) and re-sign the message while **keeping the same business idempotency key** so the server does not create a duplicate order. Never disable replay protection to "fix" retry failures.

## 9. Spring-WS: Where Do Interceptors Sit in the Pipeline?

In Spring-WS, `MessageDispatcherServlet` receives messages and delegates to `MessageDispatcher`. Endpoint mappings select the endpoint; the interceptor chain can perform security and schema validation; adapters bind JAXB to `@RequestPayload` parameters and marshal `@ResponsePayload` returns.

~~~mermaid
flowchart LR
    A["MessageDispatcherServlet"] --> B["MessageDispatcher"]
    B --> C["EndpointMapping<br/>selects handler"]
    C --> D["EndpointInterceptor chain<br/>security / XSD"]
    D --> E["EndpointAdapter<br/>JAXB"]
    E --> F["@Endpoint + service"]
    F --> G["response / Fault"]
    G --> H["response interceptors<br/>validation / security"]
~~~

### Watch Actual Callback Execution Order

On `EndpointInterceptor`, `handleRequest` runs inbound, whereas `handleResponse`, `handleFault`, and `afterCompletion` handle subsequent branches. The active interceptor list and exact callback invocation order **should not be guessed solely from bean declaration order**; verify against your Spring-WS version, especially when a security interceptor verifies/decrypts inbound and signs/encrypts outbound.

**Crucial point:** an interceptor running after **EndpointMapping** does not protect requests that **fail to match any endpoint**. When architecture requires rejecting requests lacking TLS/mTLS or exceeding size caps, enforce those at the gateway, container, or message parser before mapping.

### Example Inbound Request Check Ordering Configuration

This example assumes a Spring-WS version with `WsConfigurer` and a preconfigured `Wss4jSecurityInterceptor` bean with proper **WS-Security policy, truststore, algorithms, and callback handlers**:

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@EnableWs
@Configuration
public class SoapPipelineConfig implements WsConfigurer {
    private final Wss4jSecurityInterceptor security;
    private final PayloadValidatingInterceptor validation;

    public SoapPipelineConfig(
            Wss4jSecurityInterceptor security,
            PayloadValidatingInterceptor validation) {
        this.security = security;
        this.validation = validation;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        // Intent: incoming security verification/decryption
        // before request payload validation.
        interceptors.add(security);
        interceptors.add(validation);
    }
}
~~~

**Do not copy this snippet and assume you now have security.** A `Wss4jSecurityInterceptor` bean lacking signature verification, truststore, timestamp, replay, and policy setup will not protect the service. The snippet illustrates **intended ordering** only—verify it via integration tests on your exact Spring-WS/WSS4J versions and SOAP policy.

If the application uses a different framework/configuration style, interceptor registration may differ. Moreover, **outbound ordering** and whether the response validator inspects messages before or after securement must be tested with live SOAP responses; never infer outbound correctness just because inbound order was right.

### Example XSD Validator Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrdersSchemaValidationConfig {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean
    public PayloadValidatingInterceptor ordersPayloadValidator(
            XsdSchema ordersSchema) {
        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();
        validator.setXsdSchema(ordersSchema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        return validator;
    }
}
~~~

This is an **illustrative configuration**, assuming the sample XSD is packaged on the classpath with no unresolved external imports. In production, design fault/error handling on validation failure, evaluate response-validation cost, and ensure the schema graph has all trusted resources available.

### WSS4J Security Requires Dedicated Design

A policy requiring signature + timestamp must specify at least:

- Which validation actions are enabled and how missing actions are handled.
- Trusted crypto/trust material, certificate chains, and issuer/subject/identity mapping.
- Which SOAP parts/Headers **must be signed** and which algorithms are accepted.
- Timestamp/replay cache and allowed clock skew.
- How responses are signed/encrypted if required by clients.
- How security Faults are returned without exposing confidential details.

Simply adding `Wss4jSecurityInterceptor` to the list **does not establish** these guarantees. Proper protection must also handle cases where a client sends a valid signature that does not cover **the exact Body consumed by the endpoint**.

## 10. Placing Authentication and Authorization Properly

### Authentication

Authentication answers **"who is the caller, and is their identity proof valid?"**. Examples:

- TLS/mTLS verifies identity at the transport layer (if used by the architecture).
- WS-Security verifies tokens, certificates, and signatures per SOAP policy.
- An application identity adapter converts the verified outcome into a trusted principal.

An application must never simply read `<hdr:CustomerId>CUST-001</hdr:CustomerId>` and treat it as an authenticated identity.

### Authorization

Authorization answers **"is this caller allowed to perform this operation on this resource?"**. It requires both a trusted principal and properly parsed business data. Example:

~~~text
principal = partner-A (verified)
operation = PlaceOrder
request.customerId = CUST-001
decision = does partner-A hold scope 'orders:create'
           and authorization for CUST-001?
~~~

Never decide based solely on a self-declared `request.customerId`. In multi-tenant services, scope all data reads and writes by the verified tenant to prevent IDOR bugs where a syntactically valid ID targeting another tenant's resource slips through.

### Authorization Can Be Checked at Multiple Stages

A **coarse-grained** check can happen early after authentication to reject callers unauthorized for the operation. Once JAXB and XSD validation confirm usable data, a **resource-level** check verifies permissions on `customerId` and specific orders. For rapidly changing state, business execution must re-verify race-sensitive conditions inside the same transaction/atomic boundary.

Authorization does not always have to wait for every static business constraint. What is mandatory is **never using unverified data as an identity source**, never causing side effects before permissions are verified, and never leaking sensitive details to rejected callers.

## 11. What Risks Arise from the Wrong Ordering?

| Misconfiguration | Possible Outcome | Fix |
| --- | --- | --- |
| Writing to DB before verifying signature | Forged requests cause side effects | Verify per policy before any side effect |
| Unmarshalling XML with unbounded parser before security | XXE or resource exhaustion before auth | Harden parser/message factory and quotas up front |
| Validating encrypted Body against business XSD | Validator cannot see decrypted payload, fails falsely | Run validation after required security decryption |
| Normalizing/transforming signed Body before verification | Signature breaks or wrong node gets checked | Never alter signed XML against policy |
| Checking only "Signature exists" | Signed data ≠ consumed Body, or untrusted signer | Verify signature, coverage, trust, and identity |
| Validating schema while skipping authorization | XSD-valid data mutates another tenant's records | Enforce permissions on principal and resource |
| Trusting `clientRequestId` as replay protection | Attacker replays or spoofs keys | Security replay protection + business idempotency |
| Treating valid JAXB objects as XSD-valid | Schema-invalid XML still gets unmarshalled | Enable schema validation and negative tests |
| Enabling response security then mutating Body in interceptor | Client signature verification fails | Validate/finalize response before outbound signing |
| Letting security exceptions emit overly detailed messages | Leaks truststore, certificate, or internal state | Controlled SOAP Faults, sanitized internal logs |
| Enabling security only in endpoint interceptor | Unmatched endpoints or parse errors lack protection at other layers | Gateway/parser safeguards; review dispatcher behavior |

A sound strategy is not "check everything as early as possible", but **check in proper dependency order and separate decision points**.

## 12. Handling SOAP Faults by Error Category and Failure Timing

A SOAP Fault is an error inside a SOAP message; not every HTTP failure has a SOAP Envelope. When failures happen **before** message parsing or TLS establishment, gateways may return plain HTTP errors.

| Error Category | Common Classification | Response Guidance |
| --- | --- | --- |
| Malformed XML or wrong SOAP Envelope | Protocol/request error | Request-side SOAP Fault if SOAP context exists; otherwise transport error |
| XSD-invalid | Data contract error | `Client`/`Sender` Fault per SOAP version and policy |
| Invalid signature/token/timestamp | Security error | Generic security Fault; never leak key/trust details |
| Unauthorized for `customerId` | Authorization error | Standardized Fault; avoid revealing resource existence |
| Out of stock or limit exceeded | Business error | Published business Fault detail per WSDL/XSD |
| Database failure or system unavailable | Server/infrastructure error | `Server`/`Receiver` Fault; retry policy where safe |

SOAP 1.1 uses `Client`/`Server` fault codes; SOAP 1.2 uses `Sender`/`Receiver` with a different Fault structure. Never return a SOAP 1.1 Fault XML to a SOAP 1.2 client.

Illustrative SOAP 1.1 Fault:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Invalid request</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

This snippet illustrates structure only; **it does not claim** Spring-WS returns this exact Fault automatically for all schema or security errors. Configure validation interceptors, security fault mappings, exception resolvers, and service policies accordingly.

### Why Should Security Errors Limit Detail?

For bad signatures, missing tokens, invalid trust chains, or nonexistent accounts, overly specific responses turn the endpoint into an **oracle** revealing system configuration. Internal logs can record the error type, redacted certificate thumbprint, correlation ID, and diagnostics—never private keys, passwords, raw tokens, stack traces, or authorization decision internals.

Conversely, once a caller is authenticated and authorized to see the data, a standard business Fault can return error codes and actionable details per contract.

## 13. Outbound: Validate, Marshal, Sign, and Send Response

The response path requires intentional ordering just like the request path.

~~~mermaid
flowchart LR
    A["Domain result"] --> B["JAXB response object"]
    B --> C["Marshal SOAP Body"]
    C --> D["Validate response XSD<br/>if required by policy"]
    D --> E["Add contract SOAP Headers"]
    E --> F["Outbound WS-Security<br/>sign/encrypt"]
    F --> G["HTTP/TLS transport"]
~~~

This sequence is a **desired outcome model**. Verify actual `handleResponse`/`handleFault` and securement ordering on Spring-WS/WSS4J. If a response schema-validation interceptor reads encrypted bytes or mutates a message after signing, it can corrupt the security envelope. Design the pipeline so **schema validation sees real business XML** and **signatures protect the exact final nodes transmitted**.

### Outbound Checks Differ from Inbound Checks

- **Request XSD validation** shields the system from non-compliant inbound payloads.
- **Response XSD validation** catches server XML generation defects: missing `orderId`, wrong namespaces, or out-of-schema response enums.
- **Outbound security** protects responses when contracts require signing/encryption; it does not prove schema validity.
- **Fault responses** follow their own format and security policy; never assume every Fault goes through the same validation flow as normal business responses.

Before sending responses with sensitive data, ensure they never leak another tenant's data and that required SOAP Headers are signed/encrypted per policy.

## 14. Handling SOAP Headers and Signed Content

SOAP Headers can carry `CorrelationId`, `TenantContext`, `WS-Addressing`, and `wsse:Security`. When a header has security or business significance, merely placing it in the message **does not make it trustworthy**.

Example SOAP request:

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:hdr="urn:example:headers:v1">
    <hdr:TenantContext>tenant-a</hdr:TenantContext>
</soapenv:Header>
~~~

A malicious client could edit `TenantContext` to `tenant-b`. Therefore:

1. If the contract requires protecting that header, security policy must verify it is **within the signed scope**, not just the Body.
2. Authorization must still cross-check `TenantContext` against the verified **principal/tenant**.
3. If a header is optional, never rely on it to grant access.
4. If an interceptor copies header values into `MessageContext` properties, those properties do not automatically become trusted; tag their provenance and validation status clearly.

**Important:** `mustUnderstand` requires SOAP nodes to understand/process a targeted header; it does not mean the header was signed, verified, or fit to serve as an identity proof.

## 15. Test Execution Order, Not Just Return Values

A test asserting "valid request returns ACCEPTED" does not prove a request with an invalid signature **never wrote to the database**. To verify true execution order, inspect **side effects, callbacks, Faults, and actual SOAP wire content**.

### Recommended Test Matrix

| Test | Input or Configuration | Expectation |
| --- | --- | --- |
| Success | Contract-valid SOAP 1.1/1.2, security policy met, valid quantity, authorized caller | Endpoint runs once; response is XSD-valid and secured per policy |
| Missing required signature | XSD-valid SOAP Body without signature | Security rejects; no business logic or DB write |
| Invalid signature | Body tampered with after signing | No business side effects occur |
| Untrusted signer | Valid signature using key outside trust policy | Rejected before business logic |
| Signature wrapping | Valid signature over a different node than consumed Body | Rejected |
| Expired timestamp | Stale signed message | Rejected per policy |
| Replayed message | Message/nonce reused against policy | Rejected; no duplicate order created |
| Malformed XML / external DTD | Parser refuses unsafe message | Blocked; endpoint never called |
| Oversized payload | Exceeds gateway/parser quota | Blocked before excessive resource consumption |
| XSD wrong datatype | `quantity=zero` | Data Fault; no DB write |
| XSD out of bounds | `quantity=0` | Data Fault; no DB write |
| Wrong namespace | `urn:example:orders:v2` on v1-only server | Not dispatched as valid v1 |
| Unauthorized | Valid signature, caller unauthorized for `CUST-001` | No DB write; controlled authorization Fault |
| Business violation | 2 in stock, order requests 3 | Business Fault; no overselling |
| Valid retry | Same caller/key/payload per idempotency policy | No second order created |
| Same key, different payload | Conflicts with prior request | Rejected or handled per contract; no mis-write |
| Outbound missing field | Service produces XSD-invalid response | Test catches before returning success |
| Broken outbound signature | Interceptor alters Header/Body after signing | Client verification fails; fix pipeline |
| Fault after security | XSD/business rejection after verification | Version-accurate Fault; no sensitive leak |
| Proxy failure | TLS/routing fails before reaching Spring-WS | Observe transport; do not expect endpoint callbacks |

### Testing Server Behavior with `MockWebServiceClient`

`MockWebServiceClient` sends SOAP payloads to endpoints inside a Spring test `ApplicationContext` and inspects XML responses/Faults. To test **WS-Security**, construct requests carrying real signed/tokenized SOAP Headers and load the test environment's security interceptor and trust material. Calling `withPayload(new StringSource(...))` alone **does not attach a signature**.

Example XSD-valid payload:

~~~xml
<ord:PlaceOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:customerId>CUST-001</ord:customerId>
    <ord:clientRequestId>REQ-2026-001</ord:clientRequestId>
    <ord:sku>SKU-42</ord:sku>
    <ord:quantity>3</ord:quantity>
</ord:PlaceOrderRequest>
~~~

Use mocked/stubbed domain services to assert:

- On a validly signed, authorized request, the service executes exactly once.
- On an invalid signature, the service is **never** called.
- On XSD-invalid XML, the service is **never** called.
- On an unauthorized caller, the repository/transaction **never** persists an order.
- Fault paths still pass through required configured steps.

### Client Testing and Real Interoperability

`MockWebServiceServer` tests requests emitted by `WebServiceTemplate` (SOAP Body/headers) and how the client handles responses/Faults. It does not replace server testing with `MockWebServiceClient`.

Beyond mocks, test **Java, .NET, or ESB** clients generated from published WSDLs/XSDs across live TLS/mTLS, reverse proxies, and WS-Security. SOAP 1.1/1.2 mismatches, `SOAPAction` issues, certificate trust errors, clock skew, and signature-coverage bugs often remain invisible in simple endpoint tests.

## 16. Observability and Investigating Rejected Requests

To pinpoint failures at the right layer, logs and metrics should record the **failing stage** without leaking secrets:

~~~text
requestId=REQ-2026-001
stage=SCHEMA_VALIDATION
operation={urn:example:orders:v1}PlaceOrderRequest
result=REJECTED
errorCode=INVALID_QUANTITY
sideEffectExecuted=false
~~~

This is an example of **sanitized log output**, not fields automatically logged by Spring-WS. Prior to authentication, a client-supplied correlation ID may be spoofed; when internal uniqueness/tracing is required, generate a server-side ID and never treat client-supplied correlation IDs as identity evidence.

### Proper Observability Boundaries

| Failure Stage | Where Useful Telemetry Lives | What to Avoid |
| --- | --- | --- |
| TLS/proxy | Gateway access logs, TLS metrics, load balancer | Expecting `@Endpoint` to log failures |
| XML parser | SOAP message factory / container logs | Dumping raw requests containing sensitive data |
| WS-Security | Security interceptor, sanitized audit logs | Logging private keys, raw tokens, or sensitive ciphertext |
| Schema validation | Validator error codes, QName, field name | Returning internal stack traces to clients |
| Authorization | Internal decision reason, verified principal ID | Disclosing another tenant's resources |
| Business logic | Domain errors and transaction outcomes | Blindly retrying non-idempotent commands |
| Outbound validation/signing | Serializer/security traces in test environments | Mutating Body after signing without re-signing |

Never turn a schema validation error into an "unauthenticated user" warning merely because the security context holds no principal yet at that pipeline point. Conversely, when a signature fails, never explain which `quantity` field was wrong to an untrusted caller.

## 17. Diagnosing Common Failures

| Symptom | Likely Cause | First Investigation Step |
| --- | --- | --- |
| XSD-valid XML still rejected | Signature, timestamp, authorization, or business rule failed | Check security and domain stage/reason |
| Invalid-signature request still creates order | Security skipped or running too late | Check interceptor registration, verification path, and transactions |
| Unauthenticated request gets overly detailed schema error | Early validation / error leak or skipped security | Review order, Fault policy, and logs |
| XSD validator cannot see payload data | Body still encrypted or `Source` in wrong state | Inspect security decryption/verification and message lifecycle |
| JAXB object gets `quantity=0` despite XSD | Schema validation disabled during unmarshalling | Check validator/schema config and negative tests |
| Endpoint fails to run despite right QName | Routing/adapter bug or security block | Separate `EndpointMapping`, interceptors, and adapters |
| Fault replaced by HTML at proxy | Gateway error or error interception | Compare response before and after proxy |
| Valid signed request fails due to clock skew | Client/server clock drift or overly tight timestamp policy | Check NTP, policy, and timestamps |
| Valid signature verifies differently on client/server | Wrong canonicalization, signed parts, or trust material | Check signature refs, consumed Body, and cert trust |
| Tenant SOAP Header trusted mistakenly | Unsigned header or not bound to identity | Check header scope, authorization, and verified principal |
| Signed response fails client verification | Validation/interceptor mutated message after signing | Inspect outbound order and actual wire message |
| Client retries create duplicate orders | Non-atomic idempotency | Check key scoping, unique constraints, and transaction/outbox |

### Quick Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["SOAP POST arrives at service"] --> B{"Transport and XML parse safe?"}
    B -->|No| C["Fix gateway / TLS / parser / quota"]
    B -->|Yes| D{"WS-Security policy passes?"}
    D -->|No| E["Verify signature, timestamp, trust, coverage"]
    D -->|Yes| F{"Body XSD-valid and binding works?"}
    F -->|No| G["Fix schema / namespace / JAXB"]
    F -->|Yes| H{"Caller authorized?"}
    H -->|No| I["Check principal, scope, and ownership"]
    H -->|Yes| J{"Business constraints and idempotency pass?"}
    J -->|No| K["Business Fault; no bad side effects"]
    J -->|Yes| L["Transaction → response XSD → outbound security"]
~~~

This diagram highlights **trust ordering**, not a claim that frameworks always invoke interceptors linearly; endpoint mappings, Faults, and decrypt/verify steps still depend on the SOAP stack.

## 18. Self-Check Exercises

### Exercise 1 — Classifying Errors by Layer

For the four `PlaceOrder` requests below, identify which layer must reject each one and prove the database is never written:

1. `quantity=0` with a valid signature and authorized caller.
2. `quantity=3`, XSD-valid, invalid Body signature.
3. `quantity=3`, valid signature, caller belongs to a different tenant than `customerId`.
4. `quantity=3`, valid auth and schema, SKU out of stock.

### Exercise 2 — Designing an Interceptor Pipeline

Build a Spring-WS configuration with `Wss4jSecurityInterceptor` and `PayloadValidatingInterceptor`. Clearly specify:

- Which validation actions and security policies are required?
- Which interceptor should inspect the Body after decryption/verification?
- If `handleRequest` returns `false` or raises a SOAP Fault, what happens to the endpoint?
- How must outbound responses be validated first and signed afterward on the live runtime?
- Which layer blocks requests matching no endpoint?

### Exercise 3 — Verifying Signatures Cover the Exact Consumed Data

Suppose the SOAP Header carries a valid `ds:Signature` that signs a different node than the SOAP Body actually processed by the endpoint. Why is **"having a valid signature"** insufficient? Describe how to verify signed parts and prevent XML Signature Wrapping.

### Exercise 4 — Designing Idempotency

A partner sends `clientRequestId=REQ-2026-001` and retries after a timeout. Design a caller/tenant-scoped idempotency key with payload fingerprinting and transactions, and explain why every retry must still pass authentication and WS-Security policies.

### Exercise 5 — Testing Negative Paths

Write tests using `MockWebServiceClient` and security fixtures for three requests: valid, schema-valid XML with invalid signature, and valid signature with invalid XSD. Use mocked services/repositories to prove **no side effects** happen on the two rejected requests, then verify SOAP Faults against the contract.

### Exercise 6 — Signing Responses

Suppose a response has already been signed, and a subsequent interceptor inserts a required-signed `CorrelationId` into the SOAP Header. Explain why signature verification can fail, and propose the right ordering for adding Headers, schema validation, and outbound securement.

## 19. Pre-Production Deployment Checklist

| Group | Acceptance Criteria |
| --- | --- |
| **Transport** | TLS/mTLS, host trust, proxy header sanitization, limits, and exact POST routing |
| **XML parser** | Unnecessary DTD/XXE blocked, size/depth bounds enforced, trusted schema resolver |
| **WS-Security** | Signature/token/timestamp/certificate trust verified, right signed parts, explicit replay policy |
| **Schema** | Decrypted/verified payload validated; XSD imports/includes resolved; Body and responses tested |
| **JAXB/OXM** | Generated classes match XSD, no `javax`/`jakarta` mixing, marshalling/unmarshalling tested |
| **Authorization** | Trusted principal, operation and resource/tenant permissions, never trust client-supplied IDs |
| **Business** | Rules/invariants, transactions, concurrency controls, idempotency, and outbox where needed |
| **SOAP Fault** | Transport/schema/security/business errors classified; right SOAP version; no secret leaks |
| **Outbound** | Schema-valid responses before sign/encrypt, signed headers per policy, verified by clients |
| **Testing** | Happy path, invalid signature, invalid schema, unauthorized, replay, double submit, Faults, interop |
| **Observability** | Internal correlation IDs, sanitized audit logs, per-stage metrics, no unbounded private keys/tokens/raw SOAP logged |

**Conclusion:** In **SPRING_WEB_SERVICES** services, **data validation**, **security verification**, and **business execution** are independent boundaries with strict dependency ordering. Harden connections and XML parsers from the start; verify SOAP messages and signature/token scope per policy before trusting data; validate XSD/JAXB before handing data to business logic; and execute transactions only once the caller is authenticated, authorized, and data satisfies required constraints. Responses must likewise satisfy XSD, SOAP Fault, and WS-Security policies. Exact callback order can vary by SOAP stack, yet the invariants remain: **no side effects from untrusted requests, no information leaks on error paths, and no unauthorized mutations of signed content**.
