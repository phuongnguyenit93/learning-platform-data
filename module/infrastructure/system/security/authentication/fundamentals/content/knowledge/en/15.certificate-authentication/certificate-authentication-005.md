# Certificate Validation

## 1. What is certificate validation?

**Certificate validation** is the process of checking whether a digital certificate can be trusted for a **specific purpose and identity**. In PKI (Public Key Infrastructure), an X.509 certificate typically binds a public key to a subject or identifiers such as a DNS name, URI, email, or service identity. The CA's digital signature protects the integrity of the certificate and confirms the CA issued it; however, a valid signature **does not automatically prove the certificate is suitable for every connection or every action**.

The verifier must answer the following questions:

- Does the certificate chain back to a **trust anchor** accepted by the system?
- Is each CA's signature in the chain valid, and are CA constraints satisfied?
- Is the certificate currently within its validity period, unrevoked per policy, and used for the right purpose?
- Does the identity in the certificate match the **target the client intends to connect to**?
- Is the public key used in the right protocol, algorithm, and context?
- If the certificate authenticates a client/service, is the verified identity mapped to the appropriate principal and permissions?

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, certificate validation connects digital identities, certificates, private keys, TLS/mTLS, credentials, sessions, and authorization. Learners must distinguish trust chain validation from hostname checking, certificate verification from proof of possession, and authentication from authorization.

## 2. X.509 and components in PKI

An X.509 v3 certificate typically contains the following key information:

| Field/extension | Meaning | Why the verifier needs to care |
| --- | --- | --- |
| **Subject** | The subject described in the certificate | May contain an X.500 name; not always the identifier used for hostname checks |
| **Subject Alternative Name (SAN)** | Alternative names/identifiers such as DNS, IP, URI, email | Usually where hostname or service identity is checked |
| **Issuer** | The CA that signed/issued the certificate | Identifies the issuer to be verified in the chain |
| **Serial Number** | Serial number assigned by the issuer | Combined with the issuer to identify the certificate, e.g., for revocation lookups |
| **Validity (Not Before/Not After)** | Time window during which the certificate is valid | Certificates outside the validity window are rejected under standard rules |
| **Subject Public Key Info** | Algorithm and public key | Used to verify signatures or establish keys per protocol |
| **Signature Algorithm / Signature** | Issuer's algorithm and signature | Checks integrity and issuance signature |
| **Basic Constraints** | Indicates CA or end-entity and path length limit if present | Prevents server/user certificates from posing as CAs |
| **Key Usage (KU)** | Permitted cryptographic key usages | For example, digitalSignature, keyCertSign, cRLSign |
| **Extended Key Usage (EKU)** | Extended usage purposes | For example, serverAuth, clientAuth, codeSigning |
| **Certificate Policies** | Applicable policy OIDs | May need validation in PKIs with specific policy requirements |
| **CRL Distribution Points / AIA** | References to CRL, OCSP, or issuer certificate | Assists path building and status checking, depending on policy |

Fields and extensions must be interpreted according to applicable standards and certificate profiles. Not every extension is mandatory in every certificate type; absence or differing values can lead to different outcomes depending on intended usage.

### 2.1. CA, intermediate, and trust anchor

PKI typically has a hierarchical structure:

~~~mermaid
flowchart TD
    R[Root CA / Trust Anchor] --> I[Intermediate CA]
    I --> L[Leaf certificate: server / client / service]
    L --> K[Public key used in protocol]
~~~

- **Root CA:** typically a trust anchor installed or configured separately in the trust store. A root may be self-signed, but trust does not come from being self-signed; it comes from the verifier having chosen to trust that root.
- **Intermediate CA:** a CA certificate signed by an upper CA, used to issue subordinate certificates. There may be multiple intermediates.
- **Leaf/end-entity certificate:** the terminal certificate for a server, client, user, device, or workload; normally not permitted to sign other certificates.

The trust anchor is the policy input to the path validation process. A certificate with a valid signature from a CA not in the appropriate trust store does not automatically become trustworthy.

## 3. Chain building and path validation

These two tasks often go together, but are not the same:

