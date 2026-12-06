# Mandatory Security Requirements, Missing Headers, and Avoiding Verification Bypass Paths

> **Chapter:** WS-Security  
> **Module:** SPRING_WEB_SERVICES — Developing **contract-first** SOAP services with Spring Web Services: XSD/WSDL design, JAXB/OXM, endpoints and SOAP clients; SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise integrations.

## 1. Goal: "No Security Header" Must Be a Security Decision

Suppose a SOAP service receives `SubmitPaymentRequest`. Policy mandates a valid **WS-Security Timestamp** and a **digital signature** verified against the partner's certificate, with the signature covering the SOAP Body. If a request lacks `wsse:Security`, the default safe behavior is to **reject before invoking business logic**—never silently switching into an "unsecured mode" because the header is missing.

Dangerous design bugs are not always broken signature math. Sometimes a system **validates only when the header is present**, and keeps processing when it is absent:

~~~java
// ANTI-PATTERN: security becomes accidentally optional.
if (soapSecurityHeaderExists(request)) {
    verifySignature(request);
}
processPayment(request);
~~~

This is a **security bypass**: an attacker simply strips `wsse:Security` to skip verification. Variants include an endpoint mapping missing the security interceptor, or catching and swallowing a validation exception so the endpoint still runs.

After this lesson, you will know how to:

- Define **mandatory security by operation and message direction**, not merely "enable WS-Security somewhere."
- Distinguish **missing** headers, **empty** headers, headers **targeting the wrong actor/role**, and **present yet unverified** headers.
- Understand why SOAP `mustUnderstand` **does not substitute** for signature, token, or timestamp checks.
- Configure WSS4J/Spring-WS so requests missing mandatory security actions are **never skipped**.
- Guarantee endpoints never run when **signatures, signed coverage, certificate trust, timestamps, or replay controls** fail the contract.
- Inspect all paths: SOAP 1.1/1.2, endpoint mappings, SOAP Faults, pre/post-interceptor callbacks, clients, and gateways.
- Design tests proving **non-compliant inputs cannot trigger business side effects**.
- Log check outcomes without leaking tokens, certificate key material, or sensitive SOAP Bodies.

**Core principle:** Having `wsse:Security` does not mean it is valid; lacking `wsse:Security` does not mean the request is public. Processing decisions must come from **server-controlled security policy**, enforced **fail closed**.

## 2. Threat Model: Common Paths "Around" Verification

Enterprise SOAP defenses face both untrusted input and configuration drift across endpoints or HTTP routes.

~~~mermaid
flowchart TD
    Client["SOAP caller"]
    G["HTTP / TLS / gateway"]
    P["SOAP parser / message factory"]
    M["EndpointMapping"]
    S["WS-Security validation"]
    V["Contract + authorization"]
    E["Endpoint"]
    B["Business side effects"]
    Client --> G --> P --> M --> S
    S -->|Verified per policy| V --> E --> B
    S -->|Missing/invalid action or coverage| F["Reject / Fault / denial"]
    P -. "Parse error before dispatch" .-> F
    M -. "Unprotected endpoint?" .-> R["Bypass risk"]
    R -. "Must prevent via test coverage" .-> F
~~~

This diagram shows **responsibilities and blocking points**, not a fixed internal execution sequence across every Spring-WS release. SOAP parsers, endpoint mappings, WSS4J, and interceptor ordering vary by configuration; mandatory security enforcement must guarantee **zero path to business logic** until policy is satisfied.

### 2.1. Bypass Patterns to Distinguish

| Failure pattern | What attackers or misconfigs exploit | Consequence |
|---|---|---|
| Accidental optional header | Skips verification if `wsse:Security` is absent | Unsigned requests execute |
| Incomplete actions | Checks Timestamp only, omits Signature | Body can be tampered undetected |
| Missing signature coverage | Valid signature over an unimportant Header | Critical SOAP Body left unprotected |
| Wrong actor/role | Security Header targeted at another SOAP node | Server counts/trusts a header not meant for it |
| Duplicate/ambiguous elements | Two Bodies or duplicate IDs; XPath picks wrong node | Signature wrapping / signed-node confusion |
| Security interceptor missing on mapping | New endpoint or URL alias omits security | Same operation exposed publicly |
| Swallowed exception | Verify throws, catch-and-continue proceeds | Side effects happen after failure |
| Mixed protected/public operations | Selecting mode via shared URI or untrusted SOAPAction | Sensitive operation routed under weak policy |
| Weak UsernameToken check | Checks "token present" without verifying value/replay | Identity spoofing |
| Bad trust validation | Trusts any certificate or skips signer identity checks | Valid signature from unauthorized key |
| Fault path differs from normal path | Error handler echoes unverified data | Leaks PII, tokens, and business state |
| Client skips response verification | Signs outbound request only, skips inbound response check | Accepts forged/tampered response |

### 2.2. Two Special Types of "Skipping"

**Skipping when header is absent:** middleware invokes the verifier only when `wsse:Security` is found, allowing headerless requests through. This is an **enforcement** failure.

**Skipping when the signature does not cover consumed data:** the verifier returns "signature cryptographically valid" for one signed element while business code reads a different/unsigned Body. This is a **coverage/binding failure between security and business data**.

These two failures require separate test suites. A test submitting a fake signature and asserting an exception **does not** prove the service rejects requests lacking `wsse:Security` altogether.

## 3. SOAP Security Header Structure and States to Distinguish

WS-Security normally places security metadata inside a SOAP Header in namespace:

~~~text
http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd
~~~

Timestamps and `wsu:Id` attributes normally use namespace:

~~~text
http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd
~~~

SOAP 1.1 and SOAP 1.2 have different Header namespaces and semantics, so never treat Envelopes as equivalent merely by local name.

### 3.1. SOAP Header Snippet with Security Elements

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#">
  <wsse:Security soapenv:mustUnderstand="1">
    <wsu:Timestamp wsu:Id="ts-1">
      <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
      <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
    </wsu:Timestamp>
    <ds:Signature>
      <!-- Real SignedInfo, References, SignatureValue, KeyInfo -->
    </ds:Signature>
  </wsse:Security>
</soapenv:Header>
~~~

**This is an illustrative XML snippet, not a valid signature.** Dates are historical fixtures, never fresh timestamps for real calls. Real signatures must be built by a WS-Security/XML Signature library with keys, certificates, and references matching policy. Never copy this snippet and splice in a `SignatureValue` for production.

### 3.2. Six States Never to Collapse into "Has Security Header"

| State | Example | What must a system requiring Timestamp + Signature do? |
|---|---|---|
| **Missing** `wsse:Security` | Envelope has only Body | **Reject** |
| **Empty** | `<wsse:Security/>` | **Reject** for missing actions |
| **Timestamp only** | Has Timestamp, no Signature | **Reject** for missing Signature |
| **Signature present yet verification fails** | Invalid digest/key/algorithm | **Reject** |
| **Signature passes yet Body unsigned** | Signed only minor Header | **Reject** per coverage policy |
| **All actions, coverage, trust, freshness, and authz pass** | Signature protects right Body/Headers; signer authorized | Proceed to business logic |

A SOAP Header can hold multiple security blocks targeting different roles/nodes per SOAP/WS-Security rules. Never count any arbitrary `wsse:Security` anywhere in the header as proof that this receiver is protected.

### 3.3. SOAP Body and Global Elements from XSD

Contract-first SOAP Body example:

~~~xml
<soapenv:Body
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="body-1">
  <ord:SubmitOrderRequest>
    <ord:orderId>ORD-1001</ord:orderId>
    <ord:amount>100.00</ord:amount>
  </ord:SubmitOrderRequest>
</soapenv:Body>
~~~

When policy requires **a signed SOAP Body**, the verifier must prove the exact Body consumed by business code lies in signed references; the mere presence of `wsu:Id="body-1"` does not mean the element was signed. Never trust XML-supplied IDs until the security library verifies references, ID uniqueness, and policy.

## 4. Define "Mandatory" via a Policy Matrix, Not Scattered `if` Statements

