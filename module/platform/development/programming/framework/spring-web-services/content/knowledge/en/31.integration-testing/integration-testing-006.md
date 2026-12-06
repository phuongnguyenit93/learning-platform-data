# Verifying Signatures, Encryption, UsernameToken, and Timestamps Between Both Sides

A SOAP message may travel over HTTPS yet still require WS-Security for message-layer protection. XML Signature verifies the integrity of signed parts and the signer's identity per trust policy; XML Encryption protects content from anyone lacking the decryption key; `UsernameToken` carries authentication credentials per profile; and `Timestamp` bounds the acceptance window of a message. However, a working client configuration does not prove the server validates properly, and a properly configured server does not prove the client understands the response. **Integration tests must verify both sides against the same security contract and actual transmitted messages.**

This lesson belongs to the **Integration Testing** chapter of the **SPRING_WEB_SERVICES** module. The module covers contract-first SOAP, XSD/WSDL, JAXB, endpoints and SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing. This lesson delves into proving that client and server agree on signatures, encryption, `UsernameToken`, `Timestamp`, truststores, algorithms, and replay policies.

Examples use Java 17+, Spring-WS, WSS4J, and JUnit 5. Specific setters/properties depend on the Spring-WS/WSS4J version; cross-check against your actual dependencies. Certificates/keys in this lesson are test fixtures, not production material.

## 1. Security Objectives of Both Sides

```mermaid
sequenceDiagram
    participant C as SOAP Client
    participant W as HTTPS Transport
    participant S as SOAP Server
    C->>C: Build Body + UsernameToken + Timestamp
    C->>C: Sign required message parts
    C->>C: Encrypt configured parts for server
    C->>W: SOAP request
    W->>S: Deliver message
    S->>S: Decrypt with server private key
    S->>S: Validate trust / signature / signed parts
    S->>S: Validate UsernameToken / Timestamp / replay
    S->>S: Application authorization
    S-->>W: Signed and/or encrypted SOAP response
    W-->>C: SOAP response
    C->>C: Decrypt and validate response security
    C->>C: Unmarshal response and correlate
```

This is an illustrative profile. The actual signing/encryption order depends on the WS-Security policy/profile and both parties' configurations. Do not assume every system must sign and then encrypt in the same order. You must determine the agreed-upon message parts, transforms, references, and processing order.

Core questions:

1. Does the client generate the right `UsernameToken`, `Timestamp`, and security headers?
2. Can the server decrypt the encrypted parts with the right private key?
3. Does the server verify the signature using the proper trust policy and check **the exact Body/Header consumed by the application**?
4. Is `UsernameToken` verified according to `PasswordType`/profile and account policy?
5. Is `Timestamp` checked for validity window, clock skew, and replay?
6. Does the server sign/encrypt responses properly, and does the client verify them independently?
7. When any security layer fails, is the request rejected before business side effects occur?

## 2. Key Roles and Trust Separation

| Side | Task | Key Material Typically Used |
| --- | --- | --- |
| Client signs request | Proves the message was signed by the client signer | Client private signing key |
| Server verifies request | Verifies signature and trusts signer | Client public certificate/CA trust |
| Client encrypts request for server | Only the intended server can decrypt | Server public certificate |
| Server decrypts request | Recovers plaintext content | Server private decryption key |
| Server signs response | Proves the response comes from a trusted server | Server private signing key |
| Client verifies response | Checks server signer | Server public certificate/CA trust |
| Server encrypts response for client | Only the intended client can decrypt | Client public certificate |
| Client decrypts response | Recovers plaintext content | Client private decryption key |

Signing keys and encryption keys can be separate key pairs/certificates to separate responsibilities, rotation, and `KeyUsage`. Do not assume one certificate works for every action; check `KeyUsage`, EKU, CA policy, and partner requirements.

### 2.1. Keystore and Truststore

