# UsernameToken, PasswordText, PasswordDigest, and Limits of Password Protection

## 1. Context: SOAP Authentication Does Not Stop at a Username

In the **SPRING_WEB_SERVICES** module, **contract-first** SOAP services rely on **XSD/WSDL** to define data, JAXB/OXM to map Java ↔ XML, and Spring Web Services (Spring-WS) to build endpoints and SOAP clients. A critical layer of enterprise integration is **WS-Security**, especially when systems exchange messages requiring authentication, signatures, encryption, certificates, and clear error-handling policies.

**UsernameToken** is a WS-Security token placed inside the **SOAP Header**. It can contain a `Username`, a `Password` value formatted as `PasswordText` or `PasswordDigest`, and anti-replay support elements such as `Nonce` and `Created`. Spring-WS integrates Apache **WSS4J** to generate and validate tokens and handle SOAP security.

A very dangerous misconception is:

> "Just use PasswordDigest instead of PasswordText, and the message is encrypted, immune to replay, and no longer needs HTTPS."

That is **false**. `PasswordDigest` under the UsernameToken Profile proves the sender knows a **shared secret** via a hash tied to a nonce and timestamp, yet it **does not encrypt the SOAP Body**, **does not sign business content**, **does not protect token confidentiality in transit**, and **does not eliminate weak-password guessing risks**. Reliable enterprise transactions require combining **TLS/mTLS, replay caches, clock windows, authorization, secret rotation, WS-Security Signature/Encryption when needed**, and cross-party compatibility testing.

### Learning Objectives

After this lesson in the **WS-Security** chapter, you will be able to:

1. Identify `wsse:Security`/`wsse:UsernameToken` inside the SOAP Envelope and distinguish it from **HTTP Authorization**, SOAP Body, SOAPAction, and WS-Addressing.
2. Interpret `PasswordText`, `PasswordDigest`, `Nonce`, `wsu:Created`, and OASIS UsernameToken Profile `Type` URIs.
3. Explain the digest formula at the **byte** level—specifically that nonce is Base64-decoded bytes while timestamp and password use UTF-8.
4. Analyze accurately what UsernameToken **does** and **does not** provide: shared-secret authentication, conditional replay resistance, and no substitute for signatures/encryption.
5. Configure **`Wss4jSecurityInterceptor`** for Spring-WS clients/servers, callback handlers, passwords/secrets, and version-appropriate **ReplayCache**.
6. Build a test matrix covering valid tokens, wrong passwords/digests, duplicate nonces, stale/future timestamps, invalid namespaces, SOAP Faults, and WS-Security policies.
7. Choose appropriate password governance among **PasswordText over TLS**, **PasswordDigest**, **server-side password hashing**, **mTLS/certificates**, and message signatures.

**Scope of this lesson:** focuses on UsernameToken and password protection. Full X.509 signature, XML Encryption, certificate, and policy setups are referenced to establish security boundaries rather than pretending one token can replace all of those mechanisms.

## 2. Where Does UsernameToken Live in a SOAP Request?

A SOAP Envelope consists of `Header` and `Body`. WS-Security uses a **SOAP Header block** with QName `wsse:Security`, which can hold multiple token/security elements. UsernameToken lives inside this block—not as a business request field generated from a JAXB XSD.

```mermaid
flowchart TD
    A["HTTPS POST /ws"] --> B["HTTP headers: Content-Type, SOAPAction, Authorization..."]
    A --> C["SOAP Envelope"]
    C --> D["SOAP Header"]
    C --> E["SOAP Body: GetOrderRequest per XSD"]
    D --> F["wsse:Security"]
    F --> G["wsse:UsernameToken"]
    G --> H["Username, Password, Nonce, Created"]
    D --> I["WS-Addressing / other SOAP headers"]
    F --> J["XML Signature, Timestamp, Encryption if required by policy"]
    E --> K["JAXB + @PayloadRoot + application service"]
```

### 2.1. Exact Namespaces Required

| Common prefix | Namespace URI | Role |
| --- | --- | --- |
| `soap` | `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 Envelope, Header, Body, Fault. |
| `env` | `http://www.w3.org/2003/05/soap-envelope` | SOAP 1.2 Envelope. |
| `wsse` | `http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd` | WS-Security header/token elements. |
| `wsu` | `http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd` | Security utilities such as `Created`, `Timestamp`, `Id`. |
| UsernameToken profile | `http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0` | Defines password/token types appended as URI fragments. |

**Namespace URIs are not URLs fetched during every message parse.** If an XML parser tries to reach the Internet to load DTDs/schemas from untrusted input, that is an XML security/XXE issue to fix in the parser/resolver, not a reason to alter WS-Security URIs.

### 2.2. PasswordText in SOAP 1.1

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Header>
        <wsse:Security soap:mustUnderstand="1">
            <wsse:UsernameToken wsu:Id="ut-001">
                <wsse:Username>partner-demo</wsse:Username>
                <wsse:Password
                    Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordText">DEMO-ONLY-NOT-A-REAL-SECRET</wsse:Password>
                <wsse:Nonce
                    EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">c2FtcGxlLW5vbmNlLWJ5dGVz</wsse:Nonce>
                <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
            </wsse:UsernameToken>
        </wsse:Security>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-000123</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

**The example above is purely structural.** The password is a useless dummy string; the nonce is Base64-encoded illustrative bytes, **not a cryptographically secure random nonce**; `Created` is a fixed timestamp that will be expired. Never use this XML as a real token, and never store real tokens in source code, documentation, test snapshots, or logs.

Field meanings:

- `wsse:Username` is the declared partner/account name, **not proof of authentication on its own**.
- `wsse:Password Type="...#PasswordText"` carries a value recoverable directly on the wire—usually a **plain shared password**, or occasionally a password-equivalent per special agreement.
- `wsse:Nonce` is a **fresh, unpredictable value per token/message**.
- `wsu:Created` records token creation time, typically in UTC, checked against clock/freshness policy.
- `soap:mustUnderstand="1"` requires a SOAP node acting in the target role to process the Security header or return a protocol fault; it **does not verify the password itself**.
- `wsu:Id` gives the XML token an ID for referencing/signing in certain policies; **never treat it as a credential**.

### 2.3. PasswordDigest: Differs from PasswordText in Type and Value

```xml
<wsse:UsernameToken
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
    <wsse:Username>partner-demo</wsse:Username>
    <wsse:Password
        Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">BASE64_DIGEST_COMPUTED_AT_RUNTIME</wsse:Password>
    <wsse:Nonce
        EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">BASE64_NONCE_COMPUTED_AT_RUNTIME</wsse:Nonce>
    <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
</wsse:UsernameToken>
```

The uppercase `BASE64_...` strings are **explanatory placeholders**, not valid Base64 digests/nonces for authentication. In real deployments, **let WSS4J generate these values** using a cryptographic RNG and current time; never hard-code tokens or digests in business code.

**Definition:** `PasswordDigest` **does not** mean "password encrypted with AES," "password hashed with BCrypt," or "SOAP Body signed." It is a **specifically structured verification digest** defined by the OASIS UsernameToken Profile.

## 3. PasswordText: Benefits, Risks, and Conditions for Acceptance

### 3.1. PasswordText Is Not Always a Form Password

In the UsernameToken Profile, `#PasswordText` may carry an actual password or an **agreed password-equivalent/secret value**. Either way, that value appears **as text in the wire XML**. Anyone able to read the request body, logs, or proxy captures can extract and reuse that value as a credential, regardless of whether it is labeled a "token" or "password equivalent."

**Typical risks:**

- Unencrypted HTTP exposes the password/token on the network.
- TLS terminates at a reverse proxy while hops behind the proxy run in plaintext, creating internal exposure.
- SOAP Envelope logs, tracing, JAXB errors, or debug interceptors capture `wsse:Password`.
- Storing shared secrets in `application.yml`, Git, screenshots, or unprotected config files.
- Sharing one credential across multiple partners or environments, making revocation/rotation difficult.
- Lacking account lockout or rate limiting against password guessing/brute force.

### 3.2. When Can PasswordText Be Used?

For a legacy partner or an internal service with explicit requirements, **PasswordText over properly configured and verified TLS** can be a compatible option:

1. All external traffic must traverse **HTTPS** with certificate chain/hostname verification and zero HTTP fallback.
2. If TLS terminates at a gateway, protect and restrict access on internal hops via policy.
3. Shared passwords must be strong, distinct per partner, and provisioned/rotated via a secret manager.
4. **Anti-replay is mandatory if required by the threat model**, rather than trusting `PasswordText` alone as proof of freshness. Nonce/Created + replay cache/idempotency can be applied per policy and WSS4J validation.
5. Never write SOAP Security Headers/credentials into logs, error responses, or traces.
6. The server must verify username/password **before** running business operations and enforce per-resource authorization.
7. When end-to-end integrity across untrusted intermediaries is required, **WS-Security Signature** or an equivalent control must be added.

**The right question is not** "Is PasswordText absolutely secure?", but **whether the combined transport, storage, anti-replay, authorization, and operational controls satisfy the threat model.**

### 3.3. PasswordText and Backend Password Hashing

For user password storage, modern applications usually store **one-way salted password hashes** such as Argon2id, scrypt, or BCrypt (per policy) instead of plaintext passwords. Upon receiving `PasswordText` over TLS, a validator can take the incoming text and verify it against the stored hash using secure password verification—**provided** the callback/integration actually supports that check.

Do not assume every `SimplePasswordValidationCallbackHandler` or `SpringSecurityPasswordValidationCallbackHandler` automatically works with your database's BCrypt/salted-hash schema. Verify the actual API/PasswordEncoder/provider; Spring-WS demo callbacks may expect direct password values.

**Note:** if you store a **recoverable password equivalent** to support SOAP digests, operational security for that equivalent must match the original password. Renaming the column to `credentialHash` does not eliminate the risk.

## 4. PasswordDigest: Exact Formula per OASIS

The UsernameToken Profile defines:

```text
Password_Digest = Base64( SHA-1( nonce + created + password ) )
```

Where:

- `nonce` is the **octet sequence of the Base64-decoded value** of `wsse:Nonce`, **not** the ASCII characters of the Base64 string.
- `created` is the **UTF-8 bytes of the text inside `wsu:Created`**.
- `password` is the **UTF-8 bytes of the shared secret/password-equivalent** known to sender and receiver.
- `+` denotes **byte concatenation in exact order**, not numeric addition or inserting an ASCII plus sign.
- SHA-1 produces a 20-byte digest; `wsse:Password` carries the **Base64 encoding of those 20 bytes**, not a hex string.