Before configuring interceptors, build an **operation-level control matrix** across message directions.

| Operation | Request authentication | Request integrity | Freshness/replay | Response security | Side effects |
|---|---|---|---|---|---|
| `GetOrder` | Certificate/UsernameToken per policy | Sign Body and required Headers | Timestamp; replay if required | Sign response if contracted | Authorized read-only |
| `SubmitOrder` | Verified partner signer | Sign Body + required WS-A headers | Timestamp + replay check | Sign response/receipt | Creates order |
| `CancelOrder` | Verified principal | Sign Body + order ID | Timestamp + replay check | Signed confirmation/Fault per policy | Cancels order |
| `DownloadDocument` | Verified identity + authz | Sign request | Freshness | Sign/encrypt/MTOM protection per policy | Returns sensitive doc |
| `HealthCheck` on separate public route | Dedicated design | May skip SOAP WS-Security | Route-specific | Never leaks business state | Never shares sensitive endpoint |

This is an **illustrative matrix**, not a default security profile enforced automatically by Spring-WS. Systems vary across mTLS, UsernameToken, X.509 signatures, encryption, or other tokens; finalize standards via WSDL/WS-SecurityPolicy and ops agreements.

### 4.1. Policy Properties to Lock Down

- **Authentication mechanism:** UsernameToken, X.509 certificate signature, SAML token, Kerberos, or specific profile. Never treat them as interchangeable.
- **Mandatory actions:** Timestamp, Signature, Encryption, UsernameToken, and policy order/interactions.
- **Mandatory signed parts:** SOAP Body; specific SOAP Headers, `wsa:To`, `wsa:Action`, `wsa:ReplyTo`, `wsa:MessageID` as needed.
- **Mandatory encrypted parts:** PII, financial content, attachments, or policy-designated fields.
- **Trust:** certificate path, signer identity mapping, key usage, and pinning/PKI policies where applicable.
- **Freshness/replay:** clocks, TTLs, nonces, created/expires, deduplication caches, and multi-node scope.
- **SOAP version:** 1.1/1.2, actor/role, mustUnderstand, and fault semantics.
- **Response/Fault protection:** server must also sign/encrypt responses when contracted; client must verify them.
- **Authorization:** whether the authenticated principal/tenant has permission for the operation and resource ID.

### 4.2. Distinguish Header Requirements from Verification Reality

"Header must contain `wsse:Security`" is a **minimal syntactic requirement**. "Signature action is mandatory and must protect the exact Body used by business logic" is a **stronger enforcement requirement**.

A sound decision flow:

~~~mermaid
flowchart TD
    A["Incoming SOAP request"] --> B["Policy for operation + direction"]
    B --> C{"Required security actions present?"}
    C -->|No| R["Reject before side effects"]
    C -->|Yes| D{"Cryptographic / token validation passes?"}
    D -->|No| R
    D -->|Yes| E{"Signed/encrypted parts match policy?"}
    E -->|No| R
    E -->|Yes| F{"Timestamp / replay / trust pass?"}
    F -->|No| R
    F -->|Yes| G{"Principal authorized for resource?"}
    G -->|No| R
    G -->|Yes| H["Business endpoint"]
~~~

Not every policy executes those checks in identical technical order: some SOAP stacks decrypt before checking signed parts, while others verify signatures before decryption. Let **WSS4J/the security stack** execute your approved profile; this diagram illustrates **all preconditions that must hold**, not instructions for hand-writing a signature engine.

## 5. `mustUnderstand`, `actor`/`role`, and Mandatory Security Headers

### 5.1. `mustUnderstand` Is Not Signature Validation

In SOAP 1.1:

~~~xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    soapenv:mustUnderstand="1">
  <!-- Real security tokens/signatures -->
</wsse:Security>
~~~

In SOAP 1.2, the attribute belongs to the **SOAP 1.2 Envelope namespace** with SOAP 1.2 boolean syntax:

~~~xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:mustUnderstand="true">
  <!-- Real security tokens/signatures -->
</wsse:Security>
~~~

**`mustUnderstand`** governs the obligation of a **SOAP node matching the target role** to understand/process the targeted header or emit a `MustUnderstand` Fault per the SOAP processing model. It **does not** certify that tokens were validated, signatures are valid, signers are trusted, the Body is signed, or timestamps are fresh.

A sender can put `mustUnderstand="1"` on an empty header; the receiver must still **reject per security policy** when mandatory actions are missing. Conversely, a **completely missing header** cannot be caught by `mustUnderstand` because no header exists to understand.

### 5.2. `actor`/`role` Determines Which Node Owns the Header

SOAP 1.1 uses `actor`; SOAP 1.2 uses `role`. A header may target an intermediary rather than the ultimate receiver.

SOAP 1.2 example:

~~~xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:role="http://www.w3.org/2003/05/soap-envelope/role/next"
    env:mustUnderstand="true">
  <!-- Structural illustration only -->
</wsse:Security>
~~~

Never treat a header addressed to another node as proof that the **ultimate receiver** satisfied security. When sitting behind an ESB/gateway, define an explicit contract:

- Which parts does the gateway verify?
- Does the backend re-verify end-to-end message signatures?
- If the gateway propagates authenticated identity, how are hop-to-hop transport and header anti-spoofing enforced?
- Who rejects requests missing required actions?
- Can requests bypass the gateway directly to the backend?

Never assume `role="next"` or `role="ultimateReceiver"` replaces business authorization. Each SOAP node must obey the SOAP processing model for its configured role.

### 5.3. Never Create Silent Exceptions When Headers Are Absent

An error-prone code path:

~~~java
// ANTI-PATTERN: helper returns null when security header is absent.
SoapHeaderElement security = findSecurityHeader(soap);
if (security != null) {
    securityVerifier.verify(security);
}
// No Security => continues anyway; broken for protected operations.
return invokeEndpoint();
~~~

Sound direction:

~~~text
if protected operation:
    require security enforcement for this operation
    validate required security actions
    validate signature coverage and trust
    validate timestamp/replay policy
    validate business authorization
    only then invoke endpoint
else:
    apply explicitly documented public-operation policy
~~~

This is a **policy outline**; never hand-roll signature verification in Java. Let WSS4J enforce cryptography, then verify coverage and authorization with tested components.

## 6. Configuring Spring-WS/WSS4J to Require Security Actions

### 6.1. What Does `Wss4jSecurityInterceptor` Handle?

Spring-WS integrates Apache WSS4J through a security interceptor (e.g., `org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor` in supported versions). This interceptor enforces actions such as:

- `Timestamp`
- `Signature`
- `UsernameToken`
- `Encrypt` (action name/behavior per WSS4J profile)
- Other version- and WS-SecurityPolicy-dependent actions/tokens.

**Verify exact APIs and action names against your project's Spring-WS/WSS4J version**, because package generations and properties vary. This lesson uses the standard WSS4J model without replacing version pinning and real behavioral tests.

### 6.2. Configuring Mandatory Timestamp and Signature for Inbound Requests

Bean example in an `@EnableWs` application:

~~~java
package com.example.orders.security;

import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

import java.util.List;

@Configuration
@EnableWs
public class SoapSecurityConfiguration implements WsConfigurer {

    private final Crypto partnerVerificationCrypto;

    public SoapSecurityConfiguration(
            @Qualifier("partnerVerificationCrypto") Crypto crypto) {
        this.partnerVerificationCrypto = crypto;
    }

    @Bean
    public Wss4jSecurityInterceptor requestSecurity() {
        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        // Enforce validation on incoming SOAP requests.
        interceptor.setValidateRequest(true);
        interceptor.setValidationActions("Timestamp Signature");
        interceptor.setValidationSignatureCrypto(
                partnerVerificationCrypto);

        // Critical for mandatory policy: a missing Security header
        // must never skip validation.
        interceptor.setSkipValidationIfNoHeader(false);

        return interceptor;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(requestSecurity());
    }

}
~~~

