# WS-Security Errors: Clocks, Keys, Certificates, and Protected Message Parts

## 1. Why Does WS-Security Fail Even When the SOAP Endpoint Works?

**Spring Web Services (Spring-WS)** builds contract-first SOAP services with XSD/WSDL, JAXB, endpoints, SOAP clients, and security interceptors. In production integrations, a request may reach the right URL and be accepted by the HTTP server, yet still be rejected before the endpoint runs because the Timestamp expired, UsernameToken is invalid, the signature fails verification, the certificate is untrusted, or content was altered after signing.

These failures are often lumped together as "security validation failed", even though the root causes sit in different layers:

- **Time:** clock skew, `Created` in the future, `Expires` in the past, inconsistent TTLs.
- **Keys:** wrong alias, private key cannot be loaded, wrong password callback, mismatched key/certificate.
- **Certificates:** untrusted chain, expired/revoked certificate, issuer/serial/thumbprint pointing to the wrong certificate.
- **Signatures:** wrong algorithm/canonicalization, unresolved reference URI, modified element, or verifier reading the wrong element.
- **Encryption:** wrong recipient certificate, incompatible key transport, wrong decryption private key.
- **Replay and tokens:** replayed nonce/Timestamp, replay cache not working, differing UsernameToken profiles.
- **Contract/policy:** the two sides disagree on which parts must be signed/encrypted or on the order of security actions.

This lesson focuses on identifying, diagnosing, and resolving these errors when integrating SOAP with Spring-WS, XSD/WSDL, and partner clients.

### Learning Objectives

After this lesson, you will be able to:
1. Distinguish WS-Security message security from TLS/mTLS transport security.
2. Identify the roles of `Timestamp`, `Created`, `Expires`, TTL, and clock skew.
3. Distinguish signing keys, verification certificates, encryption certificates, and decryption private keys.
4. Diagnose keystores/truststores, aliases, chains, expiry, and certificate rotation.
5. Read signature references and identify protected SOAP parts.
6. Distinguish signature validation from message decryption.
7. Inspect UsernameToken, nonce, replay cache, and clock skew.
8. Configure `Wss4jSecurityInterceptor` properly for inbound and outbound directions.
9. Collect diagnostics without logging secrets or full Security Headers.
10. Build a test matrix/runbook for WS-Security failures.

## 2. Where Does WS-Security Sit in the SOAP Request Flow?

TLS protects the connection between two network peers; WS-Security protects the SOAP message using tokens, signatures, encryption, and Timestamps. A request can pass TLS cleanly and still be rejected by WS-Security on the server.

```mermaid
sequenceDiagram
    participant C as SOAP Client
    participant T as TLS/HTTP
    participant W as Spring-WS MessageDispatcher
    participant S as Wss4jSecurityInterceptor
    participant E as Endpoint
    participant A as Application Service
    C->>T: HTTPS + SOAP Envelope
    T->>W: HTTP request decrypted
    W->>S: Parsed SOAP message
    S->>S: Validate Timestamp/Token/Signature
    S->>S: Decrypt protected content if configured
    alt Security validation fails
        S-->>W: Security exception / SOAP Fault
        W-->>C: Fault or transport response
    else Validation succeeds
        S->>E: Dispatch validated message
        E->>A: Business operation
        A-->>E: Domain result
        E-->>W: SOAP response
        W-->>C: Response
    end
```

| Boundary | Mechanism | Common Errors |
|---|---|---|
| TCP/HTTP | DNS, routing, connection | Connection refused, timeout |
| TLS | Server/client certificates, ciphers, hostname | Handshake/trust failure |
| SOAP parsing | Envelope/version/XML | Invalid SOAP, malformed XML |
| WS-Security | Timestamp, token, signature, encryption | Security validation failure |
| Endpoint mapping | QName/action | No endpoint found |
| Business logic | Domain validation | Business Fault |
| Response security | Sign/encrypt response | Securement/key/callback failure |

Identify which boundary failed before changing TTLs or disabling signature validation.

## 3. Timestamp, Created, Expires, and Clock Skew

A WS-Security `Timestamp` normally resides in the SOAP Header so the receiver can check freshness. A `Timestamp` may include `Created` and `Expires`. The receiver compares those values against the current time and its TTL/future-window policy.

### 3.1. Time Fields

| Field | Meaning | Problem When Wrong |
|---|---|---|
| Created | Time when the message was created | Too far in the future or too old |
| Expires | Time when the message expires | Already passed before the receiver validates |
| timeToLive | Maximum validity window per receiver policy | Server TTL is stricter than client's |
| futureTimeToLive | Tolerance window accepting a slightly future Created | Client clock is ahead of server's |
| clock skew | Clock drift between hosts | Valid sender rejected by receiver |

SOAP Header example:

```xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
  <wsu:Timestamp wsu:Id="TS-1">
    <wsu:Created>2026-11-27T09:30:00Z</wsu:Created>
    <wsu:Expires>2026-11-27T09:35:00Z</wsu:Expires>
  </wsu:Timestamp>
</wsse:Security>
```

This is an illustrative message; real values must be generated at runtime. Never copy a static `Timestamp` into production.

### 3.2. How Does Clock Skew Cause Errors?