**This is an algorithm specified by a legacy SOAP interoperability standard**, not a recommendation for designing new cryptographic protocols. SHA-1 is deprecated for many modern security purposes; never invent a custom "UsernameToken SHA-256" by swapping `SHA-1` while keeping the `#PasswordDigest` Type URI—that breaks interoperability and violates the profile.

### 4.1. Common Byte-Encoding Mistakes

| Mistake | Consequence |
| --- | --- |
| Hashing the **Base64 text string** of the nonce instead of raw nonce bytes | Digest differs from spec; partner cannot verify. |
| Concatenating `created` in local time instead of the exact lexical value in the token | Digest mismatches despite representing the same instant. |
| Hashing Java `String` using the machine's default charset | Fails with Unicode secrets and varies across environments. |
| Using Base64 text of the password instead of UTF-8 bytes | Changes algorithm input; breaks interoperability. |
| Reordering to `password + nonce + created` | Violates profile. |
| Changing SHA-1 to SHA-256 while keeping `Type=#PasswordDigest` | No longer interoperable with UsernameToken Profile. |
| Using hex output of SHA-1 instead of Base64 | Server parses an invalid value. |
| Reusing a static nonce or fixed timestamp | Vulnerable to replay; undermines the mechanism. |

### 4.2. Java Example Computing the Digest for Understanding (Not Replacing WSS4J)

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

public final class UsernameTokenDigestExample {

