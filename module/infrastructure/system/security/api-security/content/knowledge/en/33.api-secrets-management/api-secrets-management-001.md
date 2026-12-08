# How Do Secrets, Tokens, Keys, and Certificates Differ?

In the `SECURITY_API_SECURITY` module, credential management is part of API security design. An API may use an access token to authenticate requests, an API key to identify an integration, a cryptographic key to sign or encrypt data, and a certificate to verify which server or workload a public key belongs to. These concepts are related, but they are not synonymous. Confusing them easily leads to storing them improperly, granting overly broad permissions, rotating the wrong artifact, or trusting a certificate as if it automatically grants business permissions.

The first distinction to make is that **a secret describes the sensitivity level of data**, whereas **a token, key, and certificate describe a specific type of artifact or security mechanism**. An access token can be a secret because anyone holding a bearer token can use the permissions it grants. A private key is a secret because others could forge signatures or decrypt data if they obtain it. An X.509 certificate typically contains a public key and public metadata; it is not a private key and generally does not need to be kept secret, although issuing, revoking, and protecting the integrity of certificates remain very important.

## 1. Quick Overview: Where Do the Four Concepts Differ?

| Concept | Nature | What is it used for? | Must it be kept secret? | Examples |
|---|---|---|---|---|
| **Secret** | Classification of sensitive data that unauthorized parties should not read or use | Protecting credentials, key material, and sensitive values | Yes | Passwords, API keys, client secrets, access tokens, private keys |
| **Token** | A value representing permissions, a session, or authentication information; semantics depend on token type | Proving access rights or passing claims between components | Usually yes, especially bearer tokens | OAuth access tokens, refresh tokens, OIDC ID tokens, opaque session tokens |
| **Key** | Cryptographic material used by algorithms | Encryption/decryption, signing/signature verification, MAC, key derivation | Depends on type; private/symmetric keys must be kept secret | AES keys, HMAC keys, RSA private keys, EC private keys |
| **Certificate** | Digitally signed document binding a public key to an identity/attributes | Allowing other parties to verify a public key and identity along a trust chain | Usually no; the certificate is public, while the corresponding private key must remain secret | X.509 server certificates, client certificates for mTLS |

These concepts can overlap. An API key is usually a credential and also a secret. An access token usually must be protected as a secret. A private key is key material and at the same time a secret. A certificate is usually not a secret, but a certificate is not trustworthy without verifying its signature, chain, validity period, and identity name.

```mermaid
flowchart TD
    S[Secret: data that must be protected] --> T[Token: credential/claims]
    S --> K[Private or symmetric key]
    C[X.509 Certificate] --> P[Contains public key and identity metadata]
    P --> V[Verify signature, trust chain, validity, and SAN]
    T --> A[Authentication / delegated access]
    K --> X[Encrypt, decrypt, sign, or MAC]
    V --> M[Trust public key for the right identity]
```

The diagram only illustrates roles. A certificate does not contain a private key; a token is not necessarily encrypted; and a key does not by itself decide whether a user is allowed to perform an operation.

## 2. A Secret Is a Data Classification, Not an Algorithm

A secret is any value that must be restricted in terms of which users or workloads can read, copy, or use it. Secrets can be passwords, API keys, OAuth client secrets, bearer tokens, private keys, HMAC keys, database credentials, or webhook signing secrets.

A value is considered a secret because of the consequences if it is exposed, not because the variable name contains the word `secret`. For example, `PAYMENT_API_KEY` and `JWT_SIGNING_PRIVATE_KEY` are both secrets; a configuration variable `PAYMENT_TIMEOUT_SECONDS=5` is usually not a secret. Conversely, a URL containing a signed query token can be a secret even if the variable is simply named `callbackUrl`.

### 2.1. Secrets Differ from Regular Configuration

Configuration describes how the application behaves: endpoints, timeouts, feature flags, batch limits, or queue names. A secret grants permissions or enables performing a sensitive operation: connecting to a database, calling a provider, signing tokens, or decrypting data.

Some configuration can be sensitive depending on the environment. For example, internal hostnames, topology, or tenant mappings may require access restrictions, but they do not necessarily require the same protection level as passwords or private keys. Classify them based on the impact of exposure and apply appropriate access controls and retention.

### 2.2. Things That Are Typically Secrets