- **Path building:** finding a certificate chain that can link from the leaf through intermediates to an appropriate trust anchor. Intermediate certificates may come from the server, a local store, or a system-configured source.
- **Path validation:** checking whether the selected chain satisfies trust rules and policies.

A chain may be built successfully yet still fail validation due to an invalid signature, expiration, invalid CA constraint, disallowed algorithm, wrong intended usage, or failure to satisfy policy.

~~~mermaid
flowchart TD
    A[Leaf certificate] --> B[Build candidate chain]
    B --> C{Path to trust anchor?}
    C -- No --> X[Reject: untrusted / incomplete path]
    C -- Yes --> D[Verify signatures and issuer links]
    D --> E[Check validity, constraints, policies]
    E --> F[Check KU/EKU and purpose]
    F --> G[Check revocation per policy]
    G --> H[Check expected identity: SAN/hostname]
    H --> I{All conditions pass?}
    I -- No --> X
    I -- Yes --> Y[Certificate valid for specific purpose]
~~~

The diagram illustrates verification groups conceptually; exact order and implementation depend on the library, protocol, and profile. **Hostname verification** checks the connecting peer's identity and usually must run alongside server certificate verification. Path validation success alone must not be treated as enough to trust that the server matches the intended name.

### 3.1. Signatures and issuer relationship

For each lower certificate, the verifier checks its signature using the corresponding issuer's public key. It must also validate the issuer/subject relationship, CA constraints, and path rules. Never just read the Issuer field and trust that name string; a name field is not a signature.

A leaf certificate must typically have Basic Constraints indicating it is not a CA. A CA certificate must satisfy CA:TRUE and Key Usage requirements such as keyCertSign when required by profile. If a CA specifies pathLenConstraint, the chain must not exceed the allowed number of intermediate CAs.

### 3.2. Trust store and trust anchor

A trust store is the configuration containing or referencing the trust anchors accepted by an application. Operating systems, runtimes, browsers, Java keystores, container images, and individual applications may use different trust stores.

Operational questions:

- Which roots are trusted, and who approves additions/removals?
- Does the application use the OS trust store, runtime trust store, or a dedicated trust store?
- When a CA is compromised, how are trust updates distributed?
- Do test/dev environments inadvertently trust inappropriate CAs in production?
- Is trust configured more broadly than necessary for a tenant/service?

Never add a CA to a trust store just to "make certificate errors go away" without understanding whom that CA issues to, who controls its private key, and what trust scope is being granted.

## 4. Server identity verification: SAN and hostname

When a client connects over HTTPS to api.example.test, it must verify that the certificate matches **the server name the client intends to connect to**. A chain signature may be valid while the certificate was issued for a different name.

Modern practice is to check DNS/IP names against **Subject Alternative Name (SAN)** matching the identifier type. Do not rely on Common Name (CN) as an arbitrary fallback if SAN does not match.

| Address accessed by client | SAN type to verify |
| --- | --- |
| https://api.example.test | dNSName: api.example.test |
| https://192.0.2.10 | iPAddress: 192.0.2.10 |
| A service identity URI in a workload system | uniformResourceIdentifier per agreed profile |

DNS names and IPs are not the same type. An IP string placed in dNSName is not equivalent to an iPAddress SAN. If a client connects via an IP literal, the verifier must check the corresponding IP SAN.

### 4.1. Wildcards

Wildcard certificates can match certain subdomains under hostname matching rules, but you should never write wildcard matching logic yourself. For example, *.example.test typically matches api.example.test, but not v1.api.example.test or example.test. Use the verifier of a trusted TLS stack and comply with current hostname verification rules.

### 4.2. SNI is not identity verification

**Server Name Indication (SNI)** lets the client send the desired server name in the TLS ClientHello so the server can select the right certificate. SNI helps select the virtual host/certificate; it does not replace the client verifying SAN and chain after receiving the certificate.

A server may return a certificate based on SNI, yet the client must still verify that the returned certificate matches the intended hostname.

## 5. Validity, algorithms, and purpose constraints

### 5.1. Validity period