Suppose the client's clock is 90 seconds faster than the server's. The client signs a message with `Created=10:01:30Z`; the server's current time is `10:00:00Z`. If the server only allows `Created` up to 60 seconds in the future, the request is rejected even though TLS and the signature are valid.

Conversely, a slow client clock or a message sitting in a queue too long can make `Created` too old or `Expires` already elapsed. Common situations:

- VM/container loses time-service synchronization.
- NTP/chrony is blocked after a host changes subnets.
- Laptop sleep/wake causes clock drift.
- Container uses host clock while chrony on the host is broken.
- JMS queue backlog or redelivery makes messages arrive late.
- A partner generates `Timestamp` in local timezone rather than UTC.
- Two sides serialize fractional seconds with different precision and round/truncate inconsistently.

### 3.3. NTP and UTC

Synchronize time on host/VM/container runtimes via NTP or chrony. Check both client and server, not just the application container. Log UTC timestamps and offsets; never interpret `Created` in local timezone.

Checklist: hosts synchronized; container runtime inherits accurate system clock; stable NTP source; never alter clocks manually in-process; `Timestamp` uses UTC/offset per profile; queue delays and retries stay within the freshness window.

Do not work around clock-sync or queue-backlog issues by setting a huge TTL. Large TTLs widen the replay window for stolen messages.

### 3.4. Configuring Timestamp Validation in Spring-WS

Spring-WS 4.1.x uses `org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor`. Validation actions can include `Timestamp`; `timestampStrict` and `timeToLive` control how the receiver evaluates time. WSS4J provides `futureTimeToLive` to tolerate minor clock skew.

```java
@Bean
Wss4jSecurityInterceptor timestampSecurityInterceptor(Crypto validationCrypto) {
    Wss4jSecurityInterceptor interceptor =
        new Wss4jSecurityInterceptor();

    interceptor.setValidationActions("Timestamp Signature");
    interceptor.setValidationSignatureCrypto(validationCrypto);
    interceptor.setTimestampStrict(true);
    interceptor.setTimeToLive(300);

    // Configure future timestamp tolerance using the WSS4J
    // configuration supported by the exact dependency version.
    return interceptor;
}
```

Exact API names and how `futureTimeToLive` is passed depend on the Spring-WS/WSS4J version. Check the Javadoc for your exact dependency line; do not assume WSS4J 1.x properties remain unchanged in 2.x/3.x. `timeToLive` is the receiver's freshness policy. Expired messages must be rejected. Only widen `futureTimeToLive` for controlled minor clock skew, never as a substitute for NTP.

### 3.5. Timestamp Precision and Expires Policy

`timestampPrecisionInMilliseconds` controls outbound `Timestamp` precision in `Wss4jSecurityInterceptor`. A peer with an older parser/profile may handle fractional seconds differently.

On mismatch: capture a redacted Header; compare `Created`/`Expires` and precision; confirm whether the partner requires `Expires`; check TTLs on both sides; configure compatible precision; never drop `Timestamp` validation merely over fractional seconds.

## 4. Keystore, Truststore, Certificate, and Private Key

In WS-Security, simply "having a certificate" is insufficient. You must know who owns the certificate, what purpose it serves, whether the private key is on the right side, and how the receiver trusts the certificate.

### 4.1. Distinguishing the Four Key Roles

| Activity | Who Uses Which Key? | Purpose |
|---|---|---|
| Sign request | Sender uses its own private key | Proves the message was signed by the private key holder |
| Verify request signature | Receiver uses sender's public certificate | Verifies signature and trust |
| Encrypt request for receiver | Sender uses receiver's public certificate | Only the receiver with the matching private key can open it |
| Decrypt request | Receiver uses its own private key | Recovers the symmetric content key and decrypts the message |

For responses, usage usually reverses. The server signs responses with the server's private key; the client verifies with the server's public certificate. When a client wants the server to return encrypted responses, the client provides its public certificate to the server; the server encrypts with that public key; the client decrypts with the client's private key.

**Never use the sender's private key to verify the sender's signature.** Verification uses the corresponding public key/certificate. Never use the receiver's public certificate to decrypt; decryption requires the matching private key.

### 4.2. Keystore and Truststore

- **Keystore:** typically holds private key entries along with certificate chains for the identity owned by the process, or keys/certificates for signing/decryption.
- **Truststore:** holds trusted certificates/CA certificates to verify peer identity/trust paths.
- **Crypto (WSS4J):** abstraction accessing keys/certificates for signing, verification, encryption, and decryption.
- **Alias:** entry name inside the store; not necessarily the certificate's subject/CN.

Depending on deployment, one store file may hold multiple roles, yet separating files/secrets by purpose reduces risk and simplifies rotation. Never treat a certificate sent by a partner inside a SOAP message as automatically trusted.

### 4.3. Key Ownership Diagram

```flowchart LR
    A["Client A"] -->|"Sign request: A private key"| M["SOAP message"]
    M -->|"Verify: A public cert trusted by B"| B["Server B"]
    A -->|"Encrypt for B: B public cert"| M
    B -->|"Decrypt: B private key"| M
    B -->|"Sign response: B private key"| R["SOAP response"]
    R -->|"Verify: B public cert trusted by A"| A
```

This is a common model; specific policies may require signatures/encryption in different directions. Build an ownership matrix and confirm it with the partner before configuring.

### 4.4. Checking Private Keys and Certificate Chains