- Passwords, passphrases, and recovery codes.
- API keys, OAuth client secrets, and service account credentials.
- Access tokens, refresh tokens, session cookies, and webhook bearer tokens.
- Symmetric encryption keys, HMAC keys, and private keys of asymmetric key pairs.
- Database passwords, cloud credentials, signing secrets, and certificate private keys.
- URLs with signed query parameters, reset tokens, or one-time capabilities.

Not all tokens carry the same permissions. An access token with a narrow scope and short lifetime differs from a refresh token capable of issuing new access tokens. Nevertheless, both must be protected according to the actions a holder can perform.

### 2.3. Principles for Handling Secrets

1. Only create a secret when a trust relationship or cryptographic operation requires it.
2. Use an appropriate secret manager or KMS/HSM instead of committing to source code.
3. Grant read/use permissions to the exact workload and environment.
4. Avoid putting secrets into logs, traces, URLs, exceptions, or error responses.
5. Use short-lived secrets or dynamic credentials when the system supports them.
6. Maintain an owner, expiry/rotation policy, revocation mechanism, and exposure response procedure.
7. Delete or disable old secrets after migration is complete.

A secret manager protects storage and distribution; it does not automatically ensure the application uses secrets properly. If an application logs a secret after reading it from a vault, the leakage risk remains.

## 3. Token: A Value Representing Permissions or Authentication Information

A token is a string or data structure issued by one party for another party to use under a contract. Depending on its type, a token can represent access rights, a login session, an authenticated identity, permission to refresh a session, or a single transaction confirmation.

Do not call every token a "JWT". JWT is a common token format; many access tokens are opaque strings, while some JWTs are not access tokens.

### 3.1. Access Token

An OAuth 2.0 access token is sent by a client to a resource server to access resources within the granted scope. The token can be opaque or a JWT. The resource server must verify the token in a manner appropriate to its format and authorization server.

For a JWT access token, checks typically include:

- Signature against the issuer/key and allowed algorithms.
- `iss` (issuer) matching the trusted authorization server.
- `aud` (audience) including the resource server receiving the token.
- `exp`, `nbf`, and validity times per clock-skew policy.
- `scope`, `roles`, or claims mapped to permissions per contract.
- Token type and token profile appropriate for the API; do not confuse an ID token with an access token.

A valid signature only proves the token was signed by the corresponding key and its contents have not been modified. It does not by itself prove the token is intended for the current API, has not expired, or that the principal is allowed to access a specific object.

### 3.2. Refresh Token

A refresh token is used with an authorization server to request a new access token. It usually lives longer than an access token and can maintain access across multiple token issuances. Therefore, refresh tokens generally require stricter protection than regular access tokens.

Common safeguards include:

- Storing in a location appropriate for the client type; browsers must consider XSS, cookies, and CSRF.
- Rotation: issuing a new refresh token on each use and invalidating the old token per policy.
- Reuse detection: detecting reuse of an old refresh token and revoking the related token family/session.
- Binding the token to client/session/device context according to the authorization server's capabilities.
- Providing a revocation mechanism upon user logout, credential change, or detected compromise.

Do not put refresh tokens into JavaScript logs, analytics, URLs, or local diagnostic reports. Do not use a refresh token to call resource APIs if the contract does not permit it.

### 3.3. ID Token

An OIDC ID token provides authentication information about the user to the relying party client. It typically contains the subject and claims about authentication/session. An ID token is not by default an access token for an API.

An API should not accept an ID token merely because it is a JWT with a valid signature. Check the token type, audience, and semantics. If a resource server needs an access token, require the proper access token issued for that API.

### 3.4. Opaque Token and JWT

| Characteristic | Opaque Token | JWT |
|---|---|---|
| Content | A string with no public structure for the client | Claims encoded within the parts of the token |
| Verification | Usually requires introspection or server-side lookup | Signature can be verified locally if the profile allows |
| Revocation | Can be invalidated centrally based on server state | Difficult to revoke immediately if verifiers only check signature and expiry |
| Data exposure | The token value is still a credential | Payload is usually only Base64URL-encoded, not encrypted by default |
| Best suited for | When centralized state/revocation control is needed | When distributed verification and time-bounded claims are needed |

A JWT signed with JWS does not mean the JWT is encrypted. The payload can usually be read by anyone holding the token. Do not place passwords, private data, or secrets into claims assuming the signature hides the contents.

### 3.5. Bearer Token and Sender-Constrained Token

