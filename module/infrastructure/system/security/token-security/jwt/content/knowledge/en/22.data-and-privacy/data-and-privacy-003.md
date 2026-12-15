# Do Not Store Passwords, Application Secrets, or Private Keys in Tokens

## 1. Principle: Tokens Carry Claims, Not Credential Vaults

JSON Web Tokens (JWTs) are commonly used to carry claims about a subject, issuer, audience, expiration, scope, or authorization context. In many systems, a JWT is also a credential in its own right: anyone possessing a bearer access token can use it within its granted scope and lifetime.

Therefore, placing additional passwords, application secrets, or private keys into a JWT payload or header dramatically increases the impact of token exposure. Any recipient of the token can extract the embedded credentials, and tokens may be copied across many places such as browsers, mobile apps, proxies, gateways, queues, caches, logs, tracing, backups, and support systems.

Data that must never be embedded in tokens includes:

- User passwords, hashed passwords, or password verification data.
- Client secrets, API keys, database passwords, and service credentials.
- Private keys used for signing or decryption.
- HMAC shared secrets and symmetric keys used to protect systems.
- OTP codes, MFA seeds, recovery codes, and one-time credentials.
- Refresh tokens or other long-lived credentials embedded inside another token.

**A JWT should carry only the information recipients need to make decisions; secret credentials must be managed in dedicated credential storage and issuance mechanisms.**

## 2. Understanding What JWT Actually Protects

### 2.1. JWS Signs Data Without Encrypting the Payload

JWTs are typically serialized using JWS Compact Serialization with three parts:

~~~text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

The header and payload are Base64URL-encoded for data representation. Base64URL is not cryptographic encryption. Anyone holding the token can decode these two parts and read the content without the signing key.

JWS provides integrity and signing-origin authentication relative to a verification key. The signature detects tampered data, but does not hide claims. Consequently, a password or secret in the payload can still be read by any party obtaining the token.

### 2.2. JWE Encrypts Content, but Does Not Turn a Token into a Safe Secret Vault

JSON Web Encryption (JWE) protects content confidentiality via encryption. Only parties with the appropriate decryption capability can read the plaintext.

However, JWE is not a justification for putting passwords, API keys, or private keys into tokens:

- Authorized decrypting recipients will see the credentials.
- Tokens can still be stored in queues, caches, logs, or backups.
- Embedded credentials can be exposed if the decrypting endpoint, server, or decryption key is compromised.
- Tokens may be forwarded to more components than anticipated.
- Rotating/revoking embedded credentials is harder than managing references to credentials in a vault.

Encryption reduces content readability if a token is intercepted in transit or certain locations; it does not replace credential management, access restrictions, or secret lifecycles.

### 2.3. Nested JWTs Do Not Change the Principle

A nested JWT can combine JWS and JWE, such as signing first and then encrypting. This provides layered protection matching a profile, but does not make embedded credentials appropriate to issue.

If the plaintext contains a private key or password, any party authorized to decrypt can still retrieve it. Never place credentials in tokens simply because the token is encrypted or multi-layered.

## 3. Distinguishing Claims from Secret Credentials

Claims describe the subject, context, or permissions an issuer wants the recipient to use. Secret credentials are data that can be used directly to authenticate, sign, decrypt, or obtain privileges.

| Data | Role | Should It Be Included in a JWT? |
| --- | --- | --- |
| Subject ID | Identifies the subject within the issuer | Possibly, if needed by the consumer |
| Issuer and audience | Identifies the issuing source and intended recipient | Yes, per profile |
| Expiration | Limits token lifetime | Yes, per profile |
| Scope/permission | Describes granted permission boundaries | Possibly, if properly scoped to audience and minimal |
| Tenant/resource ID | Resource context | Possibly, if needed and not over-exposing data |
| Password | User authentication secret | No |
| Password hash | High-value password verification data | No |
| Client secret/API key | Application/service authentication credential | No |
| Private signing key | Capability to create signatures | No |
| HMAC secret | Shared secret to create/verify MACs | No |
| Private decryption key | Capability to decrypt data | No |
| OTP seed/recovery code | Multi-factor authentication or recovery secret | No |
| Refresh token | Long-lived credential to obtain new access tokens | Never embed inside an access token or other JWT |

Claims like scope or role remain contextually sensitive data. Although not secrets usable directly to log in, they can disclose permissions, internal structure, or private details. Include only claims the consumer genuinely needs.

## 4. Do Not Put Passwords or Password Hashes in Tokens

### 4.1. Passwords Are Authentication Credentials

