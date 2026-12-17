# Server Authentication with Certificates in the TLS Handshake

When accessing a service over TLS, the client needs to verify that the other end is actually the server it intends to connect to. Encrypting the communication channel is only meaningful when the client knows the key being used belongs to the right server. If an attacker can stand in the middle of the connection and present their own key, the two sides can establish an encrypted channel while the client is communicating with the wrong entity.

In certificate-based server authentication mode, TLS uses digital certificates to bind a public key to a server identity. During the handshake, the client checks the certificate and trust path, matches the server identity against the target name, and then verifies cryptographic proof showing that the server can use the corresponding private key. Subsequent handshake messages protect the integrity of the negotiation process.

This lesson belongs to module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chapter `Authentication in TLS`. The content presents TLS and PKI authentication mechanisms at a general security level, independent of programming languages and deployment platforms.

After this lesson, learners will be able to:

- Explain the role of the server certificate in the TLS handshake.
- Distinguish between certificate path validation, hostname verification, and proof of private key possession.
- Describe the roles of the Certificate, CertificateVerify, and Finished messages in TLS 1.3.
- Explain how the client selects a trust anchor and checks the certificate purpose.
- Identify misconfigurations and attacks that can weaken server authentication.
- Design test cases for valid, mismatched-name, expired, untrusted certificates, and invalid handshake signatures.

## 1. Goals of Server Authentication

TLS (Transport Layer Security) provides a mechanism to establish a protected communication channel between two endpoints. In a typical connection to an HTTPS service, the client needs to verify the server before sending sensitive data. The server certificate is part of that mechanism.

Certificate-based server authentication answers the following questions:

1. Was the certificate issued by a CA within the client's trust domain?
2. Is the certificate still valid and suitable for server authentication?
3. Does the identity in the certificate match the server name the client wants to access?
4. Can the other end prove the right to use the private key corresponding to the public key in the certificate?
5. Are the handshake messages protected so that a man-in-the-middle cannot alter or splice another session?

These questions complement one another. Verifying the CA signature alone is insufficient if the certificate belongs to another domain. Matching the name alone is also insufficient if the certificate was issued by an untrusted CA. A valid certificate and path are still insufficient if the other end cannot prove the right to use the private key.

When all required conditions are met, the client has a basis to authenticate the server identity within the scope of its trust policy and continue using the negotiated session keys.

## 2. What Does a Server Certificate Contain?

A server certificate is typically an X.509 certificate. It binds one or more identifying names to a public key and is signed by a CA. Important fields and extensions include:

| Component | Significance for server authentication |
|---|---|
| Subject | Subject information; may contain a distinguished name, but CN should not be used by default in place of modern name-checking rules. |
| Subject Alternative Name (SAN) | Contains DNS names, IP addresses, or other identifiers that the certificate represents. This is typically where hostname verification is performed. |
| SubjectPublicKeyInfo | Contains the public key and the algorithm/parameters for interpreting that key. |
| Issuer | The organization that issued the certificate. |
| Validity | The time interval during which the certificate is valid, consisting of notBefore and notAfter. |
| Basic Constraints | Determines whether the certificate is a CA; a typical end-entity server certificate must not be used as a CA. |
| Key Usage | Restricts the cryptographic operations permitted for the key. |
| Extended Key Usage (EKU) | Can explicitly specify purposes such as TLS Web Server Authentication. |
| Signature Algorithm | The algorithm used by the CA to sign the certificate. |
| Signature Value | The signature protecting the signed portion of the certificate data. |

The corresponding private key is not contained in the certificate. The server must protect the private key in a hardware device, keystore, or controlled key management environment. The server only sends the certificate and generates signature proof during the handshake; it never sends the private key to the client.

A server may serve multiple domains or multiple virtual services. A certificate can contain multiple SANs, or the server can select an appropriate certificate based on the service name information provided by the client during the handshake. Regardless of which certificate the server selects, the client must still verify the target name it requested.

## 3. Server Authentication Flow in TLS 1.3

In TLS 1.3 using certificate-based server authentication, the main messages involved include Certificate, CertificateVerify, and Finished. The high-level sequence in a full handshake is as follows:

```text
Client                                          Server
   |                                               |
   |---------------- ClientHello ----------------->|
   |                                               |
   |<--------------- ServerHello ------------------|
   |<---------- EncryptedExtensions ---------------|
   |<--------------- Certificate -----------------|
   |<------------ CertificateVerify ---------------|
   |<---------------- Finished --------------------|
   |                                               |
   | Check chain, name, validity, purpose,         |
   | algorithms, and certificate status            |
   | Verify CertificateVerify signature            |
   | Verify Finished and handshake transcript      |
   |                                               |
   |---------------- Finished -------------------->|
   |                                               |
   |========== Protected application data =========|
```