    public static String digestForUnderstanding(
            byte[] decodedNonce,
            String createdText,
            String sharedPassword) throws Exception {

        MessageDigest sha1 = MessageDigest.getInstance("SHA-1");
        sha1.update(decodedNonce);
        sha1.update(createdText.getBytes(StandardCharsets.UTF_8));
        sha1.update(sharedPassword.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(sha1.digest());
    }

    public static void main(String[] args) throws Exception {
        byte[] nonce = Base64.getDecoder()
            .decode("c2FtcGxlLW5vbmNlLWJ5dGVz");
        String created = "2026-11-27T02:00:00Z";
        String password = "TEST-ONLY-NOT-A-REAL-SECRET";
        String expectedDigest =
            digestForUnderstanding(nonce, created, password);
        System.out.println("Test digest (do not use as credential): "
            + expectedDigest);
    }
}
```

**This code's scope is illustrating byte concatenation, not a production WS-Security implementation.** It does not generate random nonces, check freshness, manage a replay cache, perform constant-time password verification, or sign XML. Demo passwords/nonces/timestamps **must never** be used in real requests. In production, use maintained **Apache WSS4J** with policy checks; never hand-roll a security protocol simply because both sides compute matching strings.

When building test vectors, compute digests per the formula above and have WSS4J/the partner client verify in both directions. Beyond positive tests, test flipping **one byte** of nonce, Created, or password to confirm authentication fails.

### 4.3. A Valid Digest Does Not Prove the Nonce Is Fresh

An attacker who captures the entire token:

```text
Username + PasswordDigest + Nonce + Created
```

can **re-send the exact same token** with the same SOAP message. The digest remains valid because the inputs have not changed. If the server does not track seen nonces, or accepts arbitrarily old `Created` values, replayed requests will pass password validation. That is why **Nonce and Created must be paired with replay detection**, not merely present in XML.

### 4.4. Digest Does Not Bind the SOAP Body

`PasswordDigest` hashes only **nonce + Created + shared password**. It **does not hash or sign the SOAP Body**. Any party able to modify the Body in transit without changing the UsernameToken fields can alter business payload while the digest stays valid.

TLS provides confidentiality/integrity for **each TLS connection**; if SOAP messages cross XML-processing intermediaries or require end-to-end integrity, use **WS-Security XML Signature** covering **the exact SOAP Body/Headers and references** per policy. **Never treat UsernameToken as a message signature.**

## 5. Nonce, Created, Replay Cache, and Clock Skew

### 5.1. What Is a Nonce?

A **Nonce** is a fresh random value generated by the sender **for each UsernameToken**. It does not have to be a text UUID, and profiles commonly transmit it as **Base64 bytes**. A nonce must:

- Be generated by a **cryptographically secure random generator**;
- Have sufficient entropy per system policy;
- Never be reused for the same principal/flow;
- Have its `EncodingType`/format validated before processing;
- Be stored by the server in a replay cache for an appropriate validity window.

**Never** use timestamps, sequential numbers, or predictable `documentId` values as nonces. Do not rely on nonces merely "looking random" in logs; verification must prevent duplicates across requests and across server nodes when load-balanced.

### 5.2. Created and Freshness Window

`wsu:Created` is the timestamp inside UsernameToken, for example:

```xml
<wsu:Created
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">2026-11-27T02:00:00Z</wsu:Created>
```

Servers usually enforce an acceptance window:

```text
Created must not be too old relative to the server clock.
Created must not be too far in the future (clock skew tolerance).
Nonce must not have been used within the replay-protection window.
```

The OASIS UsernameToken Profile recommends using **both Nonce and Created**, bounding validity duration, and caching nonces for at least the freshness window. Around **five minutes** is often used as an initial guideline, **not a mandatory value for every system**. Tune it based on latency, NTP/clock synchronization, queue behavior, batching, and replay risk.

**Distinguish:** `wsu:Created` **inside UsernameToken** versus `wsu:Timestamp`, **a separate security header element** that can carry `Created`/`Expires`. Enabling WSS4J's `Timestamp` action does not automatically replace validating UsernameToken nonces/Created. The two policies are related, not identical.

### 5.3. Replay Cache Must Actually Work

A replay cache records identifiers of accepted nonces and checks incoming tokens against them. Sound flow:

```mermaid
flowchart TD
    A["Request with UsernameToken"] --> B["Check structure, Type, Nonce, Created"]
    B --> C["Compute/verify PasswordDigest or PasswordText"]
    C --> D["Check Created within freshness/future-skew window"]
    D --> E{"Nonce already seen in replay cache?"}
    E -->|Yes| F["Reject: replay"]
    E -->|No| G["Record nonce atomically to avoid races"]
    G --> H["Authenticate principal, authorize, XSD/body, business logic"]
```

This diagram illustrates **protection conditions**, not the guaranteed internal call sequence of every WSS4J version. Implementation must enforce **atomic replay rejection or equivalent cache/provider guarantees**; non-atomic check-then-set in distributed apps can let two concurrent requests slip through with the same nonce.

**Common implementation bugs:**

- Cache is local to one node while the gateway load-balances a replay to another node.
- Cache TTL is shorter than the freshness window, forgetting nonces too early.
- Cache eviction under memory pressure makes recent tokens appear new again.
- Cache keys fail to scope by principal/tenant/realm when needed, or lack namespaces causing cross-system collisions.
- Node clocks drift significantly; a token expired on one node is accepted on another.
- WSS4J has a replay cache field configured yet runtime bypasses it or accepts missing nonces.
- Allowing multiple tokens/identities where the application picks the wrong principal.

To test, take **a single valid pre-computed digest token** and send it twice within the window; the second request must be blocked per policy, even when routed to a different node. For operations with side effects, also enforce **separate business-layer idempotency**—a replay cache does not replace transaction deduplication once the window expires.

## 6. Choosing PasswordText vs. PasswordDigest: Server Secret-Storage Trade-Offs

One of the hardest UsernameToken questions is not XML syntax, but **server-side secret storage**.

### 6.1. Why BCrypt/Argon2 Password Hashes Cannot Directly Compute Digests

For standard `PasswordDigest`, the server must compute/verify:

```text
SHA-1(decodedNonce || UTF8(Created) || UTF8(passwordOrEquivalent))
```

If the database stores only `bcrypt(password, randomSalt)` or `Argon2id(password, salt)`, the server **cannot recover the original password** from that hash to plug into the formula above. That is an intentional property of one-way password hashing, not a flaw in BCrypt.

**Do not "solve" this by:**

- Giving the BCrypt/Argon2id hash itself to the client as the "password" and calling it secure. Once the shared hash is known and used by the client as a shared secret, it **becomes a stealable, replayable bearer credential**, defeating the purpose of storing hashes.
- Disabling WSS4J validation and comparing Base64 strings with custom rules while still declaring `#PasswordDigest`.
- Storing an extra plaintext copy in config files alongside salted hashes without protection, rotation, or auditing.
- Weakening nonce randomness or omitting Created "to make digests easier."

**Viable options** must align with your threat model and client capabilities:

1. **PasswordText over HTTPS + verification against proper password hashes**: the server checks incoming text against BCrypt/Argon2id via a verified adapter without keeping plaintext in the DB. Wire, gateway, and logs must still be strictly protected.
2. **PasswordDigest with safely retrievable shared secrets**: each party receives a strong dedicated secret, and the server uses a secret manager/KMS or strictly governed credential vault with rotation, access control, and auditing. This is the profile's **reversible/shared-secret requirement**.
3. **X.509 signing/mTLS or suitable token profiles**: when end-to-end integrity, non-repudiation, or avoiding long-lived shared passwords is required. Align choices in WS-SecurityPolicy/WSDL and partner capabilities.

### 6.2. Practical Comparison Table

| Criterion | PasswordText over TLS | PasswordDigest + Nonce/Created |
| --- | --- | --- |
| `wsse:Password` on the wire | Credential or password equivalent readable if plaintext SOAP XML is observed. | Base64 of SHA-1 digest over nonce/created/secret; literal secret is not sent. |
| Security against eavesdropping without TLS | **Poor**: directly exposes shared secret. | Does not directly expose secret, yet tokens can be captured for replay and offline guessing; **does not replace TLS**. |
| Server storage | Can use one-way password hashing **if** verifier supports it. | Usually requires retrievable password/shared equivalent to compute digest; govern as recoverable credential. |
| Anti-replay | Not built in; needs timestamps/nonces/cache and/or extra controls. | Provides anti-replay foundation with nonce/created **only when** freshness and caching are enforced. |
| SOAP Body integrity | Not built in; TLS protects each hop. | **Not built in**; digest excludes the Body. |
| Interoperability cost | Usually easy with legacy SOAP stacks. | Must match exact byte formula, Nonce, Created, profile, and verification. |
| Operational risks | Plaintext leaks in logs/intermediaries, password reuse, rotation. | Must manage shared secrets, replay cache, clock skew, and prevent misuse of weak SHA-1 digests. |
| Recommendation | Acceptable when HTTPS + password governance + policy are met. | Use only when contract requires; pair with TLS and strong replay protection; never treat as encryption. |

### 6.3. Understanding SHA-1 in UsernameToken PasswordDigest

SHA-1 is a hash function specified by an older profile. Never take SHA-1's presence in the standard as proof that the overall mechanism meets every modern security goal. With PasswordDigest:

- Weak passwords remain vulnerable to **offline dictionary attacks** if an attacker captures a token with its nonce/Created.
- There is no **message authenticity** for the Body; add XML Signature/TLS per threat model.
- There is no **confidentiality** for token/Body over unprotected networks.
- There is no **replay protection** unless the server enforces time bounds and unique nonces.
- Always provision **strong, random, per-partner shared secrets** if the protocol mandates PasswordDigest.

**Never replace SHA-1 with SHA-256 while keeping the standard `#PasswordDigest` Type URI.** If both parties need a modern scheme, adopt an appropriate security profile/contract and verify interoperability, or move to another standardized authentication/signature mechanism.

### 6.4. Rotation and Multi-Tenant Isolation

When multiple partners share a SOAP service:

- **One credential/identity per partner**; never create an org-wide shared "soapUser."
- Separate credentials across **dev/staging/prod**; never copy production secrets into tests.
- Maintain rotation schedules, expiration states, and emergency revocation rules.
- If supporting old/new secret overlap to avoid downtime, enforce explicit versioning/validity policies, time limits, and auditing.
- During overlap windows, ensure replay protection and auth policies **never mix realms/identities**.
- Enforce rate limits/lockouts per account/tenant and log **public error codes**, never passwords/digests.
- Use secret manager/KMS APIs to retrieve credentials with least-privilege access, avoiding secrets on the classpath.

**Beware caching secrets:** keeping long-lived shared secrets in singleton `String` fields on the heap creates memory-dump risk. Java `String` values cannot be reliably wiped on demand; govern process access, secret lifecycles, and use short-lived credentials, signatures, or vault-backed retrieval for high-assurance workloads.

## 7. Spring-WS and Apache WSS4J: Which Classes Process Tokens?

In Spring-WS, **`Wss4jSecurityInterceptor`** is typically configured to secure SOAP requests/responses. It wraps **Apache WSS4J** and works with `SaajSoapMessageFactory` or `AxiomSoapMessageFactory` when matching runtime dependencies are present.

### 7.1. Key Actions

| Action | Role |
| --- | --- |
| `UsernameToken` | Adds or validates UsernameToken inside `wsse:Security`. |
| `Timestamp` | Adds/validates a separate `wsu:Timestamp` per WS-Security policy. |
| `Signature` | Signs/verifies referenced XML parts, providing integrity/authenticity when trust is properly configured. |
| `Encrypt` | Encrypts/decrypts selected XML parts. |
| `UsernameTokenSignature` | Uses a UsernameToken-derived secret key for signing; **distinct** from standalone UsernameToken PasswordDigest. |
| `NoSecurity` | No corresponding security action; never use to bypass endpoints requiring authentication. |

**`securementActions`** adds protections to **outgoing** SOAP messages, while **`validationActions`** specifies which security actions must be verified on **incoming** messages. Enforcing action order and policy belongs to the interceptor, not `@Endpoint`.

In WS-Security-enabled code:

```text
Client:
  JAXB request
    → WebServiceTemplate
    → Wss4jSecurityInterceptor (securement)
    → SOAP Header wsse:Security
    → HTTP sender / TLS

Server:
  HTTP receiver / SOAP message factory
    → Wss4jSecurityInterceptor (validation)
    → EndpointMapping / JAXB
    → application authorization
    → SOAP response / Fault
```

This is a **logical model**, not an invariant physical order for every interceptor, especially when XML Encryption or complex security headers are involved. For signed SOAP messages, preserve the exact verified node for application consumption; never trust a message merely because it contains `ds:Signature`.

### 7.2. Generational Notes: Spring-WS 4.x, WSS4J 2.x, javax/jakarta

Code examples in this lesson primarily target **Spring-WS 4.1.x**, where the interceptor package is:

```java
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
```

Some core Java types **remain** in `javax` on the Jakarta stack:

```java
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import javax.xml.namespace.QName;
```

Conversely, JAXB/SAAJ/Activation in Spring Framework 6+/Jakarta generally live in `jakarta.xml.bind.*`, `jakarta.xml.soap.*`, and `jakarta.activation.*`.

**Do not blindly rename every `javax.*` import to `jakarta.*`.** Align dependency management across Spring-WS, WSS4J, SAAJ, JAXB runtime, and Java version, and test on that actual stack. A similarly named class in an older guide may belong to a different package in newer releases.

## 8. Spring-WS Client: Generating a PasswordDigest UsernameToken

### 8.1. Java Configuration Loading Secrets from Protected Config

Example Spring configuration for a **SOAP client** sending UsernameToken:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class PartnerUsernameTokenClientSecurity {

    @Bean
    public Wss4jSecurityInterceptor outboundUsernameToken(
            Environment environment) {

        String username = environment.getRequiredProperty(
            "partner.soap.username");
        String sharedSecret = environment.getRequiredProperty(
            "partner.soap.shared-secret");

        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
        interceptor.setSecurementActions("UsernameToken");
        interceptor.setSecurementUsername(username);
        interceptor.setSecurementPassword(sharedSecret);
        interceptor.setSecurementPasswordType("PasswordDigest");

        // Spring-WS 4.1.x: require Nonce/Created on the token.
        interceptor.setSecurementUsernameTokenNonce(true);
        interceptor.setSecurementUsernameTokenCreated(true);
        return interceptor;
    }
}
```

**This is illustrative configuration code**, assuming properties are supplied via a secret manager, protected deployment environment, or equivalent injection—**never** commit literal passwords in Git. `getRequiredProperty(...)` returns a `String` in JVM memory, so govern access, secret lifecycles, and rotation. When hot rotation or per-request identities are needed, use a verified callback/context mechanism instead of a singleton caching one old credential for all requests.

Notes:

- `securementActions("UsernameToken")` adds UsernameToken; it **does not sign the SOAP Body**.
- `securementPasswordType("PasswordDigest")` selects the UsernameToken Profile digest format, **not BCrypt/SHA-256 password hashing**.
- `setSecurementUsernameTokenNonce(true)`/`setSecurementUsernameTokenCreated(true)` request those elements; **still inspect actual WSS4J output** against partner policy.
- Those two boolean setters exist in Spring-WS 4.1.x Javadocs; older versions may use `securementUsernameTokenElements` or other WSS4J properties. **Do not copy non-existent setters into older versions.**
- Nonce/Created must be **generated by WSS4J per message**, never reused from a hard-coded fixture pair.

### 8.2. Attaching the Interceptor to WebServiceTemplate

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Bean
public WebServiceTemplate securedOrderClient(
        SaajSoapMessageFactory soap11ClientMessageFactory,
        @Qualifier("ordersMarshaller") Jaxb2Marshaller marshaller,
        @Qualifier("outboundUsernameToken")
        Wss4jSecurityInterceptor securityInterceptor) {

    WebServiceTemplate template =
        new WebServiceTemplate(soap11ClientMessageFactory);
    template.setMarshaller(marshaller);
    template.setUnmarshaller(marshaller);
    template.setInterceptors(
        new ClientInterceptor[]{securityInterceptor});
    return template;
}
```

This is a **`@Bean` method inside a `@Configuration`** with an initialized Java/Spring context; `SaajSoapMessageFactory` and `ordersMarshaller` must exist and align with the contract WSDL/XSD. `Wss4jSecurityInterceptor` implements both client and server interfaces, and here it secures **outbound requests** as configured.

For SOAP 1.2, use a **SOAP 1.2 message factory** and SOAP 1.2 WSDL binding; the UsernameToken Header can share the same WS-Security namespace, while Envelope, Faults, and Content-Type/action differ. Never change only `setSecurementPasswordType` expecting to switch SOAP versions.

### 8.3. Inspecting the Generated Token

In an integration test, send a SOAP request and inspect the **actual request's SOAP Header**:

```text
wsse:Security
  └── wsse:UsernameToken
        ├── wsse:Username = configured partner principal
        ├── wsse:Password/@Type = ...#PasswordDigest
        ├── wsse:Nonce / valid @EncodingType
        └── wsu:Created = current timestamp
```

Before declaring success, confirm the server **actually accepts the token** and resolves the right application principal. Merely asserting four XML tags exist is insufficient; the digest could still fail due to byte encoding, realm/password mismatch, or clock skew.

**Never log full `wsse:Security` headers** in real integration environments. Tests may inspect tokens in memory inside the test process to assert structure, without writing secrets/digests into build logs, snapshots, or CI reports.

### 8.4. Outbound PasswordText: Does Not Allow Skipping TLS

If a partner **only** supports `PasswordText`, the configuration differs:

```java
Wss4jSecurityInterceptor interceptor =
    new Wss4jSecurityInterceptor();
interceptor.setSecurementActions("UsernameToken");
interceptor.setSecurementUsername(usernameFromSecretStore);
interceptor.setSecurementPassword(passwordFromSecretStore);
interceptor.setSecurementPasswordType("PasswordText");
interceptor.setSecurementUsernameTokenNonce(true);
interceptor.setSecurementUsernameTokenCreated(true);
```

`usernameFromSecretStore` and `passwordFromSecretStore` represent values supplied by a credential service. **A PasswordText token still exposes the secret to anyone observing plaintext SOAP XML.** Therefore, use this only when transport, TLS termination, logging, and replay policies are properly enforced; never treat it as equivalent to an encrypted password.

Older Spring-WS docs showed the string property `securementUsernameTokenElements="Nonce Created"` for `PasswordText`. In Spring-WS 4.1.x, Javadoc publishes boolean setters `setSecurementUsernameTokenNonce` and `setSecurementUsernameTokenCreated`. When maintaining older projects, consult the **Javadoc for your exact release** to avoid using the wrong API.

## 9. Spring-WS Server: Verify UsernameToken, Never Authenticate Manually in Endpoints

When the server receives a SOAP request, `Wss4jSecurityInterceptor` processes `wsse:Security` **before letting application logic run** per the configured interceptor chain. An `@PayloadRoot` endpoint must never manually extract `wsse:Password` and compare it against a database password.

### 9.1. Small Demo Using SimplePasswordValidationCallbackHandler

Spring-WS provides `SimplePasswordValidationCallbackHandler` to validate UsernameTokens against an in-memory `Properties` list of usernames/passwords. It is useful for **tests or isolated sandbox demos**, not for production credential storage simply because it is convenient.

```java
import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ws.soap.security.wss4j2.callback.SimplePasswordValidationCallbackHandler;

@Configuration
public class DemoPartnerPasswordConfiguration {
    @Bean
    public SimplePasswordValidationCallbackHandler demoPasswordHandler(
            Environment environment) {

        Properties users = new Properties();
        users.setProperty(
            "partner-demo",
            environment.getRequiredProperty(
                "demo.partner.soap.shared-secret")
        );
        SimplePasswordValidationCallbackHandler handler =
            new SimplePasswordValidationCallbackHandler();
        handler.setUsers(users);
        return handler;
    }
}
```

Key point: `SimplePasswordValidationCallbackHandler` relies on **comparable shared-secret values**. It is not a built-in integration with BCrypt/Argon2id password storage. In production, evaluate `SpringSecurityPasswordValidationCallbackHandler` or a custom `CallbackHandler` backed by a governed credential store, and **test the actual verification path** rather than merely instantiating a bean.

### 9.2. Production Callback Retrieving Shared Secrets from a Trusted Store

In Apache WSS4J, callbacks can receive a `WSPasswordCallback` with `usage == USERNAME_TOKEN`. An application can supply the shared password/equivalent via a `CallbackHandler` reading from a controlled secret store:

```java
import java.io.IOException;
import javax.security.auth.callback.Callback;
import javax.security.auth.callback.CallbackHandler;
import javax.security.auth.callback.UnsupportedCallbackException;
import org.apache.wss4j.common.ext.WSPasswordCallback;

public interface PartnerSecretProvider {
    // Null if principal has no shared secret provisioned in this realm.
    String resolveSecret(String principal);
}

public final class PartnerUsernameTokenCallback
        implements CallbackHandler {
    private final PartnerSecretProvider provider;

    public PartnerUsernameTokenCallback(PartnerSecretProvider provider) {
        this.provider = provider;
    }

    @Override
    public void handle(Callback[] callbacks)
            throws IOException, UnsupportedCallbackException {
        for (Callback callback : callbacks) {
            if (!(callback instanceof WSPasswordCallback password)
                    || password.getUsage()
                    != WSPasswordCallback.USERNAME_TOKEN) {
                throw new UnsupportedCallbackException(callback);
            }

            String sharedSecret =
                provider.resolveSecret(password.getIdentifier());
            if (sharedSecret == null) {
                throw new IOException("UsernameToken invalid");
            }
            password.setPassword(sharedSecret);
        }
    }
}
```

**Public top-level types in the example belong in separate Java files**, e.g., `PartnerSecretProvider.java` and `PartnerUsernameTokenCallback.java`. This code illustrates **how to supply a secret to WSS4J**, not a complete credential vault design.

Production requirements:

- `PartnerSecretProvider` must query only registered principals/realms; never construct raw SQL table names/tenants from usernames.
- Provision **per-partner** shared secrets with rotation; audit vault access, enforce least privilege, and never return credentials in APIs/logs.
- Handle locked/expired/revoked accounts, throttling, and failure telemetry; returning a valid secret does not grant permission for all operations.
- Verify exact WSS4J API/behavior for PasswordText and PasswordDigest; the callback only **supplies verification material**, while WSS4J must actually execute the validator/action and verify values.
- Never compare `password.getIdentifier()` directly to business resource names or let endpoints treat raw username strings as authenticated principals.
- If multiple `WSPasswordCallback` usages exist (e.g., decryption/signing), use separate callback handlers or explicit dispatch rather than returning the same shared secret for every usage.

### 9.3. ReplayCache for Spring-WS 4.1.4+

Spring-WS 4.1.4 documents `setValidationReplayCache(ReplayCache)` and `SpringReplayCache`; here is an example for a **multi-node** service with a Spring `CacheManager` backed by **a distributed cache**:

```java
import org.apache.wss4j.common.cache.ReplayCache;
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.cache.SpringReplayCache;

@Configuration
public class UsernameTokenReplayCacheConfiguration {
    @Bean
    public ReplayCache wsSecurityReplayCache(CacheManager cacheManager) {
        Cache cache = cacheManager.getCache("ws-security-replay");
        if (cache == null) {
            throw new IllegalStateException(
                "Replay cache is not configured");
        }
        return new SpringReplayCache(cache);
    }
}
```

**Critical requirement:** `CacheManager` in this example **must point to an appropriate distributed cache** in multi-node production. `SpringReplayCache` is only a WSS4J `ReplayCache` adapter over Spring's Cache abstraction; it **does not automatically turn a local in-memory map into a distributed cache**. Verify TTL/eviction settings and add/contains behavior under concurrent load.

Spring-WS also includes `ConcurrentMapReplayCache` for **single-host** deployments:

```java
import org.apache.wss4j.common.cache.ReplayCache;
import org.springframework.ws.soap.security.wss4j2.cache.ConcurrentMapReplayCache;

ReplayCache localDemoOnly = new ConcurrentMapReplayCache();
```

**Never use `localDemoOnly` for multi-node replay protection**: when a request is load-balanced to another node, that node lacks prior nonces. When the cache fails or is unreachable, **fail closed** per security policy; never allow business requests through as normal.

**Version note:** `setValidationReplayCache(...)` and `SpringReplayCache` are verified in **Spring-WS 4.1.4 Javadoc**. Older 4.1.x releases or Spring-WS 3.x may have different replay APIs/configuration; always consult the Javadoc for your exact build version and never skip replay checks simply because a setter name differs.

### 9.4. Wss4jSecurityInterceptor Bean for Inbound Validation

```java
import javax.security.auth.callback.CallbackHandler;
import org.apache.wss4j.common.cache.ReplayCache;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
public class PartnerSoapInboundSecurityConfiguration {
    @Bean
    public Wss4jSecurityInterceptor inboundUsernameToken(
            @Qualifier("partnerUsernameTokenCallback")
            CallbackHandler credentialHandler,
            @Qualifier("wsSecurityReplayCache")
            ReplayCache replayCache) {

        Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
        interceptor.setValidationActions("UsernameToken");
        interceptor.setValidationCallbackHandler(credentialHandler);
        interceptor.setValidationReplayCache(replayCache);

        // Protected endpoints must present a valid WS-Security Header.
        interceptor.setValidateRequest(true);
        interceptor.setSkipValidationIfNoHeaderPresent(false);
        interceptor.setBspCompliant(true);
        return interceptor;
    }
}
```

**Conditions for using this code:**

- Bean `partnerUsernameTokenCallback` is registered via `@Bean` or `@Component` in the Spring context; `PartnerUsernameTokenCallback` above is an application-provided `CallbackHandler`.
- `ReplayCache` has a backend/configuration suitable for your deployment.
- `setValidationActions("UsernameToken")` validates only the declared action; it **does not** automatically require XML Signature, Timestamp security elements, or Encryption.
- `setSkipValidationIfNoHeaderPresent(false)` must be combined with **registering the interceptor in the chain** and verifying no other mapping/order disables validation; negative tests with missing headers are mandatory.
- `setBspCompliant(true)` keeps WS-I Basic Security Profile checks active rather than loosening them because a client sent non-compliant XML.
- Rules requiring **both Nonce and Created**, freshness, future skew, duplicates, and password types must be **verified via tests/policy**; never assume calling one setter enforces every constraint automatically.

**A safety pointer:** enabling a replay cache on the interceptor does not guarantee every version rejects requests **missing Nonce/Created**. When the contract requires both fields, configure WSS4J/BSP/validators or security policy to **reject missing elements**, and verify on the wire. Never assume a request lacking a nonce is safe merely because its PasswordDigest matches the hash formula.

### 9.5. Registering the Inbound Interceptor with the WS Dispatcher

```java
import java.util.List;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@EnableWs
@Configuration
public class PartnerSoapWsConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor security;

    public PartnerSoapWsConfiguration(
            @Qualifier("inboundUsernameToken")
            Wss4jSecurityInterceptor security) {
        this.security = security;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(security);
    }
}
```

This targets **Spring-WS 4.1.x**; in releases where `WsConfigurer` has abstract methods, implement required overrides per Javadoc. The app also needs `MessageDispatcherServlet`, a SOAP factory, endpoints, and XSD/WSDL; `@EnableWs` alone does not enable TLS or WS-Security.

If multiple `@Endpoint` classes have different policies (public vs. protected), do not register an interceptor globally only to reject unauthenticated public operations—or worse, "quick-fix" it by setting `setSkipValidationIfNoHeaderPresent(true)` service-wide, letting protected endpoints be bypassed. Use **endpoint-specific interceptor mappings/security chains** or separate servlets/bindings per contract.

### 9.6. Authentication Must Produce a Trusted Principal

A properly configured `Wss4jSecurityInterceptor` **does not automatically mean business services see a full `Authentication` in Spring Security context**. `SimplePasswordValidationCallbackHandler` checks passwords but does not populate full identities/roles/tenants like a Spring Security authentication provider.

When authorization is needed:

1. Use Spring Security callback integration or a verified custom principal-mapping mechanism.
2. Once the token validates, populate an **authenticated principal** from a trusted source.
3. Enforce operation and resource permissions against the real principal/tenant.
4. Never trust an unverified `wsse:Username` or a `<userId>` inside the SOAP Body.
5. Audit auth successes/failures with safe codes/traces, never logging passwords/digests.

**Authentication (who you are) differs from Authorization (what you may do).** A partner with a valid shared secret is not automatically allowed to view every order or delete every document.

## 10. When to Use the Spring Security Callback Handler?

Spring-WS includes `SpringSecurityPasswordValidationCallbackHandler` in package:

```java
import org.springframework.ws.soap.security.wss4j2.callback.SpringSecurityPasswordValidationCallbackHandler;
```

This handler integrates with `UserDetailsService` and can populate the Spring Security context per Spring-WS documentation. Skeleton configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.ws.soap.security.wss4j2.callback.SpringSecurityPasswordValidationCallbackHandler;

@Bean
public SpringSecurityPasswordValidationCallbackHandler
        partnerPasswordValidation(UserDetailsService userDetailsService) {
    SpringSecurityPasswordValidationCallbackHandler handler =
        new SpringSecurityPasswordValidationCallbackHandler();
    handler.setUserDetailsService(userDetailsService);
    return handler;
}
```

**This only wires Spring Security; it does not automatically support every hash format.** When using `PasswordText` with salted password hashes, verify how the handler and `PasswordEncoder` actually compare passwords without storing raw secrets. When using `PasswordDigest`, ensure the server has a shared secret/password-equivalent compatible with the OASIS formula; a database row containing `BCrypt` is generally **insufficient**.

For modern requirements like external IAM, SSO, OAuth, mTLS, or signature-based identities, cramming everything into UsernameToken `UserDetailsService` may no longer be the best architecture. Align authentication methods and token profiles explicitly in WSDL/WS-SecurityPolicy and integration architecture.

## 11. Can a UsernameToken Be Signed or Encrypted?

**Yes**, but those are **additional security actions**, not an implicit feature of `PasswordDigest`.

| Control | Protects | Does NOT automatically protect |
| --- | --- | --- |
| **UsernameToken PasswordText** | Proves shared credential if verifier is sound. | Confidentiality, replay, Body integrity. |
| **UsernameToken PasswordDigest** | Proves knowledge of shared secret via digest; supports nonce/Created replay checks. | Confidentiality, Body integrity, authorization. |
| **TLS** | Confidentiality and integrity of data over **each TLS hop**. | E2E integrity across TLS-terminating SOAP intermediaries, resource authz. |
| **mTLS** | Mutual certificate identity verification at transport layer. | Business permissions or end-to-end signed Body. |
| **WS-Security XML Signature** | Integrity/authenticity of **signed nodes** and key identity after trust validation. | Confidentiality of plaintext Body or unsigned nodes. |
| **WS-Security XML Encryption** | Confidentiality of **encrypted XML parts**. | Sender identity/authorization unless paired with auth/signature. |
| **ReplayCache + freshness** | Blocks token/nonce reuse within window when operated properly. | Long-term idempotency or replacing signatures/authorization. |

### 11.1. When the SOAP Body Must Be Protected by Signature

A message may contain both UsernameToken and `ds:Signature`. Still, **merely seeing `Signature` is not enough**:

- The signature must be **cryptographically verified** against a valid trust anchor/certificate.
- `Reference` elements must point to the exact **SOAP Body/Headers** the application actually reads.
- Never verify one node and consume a second unsigned node via XML Signature wrapping.
- When multiple security headers exist, check actor/role/mustUnderstand and processing policies.
- Modifying the Body or attachments after verification breaks trust boundaries.
- XML canonicalization, ID uniqueness, and namespace handling must be tested on your exact WSS4J stack.

When end-to-end integrity across intermediaries is required, `UsernameToken PasswordDigest` alone is **insufficient**, even with fresh nonces and valid HTTPS.

### 11.2. When UsernameToken Needs Encryption Protection

If `PasswordText` crosses an environment with partially untrusted intermediaries, beyond hop-by-hop TLS you may need **WS-Security Encryption** to restrict who can decrypt the token/payload. Agree on encrypted element targets, algorithms, keys, and recipient roles. **Never** invent custom encryption on a field and stuff it inside `wsse:Password Type="#PasswordText"`, as partner clients will not follow a custom undocumented contract.

### 11.3. UsernameToken Does Not Replace Certificates and Trust Policies

UsernameToken typically authenticates a shared secret; it does not carry a CA-signed X.509 certificate proving a digital signature. Using **certificate-based signatures** or mTLS is a separate mechanism with its own truststore, key usage, chain, hostname/subject policy, and rotation. Never lump certificate errors into "UsernameToken password wrong."

## 12. Minimum Negative Test Suite for UsernameToken

A test verifying only that the client sends a `wsse:UsernameToken` tag is **insufficient**. The most dangerous bugs involve forged tokens, stale tokens, and verified tokens whose identity is mishandled by business services.

### 12.1. Layered Test Matrix

| Test case | Input | Security expectation |
| --- | --- | --- |
| **Valid digest** | Registered username; valid digest; fresh nonce; Created in window. | Resolves right principal; proceeds if authorized. |
| **Valid PasswordText per policy** | Correct text over HTTPS with required replay fields. | Accepted **only if** operation policy permits PasswordText. |
| **Missing Security Header** | Schema-valid SOAP Body, no `wsse:Security`. | **Rejected** when endpoint mandates UsernameToken; service never runs. |
| **Missing UsernameToken** | Empty `wsse:Security` or missing required token. | Rejected; HTTP TLS is not treated as replacing the token. |
| **Unknown username** | Username absent from credential store. | Rejected without leaking user existence in detailed errors. |
| **Wrong PasswordText** | Text differs from shared secret. | Rejected; business logic never runs. |
| **Wrong digest** | Single-char edit in Base64 digest keeping nonce/Created. | Rejected; no silent fallback to "try PasswordText." |
| **Wrong nonce bytes** | Modified raw nonce keeping old digest. | Rejected because digest no longer matches. |
| **Wrong Created bytes** | Single-char edit in timestamp keeping old digest. | Rejected because digest input changed. |
| **Duplicate nonce** | Re-sending exact same token within freshness window. | Replay rejected even though password/digest are valid. |
| **Stale Created** | Token outside agreed TTL. | Rejected without extending window indefinitely. |
| **Future Created** | Token beyond allowed clock skew. | Rejected. |
| **Missing nonce** | Digest computable yet Nonce omitted. | **Rejected when policy requires Nonce**. |
| **Missing Created** | Digest and Nonce present yet Created omitted. | **Rejected when policy requires Created**. |
| **Wrong Nonce EncodingType** | Not Base64Binary per profile/policy. | Rejected or handled with profile error; never guessed. |
| **Malformed Base64** | Undecodable `Nonce`/`PasswordDigest` data. | Safely rejected; raw token never logged. |
| **Unknown Password Type** | `Type` URI outside allowed profile. | Rejected; no silent lenient custom type handling. |
| **Spoofed WSSE namespace** | Local name `UsernameToken` with wrong namespace URI. | Not treated as a valid security token. |
| **Multiple UsernameTokens** | Two principals/tokens in one Security header. | Never pick one arbitrarily; policy must govern or reject. |
| **Wrong Header role/actor** | Token inside Security header targeting a different SOAP role. | Never authenticate a principal meant for another node. |
| **PasswordText on digest-only endpoint** | Type downgraded from digest to text. | Downgrade rejected when contract mandates digest-only. |
| **Invalid XSD Body with valid token** | Body missing required field. | XSD validator rejects; auth success is not business success. |
| **Unauthorized resource** | Valid token requesting another account's order. | Authorization rejects without leaking data. |
| **SOAP Body modified after auth** | Token intact, `orderId` modified. | If policy requires end-to-end integrity, signature checks must block. |
| **Replay cache disconnected** | Redis/cache unreachable. | **Fail closed** per policy; never disable replay detection for "availability." |
| **Cross-node replay** | Token accepted on node A replayed to node B. | B also rejects with proper distributed cache. |

**Test design rule:** each case should mutate **a single security condition**, confirming which validator actually triggered. A request with a bad digest, expired TTL, and bad XSD fails to prove replay detection works because it gets rejected early on the first error.

### 12.2. "Valid Token" Tests Must Verify the Application Principal

Once WSS4J accepts a SOAP request, verify further:

1. Principal receives the exact authenticated identity/tenant/realm.
2. Application service ignores any self-asserted `<userId>` inside the SOAP Body.
3. Authorization for the operation and order/document is checked.
4. Disabled/revoked/expired accounts are denied access.
5. No security failure is swallowed into an empty success SOAP response.

With Spring Security, tests must inspect **the actual authentication context on the request thread**. Seeing the callback handler execute or seeing a username in the SOAP Header is not enough.

### 12.3. Do Not Let Mock Tests Create a False Sense of Anti-Replay

Building a SOAP XML fixture with Nonce/Created and calling `MockWebServiceClient` once only proves **the XML has the expected structure**. To test replay:

- Generate one valid token (ideally via **WSS4J client**).
- Send that exact token **twice** within the window without changing Nonce/Created/digest bytes.
- Verify the first call succeeds (if authorized) and the second fails.
- In multi-node tests, route the two calls to different nodes.
- With cluster caches, test node restarts, cache disconnects, and concurrent requests.
- Do not accidentally let a client interceptor generate a **fresh token** on the second call, because then **it is no longer a replay test**.

## 13. Spring-WS Tests: Separating SOAP-Level from HTTP-Level

Spring-WS provides `MockWebServiceClient` for servers and `MockWebServiceServer` for clients. They are valuable for testing **SOAP Headers/Bodies and interceptors**, yet do not replace HTTPS transport, certificate chains, proxies, or real partner tests.

### 13.1. Server-Side: Request Missing UsernameToken

A server test can use `RequestCreators.withSoapEnvelope` to send a **full Envelope** instead of only a Body:

```java
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;
import static org.springframework.ws.test.server.RequestCreators
    .withSoapEnvelope;
import static org.springframework.ws.test.server.ResponseMatchers
    .clientOrSenderFault;

MockWebServiceClient mock =
    MockWebServiceClient.createClient(applicationContext);

StringSource missingToken = new StringSource("""
    <soap:Envelope
      xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
      xmlns:ord="https://example.com/orders/v1">
      <soap:Body>
        <ord:GetOrderRequest>
          <ord:orderId>ORD-000123</ord:orderId>
        </ord:GetOrderRequest>
      </soap:Body>
    </soap:Envelope>
    """);

mock.sendRequest(withSoapEnvelope(missingToken))
    .andExpect(clientOrSenderFault());
```

In a Spring-WS test with **a live registered validator requiring the Security Header**, this request is expected **not to execute business logic**. Verify fault category/matchers on your exact stack; some security errors route via exception resolvers while malformed messages fail before the dispatcher.

**This is an illustrative JUnit integration test body**; `applicationContext` must include the dispatcher, SOAP factory, security interceptor, endpoint, and mocked services. Add Mockito/spy assertions confirming **the business service was never called** and no business data was returned. `clientOrSenderFault()` alone does not verify a specific WS-Security Fault detail.

### 13.2. Client-Side: Verifying the WSS4J-Generated SOAP Header

`MockWebServiceServer` can verify that outgoing SOAP messages include a `wsse:Security` Header:

```java
import javax.xml.namespace.QName;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;
import static org.springframework.ws.test.client.RequestMatchers.soapHeader;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

MockWebServiceServer server =
    MockWebServiceServer.createServer(securedOrderClient);

QName wsseSecurity = new QName(
    "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd",
    "Security");

server.expect(soapHeader(wsseSecurity))
    .andRespond(withPayload(new StringSource("""
        <ord:GetOrderResponse
          xmlns:ord="https://example.com/orders/v1">
          <ord:orderId>ORD-000123</ord:orderId>
          <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
        """)));

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-000123");
securedOrderClient.marshalSendAndReceive(
    "https://api.example.com/ws", request);
server.verify();
```

This is an **illustrative test body**, assuming `securedOrderClient` uses `Wss4jSecurityInterceptor` from Section 8, schema-valid JAXB request/response types, and wired beans. `soapHeader(wsseSecurity)` checks only that **the SOAP Header exists**—it does not prove the PasswordDigest is accurate, the nonce is unique, freshness holds, TLS is configured, or a WSS4J server accepts the token. Follow up with a real server validator test to verify cryptographic/shared-secret authentication.

### 13.3. Testing the Real Security Layer Without Logging Real Passwords

In an integration environment using HTTPS/mTLS with test certificates, you can:

1. Call the service with a `WebServiceTemplate` configured with the WSS4J securement interceptor.
2. Use a dedicated test account provisioned from a test secret manager.
3. Verify success by **principal and permissions**, without printing the SOAP Header.
4. Change the test password → authentication fails, domain service not invoked.
5. Toggle/exercise the replay cache in an isolated test environment to prove replay tests catch duplicates.
6. Test expired certificates/wrong hostnames: requests may fail **before the SOAP stack runs**, never forcing a SOAP Fault.

Note that **TLS/certificate tests do not replace** XML Signature tests when end-to-end integrity is needed. Conversely, mocking SOAP Headers tells you nothing about whether HTTPS verifies server certificates properly.

## 14. WS-Security SOAP Faults: Never Leak Internal Causes

When UsernameToken is invalid, missing, or expired, the server can return a **WS-Security SOAP Fault** appropriate to the SOAP version and security handler. Detail codes/names may include `wsse:FailedAuthentication`, `wsse:InvalidSecurity`, timestamp errors, or others depending on profile/stack.

**Do not force every failure into one generic Fault code regardless of cause.** Important integration rules:

- SOAP 1.1 Faults use `faultcode`, `faultstring`, and `detail` per protocol.
- SOAP 1.2 Faults use `env:Code`, `env:Reason`, `env:Detail`, and optional `Subcode`.
- HTTP transport may return errors **without a SOAP Envelope** when TLS/gateways/parsers fail.
- Clients must distinguish authentication/WS-Security errors, SOAP business Faults, and transport failures.
- **Business endpoints must not execute** when security validation fails.
- Public error messages must never expose whether a username exists, partial password/digest matches, cached nonces, stack traces, vault locations, or internal truststore paths.

### 14.1. Illustrative SOAP 1.1 Security Fault Example

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Security validation failed</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

**Do not assume this is the exact default XML generated by every WSS4J version.** Some security faults carry distinct QNames/subcodes. The example illustrates **a safe public message** for clients without putting raw tokens in `detail`. Do not reject valid WSS4J faults merely because their string differs from `"Security validation failed"`.

### 14.2. Logging and Telemetry for UsernameToken Errors

The server can record **safe metadata**:

```text
event=ws_security_auth_failed
operation=GetOrder
soap_version=1.1
public_error=AUTHENTICATION_FAILED
correlation_id=req-20261127-001
transport=tls
duration_ms=23
```

**Never log:** `wsse:Password` (even when Type is Digest), `wsse:Nonce` (unless masked/encrypted under strict diagnostic rules), full SOAP Envelopes, HTTP Authorization, raw credentials, shared secrets, private keys/certs, or stack traces containing secrets. In metrics, use bounded error codes like `AUTHENTICATION_FAILED` instead of usernames/tokens/digests as labels.

Track authentication failure rates, rejected replays, clock skew, cache errors, account lockouts, and security handler latency; avoid creating oracle channels for attackers via differing public error messages.

## 15. PasswordDigest Does Not Protect Business Data: A Case Study

Suppose a client sends:

```text
SOAP Body:
    <ord:CancelOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
    </ord:CancelOrderRequest>

SOAP Header:
    wsse:UsernameToken
      Username=partner-A
      PasswordDigest=D
      Nonce=N
      Created=T
```

Server-side WSS4J verifies `D` is valid for `N`, `T`, and Partner A's shared secret. That proves only that **Partner A's token was valid** at verification time. It **does not** prove `ord:orderId` was not modified by an intermediary able to edit the SOAP Body, or that Partner A is authorized to cancel order `ORD-000123`.

### 15.1. Vulnerability When Conflating Authentication with Authorization

A flawed endpoint might do:

```java
// ANTI-PATTERN: Never verifies the order belongs to the authenticated partner.
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "CancelOrderRequest")
@ResponsePayload
public CancelOrderResponse cancel(
        @RequestPayload CancelOrderRequest request) {

    return orders.cancelAnyOrder(request.getOrderId());
}
```

Even with a valid token, Partner A could submit an `orderId` belonging to Partner B. The fix is requiring an **authenticated principal** and per-resource authorization in the application service:

```java
// Illustrative logic: principal must come from verified security context.
public CancelOrderResponse cancel(
        CancelOrderRequest request,
        AuthenticatedPartner partner) {

    return orders.cancelOrderForPartner(
        request.getOrderId(), partner.partnerId());
}
```

`AuthenticatedPartner` and `orders` are illustrative domain abstractions. Never extract `partnerId` from an unverified SOAP Body or HTTP header. If the contract requires protection against body tampering across intermediaries, also apply **XML Signature** over the right Body and trust policy.

### 15.2. Vulnerability of Replaying a Valid Token

Suppose an attacker captures a `CancelOrder` SOAP request with a valid token and resends it. If:

- The nonce is accepted again;
- `Created` is still within the freshness window; and
- The server does not enforce a distributed replay cache;

then the digest **remains valid**. If `CancelOrder` has side effects and lacks idempotency, a replayed request causes unintended mutations.

**Two independent barriers are needed:**

1. **UsernameToken nonce/replay policy** blocking token reuse within the window.
2. **Idempotency/transactional contract** protecting operations against duplicates outside the window, client-timeout retries, or distinct valid requests carrying the same business intent.

### 15.3. Debugging When Clients Report "Invalid Password"

Never immediately change `shared-secret` upon receiving a security Fault. Investigate layer by layer:

```mermaid
flowchart TD
    A["Server rejects UsernameToken"] --> B{"SOAP Header/WSSE QNames valid?"}
    B -->|No| C["Check namespace, soap role, mustUnderstand, Password Type"]
    B -->|Yes| D{"Password/digest matches profile?"}
    D -->|No| E["Check secret store, realm, byte encoding, Base64 nonce, Created"]
    D -->|Yes| F{"Created within TTL/skew window?"}
    F -->|No| G["NTP, clock drift, timestamp policy"]
    F -->|Yes| H{"Nonce fresh, distributed cache working?"}
    H -->|No| I["Replay, cache TTL/eviction/race, and node routing"]
    H -->|Yes| J{"Principal authorized for operation/resource?"}
    J -->|No| K["Authorization/domain policy"]
    J -->|Yes| L["Inspect SOAP Body, XML Signature, XSD, and runtime handler"]
