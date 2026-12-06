# validationActions, securementActions, and Action Execution Order

## 1. Why Does WS-Security Action Ordering Matter?

In the **SPRING_WEB_SERVICES** module, we build SOAP services contract-first: XSD/WSDL define the XML contract and bindings; JAXB/OXM converts between Java and XML; Spring Web Services provides `@Endpoint`, `WebServiceTemplate`, SOAP Faults, and interceptors. In enterprise integrations, messages also need authentication, integrity, content confidentiality, time-bounded validity, and cross-system interoperability.

WS-Security adds protection structures to the **SOAP Header** and can transform portions of the SOAP Body. In Spring-WS, `Wss4jSecurityInterceptor`, backed by Apache WSS4J, handles both directions:

- **Securement**: builds tokens, timestamps, signatures, or encryption for **outgoing** messages.
- **Validation**: reads, checks, and decrypts security structures in **incoming** messages.

The two properties governing the action set in configuration examples are:

~~~java
interceptor.setSecurementActions("Timestamp Signature");
interceptor.setValidationActions("Timestamp Signature");
~~~

These strings are **space-separated action names**. They are not arbitrary Java method names; each token must be recognized by the active WSS4J/Spring-WS version.

**Core takeaway:** the order within these strings matters. Spring-WS/WSS4J can compare the actual security actions found in an incoming message against `validationActions`, rather than merely checking that "all tokens appear somewhere" as an unordered set. Ordering also affects whether an XML fragment is **signed before encryption** or **encrypted before signing**, which parts are genuinely protected, and whether the partner can decrypt/verify it.

However, never oversimplify this into a rule like "just reverse `securementActions` for `validationActions`." Decryption and signature verification have their own technical dependencies, and `validationActions` is the **expected inbound action list** per the interceptor/version's results and policy. Inspect the SOAP security header and run real interoperability tests, especially when combining `Signature` with `Encrypt`.

### Learning Objectives

After this lesson, you will be able to:

1. Explain `securementActions` and `validationActions` by **message direction**, not fixed client/server business roles.
2. Identify `UsernameToken`, `Timestamp`, `Signature`, `Encrypt`, `NoSecurity`, and version-specific actions.
3. Describe how a WS-Security interceptor secures requests/responses and validates requests/responses.
4. Explain why action ordering can cause a message to be rejected even when all security elements are present.
5. Distinguish **security action order inside one interceptor** from **multiple `ClientInterceptor`/`EndpointInterceptor` ordering**.
6. Identify the components needed for signing and encryption: private keys, public certificates, crypto, password callbacks, certificate trust, and policies.
7. Choose between sign-then-encrypt and encrypt-then-sign based on the concrete security contract.
8. Write positive/negative tests for action order, signature parts, certificates, timestamps, replay, and SOAP Faults.
9. Evaluate version differences across Spring-WS/WSS4J, especially encryption action names and API packages.

## 2. Two Message Directions: Outbound and Inbound

A SOAP service receives requests and sends responses, whereas a SOAP client does the reverse:

~~~mermaid
sequenceDiagram
    participant C as Spring-WS SOAP client
    participant S as Spring-WS SOAP server
    Note over C: Secure request outbound
    C->>S: HTTPS SOAP request + wsse:Security
    Note over S: Validate request inbound
    Note over S: Secure response outbound
    S-->>C: HTTPS SOAP response + wsse:Security
    Note over C: Validate response inbound
~~~

Correspondingly:

| Role | Request | Response |
|---|---|---|
| **SOAP client** | `securementActions` applies when **sending request** | `validationActions` applies when **receiving response** |
| **SOAP server** | `validationActions` applies when **receiving request** | `securementActions` applies when **sending response** |

This is the easiest mental model. **Securement does not mean "server-side"; validation does not mean "client-side."** Both sides may use both properties depending on whether they are sending or receiving a message.

### 2.1. One Direction Can Have a Different Security Policy Than the Other

For example, in one integration:

~~~text
Client -> Server:
    Timestamp + UsernameToken + Signature

Server -> Client:
    Timestamp + Signature
~~~

The server needs:

~~~text
validationActions = "Timestamp UsernameToken Signature"
securementActions = "Timestamp Signature"
~~~

The corresponding client needs:

~~~text
securementActions = "Timestamp UsernameToken Signature"
validationActions = "Timestamp Signature"
~~~

This is a **conceptual table of action expectations**. In real deployments, the strings must match the security processing order produced by WSS4J and published by the partner, and each side needs matching keys/callbacks/parts configuration. Setting the two strings correctly alone is not enough for a working signing policy.

### 2.2. Responses May Not Share the Same Rules as Requests

A server may require signed requests while allowing responses over TLS only; or it may require responses to also be signed, encrypted, and timestamped. That depends on the WSDL/WS-Policy and partner agreement, **never inferred automatically from the fact that requests are signed**.

Do not skip response validation simply because the client trusts "HTTPS already protects the transport" if the contract requires message-level WS-Security signatures.

## 3. What Kind of Interceptor Is Wss4jSecurityInterceptor?

`Wss4jSecurityInterceptor` is the Spring-WS component that handles WS-Security via WSS4J. It sits in the SOAP message processing pipeline and can be attached on:

- **Server**: via Spring-WS endpoint interceptor configuration.
- **Client**: via `WebServiceTemplate#setInterceptors(...)`.

In Spring-WS 4.x lines using WSS4J 2 integration, the common package is:

~~~java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
~~~

Older documentation may reference `org.springframework.ws.soap.security.wss4j` or configurations for WSS4J 1.x / legacy Spring-WS versions. **Never mix imports/packages/APIs across major versions** without verifying actual artifacts.

### 3.1. Spring XML Beans and Java Config Express the Same Idea

Minimal Java Config illustrating the two properties:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class SoapSecurityConfiguration {

    @Bean
    public Wss4jSecurityInterceptor wsSecurity() {
        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

        interceptor.setValidationActions("Timestamp");
        interceptor.setSecurementActions("Timestamp");

        return interceptor;
    }
}
~~~

This configuration only attaches a timestamp outbound and requires a timestamp inbound. It **provides no authentication, signature, or encryption**; never treat it as a complete WS-Security policy for sensitive data.

Equivalent XML bean definition:

~~~xml
<bean id="wsSecurity"
      class="org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor">

    <property name="validationActions" value="Timestamp"/>
    <property name="securementActions" value="Timestamp"/>
</bean>
~~~

When running client/server, you must still register this bean into the **right interceptor chain** and declare supporting libraries/versions.

### 3.2. Configuration Alone Does Not Enforce Security Unless Attached to the Chain

Successfully creating a Spring bean **does not mean** Spring-WS executes the interceptor. A service might define `@Bean Wss4jSecurityInterceptor` without registering it in endpoint interceptors; a client might define the bean while `WebServiceTemplate` uses a different interceptor array.

Test actual outgoing requests to verify `wsse:Security` presence and test that policy-violating requests are rejected. Do not rely on the application context merely starting up.

## 4. What Is the WS-Security Header?

A SOAP message can carry a SOAP Header:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ord="urn:example:orders:v1">

    <soap:Header>
        <wsse:Security soap:mustUnderstand="1">

            <wsu:Timestamp wsu:Id="TS-1">
                <wsu:Created>2026-11-27T02:30:00Z</wsu:Created>
                <wsu:Expires>2026-11-27T02:35:00Z</wsu:Expires>
            </wsu:Timestamp>

            <!-- UsernameToken, Signature, or EncryptedKey
                 depending on action policy and implementation. -->

        </wsse:Security>
    </soap:Header>

    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2048</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

This is **structural illustrative XML**, with no valid signature, key, or encryption. Because the timestamp uses specific dates, do not treat this fixture as valid at arbitrary times; real tests must generate timestamps using a test clock and TTL policy.