When signature/decryption fails, check:

1. Is the keystore file/type readable at runtime?
2. Are the keystore and private-key entry passwords correct?
3. Does the alias exist and is its entry type `PrivateKeyEntry`?
4. Does the private key match the public key in the certificate chain?
5. Is the certificate within its `NotBefore`/`NotAfter` validity window?
6. Does the chain contain all intermediate CAs and the root trust anchor?
7. Do `Key Usage`/`Extended Key Usage` match the profile and policy?
8. Is the certificate revoked according to CRL/OCSP policy?
9. Is the runtime using the right mounted secret/version after rotation?
10. Are any pods/instances still holding the old key?

You can use `keytool` to inspect store metadata; never print private keys or passwords into shell history/logs:

```bash
keytool -list -v -keystore partner-keys.p12 -storetype PKCS12
```

Use a secret manager or an interactive protected prompt for passwords. Avoid passing plaintext passwords on the command line in CI, as process listings/build logs can leak them.

### 4.5. Certificate Chain and Trust

The sender's certificate may be embedded in the SOAP Security Header (e.g., `BinarySecurityToken`) or referenced via issuer/serial/thumbprint. The receiver must determine whether that certificate satisfies identity/trust policies.

A chain can be rejected due to a missing intermediate CA; untrusted root CA; expired/not-yet-valid certificate; incompatible Key Usage; partner rotating a certificate before the receiver updates; unreachable CRL/OCSP; or mistaking an embedded certificate in the message for a trust anchor.

**A certificate sent inside a message does not mean that certificate is trusted.** Trust must come from a separately managed truststore/PKI/pinning policy.

## 5. Crypto Configuration in Spring-WS/WSS4J

Spring-WS provides `CryptoFactoryBean` and WSS4J `Crypto` integration for operations requiring keystores/certificates. In Spring-WS 4.1.x, the interceptor lives in package `wss4j2` and uses `org.apache.wss4j.common.crypto.Crypto`.

### 5.1. Verifying Inbound Signatures

To validate a request signature, `validationActions` must include `Signature` and `validationSignatureCrypto` must point to a `Crypto` holding the sender's public certificate/CA trust policy.

```java
@Bean
CryptoFactoryBean partnerValidationCrypto(
        Resource partnerTrustStore,
        String trustStorePassword) {

    CryptoFactoryBean factory = new CryptoFactoryBean();
    factory.setKeyStoreLocation(partnerTrustStore);
    factory.setKeyStorePassword(trustStorePassword);
    return factory;
}

@Bean
Wss4jSecurityInterceptor inboundSignatureInterceptor(
        Crypto partnerValidationCrypto) {

    Wss4jSecurityInterceptor interceptor =
        new Wss4jSecurityInterceptor();

    interceptor.setValidationActions("Timestamp Signature");
    interceptor.setValidationSignatureCrypto(partnerValidationCrypto);
    return interceptor;
}
```

This is a skeleton; `Resource`/secret injection types must match the application. Some environments require CA chain trust, revocation checking, or custom certificate validation policies rather than simply loading a leaf certificate. Never blindly trust every certificate carried in a message.

### 5.2. Signing Outbound Messages

To sign an outbound request, configure securement action `Signature`, securement `Crypto`, private-key alias, and key password callback:

```java
Wss4jSecurityInterceptor outboundSigner =
    new Wss4jSecurityInterceptor();

outboundSigner.setSecurementActions("Timestamp Signature");
outboundSigner.setSecurementUsername("orders-signing-key");
outboundSigner.setSecurementPassword("key-password-from-secret-provider");
outboundSigner.setSecurementSignatureCrypto(signingCrypto);
```

Example aliases/credentials are illustrative. Never hard-code passwords in source code, committed YAML, or Docker images. Use secret injection; verify callback/key access logs never print secrets.

### 5.3. Outbound Encryption and Inbound Decryption

To encrypt a request for a partner, the client needs the partner's public certificate in encryption `Crypto` and configures the recipient certificate/key identifier per WSS4J. The partner decrypts with its own private key. When the server receives an encrypted request, validation/decryption `Crypto` must have access to the server's private key.

Exact property names and overloads vary by direction/version; verify against your pinned Spring-WS 4.1.x API. Never use a signing private key as a shortcut for a recipient's public certificate when policy separates key purposes.

### 5.4. Order of Security Actions

`Wss4jSecurityInterceptor` accepts `validationActions` and `securementActions` as a list of actions. Order matters and is enforced by the interceptor; the validation sequence must match how the peer constructed the message. `Timestamp Signature Encrypt` is not arbitrarily equivalent to `Encrypt Signature Timestamp`.

If a partner changes action ordering: capture a redacted message fixture; cross-check profile/policy and action order; verify `validationActions`; test with a real signed/encrypted fixture using test certificates. Never weaken strict action checking just to let messages pass without understanding the semantics.

## 6. Digital Signatures and SOAP Parts to Protect

XML Signature does not mean "the entire SOAP message is automatically protected". A Signature contains one or more `Reference` elements pointing to XML nodes; each reference is digested, and `SignedInfo` is signed. The receiver must verify the signature, reference digests, and trust of the signing certificate.

### 6.1. Signature Reference

