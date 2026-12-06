# What Scopes Do Transport Security and Message Security Protect

When developing a **contract-first** SOAP service with **Spring Web Services (Spring-WS)**, the question "if HTTPS is already used, do we still need WS-Security?" cannot be answered with a simple yes or no. **HTTPS/TLS** and **WS-Security** protect information at **different boundaries**. TLS protects a *communication channel* between two TLS termination points; WS-Security uses components such as XML Signature, XML Encryption, and security tokens to protect or prove *designated parts of a SOAP message* according to policy. A system may need both, only one of them, or additional controls depending on the threat model and integration contract.

This lesson belongs to the **WS-Security** chapter of the `SPRING_WEB_SERVICES` module. We will distinguish **transport-layer security** from **message-layer security**, the scope of encryption and signatures, the impact of gateways/reverse proxies, identity via mTLS versus UsernameToken/signing certificates, SOAP Header/Body and attachment policies, Spring-WS/WSS4J integration, SOAP Fault handling, key management, and compatibility testing with XSD/WSDL, JAXB, endpoints, and SOAP clients.

> **Short takeaway to remember:** TLS protects bytes **as they traverse each established connection**; WS-Security can protect SOAP parts **after leaving that connection, up to the designated decryption/verification point**. However, **neither mechanism by itself replaces authorization, XSD validation, XXE prevention, idempotency, resource limits, or protecting data once the application reads it in plaintext**.

## 1. Define the Right Security Questions Before Choosing a Technology

An enterprise SOAP architecture needs to distinguish at least six goals:

| Goal | Question to answer | Commonly associated solution |
| --- | --- | --- |
| **Confidentiality in transit** | Can a network observer read the SOAP bytes? | TLS; WS-Security Encryption if protection across intermediaries is needed |
| **Integrity in transit** | Can bytes be modified on the same connection? | TLS integrity; XML Signature for signed SOAP parts |
| **Peer/channel authentication** | Which server is the client connecting to? Which client certificate is the server receiving? | TLS server authentication, mTLS |
| **SOAP principal authentication** | Who is the sender of the message content/credentials that the service trusts? | WS-Security tokens, signatures; principal mapping and trust policy |
| **Business authorization** | Does that principal have permission to access the specific operation, tenant, and resource? | Application authorization, domain policy |
| **Resilience and auditing** | How are timeouts/replays handled? Can status be queried and correct processing proven? | Timestamp/nonce/replay cache, business idempotency, transaction/outbox, audit |

Do not conflate **confidentiality** and **integrity**: a SOAP message that is *signed but not encrypted* can still be read; a message that is *encrypted without an appropriate signature/source authentication* does not by itself prove who created the content.

### Distinguishing "Key Holder" from "Authorized Principal"

A certificate presented by a partner over mTLS may indicate that the peer on the current connection possesses the corresponding private key and is trusted by policy. That **does not automatically prove** the organization/account is allowed to view order `42` or modify tenant `B` data. Authentication is an input to authorization decisions, not blanket permission.

## 2. The Boundary of TLS: Protecting **a Single Connection Hop**

TLS protects bytes in transit between **two TLS endpoints**. For an HTTPS SOAP request, a simple model is:

```mermaid
flowchart LR
    C["Spring-WS client"] <-->|"HTTPS/TLS"| S["Spring-WS server"]
    S --> D["Business service / DB"]
```

When the client verifies the server certificate and the TLS connection is established securely, TLS provides:

1. **Byte confidentiality on that hop** against passive network eavesdroppers.
2. **Channel data integrity** and protocol-level tampering detection.
3. **Server authentication** if the client properly verifies the certificate chain, hostname, and trust policy.
4. **Client authentication** if mTLS is enabled and the server verifies the client certificate against trust policy.

TLS does **not** automatically provide:

- XML signatures that persist independently of the connection for a third party to verify the message later.
- SOAP Body encryption once a TLS endpoint has received and decrypted the bytes.
- Authentication of all HTTP headers from earlier hops before crossing a gateway.
- XSD validation, SOAPAction and QName checks, or authorization by order/tenant.
- Confidentiality of data in logs, queues, disk, memory, or databases after the application decrypts it.
- Guaranteeing single business execution when a client retries after a read timeout.

**Important:** TLS is often described as "end-to-end" in a direct client ↔ server architecture. However, if a gateway terminates TLS in the middle, **the two TLS endpoints are the client and the gateway**, not the client and the SOAP application behind the gateway.

## 3. Real-World Model: TLS Termination at an API Gateway

A system often has multiple hops:

```mermaid
flowchart LR
    A["Partner SOAP client"] <-->|"TLS #1"| B["Public API Gateway"]
    B <-->|"TLS #2 or mTLS"| C["Internal proxy/service mesh"]
    C <-->|"TLS #3 or mTLS"| D["Spring-WS service"]
    D --> E["Business database"]
```

At every node that terminates TLS, SOAP bytes may exist **in plaintext** in that component's memory. If the gateway inspects payloads, writes logs, or forwards to an unprotected destination, TLS #1 does not prevent these risks.

| Location | How far does TLS protect? | Remaining risks |
| --- | --- | --- |
| Client → Gateway | TLS #1 channel | Gateway sees the SOAP message after decryption |
| Gateway → Service | TLS #2 channel, if configured | Proxies/users with privileges at both TLS endpoints can handle plaintext |
| Service → DB | Separate DB TLS, if enabled | DB access permissions and stored data are a separate boundary |
| Gateway log/queue | No longer inside TLS #1 channel | Message may be stored/read/modified according to middleware permissions |
| SOAP message with XML Encryption | Elements encrypted for the recipient's key | Unencrypted headers/elements can still leak; the recipient still has plaintext after decryption |

It may be necessary to **re-encrypt every hop** and use internal mTLS even when WS-Security is used. Concluding that "internal HTTP needs no protection because message encryption is present" is unsafe: **HTTP metadata, unencrypted SOAP parts, traffic patterns, and transport credentials** can still be exposed.

### Which Gateway Is a Trusted Endpoint?

You must explicitly design:

- Is the gateway allowed to **read the Body** to validate schemas, inspect content, and prevent abuse?
- Should the gateway only **route based on HTTP metadata** without seeing sensitive data in the Body?
- Is the gateway allowed to **re-sign or modify SOAP Headers**, or must it preserve end-to-end signatures?
- Who holds the **decryption private key** and who is permitted to read plaintext?
- Does the gateway perform **mTLS client authentication** and propagate internal identity to the service via a trusted mechanism?

If the service accepts `X-Authenticated-User` from the gateway, the gateway must strip/overwrite any matching header sent by the public client, and the gateway → service path must be authenticated/protected. Otherwise, an attacker can inject an HTTP header with that same name.

## 4. HTTPS, mTLS, and Certificates at the Transport Layer

### 4.1. Standard HTTPS: Server Authenticates to Client

An HTTP SOAP client using `https://orders.example/ws` must verify:

- The hostname in the URI matches the certificate's Subject Alternative Name.
- The certificate chain leads to a CA/trust anchor trusted by policy.
- The certificate has not expired and is not rejected by status/revocation checks applied by the system.
- The TLS version/cipher suite meets current requirements.
- Any proxy/TLS inspection, if present, is an **intentional trust boundary**, not a bypassed exception.

**Do not disable hostname verification or use "trust all certificates"** to make production tests pass. Doing so destroys your ability to know whether you are sending tokens and data to the right server.

### 4.2. mTLS: Both Sides Can Authenticate the Peer