- **Keystore** holds the private key and certificate chain owned by one party for signing or decryption.
- **Truststore** holds trust anchors/certificates used to verify the peer per policy.
- A certificate sent in `BinarySecurityToken` or `KeyInfo` is message data; its presence **does not automatically make that certificate a trust anchor**.
- Trust may operate via PKIX chain validation, pinning, or a partner certificate registry; explicitly document the method.

Fixtures can be organized separately:

```text
src/test/resources/ws-security/
  client-signing-test.p12
  client-decryption-test.p12
  server-signing-test.p12
  server-decryption-test.p12
  server-trust-client-test.jks
  client-trust-server-test.jks
```

The names above are illustrative only. Private keys are for tests only—never reuse production keys and never write real passwords to logs.

## 3. Documenting the Security Policy Before Testing

| Component | Example Requirement to Align On |
| --- | --- |
| SOAP version | SOAP 1.1 or SOAP 1.2 |
| WS-Security profile | Compatible namespace/profile/version |
| `UsernameToken` | `PasswordDigest`, `Created`/`Nonce` required |
| `Timestamp` | `Created` + `Expires`, maximum lifetime |
| Signature | Sign SOAP Body and required Headers |
| Encryption | Encrypt Body or sensitive elements |
| Signature algorithm | Algorithm suite supported by both stacks |
| Digest algorithm | Permitted digest algorithms |
| Key transport | RSA-OAEP or policy choice |
| Symmetric encryption | AES per policy |
| Certificate trust | Chain/issuer/partner mapping |
| Replay | `Nonce` cache and/or `MessageID` cache |
| Clock skew | Allowed clock drift |
| Response security | How responses must be signed/encrypted |

This is a template, not default values for every system. Concrete values must come from the partner contract, WS-SecurityPolicy, or an approved bilateral security profile. Never downgrade algorithms just to make tests pass.

## 4. WSS4J on Server and Client

Spring-WS integrates WSS4J via `Wss4jSecurityInterceptor` to handle WS-Security at the SOAP message layer. Inbound typically validates; outbound generates tokens/signatures/encryption. Client and server have mirrored roles.

### 4.1. Server Validating Requests

```java
@Bean
Wss4jSecurityInterceptor inboundSecurity(
        Crypto clientTrustCrypto,
        CallbackHandler passwordVerifier) {
    Wss4jSecurityInterceptor interceptor =
            new Wss4jSecurityInterceptor();
    interceptor.setValidationActions(
            "UsernameToken Timestamp Signature");
    interceptor.setValidationSignatureCrypto(clientTrustCrypto);
    interceptor.setValidationCallbackHandler(passwordVerifier);
    return interceptor;
}
```

This is a skeleton configuration. Verify setter names and action strings for the project's Spring-WS/WSS4J version. The `UsernameToken` callback/validator must verify passwords per profile rather than only checking element presence. Signature validation requires trust, required signed parts, algorithm policy, and replay/time checks; declaring validation actions alone **does not prove all critical elements were signed**.

### 4.2. Client Generating Request Security

The outbound client profile must define:

- Action list and processing order.
- Signature user/alias and `Crypto` using the signing private key.
- Encryption recipient/alias pointing to the server's certificate.
- Encryption `Crypto` providing the recipient certificate.
- Password callback supplying keystore/private key passwords or `UsernameToken` secrets per action.
- `Timestamp` lifetime, nonce, algorithms, and signature parts.

Do not use a partner-agnostic password callback/map if it could return another partner's secret. Select an immutable profile per verified peer.

### 4.3. Bilateral Matrix

| Side | Outbound | Inbound |
| --- | --- | --- |
| Client | `UsernameToken`, `Timestamp`, sign request, encrypt for server | Decrypt response, verify server signature/timestamp |
| Server | Sign response, encrypt for client | Decrypt request, verify client signature/`UsernameToken`/`Timestamp` |

Server outbound needs the server's private signing key and the client's public encryption certificate. Client inbound needs to trust the server certificate and hold the client's private decryption key. A common mistake is swapping recipient certificates or accidentally encrypting with the sender's own key.