A bearer token grants authority to any party holding the token and sending it properly. If the token is exposed via logs, browser storage, proxies, or malware, an attacker can replay the token until it expires or is revoked.

A sender-constrained token binds token usage to proof of possession of a specific key or channel, such as mTLS-bound access tokens or DPoP in supporting ecosystems. This reduces the value of a token stolen in isolation, though it does not eliminate the requirement to protect the token, private key, and authorization.

### 3.6. A Token Is Not Complete Authorization

A token may contain the scope `orders:read`, yet the API must still verify whether the user is allowed to read the specific order, whether the order belongs to an authorized tenant, and which response fields may be returned. Do not infer object-level permissions from a valid token or a broad scope.

## 4. API Key: Credential for an Integration or Client

An API key is typically a value issued by a system to identify an application, integration, or consumer when calling an API. In many products, an API key is also a bearer credential: anyone who obtains the key can use the permissions attached to that key.

An API key is not necessarily a cryptographic key in the AES/RSA/EC sense. It is usually a random string that the system looks up or checks to identify the client and apply quotas/scopes.

### 4.1. An API Key Identifies the Client, Not Automatically the End User

A key may represent a partner integration or an internal service. It does not prove which end user is making the request. If an API needs to know both the application and the user, use client authentication combined with user delegation/tokens or an equivalent mechanism.

Do not grant admin privileges just because a request carries a valid API key. A key must be bound to a specific scope, resource, environment, quota, and owner; the API still needs object-level authorization when operating on user/tenant data.

### 4.2. Characteristics of a Secure API Key

- Randomly generated with sufficient entropy.
- Has a non-sensitive prefix to identify key type or environment, if needed.
- The secret portion is unpredictable and shown in full only at creation time if the design supports it.
- Has an owner, purpose, created-at, last-used-at, expiry, and status.
- Has narrow scope/permissions, quotas, and network/client restrictions where appropriate.
- Can be revoked independently without affecting other credentials.
- Stored securely and never appears in logs or URLs.

### 4.3. Storing API Keys Server-Side

If the server only needs to compare a key sent by the client, it can store a hash of the key instead of plaintext, depending on the design and verification capabilities. Because API keys are typically randomly generated with high entropy, hashing with an appropriate algorithm can support verification without keeping the original value. Use an appropriate timing-leak-resistant comparison and manage a pepper/key if the architecture requires it.

If a key is needed to sign requests or derive material, do not use the same string ambiguously. Separate identification credentials from cryptographic keys and manage keys according to a cryptographic lifecycle.

### 4.4. Limitations of Long-Lived API Keys

Static API keys are often hard to revoke per user session and can end up embedded in mobile apps, JavaScript bundles, or repositories. Any key distributed to a client cannot be kept strictly secret from whoever controls that client.

For browser/mobile public clients, prefer the authorization code flow with PKCE or an appropriate token mechanism rather than embedding a broadly privileged API key. For server-to-server, use workload identity, OAuth client credentials, mTLS, or short-lived keys when feasible.

### 4.5. Rotating and Revoking API Keys

Allow a short overlap between the old key and the new key so integrations can transition. Record the key ID/prefix, never log the secret. After verifying traffic has shifted, revoke the old key. Set up alerts if the old key continues to be used near or past the sunset deadline.

Do not just change the key in the secret manager and forget to revoke the old version at the API gateway/provider. Rotation is only complete when every place accepting the old key stops authenticating it.

## 5. Cryptographic Key: Material for Cryptographic Algorithms

A cryptographic key is a value used by an algorithm to encrypt, decrypt, create signatures, verify MACs, or derive other keys. A key has a type, length, algorithm, purpose, owner, and lifecycle. A random string does not automatically become a secure key if generated, stored, or used improperly.

### 5.1. Symmetric Key

Symmetric cryptography uses the same secret key for encryption and decryption, or MAC creation/verification depending on the algorithm. For example, AES-GCM uses a symmetric key to encrypt and authenticate data; HMAC uses a shared secret to generate and verify a message authentication code.

Because all parties must hold the same secret key, distribution and rotation must be managed carefully. Do not reuse a single key across multiple unrelated purposes without explicit key derivation and domain separation design.

### 5.2. Asymmetric Key Pair

Asymmetric cryptography uses a mathematically related pair of a public key and a private key:

- **Private key** is held by the subject; used to sign or decrypt depending on the algorithm.
- **Public key** can be distributed to other parties; used to verify signatures or encrypt for the subject.

Examples include RSA or elliptic-curve algorithms. The public key does not need to be kept secret, but it must be verified as genuinely belonging to the expected identity. A certificate is a common way to bind a public key to an identity.

### 5.3. Signing Keys and Encryption Keys Serve Different Purposes

Keys used to sign tokens or webhooks confirm origin/integrity; keys used for encryption protect confidentiality. Do not by default use the same key for both purposes.

| Purpose | Example | Property to Protect |
|---|---|---|
| Data encryption | AES-GCM | Confidentiality and integrity/authenticity of ciphertext |
| Message authentication | HMAC-SHA-256 | Integrity and origin within the group sharing the key |
| Digital signature | EdDSA, ECDSA, RSA-PSS | Private key signs; public key verifies |
| Key wrapping | KEK in KMS | Protecting DEKs or other key material |
| TLS handshake | Certificate's private key | Proving possession of the key corresponding to the certificate |

Do not use encryption as a substitute for authorization. A decryptable ciphertext does not mean the caller has permission to view that data; key access must be controlled separately and the API still requires authorization by user/resource.

### 5.4. Key Encryption Key and Data Encryption Key

In envelope encryption, data is encrypted with a Data Encryption Key (DEK); the DEK is then protected (wrapped) with a Key Encryption Key (KEK) or a KMS-managed key. Applications can store ciphertext and the wrapped DEK without storing plaintext DEKs long-term.

KEKs are typically managed in a KMS/HSM with very narrow permissions; DEKs can be generated per object, record, or dataset depending on the threat model. Define how to rotate KEKs, rewrap DEKs, back up, and recover. Rotating a KEK does not necessarily require decrypting and re-encrypting all data if the system supports safe rewrapping.

### 5.5. Do Not Roll Your Own Algorithms or Key Formats

Use maintained, modern libraries and algorithms. Do not invent encryption schemes, truncate keys into strings, or reuse nonces/IVs in ways that violate algorithm requirements. Key length, nonce generation, algorithm parameters, and serialization must follow standard library documentation.

## 6. Certificate: Binding a Public Key to an Identity

A digital certificate, usually following the X.509 standard, is a structure signed by a CA (Certificate Authority) or a trust anchor to bind a public key to a subject/identity and attributes. A certificate can generally be public; the secret part that must be protected is the corresponding private key.

### 6.1. What Does a Certificate Typically Contain?

An X.509 certificate can include:

- Subject and Subject Alternative Name (SAN) identifying hostname, URI, or identity per profile.
- Issuer, which is the issuing CA.
- Public key and associated algorithm.
- Serial number.
- Not Before/Not After (validity period).
- Key Usage and Extended Key Usage (EKU).
- Basic Constraints, policy extensions, and other extensions.
- Digital signature of the issuer over the certificate.

A certificate does not contain a private key. Possessing a certificate does not prove the caller holds the private key; a TLS handshake or proof-of-possession mechanism must prove that.

### 6.2. Trust Chain

When verifying a certificate, the client builds a chain from the leaf certificate through intermediate CAs to a configured trust anchor. A valid signature and chain are only part of verification. The client also needs to check:

- The certificate is within its validity period.
- Hostname/URI/SAN matches the expected server or identity.
- Key Usage/EKU matches the intended purpose (serverAuth, clientAuth, or another profile).
- The trust anchor is correct and has not been replaced with an untrusted CA.
- Revocation status per system policy and capability (OCSP/CRL or equivalent mechanism).
- Algorithms, key sizes, and signature algorithms meet current policy.

Do not disable hostname verification or trust validation merely to work around certificate errors in production. Do not accept arbitrary self-signed certificates without pinning/trusting a specific identity.

### 6.3. TLS Server Certificate

In HTTPS, the server sends its certificate so the client can verify the server's public key and identity. The client verifies the chain and hostname/SAN, then performs the TLS handshake to establish an encrypted channel. The server's private key is kept on the server, in a KMS/HSM, or on an appropriate protective device.

A certificate does not by itself encrypt request bodies or grant permission to call endpoints. TLS provides a secure channel and verifies server identity under the trust model; the API still needs authentication and authorization.

### 6.4. Client Certificate and Mutual TLS