**Key limitations of this example:** this is a **configuration skeleton** illustrating API and policy, not a standalone Spring Boot app. You must supply a WSS4J `Crypto` bean qualified as `partnerVerificationCrypto` backed by your organization's truststore/certificate policy. If that required bean is missing, Spring DI must **prevent startup**—never fall back to trust-all. Calling the `@Bean` method inside `addInterceptors` assumes default `@Configuration` proxying; if proxyBeanMethods is false, inject the bean instead of creating a duplicate instance.

Checklist for production environments:

1. `validationActions` declares mandatory actions, yet **negative tests must prove** missing-header, empty-header, and partial-action requests fail.
2. `skipValidationIfNoHeader=false` expresses **fail-closed** enforcement when that API/property exists in your version. Verify exact getters/setters and behavior in your release rather than assuming every release shares identical defaults.
3. `validateRequest=true` declares inbound validation intent; confirm the interceptor actually sits in **the chain for every protected endpoint mapping**.
4. Signature/trust `Crypto` **must** follow PKI, signer identity, and certificate lifecycle policies; never use trust-all.
5. Passing `Timestamp Signature` **does not automatically prove** the SOAP Body and required Headers were signed per policy; test coverage separately.
6. When hosting multiple endpoint types, never let a public-operation policy bleed into sensitive operations sharing a URL/mapping.

Real configurations can use constructor injection into `@Configuration` to avoid calling `@Bean` methods directly. Ensure no duplicate interceptors are added and no wrong beans are wired when multiple `WsConfigurer` beans exist.

### 6.3. Why a "WS-Security Header Presence" Interceptor Is Never Enough

Anti-pattern:

~~~java
public boolean handleRequest(MessageContext ctx, Object endpoint) {
    if (hasSecurityHeader(ctx)) {
        return true;
    }
    return false;
}
~~~

That is only a **presence check**, not cryptographic or policy verification. It fails to confirm:

- Whether `UsernameToken` has a valid password/nonce.
- Whether `Timestamp` is expired or replayed.
- Whether `ds:Signature` is cryptographically valid.
- Whether the signer certificate is trusted and authorized.
- Whether the signature covers **the SOAP Body consumed by the endpoint**.
- Whether the Header targets the right role/actor.

If adding a custom mandatory gate, build it on **WSS4J-verified results** and internal policy/authorization—never on finding a `<wsse:Security>` tag.

### 6.4. An Interceptor Governs Only the Dispatch Paths It Participates In

`WsConfigurer#addInterceptors(...)` registers interceptors in Spring-WS config, yet you must audit **every active `EndpointMapping`** in the application. Check for:

- Default `@PayloadRoot` mappings and custom mappings.
- SOAPAction or WS-Addressing endpoint mappings.
- Separate servlets, URL aliases, or co-located services in the same app.
- Fault/error routes handled prior to dispatch.
- Endpoints registered dynamically after configuration startup.
- SOAP requests arriving via brokers/JMS or alternate ingress channels.

**Never** test only a single "happy path" operation. Inventory operation → transport → servlet/message receiver → endpoint mapping → security interceptor chain, and test every entrypoint capable of reaching sensitive business methods.

## 7. Signature Verification Differs from "Body Must Be Signed"

### 7.1. A Valid Signature Fails Policy If It Signs the Wrong Element

Suppose a SOAP request carries `wsse:Security` and a valid `ds:Signature`, yet its reference targets only:

~~~xml
<ord:ClientNote
    xmlns:ord="urn:example:orders:v1"
    Id="note-1">hello</ord:ClientNote>
~~~

while the request Body carries:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:amount>100.00</ord:amount>
</ord:SubmitOrderRequest>
~~~

If operation policy mandates signing the Body while the verifier checks only **"some valid signature exists,"** business-critical data remains **unprotected**.

You must prove:

- Signature references cover **the exact SOAP Body** (or policy-defined elements).
- Mandatory Headers such as `wsa:Action`/`To`/`ReplyTo` have signed coverage when required.
- Reference URI/`wsu:Id` values resolve uniquely with zero duplicate-ID ambiguity.
- Zero XML Signature Wrapping: the node read by the business handler is the exact verified node.
- Signature algorithm/key/trust comply with policy.
- No interceptor alters signed elements after verification before business use.

### 7.2. Example Difference Between XML Value and Signed Bytes

~~~xml
<ord:amount xmlns:ord="urn:example:orders:v1">100.00</ord:amount>
~~~

and:

~~~xml
<ord:amount xmlns:ord="urn:example:orders:v1">100</ord:amount>
~~~

represent the same `xs:decimal` value yet **different XML bytes** for digest calculation under XML Signature canonicalization/transforms. JAXB re-marshalling or an interceptor "normalizing values" after signing breaks signatures.

Conversely, whitespace/prefix changes outside signed references do not necessarily break digests. Always inspect **transforms and the signed reference set**, rather than assuming "any XML text difference breaks signatures."

### 7.3. Signature Wrapping Signs to Test

A message may contain:

- A signed element outside the SOAP Body consumed by business handlers.
- Two elements with similar local names or different namespaces.
- A duplicate `wsu:Id` handled inconsistently by parsers.
- A signed SOAP Body while code selects another element via `local-name()` XPath.
- A Security Header signed for a role other than the receiver.

**Never write a raw XPath XML Signature verifier.** Use WSS4J, enforce mandatory signed parts per policy, and write negative tests for wrapping/duplicate IDs. If the library validates a signature while business logic consumes a different DOM node, fix **the security-to-business binding**, not merely adding a "Header exists" check.

## 8. UsernameToken, Timestamps, Nonces, and Anti-Replay

### 8.1. Having a UsernameToken Does Not Mean Logged In

A SOAP Header can contain:

~~~xml
<wsse:UsernameToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="ut-1">
  <wsse:Username>partner-a</wsse:Username>
  <wsse:Password>not-a-real-secret</wsse:Password>
</wsse:UsernameToken>
~~~

**This is a dummy structural XML snippet, insufficient for authentication.** A production UsernameToken is governed by token profiles and security policies (PasswordText/PasswordDigest, nonce, created, timestamp, transport, trust, replay protection).

Common mistakes:

1. Reading `Username` alone and assigning a principal.
2. Accepting passwordless tokens on operations requiring passwords.
3. Mistaking PasswordDigest for encryption; digests never replace TLS or message encryption.
4. Skipping nonce/created/replay validation.
5. Bypassing authentication when UsernameToken is absent altogether.
6. Leaving a debug "allow-all" credential validator enabled.
7. Letting `partner-a` inside the SOAP Body override the token's verified identity.

**Right approach:** WSS4J/token validators and callback handlers verify credentials per policy; principals and roles come solely from **verified authentication results**, never self-asserted XML usernames.

### 8.2. Timestamps Require Verification, Not Just Two XML Tags

~~~xml
<wsu:Timestamp
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
  <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
  <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
</wsu:Timestamp>
~~~

When policy mandates Timestamp, verify:

- Timestamp is **actually present** and processed by WSS4J.
- `Created` is neither too old nor too far in the future per clock-skew policy.
- `Expires` has not passed and TTL is within policy bounds.
- Timestamp lies within **signed coverage** when policy requires timestamp integrity.
- Replay cache/nonce/MessageID controls run with proper TTL and scope, especially multi-node.
- System clocks synchronize via NTP with drift alerts.

**A verified Timestamp ≠ complete replay protection.** An old request still inside its validity window can be replayed unless deduplication caches, nonces, or idempotency guard against it.

### 8.3. Side-Effecting Operations Need Stronger Anti-Replay

`SubmitPayment` or `CancelOrder` must enforce both **security replay protection** and **business idempotency**:

| Control | Prevents which failure? | Sufficient alone? |
|---|---|---|
| Signed Timestamp | Bounds freshness and protects time fields | No, if replayed within TTL |
| UsernameToken nonce | Detects token reuse when cached/verified | Does not replace business idempotency |
| `wsa:MessageID` | Correlates requests; detects duplicates if stored | Not authentication proof |
| Mutually agreed idempotency key | Prevents duplicate business side effects | Does not replace signatures/authorization |
| WS-Security signature | Protects integrity and signer identity per policy | Does not stop verbatim message replays |