A password proves that the user knows a secret. If a JWT contains a password, any party able to read the token can extract that password and attempt direct authentication against other systems.

Common mistakes:

- Putting a password in a claim so a worker can log in on the user's behalf.
- Putting a password in an encrypted JWT sent across multiple services.
- Putting a temporary or default password into a bootstrap token.
- Putting a password in a custom header or token metadata field.

There is no normal scenario in which a resource server needs to obtain a user's password from an access token. After authentication, the issuer should issue a token with the subject and necessary claims; consumers do not need the original password.

### 4.2. Password Hashes Are Equally Inappropriate

Password hashes are stored in authentication systems to verify passwords. Even salted hashes using proper algorithms remain high-value data: attackers can perform offline password cracking without sending requests to the system.

Putting a password hash in a JWT exposes password verification material everywhere the token travels. Never embed hashes, salts, password verifiers, or internal authentication workflow details in claims.

### 4.3. Proper Design

After successful authentication, the token only needs the subject identifier and profile claims:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://api.orders.example.org",
  "exp": 1893456900,
  "scope": "orders:read"
}
~~~

The API uses the subject to identify the principal and uses scope/policy to check permissions. When re-authentication is required, the client executes the appropriate login flow with the authorization server; the API does not extract passwords from JWTs.

## 5. Do Not Embed Client Secrets, API Keys, or Service Credentials

### 5.1. Client Secrets and API Keys

Client secrets and API keys typically allow an application or service to authenticate directly to a system. Embedding them in a JWT turns the token into a credential distribution vehicle to every consumer able to read it.

Insecure example:

~~~json
{
  "sub": "report-worker",
  "aud": "https://api.reports.example.org",
  "client_secret": "app-secret-value",
  "analytics_api_key": "key-value"
}
~~~

Consumers should not receive these credentials. If the worker needs to call an analytics service, it should obtain its own workload credentials from a secret manager or use workload identity / a dedicated token with the proper audience.

### 5.2. Do Not Use Tokens as Secret Relays

Some designs put credentials into JWTs to avoid configuring a secret store for each service. This shifts the secret management problem to every place receiving the token and widens the leak surface:

- Tokens can be stored in caches or queues.
- Tokens can be written to logs or traces during debugging.
- Consumers that do not need the credentials can still read the token.
- Credentials can be copied across environments.
- When a secret is rotated, old tokens still carry the old secret until purged/revoked everywhere.

Tokens are not secret managers, vaults, key stores, or credential bootstrap channels.

### 5.3. How to Provision Credentials for Workloads

Depending on the platform and trust boundaries, use:

- Workload identity to grant services an identity without distributing static secrets.
- Client credentials with secrets stored in a secret manager and short-lived tokens.
- Private-key JWT or mutual TLS to authenticate clients per trusted configuration.
- Secret manager/KMS/HSM to store, retrieve, and rotate credentials.
- Token exchange to issue narrowly scoped tokens for the target audience/resource when delegation is needed.

Whichever mechanism is chosen, tokens issued to a worker should carry only the necessary permissions and lifetime. Do not embed the root credential used to mint the token inside the token itself.

## 6. Never Put Private Keys or HMAC Secrets in Tokens

### 6.1. Private Signing Keys Can Forge Tokens

JWT signing private keys are extremely high-value credentials. If an attacker obtains a private key, they can forge new signatures trusted by verifiers, thereby spoofing claims across the issuer/key scope.

For example, an RSA JWK may contain public parameters such as:

~~~json
{
  "kty": "RSA",
  "kid": "signing-key-2026",
  "n": "public-modulus",
  "e": "AQAB"
}
~~~

Public parameters like modulus and exponent may be published to verify signatures. Private parameters such as d, p, q, dp, dq, and qi must never be placed in JWTs or public JWKS.

For EC keys, public coordinates x/y may be distributed; private parameter d must be protected. For symmetric JWKs, the value k is the secret itself and must never be published in tokens, headers, or public JWKS.

### 6.2. HMAC Secrets Must Never Be Embedded in JWTs

With HS256, HS384, or HS512, the issuer and verifier share a single secret. If that secret appears in a token, any party able to read the token can compute valid MACs and forge tokens.

This flaw is more severe than leaking a single sensitive claim: an attacker can mint arbitrary new tokens accepted by any verifier trusting that secret.

Never place an HMAC secret in the payload, JOSE header, JWK, or a Base64URL-encoded claim. No field renaming or representation encoding makes a secret safe if it is distributed inside the token.

### 6.3. Public Keys May Appear in Certain Profiles

Not all key material is secret. Some profiles may carry a public JWK in the JOSE header—for example, DPoP uses a public key so the verifier can check the proof and compute its thumbprint. Public certificate chains may also appear in headers per profile.