With **mutual TLS**, the client also presents a certificate and proves possession of the private key during the TLS handshake. The server/gateway validates the certificate and maps peer identity according to policy.

```text
SOAP client                                        TLS server/gateway
-----------                                        ------------------
Validate server certificate + hostname  <-------- Server certificate
Client certificate / key proof           --------> Validate client certificate
Encrypted channel established          <========> Protected application data
```

However, when mTLS **terminates at the gateway**, the Spring-WS application behind it **does not directly see the same TLS peer certificate** unless a securely designed identity propagation mechanism is in place. Do not use a raw `X-Client-Cert` from the Internet as proof; the gateway must validate it, strip forged inputs, and forward the result over a trusted channel.

### 4.3. How Does mTLS Differ from SOAP Signatures?

| Property | mTLS | XML Signature in WS-Security |
| --- | --- | --- |
| Proof is bound to | TLS peer/session and matching certificate | The SOAP nodes signed by the corresponding key |
| Verification usually occurs at | TLS endpoint/gateway | WS-Security processor/recipient of the message |
| Protection when message is stored in a queue | **No**, after TLS termination | Signature can still be verified if bytes/nodes are preserved per rules |
| Use across multiple hops | Each hop has its own trust/session | Can preserve signature across middleware that does not alter signed parts |
| Content encryption | TLS encrypts bytes on the channel | Signature **does not encrypt**; separate XML Encryption is needed |
| Bound to operation/tenant | Requires separate authorization | Still requires separate authorization and appropriate signed scope |

mTLS and XML Signature may share **the same organizational PKI**, but certificate/key usage, rotation, private key policies, and trust levels must be separated by purpose. Do not assume a certificate valid for TLS is also permitted to sign SOAP messages.

## 5. WS-Security: Security Bound to the **SOAP Message**

**WS-Security** provides a security extension framework in the SOAP Header using standards such as XML Signature, XML Encryption, and security tokens. Common elements include:

| Component | Function | Limitations to remember |
| --- | --- | --- |
| `wsse:Security` | Holds security metadata/structures of the SOAP message | Header presence **does not prove authentication** |
| `wsu:Timestamp` | Creation/expiration timestamps per profile | Not enough to prevent replay without appropriate policy/cache |
| UsernameToken | Authentication based on username/secret or token profile | Must check credentials, proof form, transport protection, and replay |
| BinarySecurityToken/X.509 | Carries a certificate or key-related token | An attached certificate by itself **is not a trust anchor** |
| `ds:Signature` | Signature over declared XML references | Protects **only the parts actually signed and verified** |
| `xenc:EncryptedData` | Encrypts designated XML content | Does not hide parts left in plaintext |
| `wsse:SecurityTokenReference` | References token/key material | Needs protection against spoofing, duplicate IDs, and wrapping |
| Security policy / WS-Policy | Specifies algorithms, parts to sign/encrypt, tokens | Must be **enforced**, not just documented |

Common namespaces:

```text
WS-Security secext:
http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd

WS-Security utility:
http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd

XML Signature:
http://www.w3.org/2000/09/xmldsig#

XML Encryption:
http://www.w3.org/2001/04/xmlenc#
```

WSS, WS-SecurityPolicy, and WS-Addressing profiles have different **versions**. Do not mix namespaces or token profiles arbitrarily; client and server must agree on the WSDL/WS-Policy/integration specification.

### WS-Security Is Not "HTTPS One More Time"

TLS protects byte records in a channel; WS-Security operates on **XML message content and security assertions**, for example when a sender signs a SOAP Body and sends the message through a queue/gateway so the final recipient can still verify the Body signature. To achieve that, intermediaries must not modify signed parts in a way that invalidates the signature, and the policy must specify who signs, who verifies, and which parts are signed.

## 6. Signatures, Encryption, and Tokens Solve Different Problems

### 6.1. Signing Without Encrypting

If a client signs the Body and sends it over HTTP without TLS, an eavesdropper can still read the Body. A signature only allows the recipient to verify **integrity and origin according to key/policy**.

```text
Plaintext SOAP Body
  + ds:Signature referencing Body
= Body integrity can be verified, confidentiality is NOT protected.
```

In practice, you should still protect the channel with HTTPS even when using XML Signature, to reduce metadata/header leakage, prevent downgrade/credential leakage, and satisfy secure operations.

### 6.2. Encrypting Without Verifying the Sender

XML Encryption allows encrypting specific elements so only the holder of the corresponding decryption key can read them. However, **merely being able to decrypt successfully does not automatically establish sender identity or prove the sender is authorized to invoke the operation**. An appropriate origin/integrity policy is needed, combining TLS, signatures, tokens, and application logic.

### 6.3. Authentication Tokens Do Not Replace Signatures

UsernameToken can support authentication depending on the profile, but it does not inherently prove that the SOAP Body was not altered by an intermediary **after the token was created/checked**. When a contract requires message-level integrity, **signed parts** must be verified. With password-based tokens, TLS and proper secret handling are required; never send plaintext credentials over an unprotected environment.

### 6.4. Signing and Encrypting Together

A policy may require both **Signature** and **Encryption**. Whether to sign-then-encrypt or encrypt-then-sign and how references are represented depend on the profile, interoperability, and security design. Do not guess the order or alter the order after signing; use a supported WS-Security implementation and test against the partner.

**Note:** XML Signature does not by itself provide legal *non-repudiation*. That also requires private key governance, organizational/subject identification, evidence policies, and applicable regulations.

## 7. Comparison Table of Protection Scopes

| Criterion | HTTPS/TLS | mTLS | WS-Security Signature | WS-Security Encryption |
| --- | --- | --- | --- | --- |
| Prevents eavesdropping on connection | **Yes**, inside TLS channel | **Yes**, via TLS | **No**, unless encrypted | **Yes**, for encrypted parts |
| Detects byte tampering on connection | **Yes** | **Yes** | Not a channel property | Does not replace channel integrity |
| Server transport authentication | Yes, if cert/hostname verified | Yes | Not server TLS authentication by itself | No |
| Client transport authentication | Not by default | **Yes**, when verifying client certificate | Can prove signer under suitable policy, not mTLS identity | Does not prove sender by itself |
| Content verification after TLS termination | **No**, once TLS channel terminates | **No**, from prior session alone | **Yes** for signed XML references, if preserved/verified properly | Recipient decrypts protected parts with key |
| Unprotected SOAP parts | Does not distinguish parts inside channel | Does not distinguish parts inside channel | **Not protected by signature** | **Remain plaintext** |
| Tenant/operation authorization | No | No | Not automatic | No |
| Prevents XML parser DoS/XXE | No | No | No | No |
| Guarantees SOAP message delivered once | No | No | No | No |
| Protects decrypted data inside application | No | No | No | No |

**Interpret carefully:** XML Encryption is a cryptographic mechanism protecting encrypted content, but the application still needs integrity, trust, and contract validation design; the table does not imply that encrypting an element alone solves all cryptographic/identity requirements.

### Protection Scope Depends on **the Exact Termination Point**

For example, suppose a gateway holds the recipient's private key and **decrypts XML at the gateway**. In that case, XML Encryption **is no longer confidential from the gateway**, even if it is re-encrypted before forwarding. "Message-level security" does not automatically mean "only the final application can read it" if the key has been provisioned to an intermediary.

## 8. Which **XML Parts** Does WS-Security Protect?

A SOAP Envelope may look like:

```text
soap:Envelope
  soap:Header
    wsa:To
    wsa:Action
    wsa:ReplyTo
    ctx:TenantId
    wsse:Security
      wsu:Timestamp
      ds:Signature
  soap:Body wsu:Id="body-..."
    ord:CreateOrderRequest
      ord:requestKey
      ord:amount
```