Never forward requests to business services merely because Timestamp parsed or MessageID looks random. Enforce explicit caching and authorization policies, accounting for distributed race conditions.

## 9. Encryption, Signed Parts, and MTOM: Avoid Checking at the Wrong Layer

### 9.1. Encryption Does Not Mean Everything Is Protected

An operation may require:

- Signed SOAP Body to detect tampering and bind identity.
- Encrypted SOAP Body or selected elements per WS-SecurityPolicy.
- Signed Timestamp; signed or encrypted sensitive SOAP Headers.
- Protected binary attachments per agreed profile.

If a message carries `EncryptedData` while **missing a required Signature**, reject it. Conversely, a valid signature does not guarantee confidentiality when message-level encryption is required.

### 9.2. Sign/Encrypt Ordering Must Follow Policy

~~~mermaid
flowchart TD
    A["JAXB/XML Body and Headers"] --> B["WS-Security outbound policy"]
    B --> C["Signature / Encryption per profile"]
    C --> D["SOAP over HTTPS"]
    D --> E["WSS4J inbound policy"]
    E --> F["Verified/decrypted message parts"]
    F --> G["Authorization + business"]
~~~

Some WS-SecurityPolicy specs mandate sign-before-encrypt; others specify alternatives. Never hard-code "always decrypt before verify" or "always verify before decrypt" universally across environments. Check action processing order, reference IDs, and partner profiles.

**Key point:** `wsse:Security` containing Encryption while **missing a mandatory Signature** must still fail. One action never substitutes for another simply because the parser decrypted the SOAP Body.

### 9.3. XML Signature Wrapping After Decryption

The JAXB/DOM data consumed by the endpoint must be **the exact integrity-verified data**. After decryption, never select an unsigned element via broad XPath or namespace-blind local-name matching. If WSS4J verifies one `Reference URI` while the endpoint consumes another Body, policy enforcement is broken.

### 9.4. MTOM/Attachments Require Separate Checks

An `xs:base64Binary` field may travel as inline Base64 or MTOM/XOP MIME parts. If policy requires attachment integrity:

- Signatures must protect actual content per an appropriate **WS-Security/MTOM profile**, not merely the `xop:Include` placeholder.
- Content-IDs, MIME parts, and signed references must stay consistent.
- Test decrypted byte checksums alongside signatures (checksums never replace authentication).
- Avoid buffering entire attachments into `ByteArrayOutputStream` just for checks/logging.
- Cap MIME part counts, decoded bytes, disk spooling, request timeouts, and concurrency.
- Never allow multipart ingress routes to skip the security interceptor applied to other SOAP requests.

**Enabling MTOM does not enable attachment signing.** They are distinct mechanisms; configure the profile and test end-to-end.

## 10. Never Let Endpoint Mappings, Interceptor Order, or Early Errors Bypass Verification

### 10.1. One Security Policy Must Cover Every Entrypoint

The same operation might arrive at:

~~~text
/soap/orders
/ws/orders
/legacy/soap
/gateway/partner-a/orders
~~~

These URLs are illustrative. If only `/soap/orders` traverses a `MessageDispatcherServlet` wired with WSS4J while `/legacy/soap` reaches the same service logic unguarded, your policy has a **deployment gap** even though the primary route works.

| Layer | Question |
|---|---|
| Gateway / load balancer | Does any route reach the SOAP backend skipping checks? |
| Servlet mapping | Which URLs route into `MessageDispatcherServlet`? |
| Alternate ingress | Do JMS, batch jobs, or REST/internal adapters call business logic directly? |
| EndpointMapping | Which PayloadRoot, SOAPAction, WS-Addressing, or custom mappings are active? |
| Interceptor chain | Is the WSS4J interceptor in the chain for every protected operation? |
| Method dispatch | Which endpoints perform side effects? |
| Security context | Does the principal come from verified security or caller input? |
| Business authorization | Are operation/resource checks enforced on every entry path to the service? |

**Boundary security** guards SOAP; **business/service-layer authorization** adds defense-in-depth for other APIs. Never replace the SOAP security gate with weaker domain checks.

### 10.2. Interceptor Ordering and Side Effects

`EndpointInterceptor` provides `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion`, with ordering and semantics governed by version/config.

Verify:

- Which interceptors read raw/decrypted SOAP before security verification?
- Could any interceptor write DB rows, publish events, or cause side effects before verification?
- When WSS4J rejects a request, are the endpoint and downstream interceptors skipped?
- If an earlier interceptor returns `false` or throws, can any fallback route still reach the service?
- Does response signing run for both normal responses and SOAP Faults per contract?
- When errors happen before mapping, do error handlers leak data?

**Do not treat the code order in `addInterceptors` as sole proof.** Verify runtime behavior with integration tests.

### 10.3. Missing Headers Must Be Tested Across All Routing Modes

For a protected `SubmitOrderRequest`, submit the same SOAP Body while varying:

1. Permitted HTTP routes, URL aliases, and reverse-proxy paths.
2. Valid, missing, and invalid `SOAPAction`.
3. Valid, invalid, and missing `wsa:Action` per policy.
4. SOAP 1.1 and 1.2 if both are supported.
5. Completely missing `wsse:Security`.
6. Empty `wsse:Security` or single-action header.
7. `wsse:Security` targeting the wrong actor/role.
8. Valid signature not covering the mandatory Body.

**Required outcome:** zero business side effects whenever a message violates security policy. Unmapped endpoints must fail at routing/protocol layers—never falling back into business logic.

### 10.4. Pre-Interceptor Failures Must Still Be Safe

Malformed XML, wrong SOAP versions, or oversized HTTP Bodies may be blocked at proxies or message factories **before WSS4J**. That is not a bypass as long as business code never runs, yet still ensure:

- Parsers never load external entities/DTDs.
- Error responses never echo raw XML, tokens, or secrets.
- Zero business side effects occur.
- Faults are never dispatched to an unauthorized `wsa:FaultTo`.
- Untrusted URIs, exception strings, or unverified Headers are never used as unbounded log/metric labels.

### 10.5. Never Authenticate via Self-Asserted Headers

Never derive identity from an unverified `X-Partner-Id`, SOAP `<PartnerId>`, `MessageID`, `ReplyTo`, unverified `UsernameToken`, or untrusted `ds:KeyInfo`. Successful TLS also does not equal mTLS client authentication or business authorization.

If a gateway terminates mTLS, the backend must accept propagated principals solely over secured internal connections/headers and block direct backend bypasses. A valid certificate does not automatically grant `CancelOrder` across all tenants.

## 11. SOAP Faults and Error Handling Must Preserve Fail-Closed Semantics

### 11.1. What Error Should Non-Compliant Requests Receive?

Requests missing `wsse:Security` when policy requires it must be **rejected**. Mapping to a SOAP Fault or HTTP error depends on SOAP 1.1/1.2, Spring-WS exception resolvers, WSS4J, and contract.

Minimal SOAP 1.1 Fault example:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Security requirements not satisfied</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

**This is a generic error example, not a mandatory Fault for every WS-Security profile.** SOAP 1.2 uses `Code`/`Reason`; WSS4J may emit security-specific codes/subcodes. Never hard-code a Fault template when interoperability profiles expect specific codes.

Regardless of format:

- Never invoke the business endpoint.
- Never fall back to an anonymous mode.
- Never run business logic and then return a Fault "for debugging."
- Never leak signature values, passwords, truststores, private keys, or stack traces.
- Never send error details to an unauthorized `wsa:FaultTo`.
- Never expose overly specific password/certificate failure diagnostics that create probing oracles.

### 11.2. Never Swallow Security Exceptions and Return Business Responses

~~~java
// ANTI-PATTERN: verification failure turns into guest mode.
try {
    verifyInboundSecurity(message);
} catch (Exception ex) {
    log.warn("Verification failed, continuing as guest");
}
return orderService.submit(request);
~~~

For protected operations, security failures **must halt** before any side effect. When WSS4J, credential services, or truststores are unavailable, fail closed per operational policy rather than "letting traffic through for uptime."