In mTLS, both client and server verify each other's certificates. A client certificate can represent a workload/service identity. The server verifies the chain, EKU, SAN, or identity mapping and determines which workload is connecting.

mTLS authenticates at the connection layer, but it does not automatically decide which operations that service may invoke or which tenants/resources it may access. Map the certificate identity to a principal and permissions; do not grant admin permissions simply because a certificate was signed by an internal CA.

### 6.5. Certificates and Private Keys Have Different Lifecycles

A certificate has an expiration and can be renewed/reissued; the private key may be retained or replaced depending on policy. For sensitive systems, key rotation along with certificate renewal is usually performed on a schedule. When a private key is compromised, simply renewing the certificate with the same key is insufficient; you must generate a new key pair, issue a new certificate, revoke the old certificate, and check where the old key was used.

## 7. Distinguishing Easily Confused Pairs

### 7.1. API Key and Cryptographic Key

An API key is usually a credential to identify a client or project in an API platform. A cryptographic key is material for encryption/signing/MAC algorithms. An API key can be stored hashed or looked up as a credential; having the word "key" in its name does not mean it can be passed into AES or used as a signing key.

If an integration needs to sign requests, issue a separate signing key with a clear format, algorithm, key ID, rotation, and verification policy. Do not reuse an API key as an HMAC key unless the contract explicitly designs for that purpose with proper entropy/derivation.

### 7.2. Certificate and Public Key

A public key is a cryptographic component. A certificate is a signed document binding a public key to an identity and attributes. A public key can be distributed directly, but doing so requires another trust mechanism to verify key origin. A certificate provides a CA-based trust chain.

### 7.3. Certificate and Private Key

Certificates are typically shared; the corresponding private key must be protected. Placing `.pem` or `.p12` files in the same directory does not mean both share the same sensitivity level. A PKCS#12 file can contain a password-protected private key; both the file and the password require control. Do not commit keystores containing private keys into repositories.

### 7.4. JWT and Encryption

A JWT can be signed using JWS or encrypted using JWE. A standard signed JWT has a Base64URL-encoded payload, not ciphertext. Do not treat claims as secret. If using JWE, still verify issuer, audience, expiry, and authorization; encryption only protects token contents according to the key/trust model.

### 7.5. Secret Manager and KMS/HSM

A secret manager centralizes storing, distributing, access-controlling, and rotating secrets/credentials. A KMS manages cryptographic keys and performs or orchestrates cryptographic operations; an HSM is hardware that protects key material and can execute crypto operations inside a protected boundary. Products may combine these roles, but do not assume every secret manager is an HSM or that every KMS stores every kind of application credential.

## 8. Which One to Use in Each API Scenario?

| Scenario | Appropriate Mechanism | Additional Checks Needed |
|---|---|---|
| User logs in and calls API | Appropriate OAuth/OIDC access token or session | Issuer, audience, expiry, scope, object/tenant authorization |
| Client requests an access token | Appropriate OAuth client authentication, possibly `private_key_jwt` or mTLS | Client identity, audience, scope, credential lifecycle |
| Server-to-server API call | Workload identity, OAuth client credentials, mTLS, or short-lived token | Service principal and per-operation permissions |
| Public browser/mobile app | Authorization Code + PKCE or appropriate flow | Never embed long-lived secrets in bundle/app |
| Simple provider integration | Scoped/quotaed API key with rotation | Owner, storage, restrictions, revocation, no key logging |
| Webhook signing | HMAC secret or asymmetric signing key per contract | Timestamp, replay protection, signature verification, rotation |
| Data-at-rest encryption | Symmetric key via KMS/envelope encryption | Nonce, integrity, key access, rotation, and backup |
| HTTPS for server | X.509 server certificate + private key | Chain, SAN, expiry, EKU, private-key protection |
| Service mesh mTLS | Workload/client certificate and private key | Identity mapping, trust domain, authorization policy |
| Signing access tokens/JWTs | Signing private key or HMAC key per issuer design | Algorithm allowlist, key ID, rotation, verifier trust |

No single credential fits every scenario. Choose based on the problem being solved: identifying a client, representing user permissions, proving workload identity, signing data, or encrypting data.

## 9. Lifecycle of Secrets, Tokens, Keys, and Certificates

Credential management does not end upon creation. Each type needs an owner, purpose, expiration, distribution method, rotation, revocation, and destruction.

### 9.1. Inventory and Ownership