If the signature only references `#body-...`, the fields inside the Body (and properly referenced) may be protected, whereas `wsa:ReplyTo` or `ctx:TenantId` **are not necessarily signed**.

A message with a "valid" signature can still be dangerous if:

- The endpoint uses a **different Body** than the one signed.
- The security interceptor only verifies a subset while the application trusts the entire Header.
- `wsa:Action` is unsigned, yet the server relies on it for critical operation decisions.
- `ctx:TenantId` is modified in transit while authorization trusts it as an authenticated claim.
- Client-supplied attachments **are not covered by the signed/encrypted scope**.
- Nodes with duplicate IDs or similar namespaces create **ambiguity** between the signed node and the processed node.

### XML Signature Wrapping

**XML Signature Wrapping** is a class of attacks where the security processor verifies one node while the business processor reads **another node** with altered content. Defense is not just checking `signatureValid == true`:

1. Use a maintained WS-Security/XML Signature implementation that validates IDs, references, and SOAP structure.
2. Enforce a policy requiring **specific signed parts**, not merely "at least one valid signature."
3. Ensure **the node read by the endpoint** is the node verified by policy.
4. Reject duplicate IDs/Bodies or ambiguous structures violating standards/profiles.
5. Do not use XPath matching by local name ignoring namespaces, or restructure SOAP after verification in ways that break node identity binding.
6. Test scenarios with multiple similar nodes where the signed reference differs from the node processed by the application.

**QNames** must be compared by both namespace URI and local name. Different prefixes do not mean different node identities; identical local names in different namespaces are not the same contract element.

## 9. Example SOAP Header Containing WS-Security (Structural Sample)

The following snippet helps identify Header/Body placement; it is **not a valid signed SOAP message**. Certificate, digest, and signature values are omitted; do not copy and send to production.

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ds="http://www.w3.org/2000/09/xmldsig#"
    xmlns:ord="https://example.com/orders/v1">
  <soap:Header>
    <wsse:Security>
      <wsu:Timestamp wsu:Id="ts-1">
        <wsu:Created>2026-01-01T10:00:00Z</wsu:Created>
        <wsu:Expires>2026-01-01T10:05:00Z</wsu:Expires>
      </wsu:Timestamp>
      <!-- Real ds:Signature and KeyInfo must be generated by WSS4J,
           including ds:Reference, DigestValue, SignatureValue
           matching the algorithms and policy. Never place secrets in XML. -->
    </wsse:Security>
  </soap:Header>
  <soap:Body wsu:Id="body-1">
    <ord:GetOrderRequest>
      <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

The Timestamp shown is a **static historical example** and cannot be used to send current messages. Real messages must have their Timestamp/nonce/signature generated by the library within a valid window; never reuse a signed Envelope after expiration.

### Why Is `ds:Reference` the Focal Point?

In XML Signature, references identify **the signed data** (via URI, transforms, and digest). Seeing `<ds:Signature>` is not enough: you must verify the signature **and** verify that **required nodes appear in the list of protected references** per policy.

A valid signature over the Timestamp that **does not sign the Body** does not satisfy a policy requiring Body signing. Likewise, if policy requires signing `wsa:Action`, signing only the Body is insufficient.

## 10. XML Encryption Can Preserve Confidentiality Through Intermediaries, But Not for "Everything"

Application model:

```mermaid
flowchart LR
    A["SOAP client builds payload"] --> B["Sign/encrypt parts for final service"]
    B --> C["API Gateway / broker"]
    C --> D["Spring-WS recipient"]
    D --> E["Verify policy + decrypt"]
    E --> F["JAXB / business processing"]
    C -. "Sees only plaintext parts and metadata" .-> G["Cannot read encrypted parts without private key"]
```

If the client encrypts `ord:PaymentDetails` with **the recipient's public key**, a gateway lacking the recipient's private key cannot read that element. However, the gateway can still observe:

- HTTP method/URI/host, payload size, and timing.
- Unencrypted SOAP Envelope/Header/Body parts.
- `wsa:To`, `wsa:Action`, or routing headers left in plaintext if designed that way by policy.
- MIME part metadata or unencrypted attachments.

If the gateway must inspect the XML of `PaymentDetails` for routing/business policy decisions, end-to-end encryption **may conflict with the gateway's role**. Do not "temporarily decrypt at the gateway" while still claiming only the final recipient can see the data.

**Rule:** Clearly define **security recipients** and **intermediaries**. If a message traverses multiple nodes, what each node can read/modify/log must be documented in the architecture/security policy.

## 11. WSDL, XSD, and WS-SecurityPolicy: Three Distinct Contract Layers

In a contract-first Spring-WS system:

- **XSD** defines the XML structure of payloads, such as `GetOrderRequest`, `GetOrderResponse`, and business Fault details.
- **WSDL** defines operations, input/output/fault messages, bindings, SOAPAction, and endpoint addresses.
- **WS-SecurityPolicy/WS-Policy**, if used, describes security assertions such as tokens, signed parts, encrypted parts, and algorithms per profile.

```mermaid
flowchart TD
    A["XSD: payload shape"] --> D["Deployed SOAP contract"]
    B["WSDL: operation/binding/port"] --> D
    C["WS-SecurityPolicy / security agreement"] --> D
    D --> E["Client must marshal/send/sign/encrypt properly"]
    D --> F["Server must parse/validate/verify/authorize properly"]
```

A WSDL with an HTTPS `soap:address` **does not prove**:

1. That the server is verifying client certificates (mTLS).
2. That the SOAP Body is signed and verified.
3. That `wsa:Action` or `ctx:TenantId` is covered by the signature.
4. That XML Encryption is enabled.
5. That keystores/truststores match the right partner.
6. That the client retries safely and the server prevents duplicate processing.

Those requirements must be implemented and tested. A WS-Policy file that exists but **is not enforced** at runtime creates no security guarantee.

### Example XSD Input to Distinguish Validation from Security

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">
  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:positiveInteger"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

A request with `orderId=42` may be **schema-valid** while the caller is unauthorized to read order 42; conversely, a message with a valid signature could still contain `orderId=-1` if policy does not validate XSD. These two steps must be designed independently.

## 12. Boundaries Between Authentication, Authorization, and Business Semantics

Suppose the security processor verifies a certificate and maps it to principal `partner-A`, while the SOAP Header contains `ctx:TenantId=tenant-B`.

```mermaid
flowchart TD
    A["TLS/mTLS or WS-Security token/signature"] --> B{"Verify credential & signed scope?"}
    B -->|"No"| C["Reject authentication/integrity"]
    B -->|"Yes"| D["VerifiedPrincipal = partner-A"]
    D --> E["Request targets tenant-B / order 42"]
    E --> F{"Does policy allow partner-A to read order 42?"}
    F -->|"No"| G["Access-denied Fault"]
    F -->|"Yes"| H["Business validation + scope-constrained query"]
    H --> I["Response XSD + outbound WS-Security"]
```

**Do not use mTLS or signature verification results to skip authorization.** Partner A holding a valid private key still must not read B's data unless granted permission.

A self-asserted SOAP Header from the client such as `ctx:Role=ADMIN` **is not a trusted role**. Even if the Header is signed by the partner, the server must still check whether the signer is allowed to **assert that role**. A signature proves the value was not altered by someone without the key; it does not prove the claim is permitted by policy.

### Separate Four Types of Objects