### 4.1. Security Header QNames Differ from Business QNames

A SOAP message contains at least three namespace groups:

- SOAP Envelope/Body.
- `wsse:Security` and `wsu:Timestamp`/IDs.
- Business payload `ord:GetOrderRequest` per XSD.

WS-Security does not alter contract-first goals: the payload must still conform to XSD/WSDL, and the Header must conform to the WS-Security profile and security policy.

### 4.2. Reading XML Node Positions Alone Cannot Deduce Action Sequences

The order in which XML nodes appear inside `wsse:Security` can give hints, yet signatures reference nodes via `ds:Reference`, content may be encrypted, and WSS4J can process multiple action results. Never deduce encrypt/sign ordering solely from whether the literal string `<ds:Signature>` appears before or after `<xenc:EncryptedKey>` in a log.

Use WSS4J validation results, policies, and **negative interoperability tests** to verify action order.

## 5. Basic Action Table

From a single message's perspective, common actions include:

| Token | Outbound securement | Inbound validation | What to watch out for |
|---|---|---|---|
| `UsernameToken` | Creates UsernameToken | Validates UsernameToken | Needs callback/credential policy, TLS, and replay guard |
| `Timestamp` | Creates Created/Expires metadata | Validates time validity | Clock skew, TTL; replay needs more than timestamp alone |
| `Signature` | Creates XML Signature | Verifies signature and trust | Private key vs. public certificate, signed parts |
| `Encrypt` | Encrypts XML parts | Decrypts XML parts | Recipient cert vs. private decrypt key, algorithms |
| `UsernameTokenSignature` | Creates UsernameToken and signature per profile | Version/policy-dependent; not equivalent to `UsernameToken + Signature` | Check exact WSS4J/profile rules |
| `NoSecurity` | Applies no SOAP protection for this token | Skips checking corresponding action | Never use to bypass production security |

**Version note:** Spring-WS 4.x documentation still refers to `Encrypt` in `Wss4jSecurityInterceptor`. Starting in Apache WSS4J 2.3, the action name `Encryption` replaces the older `Encrypt` name in some configuration constants. This is an API/configuration difference **you must verify against your exact version**, rather than blindly replacing every `Encrypt` string in a Spring-WS app just because newer WSS4J docs mention `Encryption`.

### 5.1. Securement Creates; Validation Consumes

When securing outbound:

~~~text
Timestamp -> adds time window
Signature -> signs selected XML parts
Encrypt   -> encrypts selected XML parts
~~~

When validating inbound:

~~~text
Timestamp -> verifies time bounds
Signature -> verifies signature
Encrypt   -> decrypts with matching private key
~~~

This is an **action-goal description**, not an assertion of internal operation ordering when a single message is both signed and encrypted. How WSS4J executes decryption/verification depends on the actual layout and sign–encrypt pattern.

### 5.2. Action Names Do Not Fully Describe a Policy

`securementActions="Signature"` by itself does not specify:

- Whether the signature covers the Body, Timestamp, or business headers.
- Which key alias/certificate is used.
- Which signature algorithm/digest algorithm/canonicalization profile applies.
- Whether the partner trusts the certificate chain.
- Whether `wsu:Id` checks and anti-wrapping protections are enforced.

Likewise, `validationActions="Signature"` does not mean a sender may sign with **any** mathematically valid certificate; trust and authorization policies are still required.

## 6. securementActions: Protecting Outgoing Messages

Simple syntax:

~~~java
interceptor.setSecurementActions(
    "Timestamp Signature"
);
~~~

Intent: the outbound message includes Timestamp and Signature as configured. If encryption is also required:

~~~java
interceptor.setSecurementActions(
    "Timestamp Signature Encrypt"
);
~~~

When combining actions, **do not treat this order as a fixed template for every partner**. WSDL/WS-Policy may dictate a different protection order—for instance, sign-before-encrypt versus the reverse. Signed/encrypted parts and key identifiers may also differ.

### 6.1. Securement Does Not Replace Transport Security

WS-Security provides message-level integrity/confidentiality for signed/encrypted XML parts. HTTPS/TLS protects the channel between network hops under the TLS model. Most enterprise systems require **both**.

A digest UsernameToken does not make TLS unnecessary. Nor does a certificate/public key in the SOAP Security Header replace HTTPS certificate trust.

### 6.2. What Happens Without securementActions?

Do not assume an outgoing SOAP message will be signed/encrypted merely because the interceptor bean is registered or `validationActions` is set. If outgoing policy requires a Signature and no outbound securement configuration exists, the message will go out unsigned.

On the server side, this is especially easy to overlook: validating an inbound request successfully **does not automatically sign the outbound response**.

### 6.3. Action Order Can Affect Signed Data

If the Timestamp must be protected against tampering, adding the Timestamp before generating the Signature and **explicitly including the Timestamp element in signature parts** is a common design. Simply putting `Timestamp` and `Signature` in the same string **does not automatically sign** the Timestamp.

When encryption targets the SOAP Body, deciding what gets signed (plaintext body, encrypted XML, wrapper, or headers) depends on policy and chosen sequence.

## 7. validationActions: Conditions for Incoming Messages

A configuration like:

~~~java
interceptor.setValidationActions(
    "Timestamp Signature"
);
~~~

expresses the **expected inbound action profile**. WSS4J checks message security, including action presence/order enforcement per the interceptor mechanism.

Important points:

1. `validationActions` does not mean "sign data for me"; it applies to **received** messages.
2. It does not merely count `ds:Signature` tags in SOAP text; it verifies cryptographic signatures, signed references, and trust policy.
3. If the actual action order differs from what the interceptor expects, the message may be rejected.
4. If an action needs a key/callback that is unconfigured, validation will fail even on syntactically valid XML.
5. A valid signature and trusted certificate still do not prove the sender **is authorized to invoke the operation**; authorization is still required.

### 7.1. Why Not Just Set NoSecurity?

A configuration accepting any SOAP Body without verifying signatures/timestamps nullifies the partner's WS-Security requirements. `NoSecurity` fits only profiles genuinely requiring no message security, such as minimal isolated tests. Never set `NoSecurity` to "turn tests green" when production policy demands signing/encryption.

### 7.2. Validation Order Is Not an Unordered Whitelist

Suppose a partner sends tokens in a different order than `validationActions`. The interceptor may reject even though all token names appear, because **order matters in WSS4J policy enforcement**. Align with partners at the **security action level**, not solely at WSDL payload QNames.

However, when analyzing mixed `Signature`/`Encrypt`, compare **inbound action results** and your exact WSS4J version's configuration. Do not invent a naive manual rule that simply reverses the securement string as a universal formula.

## 8. Order Exists at Multiple Distinct Layers

In a SOAP integration, at least **four distinct orderings** must be separated:

| Ordering | Where configured | Impact |
|---|---|---|
| **Outbound action order** | `securementActions` | Security operations generating the message |
| **Expected inbound action order** | `validationActions` | Criteria WSS4J uses to accept the message |
| **Interceptor chain order** | `WebServiceTemplate.setInterceptors` or server interceptor registry | When headers, logging, validation, and security execute |
| **XML element order** | XSD `xs:sequence` or WS-Security layout | Contract/security XML structure |

Do not confuse these statements:

- "Sign after adding Headers" = interceptor chain order.
- "Sign before encrypting" = securement action/protection order.
- "Timestamp before Signature in the expected list" = validation action order.
- "GetOrderRequest/OrderId appear in sequence" = business XSD order.

A system can get three of these right and fail on the fourth.

### 8.1. Similar Names That Must Never Be Swapped