The diagram shows a high-level flow for a full TLS 1.3 handshake with certificate-based server authentication. Messages and details may vary depending on the handshake mode, negotiated features, and whether client authentication is required.

### ClientHello

The client sends information to initiate the handshake, including supported TLS versions, key exchange groups, signature algorithms, extensions, and optionally the target server name via Server Name Indication (SNI).

SNI helps the server select the appropriate configuration or certificate when a network address serves multiple domains. SNI does not replace the client's step of checking the name in the certificate. The client must independently match the certificate against the target name requested by the application.

### ServerHello and Handshake Parameters

The server selects parameters matching the negotiated capabilities, including the version and key exchange group. These parameters contribute to establishing session secrets. Successful negotiation does not by itself authenticate the server identity; certificate validation and proof of key possession still need to be checked.

### Certificate

The server sends the end-entity certificate and may include intermediate CA certificates needed to build the path. The root certificate generally does not need to be sent because the client must have an independently configured trust anchor.

The client parses the certificate, identifies the issuer, public key, SAN, validity period, and extensions. The client then builds and verifies the path to an accepted trust anchor.

### CertificateVerify

The server uses the private key corresponding to the public key in the certificate to sign data bound to the handshake transcript. The client verifies the signature using the public key in the server certificate.

In TLS 1.3, the signed data has a specific authentication context and is bound to the session handshake transcript. This binding helps prove that the server can use the private key in the current session and role, while preventing a signature from another context from being arbitrarily reused.

CertificateVerify serves as proof of private key possession in the session. It does not replace certificate validation: if the certificate is untrusted or the server name does not match, a valid CertificateVerify signature still does not make the connection trustworthy.

### Finished

Finished verifies the integrity of the handshake transcript using authentication data generated from session secrets. The client checks the server's Finished to detect whether handshake messages were modified or are inconsistent with the established session keys.

Finished and CertificateVerify serve different roles. CertificateVerify proves the ability to use the private key associated with the certificate; Finished protects handshake integrity and confirms that the sender holds the corresponding handshake secret. Neither should be treated as a replacement for the other.

## 4. Three Verification Layers the Client Must Perform

A proper server authentication decision requires combining three primary layers.

### 4.1. Certificate Path Validation

The client needs to build a path from the server certificate through intermediate CAs to a configured trust anchor. Checks include:

- The signature on each certificate is verified using the public key of the corresponding issuer.
- Certificates in the path are valid at the time of verification.
- Intermediate CAs have Basic Constraints and Key Usage suitable for the issuing role.
- Path length and Name Constraints are enforced.
- Critical extensions are recognized and processed properly.
- Algorithms, key sizes, and parameters satisfy policy.
- Revocation status is checked according to the applicable policy.

Intermediate certificates may be sent by the server, but doing so does not make them automatically trusted. The trust anchor must come from a trust store or governance mechanism accepted by the client. A self-signed certificate sent by the server does not automatically become a trust anchor.

### 4.2. Server Identity Verification

After or during path validation, the client must verify whether the identity in the certificate matches the target name requested by the application.

For DNS names, the client applies DNS name-matching rules according to current standards and policies, typically based on SANs of type dNSName. For IP addresses, the corresponding SAN of type iPAddress must be checked; an IP string in a DNS name field should not be treated as equivalent. Reliance must not be placed solely on the CA name, the IP address over which the connection actually travels, or a name self-asserted by the server in handshake messages.

For example, an application accesses `api.example.test`, but the certificate only contains `admin.example.test`. Even if the certificate chain is valid and the CA signature is correct, the client must reject it because the identity does not match.

Wildcard certificates have specific matching rules and must comply with current standards. Custom wildcard rules that are broader than permitted—such as allowing a wildcard to span multiple unsupported label levels—should not be implemented.

### 4.3. Verification of Private Key Usage in the Session

The client verifies CertificateVerify using the public key in the certificate. Success indicates that the other end is able to use the corresponding private key in the current handshake session, under the security assumptions of the algorithm and protocol.

This is important because certificates and public keys can be publicly copied. An attacker holding only a copy of the certificate cannot produce a valid CertificateVerify signature without the ability to use the corresponding private key.

However, this proof does not prove that a specific human is operating the server, that the key has never been stolen, or that the server has not been compromised. If an attacker obtains the private key or permission to invoke the signing device, they can produce valid proof. Protecting the key and the server system remains a separate requirement.

## 5. Hostname Matching and the Role of SNI