The verifier checks that the current time falls between Not Before and Not After, accounting for clock skew per protocol/policy. An inaccurate system clock can cause errors with valid certificates or inadvertently accept out-of-window certificates if custom logic is weak.

An unexpired certificate does not mean the key has not been compromised or the certificate has not been revoked. Validity and revocation are two separate checks.

### 5.2. Key Usage and Extended Key Usage

**Key Usage** restricts the cryptographic operations permitted for the key. **Extended Key Usage** describes higher-level purposes, such as TLS server authentication or client authentication. The verifier must enforce the right profile for the specific purpose; never accept a certificate merely because its chain signature is valid if EKU/KU does not match.

Examples:

- TLS server certificates typically require serverAuth purpose per profile.
- TLS client certificates may require clientAuth.
- CA certificates require appropriate certificate-signing permissions, not just a valid public key.
- Code-signing certificates are not automatically suitable for TLS client authentication.

### 5.3. Algorithms and key sizes

Policies must disallow weak algorithms or configurations no longer considered acceptable. The verifier must validate signature algorithms and key types against policy; do not blindly accept every algorithm supported by the library.

Do not write manual string checks on algorithm names and assume all encodings/parameters are covered. Use an up-to-date PKI/TLS library and explicitly configure permitted algorithms, curves, and policies.

### 5.4. Name Constraints and Certificate Policies

A CA may be restricted by namespace or policy. **Name Constraints** can limit the DNS names, IP ranges, URIs, or other namespaces that a CA is permitted to issue for. **Certificate Policies** can indicate policy OIDs that a relying party must verify in a specialized PKI.

If an application ignores constraints or implements incomplete custom path validation, certificates may be accepted outside the CA's authorized scope. In environments with compliance requirements, clearly define policy OIDs, trust anchors, path lengths, name constraints, and critical extension handling.

## 6. Revocation: CRL, OCSP, and certificate status

A certificate may be revoked prior to its expiration date due to private key compromise, incorrect information, lost device, employee departure, or CA mis-issuance. The verifier must apply an appropriate revocation policy.

| Mechanism | How it works | Advantages | Limitations |
| --- | --- | --- | --- |
| **CRL (Certificate Revocation List)** | CA signs a list of revoked serial numbers, published periodically | Can be downloaded and cached to check multiple certificates | List can grow large or update slowly; requires verifying CRL signature and timestamps |
| **OCSP (Online Certificate Status Protocol)** | Client queries a responder for the status of a specific certificate | Can obtain status closer to usage time | Depends on network/responder; privacy, availability, and caching concerns |
| **OCSP stapling** | TLS server sends a CA/responder-signed OCSP response alongside the handshake | Reduces direct client queries and reduces access metadata exposure | Must verify response, validity period, signature, and handle missing/expired responses per policy |
| **Short-lived certificates** | Short-lived certificates to reduce the exposure window | Reduces dependence on revocation in some systems | Requires automated reissuance, revocation/rotation, and fast incident response |

### 6.1. Good, revoked, unknown

OCSP can return statuses such as good, revoked, and unknown. Do not interpret good as an absolute guarantee that the certificate was never compromised; it is the status reported by the responder at that point in time based on its data.

unknown does not mean good. The system must have an explicit policy when status cannot be determined. Depending on risk level, the system may fail closed (reject) or use a controlled decision; checks must never be silently skipped in all cases.

### 6.2. Soft-fail and hard-fail

- **Hard-fail:** reject the connection if required revocation status cannot be checked.
- **Soft-fail:** in some configurations, proceed per policy if the revocation service is unreachable.

There is no rule that "soft-fail is always right" or "hard-fail is always right." Payment servers, control planes, or privileged systems may need stricter policies than lower-risk services. The decision must consider availability, responder denial-of-service risks, cache durations, certificate lifetimes, and compliance requirements.

## 7. TLS server authentication and mutual TLS

### 7.1. TLS server authentication

In standard HTTPS:

1. The client connects to a hostname/IP and begins the TLS handshake.
2. The server sends its certificate chain.
3. The client builds and validates the path to a trust anchor.
4. The client checks validity period, purpose, algorithms, revocation per policy, and server name in SAN.
5. The TLS handshake verifies the server holds the private key corresponding to the certificate through a signature or TLS-version-appropriate handshake mechanism.
6. Both sides establish an encrypted channel.

**Certificate validation and proof of possession** work together. A copied certificate file is not enough for a server to complete the handshake as the private key owner if the private key has not been compromised.

### 7.2. Mutual TLS (mTLS)

In mTLS, the server also asks the client to send a certificate. The server validates the client certificate's chain and attributes, while the TLS handshake proves the client controls the corresponding private key.

~~~mermaid
sequenceDiagram
    participant C as Client / Workload
    participant S as Server / API Gateway
    C->>S: ClientHello
    S-->>C: Server certificate chain
    C->>C: Validate server chain + SAN/hostname
    C->>S: Client certificate request
    C->>S: Client certificate + proof of private key
    S->>S: Validate client chain, EKU, identity, revocation
    S-->>C: TLS handshake complete
    C->>S: API request over mTLS
    S->>S: Map certificate identity to principal
    S->>S: Authorization by resource/action
~~~

mTLS fits service-to-service communication, workload identities, managed devices, or enterprise clients. However, remember:

- A client certificate establishes identity per the configured PKI and profile; it does not prove a human is sitting in front of the device.
- The server must map the certificate identity (e.g., SAN URI/DNS or subject per profile) to an authorized principal.
- A valid certificate does not grant access to every API; authorization remains separate.
- Issuance, rotation, revocation, private keys, trust stores, and offboarding must be managed.
- If TLS terminates at a gateway, the backend must receive identity over an authenticated internal channel; never trust headers supplied directly by external clients.

## 8. Certificate authentication is not legal identity verification

A certificate confirms that an issuer bound a public key to certain subject/SAN details according to a profile. The level of identity proofing depends on the CA, certificate type, and issuance policy.

| Certificate type | What it can prove | What must not be inferred |
| --- | --- | --- |
| Domain-validated TLS | CA confirmed the requester controls the domain via the CA's validation method | Legal identity of the organization owning the domain |
| Organization-validated TLS | Certain organizational details were checked by the CA per profile | The person operating the connection is a specific authorized employee |
| Internal client certificate | Device/workload or internal identity issued by the organization's CA | Permission to call every API in the system |
| PKI user certificate | User identity/attributes verified per issuance workflow | The user recently completed MFA or the session is still safe |
| Code-signing certificate | Key certified by a CA for code signing per profile | The code is safe or free of malware |

Do not use Subject CN or email in a certificate as a principal without a controlled profile and mapping rules. A display name can collide; a normalized SAN URI/DNS or stable internal PKI identifier is usually preferable.

## 9. Trust boundaries and principal mapping

A certificate authentication workflow involves different trusted parties:

1. **CA/issuer:** responsible for issuance per policy.
2. **Trust store owner:** decides which CAs are trusted.
3. **TLS stack/verifier:** checks chain, purpose, validity period, names, and status.
4. **Application:** maps the verified identity to an internal principal.
5. **Authorization service:** decides whether the principal has permission for a resource/action.

~~~mermaid
flowchart TD
    A[Certificate from peer] --> B[TLS / PKI verifier]
    B --> C{Path + name + purpose + status valid?}
    C -- No --> X[Reject handshake/request]
    C -- Yes --> D[Verified certificate identity]
    D --> E[Map identity to principal]
    E --> F[Authorization policy]
    F --> G{Authorized?}
    G -- No --> H[403 / deny]
    G -- Yes --> I[Execute action]
~~~

Certificate verification usually occurs at the TLS layer; the application receives peer information already verified by the TLS stack. Still, you must know **which trust store and policy the TLS stack uses**, how certificate identity is passed to the application, and whether a proxy/gateway can be bypassed.

If a gateway adds an X-Client-Cert-Subject header, the backend may trust that header only when:
- Only the gateway is allowed to connect to the backend.
- The gateway strips any client-sent header of the same name and generates the value fresh.
- The gateway–backend connection is properly protected and authenticated.
- The backend verifies the forwarded identity according to an explicit internal contract.
- Permissions are still checked at the backend by principal/resource/action.