Equally avoid:

~~~java
if (validationFailed) {
    return defaultOrderResponse(); // Wrong for protected operations.
}
~~~

That turns a security error into a fake success response or leaks order existence.

### 11.3. Must Faults Be Signed?

When WS-SecurityPolicy mandates signing/encrypting responses, distinguish **normal responses, modeled business Faults, and security/protocol Faults**:

| Response type | What to verify |
|---|---|
| Normal SOAP response | Mandatory signed/encrypted parts, signer trust, timestamp |
| Modeled business Fault | Security protection per contract and data classification |
| Fault from failed inbound signature verification | May occur before caller identity/key is known; follow security fault profile |
| Parser/transport error | May fail before a signable SOAP message exists |
| HTTP/TLS handshake failure | No valid SOAP Fault if transport failed |

Never blindly insist "every Fault is signed" if failure occurred before establishing security context or recipient keys. Conversely, never use a security Fault exception to return plaintext business details.

### 11.4. Recording Errors Without Exposing Data

Safe operational log entry:

~~~text
service=orders
operation=SUBMIT_ORDER
security_result=DENIED
reason_code=REQUIRED_ACTION_MISSING
phase=INBOUND_SECURITY
~~~

Never log raw SOAP Headers/Bodies, UsernameToken/password digests, `SignatureValue`, private keys, attachments, or full certificate chains. `reason_code` must come from a server allowlist, never arbitrary strings from exceptions or user input.

## 12. SOAP Clients Must Also Enforce Response Verification

`WebServiceTemplate` may sign outgoing requests, yet that **does not automatically validate** incoming responses. When contracts require server-signed responses, the client must verify signatures and coverage before business code consumes JAXB objects.

### 12.1. Outbound Securement vs. Inbound Validation

| On client | Role | Risk if missing |
|---|---|---|
| Securement | Signs/encrypts SOAP requests | Server rejects or message loses integrity/confidentiality |
| Response validation | Verifies response signature, Timestamp, trusted server signer | Accepts forged/tampered data |
| TLS peer authentication | Verifies HTTPS server CA/hostname | Connects to wrong peer / MITM |
| Correlation/authorization | Ensures response matches right request/tenant | Feeds mismatched data to business logic |
| Fault policy | Classifies security/business Faults safely | Leaks or trusts untrusted Faults |

### 12.2. Client Configuration Pattern

~~~java
// Illustrative snippet: requires preconfigured WSS4J, signing Crypto,
// key alias/password, and trusted response Crypto.
// Not runnable standalone without those beans.

Wss4jSecurityInterceptor clientSecurity =
        new Wss4jSecurityInterceptor();

clientSecurity.setSecurementActions("Timestamp Signature");
clientSecurity.setValidateResponse(true);
clientSecurity.setValidationActions("Timestamp Signature");
clientSecurity.setValidationSignatureCrypto(
        trustedPartnerResponseCrypto);
clientSecurity.setSkipValidationIfNoHeader(false);

webServiceTemplate.setInterceptors(
        new ClientInterceptor[] { clientSecurity });
~~~

`trustedPartnerResponseCrypto` and `webServiceTemplate` are project-configured beans. Supply `securementSignatureCrypto` and alias/key passwords or callbacks per your version. This snippet **does not produce valid signatures from `setSecurementActions` alone**.

Test normal responses, unsigned responses, and modeled Faults when response security is required. Never assume `setValidateResponse(true)` handles every SOAP Fault identically; inspect callbacks and behavior on your actual stack.

### 12.3. `WebServiceMessageCallback` Is Not a WS-Security Engine

`WebServiceMessageCallback`/`SoapActionCallback` can populate SOAPAction, WS-Addressing, and business headers **before sending**, yet never construct `wsse:Security` via XML string concatenation.

If a request must sign a header:

1. Build the header with exact QName/namespace per contract.
2. Ensure it exists prior to signing.
3. Let WSS4J perform signing/encryption.
4. Verify references cover Header and Body per policy.
5. Prevent downstream interceptors from mutating signed elements afterward.
6. With MTOM, test the signed-attachment profile and bytes on real HTTP MIME packages.

### 12.4. Server SOAP Faults Can Also Be Untrusted

Clients must distinguish:

- SOAP Faults returned by an **authenticated server** per policy.
- HTTP errors, redirects, or proxy responses that are not SOAP Faults.
- SOAP Faults with sender-supplied details and invalid signatures.
- TLS failures yielding no SOAP response.

Never "parse the Fault first and trust details" when contracts mandate signed Faults. Equally, do not assume a security Fault produced before the server can sign follows the exact same validation path as a business Fault—test your specific profile and use secret-free error mapping.

## 13. Adding Policy Assertions After Cryptographic Verification

For sensitive operations, you may enforce **domain/security policy preconditions** beyond WSS4J's action processing. However, this layer **must never verify signatures itself** by scanning XML tags; it consumes only **results verified by a trusted security stack**.

### 13.1. Verified Result Data Model

~~~java
package com.example.orders.security;

public record VerifiedSoapSecurity(
        boolean requiredSecurityHeaderProcessed,
        boolean requiredTimestampValidated,
        boolean signatureCryptographicallyValid,
        boolean exactBusinessBodyCovered,
        boolean requiredHeadersCovered,
        boolean signerTrustedForPartner,
        boolean replayCheckPassed,
        String authenticatedPrincipal) {
}
~~~

**Crucial:** `VerifiedSoapSecurity` is not a JAXB request DTO, must never be deserialized from SOAP Header/Body, must never take booleans from clients, and must never read `<IsVerified>true</IsVerified>`. Only a **trusted internal adapter**—running after WSS4J checks tokens, signature references, certificate trust, coverage, and replay—constructs this record. These booleans **describe required preconditions**, not an automatic claim that WSS4J checks all of them out of the box.

### 13.2. Fail-Closed Assertion for Mandatory Operations

~~~java
package com.example.orders.security;

public final class RequiredSoapSecurityPolicy {

    public void requireForSubmitOrder(
            VerifiedSoapSecurity evidence) {

        if (evidence == null
                || !evidence.requiredSecurityHeaderProcessed()
                || !evidence.requiredTimestampValidated()
                || !evidence.signatureCryptographicallyValid()
                || !evidence.exactBusinessBodyCovered()
                || !evidence.requiredHeadersCovered()
                || !evidence.signerTrustedForPartner()
                || !evidence.replayCheckPassed()
                || evidence.authenticatedPrincipal() == null
                || evidence.authenticatedPrincipal().isBlank()) {

            throw new SecurityException(
                    "Required SOAP security not satisfied");
        }
    }
}
~~~

This example **clarifies the invariant**: if any condition fails, the business method cannot run. In real applications, WSS4J/interceptors enforce cryptography, policy enforcement inspects an unforgeable evidence object, and authorization checks whether the principal may invoke `SubmitOrder` for that order/tenant.

Plain `SecurityException` here is illustrative; configure Spring-WS SOAP Fault mapping per contract without leaking raw stack traces to clients.

### 13.3. Never Turn "Unknown" into "True"

If a provider/interceptor cannot reliably confirm the Body was covered by valid references, **never** write:

~~~java
// ANTI-PATTERN:
boolean bodySigned =
        coverageResult == null ? true : coverageResult.bodySigned();
~~~

Proper rule: whenever evidence is missing or indeterminate, **block the protected operation**. Likewise, if signer identity has not been bound to partner trust policy, never infer permission from mathematical signature validity.

### 13.4. Unit Tests for Policy Assertions