```

A generic public error like "Security validation failed" can have many causes; restricted internal logs with correlation IDs aid diagnosis without leaking secrets to callers.

## 16. Common UsernameToken Configuration Failures

| Symptom | Possible cause | Diagnosis and fix |
| --- | --- | --- |
| SOAP Header has UsernameToken yet server rejects | Wrong `validationActions`, callback, password type, namespace, or role. | Check WSS4J pipeline, XSD-independent WSSE QNames, and policy. |
| `PasswordText` works, `PasswordDigest` fails | Server secret mismatch; salted hash used instead of secret; wrong nonce/Created bytes. | Check OASIS formula; inspect provider/callback without printing secrets. |
| Valid username yet unauthorized | Authentication differs from authorization. | Resolve trusted principal and enforce ACL/tenant/resource checks. |
| Client uses BCrypt hash as `PasswordDigest` shared secret | Sides lack matching raw secret; risk of turning hash into bearer credential. | Govern shared secrets per profile or switch to PasswordText/TLS + proper verifier. |
| Digest fails only with Unicode characters | Default OS charset used or mismatched normalization. | Enforce UTF-8 bytes per profile; test Unicode vectors. |
| Digest fails due to Nonce | Hashing Base64 text instead of decoded bytes, or wrong EncodingType. | Decode nonce bytes before hashing; let WSS4J handle it. |
| Digest fails due to Created | Reformatting `Z` ↔ offset after computing digest. | Use the **exact lexical text bytes** sent on the wire. |
| Replayed requests accepted | Missing cache, local per-node cache, wrong TTL, disabled validation. | Enable/test ReplayCache, shared store, fail closed, collision/race tests. |
| Fresh requests flagged as replay | Reused static nonce, cache key collision, or frozen test clock. | Generate random nonce per message; never use static fixtures in production. |
| Fresh timestamps marked "expired" | Clock drift, too-short TTL, or slow queues/network. | Sync clocks, tune skew/window per SLA without widening infinitely. |
| Schema-valid SOAP Body yet security fails | XSD validation does not replace WS-Security. | Test security handler and business mapping separately. |
| Valid token yet XML Body altered | Digest does not sign Body; untrusted intermediary. | Apply XML Signature to required parts and verify target nodes. |
| Missing UsernameToken still executes endpoint | Interceptor not attached to endpoint; bad skip-validation/header config. | Test missing-header case and assert domain service is never called. |
| Upgrade breaks replay-cache setter compilation | API changed between 4.1.4 and older releases. | Check exact Javadoc, configure supported WSS4J equivalent, never drop replay checks. |
| Duplicate WSSE Headers/ambiguous principal | Client sends multiple `wsse:Security` or UsernameTokens. | Enforce role/policy, reject ambiguity, never blindly pick the first token. |
| SOAP 1.2 client hits version mismatch | Wrong Envelope/message factory/Content-Type. | Fix SOAP 1.2 binding separately; do not tweak UsernameToken password. |
| PasswordText with Nonce & Created still allows replay | Checking password only, ignoring replay/time. | Explicitly configure replay policy and test re-sending the **same token**. |
| SOAP Fault leaks username or hash | Error mapping copies exception messages or raw headers. | Sanitize Faults; restrict logs; return generic public codes and correlation IDs. |
| HTTP `401` with no SOAP Fault | HTTP auth/proxy/TLS rejected before Spring-WS. | Separate HTTP transport security from SOAP WS-Security. |
| Unavailable cache lets requests succeed | System "fails open" on Redis/cache errors. | Switch to fail-closed per policy; add metrics/alerts. |
| Client reports invalid Signature despite valid PasswordDigest | Misconfigured XML Signature/KeyInfo/ID/WS-SecurityPolicy; digest is independent. | Test signed references, truststore, canonicalization, and signature wrapping. |

### 16.1. Safe Diagnostic Data

To distinguish errors without leaking credentials, internal logs can record:

```text
operation=GetOrder
soap_version=1.1
has_security_header=true
has_username_token=true
password_type=PasswordDigest
has_nonce=true
has_created=true
security_outcome=rejected
reason_category=replay_or_freshness
correlation_id=req-20261127-001
```

**Never log literal UsernameTokens/digests/nonces into general logs.** When debugging cryptographic interoperability, use **dummy test credentials** in an isolated environment—never production tokens—and never share raw SOAP Headers with unauthorized teams.

### 16.2. WSDL/WS-SecurityPolicy Mismatch Signals

If a partner requires `PasswordDigest + Nonce + Created` while a client sends `PasswordText`, never weaken server policy to "accept all password types" as a fix. First check:

1. What is the **mutually signed-off** security policy?
2. Do WSDL/WS-Policy declare the required token profile/transport/signature accurately?
3. Is the client actually configured with WSS4J on the right template/factory?
4. Is the server security interceptor active for the target operation/role?
5. Does the replay cache work across all nodes?

**Having matching JAXB classes does not prove UsernameToken is correct.** Security Headers are outside the business payload matched by `@PayloadRoot`.

## 17. Contract-First and WS-SecurityPolicy

**XSD** defines the business SOAP Body; **WSDL** defines operations, messages/bindings/services; **WS-SecurityPolicy** expresses requirements like UsernameToken, transport protection, signed parts, or encryption. These are **complementary** contract layers.

### 17.1. Policies to Agree Upon Before Writing Code

| Item to agree upon | Example |
| --- | --- |
| SOAP protocol | SOAP 1.1 over HTTPS, or dedicated SOAP 1.2 binding. |
| Authentication mechanism | UsernameToken PasswordDigest, or PasswordText over TLS. |
| Token profile/version | UsernameToken Profile 1.0/1.1.1 supported by partner stack. |
| Nonce and Created mandatory? | Both required; block requests missing either per policy. |
| Freshness & future clock skew | Short bounded window with NTP synchronization. |
| Replay cache | Shared across instances; explicit TTL and failure mode. |
| SOAP Header role/mustUnderstand | Which node processes `wsse:Security`, and is understanding mandatory? |
| Additional security actions | Body signature, token/data encryption, X.509 certificate trust. |
| Credential provisioning/rotation | Per partner, secret manager, bounded revocation overlap. |
| Error contract | WS-Security Fault, SOAP 1.1/1.2 behavior, and HTTP proxy errors. |
| Authorization | Tenant/resource scopes; never treat username string as full permission. |
| Auditing & rate limits | Token-free logs, brute-force and DoS protections. |

A WSDL generated from XSD via `DefaultWsdl11Definition` **does not automatically publish a full WS-SecurityPolicy**. When partners need policy metadata, manage WSDL/Policy attachments or integration specs and test client codegen/interoperability. Likewise, writing a valid policy document does not automatically wire `Wss4jSecurityInterceptor` into the server.

### 17.2. Difference Between SOAP Header Policy and XSD Validation

Example request:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
    <ord:orderId>ORD-123456</ord:orderId>
</ord:GetOrderRequest>
```

