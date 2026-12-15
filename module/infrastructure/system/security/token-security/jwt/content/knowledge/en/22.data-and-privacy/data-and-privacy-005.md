# Sensitive Claims and Choosing Encryption or Server-Side Lookup

## 1. Not Every Claim Belongs Inside a Token

JWTs are frequently used to transfer information about the issuer, subject, audience, timestamps, client, scope, or authentication context across components. Because the payload of a standard JWS is merely Base64URL-encoded and signed, any party holding the token can read the payload without needing a secret key.

This raises an essential design question: **does a claim truly need to be carried inside the token, and if so, who is authorized to read it?**

Data such as email addresses, phone numbers, physical addresses, customer IDs, tenants, financial details, health records, internal groups, administrative roles, or authentication attributes can be sensitive depending on context. Embedding excessive data in a JWT risks exposing that information as the token traverses clients, proxies, logs, observability platforms, support tools, and data stores.

Three common design approaches exist:

1. **Minimize claims:** put only strictly necessary information into the token.
2. **Encrypt tokens with JWE:** keep the payload unreadable to parties without decryption rights.
3. **Use opaque/reference tokens with server-side lookup:** the token is merely a random identifier; data and state stay in an authoritative system.

These approaches can be combined. Encryption does not replace data minimization, and server-side lookup does not eliminate the need to protect the token as a bearer credential.

This content belongs to the Security - JSON Web Token (JWT) module, Data and Privacy chapter. Its scope applies broadly to JWT, JOSE, and OAuth, independent of Java, Spring Security, or any specific platform.

## 2. JWS Does Not Provide Payload Confidentiality

JWS Compact Serialization typically has three parts:

~~~text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

The signature protects integrity and enables recipients to verify that the data was signed with the corresponding key. Base64URL is not secret encryption. Anyone with the token can decode the header and payload.

Example:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "user-123",
  "email": "person@example.org",
  "phone_number": "+84000000000",
  "tenant_id": "tenant-blue",
  "role": "finance-admin",
  "exp": 1893456900
}
~~~

If this is a JWS, these values can be read by the client, proxy, gateway, anyone obtaining a copy of the token, or any system logging it. Having a valid signature does not make the payload private.

### 2.1. TLS Does Not Make JWS Payloads End-to-End Confidential

TLS protects data on each individual network hop. However, the token still appears at TLS termination points or after decryption at proxies, gateways, clients, and applications. Tokens can also be written to logs, stored in browsers, or captured in crash reports and tracing systems.

Thus, TLS is a foundational requirement, yet does not solve every data leakage path after connection termination. When an intermediary must forward a token without being permitted to read its claims, JWE can add end-to-end payload protection to the recipient.

### 2.2. Do Not Confuse Signatures with Encryption

| Mechanism | Primary Goal | Who Can Read the Payload? |
| --- | --- | --- |
| JWS | Integrity and signing-origin verification per trust model | Anyone holding the token |
| JWE | Confidentiality and ciphertext integrity under authenticated encryption | Recipients with the appropriate decryption key |
| JWS nested inside JWE | Inner issuer signature and outer payload encryption | Recipients who decrypt can then read the JWS |
| Opaque/reference token | Carries no directly readable claims; requires lookup | Components authorized to look up state |

A JWE protects the payload from anyone holding only the ciphertext. However, who created the JWE and whether the recipient can verify the issuer still depend on key usage and whether an inner signature is present.

## 3. Classify Data Before Choosing a Representation

Do not start with the question "should we use JWE or JWS?" First classify the data and determine the needs of each recipient.