A Signature can reference:
- SOAP Body.
- WS-Security Timestamp.
- SOAP Header blocks such as WS-Addressing `Action`/`To`/`MessageID`.
- Custom business headers such as `CorrelationId` or `Tenant`.
- Attachment references per supported profiles.

If the application routes based on a Header that is not signed, an attacker can alter the routing metadata while the Body signature stays valid. If a business decision relies on a header, policy should consider signing that header and the receiver must consume the exact verified value.

### 6.2. Valid Signature Yet Wrong Element Consumed

XML Signature Wrapping (XSW) is a class of attacks where the signature verifies one node while the application processes another node with the same name/ID or at a different position in the DOM.

Therefore, "signature verification passed" is insufficient if downstream code queries XML independently without tying it to the element verified by WSS4J. Use vetted security processing, block duplicate IDs, inspect signed element references, and ensure the application consumes the exact signed Body node.

Checklist:
- Never hand-roll an XML Signature verifier using arbitrary XPath.
- Never pick the Body node by finding the first descendant whose local name matches the operation.
- Never ignore Reference URI/ID resolution.
- Never accept duplicate `wsu:Id` values or ID ambiguity.
- Never deserialize from a DOM node different from the one protected by the security layer.
- Keep WSS4J/Santuario and XML parsers on supported versions with security updates applied.

### 6.3. Configuring Signed Parts

Spring-WS/WSS4J provides configuration for signature parts. The SOAP Body is commonly signed by default in standard setups, while critical business headers must be added with exact QName/namespace and syntax for your version.

Example policy targets:

| Part | Needs Signing? | Reason |
|---|---|---|
| SOAP Body | Yes | Protects operation payload |
| Timestamp | Yes | Prevents attackers from altering Created/Expires |
| WS-Addressing Action | Yes when routing depends on Action | Prevents altering operation/action |
| To | Yes when routing/recipient depends on To | Prevents altering destination |
| Correlation/business header | Per threat model | Protects metadata impacting business logic |
| UsernameToken | Per profile | Proves token integrity; protection method depends on profile |

Do not rely solely on XML prefixes; part references require exact QNames/namespaces. If `signatureParts` changes, test interoperability with each partner using raw signed messages and WSS4J validation.

### 6.4. Canonicalization and Algorithm Mismatch

XML Signature signs canonicalized XML, not the raw byte-for-byte original text. Differences in namespace declarations, whitespace, attribute serialization, and canonicalization transforms can alter the digest if sender and receiver do not process the same node/transform.

When signature verification fails:
1. Verify message bytes were not altered by a proxy/mediator after signing.
2. Compare Reference URIs and transforms.
3. Check the canonicalization algorithm.
4. Check that both sides support the signature and digest algorithms.
5. Verify the certificate/public key belongs to the right signer.
6. Confirm SOAP intermediaries did not rewrite signed Body/Headers.
7. Use a test message signed by the partner, never re-save it in an XML editor that alters formatting.

Do not downgrade algorithms to SHA-1/RSA v1.5 or disable signature verification just for an older partner stack; evaluate migration/security exceptions through an approved policy process.

## 7. XML Encryption and Decryption Errors

XML Encryption protects confidentiality of one or more SOAP parts. The typical model uses hybrid encryption: content is encrypted with a symmetric session key; the session key is encrypted for the recipient using the recipient's public key certificate.

### 7.1. Key Ownership and Encrypt/Decrypt Flow

1. Sender obtains the receiver's public certificate from verified trust/configuration.
2. Sender generates a symmetric content key.
3. Sender encrypts the SOAP part with a symmetric algorithm.
4. Sender encrypts the content key with the recipient's public key using a key transport algorithm.
5. Receiver uses its private key to decrypt the content key.
6. Receiver uses the content key to decrypt the SOAP part.

If the sender uses the wrong certificate, the receiver lacks the matching private key and decryption fails. If the receiver replaces its private key before older/queued messages are processed, those encrypted messages may become unreadable.

### 7.2. Common Causes

| Symptom | Cause |
|---|---|
| Cannot load private key | Wrong alias/password/key provider |
| No matching private key | Request encrypted for a different certificate/alias |
| Failed to decrypt data | Symmetric algorithm/key transport/reference mismatch |
| EncryptedKey not found | Key identifier/reference mismatch |
| Unsupported algorithm | Partner uses an algorithm/policy disallowed by runtime |
| Decrypted XML invalid | Reference/content transform issue or modified message |
| Response decrypt fail | Client lacks the private key for the recipient cert used |
| Works locally, fails in container | Different secret mount, keystore type/provider, or file permissions |

### 7.3. Key Transport Algorithms

Spring-WS 4.1.4/WSS4J disallows inbound RSA 1.5 key transport by default; configuration APIs allow re-enabling it only when mandatory for legacy peer compatibility. For outbound, Spring-WS documentation recommends RSA-OAEP when supported by the recipient. Never enable RSA 1.5 as a default workaround.

Inspect the algorithm URI inside `EncryptedKey`, policies on both sides, and provider-supported algorithms. Choose AES for content encryption and modern key transport per policy. Never write custom XML Encryption transforms.

### 7.4. Encryption Parts and Visibility