~~~text
WSDL operation: GetOrder
Request payload QName: {urn:example:orders:v1}GetOrderRequest
WS-Addressing Action: urn:example:orders:action:GetOrder
WS-Security action: Signature
SOAP 1.1 SOAPAction: urn:example:orders:action:GetOrder
~~~

WS-Addressing `Action` and WSS4J action `Signature` are **completely unrelated**. One describes operation/message routing; the other describes security. Never pass `setSecurementActions("GetOrder")` or `SoapActionCallback("Signature")`.

## 9. Spring-WS Server: Validate Request, Secure Response

A typical server:

~~~mermaid
flowchart TD
    A["HTTP SOAP request"] --> B["SOAP message factory"]
    B --> C["Wss4jSecurityInterceptor: validateRequest"]
    C --> D{"Inbound WS-Security valid?"}
    D -->|"No"| X["SOAP security Fault / reject"]
    D -->|"Yes"| E["XSD validation + endpoint dispatch"]
    E --> F["Business @Endpoint"]
    F --> G["SOAP response"]
    G --> H["Wss4jSecurityInterceptor: secureResponse"]
    H --> I["HTTP SOAP response"]
~~~

The flow above depicts logical responsibilities. Exact dispatch/XSD/security ordering depends on framework configuration and the interceptor chain; ensure zero business side effects occur before security validation passes.

### 9.1. Configuring an Asymmetric Server Policy

Example of a server **requiring Timestamp and Signature on inbound requests** while outbound responses also carry Timestamp and Signature per the security contract:

~~~java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

Wss4jSecurityInterceptor serverSecurity =
    new Wss4jSecurityInterceptor();

serverSecurity.setValidationActions(
    "Timestamp Signature"
);

serverSecurity.setSecurementActions(
    "Timestamp Signature"
);

// You MUST also configure:
// - validationSignatureCrypto: client's public trust,
// - securementSignatureCrypto: server's private signing key,
// - key alias/password callbacks,
// - signature parts/algorithms,
// - timestamp TTL/clock skew,
// - WS-Security policy and SOAP endpoints.
~~~

This snippet shows only the action properties and **is insufficient for actual digital signing**. If inbound requests also include UsernameToken, the server may need:

~~~java
serverSecurity.setValidationActions(
    "UsernameToken Timestamp Signature"
);
~~~

plus a callback handler that validates UsernameToken properly.

### 9.2. Registering the Server Interceptor in the Right Place

In a Spring-WS app using `WsConfigurerAdapter` or `WsConfigurer` per supported version, e.g.:

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapEndpointInterceptorsConfig
        implements WsConfigurer {

    private final Wss4jSecurityInterceptor security;

    public SoapEndpointInterceptorsConfig(
            Wss4jSecurityInterceptor security) {
        this.security = security;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(security);
    }
}
~~~

This configuration illustrates **registration only**, and does not replace XSD/WSDL beans, `MessageDispatcherServlet`, crypto, or SOAP Fault policies. If your project uses Spring XML, register the interceptor in the corresponding Spring-WS server config.

## 10. Spring-WS Client: Secure Request, Validate Response

A `WebServiceTemplate` can use the same `Wss4jSecurityInterceptor` class as a client interceptor.

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

Wss4jSecurityInterceptor clientSecurity =
    new Wss4jSecurityInterceptor();

clientSecurity.setSecurementActions(
    "Timestamp Signature"
);

clientSecurity.setValidationActions(
    "Timestamp Signature"
);

WebServiceTemplate template = new WebServiceTemplate();

template.setInterceptors(new ClientInterceptor[] {
    clientSecurity
});

// Also requires JAXB marshaller/unmarshaller,
// SOAP factory, HTTP sender, TLS, and crypto configuration.
~~~

On **outbound requests**, the interceptor builds Timestamp/Signature. On **inbound responses**, it verifies Timestamp/Signature per policy.

### 10.1. Avoid Mixing Up Keys Between Directions

- When client **signs request**: use client's private signing key.
- When client **verifies response**: use server's public certificate/trust material.
- When server **verifies request**: use client's public certificate/trust material.
- When server **signs response**: use server's private signing key.

Never put a partner's private key into a client keystore just "to make validation work"; in a sound design, each party holds only its own private keys.

### 10.2. What If the Client Sends a One-Way Request?

An operation with no business response still requires deciding whether HTTP acknowledgments/transport responses or SOAP Faults undergo WS-Security validation. Do not assume `validationActions` will run if no SOAP response message arrives, and do not treat HTTP 202 as an authenticated SOAP success response.

### 10.3. SOAP Faults May Follow a Different Path

A server may return a SOAP Fault when an inbound signature fails. Clients must handle fault/message-level errors via Spring-WS mechanisms, but never assume every security failure returns a SOAP Fault **signed with the same actions as a normal response**. Behavior depends on policy, failure stage, and Fault-generation capability. Exception handling must separate SOAP Faults, WS-Security validation exceptions, and HTTP/TLS/transport errors.

## 11. UsernameToken and Authentication

`UsernameToken` carries authentication credentials inside `wsse:Security`. The token can use profile-supported password modes alongside a nonce and creation timestamp.

~~~xml
<wsse:UsernameToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="UT-example">
    <wsse:Username>partner-client</wsse:Username>
    <!-- Password/Nonce/Created added per actual profile. -->
</wsse:UsernameToken>
~~~

The XML above is an element illustration, **not a valid credential**.

### 11.1. Send and Receive Actions

Sender:

~~~java
security.setSecurementActions("UsernameToken");
security.setSecurementUsername("partner-client");

// Requires securementPassword or CallbackHandler,
// PasswordType, and nonce/created per WSS4J version.
~~~

Receiver:

~~~java
security.setValidationActions("UsernameToken");

// Requires validationCallbackHandler/validator linked
// to a trusted credential store and replay policy.
~~~

Do not equate the presence of a `UsernameToken` element with authentication: verify credentials, timestamps, nonces, identity source, and authorization for the SOAP operation.

### 11.2. PasswordDigest Does Not Replace TLS

`PasswordDigest` does not encrypt the SOAP Body and does not eliminate the need for HTTPS/TLS. Nonce and Created prevent replay only when the receiver enforces the time window and an appropriate replay cache. An unexpired token does not mean it has not already been used.

### 11.3. UsernameTokenSignature Is Not a Universal Combination

`UsernameTokenSignature` is a distinct action/profile in supporting WSS4J versions. It is not equivalent to `UsernameToken Signature` with X.509 signing. When using this profile, verify key derivation, signature style, Spring-WS adapter support, and partner support.

## 12. Timestamp, TTL, and Replay

`Timestamp` typically carries `wsu:Created` and `wsu:Expires` elements:

~~~xml
<wsu:Timestamp
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    wsu:Id="TS-example">
    <wsu:Created>2026-11-27T02:30:00Z</wsu:Created>
    <wsu:Expires>2026-11-27T02:35:00Z</wsu:Expires>
</wsu:Timestamp>
~~~

This Timestamp uses illustrative dates, not an evergreen fixture. Generate dynamic timestamps with a test clock in tests.

| Configuration | Role |
|---|---|
| `securementActions="Timestamp"` | Sender creates Timestamp |
| `validationActions="Timestamp"` | Receiver requires and validates Timestamp |
| Timestamp TTL/strictness | Acceptable time interval |
| Clock skew | Bounded tolerance for clock drift |
| Signature covering Timestamp | Prevents modifying a signed Timestamp |
| Replay cache | Detects replay within the validity window |

Different Spring-WS/WSS4J releases expose `timestampStrict`, `timeToLive`, `validationTimeToLive`, and `timestampPrecisionInMilliseconds`. Never copy property names or default values across major versions without checking your current artifact's API.

### 12.1. Timestamp Is Not an HTTP Timeout