## 5. XML Signature: Verifying the Exact Signed Parts

A mathematically valid XML Signature does not prove the application processes the exact content that was signed. Policy must specify which Body, Action, To, MessageID, ReplyTo, custom business Headers, and Timestamp are mandatory to sign.

Example:

```text
Signed:
  SOAP Body: GetOrderRequest(orderId=ORD-1001)
  ctx:RequestedTenant = TENANT-A
  wsu:Timestamp

Not signed:
  ctx:RequestedRole = ADMIN
```

If the application uses `RequestedTenant` to select data scope, that Header must be integrity-protected per policy. Even when signed, the server must still verify the partner is authorized for that tenant; a signature does not grant business authorization.

### 5.1. Negative Test: Unsigned Body

Create a fixture with a valid signer certificate, where the signature only protects `Timestamp` or insufficient Headers under the policy. Expect:

- Security validation rejects because a required signed part is missing.
- Endpoint/application service is not invoked.
- Zero repository writes or callback side effects.
- Faults/logs do not leak certificate secrets or raw SOAP messages.

This test is far more valuable than merely asserting that a `ds:Signature` element is present.

### 5.2. XML Signature Wrapping

Create negative fixtures for duplicate `wsu:Id`, duplicate Body/Header QNames in unexpected locations, signed elements wrapped inside unexpected structures, and matching local names with different namespaces. Expect ambiguity to be rejected and ensure **the node processed is the exact node that was verified**, rather than matching solely by ID string or local name.

## 6. XML Encryption and Recipient Verification

Tests must verify:

1. Body or sensitive elements carry required `EncryptedData`/`EncryptedKey` per policy.
2. Encryption recipient matches the peer's public certificate.
3. Only the peer holding the matching private decryption key can decrypt.
4. Other peers or wrong certificates fail to decrypt.
5. After decryption, XML restores the exact QName/namespace/value.
6. No plaintext copy of sensitive elements remains outside allowed regions.
7. Signature/encryption order and reference coverage match the policy.

### 6.1. Encryption Does Not Authenticate the Sender

If a client encrypts the Body for the server using the server's public certificate, anyone possessing that public key can craft ciphertext and send it to the server. **Encrypting for a recipient does not verify sender identity.** Signatures and/or token authentication are required per policy. Conversely, a signature does not keep content confidential; sensitive payloads may require encryption and TLS.

### 6.2. Bilateral Round-Trip

Integration tests must use a real WSS4J client calling a real WSS4J server inside the test context. The server processes the message after decryption/unmarshalling; then the server builds response security and the client validates/decrypts it. Do not use a client-side decryption helper to claim the server will decrypt identically; both configurations must be tested independently.

## 7. UsernameToken: Password Type, Nonce, and Verifier

Two common modes:

- **`PasswordText`:** The password appears directly in the token. Use only if allowed by policy with appropriate transport protection; never log/store raw tokens.
- **`PasswordDigest`:** A digest computed from nonce, created timestamp, and password per profile. The password is not transmitted directly in the `Password` field; digest does not replace TLS or replay prevention.

The server must verify that the username exists, the account is permitted to call the operation, `PasswordType` matches policy, `Nonce`/`Created` have valid format and freshness, the password verifier matches, the token has not been replayed, and the account is not disabled/expired.

An implementation note: verifying `PasswordDigest` requires the server to compute the expected digest from an appropriate secret representation. Standard one-way password hashes are not always sufficient to recompute the profile digest. Credential storage design and `UsernameToken` validation must account for this.

### 7.1. UsernameToken Matrix

| Case | Expected Outcome |
| --- | --- |
| Valid username + `PasswordDigest`, fresh nonce | Accept if authorization permits |
| Wrong password | Reject |
| Unknown username | Reject without leaking account enumeration |
| `PasswordText` when policy requires Digest only | Reject |
| Digest when policy requires Text only | Reject |
| Missing `Nonce`/`Created` when required | Reject |
| Duplicate nonce within replay window | Reject |
| `Created` too old | Reject |
| `Created` in future beyond skew | Reject |
| Account disabled/expired | Reject |
| Malformed/duplicate token | Reject |