| Object | Trust source | Purpose |
| --- | --- | --- |
| `RawSoapHeader` | External sender; untrusted | Hints/routing metadata; must be validated |
| `VerifiedPrincipal` | Authentication result inside trust boundary | Identity used for policy evaluation |
| `AuthorizedRequest` | Server-created after authorization | Permitted operation/tenant/resource |
| `DomainCommand` | Server-created after business validation | Business execution and side-effect control |

**JAXB unmarshalling does not turn a RawSoapHeader into a VerifiedPrincipal.** Java models and annotations only describe how to read data, not grant permissions.

## 13. Spring-WS: Which Component Enforces Security at Each Layer?

A Spring-WS deployment may use the following components:

| Component | Which layer's security? | What to configure/verify |
| --- | --- | --- |
| `MessageDispatcherServlet` | HTTP → SOAP dispatch | Request limits, endpoint routing, and servlet/filter integration |
| HTTP container, gateway, or HTTP client | **TLS/mTLS transport** | SSL context, certificate trust, hostname verification, client cert, proxy |
| `WebServiceMessageSender` | Client-side transport | HTTPS sender, timeouts, connection pool, TLS settings |
| `WebServiceMessageFactory` | SOAP message parse/serialize | SOAP version, parser security, and XML limits |
| `Wss4jSecurityInterceptor` (where supported) | **WS-Security message-level** | Inbound validation, outbound securement, Crypto/trust, tokens, signed parts |
| `PayloadValidatingInterceptor` | XSD payload validation | Correct schema version and actually registered |
| `EndpointInterceptor` | Cross-cutting request/response/Fault | Does not become a security validator merely by name |
| `@Endpoint` and application service | Authorization, domain invariants | Verified principal, tenant/resource permissions |
| `EndpointExceptionResolver` | SOAP Fault | No leaked stack traces/secrets and protocol-compliant fault codes |

**Important:** Do not use `@PayloadRoot` or `@SoapAction` as proof of authentication. They map operations; authorization requires an independent principal and policy.

### Does Having a WS-Security Header Mean It Is Secure?

No. To say the server verified a signature, at minimum you must confirm:

1. `Wss4jSecurityInterceptor` or the security processor is actually registered and **runs before business logic**.
2. Policy requires appropriate actions, such as signature and timestamp.
3. The trust store/crypto used to verify the partner matches the permitted allowlist.
4. It checks the *required signed parts*, not just any signature.
5. The decrypted plaintext and the node used by the endpoint match the verified node.
6. No alternative endpoint mapping/transport route bypasses the interceptor.

Having a WSS4J bean in the `ApplicationContext` **is not enough**. Write tests calling the actual SOAP endpoint and asserting that requests with missing/invalid security **do not trigger the business service**.

## 14. Spring-WS Inbound Example: Verifying Timestamp and Signature

Spring-WS provides integration with Apache WSS4J in compatible versions. Below is a **reference pattern for the `wss4j2` package line**; verify package names, action strings, and Crypto APIs against your project's actual dependencies when implementing:

```java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class InboundSoapSecurityConfig {

    @Bean
    public Wss4jSecurityInterceptor inboundSecurity(
            Crypto partnerVerificationCrypto) {

        Wss4jSecurityInterceptor interceptor =
                new Wss4jSecurityInterceptor();

        // Require Timestamp and XML Signature validation.
        interceptor.setValidationActions("Timestamp Signature");

        // Crypto/trust configuration MUST be managed reliably.
        interceptor.setValidationSignatureCrypto(
                partnerVerificationCrypto);

        return interceptor;
    }
}
```

`partnerVerificationCrypto` is a **separately prepared bean** built from governed trust material and certificate policy. This lesson does not hard-code passwords, private keys, or secret paths. This code **does not** by itself prove the X.509 subject is authorized for a tenant and **does not fully specify a signed-parts policy**; that must be configured and verified according to WS-SecurityPolicy and actual version capabilities.

Register the interceptor in the endpoint chain:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class OrdersWsConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor inboundSecurity;

    public OrdersWsConfiguration(
            Wss4jSecurityInterceptor inboundSecurity) {
        this.inboundSecurity = inboundSecurity;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(inboundSecurity);
    }
}
```

**Read the scope of this example carefully:**

- The sample assumes the server uses annotation-based Spring-WS configuration and a compatible `Wss4jSecurityInterceptor` bean.
- If the project uses a different Spring-WS/Jakarta/WSS4J branch, cross-check the API; do not mix legacy `wss4j` packages with newer `wss4j2` without updating dependencies.
- Setting `ValidationActions` alone does not replace a policy verifying **mandatory signed references**. The Body, Timestamp, and critical headers must be protected per contract and verified at runtime.
- The ordering of **WS-Security, schema validation, and application authorization** must suit encrypted/signed messages. Do not copy a single order blindly across every profile.
- SOAP parsing errors occurring **before endpoint mapping** may bypass interceptors. The initial parser must still be hardened.
- WS-Security validation **does not choose business operations**, check entitlements, or prevent duplicate transactions.

### What If the Same Server Serves Multiple Partners?

A service may receive messages from two partners with different certificates. Trust policy must verify:

- The certificate/chain belongs to an **authorized partner**, not "any certificate from an overly broad CA."
- The certificate is used for the **intended signing/authentication purpose**, without blindly trusting every key.
- Certificate/token → verified partner identity mapping is independent of any sender-declared `PartnerId` Header.
- Operation/tenant/resource permissions match the verified identity.

If two endpoints require **different policies**, configure/map them explicitly so one endpoint does not inadvertently accept another endpoint's weaker policy.

## 15. Spring-WS Outbound: Client Must Send WS-Security Matching the Contract

When a SOAP client needs to sign requests, `Wss4jSecurityInterceptor` can be used outbound as a client interceptor. Code pattern (with packages/APIs matching your project version):

```java
import org.apache.wss4j.common.crypto.Crypto;
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Bean
public Wss4jSecurityInterceptor outboundSecurity(
        Crypto clientSigningCrypto,
        ClientSigningSettings settings) {

    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();

    // Timestamp/Signature is illustrative; actual profiles
    // also specify signed parts, algorithm suites, and tokens.
    interceptor.setSecurementActions("Timestamp Signature");
    interceptor.setSecurementSignatureCrypto(clientSigningCrypto);
    interceptor.setSecurementUsername(settings.keyAlias());
    interceptor.setSecurementPassword(settings.keyPassword());

    return interceptor;
}
```

`ClientSigningSettings` is a **user-defined application configuration type**; `keyAlias` and `keyPassword` must come from secret management/keystore policy rather than source code or logs. Note that actual API details and how WSS4J selects private keys/certificates may vary by version.

Attach the outbound interceptor to the template:

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

@Bean
public WebServiceTemplate ordersSoapTemplate(
        Jaxb2Marshaller ordersMarshaller,
        Wss4jSecurityInterceptor outboundSecurity) {

    WebServiceTemplate template = new WebServiceTemplate();
    template.setDefaultUri("https://orders.partner.example/ws");
    template.setMarshaller(ordersMarshaller);
    template.setUnmarshaller(ordersMarshaller);
    template.setInterceptors(
            new ClientInterceptor[] { outboundSecurity });
    return template;
}
```

The `Jaxb2Marshaller` and `Wss4jSecurityInterceptor` types here assume matching imports; these are **configuration fragments** and do not define the full message sender, TLS trust, schema validation, error handling, or dependency setup.

**Do not reuse the same security interceptor instance for both server inbound and client outbound just because the class is the same.** Each direction has distinct actions, trust, keys, roles, and lifecycles; separate configuration cleanly by direction/partner.