SNI and certificate name checking are often mistaken for the same function:

- **SNI** is information sent by the client to inform the server which service name the client wants to access, assisting in virtual host or certificate selection.
- **Hostname verification** is the step where the client checks whether the received certificate represents the target name it intends to access.

The server might ignore SNI, select the wrong certificate, or misconfigure a virtual host. The client must still perform hostname verification. The fact that the server returns a certificate after receiving SNI must not be treated as proof that the name has been authenticated.

Example:

1. The client wants to connect to `payments.example.test`.
2. ClientHello sends SNI as `payments.example.test`.
3. The server selects a certificate whose SAN is `portal.example.test`.
4. The certificate path may be valid, but the name does not match.
5. The client rejects the connection due to identity verification failure.

If the service is accessed by IP address, the certificate needs to contain the appropriate IP identifier in the SAN per applicable rules. If the application uses an internal name, that name must be managed within an appropriate namespace and certificate profile. Hostname verification should not be disabled simply because the environment uses private names or non-public addresses.

## 6. Signature Algorithms and Compatibility

TLS negotiates the signature algorithms supported by both sides. In TLS 1.3, the `signature_algorithms` extension indicates the signature schemes that the client can verify. The server selects a scheme compatible with its key and certificate.

Algorithm families that may be encountered include RSA-PSS, ECDSA, and Ed25519, depending on the protocol version, profile, and capabilities supported by both sides. It is necessary to distinguish:

- The public key algorithm in SubjectPublicKeyInfo.
- The algorithm the CA used to sign the certificate.
- The signature scheme used in CertificateVerify.

These three pieces of information are related but not necessarily identical. For example, a CA might use RSA to sign a certificate containing an EC key of the server; during the handshake, the server might use ECDSA with its EC key to generate CertificateVerify.

The client needs to check that the scheme and parameters match the key in the certificate and the security policy. Downgrading to weaker algorithms just to complete the connection should be avoided. If no compatible and permitted scheme exists, the handshake must fail.

Compatibility must not take precedence over authentication. When algorithm migration is needed, the organization must update servers, certificates, and clients according to plan, while monitoring errors caused by legacy configurations.

## 7. Checking Certificate Purpose and Status

A certificate with a valid CA signature and matching name may still be unsuitable for server authentication. The client needs to enforce the following constraints:

**Validity period.** The current time must fall between notBefore and notAfter according to applicable rules. System clocks need to be synchronized to avoid misjudgment.

**Extended Key Usage.** The certificate must allow the server authentication purpose per the appropriate profile, commonly represented by serverAuth. If EKU restricts the certificate to another purpose, it must not be used for the server role.

**Key Usage.** Key operations must match the algorithm and how TLS uses the key. It must not be assumed that every certificate with a signing key is automatically suitable.

**Revocation status.** The client may use CRL, OCSP, or another mechanism per policy. If the status is revoked, the certificate must be rejected. If status cannot be checked or unknown is returned, a predefined policy applies; errors must not be silently treated as good.

**Algorithms and parameters.** Keys, hash functions, schemes, and parameters must be within the accepted list.

**CA policies and constraints.** Extensions such as Basic Constraints, Name Constraints, and Certificate Policies must be enforced along the path and per profile.

These checks are part of an overall decision. A good OCSP result or a successful CertificateVerify signature must not be treated as sufficient to skip the remaining conditions.

## 8. TLS 1.2 and TLS 1.3: Differences to Recognize

Both TLS 1.2 and TLS 1.3 can use certificates for server authentication, but message organization and cryptographic proofs differ.

In TLS 1.3, the certificate-based server authentication flow uses Certificate and CertificateVerify, followed by Finished protecting handshake integrity. CertificateVerify signs data bound to the transcript and the server's role context.

In TLS 1.2, the server sends Certificate. With cipher suites using ephemeral key exchange such as (EC)DHE, ServerKeyExchange may contain the server's signature over the key exchange parameters and related handshake data. The client verifies that signature using the public key in the certificate. How key possession is proved depends on the negotiated cipher suite and key exchange method.

Message names or assumptions from the two versions must not be mixed. When analyzing logs or troubleshooting errors, the actual TLS version and handshake mode must be identified. Modern configurations should prefer recommended versions and algorithm suites while retiring legacy mechanisms that no longer meet policy.

TLS can also use PSK-based authentication or modes that do not send certificates. Those modes lie outside the certificate-based server authentication flow presented here and have separate authentication rules.

## 9. Server Certificates and Client Authentication

Server authentication is the client verifying the server's identity. TLS can also support certificate-based client authentication (mutual TLS or mTLS), though this is a separate requirement.

In mTLS:

- The server requests a client certificate.
- The client sends a certificate and proof of private key possession per the protocol.
- The server verifies the path, identity, purpose, and status of the client certificate.
- The server applies a separate authorization policy for the authenticated identity.

Successful server authentication does not mean the client has also been authenticated. Likewise, a valid client certificate does not replace the client verifying the server certificate. The two directions may use different CAs, namespaces, profiles, and policies.

In many public services, the server authenticates with a certificate while the client authenticates with an application mechanism such as an account or token. In internal service-to-service systems, mTLS may be used to authenticate both sides. Regardless of the model, it is necessary to clearly define which side is authenticated at which step and where access decisions are made.

## 10. Common Mistakes and Security Risks

| Mistake | Consequence | Proper handling |
|---|---|---|
| Disabling certificate validation | The client may connect to an impersonating server | Always verify the chain and policy |
| Disabling hostname verification | A certificate valid for another name is still accepted | Match SAN against the target name |
| Trusting a certificate sent by the server | The sender may supply an untrusted CA or certificate | Only use governed trust anchors |
| Checking only the CA signature | Ignores identity, purpose, and validity period | Perform full path validation and identity checks |
| Skipping CertificateVerify | Cannot prove the other side uses the corresponding private key | Verify the handshake signature proof |
| Skipping Finished | Does not fully verify handshake integrity | Verify the Finished message per the protocol |
| Accepting expired certificates | Continues trusting a certificate past its validity period | Check notBefore/notAfter and clock |
| Ignoring EKU/Key Usage | Certificate is used outside its issued purpose | Check purpose suitability for the role |
| Treating OCSP unknown as good | A certificate with unknown status may pass checks | Apply a dedicated unknown policy |
| Algorithm downgrade | May weaken the protection level of authentication | Only accept approved schemes and parameters |
| Using SNI as identity proof | Selects the right virtual host without checking the certificate | Client independently checks the name in SAN |
| Arbitrarily adding a CA to fix errors | Expands the trust domain out of control | Govern the trust store via an approval process |

Some libraries or devices provide a "skip certificate errors" option for testing. Such configuration must not enter production environments. Internal testing should use an intentionally configured test CA and properly profiled certificates instead of disabling validation.

## 11. Practical Scenarios

### Scenario A: Valid certificate but wrong name

An application accesses `api.example.test`. The server sends a certificate with a valid trust chain, valid signature, and within validity, but the SAN only contains `www.example.test`.

Result: the client rejects it because the identity does not match. A trusted CA does not prove the certificate represents the specific target name.

### Scenario B: Correct name but untrusted CA

The server sends a certificate whose SAN matches the service name, but the certificate was signed by an internal CA not yet installed in the client's trust store.

Result: the client rejects the path. If this is a legitimate internal service, the CA needs to be distributed through a trust governance process. Do not accept a CA merely because the certificate name matches.

### Scenario C: Valid certificate and path but private key unavailable

The server has a valid certificate but cannot access the corresponding private key, or the signing device cannot perform the operation.

Result: the server cannot produce a valid CertificateVerify and the handshake fails. A public certificate alone is insufficient to prove key usage rights.

### Scenario D: Correct certificate but OCSP unavailable

The client verifies the path and name, but cannot retrieve a fresh status from the OCSP responder.

Result: handle according to the approved status policy. A valid cached response or suitable CRL may be used if permitted; if sufficiently trustworthy evidence is unavailable, apply fail-closed or a bounded fallback. Never treat connection failure as good.

### Scenario E: Server selects the wrong certificate due to SNI

One address serves multiple domains. The client sends SNI for name A, but the server is misconfigured and sends a certificate for name B.

Result: the client rejects it because hostname verification fails. The server must fix its certificate selection configuration; never ask the client to skip hostname checks.

### Scenario F: Man-in-the-middle with its own certificate

An attacker intercepts the connection and sends a certificate issued by the attacker's CA for another domain. If the client properly checks the trust chain and target name, the certificate will be rejected. If the client disables validation or accepts arbitrary certificates, the attacker can establish two separate channels and relay data.

## 12. Testing Certificate-Based Server Authentication

The test suite must verify each layer independently as well as the overall handshake outcome.