### 7.2. Password Callback

WSS4J can use a `CallbackHandler` to supply/verify passwords or keystore secrets depending on action/profile. Test with synthetic secrets and verify the callback is invoked with the right identifier/action. Never log passwords; avoid a default callback returning the same password for every username if production has multiple principals.

## 8. Timestamp, Clock Skew, and Freshness

A WS-Security `Timestamp` typically contains `Created` and `Expires`. The server compares the message timestamps against the current clock per lifetime/skew policy. Clock drift can cause valid messages to be rejected; overly wide windows increase replay risk.

Policy must specify whether `Timestamp` is mandatory, max lifetime, skew, `Created`/`Expires`, whether `Timestamp` must be signed, replay key/cache, and behavior when clocks desynchronize.

### 8.1. Injecting Clock for Domain Freshness Policy

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class TimestampPolicy {
    private final Clock clock;
    private final Duration allowedSkew;
    private final Duration maxLifetime;

    public TimestampPolicy(
            Clock clock, Duration allowedSkew, Duration maxLifetime) {
        this.clock = clock;
        this.allowedSkew = allowedSkew;
        this.maxLifetime = maxLifetime;
    }

    public boolean accepts(Instant created, Instant expires) {
        Instant now = clock.instant();
        if (created == null || expires == null || !expires.isAfter(created)) {
            return false;
        }
        if (created.isAfter(now.plus(allowedSkew))) return false;
        if (expires.isBefore(now.minus(allowedSkew))) return false;
        return Duration.between(created, expires)
                .compareTo(maxLifetime) <= 0;
    }
}
```

This is an illustrative domain policy, **not a replacement for the WSS4J Timestamp validator**. When WSS4J validates `Timestamp` itself, configure TTL/skew on the security engine and test using an appropriate harness/fixture. Avoid two unsynchronized Timestamp policies; if an additional business freshness check exists, clearly separate responsibilities.

### 8.2. Timestamp Test Matrix

| Fixture | Outcome |
| --- | --- |
| `Created` near current time, `Expires` within lifetime | Accept |
| `Created` too old | Reject |
| `Expires` in the past | Reject |
| `Created` in future beyond skew | Reject |
| `Expires` before `Created` | Reject |
| Lifetime exceeds limit | Reject |
| Exactly at skew boundary | Inclusive/exclusive behavior specified |
| Missing `Created`/`Expires` when required | Reject |
| Reused timestamp/nonce | Reject replay |

Test boundaries at `skew - epsilon`, exact threshold, and `skew + epsilon` to prevent off-by-one bugs.

## 9. Replay Protection: Timestamp Alone Is Insufficient

A message with a valid signature and an unexpired `Timestamp` can still be replayed within its validity window. Anti-replay can use `UsernameToken` `Nonce` + `Created` + identity, WS-A `MessageID` + partner identity, token identifiers, or business idempotency keys for operations with side effects.

The replay store must be shared across instances in clustered deployments, use appropriate TTLs, provide atomic concurrency checks, and not rely on node-local memory.

When a duplicate is detected, the security replay policy may reject it. A business retry under an idempotency contract may return an acknowledgment without repeating side effects. These are two different semantics: replaying the exact same nonce/token must obey the replay policy, whereas a retry request with a fresh `MessageID` but the same business idempotency key may be valid per contract.

## 10. Certificate Chain, Rotation, and Trust

| Certificate Case | Expected Outcome |
| --- | --- |
| Trusted signer, valid usage, within validity | Accept |
| Self-signed/untrusted CA | Reject if not trusted |
| Expired/not-yet-valid certificate | Reject |
| Broken chain/missing intermediate | Reject per PKIX policy |
| Identity does not map to a partner | Reject/unknown principal |
| Inappropriate `KeyUsage`/EKU | Reject |
| Revoked certificate | Reject if revocation checking is required and status can be verified |
| New certificate during overlap rotation | Accept per rollout policy |
| Old certificate after overlap | Reject |
| Response signer differs from registered server | Client rejects |

Do not assert only Subject CN. Identity mapping should rely on issuer + serial/fingerprint or an explicit key registry depending on PKI design; Subject names may not be unique. Client and server may deploy new certificates at different times, making rotation an integration concern.

### 10.1. Testing Both Directions Separately

1. Server trusts client signer; rejects unknown signers.
2. Client trusts server signer; rejects responses signed by unknown certificates.
3. Client encrypts for server; server decrypts.
4. Server encrypts for client; client decrypts.
5. Rotation overlap is accepted according to policy.

Keep key fixtures/truststores separate per side to detect swapped keys or misconfigured trust.

## 11. Bilateral Integration Testing

The goal is to use **real client outbound security**, invoke **real server inbound security**, and receive responses via **real client inbound validation**.

```mermaid
flowchart LR
    T["JUnit integration test"] --> C["Client WebServiceTemplate"]
    C --> CO["Client outbound WSS4J"]
    CO -->|"SOAP over HTTP"| S["Embedded SOAP server"]
    S --> SI["Server inbound WSS4J"]
    SI --> E["@Endpoint + application service"]
    E --> SO["Server outbound WSS4J"]
    SO -->|"SOAP response"| CI["Client inbound WSS4J"]
    CI --> R["Verified JAXB response"]