WS-Security Timestamp expiration is a **message** property evaluated against wall-clock time. HTTP connect/read timeouts or overall deadlines measure how long the **caller** waits. A SOAP request with a valid Timestamp can still time out in transit or processing.

### 12.2. Timestamp Alone Does Not Prevent All Replays

A signed request with an unexpired Timestamp can still be replayed within the permitted window without nonce/message-ID/replay controls. For operations with side effects such as order creation or payments, also enforce a **business idempotency key** and reconciliation.

### 12.3. Having Timestamp + Signature Still Requires Configuring Signature Parts

If the signature covers only the SOAP Body, the Timestamp is not automatically signed simply because it sits in the same `wsse:Security` block. Inspect `securementSignatureParts` and actual `ds:Reference` entries. When Timestamps drive security decisions, policies typically require protecting their integrity.

## 13. Signature: Signing, Verification, and Signed Parts

XML Digital Signature lets the sender sign chosen XML nodes using a **private signing key**. The receiver verifies with the **public certificate** and enforces certificate trust/authorization.

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as SOAP server
    C->>C: Marshal Body, build Timestamp
    C->>C: Sign parts per policy
    C->>S: SOAP request + ds:Signature
    S->>S: Inspect signed references
    S->>S: Verify signature + cert trust
    S->>S: Verify Timestamp and permissions
    S-->>C: Response protected per return policy
~~~

### 13.1. Outbound Signing Configuration

~~~java
security.setSecurementActions(
    "Timestamp Signature"
);

security.setSecurementUsername(
    "client-signing-key-alias"
);

// Requires Crypto holding client's private key,
// key password from secret store, and key identifier.
// security.setSecurementSignatureCrypto(ownSigningCrypto);
~~~

`setSecurementActions("Signature")` alone cannot actually sign without Crypto, private key, alias, and callback password.

### 13.2. Inbound Verification Configuration

~~~java
security.setValidationActions(
    "Timestamp Signature"
);

// Requires Crypto holding partner's public certificates/trust
// and signer identity policy.
// security.setValidationSignatureCrypto(partnerTrustCrypto);
~~~

A signature mathematically valid under an untrusted certificate must still be rejected. Conversely, a certificate present in the truststore does not automatically grant permission for every operation. Check authorization against the verified identity.

### 13.3. Signature Parts Control the Protected Scope

Critical parts can include the SOAP Body, `wsu:Timestamp`, `wsa:To`/`wsa:Action`/`wsa:ReplyTo`, and business Headers affecting logic.

Illustrative value for SOAP 1.1 Body:

~~~java
security.setSecurementSignatureParts(
    "{}{http://schemas.xmlsoap.org/soap/envelope/}Body"
);
~~~

Spring-WS/WSS4J signed-part strings commonly use `{}{namespace}localName` syntax separated by `;`. For example, adding Timestamp and CorrelationId:

~~~text
{}{http://schemas.xmlsoap.org/soap/envelope/}Body;
{}{http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd}Timestamp;
{}{urn:example:common:v1}CorrelationId
~~~

When placing this into a real property, join into **a single string** and verify namespaces, prefix-independent QNames, signature references, and partner profile. SOAP 1.2 uses a different Body namespace than SOAP 1.1.

### 13.4. XML Signature Wrapping Is Not Solved by Action Names Alone

If a receiver verifies one signed node while business code processes a different node with the same local name, XML Signature Wrapping risks arise. Therefore:

- Verify which XML nodes were actually signed.
- Enforce unique IDs, references, and mandatory parts.
- Enforce SOAP Envelope/Body/Header structure and XSD QNames.
- Use an up-to-date WSS4J provider and never bypass validation in the domain pipeline.

`validationActions="Signature"` is insufficient if downstream code trusts data outside the verified portion.

## 14. Encrypt: Outbound Encryption and Inbound Decryption

XML Encryption hides the contents of selected XML parts. It is not transport TLS, though both protect confidentiality at different scopes.

### 14.1. Distinguish Key Directions

| Task | Sender uses | Receiver uses |
|---|---|---|
| Signing | Sender's private signing key | Sender's public signing cert + trust |
| Encryption | Recipient's public encryption cert | Recipient's private decryption key |

Never share private keys across parties just to clear a security-action error. Each application should retain only its own private keys plus approved trust material for partners.

### 14.2. Securement Encrypt

~~~java
security.setSecurementActions("Encrypt");

// Typically requires recipient's public certificate:
// security.setSecurementEncryptionUser("partner-key-alias");
// security.setSecurementEncryptionCrypto(recipientPublicCrypto);
~~~

### 14.3. Validation Encrypt

~~~java
security.setValidationActions("Encrypt");

// Typically requires receiver's private decryption key:
// security.setValidationDecryptionCrypto(ownPrivateCrypto);
// plus unlock callback if required.
~~~

In the **inbound** direction, the `Encrypt` action means validating/decrypting an encrypted incoming message—**not that the receiver encrypts further**.

### 14.4. Content and Element Encryption

`securementEncryptionParts` selects XML Encryption modes, e.g.:

~~~text
{Content}{urn:example:orders:v1}GetOrderResponse
{Element}{urn:example:orders:v1}SensitiveDetails
~~~

- `Content` encrypts the element's inner content.
- `Element` encrypts the whole element.
- Syntax, QNames, and default parts must match your WSS4J/Spring-WS version.

Do not assume encrypting the SOAP Body encrypts all SOAP Headers, security tokens, or attachments. Everything needing protection must be declared explicitly in policy.

### 14.5. Be Careful with the Encrypt/Encryption Rename

Apache WSS4J 2.3+ introduced the action `Encryption`, replacing `Encrypt` from earlier releases in some configuration constants. Spring-WS 4.1.x interceptor documentation still uses `Encrypt`. Do not blindly convert every `Encrypt` config to `Encryption`: verify via tests which exact Spring-WS adapter and WSS4J action parser are running.

## 15. Sign-Before-Encrypt vs. Encrypt-Before-Sign

When a message uses both `Signature` and `Encrypt`, protection ordering is a security design choice.

### 15.1. Sign Then Encrypt

~~~text
Plaintext SOAP parts
    -> create XML Signature over selected parts
    -> encrypt XML parts per policy
    -> send SOAP message
~~~

Depending on the profile, the signature or its targets may sit inside the encrypted portion. The receiver may need to decrypt before discovering content/References and completing signature verification.

### 15.2. Encrypt Then Sign

~~~text
Plaintext SOAP parts
    -> encrypt XML parts
    -> sign ciphertext or related elements
    -> send SOAP message
~~~

The signature protects the post-encryption representation depending on signature targets. Do not assume both profiles protect identical data, or that every receiver supports both.

### 15.3. Questions the Contract/Policy Must Answer

- Does the partner require `SignBeforeEncrypt` or `EncryptBeforeSign`?
- Which Body/Headers must be signed? Which Headers must be encrypted?
- Is plaintext or the encrypted representation signed?
- Which key identifiers, token references, and algorithms are used?
- How do WS-I BSP/WS-Policy specify the layout?
- Do WSS4J inbound action results match `validationActions`?

**There is no universal ordering valid for every partner.** An example like `securementActions="Timestamp Signature Encrypt"` is not a standard for every SOAP service.

### 15.4. Do Not Mechanically Reverse validationActions

Mistake:

~~~text
Outbound securement: "Timestamp Signature Encrypt"
Inbound validation:  "Encrypt Signature Timestamp" // Reversed string
~~~

`validationActions` is the list of **expected inbound security actions**, and Spring-WS checks action order compliance against WSS4J results. Cryptographic processing has its own dependencies. You cannot derive the inbound property by universally calling `reverse()` on the outbound string.

The right approach: have a real sender build messages, a real receiver verify against an agreed policy, inspect **sanitized** WSS4J diagnostics, and confirm the combination of ordering, signed parts, and algorithms via positive/negative tests.

## 16. Distinguish Action Order from Interceptor Chain Order

An HTTP SOAP request may traverse multiple interceptors:

~~~text
WebServiceTemplate request:
  Observation
    -> BusinessHeader / Correlation
      -> Wss4jSecurityInterceptor
        -> HTTPS sender

SOAP response:
  HTTPS sender
    -> Wss4jSecurityInterceptor
      -> BusinessHeader / Correlation
        -> Observation
~~~

This diagram shows a common logical ordering; Fault/exception paths and `afterCompletion` may branch differently if a callback halts processing or throws. Verify against your actual Spring-WS version.

**Two independent settings:**

1. Registering `Wss4jSecurityInterceptor` after the interceptor that adds a SOAP Header ensures the header exists before signing.
2. `securementSignatureParts` must **explicitly name that Header's QName** to ensure it gets signed as required.

Registering interceptors in the right order **does not** automatically add earlier headers to signed parts.

### 16.1. A Business Header Requiring Integrity

Example:

~~~xml
<com:CorrelationId
    xmlns:com="urn:example:common:v1">
    REQ-2048
</com:CorrelationId>
~~~

If the partner requires signing this Header, verify the generated message has a `ds:Reference` covering that exact Header QName with the required `wsu:Id`. Never rely merely on the header appearing inside the same SOAP Envelope as `ds:Signature`.

### 16.2. WS-Addressing Callback/Action Must Also Run at the Right Time

`ActionCallback` can add `wsa:Action`, `wsa:To`, and `wsa:ReplyTo` on outbound requests. If WS-Security policy mandates signing addressing headers, they must already exist when WSS4J creates the Signature.

Never confuse `wsa:Action` (operation routing URI) with the WSS4J `Signature` action. Whenever callback/interceptor order or framework versions change, run interoperability tests to confirm the right parts remain protected.

### 16.3. Avoid Logging or Mutating SOAP XML After Signing

An observability interceptor can break signatures if it rewrites signed Body/Headers, alters IDs, changes namespace declarations, or breaks canonicalization semantics. Prefer sanitized metrics/logs: operation, partner alias, action profile, security outcome, duration, and fault category.

Never log raw UsernameTokens, BinarySecurityTokens, EncryptedKeys, pre-encryption plaintext, private keys, or sensitive Fault Details.

## 17. Managing Crypto, Key Aliases, and Trust Material

`Signature` and `Encrypt` actions require keystores/truststores and callbacks handling passwords/key material.

| Task | Required material |
|---|---|
| Outbound signing | Sender's private signing key and key alias |
| Inbound verification | Sender's public signing certificate/trust |
| Outbound encryption | Recipient's public encryption certificate |
| Inbound decryption | Recipient's private decryption key |
| Outbound UsernameToken | Identity/credentials from secret provider |
| Inbound UsernameToken | Credential validator/identity store/replay policy |

### 17.1. Conceptual Spring-WS Crypto Properties

~~~java
// PSEUDOCODE: Crypto/CallbackHandler objects are
// constructed and managed per Spring-WS/WSS4J version.
//
// security.setSecurementSignatureCrypto(ownSigningCrypto);
// security.setValidationSignatureCrypto(trustedPartnerCrypto);
//
// security.setSecurementEncryptionCrypto(partnerPublicCrypto);
// security.setValidationDecryptionCrypto(ownPrivateDecryptCrypto);
//
// security.setSecurementCallbackHandler(privateKeyPasswordHandler);
// security.setValidationCallbackHandler(tokenOrKeyPasswordHandler);
~~~

These property names correspond to capabilities supported in specific Spring-WS/WSS4J versions; check exact APIs and packages in your dependency before applying.

### 17.2. Signing Keys Need Not Be TLS Keys

A partner may use a different certificate for TLS/mTLS than for signing SOAP messages. The TLS handshake authenticates the peer on the HTTP channel, while `validationSignatureCrypto` verifies message-level Signatures. Never point every config to the same keystore simply because both involve "certificates."

### 17.3. A Trusted Certificate Does Not Equal Permission

Beyond verifying certificate paths, expiry, and algorithms, the system must map the signer identity to a partner account, tenant, and permitted SOAP operations. A valid Signature from Partner A must never grant permission to modify Partner B's data.

### 17.4. Key Rotation and Lifetimes

Your design must account for:

- Two certificate sets coexisting during transition windows.
- Monitoring certificate expiry and rotation schedules.
- Avoiding mutating key aliases across concurrent SOAP calls.
- Verifying trust updates on both cold/warm connections and message-level signatures.
- Never exposing keystores/passwords in config repositories or SOAP Faults.

## 18. Complete Structural XML Server Bean Example

A server receiving requests with `Timestamp Signature` and returning responses also secured with `Timestamp Signature`:

~~~xml
<!-- Fragment; real Crypto and callback beans must be declared. -->
<bean id="ordersWsSecurity"
      class="org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor">

    <property name="validationActions"
              value="Timestamp Signature"/>

    <property name="securementActions"
              value="Timestamp Signature"/>

    <property name="validationSignatureCrypto"
              ref="trustedClientSignerCrypto"/>

    <property name="securementSignatureCrypto"
              ref="serverOwnSigningCrypto"/>

    <property name="securementUsername"
              value="server-signing-key-alias"/>

    <property name="securementCallbackHandler"
              ref="serverSigningPasswordHandler"/>
</bean>
~~~

**This is not a standalone runnable bean configuration:** you must define Crypto from trusted keystores/truststores, password callbacks, SOAP message factory, Spring-WS endpoint interceptor registry, and policy-compliant algorithms/parts. Never put literal private key passwords in XML files.

### 18.1. Asymmetric Bidirectional Configuration

Contract example:

~~~text
Incoming request:
  UsernameToken Timestamp Signature

Outgoing response:
  Timestamp Encrypt
~~~

The server needs distinct pieces:

- Inbound validation callback verifying UsernameToken.
- Inbound signature trust for the client.
- Outbound recipient public cert to encrypt responses.
- Clock skew/TTL and replay controls.
- Fault response rules if inbound authentication or signature fails.

Never force the same action set on both request and response merely to reduce configuration.

### 18.2. Separate Profiles Per Partner

An application that both hosts SOAP endpoints and calls external partners may need:

~~~text
ordersServerSecurity
paymentPartnerClientSecurity
inventoryPartnerClientSecurity
~~~

Each profile has distinct versions, required actions, keystores/truststores, signed/encrypted parts, and fault policies. Never mutate `setSecurementActions(...)` on a singleton interceptor across concurrent threads; that mutates global shared state.

## 19. WS-I BSP, Key Transport, and Algorithms

WS-Security interoperability also depends on profile rules such as the WS-I Basic Security Profile (BSP). A newer Spring-WS/WSS4J release may reject legacy message shapes that older versions accepted by default.

### 19.1. BSP Enforcement

In Spring-WS 4.1.x, `setBspCompliant(boolean)` controls WS-I BSP validation and defaults to `true`. Only consider disabling it when a partner has an approved compatibility justification, threat model, and explicit exception policy.

Never disable BSP or signature validation just to "solve" an action-order mismatch.

### 19.2. RSA PKCS#1 v1.5 and RSA-OAEP

For inbound XML Encryption, Spring-WS 4.1.x provides `setAllowRSA15KeyTransportAlgorithm(boolean)`, documented as defaulting to `false` to avoid accepting RSA PKCS#1 v1.5 key transport unless strictly required for compatibility. Outbound should prefer RSA-OAEP within a profile matching the partner and security baseline.

Never declare an algorithm universally safe in all contexts: evaluate key sizes, digests, canonicalization, XML Encryption version, threat model, and partner support.

### 19.3. Verify Signature and Encryption Algorithms Independently

`validationActions="Signature Encrypt"` does not automatically guarantee SHA-256, RSA-OAEP, or AES-GCM are enforced. Actual algorithms are governed by policy, XML Security Headers, and library settings. Negative tests should check algorithm downgrades, unexpected key identifiers, and disallowed cipher suites against your organizational baseline.

## 20. SOAP 1.1/1.2, Faults, and Contract Versions

Signatures over the SOAP Body depend on the **SOAP Envelope namespace**:

| SOAP version | Body QName namespace |
|---|---|
| SOAP 1.1 | `http://schemas.xmlsoap.org/soap/envelope/` |
| SOAP 1.2 | `http://www.w3.org/2003/05/soap-envelope` |

If `securementSignatureParts` targets the SOAP 1.1 Body while the message factory produces SOAP 1.2, signed parts will fail to match. Do not immediately misdiagnose this as a certificate error.

### 20.1. SOAP Faults Differ from Security Validation Failures

A protocol-valid Fault message can pass through `FaultMessageResolver` and `ClientInterceptor.handleFault`. However, WS-Security errors may arise **before** the business endpoint runs, when a signature is rejected or decryption fails.

In Spring-WS, `WsSecurityValidationException` and `WsSecuritySecurementException` represent validation and securement errors. The framework handles security exceptions through its own path; do not assume every exception maps to the same business Fault, or that every Fault carries the same signature as a normal response.

### 20.2. Never Expose Internal Verification Causes to Clients

When a certificate, private key, callback, or algorithm fails, never return raw stack traces, keystore file paths, aliases, or UsernameToken values to remote callers. Return a binding-compliant SOAP security Fault/HTTP error with a standardized fault code, correlation ID, and safe message.

### 20.3. WS-Security Does Not Replace XSD or Authorization

- **XSD validation**: verifies payload QNames, types, facets, and cardinality.
- **WS-Security**: verifies tokens/signatures/encryption per policy.
- **TLS**: protects the transport channel.
- **Authorization**: decides which identity may execute which operation.
- **Anti-XXE**: restricts XML parsers/external entity resolution.

A message with a valid Signature can still violate an `xs:pattern` or contain unauthorized business values. A schema-valid message is never exempt from WS-Security.

## 21. Reading Security Headers to Diagnose Ordering Errors

When WSS4J rejects a message, analyze systematically:

1. Confirm SOAP version and Content-Type.
2. Confirm server/client registered the interceptor on the **right chain**.
3. Check that inbound `wsse:Security` targets the actor/role being processed.
4. Check action tokens in `validationActions` and the WSS4J adapter version.
5. Compare received action results against expected order; distinguish order mismatches from missing actions.
6. Check timestamp window, nonce, and replay state.
7. Verify signing public certificate trust and allowed identities.
8. Verify signed references cover the right XML elements.
9. If encrypted, check recipient key, key transport, and encrypted parts.
10. Check WSDL/WS-Policy and request/response direction.
11. If debugging samples, capture SOAP samples in a **secure test environment** stripped of secrets.
12. Write a negative regression test reproducing the exact incident before changing config.

Never start by turning off validation or setting `NoSecurity`. Doing so silences failure signals, can break the security contract, and creates production risk.

### 21.1. Distinguishing Ordering Errors from Certificate Errors

| Symptom | Likely cause | What to inspect |
|---|---|---|
| Expected action sequence mismatch | Different order or missing/extra action | `validationActions`, outbound actions, processor results |
| Signature verification failure | Altered Body/Header, canonicalization, wrong key | `ds:Reference`, cert, signature algorithm |
| Certificate trust failure | Unknown/expired cert or untrusted chain | Truststore, partner rotation |
| Decryption failure | Missing right private decrypt key | Alias, Crypto, key transport |
| Timestamp validation failure | Expired/clock skew/future time | UTC, TTL, skew, test clock |
| UsernameToken failure | Wrong password/nonce/callback | Credential store, replay policy |
| Missing `wsse:Security` | No securement or wrong Header role | Sender/interceptor registration |
| SOAPAction mismatch | SOAP binding differs from WS-Security | WSDL, HTTP/SOAP headers |
| XML parser failure | Malformed XML / XXE blocked | XML factory, XML security policy |

## 22. A Minimal Safe Practice Configuration

To **learn action direction and order**, use an isolated test environment, generate test certificates/keystores containing no real secrets, and start with an easily verifiable policy:

~~~text
Request:
  Timestamp + Signature
  Body and Timestamp included in signed parts

Response:
  Timestamp + Signature
  Body and Timestamp included in signed parts

Transport:
  HTTPS test endpoint
  Dedicated test certificate/trust policy
~~~

Progress incrementally:

1. Run SOAP Body without WS-Security in an isolated local test to confirm XSD/WSDL/QNames.
2. Enable `Timestamp` and test request/response clocks.
3. Enable `Signature` with test key pairs.
4. Assert certificate trust and signed references.
5. Intentionally omit Signature to verify the receiver rejects.
6. Intentionally tamper with signed content to verify the receiver rejects.
7. Intentionally alter action order to verify enforcement.
8. Add `Encrypt` only once both sides have decryption/encryption keys and policy.
9. Repeat tests for SOAP Faults, expired timestamps, and response validation.
10. Run interoperability against another SOAP stack, not just two Spring-WS instances.

**Never use test keystores/passwords in staging or production.** The convenience of reusing one key pair on both sides in a sample can hide reversed key directions.

## 23. Testing Security with MockWebServiceClient and MockWebServiceServer

Spring-WS provides two testing utilities serving **two distinct boundaries**:

| Utility | Target |
|---|---|
| `MockWebServiceClient` | SOAP **server** endpoints and endpoint interceptors |
| `MockWebServiceServer` | SOAP **client** `WebServiceTemplate` and client interceptors |

`MockWebServiceClient` verifies that the server rejects invalid security requests without running domain services. `MockWebServiceServer` tests outbound client requests and responses to mocked SOAP responses/Faults.

**Understand the limitation:** checking an XML fixture containing `<wsse:Security>` does not prove cryptographic signature validity. WS-Security tests need messages genuinely signed with fixture keys, verified by a real receiver checking signature/certificate policy, before asserting.

### 23.1. Testing Server Inbound Validation

Test suite should include:

~~~text
Input:
  SOAP Envelope
  + Timestamp
  + Real Signature using test private key
  + Body and Timestamp in signed references

Expected:
  WSS4J validation PASSES
  Endpoint receives exact GetOrderRequest QName
  Business method executes only after security succeeds
~~~

Negative cases:

- Missing Signature.
- Missing Timestamp when expected.
- Expired Timestamp.
- Signature on a Body different from the processed Body.
- Valid signature with an untrusted certificate.
- Token with action order differing from expectations.
- Wrong SOAP Body namespace/signed part.
- Mismatched Header role/actor.

Do not merely assert HTTP status 500: verify the root cause and confirm business operations never ran when security validation failed.

### 23.2. Testing Client Outbound Securement

A client test can:

1. Build `WebServiceTemplate` with JAXB, message factory, and WSS4J ClientInterceptor.
2. Send `GetOrderRequest` through `MockWebServiceServer`.
3. Use matchers checking SOAP Body QName and the presence of Timestamp and Signature.
4. **Important:** use a WSS4J verifier and trusted test certificate to verify the signature and signed references—not just XML tag checks.
5. Return a mock SOAP response signed with the server test private key.
6. Assert client validation succeeds and unmarshals `GetOrderResponse` cleanly.
7. Return a response tampered with after signing; assert client rejects.
8. Return a response with an unknown certificate; assert client rejects.

### 23.3. Testing Order with Two Differently Configured Senders

Pattern:

~~~text
Test sender A:
    securementActions = "Timestamp Signature"

Test receiver:
    validationActions = "Timestamp Signature"

Expected:
    PASS if keys/parts/clock/policy are valid
~~~

Swapping order on sender or receiver in a dedicated test can trigger a mismatch. Exact behavior depends on how your WSS4J version records action results and specific rules. Tests must assert exact exceptions/outcomes rather than assuming XML node order dictates everything.

### 23.4. Testing Combined Encrypt/Sign

For partners requiring both Signature and Encryption, include two test groups:

- **Positive**: matching profile order, targets, algorithms, and key identifiers → receiver decrypts, verifies signature, and runs business logic.
- **Negative**: reversed protection order, altered encrypted parts, tampered signed references, wrong recipient cert, disallowed algorithms → receiver rejects per policy.

When a test fails, classify clearly into `action order`, `signature verification`, `decryption`, or `policy mismatch`; never lump every error under "cannot unmarshal SOAP response."

## 24. Request/Response Direction Test Matrix

| Case | Client request | Server validation | Server response | Client validation | Expected |
|---|---|---|---|---|---|
| A1 | Valid Timestamp + Signature | Same profile | Valid Timestamp + Signature | Same profile | Success |
| A2 | Timestamp only | Requires Timestamp + Signature | Must not emit business response | — | Server rejects |
| A3 | Timestamp + Signature wrong cert | Has Signature yet trust fails | Security fault/error | Separate policy | Server rejects |
| A4 | Valid Timestamp + Signature | PASS | Response missing Signature | Requires Signature | Client rejects |
| A5 | Valid Timestamp + Signature | PASS | Valid Signature yet tampered Body | Requires Signature | Client rejects |
| A6 | Expired Timestamp | Validates TTL | — | — | Server rejects |
| A7 | UsernameToken wrong password | Validates token | — | — | Server rejects |
| A8 | Different action result order | Expects strict order | — | — | Server rejects when policy enforced |
| A9 | Encrypted with wrong recipient cert | Lacks matching decrypt key | — | — | Decryption failure |
| A10 | Signed Body missing signed Timestamp when required | Strict parts policy | — | — | Rejected |
| A11 | SOAP 1.2 message with SOAP 1.1 Body signature parts | Wrong/missing signed target | — | — | Security/contract mismatch |
| A12 | Message has `wsse:Security` lacking required actions | Expected list differs | — | — | Fails action validation |
| A13 | Request SOAP Fault path | Security may fail before endpoint | Fault not necessarily protected like normal response | Dedicated mode | No false success |
| A14 | Valid WS-Security yet XSD-invalid payload | PASS | Validation fault | Per policy | Domain receives no invalid input |

**All rows are test ideas**, not guarantees that WSS4J throws identical exception names/codes across every release. For Fault flows, inspect Fault-level security and failure timing.

## 25. Example: Unit-Asserting Action Direction with Constants

You can unit-test **directional configuration** via a small constants holder instead of scattering strings everywhere:

~~~java
public final class OrdersSecurityActions {

    public static final String REQUEST_OUTBOUND =
        "Timestamp Signature";

    public static final String REQUEST_INBOUND =
        "Timestamp Signature";

    public static final String RESPONSE_OUTBOUND =
        "Timestamp Signature";

    public static final String RESPONSE_INBOUND =
        "Timestamp Signature";

    private OrdersSecurityActions() {}
}
~~~

In a dedicated policy test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class SecurityActionContractTest {

    @Test
    void requestAndResponseProfilesAreExplicit() {
        assertEquals(
            OrdersSecurityActions.REQUEST_OUTBOUND,
            OrdersSecurityActions.REQUEST_INBOUND
        );

        assertEquals(
            OrdersSecurityActions.RESPONSE_OUTBOUND,
            OrdersSecurityActions.RESPONSE_INBOUND
        );
    }
}
~~~

This test only verifies that **two configuration strings remain synchronized as intended**; it does not verify cryptography, runtime action order, or SOAP Headers. Therefore, **never treat it as a security conformance test**. Proving safety requires generating real messages and verifying them with a real implementation, ideally against an independent peer stack.

### 25.1. Do Not Hard-Code Identical Profiles for Both Sides

Some services use a `UsernameToken Timestamp Signature` request profile and a `Timestamp Encrypt` response profile. In that case, the four constants above must differ per contract, and tests should assert **request-outbound ↔ request-inbound** and **response-outbound ↔ response-inbound** alignment.

### 25.2. Never Use an "Always-Pass" Mock Validator

A fake verifier returning true for every `ds:Signature` may help test business flows but must never be used to prove SOAP security. Always include real WSS4J tests using known test keys and negative assertions.

## 26. Interoperability with Non-Java Partners

A .NET/WCF, ESB, or external SOAP stack can share identical WSDL/XSD yet differ in:

- `wsse:Security` layout.
- Key identifiers: issuer serial vs. direct reference.
- Certificate chain and trust requirements.
- Signature algorithm, canonicalization, digest.
- `EncryptedData` Content vs. Element mode.
- Sign-then-encrypt vs. encrypt-then-sign protection order.
- WS-Security Timestamp/Nonce policies.
- SOAP 1.1/1.2 and header actor/role.
- WS-Addressing signed parts.
- WS-I BSP enforcement.
- SOAP Fault representation and response signing.

Never rely solely on **both sides using the same WSS4J version and JAXB classes** as proof of interoperability. An independent peer or standardized fixture suite exposes shared false assumptions.

### 26.1. Security Changes Can Break Clients Even When XSD Is Unchanged

Changes such as:

- Adding `Signature` to `validationActions`.
- Changing action order.
- Adding a Header to signed parts.
- Changing `Encrypt` targets.
- Removing a partner certificate from trust.
- Enabling strict Timestamp checking.
- Changing SOAP bindings/header roles.

can reject existing clients even though `GetOrderRequest` XML conforms to the unchanged XSD. Version and govern WS-Security policies alongside WSDL/XSD contracts.

### 26.2. Migrating the Encrypt/Encryption Action Token Version

During Spring-WS/WSS4J upgrades:

1. Confirm artifact/dependency versions and action constants.
2. Document the partner's published security profile.
3. Verify which action names the adapter's parser recognizes.
4. Inspect outbound SOAP messages on the wire.
5. Test inbound validation against both legacy and new fixtures.
6. Verify unrecognized action configs **fail startup/validation** per policy.
7. Release only after partner conformance tests pass.

Never rename actions blindly in production and wait for SOAP Faults to find out.

## 27. Common Errors and Diagnostic Directions

| Symptom | Likely cause | What to check |
|---|---|---|
| No outbound `wsse:Security` | Interceptor unregistered / `securementActions` empty | Client/server chain, template wiring |
| Inbound missing action | Request lacks Signature/Timestamp | Expected `validationActions` |
| Inbound action order mismatch | Sequence differs per WSS4J results | Partner securement, expected action order |
| Signature breaks after adding logging | Interceptor mutates Body/Headers | Interceptor order, signed references |
| Valid signature rejected by receiver | Trust/allowed signer identity mismatch | Certificates, Crypto, authorization |
| Expired Timestamp | Clocks/TTL/strictness | Clock sync, Created/Expires |
| Replay accepted | Missing nonce/message ID cache | Replay protection and idempotency |
| Cannot decrypt | Wrong recipient cert/private decrypt key | EncryptionUser, decryption Crypto, key ID |
| Message passes yet Header unsigned | Default Signature covers Body only | `securementSignatureParts` |
| SOAP 1.2 fails while SOAP 1.1 passes | Different Body namespace/actor | Message factory, signature parts |
| UsernameToken rejected | Wrong PasswordType/credentials/callback | Credential store, nonce policy |
| Fault response cannot verify | Fault follows a different policy branch | Fault handling, expected response actions |
| Fails only after upgrade | WSS4J action names/BSP/algorithm rules changed | Version matrix, regression tests |
| Setting `NoSecurity` "fixes" the error | Mandatory validation was disabled | Restore policy; diagnose root cause |
| Tag-only tests pass with fake signature | No real crypto validation | WSS4J verifier and negative tests |

### 27.1. Systematic Debugging

When seeing "The security processing failed":

1. Identify whether the error is **outbound securement** or **inbound validation**.
2. Determine whether the request or response failed.
3. Verify exact Spring-WS/WSS4J versions and action names.
4. Confirm expected action order matches the sender's security results.
5. Check cert trust, key aliases, and private-key password callbacks.
6. Check SOAP version, namespaces, and signed/encrypted parts.
7. Check Timestamp TTL/skew, replay, and UsernameToken.
8. Check whether any interceptor mutates XML after signing.
9. Reproduce with fixtures and test keys in an isolated environment.
10. Never disable checks to "work around" security.

## 28. Practice: GetOrder with UsernameToken, Timestamp, Signature, and Encrypt

**Order Client A** calls **Order Server B** over SOAP 1.1 WSDL with XSD namespace `urn:example:orders:v1`.

Contract requirements:

~~~text
Request A -> B:
    UsernameToken Timestamp Signature
    Signed: Body, Timestamp, wsa:Action
    Authentication: account A + signed identity
    TLS: HTTPS

Response B -> A:
    Timestamp Signature Encrypt
    Signed/encrypted targets and protection order
    must be agreed in WS-Security policy
~~~

### Tasks

1. Write down the request/response action lists on **both sides**.
2. Explain why the server uses `validationActions` for requests but `securementActions` for responses.
3. Explain why the client uses `securementActions` for requests but `validationActions` for responses.
4. Generate JAXB bindings/XSD for `GetOrderRequest`/`GetOrderResponse` with exact QNames.
5. Configure the SOAP 1.1 message factory and `WebServiceTemplate`.
6. Configure WSS4J action names, UsernameToken callbacks, and Timestamp policy.
7. Create **two separate test key pairs**: client signing/decryption and server signing/decryption per policy.
8. Register the server interceptor in the endpoint registry and the client interceptor on the template.
9. Populate WS-Addressing Action/To before signing if policy requires signing headers.
10. Configure `securementSignatureParts` covering Body, Timestamp, and Action QName per SOAP/WS-A versions.
11. Configure the partner public encryption certificate and own private decryption key.
12. Test a sign-before-encrypt profile and verify the partner rejects other protection orders.
13. Verify inbound `validationActions` matches real action results without mechanically reversing strings.
14. Run positive request/response tests with valid signed parts and trust.
15. Test missing UsernameToken, Timestamp, or Signature.
16. Test modifying the Body or Action after signing.
17. Test unknown/expired certificates, expired Timestamps, and nonce replays.
18. Test decryption with the wrong private key.
19. Test SOAP 1.2/1.1 binding mismatches and XSD-invalid payloads.
20. Test that SOAP Faults are not misinterpreted as normal JAXB responses.
21. Emit metrics by phase/outcome without logging raw SOAP secrets.
22. Document the Spring-WS × WSS4J × partner policy support matrix.

**Success criteria:** Client and server enforce explicit per-direction action profiles, exact signature/encryption parts, validation rejects tampered or untrusted messages, Faults are handled safely, and regression tests guard every upgrade.

## 29. Pre-Production Checklist for WS-Security Actions

- [ ] Distinguish `securementActions` (outbound) and `validationActions` (inbound).
- [ ] Request and response have distinct profiles rather than assuming symmetry.
- [ ] Actions use exact tokens and ordering per WSS4J/policy.
- [ ] Never automatically reverse the validation action list relative to the securement list.
- [ ] Tests verify action order and action result enforcement.
- [ ] Interceptors are registered on the right template/endpoint chains.
- [ ] Business SOAP Headers are populated **before** signing if they must be signed.
- [ ] Signed parts cover Body, Timestamp, and required WS-A Headers per policy.
- [ ] Encrypted parts select the proper Element/Content mode and QNames.
- [ ] Sign-first vs. encrypt-first matches the partner profile.
- [ ] Securement uses own private signing key and recipient public encryption cert.
- [ ] Validation uses sender public trust and own private decryption key.
- [ ] UsernameToken passwords/callbacks are managed via a secret store, never hard-coded.
- [ ] Timestamp TTL, clock skew, nonce/replay cache, and idempotency are controlled.
- [ ] Certificate rotation, trust chains, and authorization are verified.
- [ ] Neither BSP is disabled nor RSA15 key transport enabled without an exception policy.
- [ ] SOAP 1.1/1.2 Body namespaces and Header roles/actors are accurate.
- [ ] SOAP Faults/security exceptions hide keys, passwords, and stack traces.
- [ ] XSD validation, XML parser hardening, and TLS are not bypassed.
- [ ] Raw SOAP Envelopes, UsernameTokens, EncryptedKeys, and decrypted data are never logged.
- [ ] Crypto-enabled positive and negative integration tests exist.
- [ ] Interoperability tests run against an independent partner/stack where feasible.
- [ ] Monitoring covers Signature, Timestamp, Trust, Decrypt, and action-order failures.
- [ ] Rollback and compatibility plans exist for WSS4J/Spring-WS upgrades.

## 30. Summary and Self-Check Question

- **`securementActions`** defines actions protecting outgoing messages.
- **`validationActions`** defines security actions expected and verified on incoming messages, with WSS4J order enforcement.
- **Client:** secures request, validates response. **Server:** validates request, secures response.
- **Order has multiple layers:** action lists, interceptor chains, XML element order, and sign/encrypt protection order—never conflate them.
- **Action names alone are not enough:** right keys, cert trust, signed/encrypted parts, algorithms, timestamps/replay, and policy determine safety.
- **`Encrypt` vs. `Encryption`** must be verified against your exact Spring-WS/WSS4J version.
- **BSP, TLS, XSD, and XML parser hardening** complement rather than replace WS-Security.
- **SOAP Faults and transport errors** differ from WS-Security validation/securement failures.
- **Real testing requires sample crypto keys and a message verifier**, not merely asserting the presence of a few XML tags.

**Self-check question:** Client A sends `Timestamp Signature Encrypt`, while server B sets `validationActions="Encrypt Signature Timestamp"` thinking validation must reverse the securement order. A request is rejected even though an engineer looking at the SOAP Header sees Timestamp, Signature, and EncryptedKey all present. Explain why you cannot conclude the failure is a missing token, how to inspect inbound action results/order, signed/encrypted parts, keys/trust/algorithms, and design at least five negative tests proving the server accepts only the exact contracted security profile.

## 31. Authoritative References by Version

Examples in this lesson use common Java/Spring-WS APIs from **Spring-WS 4.1.x**, though setters, WSS4J versions, algorithm policies, and extension points can change. Before implementing, cross-check official documentation:

- Spring Web Services Reference, WSS4J security interceptor and `validationActions`/`securementActions` properties: https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/
- Spring Web Services API for `Wss4jSecurityInterceptor` in the 4.0.x line: https://docs.spring.io/spring-ws/docs/4.0.15/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html
- Apache WSS4J, action names and configuration constants: https://ws.apache.org/wss4j/config.html
- Apache WSS4J, guide to action processing mechanics: https://ws.apache.org/wss4j/using.html

When a project pins other versions, prioritize **Javadocs and release notes for the exact pinned dependency**; older docs may use different action names, properties, or packages. Never alter production security policy by extrapolating from examples of a different version.