Encrypting the Body prevents routing/interceptors from reading the payload before decryption. Some metadata must remain visible (e.g., routing headers), while other parts require encryption/signing. Both sides must agree on:
- Encrypt the entire Body or only specific elements/content?
- Sign-then-encrypt or encrypt-then-sign?
- Which Headers must stay cleartext for routing?
- Which Headers must be signed against tampering?
- Are Fault responses signed/encrypted?
- Does an intermediate gateway need to read any metadata?

Sign/encrypt ordering and reference selection affect receiver processing. Check the WSDL/WS-Policy or partner security profile; never guess solely from client code.

## 8. UsernameToken, Nonce, and Replay Detection

`UsernameToken` can carry username, password text/digest, nonce, and `Created`. Peers must agree on password type and how nonce/`Created` are generated and verified. A `UsernameToken` password digest is not a general-purpose bearer token and does not replace TLS.

### 8.1. Common Errors

- Password callback returns the wrong password.
- The two sides disagree on `PasswordText` vs. `PasswordDigest`.
- Nonce is omitted or encoded improperly.
- `Created` is too old or too far in the future.
- Client/server clock skew.
- Server lacks a shared replay cache across multiple instances.
- Nonce cache expires too early or node-local cache lets requests replay against another instance.
- Username is not mapped to the right credential store.

### 8.2. Replay Cache

Replay protection typically requires caching Nonce/`Created` or `Timestamp` identifiers during the validity window. WSS4J provides cache extension points such as nonce replay cache and timestamp replay cache; default behavior and integration details vary by WSS4J version and framework integration.

In multi-replica deployments, a node-local cache cannot stop the same token from being replayed to another replica. Use a shared/distributed replay cache if your threat model requires cluster-wide detection. Ensure cache TTL at least covers the token validity window and clock-skew policy; avoid unbounded retention that causes memory growth.

Tests:
- Send a `UsernameToken`/nonce the first time: accepted.
- Resend the exact same token: rejected per policy.
- Resend to another replica: also rejected if cluster-wide protection is required.
- Send a fresh token for the same username: behaves properly.
- Test cache outage: fail closed/open per decided policy, never silently disable replay detection.

### 8.3. Never Log Tokens

Never log `UsernameToken`, password digests, nonces, `Created`, or callback secrets verbatim. Diagnostics should record only categories: unknown username, password validation failed, expired token, duplicate nonce; avoid logging credential material.


## 9. Certificate Rotation and Key Rollover

Certificates have expiration dates, and private keys may need rotation due to expiry, algorithm upgrades, suspected compromise, or organizational policy. Rotation is not merely swapping a keystore file on the server; both sides need a transition period so in-flight messages do not break.

### 9.1. Safe Rollover Steps

1. Generate a new key pair inside a controlled key management system/keystore.
2. Request/issue a new certificate per CA/identity policy.
3. Distribute the new public certificate to peers that need to verify signatures or encrypt for the new identity.
4. Add the new trust/allowlist entry before the sender begins signing with the new key.
5. Configure the sender to select the new alias and run interoperability tests.
6. Roll out receivers capable of verifying both old and new keys during the transition window.
7. Switch the sender to sign with the new key.
8. Monitor signature validation failures by normalized certificate thumbprint/category.
9. Ensure remaining queued messages are processed with the appropriate key per policy.
10. After the overlap window closes and no old-key traffic remains, revoke/remove trust for the old key per procedure.

### 9.2. Overlap Window

If the client switches private keys immediately before the server trusts the new certificate, every request signed with the new key is rejected. If the server removes the old certificate before queues/partners stop sending old-key messages, valid delayed messages also fail.

For encryption, keep the old private key long enough to decrypt messages encrypted with the old public certificate, aligned with retention/queue lifetimes and key custody policy. Never keep old keys forever; enforce a retirement date, access controls, and auditing.

### 9.3. Rotation by Role

| Role | What Changes | Who Coordinates |
|---|---|---|
| Signing certificate | Sender private key/alias; receiver trusts new public cert | Receiver trust rolls out first |
| Encryption certificate | Sender fetches recipient's new public cert | Recipient private key active |
| Decryption private key | Recipient keeps old and new private keys during overlap | Sender switches to new public cert |
| CA/root trust | Trust anchors and chain policy | All peers using that CA |
| TLS server cert | HTTPS endpoint identity | Client truststore/gateway |
| mTLS client cert | Client identity | Server trust policy |

Signing keys and encryption keys can be separated depending on policy. Never reuse a certificate/key across all purposes if PKI policy mandates key usage separation.

### 9.4. Certificate Monitoring

Monitor:
- Days until `NotAfter` by certificate alias/role.
- Normalized certificate serial/thumbprint.
- Chain/trust validation failures.
- Certificate rotation rollout/version.
- CRL/OCSP availability when revocation checking is enabled.
- Keystore load failures and alias resolution errors.
- Which instance is running which secret version.

Do not place arbitrary full subject DNs, serials, or thumbprints into metric labels if cardinality is high or sensitive; log them under control and use bounded categories for metrics.

## 10. TLS/mTLS and WS-Security Are Two Different Layers

HTTPS TLS protects the transport hop between client and endpoint/gateway. mTLS authenticates the client certificate during the TLS handshake. WS-Security protects message content and tokens inside the SOAP Envelope.