## 10. Client/server configuration and common mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Disabling certificate verification to fix TLS errors | Accepts spoofed servers or MITM | Fix trust store, chain, or hostname; never disable verification in production |
| Checking only chain signature | Accepts a CA-valid certificate for the wrong hostname | Check SAN/hostname alongside path validation |
| Trusting CN arbitrarily instead of SAN | Incorrect or unexpected hostname identification | Use modern SAN-based hostname verification |
| Trusting every CA in production | Overly broad trust domain | Minimal trust store, change management, and auditing |
| Not checking EKU/KU | Certificate used for wrong purpose | Enforce appropriate certificate purpose/profile |
| Not handling revocation | Continues trusting revoked keys/certificates | CRL/OCSP or short-lived certificates per policy |
| Soft-failing all OCSP/CRL errors | Adversaries can induce check failures to bypass revocation | Define fail behavior by risk and log incidents |
| Accepting self-signed certificates uncontrolled | Any peer can forge an identity | Only pin/trust specific certificates via explicit management if used |
| Mapping CN/email directly to roles | Identity collisions or privilege escalation | Stable mapping, allowlists, and separate authorization |
| Trusting client-sent certificate headers | Identity spoofing through proxies | Gateway strip/overwrite, authenticate internal connections |
| Not rotating keys/certificates | Old keys stay in use long-term, hard to respond to leaks | Automate issuance, renewal, rotation, and revocation |
| Testing only the happy path | Failures in missing chains, expired certs, or wrong purposes go undetected | Thoroughly test both success and failure cases |

### 10.1. Never disable TLS verification in production

Settings such as rejectUnauthorized=false, trust-all managers, or callbacks always returning true eliminate server identity verification. When encountering certificate errors, find the actual root cause: missing CA chain, wrong trust store, hostname mismatch, skewed system clock, expired certificate, or proxy TLS inspection.

If development environments need an internal CA, install the test CA in a controlled manner into that environment's dedicated trust store. Never disable verification just to "make it run."

## 11. Operational certificate verification examples

The following commands are diagnostic examples; syntax and output may vary across OpenSSL versions and operating systems.

### 11.1. Inspecting certificate details

~~~bash
openssl x509 -in server.crt -noout -subject -issuer -dates -serial -ext subjectAltName -ext keyUsage -ext extendedKeyUsage
~~~

This command inspects key fields, but **does not prove the certificate is trusted**. Chain and purpose must be verified separately.

### 11.2. Checking chain and hostname

~~~bash
openssl verify -CAfile trusted-roots.pem -untrusted intermediates.pem -purpose sslserver -verify_hostname api.example.test server.crt
~~~

This command illustrates path verification with specified trusted roots, supplied intermediates, and TLS server purpose, including hostname. Select the correct trust/intermediate files and check options for your OpenSSL version.

### 11.3. Observing a TLS handshake

~~~bash
openssl s_client -connect api.example.test:443 -servername api.example.test -showcerts -verify_return_error -verify_hostname api.example.test
~~~

SNI sends the server name so the server selects a certificate; verify_hostname requests name verification; verify_return_error returns verification errors instead of only printing warnings in certain cases. Ensure the trust store is properly configured for the test environment.

These commands are for **diagnostics and verification**, not to be embedded in production applications in place of a TLS library. Applications should use maintained TLS/PKI APIs with explicit verification settings.

## 12. Provisioning, rotation, and revocation processes

Certificate authentication is only secure when the PKI lifecycle is actively operated:

1. **Identity proofing/enrollment:** verify the subject or workload is authorized to receive a certificate.
2. **Key generation:** generate the private key in a suitable place; prefer keeping keys inside an HSM/TPM/secure enclave or protected keystore when required.
3. **CSR and issuance:** generate a Certificate Signing Request; CA validates the request and issues the certificate per profile.
4. **Distribution:** distribute the certificate/public chain to the right workload; never send private keys over unprotected channels.
5. **Validation/use:** verifier checks chain, identity, purpose, validity period, and revocation per policy.
6. **Renewal/rotation:** issue a new certificate before expiration, rotate keys when policy requires, and update services without downtime.
7. **Revocation:** when keys are compromised, devices lost, or identities no longer valid, revoke the certificate and handle related caches/sessions.
8. **Offboarding:** when a service or employee leaves the system, revoke corresponding identities and credentials, remove access, and audit.