This payload satisfies the `GetOrderRequest` XSD even when the SOAP Header **lacks UsernameToken**. A Body XSD validator inspects only the payload and passes it; security requirements must be enforced independently by WS-Security processing.

Conversely, a valid UsernameToken does not exempt the request from `orderId` pattern validation or order-access permissions. Maintain **both test suites**: security negative tests and schema/business negative tests.

### 17.3. Cross-Platform Producer/Consumer Compatibility

| Producer/client | Server/consumer | Risks to test |
| --- | --- | --- |
| Spring-WS 4.x + WSS4J | Spring-WS 4.x | Namespace, Type URI, Nonce/Created, replay cache, callbacks. |
| Legacy Spring-WS 3.x | Spring-WS 4.x Jakarta | APIs differ while wire profile must remain compatible; check strict BSP and defaults. |
| Legacy .NET WCF | Spring-WS | PasswordText vs. digest policy, timestamp/skew, username realm, WS-Policy profile. |
| Java CXF | Spring-WS | WSS4J versions/action ordering, UsernameToken validation, signatures/roles. |
| SOAP 1.1 client | SOAP 1.2-only server | Envelope/Content-Type and SOAP Fault version mismatch, not just passwords. |
| New partner | Server with BCrypt-only credential DB | PasswordDigest cannot verify without an appropriate shared equivalent. |
| New multi-node server | Legacy client sending valid tokens | Replay cache must be shared; test under load balancing. |