| Mechanism | Scope | What It Does Not Automatically Guarantee |
|---|---|---|
| TLS | A single network hop | Message integrity across intermediaries after TLS termination |
| mTLS | Peer identity on the TLS connection | Fine-grained business identity/authorization or per-SOAP-part signatures |
| WS-Security Signature | Signed SOAP parts | Confidentiality without encryption |
| WS-Security Encryption | Encrypted SOAP parts | Sender identity without an appropriate token/signature |
| Timestamp/Nonce | Freshness/replay controls | Idempotent business operations |
| SOAP authorization | Permission to invoke an operation | TLS trust chain |

A gateway may terminate TLS and forward the request to Spring-WS; if end-to-end integrity between consumer and SOAP service across gateways is required, message-level signatures may be necessary. Conversely, WS-Security does not replace TLS certificate validation or channel protection.

### 10.1. Diagnosing TLS Failures Before WS-Security

If the TLS handshake fails, WSS4J never receives a SOAP message to validate. Symptoms:
- No SOAP Envelope in server logs.
- Handshake/certificate/path/hostname errors in HTTP client/server logs.
- No WS-Security action events.
- HTTP client receives a TLS exception instead of a SOAP Fault.

Check the server certificate SAN/hostname, chain, client truststore, client certificate for mTLS, protocol/cipher policy, certificate clock validity, and gateway TLS termination.

### 10.2. WS-Security Validation Failures After TLS

If HTTPS connects cleanly and the server records receiving the SOAP request, yet the interceptor rejects it:
- Check Timestamp/UsernameToken.
- Check signature/action sequence.
- Check trust/public certificate and key alias.
- Check encryption/references/algorithms.
- Check replay cache/duplicate tokens.
- Check signed/encrypted parts against policy.

Do not troubleshoot every issue by swapping the TLS keystore; TLS and WSS4J `Crypto` may use completely different stores and identities.

## 11. Safe Observability and Logging During Diagnostics

WS-Security diagnostics require sufficient context without exposing secrets. Log normalized categories:

| Field/Event | Safe to Log When Policy Allows | Never Log |
|---|---|---|
| Security action | Timestamp, Signature, Encrypt, UsernameToken | Full Security Header |
| Validation result | accepted/rejected | Password/token value |
| Fault category | failed timestamp, bad signature, untrusted cert | Raw confidential Fault detail |
| Certificate | logical alias, policy-approved thumbprint | Private key/keystore password |
| Time | Normalized Created/Expires or offset | Full message if it holds other data |
| Algorithm | Allowlisted URI/code | Key material |
| Replay | duplicate nonce/timestamp category | Verbatim nonce |
| Operation | Normalized QName | Raw SOAP Body |

### 11.1. Information to Collect

- Validated request/correlation/trace ID.
- SOAP operation QName, version, and partner alias.
- Running WSS4J action and the validation stage that failed.
- Verified estimated clock offset of host/peer.
- Certificate alias/role, serial/thumbprint per policy.
- Algorithm URI used.
- Normalized fault category/error code.
- Keystore/truststore version or mounted secret version.
- Instance/pod ID and deployment version.
- UTC timestamp when the error occurred.

Never log `UsernameToken`, `BinarySecurityToken`, signature values, encrypted keys, private keys, passwords, full XML Envelopes, or attachment bytes.

### 11.2. DEBUG/TRACE and Redaction

During an incident, enable narrow debug logging for one service/instance for a short window. If framework trace output contains raw SOAP messages, use it only in test/staging or an incident window with explicit redaction, access control, and retention.

Never assume a logging interceptor automatically masks WS-Security headers. Test redaction using a SOAP fixture containing dummy credentials/tokens and assert the log sink receives no secret values. If the redactor fails, never fall back to raw messages.

## 12. Common Errors and Diagnostic Table

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Timestamp expired | Queue delay, TTL too short, clock drift | Created/Expires, host NTP, queue age |
| Created is in future | Client clock ahead of receiver | NTP/chrony and `futureTimeToLive` |
| Timestamp rejected despite right time | timezone/format/precision/strictness | UTC lexical value, Expires, and policy |
| Signature validation failed | Wrong certificate, key, digest, or reference | Signer cert, truststore, algorithm, signed parts |
| Certificate not trusted | Missing CA/intermediate or stale truststore | Chain, trust anchor, revocation |
| No private key found | Mismatched alias/keystore/key entry | Alias, entry type, secret mount |
| Cannot recover key | Wrong password callback/keystore password | Secret version, callback alias |
| Decryption failed | Encrypted for another cert or key transport mismatch | Recipient cert, `EncryptedKey`, algorithm |
| Response cannot be decrypted | Client private key mismatches recipient cert | Client key rollover/alias |
| Wrong SOAP part signature | Wrong QName/reference URI or altered body/header | Signature references and policy |
| Signature valid yet endpoint reads wrong data | XML Signature Wrapping/duplicate IDs | Node binding, signed element, parser |
| UsernameToken rejected | Password type/nonce/Created mismatch | Callback, digest policy, clock |
| Replay detected unexpectedly | Reused token/cache collision | Client nonce generation/cache scope |
| Replay undetected | Replay cache unconfigured/not shared | WSS4J cache settings and replicas |
| Works on one pod only | Secret/config drift across instances | Mounted store checksum/version, alias |
| Partner broke after cert rotation | Uncoordinated trust rollover | Overlap window, old/new chains |
| TLS handshake fails | TLS store/hostname/protocol | TLS logs; WSS4J has not run |
| Security Fault after TLS succeeds | WS-Security action/token/crypto | Interceptor validation logs |
| Legacy peer cannot decrypt | Unsupported algorithm/key identifier | Partner profile, algorithm URI |
| Intermittent failures after failover | Cache/secret/time not shared consistently | Replay cache, NTP, instance config |