~~~java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RequiredSoapSecurityPolicyTest {

    private final RequiredSoapSecurityPolicy policy =
            new RequiredSoapSecurityPolicy();

    private VerifiedSoapSecurity validEvidence() {
        return new VerifiedSoapSecurity(
                true, true, true, true,
                true, true, true, "partner-a");
    }

    @Test
    void acceptsEvidenceWithEveryMandatoryCondition() {
        assertDoesNotThrow(
                () -> policy.requireForSubmitOrder(validEvidence()));
    }

    @Test
    void rejectsCompletelyMissingEvidence() {
        assertThrows(SecurityException.class,
                () -> policy.requireForSubmitOrder(null));
    }

    @Test
    void rejectsHeaderNotProcessed() {
        var invalid = new VerifiedSoapSecurity(
                false, true, true, true,
                true, true, true, "partner-a");
        assertThrows(SecurityException.class,
                () -> policy.requireForSubmitOrder(invalid));
    }

    @Test
    void rejectsSignatureThatDoesNotCoverBusinessBody() {
        var invalid = new VerifiedSoapSecurity(
                true, true, true, false,
                true, true, true, "partner-a");
        assertThrows(SecurityException.class,
                () -> policy.requireForSubmitOrder(invalid));
    }

    @Test
    void rejectsMissingReplayValidation() {
        var invalid = new VerifiedSoapSecurity(
                true, true, true, true,
                true, true, false, "partner-a");
        assertThrows(SecurityException.class,
                () -> policy.requireForSubmitOrder(invalid));
    }
}
~~~

**Scope limit:** this tests only **the post-verification policy assertion**—it does not test WSS4J, cryptography, or whether evidence came from the right SOAP nodes. Integration tests in the next section are mandatory so boolean unit tests are never mistaken for real security tests.

## 14. Testing Missing Headers and Bypass Attack Paths

A test suite must prove **two things together**:

1. Requests violating security policy are rejected.
2. Side-effecting business logic **never executes**.

Asserting a SOAP Fault was returned while the business service already wrote to the database is still a severe security bug.

### 14.1. Minimum Negative Test Matrix

| Case | Input | Expectation |
|---|---|---|
| Completely missing header | Valid SOAP Body, no `wsse:Security` | Reject; business calls = 0 |
| Empty header | `<wsse:Security/>` | Reject; business calls = 0 |
| Timestamp only | Has timestamp, no Signature | Reject; business calls = 0 |
| Signature only | Missing required Timestamp | Reject |
| Fake signature | Invalid `SignatureValue` | Reject |
| Untrusted key signature | Mathematically valid signature, cert outside trust policy | Reject |
| Valid signature on wrong element | Minor Header signed, Body unsigned | Reject per coverage |
| Duplicate `wsu:Id` / signed-node confusion | Signed part differs from consumed Body | Reject or blocked by parser/security library |
| Security header for wrong SOAP actor/role | Header not addressed to receiver | Not counted as protected; Reject |
| Spoofed header namespace | Local name "Security" with wrong namespace | Not treated as WS-Security; Reject |
| Expired Timestamp | Created/Expires outside policy | Reject |
| Far-future Timestamp | Created outside clock skew | Reject |
| Exact SOAP message replay | Re-sent with same signature/nonce/request ID | Reject/deduplicate per policy |
| UsernameToken missing required password/nonce | Non-compliant token | Reject |
| SOAP Body altered after signing | Digest mismatch | Reject |
| Header with `mustUnderstand` lacking actions | "Understanding" header is insufficient | Reject |
| Incompatible action order/profile | Differs from WS-SecurityPolicy | Reject |
| Wrong SOAP version | SOAP 1.2 sent to 1.1-only binding | Protocol rejection; business calls = 0 |
| Unprotected URL alias | Protected operation via alternate ingress | Must also reject |
| Fault/error exception branch | Error before or during verification | Never falls back to business logic |
| mTLS only without WS-Security | Trusted client cert | Reject when policy requires message signature |

**Never build signature tests with an empty `ds:Signature` tag and treat "Signature present" as a valid signature.** Construct **real** signed SOAP messages with test certificates/keys and a compatible security stack to exercise meaningful negative cases.

### 14.2. SOAP Request Without a Security Header

Valid SOAP 1.1 Envelope/Body fixture **intentionally missing WS-Security**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <ord:SubmitOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
      <ord:amount>100.00</ord:amount>
    </ord:SubmitOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Expected outcome when `SubmitOrder` is protected:

~~~text
SOAP parser: may parse successfully
Endpoint mapping: may identify SubmitOrder
WS-Security policy: DENIED (required header/actions absent)
Business service: NOT INVOKED
Database/payment/event side effects: NONE
SOAP Fault / HTTP denial: follows contract, no secrets
~~~

**Never break the SOAP Body XML schema to create a negative security test**; doing so gets rejected by the parser/XSD before reaching the security gate and **fails to prove** missing-header enforcement. Keep the Body schema-valid and vary only security state.

### 14.3. Testing with `MockWebServiceClient`

Spring-WS Test provides `MockWebServiceClient` to test endpoint dispatch in the application context. Sketch for a real JAXB/endpoint operation:

~~~java
@SpringBootTest
class MissingSecurityHeaderIntegrationTest {

    @Autowired
    ApplicationContext context;

    @Autowired
    OrderServiceSpy orderServiceSpy; // Project-defined test helper.

    @Test
    void missingSecurityHeaderNeverInvokesBusiness() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        Source body = new StringSource("""
            <ord:SubmitOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-1001</ord:orderId>
              <ord:amount>100.00</ord:amount>
            </ord:SubmitOrderRequest>
            """);

        client.sendRequest(withPayload(body))
              .andExpect(messageContext -> {
                  var response = messageContext.getResponse();
                  assertNotNull(response);
                  assertInstanceOf(SoapMessage.class, response);
                  assertTrue(((SoapMessage) response)
                           .getSoapBody().hasFault());
              });

        assertEquals(0, orderServiceSpy.submitCalls());
    }
}
~~~

This **integration test pattern** requires JUnit, Spring Test, `spring-ws-test` imports, and static import `RequestCreators.withPayload`; `OrderServiceSpy` is a project-instrumented business helper, not a built-in Spring class. Verify `ResponseMatcher` callback APIs in your version; if the parser rejects **before building a SOAP response**, tests may assert an exception/HTTP error instead of `hasFault()`, while **business calls = 0** remains mandatory.

Never substitute a mock endpoint skipping Spring security config for this test. Also, `MockWebServiceClient` does not test HTTPS/mTLS/HTTP gateways; add real HTTP tests too.

### 14.4. Testing Signature Coverage on Real Messages

Build three fixtures using WSS4J/partner tooling in a test environment:

1. **Valid:** Timestamp + Signature covering the exact SOAP Body and mandatory headers.
2. **Valid signature with wrong coverage:** sign an optional Header with a trusted key while omitting the Body.
3. **Tampered Body:** sign validly, then modify `orderId` or `amount` inside the signed Body.

The service must allow only case (1) to reach business logic. Case (2) is essential because it catches "requires signature action only, ignores required signed parts." Case (3) verifies real integrity.

Use **test** certificates/keys, never production private keys, in fixtures. Never equate "cryptographically valid signature" with "signer authorized for every resource."

### 14.5. Testing Over Real HTTPS and All Active Mappings

Beyond mock tests, run integration tests against `MessageDispatcherServlet`, an HTTP sender, and the full Spring application context:

- Send SOAP to real URLs, never calling endpoint methods directly alone.
- Verify responses/Faults and **zero side effects** for headerless requests.
- Exercise all allowed public/gateway/legacy paths; confirm zero unprotected aliases exist.
- Verify HTTPS certificate chains/hostnames/mTLS per policy.
- Confirm SOAP Body/WS-Security versions match the contract.
- Test malformed XML and oversized payloads/MTOM to confirm early rejection before business logic.
- Test both SOAP 1.1 and 1.2 if both are supported.
- Confirm clients also verify signed normal responses and Faults per profile.

**Passing on one URL never proves all URLs/`EndpointMapping` paths are covered.**

## 15. Operational Observability Without Weakening Security

### 15.1. Right Level of Logging

Helpful metadata fields:

~~~text
service=orders
operation=SUBMIT_ORDER
security_state=REJECTED
reason_code=SIGNATURE_REQUIRED
soap_version=1.1
business_invoked=false
~~~