| Test case | Setup | Expected result |
|---|---|---|
| Valid certificate | Trusted path, matching SAN, within validity, valid purpose and algorithms | Handshake succeeds |
| Untrusted CA | Chain ends at a CA outside the trust store | Rejected |
| Missing intermediate CA | Unable to build complete path | Rejected, or proceed only after fetching issuer from an allowed source and fully verifying |
| Wrong DNS name | SAN does not match target hostname | Rejected |
| Wrong IP address | SAN lacks matching iPAddress | Rejected |
| Expired certificate | notAfter has passed | Rejected |
| Not-yet-valid certificate | Verification time is before notBefore | Rejected |
| Unsuitable EKU | Server authentication not permitted | Rejected |
| Unsuitable Key Usage | Key not permitted for required usage | Rejected |
| Revoked certificate | CRL/OCSP reports revoked | Rejected per policy |
| Unknown status | Responder cannot determine status | Apply unknown policy; do not treat as good |
| Unsupported critical extension | Certificate contains an unrecognized critical extension | Path rejected |
| Disallowed algorithm | Certificate or signature uses a prohibited scheme | Rejected |
| Invalid CertificateVerify | Handshake signature fails verification with key in certificate | Handshake fails |
| Missing CertificateVerify | Server fails to provide required proof in certificate mode | Handshake fails |
| Invalid Finished | Transcript or Finished message authenticator mismatches | Handshake fails |
| SNI selects wrong certificate | Server sends a certificate not representing the requested name | Client rejects |
| Unconfigured self-signed CA | Server sends a self-signed certificate outside the trust domain | Rejected |
| Stale OCSP response | Response exceeds freshness limit | Not used as current status |
| Server lacks private key | Cannot generate valid CertificateVerify signature | Handshake fails |

Beyond pass/fail results, verify that:

- The client does not send sensitive application data before server authentication completes per the protocol.
- There is no automatic retry mode that bypasses certificate errors.
- Logs distinguish trust chain, hostname, validity, revocation status, and handshake signature failures.
- Private keys or session secrets are not written to logs.
- Trust store configuration is governed and does not automatically expand upon errors.
- Server certificate and key rotation do not cause valid clients to lose authentication capability outside the defined change window.
- Supported TLS versions enforce their respective validation rules.

## 13. Procedure for Evaluating a TLS Connection

When investigating or designing server authentication, the following evaluation sequence can be used:

1. Identify the target name the application wants to connect to and the SNI sent.
2. Identify the negotiated TLS version and handshake mode.
3. Receive the server certificate and any accompanying intermediate certificates.
4. Build the path to a configured trust anchor.
5. Check signatures, validity, CA constraints, extensions, algorithms, and revocation status.
6. Match SAN against the target DNS name or IP address per current rules.
7. Check Key Usage, EKU, and server authentication purpose.
8. Verify CertificateVerify using the public key in the server certificate.
9. Verify Finished and handshake transcript integrity.
10. Only after mandatory conditions pass, proceed to use the channel for application data.

Detailed execution order may vary by TLS version and validation component, but the final decision must encompass all mandatory conditions. One step must not be replaced by another merely because an individual signature or status is valid.

## 14. Design and Operations Checklist

Before putting certificate-based server authentication into operation, check:

1. Which CA issued the certificate and through what governed channel is the trust anchor distributed?
2. Does the server send enough intermediate certificates for the client to build the path?
3. Does the client thoroughly check signatures and constraints of every certificate in the path?
4. Does the SAN contain the exact DNS name or IP address required by the application?
5. Is SNI used to select the appropriate certificate without replacing hostname verification?
6. Is the certificate still valid and does it have appropriate Key Usage/EKU?
7. Are the key algorithm, CA signature, and CertificateVerify scheme within policy?
8. Can the server generate CertificateVerify using the corresponding private key?
9. Does the client verify Finished and the handshake transcript?
10. Under what policy are CRL/OCSP or other status mechanisms handled?
11. Is there any mechanism disabling certificate or hostname validation in production?
12. Are verification errors bypassed via retry, fallback, or downgrade?
13. Do logs distinguish failure causes without exposing secrets?
14. Are tests conducted for wrong name, unknown CA, expired, revoked, invalid CertificateVerify, and invalid Finished?
15. Have certificate replacement, key rotation, and trust store update procedures been rehearsed?

## Conclusion

Certificate-based server authentication in TLS is a coordinated chain of checks. The client verifies the certificate path to an accepted trust anchor, checks validity and purpose, matches the identity in the SAN against the target name, and then verifies proof that the server can use the corresponding private key. In TLS 1.3, CertificateVerify binds the signature to the transcript and server role; Finished protects the integrity of the handshake process.

SNI helps the server select a certificate but does not authenticate identity on behalf of the client. Nor does a good OCSP status replace path or hostname checks. If a certificate is untrusted, has the wrong name, is expired, has an improper purpose, or handshake proof is invalid, the connection must fail per policy. Maintaining full validation, governing the trust store, and testing failure cases help prevent connections to impersonating servers and protect application data.