### 12.1. Step-by-Step Investigation Workflow

1. Determine whether TLS handshake succeeded and the request reached the SOAP stack.
2. Identify whether the failure occurred at Timestamp, UsernameToken, Signature, Encrypt, or endpoint mapping.
3. Capture a redacted SOAP message in test/staging; do not take production private data.
4. Check UTC time, `Created`/`Expires`, server TTL, and future tolerance.
5. Check keystore/truststore version, alias, entry type, key/certificate pair, and chain.
6. Read signature reference URIs, algorithms, and the list of protected SOAP parts.
7. Check recipient certificate, `EncryptedKey`, and decryption private key.
8. Check nonce/timestamp replay caches and consistency across replicas.
9. Compare configuration with the partner contract/profile and the most recent successful message.
10. Reproduce using test certificates/fixtures; change one policy setting at a time.
11. After fixing, run negative tests: expired timestamp, wrong signer, modified body, wrong recipient key, and replay.
12. Update the runbook/change record; rotate/rollback secrets per procedure, never disable validation as a long-term workaround.

## 13. Test Matrix for WS-Security

Test both positive and negative cases using dedicated test keys/certificates.

| Group | Test Case | Expected Result |
|---|---|---|
| Timestamp | Valid Created/Expires | Accept |
| Timestamp | Expired Expires | Reject |
| Clock skew | Created within future tolerance | Per policy |
| Clock skew | Created beyond future window | Reject |
| Signature | Trusted signer and intact Body | Accept |
| Signature | Body modified after signing | Reject |
| Signature | Untrusted/expired certificate | Reject |
| Signature parts | Critical header unsigned | Test policy/threat case |
| Key | Wrong alias/password | Securement fails, never send unprotected message |
| Encryption | Right recipient public cert | Recipient decrypts |
| Encryption | Wrong recipient certificate | Decryption fails |
| UsernameToken | Valid credentials | Accept |
| UsernameToken | Wrong password/nonce | Reject |
| Replay | Same nonce/Timestamp repeated | Reject per policy |
| Cluster | Replay to another replica | Reject if cluster-wide replay protection required |
| TLS | Wrong CA/hostname | Handshake fails before WS-Security |
| Rotation | Old/new cert overlap | Both work within window |
| Rotation | Old cert after retirement | Reject |

Negative tests must verify that the endpoint/domain service is not invoked when security validation fails. Verify both response fault classification and that logs leak no secrets.

## 14. Practice Lab: Investigating WS-Security Failures

### Phase A — Timestamp

1. Set up a client and server using `Wss4jSecurityInterceptor` with Timestamp validation.
2. Synchronize both hosts with NTP/chrony.
3. Send a message with valid `Created`/`Expires`.
4. Create a fixture with `Created` in the future beyond tolerance.
5. Create an expired fixture.
6. Increase test queue delay to exceed TTL.
7. Compare outcomes when varying `timeToLive`/`futureTimeToLive`.
8. Verify Timestamp validation is never disabled on the production path.

### Phase B — Signatures and Certificates

9. Generate a test signing key/certificate for the client.
10. Import the trusted public certificate/CA into the server truststore.
11. Sign the SOAP Body and Timestamp.
12. Verify a valid signature is accepted.
13. Alter an element after signing and verify rejection.
14. Test with an untrusted signer certificate.
15. Test with a wrong alias/password on outbound signing.
16. Test with a missing intermediate CA.
17. Test certificate expiry/`NotBefore`.

### Phase C — Encryption and Replay

18. Encrypt a request for the server's public certificate.
19. Verify the server decrypts with the matching private key.
20. Try encrypting for a different certificate.
21. Try a wrong key transport algorithm.
22. Send the same `UsernameToken`/nonce twice.
23. Test the replay cache across two application instances.
24. Simulate cache unavailability per failure policy.

### Phase D — Rotation and Diagnostics

25. Add the new certificate to trust before switching the sender's signer.
26. Roll the signer to the new key and verify old/new overlap.
27. Verify messages encrypted with the old cert still decrypt during the transition period.
28. Retire the old certificate per policy.
29. Capture redacted diagnostics for each failure.
30. Assert logs contain no passwords, tokens, signature values, or private keys.
31. Test TLS handshake failures separately from WS-Security rejections.
32. Write a runbook and document the algorithm/certificate profiles agreed with the partner.

### Self-Check Questions

1. Does a successful TLS connection prove WS-Security is valid?
2. What do `Created` and `Expires` mean?
3. How does `timeToLive` differ from `futureTimeToLive`?
4. Why does setting TTL too large widen the replay window?
5. Should NTP/chrony be checked on the host or container?
6. Which key does the sender use to sign a request?
7. Which key/certificate does the receiver use to verify?
8. Which certificate does the sender use to encrypt for the receiver?
9. What does the receiver need in order to decrypt?
10. How does a truststore differ from a keystore?
11. Is a certificate inside a SOAP header automatically trustworthy?
12. Which SOAP parts does a signature reference protect?
13. Why should a routing header be signed if it affects business logic?
14. What is XML Signature Wrapping?
15. What errors can a canonicalization mismatch cause?
16. Why does successful signing not guarantee the response will decrypt cleanly?
17. What do `UsernameToken` nonce and replay cache protect against?
18. Why can a node-local replay cache be insufficient in a cluster?
19. How should an overlap window for certificate rotation work?
20. How do you distinguish a TLS handshake failure from a WSS4J validation failure?