| Data Category | Examples | Questions to Ask |
| --- | --- | --- |
| Minimal identifiers | Pairwise `sub` identifier, issuer | Does the API need this value to map the principal? |
| Contact details | Email, phone number, address | Must it travel through every service or only a profile service? |
| Financial data | Account numbers, payment info, limits | Should it only be queried from a controlled financial system? |
| Health or especially sensitive data | Conditions, records, health attributes | Does it truly belong inside a credential crossing multiple systems? |
| Organizational attributes | Tenant, department, group, internal roles | Can it be fetched from server-side policy or directory? |
| Authentication context | ACR, AMR, `auth_time` | Is it needed for the current decision and does the profile define its semantics? |
| Access privileges | Scope, permission, entitlement | Can it be restricted to privileges needed for the specific resource? |
| Lifecycle state | Session, grant, token family, lock status | Is the latest value needed from a state store? |

A claim may seem non-sensitive in one system yet become sensitive when combined with other claims. For instance, tenant, department, and role can reveal organizational structure; a stable identifier can enable cross-service activity linking.

### 3.1. Apply Data Minimization

Before placing a claim in a token, answer:

- Does the receiving component truly need this value?
- Can a pseudonymous identifier be used instead of direct data?
- Can the data be queried from an authoritative API when needed?
- Can the claim be recomputed from a trusted context?
- Might the value change during the token's lifetime?
- Which clients, proxies, services, and observability systems will the token traverse?
- How long will the token and its copies be retained?

If an API only needs to know whether the subject can read invoices, `sub`, `aud`, and an appropriate `scope` may suffice. That API typically does not need email, home address, birth date, or a full user profile.

### 3.2. Prefer Pseudonymous Identifiers When Appropriate

Rather than putting email or phone number into a token, use a stable subject identifier scoped to the issuer or a pairwise subject identifier per client/sector if supported by the profile.

A pseudonymous identifier remains linkable or identifying when combined with other data. Never treat replacing an email with an ID string as full anonymization. Limit purpose, sharing scope, and retention.

## 4. Option 1: JWS with Minimal Claims

JWS fits when the recipient is authorized to read the claims and needs to verify them without querying the issuer on every request. For example, a Resource Server receives an access token containing issuer, subject, audience, expiration, and scope.

A more minimal payload:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "pairwise-user-7f29",
  "aud": "https://api.example.org/invoices",
  "scope": "invoice:read",
  "iat": 1893456000,
  "exp": 1893456900
}
~~~

The API can use `sub` to map to an internal profile when needed. Email, address, financial details, or other personal data do not need to accompany every request.

### 4.1. Advantages

- The Resource Server verifies signatures and claims locally.
- No JWE decryption or per-claim state lookup is required.
- Easier to inspect and debug in controlled environments, provided tokens and sensitive data are not logged.
- Claims can be shared among components equally authorized to read them.
- Less dependency on recipient decryption keys.

### 4.2. Limitations

- The payload is not confidential; anyone holding the token can read it.
- Copied tokens can be replayed within their validity window without additional controls.
- Claims can become stale relative to current data.
- Tokens can be inadvertently logged or persisted.
- Unsuitable for carrying secrets merely because the token is signed.

JWS with minimal claims is usually the simplest option when data does not need confidentiality from recipients or parties observing the token, and token contents are strictly limited to what is necessary.

## 5. Option 2: JWE for Confidentiality Protection

JWE (JSON Web Encryption) encrypts content so only a recipient with the appropriate key can read the plaintext. JWE Compact Serialization typically has five parts:

~~~text
BASE64URL(protected-header)
.
BASE64URL(encrypted-key)
.
BASE64URL(iv)
.
BASE64URL(ciphertext)
.
BASE64URL(authentication-tag)
~~~

JWE protects payload confidentiality and, with authenticated encryption modes per JWA, detects tampering with ciphertext or protected data.

Illustrative decrypted payload:

~~~json
{
  "iss": "https://identity.example.org/",
  "sub": "user-123",
  "aud": "https://api.example.org/medical-records",
  "record_reference": "record-8a12",
  "exp": 1893456900
}
~~~

If this payload is encrypted for the medical-records API, proxies or intermediaries holding only the ciphertext cannot directly read the inner claims, provided they lack the decryption key.