Conditions:

- Include only public parameters, never private parameters or symmetric secrets.
- The verifier must enforce the exact profile and validate algorithm/key type.
- A self-contained public key in a token does not by itself prove a trusted issuer; trust/binding must be established per protocol.
- Never let a token-embedded public key automatically replace a configured trust anchor.

Public keys may be published; private keys and shared secrets must not.

## 7. Do Not Embed OTP Seeds, Recovery Codes, or MFA Secrets

The following data can allow an attacker to bypass multi-factor authentication or recover accounts:

- TOTP/HOTP shared secrets or seeds.
- Recovery codes/backup codes.
- Active one-time verification codes.
- Secrets used for device enrollment or MFA recovery.
- Password reset credentials or link tokens capable of changing authentication factors.

Do not place them in access tokens, ID Tokens, message JWTs, or custom claims. If a client must complete a verification flow, use protocol endpoints and one-time credentials with clear audience, lifetime, consumption state, and revocation capability.

Claims such as mfa=true or amr may describe the authentication method or strength per profile. They are not MFA seeds and do not allow consumers to generate OTP codes.

## 8. Refresh Tokens and Access Tokens Must Not Nest Credentials in One Another

Refresh tokens typically have long lifetimes and authority to obtain new access tokens. They are high-value credentials, whether represented as opaque strings or JWTs.

Never embed a refresh token inside an access token or ID Token so a worker/client can retrieve it later. If the access token leaks, an attacker would also obtain the long-lived credential and prolong unauthorized access.

Instead:

- Clients store refresh tokens according to storage protection policies suitable for the client type.
- Authorization servers manage state, rotation/reuse detection, or sender constraints per threat model.
- Workers use workload identity or separately issued delegated authorization.
- When a new token is needed for another resource, use flows/token exchange supported by the authorization server.

Never place a refresh token in a JWT claim, custom header, or encrypted payload merely to reduce calls to the token endpoint.

## 9. Do Not Confuse Sensitive Data with the JWT's Own Signing Key

A JWT is signed using a private key or HMAC secret, yet the signing key itself never resides inside the token. The verifier receives the token and uses a key obtained from trust configuration or the appropriate JWKS.

Distinction:

| Component | Proper Location |
| --- | --- |
| JWT payload claims | Inside the token, containing only info the consumer needs |
| JWS signature | Inside the token, generated using the signing key |
| Public verification key | JWKS/metadata or appropriate trust store |
| Private signing key | KMS/HSM or protected key store at the issuer |
| HMAC shared secret | Secret manager/key store restricted to authorized issuer and verifiers |
| Private decryption key | KMS/HSM or recipient's key store |
| Client secret/API key | Secret manager or workload identity mechanism |
| User password/password hash | Dedicated authentication system |

Never add a private key to the payload so a verifier can verify it; that exposes the signing capability. Never add an HMAC secret so a verifier can check it itself; the verifier must obtain the secret from separate trusted configuration.

## 10. Payload Examples: From Dangerous Design to Minimal Design

### 10.1. Dangerous Payload

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://api.internal.example.org",
  "exp": 1893456900,
  "password": "user-password",
  "password_hash": "password-verifier",
  "client_secret": "application-secret",
  "database_password": "database-password",
  "hmac_secret": "shared-signing-secret",
  "private_key": "-----BEGIN PRIVATE KEY-----..."
}
~~~

This payload mixes identity claims with credentials capable of authenticating or granting privileges directly. If the token leaks, an attacker can harvest multiple high-value secrets. Even if the token is encrypted, every recipient able to decrypt still receives all those credentials.

### 10.2. More Minimal Payload

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://api.internal.example.org",
  "exp": 1893456900,
  "scope": "reports:read"
}
~~~

The consumer uses the subject to identify the principal, audience to confirm which service the token targets, expiration to bound lifetime, and scope to check operation permissions. Database, client, or issuer credentials are obtained through separate mechanisms.

This is an illustrative example only. Actual schemas must conform to the token profile, issuer, audience, and consumer needs; never add claims merely because data exists in the system.

## 11. JWT Headers Can Also Inadvertently Leak Secrets

The payload is not the only part to inspect. The JOSE header is also readable when the token is a JWS:

- Do not place secrets in custom header fields.
- Do not put private JWKs in the header.
- Do not embed private keys in x5c or certificate metadata.
- Do not put credentials in kid, typ, cty, or other header fields.
- Do not use arbitrary URLs in jku/x5u pointing to secret key stores.