When upgrading Spring-WS or switching SAAJ ↔ AXIOM, do not test only "valid request → 200." Test **invalid tokens, replays, clock skew, SOAP Faults, signed Bodies, and MTOM/attachments if used** with real clients or harnesses representing un-regenerated legacy clients.

## 18. Operational Security: Rate Limiting, Parsers, and Secrets

### 18.1. UsernameToken Can Be Brute-Forced, Not Only Replayed

Even when a server checks Nonce/Created and digests per profile, an attacker can:

- Send numerous UsernameTokens guessing usernames/passwords.
- Supply fresh nonces to bypass the replay cache because each is a **distinct token**.
- Exploit accounts with weak shared secrets or secrets reused from test environments.
- Perform offline cracking against captured tokens if secrets are weak.
- Flood the replay cache with unique nonces to exhaust memory/quotas.

Enforce **rate limiting, controlled account lockout/throttling, monitoring, strong secrets, circuit-breakers/cache quotas, and auth policies**. A replay cache is not an anti-brute-force control. Switching low-entropy password-equivalents from PasswordText to PasswordDigest does not fix password-guessing risk.

### 18.2. XML Parsers and SOAP Headers Must Be Bounded

Because WS-Security processes XML, parser/MIME risks exist before WSS4J even validates:

- XXE/DTD/entity expansion if parsers are unhardened;
- Huge Security Headers, excessive UsernameTokens, or deeply nested namespace blocks;
- Oversized nonces/passwords, malformed Base64 causing large allocations;
- XML Signature wrapping, duplicate `wsu:Id`, and ambiguous node references;
- Multiple SOAP Header blocks targeting different actors/roles;
- Unbounded SOAP attachments/MTOM at transport/middleware.