### 5.1. JWE Headers Remain Visible

In Compact Serialization, the protected header is Base64URL-encoded and is not encrypted like the ciphertext. Exposed metadata may include:

- `alg`: key management or key agreement algorithm.
- `enc`: content encryption algorithm.
- `kid`: key identifier.
- `typ` and `cty` if present.
- `zip` if compression is used.

Thus, JWE does not conceal all token metadata. Never place email, subject, tenant, or sensitive data into protected headers, unprotected headers, or outside the ciphertext.

Ciphertext size, issuance timing, and token frequency can also leak operational information. Payload encryption does not automatically eliminate all side channels.

### 5.2. JWE Does Not Replace Issuer Authentication

Notice this critical aspect of public-key encryption:

- If the Authorization Server encrypts using the Resource Server's public key, anyone knowing that public key can in principle construct ciphertext addressed to that recipient.
- Successful decryption alone does not prove the ciphertext was created by the Authorization Server.
- AEAD protects ciphertext integrity relative to the decryption key, yet under shared-key models any party holding the key can produce valid ciphertext.

If the recipient must explicitly verify that the token was issued by the issuer, use an inner JWS signature inside the JWE or a source authentication mechanism defined by the profile.

### 5.3. JWE Does Not Prevent Replay

An attacker who obtains a complete JWE can still replay the ciphertext to the recipient without anti-replay or revocation controls. Encryption only hinders reading the content; it does not prove the current request came from the original client.

If replay protection is required, use `jti`/nonces and profile-defined state, rotation, sender-constrained tokens, or other suitable mechanisms. Never confuse confidentiality with freshness or proof-of-possession.

## 6. Nested JWT: Sign Inside, Encrypt Outside

When both issuer verification and payload confidentiality from intermediaries are required, a common structure is **signing the JWT first, then encrypting the outer JWS with JWE**:

~~~mermaid
flowchart TD
    A["Minimal and necessary claims"] --> B["Create JWS with issuer signing key"]
    B --> C["JWS protects integrity and signing origin"]
    C --> D["Encrypt JWS with JWE for recipient"]
    D --> E["Transmit nested JWT"]
    E --> F["Recipient decrypts JWE"]
    F --> G["Extract inner JWS"]
    G --> H["Verify JWS signature and issuer"]
    H --> I["Validate claims, audience, timestamps, and profile"]
~~~

This creates two layers:

1. **Inner JWS:** the recipient verifies the signature and claims signed by the issuer.
2. **Outer JWE:** only the recipient with the decryption key can read the inner JWS.

The JWE's JOSE header can set **cty: JWT** to indicate the payload is a nested JWT. Exact headers and structure must conform to the JOSE serialization/profile in use.

### 6.1. Why Sign First and Encrypt Second?

Signing first then encrypting enables the recipient both to decrypt the content and to verify the issuer's signature. Intermediaries lacking the decryption key cannot read the inner claims or signature.

With public-key JWE alone, any sender holding the recipient's public key could forge ciphertext. The inner JWS provides proof that the issuer signed the content.

### 6.2. Verification Order

The recipient must:

1. Parse the JWE within size and format bounds.
2. Check `alg`, `enc`, `kid`, and headers against the allowlist/profile.
3. Decrypt and verify the authentication tag.
4. Extract the inner JWS only after authenticated decryption succeeds.
5. Verify the JWS using a trusted issuer's signing key.
6. Validate issuer, audience, timestamps, token type, and required claims.
7. Check revocation/binding if required by policy.

Never use plaintext before the JWE authentication tag validates. Never treat a valid outer JWE as sufficient reason to skip verifying the inner issuer signature when the profile requires origin authentication.

### 6.3. Cost and Operations

Nested JWTs increase token size, processing latency, and the number of keys to manage. Systems must operate both issuer signing keys and recipient decryption keys, including rotation, distribution, revocation, backup, and monitoring.