kid should be solely a key identifier, containing no secrets or sensitive internal data. jwk, if allowed by the profile, must contain only public keys. All private key parameters must be stripped before public keys are published.

## 12. Claim Minimization and Protecting Personal Data

Not all non-secret data belongs in a JWT. Claims can contain personal data or internal details:

- Email, phone number, address, or birth date.
- User groups, roles, tenants, and organizational structure.
- Employee IDs, customer IDs, or internal identifiers.
- Account status, risk scores, or device details.
- Transaction details or business data.

This information can be read if the token is a JWS, or exposed via recipients/logs/caches if the token is a JWE. Large payloads also increase bandwidth, risk hitting header/cookie size limits, and heighten exposure in observability systems.

Apply the data minimization principle:

1. Identify which data the consumer genuinely needs.
2. Issue only required claims for the exact audience.
3. Use identifiers/references when the consumer can query data from an access-controlled source.
4. Avoid embedding rapidly changing data if consumers can retrieve current state.
5. Set token lifetimes matching data sensitivity and freshness.
6. Evaluate claim exposure even when tokens travel solely over TLS.

If a claim could expose sensitive data or create identity-linking risks, consider pseudonymous identifiers or references instead of direct data.

## 13. Managing Credentials in the Right Places

| Credential Type | Appropriate Management Mechanism |
| --- | --- |
| User password | Authentication system; store password hashes using dedicated algorithms, unique salts, and proper parameters |
| Client secret/API key | Secret manager with restricted read access, rotation, and auditing |
| Private signing key | KMS/HSM or signing service; restrict export and usage permissions |
| HMAC secret | Secret manager/key store; minimal distribution to required verifiers |
| Private decryption key | KMS/HSM or recipient's key store |
| OTP seed/recovery material | Separate MFA/credential store with access controls and lifecycle management |
| Refresh token | Appropriate client-side storage and server-side state/rotation at authorization server |
| Job delegation reference | Server-side state store bound to job, actor, workload, scope, and deadline |

Credential stores must enforce access controls, auditing, backup/restore, and rotation/revocation procedures. Never copy secrets into JWTs solely for convenient service access.

## 14. Reducing Token and Credential Leakage Through Intermediary Systems

Even a JWT containing no embedded secrets is still a high-value credential. Protect tokens along the entire path:

- Transmit only over TLS and never send tokens via URL query strings.
- Never log Authorization headers, cookies, or raw JWTs in application logs.
- Redact tokens in tracing, APM, crash reports, analytics, and support tickets.
- Restrict read access to message queues, DLQs, caches, backups, and databases storing tokens.
- Set short retention periods for unnecessary copies.
- Never send tokens via chat, email, or routine operational documents.
- Limit audience, scope, and token lifetime.
- Maintain mechanisms to revoke tokens/sessions when leakage is detected.

Tokens in URLs are especially prone to leakage via browser history, reverse proxy logs, referrers, and analytics tools. Never use URLs to transport bearer credentials unless a specific protocol defines safe handling and has been thoroughly evaluated.

## 15. When a Secret Has Been Placed in a Token: Handle It as a Credential Incident

If a JWT is found to contain a password, client secret, API key, HMAC secret, or private key, treat that data as potentially compromised. A valid JWT signature does not make an embedded secret safe.

Response procedure should include:

1. Identify the credential type, issuer, token profile, audience, and issuance timeframe.
2. Identify every client, API, queue, log, trace, backup, and environment the token traversed.
3. Revoke tokens or sessions containing the credential using appropriate mechanisms.
4. Rotate the exposed credential: change passwords, revoke API keys/client secrets, replace HMAC secrets, or revoke private keys.
5. If a private signing key was exposed, revoke its key ID and handle all tokens signed by that key under key-compromise procedures.
6. Purge/redact copies of the credential from controllable logs, queues, caches, and storage; preserve evidence needed for investigation per procedure.
7. Review access logs to determine whether the credential was used without authorization.
8. Issue new tokens/schemas without credentials and add controls to prevent recurrence.

Do not assume every secret inside a token means the JWT signing key itself was compromised. If only an API key leaked inside a payload, revoke that API key and the containing token; revoke the signing key only if the signing key itself was compromised or there is reason to believe an attacker could forge tokens.

## 16. Automated Checks to Prevent Credentials from Entering Tokens

Checks can be added to token issuance pipelines, tests, and CI:

- Allowlist permissible claims per token profile.
- Schema validation to reject undefined fields.
- Denylist risky field names such as password, secret, private_key, api_key, access_token, and refresh_token.
- Scan for sensitive data in JOSE headers and payloads prior to signing.
- Run secret scanning across logs, fixtures, sample tokens, and test artifacts.
- Verify no JWK private parameters appear in public JWKS or token headers.
- Verify tokens do not appear in URLs, logs, traces, or DLQs.
- Enforce limits on payload size and claim counts.

Field-name denylists are only a supplementary defense layer. A secret could be placed under a custom field name or encoded into another string; primary controls must be schema/allowlists and authoritative claim data sources.

Example check at the issuance layer:

~~~text
claims = buildClaims(subject, audience, permissions)

assert claims conforms to token-profile-schema
assert claims contains no credential material
assert header contains no private key or shared secret

token = sign(claims, configuredSigningKey)
~~~

Do not place secrets into claims and rely on scanners catching them at the final step. Design token-minting APIs to accept only explicitly allowed fields rather than arbitrary configuration objects containing credentials.

## 17. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Thinking Base64URL is encryption | Anyone holding the token can read the JWS payload | Treat JWS payloads as readable by any token holder |
| Putting passwords in claims | Exposes login credentials | Include only subject and necessary claims |
| Putting password hashes in tokens | Enables offline password cracking | Keep password verifiers in the authentication system |
| Putting client secrets/API keys in payloads | Every token consumer can extract credentials | Use secret managers and workload identity |
| Embedding private signing keys | Attackers can forge tokens | Use KMS/HSM and distribute public keys separately |
| Putting HMAC secrets in headers | Any token reader can sign new tokens | Keep shared secrets outside tokens |
| Thinking JWE allows embedding any secret | Decrypting recipients still obtain credentials | Never use tokens as secret transport |
| Putting OTP seeds/recovery codes in JWTs | Enables MFA bypass or account takeover | Use separate MFA stores and one-time flows |
| Embedding refresh tokens in access tokens | Access token leaks expose long-lived credentials | Manage refresh tokens separately |
| Logging raw JWTs | Widens exposure of usable bearer tokens | Redaction and secure logging |
| Using field-name denylists as the sole control | Renamed secrets slip through | Allowlist schemas and control claim sources |

## 18. Self-Check Scenario

A system issues JWT access tokens to a report worker. To allow the worker to call a storage service, the development team adds claims containing the storage API key and database password. The token is signed with RS256, has a 10-minute lifetime, and is sent through a queue. The team believes the token is safe because only the worker holds the public key to verify it.

**Question 1:** Does using RS256 keep the API key and database password in the payload confidential?

**Answer:** No. RS256 signs the payload; it does not encrypt it. Any component able to read the token can Base64URL-decode it and extract the credentials.

**Question 2:** If they switch to JWE, can the rest of the design remain unchanged?

**Answer:** No. JWE only restricts which parties can decrypt; the worker and any authorized decrypting recipient still see the credentials. Queues, caches, logs, and backups also multiply token storage locations. The worker should use workload identity or retrieve necessary credentials from a secret manager.

**Question 3:** If the header contains a public JWK to verify a DPoP proof, does that violate this principle?

**Answer:** No, provided the profile requires a public JWK and the header contains only public parameters. Private parameters and shared secrets must never be placed in tokens. The verifier must still validate proof binding and enforce the exact profile.

**Question 4:** If an API key has already appeared in an issued and validly signed token, is revoking only the token sufficient?

**Answer:** Do not assume so. The API key may have already been copied and used independently. You must revoke/rotate the API key, revoke the containing token, investigate where the token traveled, and purge controllable copies.

## 19. Takeaways

JWTs are vehicles for carrying claims, and bearer tokens themselves are already credentials. Never embed passwords, password hashes, client secrets, API keys, HMAC secrets, private signing/decryption keys, OTP seeds, recovery codes, or refresh tokens in payloads or JOSE headers.

JWS signs without encrypting the payload; Base64URL is merely encoding. JWE protects confidentiality for recipients but does not turn a token into a credential vault. Public keys may appear in certain profiles; private keys and shared secrets never belong there.

Keep secrets in a secret manager/KMS/HSM or dedicated authentication system. Keep JWTs minimal by audience and purpose, protect tokens from logs/queues/URLs, and maintain revocation/rotation procedures when exposure occurs.

**If a piece of data can be used directly to log in, sign, decrypt, or obtain privileges, never put it in a JWT.**

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure, protected headers, and signatures.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JOSE content encryption.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): public/private key parameters and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signature, MAC, and encryption algorithms.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): Claims Set and JWT structure.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): secure practices for creating and verifying JWTs.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): using public JWKs in proofs and binding tokens to client keys.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access tokens, refresh tokens, and credentials in OAuth.