Enforce quotas on **HTTP request bytes, header bytes, XML depth/nodes, token lengths, nonce cache capacity, and processing time**, alongside WSS4J XML security settings. Never enable "allow all external entities" in an XML parser to resolve namespace/WSSE prefix issues.

### 18.3. Multi-Layer Security Policy

```text
Client
  ├─ Secret manager / certificate material (least-privilege access)
  ├─ WSS4J securement (UsernameToken + optional Signature/Encrypt)
  └─ HTTPS/mTLS client
             ↓
Edge / reverse proxy
  ├─ TLS verification / rate limit / body size / auth policy
  └─ Trusted forwarding to backend
             ↓
Spring-WS server
  ├─ SOAP factory / hardened XML parser
  ├─ WSS4J validation + replay cache
  ├─ XSD validation / endpoint mapping
  └─ Authenticated principal → authorization/business
             ↓
  SOAP success or Fault + telemetry/redaction
```

This shows **responsibility layering**, not a rigid middleware sequence when encryption/signatures are present. Complete security controls must ensure downstream layers **never consume content unverified by upstream layers**.

### 18.4. Safe Incident Recovery During Secret Rotation

When credential rotation breaks traffic:

1. Verify the active principal/secret version in the secret manager via authorized ops channels.
2. Use correlation IDs to compare redacted client/server logs.
3. Verify token Type, Created, nonce policy, and clock synchronization.
4. If old/new secrets must coexist temporarily, configure a **bounded overlap window** and revoke the old secret on deadline.
5. Test both old and new clients against the published contract.
6. Never disable replay/clock checks or TLS/certificate verification just "to get traffic flowing again."

When the replay cache is unavailable, prefer **failing closed and alerting**. If business continuity genuinely demands a degraded mode, that is an architectural security decision requiring prior sign-off—never a `catch(Exception){return true;}` inside a callback.

## 19. UsernameToken Design and Implementation Checklist

### Contract and SOAP Structure

- [ ] Clearly separate **HTTP Authorization** from `wsse:Security/wsse:UsernameToken` in the SOAP Header.
- [ ] WSDL/WS-SecurityPolicy and partner specs explicitly pick **PasswordText vs. PasswordDigest** per UsernameToken Profile.
- [ ] SOAP 1.1/1.2 Envelope, Header role/actor, `mustUnderstand`, and Content-Type/action are verified independently.
- [ ] `wsse`/`wsu` namespace URIs, `Password/@Type` URI, and `Nonce/@EncodingType` match the profile.
- [ ] Never embed passwords or security fields inside business XSD DTOs like `GetOrderRequest.password` as a substitute for WS-Security.
- [ ] `@PayloadRoot` matches QNames while protected endpoints still enforce WSS4J validation.

### Authentication and Password Protection

- [ ] Client generates UsernameTokens via WSS4J/framework, never hand-concatenating XML or custom production security algorithms.
- [ ] `PasswordText` is used only per policy and protected by **verified TLS** plus gateway/log protections.
- [ ] `PasswordDigest` is understood as `Base64(SHA-1(rawNonce + UTF8(Created) + UTF8(sharedSecret)))`, **not XML Encryption**.
- [ ] Never share salted BCrypt/Argon2id hashes with clients as password equivalents without security review.
- [ ] If the server uses one-way password hashing, PasswordText verification/PasswordEncoder behavior is thoroughly tested.
- [ ] Secrets are strong, unique per partner and environment, stored in a secret manager, and rotated/revoked regularly.
- [ ] Password digests are never treated as proof of **SOAP Body integrity** or authorization.
- [ ] Never log `wsse:Password`/digests, Nonces, raw tokens, HTTP Authorization, or secrets.

### Nonce, Created, and Replay

- [ ] Each UsernameToken gets a **fresh random Nonce**, never reused.
- [ ] `Created` obeys clock/UTC policy, with enforced freshness and future-skew bounds.
- [ ] When contracts require both Nonce and Created, tests **reject messages missing either**.
- [ ] Server validates digests using exact **byte representations**, not Base64 nonce text or altered Created lexical forms.
- [ ] ReplayCache is wired to the right validation interceptor and **actually executes**.
- [ ] Multi-node deployments use a distributed cache; TTL is no shorter than the required replay window.
- [ ] Cache failures/evictions/races never **fail open**; replayed tokens fail across all nodes.
- [ ] Tests cover altering nonces/Created, re-sending identical tokens, and clock skew.
- [ ] Operations with side effects enforce **idempotency** separately from the replay cache.