Use nested JWTs only when genuine confidentiality between components is required. If all recipients are permitted to read claims, a JWS with a minimal payload is simpler.

## 7. Option 3: Opaque/Reference Tokens and Server-Side Lookup

An opaque/reference token is a random string containing no meaningful claims that a client or Resource Server can interpret on its own. Upon receiving the token, the Resource Server or Authorization Server looks up its state in an authoritative data store.

Example:

~~~text
rt_6pQ7mX2wN9sK4vF8...
~~~

The string above is solely a secret identifier. Actual data resides server-side:

~~~yaml
tokenRecord:
  tokenId: record-8a12
  subjectReference: pairwise-user-7f29
  clientId: portal-client
  audience:
    - https://api.example.org/medical-records
  scopes:
    - records:read
  status: active
  expiresAt: 1893456900
~~~

This is an illustrative structure, not a standard schema. The client does not need to read these fields; it simply sends the reference token per the protocol.

### 7.1. Privacy and State Advantages

- Tokens do not directly carry email, phone number, roles, or sensitive profiles.
- Data is returned only to components authorized to look it up.
- Tokens can be revoked or status updated without waiting for JWT expiration.
- Permissions, tenants, or account status can reflect current authoritative data.
- Lookups can be audited and returned fields restricted per Resource Server.
- Reduces claims distributed through clients and intermediary infrastructure.

### 7.2. Trade-offs

- Resource Servers require access to a state store or introspection service.
- Increases latency and dependency on lookup service availability.
- The state store becomes critical infrastructure requiring protection, backup, and scaling.
- Caching can delay propagation of revocation status or updated permissions.
- Access control must be designed so each API receives only the fields it needs.

Opaque tokens are not inherently secure if entropy is low, if logged, or if stored insecurely on clients. Since they remain bearer credentials, anyone holding the token string can use it within granted bounds unless sender-constrained.

## 8. Server-Side Lookup Using Introspection

OAuth 2.0 Token Introspection (RFC 7662) defines how a Resource Server queries an Authorization Server for token status. The response typically includes **active** and may contain scope, client, subject, audience, issuer, expiration, or policy-driven metadata.

Illustrative response example:

~~~json
{
  "active": true,
  "iss": "https://identity.example.org/",
  "sub": "pairwise-user-7f29",
  "aud": "https://api.example.org/medical-records",
  "scope": "records:read",
  "exp": 1893456900
}
~~~

The Resource Server must authenticate to the introspection endpoint, use TLS, validate the response source, and request only needed metadata. Never send tokens to untrusted endpoints.

### 8.1. Return Minimal Data

Introspection responses do not need to return full user profiles. For example, an invoices API may only need:

- `active`.
- issuer and subject reference.
- audience.
- scope.
- `exp`.
- client identifier if required by policy.

If an API needs an email or address, it can call an authoritative profile service under separate authorization rather than expanding every introspection response.

### 8.2. Caching and Revocation Latency

Caching `active=true` results reduces introspection calls, yet creates a window during which a revoked token remains accepted until the cache expires.

Cache TTL must align with revocation latency requirements. For sensitive data or operations, use very short TTLs or direct lookups. Never claim instant revocation if positive `active` caches persist for long durations.

## 9. Comparing JWS, JWE, and Opaque/Reference Tokens

| Criterion | Minimal-Claim JWS | JWE / Nested JWT | Opaque/Reference + Lookup |
| --- | --- | --- | --- |
| Payload confidentiality | No | Yes for recipients with decryption key | Token carries no payload claims |
| Integrity/issuer authentication | JWS signature per trust model | JWE integrity; add inner JWS to verify issuer | Relies on state/channel and trusted lookup mechanism |
| Local verification | Typically yes | Recipient must decrypt; nested also verifies signature | Typically no, requires lookup/introspection |
| Immediate revocation | Requires additional state | Requires additional state | Can update state centrally |
| Request latency | Low | Higher due to decryption and optional signature verification | Incurs lookup or caching |
| Key management | Signing/verification keys | Encryption/decryption keys and possibly signing keys | Token-generation keys/verifiers or state-store infrastructure |
| Data exposed in token | Claims in payload | Headers/metadata and certain ciphertext traits | Primarily the reference string |
| Resilience when state store fails | Can continue local verification | Can decrypt locally | Directly impacted without cache/fallback |
| Best fit | Non-secret claims, recipients authorized to read | Payload confidentiality needed to specific recipients | Privacy, revocation, and centralized state needed |