### Clients Often Need Both TLS and WS-Security

A `marshalSendAndReceive` call typically involves:

1. Selecting the HTTPS endpoint URI matching `soap:address`/routing policy.
2. TLS: verifying the server host/certificate, presenting a client certificate if mTLS is required.
3. JAXB: serializing the request element per XSD.
4. SOAPAction/WS-Addressing: attaching action/reply-to headers per WSDL/profile.
5. WS-Security: signing/encrypting the proper Body/Headers, tokens, and timestamps per policy.
6. Parsing/verifying the response and SOAP Fault per inbound security policy.
7. Checking the response QName/XSD before consuming the business result.

**Do not protect only the request and forget the response.** A policy may require the **server to sign responses or SOAP Faults**, or encrypt data returned to the client. Verify both directions with tests.

## 16. SOAP Client TLS Configuration Belongs to Transport, Not SOAP Headers

A `WebServiceTemplate` can use `HttpUrlConnectionMessageSender` or a compatible Apache HttpClient-based HTTP sender. These components govern HTTPS connections, proxies, timeouts, and pooling.

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

WebServiceTemplate template = new WebServiceTemplate();
HttpUrlConnectionMessageSender sender =
        new HttpUrlConnectionMessageSender();

sender.setConnectionTimeout(3_000);
sender.setReadTimeout(10_000);

template.setMessageSender(sender);
template.setDefaultUri("https://orders.partner.example/ws");
```

This is only a **transport fragment**. `HttpUrlConnectionMessageSender` may rely on JVM/environment TLS settings; in multi-partner applications, isolating truststores/mTLS certificates per endpoint typically requires an HTTP client/SSL context configured explicitly using the APIs supported by your version.

Checklist to verify:

- Which truststore is used to verify the server certificate?
- Are hostname verification and proper SNI enabled?
- Does the client need an mTLS certificate? Which key alias is chosen, and how is the private key protected?
- Does a proxy terminate TLS or intercept certificates?
- If two destinations require different credentials, could a shared template/sender send the wrong credential to another destination?
- Do connection/read/pool-lease timeouts align with SLOs and budgets?
- Could automatic redirects send the SOAP Body/credentials to a hostname outside the allowlist?

**Never hard-code secrets in JVM arguments, source code, or public `application.yml` files.** Use a secret-management mechanism suited to your deployment environment and restrict private key read permissions.

## 17. PKI Design: Which Key/Certificate Is for What?

When TLS/mTLS and WS-Security coexist, multiple keys/certificates may be involved:

| Key/certificate | Who holds the private key? | Purpose | Trusting party |
| --- | --- | --- | --- |
| TLS server identity | Gateway/server TLS endpoint | Proves HTTPS endpoint identity | SOAP client/HTTP client |
| TLS client identity | SOAP client | mTLS client authentication | Gateway/server TLS endpoint |
| Client WS-Security signing key | Authorized SOAP sender | Signs Body/Header per policy | SOAP recipient WS-Security processor |
| Server WS-Security encryption recipient key | SOAP recipient | Decrypts message parts encrypted for it | SOAP sender needing the right public key/cert |
| Server WS-Security signing key | SOAP responder | Signs responses/Faults per policy | SOAP client |
| Client WS-Security encryption recipient key | SOAP client | Decrypts server responses if contract requires | SOAP server using the right public key |

In deployment, CA infrastructure or keystores may be shared, but **do not default to using one private key for every purpose**. Follow key usage, extended key usage, trust boundaries, certificate pinning (if required by policy), HSM/KMS, and rotation procedures.

### Common Operational Mistakes

- Client trusts server certificates with trust-all, losing hostname validation.
- Service accepts any certificate from a broad CA without mapping specific partners.
- SOAP signing private key is copied to a gateway just for gateway "debugging," breaking confidentiality boundaries.
- Stale recipient certificate configuration prevents the server from decrypting requests after certificate rotation.
- Responses are signed with a different alias/certificate than the one the client trusts.
- Incomplete certificate chains loaded or wrong key usage selected.
- Adding a new certificate without maintaining an overlap window while partners migrate.
- Keystore passwords/private keys appearing in exceptions, application logs, or Fault details.

### Safe Rotation Procedure

1. Inventory certificates, key aliases, owners, environments, purposes, and expiration deadlines.
2. Publish **public certificate/trust updates** to partners before switching live keys.
3. Maintain an **overlap window** trusting both old and new certificates per policy and system capability.
4. Test signature verification, encryption/decryption, outbound responses, and SOAP Faults in staging.
5. Cut over signing/encryption to the new key on the mutually agreed schedule.
6. Revoke/retire the old key on time, monitor rejections/expirations, and keep an incident rollback/recovery plan.
7. If a private key is compromised, execute appropriate incident response; rotating certificates does not retroactively protect previously exposed messages.

**TLS certificate rotation and WS-Security signing/encryption rotation can follow different schedules.** Do not assume replacing a TLS certificate updates all message-security profiles.

## 18. Replay Protection, Timestamps, Nonces, and Idempotency Are Different

TLS protects the session, yet **does not stop a legitimate client from sending the same SOAP operation twice**. WS-Security can enforce Timestamp/nonce/replay-cache policies within a time window. However, **security-layer replay prevention** differs from **business idempotency**.

```text
Attempt 1:
  TLS session: S1
  WS-Security timestamp/nonce: T1/N1
  WS-Addressing MessageID: M1
  Business idempotency key: K

Attempt 2 after timeout:
  TLS session: S2 (or reused connection)
  WS-Security timestamp/nonce: T2/N2
  WS-Addressing MessageID: M2
  Business idempotency key: K