```

Tests verify the security pipeline inside the test environment; they do not by themselves prove production CAs, gateways, or partners.

### 11.1. Happy Path

- Client sends `UsernameToken` `PasswordDigest` matching the profile.
- `Timestamp` has `Created`/`Expires` within the window.
- Client signs the Body and policy-required Headers.
- Client encrypts the required parts for the server certificate.
- Server decrypts and validates trust/signature/`UsernameToken`/`Timestamp`.
- Endpoint receives the payload after security processing.
- Server signs/encrypts the response for the client.
- Client decrypts and verifies the server signer.
- JAXB response and business result are valid.

Asserting HTTP 200 alone is insufficient; the HTTP response might contain a SOAP Fault.

### 11.2. Test Skeleton with Embedded Application

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class WsSecurityRoundTripIntegrationTest {
    @LocalServerPort
    int port;

    @Autowired
    SecureOrderSoapClient client;

    @Test
    void exchangesSecuredUsernameTokenMessage() {
        GetOrderResponse response = client.getOrder("ORD-1001");
        assertEquals("ORD-1001", response.getOrderId());
        assertEquals("PAID", response.getStatus());
    }
}
```

This is a skeleton. `SecureOrderSoapClient` must use a `WebServiceTemplate` with outbound WSS4J; the endpoint URL must point to the embedded server; the test profile must register inbound/outbound interceptors with test keystores/truststores. Ensure the random port URL is actually used.

### 11.3. Do Not Replace Security Interceptors with No-Ops

A test profile may substitute an external IdP or secret provider, but round-trip tests must use real WSS4J and test certificates. If `@Profile("test")` swaps WSS4J for a no-op interceptor, that test proves nothing about WS-Security interoperability.

## 12. Negative Integration Tests