No single option fits every scenario. Many systems use JWS Access Tokens with minimal claims alongside opaque refresh tokens or reference tokens for credentials needing tight lifecycle control.

## 10. Decision Tree

~~~mermaid
flowchart TD
    A["Is this data needed in the token?"] --> B{"No"}
    B --> C["Do not put the claim in the token"]
    A --> D{"Yes"}
    D --> E{"Is the recipient allowed to read the claim?"}
    E --> F{"Yes"}
    F --> G["Use JWS with minimal claims"]
    E --> H{"No"}
    H --> I{"Does the recipient need offline issuer verification?"}
    I --> J{"Yes"}
    J --> K["Consider nested JWS inside JWE"]
    I --> L{"No"}
    L --> M["Consider opaque/reference token + lookup"]
    C --> N["Fetch data via authoritative API when needed"]
    G --> O["Evaluate logging, storage, replay, and lifetime"]
    K --> P["Manage signing keys, decryption keys, and rotation"]
    M --> Q["Manage availability, caching, revocation, and access control"]
~~~

Decision questions:

1. Does the data genuinely need to accompany every request?
2. Which components can read the token?
3. Does the recipient need to verify the issuer without making a network call?
4. Does state need near-real-time revocation or updates?
5. Can the system safely operate decryption keys at every recipient?
6. Are introspection latency and availability acceptable?
7. Does the token traverse untrusted clients or environments?

If a claim is needed by only one service, server-side lookup typically reduces data propagation. If a token must pass through multiple intermediaries while only one recipient may read the payload and offline issuer signature verification is still needed, nested JWS-in-JWE may be appropriate.

## 11. Key Management When Using JWE

JWE introduces an encryption key lifecycle alongside signing keys when using nested JWTs.

### 11.1. Distinguish Signing Keys and Decryption Keys

| Key | Purpose | Typical Holder |
| --- | --- | --- |
| Private signing key | Signs JWS to prove issuer origin | Issuer |
| Public verification key | Verifies JWS signatures | Recipient/Resource Server |
| Public encryption key | Encrypts JWE intended for recipient | Issuer or sender |
| Private decryption key | Decrypts JWE | Recipient |
| Shared symmetric key | Encrypts/decrypts under symmetric key agreement | Authorized parties |

Never misuse a signing key as an encryption key if profiles and algorithms forbid it. Key usage, key type, algorithm, and recipient must be explicitly bound.

### 11.2. Rotation and Multiple Recipients

When rotating decryption keys:

- Generate the new key and publish/register it over a trusted channel.
- The issuer begins encrypting for the new key once recipients are ready.
- Retain the old key during a transition window to decrypt unexpired tokens.
- Stop accepting tokens using the old key after the designated cutoff.
- Perform emergency revocation if a private key is exposed.
- Monitor `kid` usage and decryption failure rates.

Do not delete old keys before handling valid unexpired tokens if the architecture requires decrypting them. Conversely, never retain old keys indefinitely solely for compatibility.

### 11.3. Limiting Blast Radius on Key Compromise

A compromised decryption key can allow reading any captured JWEs encrypted under that key. Impact depends on algorithms, key distribution, token retention, and revocation capabilities.

Mitigate risk by:

- Isolating keys per environment, recipient, or trust domain.
- Restricting private key read permissions.
- Using KMS/HSM or equivalent key-protection mechanisms.
- Limiting token lifetimes.
- Maintaining emergency rotation procedures and assessing captured tokens.
- Never logging plaintext or private keys during error handling.