### Spring-WS/WSS4J and Authorization

- [ ] `Wss4jSecurityInterceptor` is registered on **the exact request interceptor chain** for protected endpoints.
- [ ] `validationActions`, `securementActions`, and password types match the agreed profile.
- [ ] Callback handler beans retrieve credentials from trusted sources; no test passwords in source code.
- [ ] Never enable `skipValidationIfNoHeaderPresent` to bypass authentication on protected operations.
- [ ] `setValidationReplayCache` is used only on supporting Spring-WS versions; never extrapolate from another release's Javadoc.
- [ ] SOAP Header security executes before business logic trusts identity.
- [ ] Principal/tenant/roles come from **the authenticated security context**, never unverified XML `Username`.
- [ ] Operation/resource authorization is tested even with valid tokens.
- [ ] When E2E integrity is required, configure **Signature** over the right Body/Headers and certificate truststore.
- [ ] When confidentiality is required, evaluate Encryption/transport policies rather than mistaking digests for encryption.

### Testing and Operations

- [ ] Test **valid and invalid** PasswordText/PasswordDigest per policy, not just happy paths.
- [ ] Test missing WSSE Header, unknown Password Types, nonexistent users, malformed Base64, and wrong namespaces.
- [ ] Test stale/future Created, reused nonces, cross-node replays, and unavailable caches.
- [ ] Test un-regenerated legacy clients (Java/.NET) and SOAP 1.1/1.2 on supported bindings.
- [ ] Test XML Signature wrapping/duplicate IDs when policies use signatures, not merely checking for `ds:Signature`.
- [ ] Classify SOAP Faults vs. HTTP 401/403/TLS errors at the right layer without leaking secrets.
- [ ] Verify XML parsers, body/header size caps, rate limits, credential lockouts, TLS/mTLS, and certificate validation.
- [ ] Telemetry includes safe correlation IDs/metrics plus incident playbooks for credential rotation/cache outages.

## 20. Self-Check Questions

1. Why does `wsse:UsernameToken` live in the SOAP Header rather than inside the business SOAP Body defined by XSD?
2. How do HTTP `Authorization: Basic ...` and WS-Security `UsernameToken` differ in processing layer, policy, and behavior across intermediaries?
3. When `wsse:Password` has `Type=#PasswordText`, is the value always a user-entered password? Why is it still a sensitive credential?
4. Write out the `PasswordDigest` formula showing the exact order of raw nonce bytes, UTF-8 Created, and password.
5. Why must you never hash the Base64 characters of `wsse:Nonce`?
6. Why does using SHA-1 in the digest profile not mean "the password is encrypted"?
7. When changing `Created` from `2026-11-27T02:00:00Z` to an equivalent offset representation of the same instant, why can the old digest fail to match?
8. Does a valid PasswordDigest token prevent replay if the server stores no nonces?
9. Why is a single-node nonce cache insufficient behind a load balancer?
10. How do a freshness window and future clock skew differ?
11. Do `wsu:Created` inside UsernameToken and a standalone `wsu:Timestamp` action serve the exact same role?
12. Can a server storing only BCrypt salted hashes directly compute standard UsernameToken PasswordDigests? Why is this an architectural issue?
13. When provisioning a password-equivalent/hashed string to a client as a shared secret, what makes it a sensitive credential?
14. Does `setSecurementActions("UsernameToken")` automatically sign the SOAP Body?
15. How do `setValidationActions("UsernameToken")` and `validationCallbackHandler` differ from `securementActions`?
16. Is declaring `Wss4jSecurityInterceptor` as a Spring bean without registering it in `WsConfigurer` enough to protect requests?
17. If a token is valid yet the caller lacks permission to view an order, should the server succeed or block at which layer?
18. When should you use XML Signature or mTLS instead of relying solely on PasswordDigest?
19. Why can a request missing UsernameToken still be considered valid by an XSD Body validator?
20. Why might calling an endpoint twice with a default `WebServiceTemplate` **fail to test replay** if WSS4J generates a fresh nonce each time?
21. How do security Faults from WSS4J differ from business SOAP Faults and HTTP/TLS failures?
22. When upgrading Spring-WS from an older release to 4.1.4, why must you verify replay setters/APIs, Jakarta/JAXB/SAAJ packages, and WSS4J versions?

## 21. Hands-On Exercise: A GetOrder Integration with Anti-Replay

### Context

A partner sends `GetOrderRequest` to a Spring-WS SOAP service over HTTPS. The v1 contract mandates **UsernameToken PasswordDigest + Nonce + Created**; the server maintains **a distinct shared secret per partner**, and clients may be Java or .NET. Requests with invalid UsernameTokens must be rejected **before business logic**, and valid requests may access only orders owned by that partner.

### Part A — Contract and Token Generation

1. Author `GetOrderRequest`/`GetOrderResponse` XSD, SOAP 1.1 WSDL binding, and security requirements doc (Type URI, username realm, nonce, Created, freshness).
2. Configure `WebServiceTemplate` + SOAP 1.1 factory + JAXB/`Jaxb2Marshaller`.
3. Add outbound `Wss4jSecurityInterceptor` with `securementActions="UsernameToken"` and `securementPasswordType="PasswordDigest"`.
4. Use a **test** secret manager to supply username/secret; never print credentials to logs.
5. Send requests through mock client/server to verify `wsse:Security`, `UsernameToken`, `Nonce`, `Created`, and Type URI.
6. Verify server WSS4J accepts valid digests matching Nonce/Created/secret, then enforce order authorization by principal.

### Part B — Negative and Replay Tests

7. Alter one character in `PasswordDigest`, keeping all else identical → must be rejected.
8. Alter raw nonce bytes or Created while keeping the old digest → must be rejected.
9. Omit Security Header, UsernameToken, Nonce, or Created → verify rejections per policy.
10. Send stale or far-future `Created` tokens → rejected per freshness/skew.
11. Take **one pre-built valid SOAP Envelope in a test** and send it twice within the freshness window. The second attempt must be blocked by the replay cache.
12. Run two server instances behind a load balancer and send the same token to both nodes. Verify shared cache enforcement.
13. Shut down or simulate an unreachable cache **in an isolated test environment**; the system must fail closed.
14. Send PasswordText to a digest-only endpoint and digest to a text-only endpoint (if applicable) to test policy-downgrade resistance.

### Part C — Authorization, Faults, and Certificates

15. Use Partner A's valid token to access Partner B's order; return no data and leak no resource existence.
16. Configure safe public SOAP Faults; never include stack traces/passwords/digests/nonces in `detail`.
17. Test HTTP 401/403 and TLS certificate/hostname errors distinct from SOAP WS-Security Faults.
18. Add WS-Security Signature if the threat model requires body integrity across intermediaries; alter `orderId` after signing and confirm detection.
19. Test a valid token paired with an XSD-invalid SOAP Body to confirm auth success never skips schema validation.
20. Produce a test report listing: test name, input mutation, WS-Security validation, application invocations, SOAP Fault/HTTP status, replay cache hits, and security rationale.

**Success criteria:** tokens are generated and validated per profile; accepted nonces cannot be replayed; principals are resolved accurately and scoped by permissions; safe errors leak no secrets; TLS/certificates and Body signatures (if required) work; and version upgrades never broaden permissions or relax security policy.

## 22. Authoritative Standards and API References

The resources below are primary references for **exact versions and behavior**:

- [OASIS Web Services Security Username Token Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-UsernameTokenProfile-v1.1.1-os.html): namespace/type URIs, `PasswordText`/`PasswordDigest`, digest computation with nonce/Created/password, replay recommendations, and security considerations.
- [Spring Web Services Reference 4.1.4 — Securing Web Services](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `Wss4jSecurityInterceptor`, UsernameToken authentication, callback handlers, securement, and replay caches.
- [Spring-WS Wss4jSecurityInterceptor Javadoc 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): `setSecurementPasswordType`, `setSecurementUsernameTokenNonce/Created`, `setValidationCallbackHandler`, `setValidationReplayCache`, and security actions.
- [Spring-WS SpringReplayCache API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/cache/SpringReplayCache.html): integrating WSS4J replay caches with Spring Cache, TTL, and multi-host warnings.
- [Spring-WS ConcurrentMapReplayCache API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/cache/ConcurrentMapReplayCache.html): single-host in-memory replay cache.
- [Apache WSS4J User Guide](https://ws.apache.org/wss4j/user_guide.html): `WSPasswordCallback`, UsernameToken processing, and action/configuration differences across WSS4J generations.
- [Spring-WS RequestCreators API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/RequestCreators.html): `withSoapEnvelope` for full SOAP Header testing.
- [Spring-WS RequestMatchers API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatchers.html): `soapHeader` and SOAP client testing.

**Version update note:** The 4.1.4 Javadoc URLs serve as **specific reference points**, not proof that your system runs Spring-WS 4.1.4. When a project uses another version, inspect exact class/method signatures, WSS4J versions, Spring Security/JAXB/SAAJ packages, and run integration tests before copying configurations.

## 23. Summary

**UsernameToken** is an authentication mechanism based on user identity and a shared secret inside the **SOAP Header**. `PasswordText` carries a credential readable in plaintext SOAP XML; `PasswordDigest` carries a digest defined by OASIS:

```text
Base64( SHA-1( decodedNonceBytes + UTF8(Created) + UTF8(sharedSecret) ) )
```

**PasswordDigest is not encryption, does not stop replay without freshness and caching, does not sign the SOAP Body, and does not grant resource access.** An important trade-off is that the receiver usually needs a shared secret/password-equivalent to recompute the digest, unlike modern one-way BCrypt/Argon2id password-hash storage.

With **contract-first Spring Web Services**, design together **SOAP/WSDL security policies, WSS4J UsernameToken callbacks, secret provisioning/rotation, Nonce/Created, distributed replay caches, TLS/mTLS, signatures/encryption per threat model, XSD/JAXB, SOAP Faults, authorization, and interoperability tests**. Validate against **real SOAP messages and live transports**, never merely a Header tag or a single passing request.

**Remember:** password protection can never be reduced to switching `PasswordText` to `PasswordDigest`. A resilient enterprise SOAP system protects **secrets during provisioning/storage/transit**, detects **replayed requests**, verifies **exact content and identity**, and fails safely on any policy violation.