## 15. Definition of Done — WS-Security Reliability

A WS-Security integration is production-ready when:

### Time and Freshness

- [ ] Client/server hosts synchronize UTC using a managed time service.
- [ ] Clock drift monitoring and alerting beyond tolerance are active.
- [ ] `Created`/`Expires` semantics and Timestamp precision are agreed upon by both sides.
- [ ] Receiver enforces bounded TTL/future-skew policies.
- [ ] Queue delays/retry budgets do not exceed the freshness window.
- [ ] Timestamp validation is always enforced per production policy.

### Keys and Certificates

- [ ] Signing/decryption private keys reside in protected keystores/secret stores.
- [ ] Public certificates/CA trust are governed in truststores/PKI policies.
- [ ] Aliases, entry types, key/certificate pairs, and chains are tested.
- [ ] Certificate expiry/revocation/Key Usage policies are monitored.
- [ ] Signing, verification, encryption, and decryption roles are clearly separated.
- [ ] Certificate rotation has an overlap/rollback plan and per-instance tracking.
- [ ] No private keys/passwords appear in source, images, logs, or CI output.

### Signature, Encryption, and Tokens

- [ ] Signature algorithms, digests, canonicalization, and key transport are agreed upon by both parties.
- [ ] SOAP Body and business-impacting headers are signed per threat model.
- [ ] Receiver consumes the exact node verified by the security layer; duplicate IDs/XSW are prevented.
- [ ] Encryption parts, recipient certificates, and decryption private keys are tested.
- [ ] `UsernameToken` password type, nonce, and `Created` semantics are compatible.
- [ ] Replay cache has appropriate TTL/capacity and scope matching deployment replicas.
- [ ] Client and server security actions/processing order are compatible.
- [ ] BSP/strict action enforcement is relaxed only via security-reviewed policy exceptions.

### Diagnostics and Operations

- [ ] Logs indicate stage/action/category without containing tokens, passwords, keys, or raw security headers.
- [ ] TLS handshake errors are distinguished from WS-Security validation errors.
- [ ] Bounded-label metrics exist for timestamp, signature, trust, decryption, and replay failures.
- [ ] Dashboards/runbooks cover clock drift, certificate rotation, key mismatches, and partner incompatibility.
- [ ] Positive and negative tests cover expired/future Timestamp, wrong signer, modified Body, wrong recipient, replay, and rotation.
- [ ] Tests use dedicated synthetic test keys/certificates.
- [ ] Tests confirm the endpoint never runs when WS-Security validation fails.
- [ ] Security policies, WSDL/WS-Policy profiles, and partner test evidence are versioned.

**Remember:** A WS-Security failure is not a single error type. Diagnose in order: transport/TLS, SOAP parsing, Timestamp/token freshness, signature/trust, encryption/decryption, and endpoint/business logic. Time synchronization, clear key ownership, protecting the right SOAP parts, replay detection, and certificate rollover are prerequisites for stable integrations. Never fix errors by disabling validation or raising TTL without bounds.

## 16. References

- [Spring Web Services 4.1.4 — WS-Security](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#security): configuring `Wss4jSecurityInterceptor`, validation/securement actions, Timestamp, signatures, certificates, and encryption.
- [Wss4jSecurityInterceptor API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): `timestampStrict`, `timeToLive`, `Crypto`, validation actions, replay cache, and securement properties.
- [Apache WSS4J — User Guide](https://ws.apache.org/wss4j/user_guide.html): WS-Security actions, `UsernameToken`, `Timestamp`, replay caches, trust, and cryptographic configuration.
- [Apache WSS4J — Configuration](https://ws.apache.org/wss4j/config.html): `Crypto` providers, signature/encryption parts, algorithm properties, TTL, and cache settings.
- [Apache Santuario — XML Security for Java](https://santuario.apache.org/): XML Signature, XML Encryption, DOM/StAX implementations, and security updates.
- [OASIS — WS-Security SOAP Message Security 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): SOAP security tokens, signatures, encryption, and message processing.
- [OASIS — WS-Security UsernameToken Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-UsernameTokenProfile-v1.1.1-os.html): `UsernameToken`, `PasswordText`/`PasswordDigest`, nonce, and `Created`.
- [OASIS — WS-Security X.509 Token Profile 1.1.1](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-x509TokenProfile-v1.1.1-os.html): X.509 token references and certificate-based message security.
- [W3C — XML Signature Syntax and Processing](https://www.w3.org/TR/xmldsig-core1/): `SignedInfo`, `Reference`, transforms, digest, and signature validation.
- [W3C — XML Encryption Syntax and Processing](https://www.w3.org/TR/xmlenc-core1/): `EncryptedData`, `EncryptedKey`, and key transport.
- [IETF — RFC 5905 Network Time Protocol Version 4](https://www.rfc-editor.org/rfc/rfc5905): NTP clock synchronization protocol.