## 12. Protecting Data in Opaque/Reference Token Stores

Opaque tokens shift the protection focus from the payload to the state store:

- Generate tokens with a CSPRNG and high entropy.
- Store verifiers/hashes rather than raw tokens where feasible.
- Namespace records by issuer, client, grant, or token family.
- Encrypt sensitive data in the database as required.
- Restrict access permissions by service and purpose.
- Audit reads/revocations without logging raw tokens.
- Enforce retention for expired records and audit logs.
- Maintain backups, recovery, and emergency access controls.

Because high-entropy random tokens are unpredictable, systems can store cryptographic hashes as lookup keys. If using HMAC for verifiers, manage the HMAC secret separately with a rotation plan. Never store raw bearer tokens in logs or operational tables merely for debugging convenience.

### 12.1. Field-Level Authorization for Returned Data

A state store may hold more attributes than any single API needs. Never return the entire record to every Resource Server.

Example:

| API | Required Fields |
| --- | --- |
| Invoice API | subject reference, tenant, `invoice:read`, `exp`, `active` |
| Profile API | subject reference, `profile:read`, `exp`, `active` |
| Medical Records API | subject reference, `records:read`, required consent/status, `exp`, `active` |

Each API receives only fields permitted by policy. Detailed data can be served by a profile or data service via a separate authorized API.

### 12.2. Failure Modes When Lookup Is Unavailable

If an API requires state lookup and the store is unavailable, it cannot verify that the token remains active. Systems must define fail-closed or fail-open behavior by risk:

| Policy | Behavior | Trade-off |
| --- | --- | --- |
| Fail closed | Reject when required state cannot be verified | Stronger protection, reduced availability |
| Fail open | Accept based on cached data or minimal defined checks | Risks accepting revoked tokens or stale data |
| Bounded stale cache | Use cached state up to a defined maximum age | Balances latency and freshness; explicit stale window |

Never fail open silently. If using stale caches, define maximum data age, invalidation rules, and which endpoints are permitted to use it.

## 13. Tokens Remain Sensitive Data Even with JWE

Encrypting the payload does not render a token harmless:

- Bearer tokens can still be replayed if an attacker captures the ciphertext.
- JWE headers and certain metadata remain visible.
- Tokens can leak via URLs, logs, browser storage, or crash reports.
- Authorized decrypting recipients still see the full payload.
- Tokens can be correlated via repeated values, timing, or sizes.
- Compromised decryption keys expose payloads.

Therefore:

- Never log Authorization headers or raw tokens.
- Never put tokens in query strings or URLs.
- Never send tokens to analytics, error tracking, or unnecessary third parties.
- Protect tokens on clients and servers as replayable credentials.
- Limit lifetime and audience.
- Use sender constraints if required by the threat model.
- Never return plaintext claims in error responses.

## 14. Privacy in Claims Design

### 14.1. Avoid Direct Identifying Data Unless Needed

Email, phone number, name, address, and birth date are usually unnecessary in every Access Token. Use appropriate subject identifiers or look up profiles when needed.

### 14.2. Limit Inferred Data

Even when individual claims appear benign, combining role, department, tenant, location, authentication method, and access timing can expose organizational structure or user behavior.

### 14.3. Pairwise Subjects and Linking Scope

When multiple clients should not link the same subject, pairwise subject identifiers can reduce cross-client correlation under OIDC. However, the issuer or systems with mapping access can still link those values; protect mappings carefully.

### 14.4. Limit Time and Purpose

Never retain claims longer than necessary for the intended purpose. Token expiration does not automatically delete previously stored token copies or logs. Maintain retention policies for caches, databases, backups, audits, and observability platforms.

Legal obligations regarding personal data depend on jurisdiction, data category, and organizational role. Technical design should support data classification, purpose limitation, access control, retention, and fulfilling privacy requests under applicable regulations.