```

A legitimate retry may require a new message with a fresh timestamp, nonce, MessageID, and signature, whereas **business key K must remain unchanged** so the server recognizes the same intent and avoids creating duplicate orders or double charges.

| Mechanism | Purpose | What must NOT be inferred |
| --- | --- | --- |
| TLS | Protects bytes/channel, authenticates TLS peer | Does not deduplicate business requests |
| WS-Security Timestamp | Bounds token/message validity window per profile | Does not guarantee persisted business outcomes |
| Nonce/replay cache | Detects credential/message replay within scope/window | Does not replace DB idempotency |
| `wsa:MessageID` | Correlates SOAP messages | Does not inherently guarantee exactly-once processing |
| Business idempotency key | Identifies the same business intent | Does not replace authentication/signatures |
| Unique constraint/atomic claim | Prevents concurrent duplicates at DB level | Does not automatically prevent double charges at external providers |

**A validly signed message can still be replayed.** A signature proves integrity under a key, not that this is the first time the payload has been processed. Security replay caches and business deduplication have different lifecycles and states.

## 19. XML Parsers, XSD, and Resource Limits Must Still Be Hardened

WS-Security does not make the **initial XML parser** safe against XXE or entity expansion. A SOAP message must be parsed before many WS-Security rules run; if the parser permits external entities, exploitation can happen **before the security interceptor executes**.

Control groups:

- Disable/block **DTDs, external entities, and external schema/stylesheet access** for untrusted XML sources using a fail-closed parser policy.
- Limit byte size, nesting depth, node counts, text length, MIME part counts, and attachment sizes.
- Configure the parser at the **very first message factory/JAXP provider** reading input, not only in a DOM helper inside an endpoint.
- Use `PayloadValidatingInterceptor` or equivalent schema validation to check the SOAP Body against the XSD matching the published WSDL version.
- Do not load arbitrary XSDs from client-supplied `xsi:schemaLocation`; use controlled schema/trust resolvers.
- Be cautious when validators/logging consume forward-only `StreamSource`/`StAXSource`, which can cause the endpoint to hit EOF or affect signed nodes.
- If using MTOM, attachments have their own lifecycle and signature/encryption scope; Body XSD validation does not prove binary attachments are protected or safe.

**A signed message does not prove XML is XSD-valid.** Nor does encrypted XML become trustworthy upon decryption: it must still be validated and checked against policy.

### Should You Decrypt Before Validating?

If the payload portion the validator needs to read is encrypted, plaintext must be obtained through a framework-verified mechanism prior to schema validation. However, **the order of decryption, signature verification, transforms, and validation** depends on the agreed signing/encryption profile. Do not invent a fixed sequence and treat all SOAP messages as equivalent.

## 20. SOAP Headers, Intermediaries, and Information Exposure Scope

SOAP headers used for routing may need to remain in plaintext for the gateway. For example:

- `wsa:To`: logical target endpoint.
- `wsa:Action` or HTTP `SOAPAction`: operation/action.
- `wsa:ReplyTo`: asynchronous response destination.
- `ctx:TenantHint`: caller-provided tenant hint.
- `wsse:Security`: verification/certificate/token information in various forms.

If a header is used for **security decisions**, you must know:

1. Is that header included in signed parts?
2. Which principal signed it, and is that principal authorized to assert that value?
3. Can the gateway rewrite the header? If so, who re-signs/re-verifies it and under what policy?
4. Are there duplicate headers or headers targeting different actors/roles?
5. Has the backend **actually executed** the security interceptor/mustUnderstand processor?

Never treat `wsa:ReplyTo` as a URL to which the server can send data or Faults on any arbitrary host: that creates **SSRF and data-exfiltration** risks. Enforce an allowlist/registered callbacks + egress policy, validate recipients, and inspect redirects. **Even a signed ReplyTo does not make the URL safe**, because it could be an intentional request that is **unauthorized**.

### When Intermediaries Modify XML

XML Signature relies on specific transforms/canonicalization, and not every XML rewrite preserves signatures. A gateway altering namespaces/IDs, reserializing incorrectly, or editing signed Headers/Bodies can cause signature verification to fail. Before enabling "SOAP rewrite," identify signed parts and test both sides.

If a gateway must modify a **signed part**, there must be an **explicit trust transformation protocol**, such as authorizing the gateway as a security recipient to verify and then re-sign the message under the gateway's own identity per policy. At that point, **origin and trust boundaries have changed**; you can no longer claim the original client's end-to-end signature remains intact.

## 21. Distinguishing Transport Errors, XML Contract Errors, and Security Faults

When a SOAP call fails, the client needs to know whether it failed **before or after SOAP processing**:

| Failure | Where detected | Is there a SOAP Fault to read? | Action to take |
| --- | --- | --- | --- |
| Invalid TLS certificate/hostname | TLS handshake | Usually **no** | Fix trust/host; never disable validation |
| Client mTLS rejected | Gateway/TLS endpoint | Usually **no** | Fix identity/certificate/ACL |
| Gateway HTTP 401/403/407 | HTTP/proxy | Not necessarily | Check transport authentication |
| Malformed XML/DTD rejected | SOAP parser | May fail to build Fault | Block early at parser, inspect XML |
| Wrong SOAP Envelope version | SOAP processing | Possibly `VersionMismatch` | Fix SOAP version/Content-Type |
| Invalid XSD payload | Schema validator | Possibly `Client/Sender` | Fix payload per contract |
| Invalid WS-Security signature/timestamp | WSS4J/WS-Security | Possibly security Fault | Check trust/keys/policy; avoid leaking secrets |
| Valid token but lacks order permission | Authorization | Business/access-denied Fault | Fix permissions or request, not signature |
| Response violates XSD | Outbound serializer/validator | Server error | Fix server model/schema |
| Timeout after server commit | Transport/response path | **Neither Fault nor success received** | Idempotency/status reconciliation |

SOAP 1.1 uses `Client/Server`; SOAP 1.2 uses `Sender/Receiver`; `MustUnderstand` and `VersionMismatch` carry specific protocol semantics. WS-Security profiles may define dedicated Faults/details/subcodes. **Do not include internal key aliases, keystore paths, stack traces, tokens, or exact private-key details in SOAP Faults.**

If policy requires signing Fault responses, test that **Faults produced by exception resolvers or security interceptors** are handled properly. Errors occurring before the server has sufficient security context or message-building capability might not produce a signed SOAP Fault.

## 22. Common Architectures and Appropriate Choices

| Architecture | Mandatory protections to consider | Limits to verify |
| --- | --- | --- |
| Direct Client ↔ Server over HTTPS | TLS verification, authentication/authorization, parser/XSD security | Does compliance require message signatures/encryption? |
| Partner ↔ Gateway ↔ Service | Per-hop TLS, gateway identity, internal mTLS/policy | Gateway sees plaintext; Header trust/forwarding |
| SOAP via broker/store-and-forward | Transport protection per hop + WS-Security if cross-queue origin/confidentiality needed | Recipient keys, signed parts, queue access, replay |
| Multiple SOAP intermediaries | Role/target-scoped WS-Security and hop security | Which node can read/modify which parts? |
| Financial/PII transfers | TLS, message-level encryption/signature per requirement, redaction, strict authorization | Do not store raw messages/secrets in logs |
| Order-creation/payment operations | Multi-layer security + business idempotency | Timeouts/retries can cause double charges even with valid TLS/signatures |
| Partner supports only SOAP 1.1 without WS-Security | HTTPS/mTLS + application credentials/policy if contract allows | Do not claim compliance with WS-Security signature requirements |

### When Might TLS Alone Be Sufficient?

If the client connects directly to a single server, no intermediary needs to store/read and protect content separately, and contracts/partners/compliance policies **do not mandate message-level signatures/encryption**, then TLS with strong authentication/authorization and XML hardening may suffice for that threat model.

### When Is WS-Security Especially Valuable?

When SOAP messages traverse **multiple hops or store-and-forward paths** and the recipient must verify **origin/integrity of XML parts** independently of the TLS session, or when **selected parts must be encrypted for the final recipient** so intermediaries cannot read them.

**However, WS-Security should not be turned on by default for every SOAP API.** It adds key management, interoperability, canonicalization, CPU, and configuration risks. Base the decision on policy and real threats, not "more signatures are always safer."

## 23. Performance: Costs and Risks of Message-Level Security

WS-Security can increase:

- CPU usage for canonicalizing/verifying XML Signatures and encrypting/decrypting.
- Memory footprint when materializing XML, retaining signed nodes, attachments, or caching payloads.
- Message size due to `wsse:Security`, certificates/tokens, signature values, and encrypted blocks.
- Latency from certificate processing, trust lookups, and cryptographic operations.
- Operational complexity when logging/tracing/correlation must redact sensitive fields.
- Compatibility risk when client and server use different algorithms, canonicalization, or signed-parts policies.

Metrics to measure:

1. p50/p95/p99 SOAP processing times before/after WS-Security.
2. CPU/heap/GC under concurrent load and large message sizes.
3. Verification failure rates by error category without logging private material.
4. Performance with many signed references and MTOM attachments.
5. Runtime cost of certificate trust/revocation checks.
6. Error rates during certificate rotation, clock skew, or key alias changes.

**Do not raise XML payload limits infinitely just "to fit signatures."** Byte/depth/attachment limits must still be enforced before the parser consumes resources. If caching signed XML for re-reading, evaluate memory amplification.

## 24. Testing Strategy: Proving the Exact Boundaries

A thorough test plan requires at least four layers:

| Test layer | Tool/approach | What it proves |
| --- | --- | --- |
| TLS configuration unit tests | HTTP client/TLS test endpoint | Certificate trust, hostname verification, mTLS rejection |
| Spring-WS endpoint | `MockWebServiceClient` + endpoint/interceptor chain | WS-Security validation runs; business logic is skipped on rejection |
| Spring-WS client | `MockWebServiceServer` + outbound client interceptors | Request/Header/action/payload built properly; responses/Faults handled properly |
| Real integration | HTTPS gateway/proxy + test keystores/certs + real SOAP stack | TLS termination, cross-hop message signing/encryption, signed parts, Faults |
| XML security regression | Malformed XML/duplicate ID/wrapping, large payload/attachment | Parser limits, rejection of ambiguous signing, no external resource access |
| Business authorization | Verified test principal + tenant/order fixtures | No unauthorized read/write despite valid signature |
| Resilience | Timeout after commit/retry, replay | No duplicate side effects; security and idempotency coordinate |

**Mock tests may bypass TLS or HTTP gateways**, so certificate/hostname/redirect behavior cannot be verified using `MockWebServiceClient` alone.

### Using Test Certificates Safely

- Generate and exchange **test certificates** and test keys only in isolated environments.
- Never commit production private keys into repositories or test fixtures.
- Include test cases for expired certificates, wrong trust roots, wrong aliases, and certificate rotation overlap.
- Compare actual wire requests/responses against the agreed security profile.
- When testing WS-Security with Timestamps, avoid hard-coded stale timestamps that cause flaky failures; use a controlled clock/test helper.
- Run signature wrapping/XXE tests against test servers isolated from internal/production access.

## 25. Matrix of 44 Transport and Message Security Test Cases

| Case | Scenario | What to verify |
| --- | --- | --- |
| S01 | HTTPS connection with valid hostname/certificate | TLS server auth succeeds |
| S02 | HTTPS certificate signed by untrusted CA | Client rejects; trust-all is not enabled |
| S03 | HTTPS certificate from trusted CA with wrong hostname | Hostname verification rejects |
| S04 | TLS protocol/cipher disallowed by policy | Handshake fails safely |
| S05 | mTLS client sends no certificate | Gateway/server rejects per policy |
| S06 | Valid mTLS client cert not authorized for partner | Mapping/authorization rejects |
| S07 | Valid client cert at gateway with spoofed client identity header | Gateway strips/overwrites header; service ignores spoofed input |
| S08 | TLS terminates at gateway; internal hop uses plaintext HTTP | Architecture test flags gap/policy violation |
| S09 | Gateway re-encrypts TLS to Spring-WS service | Internal hop identity/trust configured properly |
| S10 | HTTPS client sends SOAP 1.2 to SOAP 1.1-only endpoint | Fault/protocol mismatch; not confused with certificate errors |
| S11 | Schema-valid SOAP Body without wsse:Security when policy requires it | Endpoint does not execute business logic |
| S12 | wsse:Security present without required signature | Security validation rejects |
| S13 | Valid signature on Timestamp but Body unsigned | Signed-parts policy must reject |
| S14 | Valid signature on Body, tenant Header tampered | TenantId is not treated as signed/authorized |
| S15 | Signature references a node different from the Body read by the app | XML Signature Wrapping prevented |
| S16 | Two elements share the same wsu:Id | Ambiguity/duplicate ID rejected |
| S17 | SOAPAction or wsa:Action outside signed scope used for authorization | Security design/test rejects inferred privilege |
| S18 | Different XML namespace prefixes with identical QName | Parser/validator handles QNames properly |
| S19 | Signature created by untrusted certificate | Signature trust validation rejects |
| S20 | Valid certificate with wrong key usage/policy | Cannot be used to sign/authenticate out of scope |
| S21 | Expired Timestamp | Rejected per policy |
| S22 | Timestamp too far in the future | Rejected per clock-skew policy |
| S23 | Exact SOAP message replayed within cache window | Replay detection triggers per policy |
| S24 | Fresh retry with new timestamp/nonce and same business key | Security accepts if valid; business does not duplicate |
| S25 | Tampered Signature/DigestValue | Verification rejects; business logic does not run |
| S26 | XML Encryption using matching recipient key | Recipient decrypts designated parts |
| S27 | XML Encryption using wrong recipient certificate | Decryption fails safely |
| S28 | Body encrypted while sensitive Header left unencrypted | Test catches out-of-scope plaintext leak |
| S29 | Gateway lacks decryption key | Cannot read encrypted parts |
| S30 | Gateway holds private key and decrypts early | Architecture records gateway as security endpoint |
| S31 | Encryption without appropriate sender authentication | Policy does not treat origin as verified |
| S32 | Signature only without encryption, transmitted in plaintext | Test proves message-level confidentiality is not guaranteed |
| S33 | SOAP Body contains DTD/external entity | Initial parser rejects without file/network access |
| S34 | Very large SOAP payload or deeply nested/many XML nodes | Resource limits/timeouts/concurrency controls enforce |
| S35 | MTOM attachment unsigned despite policy requirement | Security profile rejects |
| S36 | Signed XML Body rewritten by proxy | Signature fails or policy transformation is verified |
| S37 | Unsigned SOAP response when profile requires signing | Client rejects/enforces outbound policy |
| S38 | SOAP Fault containing tokens, private paths, or stack traces | Response does not leak sensitive data |
| S39 | Properly signed request where principal lacks order permission | Authorization rejects before business query |
| S40 | Callback `wsa:ReplyTo` pointing to internal host | SSRF blocked and credentials not forwarded |
| S41 | Certificate rotation trusting both old and new keys during overlap | Interoperability preserved; expired keys rejected on schedule |
| S42 | Gateway returns HTTP 401/403 before SOAP parser | Client classifies HTTP/transport error without demanding SOAP Fault |
| S43 | Server commits then client read times out | Idempotency/reconciliation prevents duplicate on retry |
| S44 | Java and .NET clients generated from real WSDL/policy | SOAPAction, signature/encryption, tokens/Faults interoperate |

**Cases S13–S16, S26–S32, S35–S37, and S39** are especially valuable because they force teams to verify **the exact protection scope** instead of merely asserting `hasSignature=true` or `HTTPS=200`.

Tests must assert that **the application performs no side effects** when security/authorization requirements fail. Checking only that a SOAP Fault is returned is insufficient if the failure occurred after mutating the database.

## 26. Diagnosing by Symptom and Boundary

| Symptom | Suspected boundary | How to investigate |
| --- | --- | --- |
| TLS handshake failure | Transport TLS | Hostname, trust anchor, client certificate, cipher/proxy |
| Gateway mTLS PASSES but service lacks principal | Gateway → service | Identity propagation mechanism and internal trust |
| SOAP Fault `InvalidSecurity` or equivalent | WS-Security | Signature/UsernameToken/Timestamp/trust/policy |
| Signature present yet Body unprotected | Signed-parts policy | Check reference URIs and actual target node |
| Body signed properly yet endpoint processes fake node | XML Signature Wrapping | Duplicate IDs, DOM references, node identity |
| SOAP request encrypted yet gateway sees plaintext | Key ownership/termination | Who holds the private key and where decryption occurs |
| Schema-valid payload rejected for permissions | Authorization | Principal, tenant/resource mapping |
| SOAP response fails to unmarshal after decryption | Contract/marshalling | Namespace, SOAP version, schema/JAXB classes |
| Fails only during cert rotation | PKI lifecycle | Alias, trust overlap, cache, certificate chain |
| Security interceptor does not run | Spring-WS registration/routing | Bean chain, endpoint mapping, early parse errors |
| HTTP 502 HTML parsed as SOAP Fault | Gateway/transport | HTTP status, Content-Type, SOAP Envelope |
| Old message rejected on retry | Timestamp/replay cache | Generate new message/signature; keep business idempotency key |
| Fails only under high load with SOAP signing | Crypto/DOM/memory | CPU, heap, GC, message size, connection pool |
| Spoofed HTTP tenant header alters permissions | Gateway/header trust | Stripping/rewriting and principal policy |
| Response signature fails after proxy rewrite | Outbound security boundary | Identify signed parts and rewrite behavior |

### Controlled Investigation Workflow

1. **Determine whether the failure is at TLS or SOAP:** did it pass the handshake and receive a SOAP Envelope?
2. Check URI, hostname, certificate chain, TLS termination, and mTLS peer identity.
3. Check SOAP version, Content-Type, SOAPAction/WS-Addressing, and endpoint mapping.
4. Verify the request actually traversed the **live `Wss4jSecurityInterceptor`** and actions were enforced.
5. Inspect **which nodes/headers are signed or encrypted**, rather than only checking for a signature marker.
6. Check tokens/trust/algorithms/timestamps and certificate rotation state.
7. Verify the mapped principal and then check operation/tenant/resource permissions.
8. Separate XSD/JAXB errors, business Faults, transport timeouts, and WS-Security Faults.
9. Add a test targeting the **exact point of failure** through a real transport or SOAP stack, not just mocked code.

## 27. Design Exercise: Gateway Must Route Without Reading Sensitive Data

**Context:** A partner sends a SOAP `SubmitPaymentRequest` to a public API Gateway. The gateway needs `wsa:Action` and the tenant route to forward to the appropriate service, but **must not see the account number inside `pay:AccountDetails`**. The Spring-WS backend must authenticate the sender, enforce tenant authorization, and prevent double charges on client timeout. The team assumes "since we already have mTLS at the gateway, no extra design is needed."

**Requirement:** Propose the security boundaries and how to prove each requirement.

**Solution approach:**

1. **HTTPS/mTLS client → gateway:** verify the partner certificate; gateway maps the principal per trust policy. Do not trust client-sent `X-Client-Cert`.
2. **HTTPS/mTLS gateway → service:** protect the internal hop and propagate verified identity securely. Distinguish the gateway peer from the original actor.
3. **WS-Security message encryption:** encrypt `pay:AccountDetails` using the **backend's** recipient certificate; do not give the decryption private key to the gateway. Leave `wsa:Action` and routing metadata in plaintext if needed by the gateway, while avoiding sensitive data in headers.
4. **Message integrity:** sign the Body and any routing/tenant headers whose integrity the backend relies on, using explicit profiles/signed parts. If the gateway must change a signed Header, redesign the trust boundary rather than rewriting arbitrarily.
5. **Backend verification:** verify signatures and certificates/trust, confirm the right nodes are signed, check timestamps/replay, and only then consume the appropriate plaintext.
6. **Authorization:** the authenticated principal may only invoke permitted tenants/operations. Never treat `ctx:TenantHint` as authorization.
7. **Contract:** XSD/WSDL publish requests/responses/business faults; WS-SecurityPolicy specifies signed/encrypted parts and accepted algorithms.
8. **Idempotency:** the request carries a `businessRequestKey` stable across attempts; the database enforces a unique constraint/atomic claim, and downstream payment providers also need idempotency/reconciliation.
9. **Tests:** prove the gateway lacks the decryption key, every TLS hop is valid, tampering with signed Headers is detected, spoofed tenants are rejected, and losing a response after commit does not charge twice.
10. **Operations:** certificate rotation overlap, crypto latency monitoring, and no logging of SOAP Bodies, tokens, or account numbers.

**Expected outcome:** The gateway routes the request **without reading AccountDetails**; the backend receives the protected payload and rejects out-of-scope requests. A timeout does not trigger a duplicate payment. Achieving this requires **combining TLS, message security, authorization, and idempotency**, not mTLS alone.

## 28. Checklist for Implementing SOAP Security Across Multiple Boundaries

1. **Diagram the actual topology:** client, gateway, service mesh, Spring-WS server, queues, and databases.
2. **Identify every TLS endpoint**, where plaintext exists, and who has permissions to read/log it.
3. **Enable HTTPS with hostname/certificate verification**; never use trust-all.
4. **Use mTLS when policy requires**, verifying client certs and mapping partner identity properly.
5. **Never trust HTTP identity headers sent by public clients**; the gateway must sanitize them and protect internal transport.
6. **Publish accurate WS-SecurityPolicy contracts** if message-level signing/encryption is required and enforce them at runtime.
7. **Distinguish signatures from encryption:** sign to prove integrity/origin per policy, encrypt to protect confidentiality of selected parts.
8. **Verify actual signed/encrypted parts**, not merely the existence of `wsse:Security`.
9. **Protect the SOAP Body and critical headers** like `wsa:Action`/tenant metadata per profile when used in trust decisions.
10. **Defend against XML Signature Wrapping, duplicate IDs, and namespace ambiguity**.
11. **Enforce parser/XML/MTOM limits**, blocking XXE/DTDs/external schemas at the first parser.
12. **Keep XSD/WSDL/JAXB aligned in version**, validate payloads before business logic, and ensure outbound responses match the contract.
13. **Configure `Wss4jSecurityInterceptor` per direction (inbound/outbound)** with proper beans/chains and verify Spring-WS/WSS4J compatibility.
14. **Protect keys/certificates** via secret management, keystores/HSM where appropriate, rotation, and least privilege.
15. **Never grant permissions from raw Headers**, even if signed; always authorize by verified principal–tenant–operation–resource.
16. **Combine nonce/timestamp/replay policies with separate business idempotency**, without confusing `wsa:MessageID` with a business key.
17. **Control ReplyTo/callbacks and redirects** with allowlists/egress policies to prevent SSRF.
18. **Never leak raw SOAP, tokens, private keys, or stack traces** in logs, metrics, SOAP Faults, or test fixtures.
19. **Test bidirectional security for SOAP Faults and responses**, not only requests.
20. **Test real TLS/gateways together with XML Signature/Encryption**, not only mock endpoints.
21. **Measure signing/encryption overhead and cap heap/CPU** under concurrent load.
22. **Test certificate rotation, clock skew, and signed-part mismatches** with Java/.NET partners per agreed policy.
23. **Never claim exactly-once delivery/payment solely due to TLS or signatures**; use idempotency/transactions/reconciliation.
24. **Document the security owner at every hop** and ensure gateway, SOAP mapping, or key material changes are backed by regression tests.

**Conclusion:** **TLS/mTLS** protects a connection and authenticates peers at **each TLS boundary**; when a gateway or proxy terminates TLS, that connection's protection ends there as well. **WS-Security** adds message-level protection: **XML Signature** enables verification of signed XML parts, **XML Encryption** preserves confidentiality of parts encrypted for the key-holding recipient, and tokens/timestamps support authentication/anti-replay per profile. However, these protections **do not automatically validate XSD, authorize tenants, prevent XXE, safeguard decrypted data in memory/storage, or prevent duplicate business side effects**. With contract-first Spring-WS, secure design means defining **every trust boundary, key owner, protected SOAP part, runtime check, and test proof for each guarantee**.