| Client Request Fault | Expected Server Behavior | Business Side Effect |
| --- | --- | --- |
| Signature tampered after signing | Reject signature | Service not invoked |
| Signer cert untrusted | Reject trust | Service not invoked |
| Body unsigned when required by policy | Reject signed-parts | Service not invoked |
| Critical header unsigned | Reject integrity | Service not invoked |
| Encrypted key intended for another cert | Decrypt failure/reject | Service not invoked |
| Wrong username/password | Reject `UsernameToken` | Service not invoked |
| `PasswordText` under Digest-only policy | Reject | Service not invoked |
| Duplicate nonce | Reject replay | No repeated side effects |
| Expired `Timestamp` | Reject | Service not invoked |
| Future `Timestamp` beyond skew | Reject | Service not invoked |
| Excessive lifetime | Reject | Service not invoked |
| Duplicate `wsu:Id`/wrapped element | Reject ambiguity | Service not invoked |
| Action mismatch | Reject/dispatch error | Other operation not invoked |
| Untrusted response signer | Client rejects | Not marked successful |
| Tampered response Body | Client signature rejects | No data returned |
| Response encrypted for another recipient | Client decrypt fails | No plaintext returned |

Every test checks both the Fault/protocol outcome and **zero side effects**. Rejecting after business logic has already persisted data is still a security bug.

## 13. Checking Client-Side Response Security

The client is also a security boundary:

- Server responses must be signed when required by policy.
- Signer certificate must be trusted and mapped to the expected server.
- Response Body/Headers must be included in signed parts.
- Response `Timestamp` is checked for freshness.
- `EncryptedData` is decrypted using the client's private key.
- `Action`/`RelatesTo` match the request.
- Client rejects responses missing security headers when required by policy.

Negative fixtures: unsigned response, unknown signer, tampered Body, signature covering only `Timestamp`, expired response, encrypted for wrong recipient, `RelatesTo` mismatch, duplicate Header/XML Signature Wrapping. Never fall back to parsing plaintext when security validation fails; always fail closed.

## 14. SOAP Version and Interoperability

Verify SOAP 1.1/1.2 Envelope namespace, content type, and Fault shape; WS-Security namespace/profile/version; canonicalization; signature/digest algorithm URIs; key transport; symmetric encryption; inclusive/exclusive namespaces; certificate token reference style (`IssuerSerial`, `KeyIdentifier`, `DirectReference`); `Timestamp` precision/timezone; `UsernameToken` `PasswordType`; and SOAP Header `role`/`actor` and `mustUnderstand`.

Never downgrade to weaker algorithms just to avoid interoperability errors. If a partner does not support the current profile, both sides must agree on a compatible profile/version, assess the risk, and bound any migration window.

## 15. Observability and Diagnostics Without Leaking Secrets

A sanitized internal log might look like:

```text
event=WS_SECURITY_VALIDATION_FAILED
side=server-inbound
partnerId=partner-A
operation=GetOrder
failure=SIGNATURE_REQUIRED_PART_MISSING
correlationId=corr-1001
decision=REJECT
```

Never log passwords/`PasswordDigest`, raw `UsernameToken`, private keys, keystore/truststore passwords, raw JWTs, full SOAP Envelopes containing PII, decrypted sensitive payloads, or key material. Fingerprints/serial numbers may be logged only if permitted by policy. Separate signature, trust, decryption, `UsernameToken`, `Timestamp`, replay, action mapping, and authorization failures in internal telemetry; public Faults must not expose account/certificate details.

## 16. Common Implementation Pitfalls

| Symptom | Cause | How to Verify |
| --- | --- | --- |
| Server rejects signature | Wrong truststore, signed parts, or canonicalization | WSS4J validation fixture |
| Signature valid yet Body unprotected | Body omitted from `References` | Negative signed-parts test |
| Server decryption fails | Encrypted for wrong recipient/certificate | Compare public key/alias on both sides |
| `UsernameToken` rejected | Mismatched `PasswordType`/callback/verifier | Profile/password callback test |
| `Timestamp` intermittent failures | Misaligned clock skew/NTP/lifetime | Fixed `Clock` and clock monitoring |
| Replay slips past another node | Local in-memory replay cache | Shared replay store/concurrency test |
| Client fails to verify response | Server signer untrusted | Truststore/rotation integration |
| Client returns plaintext despite signature failure | Unsafe fallback parsing | Fail-closed response test |
| Tests pass even with security disabled | Test profile uses no-op | Inspect actual bean/interceptor wiring |
| Cross-vendor partner stack incompatible | Mismatched algorithms/references/profiles | Wire fixtures/interoperability matrix |
| Fault leaks secrets | Raw exception/security details reflected | Fault sanitization test |