Never log raw `wsse:Security`, UsernameToken passwords/digests, `SignatureValue`, private keys, full SOAP Bodies, MTOM binaries, decrypted content, or excessive certificate details. Exception strings may contain caller-supplied XML; never attach them verbatim as metric labels.

### 15.2. Metrics Needed to Detect Bypasses

| Metric / outcome | Measures |
|---|---|
| `soap_security_missing_header_total` | Requests to protected routes lacking headers |
| `soap_security_validation_failed_total` | Signature/token/timestamp failures by bounded reason code |
| `soap_security_coverage_denied_total` | Signature present yet missing required parts |
| `soap_security_replay_denied_total` | Replays/duplicates rejected per policy |
| `soap_business_invoked_without_security_total` | **Must always be 0** for protected operations |
| `soap_security_unknown_route_total` | SOAP requests failing to map to operation/security config |
| `soap_security_config_error_total` | Crypto, truststore, or provider/interceptor wiring errors |

Metric names are design suggestions, not built-in Spring-WS metrics. Keep cardinality low: operation code, outcome, policy version; avoid arbitrary `SOAPAction`, user IDs, callback URLs, or raw `faultstring` labels.

### 15.3. Startup and Deployment Gates

- Refuse to start a protected service if the WSS4J interceptor or required verification `Crypto` is missing.
- Never fall back to a permissive trust manager when keystore/truststore loading fails.
- Never turn off validation in production because a partner temporarily stopped signing.
- Never let feature flags grant anonymous access to side-effecting operations without change review.
- Alert on spikes in requests missing Security Headers or security fault rates.
- Maintain an inventory of endpoint mappings and test unsigned requests across every entrypoint.
- During signer certificate rotation, test bounded trust overlap rather than "allow-all" during cutover.

### 15.4. Investigating an Incident

When logs show numerous requests missing `wsse:Security`:

1. Confirm requests targeted a protected operation and parsers were not bypassed.
2. Verify requests were rejected **before any business side effects**.
3. Cross-check policy version, mappings, interceptor wiring, and gateway paths.
4. Check whether an upstream client lost its signing interceptor due to config/feature flags.
5. Collect **secret-scrubbed metadata**, avoiding bulk storage of raw payloads/signatures.
6. Refuse "temporary bypasses" unless an approved, tested compensating security control exists.
7. After fixing, re-run missing-header, missing-signature, unsigned-Body, and tampered-message tests.

## 16. Case Study: A New Endpoint Bypasses Mandatory Security Headers

### 16.1. Context

An enterprise ordering system publishes two SOAP operations:

- `GetOrder`: retrieves authorized orders.
- `CancelOrder`: cancels an order with side effects, mandating Timestamp + Signature protecting the SOAP Body.

The application had WSS4J on the main endpoint mapping and a passing signed-request test. Another team added `/soap/legacy-orders` to support an older client, forgetting to attach the security interceptor to the new mapping.

After deployment:

- Signed requests to `/soap/orders` continued succeeding.
- Requests missing `wsse:Security` sent to `/soap/legacy-orders` reached `CancelOrderEndpoint`.
- The business service canceled orders.
- HTTP logs showed normal responses with zero security-denied counters on the legacy route.

**The root cause was not weak RSA/HMAC algorithms.** It was a **coverage gap**: the security verifier never ran on a mandatory path.

### 16.2. False Assumptions

| Assumption | Why it was wrong |
|---|---|
| "A WSS4J bean exists in the Spring context" | Bean existence does not prove it is bound to every mapping |
| "Primary clients always sign SOAP" | Malicious callers or broken clients can omit headers |
| "Valid `SOAPAction` means the request is safe" | Action is routing metadata, not a signature |
| "`mustUnderstand` forces the server to enforce security" | When the header is missing, there is nothing to must-understand |
| "We have mTLS externally" | mTLS does not enforce WS-Security Body signatures |
| "Only legacy clients call that URL" | Without gateway/direct-access controls, attackers can probe it too |
| "We have business authorization so it's enough" | Authorization does not replace integrity/replay guarantees required by the operation |

### 16.3. Containment and Remediation

1. **Stop impact:** block or restrict the legacy route until security policy is properly bound; never disable WSS4J on the main route.
2. **Inventory:** list all URLs/mappings reaching the same business service and their bound beans/chains.
3. **Evidence:** send headerless requests with a valid SOAP Body to every route; inspect business call counters.
4. **Test coverage:** test more than "header exists"—test missing Timestamp, missing Signature, wrong signer, and unsigned Body.
5. **Align policies:** the same operation must enforce identical required actions/coverage across all public entrypoints unless covered by an approved, isolated exception.
6. **Fix config:** wire WSS4J in the right scope and fail closed if trust Crypto is missing or verification fails.
7. **Defense-in-depth:** business services verify principals/authorization and ignore unverified client-declared identities.
8. **Regression:** run across gateways/proxies, SOAP 1.1/1.2, and live endpoint mappings.
9. **Incident response:** audit side effects to identify any requests processed without security per organizational procedure.

### 16.4. Target Behavior After Remediation

~~~mermaid
flowchart TD
    A["SOAP request to any CancelOrder route"] --> P["Protected operation policy"]
    P --> H{"Required security header/actions present and valid?"}
    H -->|No| R["Reject, zero side effects"]
    H -->|Yes| C{"Signature covers exact Body, trusted signer?"}
    C -->|No| R
    C -->|Yes| T{"Timestamp, replay, authorization pass?"}
    T -->|No| R
    T -->|Yes| B["Cancel order strictly under business policy"]
~~~

Sign-off requires both **positive tests** (properly signed requests succeed) and **negative tests** (headerless/unsigned-Body/expired-Timestamp/cross-tenant requests cannot cancel orders).

### 16.5. When Can a Security Exception Be Granted?

Some systems expose a public health endpoint or a legacy route behind an authenticated gateway. An exception is acceptable only when:

- Defined as a **separate, explicit security profile**.
- Isolated from sensitive operations with zero unauthorized business side effects.
- Trust boundaries, certificates, and proxy headers are tightly controlled with no bypass paths.
- Assigned an owner, expiration/migration plan, and audit trail.
- Backed by negative tests proving the exception cannot reach protected operations.

Never write `if (legacyClient) skipValidation()` based on a caller-supplied SOAP Header or `User-Agent`.

## 17. Practice Exercises with Answers

### Exercise 1 — Security Header Completely Missing

A `CancelOrder` endpoint requires a Timestamp and signature. A request lacks `wsse:Security` yet carries a valid SOAP Body. May WSS4J skip validation and let the business service run?

**Answer:** No. Missing headers mean missing mandatory actions. Configuration must fail closed, with tests asserting business call count equals 0. Verify both `skipValidationIfNoHeader` and actual interceptor coverage in your version.

### Exercise 2 — Empty Header with `mustUnderstand=1`

The SOAP Header contains `<wsse:Security soapenv:mustUnderstand="1"/>`. Does that satisfy policy?

**Answer:** No. `mustUnderstand` obligates the SOAP node to process the header per the SOAP processing model; it does not provide a Timestamp, Signature, trust, or signed coverage. Empty headers must fail when policy requires actions.

### Exercise 3 — Valid Signature Signing a Minor Header

A request validly signs `ClientNote` without signing the SOAP Body, while the operation requires Body signing. WSS4J may find the signature cryptographically valid. Should the service accept it?

**Answer:** No. Enforce **required signed parts**, bind to the exact Body consumed by the endpoint, and defend against signed-node confusion. Having a signature action alone is insufficient.

### Exercise 4 — Signed Body with Unsigned WS-Addressing `ReplyTo`

The request Body is signed, while caller-supplied `wsa:ReplyTo` is unsigned and points to an unfamiliar endpoint. Can the server send business responses there?

**Answer:** Not without authorization. When policy mandates signed WS-A headers, the request lacks integrity for `ReplyTo`. Even if signed, destinations still require allowlists scoped by trusted partner/tenant/operation and egress controls.

### Exercise 5 — Expiry Is Not Replay Proof

A Timestamp is valid for 5 minutes, and an attacker replays the exact message in minute one. Does checking `Expires` prevent replay?