Automate issuance/renewal at scale, yet protect the automation infrastructure: CA signing keys, workload identity bootstrapping, CSR creation permissions, and issuance policies are all critical assets.

### 12.1. Rotation is not just swapping a certificate file

If a server swaps its certificate while copies of the old private key remain scattered in multiple places, rotation is incomplete. Identify every key copy, service using the credential, cache, client trust, and revocation timing. With mTLS, both sides must have an overlap plan to update to the new certificate without disrupting connections.

## 13. Certificate validation review checklist

| Question | Sign of good design |
| --- | --- |
| Where are trust anchors chosen? | Governed trust store, not trusting every CA |
| Are chains built and validated properly? | Signatures, issuer links, CA constraints, path length, and policies checked |
| Do SAN/hostnames match? | DNS/IP checked by exact type, no arbitrary fallback |
| Is the validity period valid? | NotBefore/NotAfter and clocks handled properly |
| Are KU/EKU suitable? | Certificate purpose verified per protocol |
| Are algorithms and key sizes controlled? | Policies disallow weak configurations, libraries updated |
| How is revocation handled? | CRL/OCSP/short-lived per policy; explicit decisions for unknown/unavailable |
| Is there proof of possession? | TLS handshake or protocol proves peer holds private key |
| How is identity mapped? | Stable Subject/SAN, accurate tenant and principal |
| Is authorization separate? | Valid certificate does not auto-grant permissions; policy checks resource/action |
| Do proxies forward identity safely? | Strip client headers, authenticate gateway/backend |
| Is the certificate lifecycle managed? | Issuance, renewal, rotation, revocation, and offboarding |
| Are negative cases tested? | Wrong hostname, missing chain, expired, revoked, wrong EKU, bad signature |
| Is TLS verification disabled anywhere? | No trust-all or skipped checks in production |

### Self-check scenarios

**Scenario 1:** A certificate has a valid signature from a trusted CA, but its SAN is other.example.test while the client connects to api.example.test. Should it be accepted?

**Answer:** No. A valid path does not replace hostname verification. The identity in the SAN must match the name the client intends to connect to.

**Scenario 2:** A certificate is unexpired, yet OCSP returns revoked. Can it still be used because NotAfter has not passed?

**Answer:** Not under standard revocation policy. Revoked is a status independent of the validity period and must be handled with appropriate rejection/revocation.

**Scenario 3:** mTLS verifies the certificate of workload inventory-reader. May it be assumed that this workload can call every API?

**Answer:** No. The certificate verifies identity per PKI; authorization must still verify the principal's permissions on resources/actions.

**Scenario 4:** An application hits a missing-intermediate chain error and temporarily disables TLS verification to proceed. Is that the right fix?

**Answer:** No. Provide the appropriate intermediate/trust chain or fix the trust store configuration; disabling verification eliminates protection against server spoofing.

**Scenario 5:** The OCSP responder is unreachable. Should certificates always be accepted?

**Answer:** There is no universal answer. A soft-fail/hard-fail policy is needed based on risk, service type, certificate TTL, caching, and compliance requirements; never silently ignore it.

## 14. Key takeaways

**Certificate validation assesses whether a certificate can be trusted for a specific purpose and identity.** This requires chaining to a trust anchor, verifying signatures and CA constraints, validity period, algorithms, KU/EKU, revocation, and SAN/hostname identity. A valid signature or unexpired certificate alone is insufficient.

In TLS/mTLS, certificate validation works alongside **private key proof of possession** to authenticate the peer. Afterwards, the application must still map the verified identity to a principal and enforce authorization. Manage the entire lifecycle of issuance, trust stores, renewal, rotation, revocation, and offboarding; never disable certificate verification in production just to bypass connection errors.