## 17. End-to-End Integration Test Workflow

1. Lock down WS-Security policy: actions, parts, algorithms, token profile, `Timestamp` TTL/skew, trust, and replay.
2. Generate separate test PKIs for client/server signing and encryption.
3. Configure client outbound and server inbound per policy.
4. Configure server outbound and client inbound to test bilateral responses.
5. Send messages through an embedded HTTP server or real transport integration.
6. Assert JAXB payloads and application outcomes after security processing.
7. Run the negative matrix: signature tampering, missing signed parts, wrong certs/keys, `UsernameToken`, expired/future timestamps, replay, and response tampering.
8. Assert requests are rejected before business side effects.
9. Run replay/concurrency tests if the service runs multiple instances.
10. Record profile/algorithm/test certificate versions for reproducible interoperability.

## 18. Self-Check Exercises

**Q1.** The client signs the request with the client's private key; which key does the server need to verify it?

**Answer:** The client's public certificate/key along with the trust policy—not the client's private key.

**Q2.** The client encrypts the request for the server using the server's certificate; who decrypts it?

**Answer:** The server, using the private key matching the recipient public certificate.

**Q3.** With XML Encryption alone, does the server know for certain who sent the message?

**Answer:** No. Encryption does not authenticate the sender; signatures/tokens/mTLS are needed per policy.

**Q4.** Does the presence of `ds:Signature` mean the Body is signed?

**Answer:** No. You must verify the `References`/signed parts and the exact node consumed by the application.

**Q5.** Does `PasswordDigest` replace a replay cache?

**Answer:** No. `Nonce`/`Created` must be verified and replay state must be managed.

**Q6.** Does an unexpired `Timestamp` guarantee a message has not been used before?

**Answer:** No. Nonce/`MessageID` replay tracking or appropriate idempotency is required.

**Q7.** Does a certificate inside a message automatically become a trust anchor?

**Answer:** No. Chain/identity must be verified against the trust policy.

**Q8.** Why must tests verify response security?

**Answer:** The client must also verify the server signer, signed parts, `Timestamp`, and decrypt using the intended recipient key.

**Q9.** What problem does excessive clock skew cause?

**Answer:** It widens the acceptance window and increases replay exposure.

**Q10.** Does a mock no-op interceptor prove bilateral WS-Security compatibility?

**Answer:** No. You need real WSS4J on both sides, test keys/certificates, and messages flowing over an integration transport.

**Q11.** Why must negative signature tests verify the repository was not called?

**Answer:** Rejecting after business logic has already caused side effects is still a security vulnerability.

**Q12.** Client and server unit tests pass, yet signature interoperability fails—what should you inspect?

**Answer:** Signed parts/references, canonicalization, namespaces, algorithm URIs, certificate token references, `KeyUsage`, and wire version/profile.

## Key Takeaways

- **WS-Security testing requires both directions:** client outbound/server inbound and server outbound/client inbound.
- **Signatures verify integrity/signer; encryption protects confidentiality; `UsernameToken` authenticates per profile; `Timestamp` bounds freshness.** No single mechanism replaces the others.
- Keystores, truststores, certificate identities, and key purposes must be cleanly separated between client and server roles.
- The presence of a signature does not prove the Body/Headers were signed; verify actual signed parts and the exact node processed by the application to prevent XML Signature Wrapping.
- `UsernameToken` must verify `PasswordType`, verifier, nonce, `Created`, and account state.
- An unexpired `Timestamp` does not prevent replays on its own; use a replay cache/nonce tracking with appropriate TTL and concurrency semantics.
- Integration tests must use real WSS4J and dedicated test PKI rather than replacing security interceptors with no-ops.
- Every negative test must prove the request is rejected before business side effects; the client must also fail closed when response security validation fails.