## 15. Scenario-Based Selection Examples

| Scenario | Suitable Option | Rationale |
| --- | --- | --- |
| Invoice-reading API needing only subject, audience, and scope | Minimal-claim JWS | Recipient is allowed to read and can verify locally |
| Token traversing proxies barred from reading medical data | Nested JWS inside JWE to profile API | Keeps payload secret from intermediaries while verifying issuer |
| Permissions change frequently; immediate logout/revoke needed | Opaque/reference token + lookup/introspection | Active status managed centrally |
| Multiple services only need active status and scope | Introspection returning minimal metadata | Avoids distributing full profiles |
| Refresh token with rotation and reuse detection | Opaque refresh token with token-family store | Lifecycle state updated atomically |
| Internal JWT carrying data not meant for all services | Minimal claims or recipient-specific JWE | Reduces components able to read payload |
| Data unnecessary for the authentication step | Omit from token; call data API when needed | Reduces distribution and retention duration |

These are design patterns, not rigid mandates for every system. Weigh trust boundaries, latency, availability, key management, and data sensitivity.

## 16. Pseudocode for Selecting Claim Distribution

~~~text
function designTokenRepresentation(dataRequirements, recipient, threatModel):
    requiredClaims = minimizeToClaimsNeededForCurrentPurpose(dataRequirements)

    if requiredClaims is empty:
        return NO_CLAIMS_IN_TOKEN

    if recipient is allowed to read all requiredClaims:
        if recipient needs local validation and claims are not confidential:
            return SIGNED_JWS(requiredClaims)

    if recipient needs local issuer verification
       and intermediaries must not read payload:
        return SIGN_THEN_ENCRYPT_JWE(requiredClaims, recipient)

    if current state, revocation, or privacy requires server-side control:
        return OPAQUE_REFERENCE_WITH_LOOKUP(requiredClaims)

    return REASSESS_DATA_REQUIREMENTS_AND_TRUST_BOUNDARIES
~~~

Real-world decisions often combine models. For instance, JWS Access Tokens carry minimal claims while refresh tokens are opaque and profile data is queried via a separate API.

## 17. Common Mistakes

| Mistake | Consequence | Avoidance |
| --- | --- | --- |
| Thinking Base64URL is encryption | JWS payload read by any token holder | Keep secret data out of JWS |
| Putting the full profile in JWTs | Data spreads through clients, proxies, and logs | Minimal claims, lookup when needed |
| Using JWE for every token | Unnecessary key and processing complexity | Choose based on confidentiality requirements |
| Treating JWE as proof of issuer signing | Ciphertext can be created by anyone with recipient public key | Nested JWS or origin authentication mechanism |
| Thinking JWE stops replay | Stolen ciphertext tokens can still be replayed | Replay stores, nonces, or sender constraints |
| Putting PII in JWE headers | Headers remain visible | Put only necessary metadata in headers |
| Not rotating decryption keys | Old keys persist long and widen compromise blast radius | Rotation, retirement, and emergency revocation |
| Protecting tokens while ignoring logs | Tokens/claims leak via telemetry | Redact Authorization headers and raw tokens |
| Low-entropy opaque tokens | Credentials can be guessed | Use CSPRNG and high entropy |
| Lookup returning the full record | APIs receive data beyond their need | Field-level authorization and minimization |
| Caching active status too long | Revoked tokens remain accepted | TTL aligned with revocation SLA and invalidation |
| Treating pseudonymous IDs as anonymous | Activities can still be linked across services | Manage mappings, purpose, and retention |
| Storing claims indefinitely | Data persists beyond original purpose | Retention for tokens, caches, logs, and backups |

## 18. Data and Privacy Testing Matrix