**Answer:** No. Enforce replay protection/nonces/MessageID per policy plus business idempotency to stop duplicate side effects.

### Exercise 6 — Can mTLS Replace SOAP Signatures?

A gateway verified the client certificate. Can the endpoint drop the Signature action mandated by the contract?

**Answer:** No. mTLS secures a hop and client transport identity per trust policy; WS-Security signatures protect message parts per policy. Changing profiles requires formal contract approval, never a silent fallback.

### Exercise 7 — Interceptor Missing on One Mapping

The same `SubmitOrderRequest` arrives via `/soap/orders` and `/legacy/orders`. WSS4J is attached only to the first route. What is the single most important test?

**Answer:** Send a **schema-valid Body without a Security Header** to **both routes** and assert rejection with zero business invocations. Also run valid signed, tampered, and unsigned-Body tests on every route.

### Exercise 8 — UsernameToken with Username Only

A `UsernameToken` header contains `Username=partner-a` without the password/nonce required by policy. Can we build principal `partner-a` from the username alone?

**Answer:** No. Provision principals only after WSS4J/token validators verify credentials and replay rules; sender-declared data is never self-authenticating.

### Exercise 9 — Header Targeting the Wrong Role

A `wsse:Security` header targets an intermediary role, while the ultimate receiver requires its own security header. Is counting that intermediary header as protection safe?

**Answer:** No. Follow actor/role semantics and the receiving node's policy; a header targeted elsewhere never satisfies this receiver's mandatory security actions.

### Exercise 10 — SOAP Fault Before Verification

A malformed request or missing required security triggers an early failure; the service tries sending a detailed Fault to an unverified `wsa:FaultTo`. What is the risk?

**Answer:** Data-exfiltration/SSRF risk. Never dispatch outbound traffic to an unauthorized `FaultTo`; handle failures at the appropriate layer and return only approved public error info.

### Exercise 11 — Client Signs Requests Yet Ignores Responses

`WebServiceTemplate` wires WSS4J securement outbound yet never validates inbound signed responses. Does this meet "responses must be signed"?

**Answer:** No. Configure inbound response validation and signed coverage per policy, and test that unsigned/tampered responses are rejected before business code reads them.

### Exercise 12 — Are Boolean Policy Tests Sufficient?

A unit test creates `VerifiedSoapSecurity(true, true, ...)` and asserts the policy passes. Does that prove real SOAP requests are safe?

**Answer:** No. You must test that **real WSS4J** produces evidence after cryptographic/reference/trust validation and clients have no way to forge booleans; add HTTP/SOAP integration tests.

### Exercise 13 — Missing Security When Provider Fails

Due to a broken keystore/trust configuration, the security interceptor fails to initialize. May we temporarily remove it from the chain so the SOAP service stays up?

**Answer:** Not for protected operations. Fail startup or disable protected routes until trust policy works; never fall back to an insecure mode.

### Exercise 14 — SOAP 1.2 and `mustUnderstand`

A test checks only SOAP 1.1's `soapenv:mustUnderstand="1"`. When adding SOAP 1.2, can tests reuse the exact same Envelope namespace?

**Answer:** No. SOAP 1.2 has its own Envelope namespace, processing model, and boolean syntax. Tests must use a version-matching message factory and check action policies and role semantics on the real wire.

## 18. Checklist for Implementing Mandatory, Bypass-Free Security

### 18.1. Policy Definition

- [ ] Every operation explicitly defines whether `wsse:Security` is mandatory.
- [ ] **Required actions** (Timestamp, Signature, UsernameToken, Encryption, etc.) are listed per contract.
- [ ] **Signed parts** are specified precisely: SOAP Body and required SOAP Headers.
- [ ] Encrypted parts/attachments are specified per WS-SecurityPolicy.
- [ ] Trust/certificate/principal mappings and key rotation are governed.
- [ ] Timestamp freshness, nonces/replay, and idempotency exist for side-effecting operations.
- [ ] Request, normal response, modeled Fault, and security/protocol Fault policies are distinguished.
- [ ] Principal authentication and resource authorization are kept separate from XSD validation.

### 18.2. Spring-WS/WSS4J Enforcement

- [ ] Security interceptor initializes cleanly with valid Crypto/trust material.
- [ ] `validateRequest` is enabled for protected requests.
- [ ] Validation is never skipped when the Security Header is absent on protected operations.
- [ ] Empty Security Headers or headers missing required actions are rejected.
- [ ] `mustUnderstand` never replaces signature/token validation.
- [ ] SOAP actor/role and WS-A Header policies exist when intermediaries are present.
- [ ] Exact signed SOAP Body/Headers, ID uniqueness, and signature-wrapping checks are enforced.
- [ ] WSS4J exceptions are never swallowed or turned into anonymous guest fallbacks.
- [ ] Interceptor is wired into **every protected `EndpointMapping`** and ingress channel.
- [ ] Aliases, legacy routes, and JMS adapters cannot bypass business authorization.
- [ ] Zero business side effects happen before security verification and policy pass.
- [ ] No raw XML logging interceptor runs before security and leaks sensitive data.

### 18.3. SOAP Client and Transport

- [ ] Outbound client securement matches WSDL/WS-SecurityPolicy.
- [ ] Inbound client response validation is enabled and tested against unsigned/tampered responses.
- [ ] SOAPAction/WS-Addressing headers are built before signing when required.
- [ ] HTTPS certificate chain/hostname verification and mTLS (if needed) are verified.
- [ ] TLS/mTLS is never treated as replacing mandatory WS-Security signatures.
- [ ] MTOM/attachment integrity, MIME size limits, and memory/streaming bounds are tested.
- [ ] Credentials, certificates/private keys, and signed payloads are never logged.
- [ ] SOAP Fault mapping hides raw exceptions and never dispatches to unauthorized `FaultTo`.

### 18.4. Negative Testing

- [ ] Headerless request with valid Body → rejected, **business calls = 0**.
- [ ] Empty header and Timestamp-only/Signature-only → rejected when missing required actions.
- [ ] Invalid signatures, wrong signers, expired Timestamps, and replays → rejected.
- [ ] Valid signature omitting Body/required Headers → rejected.
- [ ] Duplicate IDs, XML Signature Wrapping, and namespace spoofing → rejected.
- [ ] Security Header targeting wrong actor/role → not accepted as satisfying receiver policy.
- [ ] SOAP 1.1/1.2 and PayloadRoot/SOAPAction/WS-A Action routing are all tested.
- [ ] Every HTTP URL alias and ingress path is tested.
- [ ] Parser/message factory errors never reach business logic or external egress.
- [ ] SOAP Fault/exception paths leak no PII, tokens, or `KeyInfo`.
- [ ] Responses and Faults enforce security per profile; clients verify properly.
- [ ] Tests use **real test-environment signatures/certificates**, not dummy headers.
- [ ] After JDK/Spring-WS/WSS4J upgrades, re-test interceptor wiring and defaults.

### 18.5. Operations and Release

- [ ] CI enforces regression gates for missing-header and unsigned-Body tests.
- [ ] Startup fails closed if WSS4J/Crypto/security policies are unready.
- [ ] Monitoring uses low-cardinality reason codes containing zero raw XML.
- [ ] Alerts trigger on spikes in security failures or unguarded routes.
- [ ] Test evidence proves protected business operations **cannot run without verification**.
- [ ] Key migration/rotation plans and reviewed profile-change workflows exist.
- [ ] Internal diagnostics and audit logs enforce access control, retention, and redaction.
- [ ] Completing documentation is never mistaken for certifying production security readiness.

**Takeaway:** mandatory WS-Security is an **invariant across the entire SOAP processing path**, not an `if (header != null)` condition. With Spring Web Services, use WSS4J to verify tokens/signatures, disable skipping when headers are missing, enforce signed coverage and certificate trust, layer timestamps/replay/authorization, and prove with **negative tests across every endpoint mapping** that zero non-compliant requests reach business execution. SOAP Headers, `mustUnderstand`, TLS, and XSD each serve their own role; none replaces end-to-end WS-Security enforcement.