Maintain an inventory for each credential/key/certificate:

| Attribute | Question |
|---|---|
| Identifier | What is the secret/key/certificate ID? Never record the secret value |
| Type | API key, OAuth secret, signing key, TLS certificate...? |
| Purpose | Used to call a provider, sign tokens, or encrypt data? |
| Owner | Which team/service is responsible? |
| Consumer | Which workloads are allowed to use it? |
| Environment | Dev, staging, production, or tenant-specific? |
| Scope | Which operations, audiences, tenants, or resources? |
| Created/expiry | When was it created, and when does it expire? |
| Rotation | Cadence and replacement procedure? |
| Revocation | In which systems is it revoked and how is validity checked? |
| Dependency | Which services, jobs, certificate chains, or data depend on it? |

Do not write plaintext secrets into inventories or tickets. Use secret IDs, key versions, certificate serial numbers, or appropriate fingerprints.

### 9.2. Generation

Generate credentials using random generators/crypto libraries or dedicated services. Do not use human passwords directly as encryption keys; if deriving a key from a password is required, use a password-based KDF with properly designed salt and parameters. Do not use UUIDs or timestamps as cryptographic keys.

For key pairs, use algorithms and key sizes permitted by current policy. For certificates, generate a CSR and have a trusted CA issue them; do not self-sign production certificates and ask every client to disable verification.

### 9.3. Storage and Distribution

- Use a secret manager/KMS/HSM or platform mechanism with access control, auditing, and rotation.
- Grant permissions by workload identity; do not use a single master credential for every service.
- Separate environments and tenants; do not share production keys with dev/test.
- Restrict exporting private keys if crypto operations can run inside a KMS/HSM.
- Never store secrets in source, Docker images, artifacts, logs, issues, or chat.
- If using environment variables, understand that values may appear in process inspection, crash dumps, or diagnostics; prefer platform secret injection/volumes/APIs when appropriate.

### 9.4. Use and Least Privilege

Applications should only read secrets needed for their operations. Do not grant list/read access to the entire secret store to a service that only needs one API key. Use separate permissions for `read secret`, `use key`, `rotate key`, `issue certificate`, and `revoke credential` when supported by the platform.

Do not put secrets into exceptions, metrics, trace baggage, or debug endpoints. Do not let admin endpoints return all environment variables or secret configuration.

### 9.5. Rotation

Rotation replaces a credential/key with a new version and transitions consumers to that version. The procedure should include:

1. Creating a new version and storing it in the secret manager/KMS.
2. Configuring verifiers/consumers to accept the new version; for signing keys, publishing the public key/JWKS or certificate chain before the signer switches.
3. Switching producers/clients/workloads to the new key.
4. Monitoring usage and authentication/decryption errors.
5. Stopping acceptance of the old key after a defined overlap period.
6. Revoking/destroying the old key per policy and checking backups/dependencies.

Do not rotate unilaterally without verifying consumers have received the new key. For encryption keys, retain the ability to decrypt older data during the migration window; for signing keys, verifiers may need to keep the old public key to verify previously issued tokens until they expire.

### 9.6. Revocation and Compromise

When a credential is exposed, prioritize disabling its usage and investigating scope. Revoke tokens/sessions/API keys at the issuer/gateway/provider; rotate private/symmetric keys; revoke certificates via CA/OCSP/CRL or trust policy; check which services still use the old version.

Changing a file in one place does not mean the old credential is invalidated everywhere. Check caches, replicas, backups, deployment secrets, CI/CD variables, mobile apps, and third-party providers.

### 9.7. Destruction and Retention

When a key reaches end-of-life, delete or disable it per policy, including copies and backups where feasible. For data-encryption keys, destruction can render data unrecoverable; establish clear retention, legal hold, backup, and recovery plans before deletion. For certificates, retain necessary metadata/fingerprints and audit records even after the private key is destroyed.

## 10. Storing Secrets Safely in Java/Spring Applications

Do not hardcode secrets in source or committed configuration. Applications should receive secrets from a runtime secret provider and use them only in the required components.

### 10.1. Placeholder Configuration Example

Example `application.yml`:

```yaml
payments:
  provider:
    base-url: https://payments.example.test
    api-key: ${PAYMENTS_API_KEY}
```