| Category | Test Case | Expected Result |
| --- | --- | --- |
| JWS visibility | Decode JWS payload | No unexpected secret claims present |
| Data minimization | Omit unnecessary email/address | API continues working with subject reference |
| JWE confidentiality | Party without private key reads ciphertext | Plaintext cannot be recovered |
| JWE integrity | Tamper with ciphertext or authentication tag | Decryption fails |
| Issuer authenticity | JWE created by another party using recipient public key | Not trusted as issuer without required signature/binding |
| Nested JWT | Valid outer JWE with invalid inner JWS signature | Entire token rejected |
| Header exposure | Inspect `alg`, `enc`, `kid`, `typ`, `cty` | No PII or sensitive claims in headers |
| Key rotation | Token encrypted with old key during transition | Handled per retirement policy |
| Key compromise | Decryption key revoked | No longer accepted per emergency policy |
| Opaque token | Malformed or nonexistent random token | No active record resolved |
| Introspection | Token revoked while active cache still valid | Behavior matches defined revocation SLA |
| Field minimization | API requests only needed fields | Does not receive profile or unauthorized fields |
| Logging | Request carrying bearer token | Logs contain no raw token/Authorization header |
| Storage | Inspect database/client storage | Credentials and data protected per policy |
| Retention | Token/cache/log expires | Data deleted or handled per retention |
| Privacy | Combine subject, tenant, role, and telemetry | Linkability and purpose reviewed |

## 19. Implementation Checklist

1. [ ] Classify claims by sensitivity and processing purpose.
2. [ ] Put only strictly necessary claims into tokens.
3. [ ] Never treat Base64URL/JWS as secret encryption.
4. [ ] Choose JWS when recipients may read claims and require local verification.
5. [ ] Choose JWE when confidentiality to recipients is needed; protected headers contain no sensitive data.
6. [ ] Use nested JWS inside JWE when both issuer signature verification and payload encryption are required.
7. [ ] Never treat public-key JWE encryption as proof the issuer created the token.
8. [ ] Use opaque/reference tokens and lookup when centralized state, revocation, or restricted claim spread is needed.
9. [ ] Introspection returns only minimal metadata permitted for the Resource Server.
10. [ ] Define clear caching policies and revocation latency targets.
11. [ ] Separate purpose, access rights, and lifecycles for signing vs. decryption keys.
12. [ ] Implement key rotation, retirement, and emergency revocation.
13. [ ] Never log raw tokens, Authorization headers, or sensitive plaintext claims.
14. [ ] Protect tokens across clients, proxies, gateways, databases, backups, and telemetry.
15. [ ] Restrict audience, lifetime, and recipients.
16. [ ] Evaluate replay separately; encryption does not replace nonces, `jti`, rotation, or sender constraints.
17. [ ] Use pseudonymous identifiers when appropriate and control linkability.
18. [ ] Enforce retention policies across tokens, caches, logs, audits, and backups.
19. [ ] Test JWS visibility, JWE integrity/confidentiality, issuer authenticity, lookup, caching, and privacy.

## 20. Related Standards

- **RFC 7519 — JSON Web Token (JWT):** JWT structure, claims, and nested JWTs.
- **RFC 7515 — JSON Web Signature (JWS):** integrity protection and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** encryption and authenticated encryption for JOSE.
- **RFC 7518 — JSON Web Algorithms (JWA):** key management, content encryption, and signature algorithms.
- **RFC 8725 — JSON Web Token Best Current Practices:** secure practices for designing and verifying JWTs.
- **RFC 7662 — OAuth 2.0 Token Introspection:** querying token state at the Authorization Server.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT profile for Access Tokens.
- **OpenID Connect Core 1.0:** subject identifiers, pairwise subjects, and ID Token rules.

**Principle to Remember:** Never put data into a token merely because it can be signed or encrypted. Minimize claims first; use JWS when recipients may read them, JWE when payload confidentiality to a specific recipient is required, and JWS nested inside JWE when origin verification is also needed. When up-to-date state, revocation, or strict data-sharing limits are required, opaque/reference tokens with server-side lookup are generally more appropriate.