`PAYMENTS_API_KEY` must be injected from a secret manager or protected runtime environment. The configuration file only contains placeholder names; never commit real values. For larger systems, you can use Spring Cloud Vault, encrypted Kubernetes Secrets/CSI drivers, or platform-specific KMS/secret manager integrations.

Do not assume environment variables are automatically safe. Control process/container read permissions, avoid printing the environment on startup, keep secrets out of crash reports, and protect deployment manifests/CI variables.

### 10.2. Do Not Log Credential Headers

Example client sending an API key:

```java
HttpRequest request = HttpRequest.newBuilder(providerUri)
    .header("X-API-Key", paymentApiKey)
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString(payload))
    .build();
```

HTTP client instrumentation, wire logging, and exception handlers must be configured not to log `X-API-Key`. Do not enable debug logging of all request headers in production. If downstream tracing is needed, log only provider name, operation, status category, duration, and an opaque request ID.

### 10.3. Separate Config Binding from Object Printing

`@ConfigurationProperties` helps bind structured configuration, but you should not let the properties object's `toString()` print secrets. Use a class that does not auto-generate `toString()` containing sensitive fields, or override `toString` to exclude credentials. Avoid putting properties objects into exceptions or actuator diagnostic responses.

### 10.4. Do Not Manage Private Keys as Strings When KMS Can Be Used

For signing/encryption keys, prefer KMS/HSM APIs to perform operations without the application exporting the private key. If a key must be loaded into the process, protect memory, file permissions, backups, dumps, and runtime access; minimize how long the key remains in memory and do not serialize objects containing the key.

## 11. Example: A Single API Request Can Use Multiple Mechanisms

Suppose a service receives an order update request:

1. The user logs in via OIDC and the client receives an access token.
2. The API gateway/resource server verifies the access token: issuer, audience, expiry, and scope.
3. The API checks whether the user is authorized to update the specific order and whether the order belongs to an allowed tenant.
4. Order Service calls Payment Service using workload identity or mTLS.
5. Payment Service verifies service identity and permission for the `payment:authorize` operation.
6. Payment Service uses a provider API key stored in a secret manager to call the payment gateway.
7. Returned provider webhooks are verified using an HMAC secret or asymmetric public key per contract.
8. TLS certificates/private keys protect identity and the HTTPS channel between parties.
9. The authorization server's signing key signs the access token; the resource server verifies it using the public key/JWKS.

Each credential addresses a different boundary. Do not use a provider API key to represent an end user, do not use a TLS certificate to grant order-read permissions, and do not use a correlation ID as a token.

## 12. Testing and Operations

Credentials must be tested for lifecycle and failure modes, not just verifying that the application starts successfully.

### 12.1. Testing Storage and Access Control

- Source repositories and build artifacts contain no real secrets.
- Workload A cannot read secrets meant only for workload B.
- Developer/test environments cannot read production secrets without an explicit grant.
- Secret manager audit logs record access, rotation, and revocation.
- No secrets appear in application logs, gateway logs, traces, exceptions, or actuator output.
- Private keys cannot be exported if policy requires non-exportable keys.

### 12.2. Testing Tokens

- Expired, wrong-issuer, or wrong-audience tokens are rejected.
- ID tokens are not accepted in place of access tokens unless permitted by contract.
- Missing scope or wrong resource is rejected.
- Refresh token rotation/reuse detection operates according to policy.
- Revoked tokens are no longer accepted beyond the defined window.
- JWT payloads do not contain secrets or confidential data when using JWS.

### 12.3. Testing API Keys

- Invalid, revoked, or expired keys are rejected.
- Keys can only call granted scopes/operations.
- Per-key/client quotas and restrictions function properly.
- New and old keys overlap for the exact rotation window.
- Old keys are rejected after revocation.
- Headers/query/body containing keys are not logged.

### 12.4. Testing Cryptographic Keys

- Key purpose and algorithm are checked; algorithm downgrades are rejected.
- Key rotation does not lose the ability to decrypt older data during the migration window.
- New signing keys are recognized by verifiers before the signer starts using them.
- Old keys stop signing after cutover and are retained only for verify/decrypt when needed.
- Nonces/IVs and authentication tags are handled according to algorithm requirements.
- Backup/recovery and destruction are tested.

### 12.5. Testing Certificates and mTLS

- Untrusted certificate chains are rejected.
- Hostname/SAN mismatches are rejected.
- Expired or not-yet-valid certificates are rejected.
- Wrong-purpose EKU/Key Usage is rejected.
- Client certificates not mapped to an authorized workload identity are rejected.
- Certificate renewal/rotation causes no unexpected downtime.
- Private keys are not stored in repositories, images, or logs.

### 12.6. Testing Comparison Matrix

| Artifact | Failure Case | Expected Outcome |
|---|---|---|
| Secret | Workload lacks read permission | Secret manager denies and writes audit |
| Access token | Wrong audience or expired | Resource server rejects |
| Refresh token | Reusing an already-rotated token | Reuse detected and revocation policy applied |
| API key | Revoked key | API gateway/service rejects |
| Symmetric key | Key version no longer allowed for encryption | No new ciphertext created using old key |
| Signing key | Invalid signature | Token/webhook rejected |
| Certificate | Invalid SAN/chain/expiry | TLS/mTLS handshake rejected |
| Private key | Incorrect file permission/identity | Workload cannot access or use key |

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling every credential an API key | Unclear semantics and verification method | Classify by purpose and protocol |
| Using an API key as an encryption/signing key | Wrong purpose, lacks key lifecycle | Provision a separate cryptographic key |
| Using an ID token to call resource APIs | Confuses token profile and audience | Use an access token for the specific resource server |
| Assuming JWTs are encrypted | Claims can be read | Never put secrets in JWS payloads; use JWE when truly needed |
| Trusting a token solely because the signature is valid | Wrong issuer/audience/expiry/scope can slip through | Validate full profile and authorization |
| Logging bearer tokens | Tokens can be replayed | Redaction, revocation, and rotation upon exposure |
| Embedding API keys in frontend/mobile | Keys can be extracted | Public-client flows and short-lived tokens |
| Treating certificates as private keys | Misunderstands trust model | Protect private keys; verify certificate chain/identity |
| Accepting all internal certificates | Spoofed workloads may be trusted | Trust domain, SAN mapping, and authorization |
| Using one key for multiple purposes | Increases blast radius on compromise | Key separation and domain separation |
| Rotating without revoking the old version | Old credentials keep working | Verify usage and revoke at every verifier/provider |
| Committing secrets to repositories | Secrets persist in history/artifacts | Secret manager, scanning, and rotating exposed credentials |
| Thinking KMS replaces API authorization | Key operations can be abused | Separate IAM for key usage and API authorization |

## 14. Pre-Release Review Checklist

- [ ] Every credential is clearly classified: secret, token, API key, cryptographic key, or certificate.
- [ ] Purpose, owner, consumer, environment, scope, and expiry are documented.
- [ ] Secrets are absent from source code, images, artifacts, logs, URLs, and tickets.
- [ ] Secret manager/KMS/HSM has access control, auditing, and rotation policies.
- [ ] Workloads only read/use needed credentials under least privilege.
- [ ] Access tokens are verified for issuer, audience, expiry, token type, and scope.
- [ ] Refresh tokens have appropriate rotation/reuse detection/revocation.
- [ ] ID tokens are not confused with access tokens.
- [ ] API keys represent the right client/integration, have scope/quota/owner, and revoke independently.
- [ ] API keys are not confused with cryptographic keys.
- [ ] Signing, encryption, and MAC keys have dedicated purposes and allowed algorithms.
- [ ] Private/symmetric keys are protected; public keys/certificates have verified origin.
- [ ] Signed JWTs are not treated as encrypted JWTs; claims contain no secrets.
- [ ] Certificate chain, SAN, expiry, EKU, revocation, and trust anchors are verified.
- [ ] mTLS identities are mapped to principals and authorization policies.
- [ ] Rotation includes overlap, cutover, consumer checks, and revocation of old keys.
- [ ] Incident runbooks include revocation/rotation and review of all credential copies.
- [ ] Tests cover wrong audience, token reuse, API key revocation, key rotation, and certificate failures.

## Conclusion

A secret is a classification of data requiring protection; a token is a value representing permissions or a session; an API key typically identifies an integration; a cryptographic key is material for encrypting, signing, or authenticating messages; a certificate binds a public key to an identity via a CA signature. Choose the right mechanism for each trust boundary, validate tokens/certificates with full semantics, separate keys by purpose, and manage the lifecycle from creation to revocation. For APIs, a valid credential is only the beginning of a security decision: authentication verifies the principal, while authorization must still enforce action, object, tenant, and field checks on every request.
