# Separating Issuer Configuration from Verifier Configuration

## 1. Why Separate the Two Configurations?

In a JWT system, the issuer creates tokens and protects content using a signature or an appropriate JOSE mechanism. The verifier receives tokens from potentially untrusted sources and checks the signature, issuer, audience, lifetime, and token profile rules before allowing a request to proceed.

The two sides have different responsibilities:

- The issuer decides whether to issue a token, whom the token represents, which resource it targets, what permissions it carries, and which key protects it.
- The verifier decides whether to trust a received token, which issuers are accepted, which key is used for verification, which audience/claims the token must have, and which policies must be satisfied.

Combining both roles into one large shared configuration often causes errors such as:

- The verifier inadvertently receives a private signing key or unnecessary HMAC secret.
- Issuer and verifier end up using different algorithms or diverging interpretations of the token profile.
- A change made to issue a new token inadvertently relaxes token acceptance policies at resource servers.
- Development, staging, and production environments mix up keys or issuers.
- The verifier trusts the issuer, key URL, or algorithm self-declared by the token.
- APIs accept overly broad tokens because they share audiences, issuers, or claim policies.

Separating configurations clarifies privileges, reduces secret distribution, enables independent change management, and makes testing clearer. Separating configuration does not mean the two sides may define incompatible protocols. They still must agree on token profile, algorithm, issuer, audience, and key rotation procedures.

This article applies to JWT/JOSE generally, independent of programming language, JWT library, or framework.

## 2. Distinguishing Issuer and Verifier Roles

| Responsibility | Issuer | Verifier |
| --- | --- | --- |
| Issuance decision | Authenticates requester and decides whether to grant a token | Does not issue tokens from the request being verified |
| Claim creation | Builds `sub`, `aud`, `exp`, `scope`, and claims per profile | Verifies issued claims satisfy policy |
| Cryptographic protection | Signs JWS or encrypts JWE per assigned role | Verifies signature or authenticates/decrypts JWE |
| Keys | Holds private signing key or signing secret | For asymmetric signatures, needs only the public verification key |
| Algorithms | Selects policy-approved algorithm when signing | Maintains independent allowlist and validates token-declared algorithm |
| Issuer | Sets `iss` to its true issuer identity | Matches `iss` against configured trusted issuers |
| Audience | Issues token for the intended recipient/resource | Requires `aud` to contain the resource server per profile |
| Lifetime | Sets `iat`/`nbf`/`exp` per issuance policy | Validates timestamps and clock-skew leeway |
| Key rotation | Generates and activates new keys, publishes public keys | Fetches, caches, and transitions to new public keys |
| Revocation | Manages token/session state and revocation events | Checks status via profile-required mechanisms |

A single process may both issue and verify tokens in some architectures, yet the configuration and permissions for each function should remain separated. For example, an identity service may sign access tokens and verify refresh tokens; that does not mean every resource server needs access to the private signing key.

## 3. Asymmetric Signing and Verification Model

For JWS using asymmetric signatures such as RS256, PS256, or ES256:

- The issuer holds the private key and uses it to sign.
- The verifier obtains the corresponding public key through a trusted distribution channel.
- The verifier uses the public key to verify the signature.
- Knowing the public key does not allow the verifier to forge valid new signatures.

~~~mermaid
flowchart LR
    subgraph Issuer["Issuer"]
        A["Claims per profile"] --> B["Signing policy"]
        K1["Private signing key"] --> C["JWS signer"]
        B --> C
        C --> T["Signed JWT"]
    end
    T --> R["Client / Request"]
    R --> V["Verifier"]
    K2["Public verification key"] --> V
    P["Verifier policy"] --> V
    V --> D{"Signature and claims valid?"}
    D -- Yes --> E["Authenticated claims"]
    D -- No --> X["Reject"]
~~~

This model fits well when multiple resource servers need to verify tokens issued by a single issuer. The private key stays exclusively at the issuer or dedicated signing service; verifiers only receive public keys.

### Why Not Distribute the Private Key to Verifiers?

Verifiers do not need the private signing key to verify asymmetric signatures. If the private key is copied across multiple APIs:

- Every API becomes capable of minting forged tokens.
- Compromising a single resource server exposes the entire system's signing key.
- Attributing which component forged an unauthorized token becomes difficult.
- Revoking and replacing keys becomes more complex.

The principle of least privilege dictates granting the private signing key only to components that genuinely need to sign. Verifiers only receive public keys and the metadata required for verification.

### The HMAC Case

With HS256, HS384, or HS512, the same secret creates and verifies the MAC. Consequently, every verifier holding the secret can produce valid MACs.

This alters the trust boundary:

- You cannot distribute the secret to multiple verifiers and treat them as verify-only.
- One compromised verifier can become a source of forged tokens.
- When multiple independent verifiers exist and issuance authority must be restricted, asymmetric signatures are generally preferable.

HMAC can still fit within a small trust boundary where every party holding the secret is equally trusted and strict key management processes are in place.

### Note on JWE

JWE encryption has a different key distribution direction than JWS signing. The sender encrypts plaintext using the recipient's public key (or an agreed key-management scheme); the recipient holds the corresponding private key/secret to decrypt and verify the authentication tag. Therefore, do not apply the JWS private-signing-key / public-verification-key diagram directly to JWE. A system may both sign and encrypt nested JWTs, in which case signing keys, encryption keys, recipients, and their respective policies must be kept separate.

## 4. Issuer Configuration

The issuer needs a configuration describing its issuing identity, token profile, and signing capability. This configuration must be governed within the component authorized to issue.

Common configuration groups:

| Group | Example Attributes | Purpose |
| --- | --- | --- |
| Issuer identity | `issuer` | Value of `iss` placed in tokens |
| Token profile | `token_type`, `typ`, `required_claims` | Defines token type and schema |
| Signing algorithm | `signing_algorithm` | Algorithm permitted for signing |
| Signing key | `signing_key_ref`, `active_kid` | Private key reference and active key ID |
| Recipient | `allowed_audiences` | Restricts resources/audiences the issuer may mint for |
| Authorization | `scope_policy`, `claim_policy` | Governs permissions and claims placed in tokens |
| Lifetime | `access_token_ttl`, `max_lifetime` | Validity period limits |
| Rotation | `next_key`, `activation_time` | Staging new keys and transition schedules |
| Operations | `signing_timeout`, `audit_policy` | Operational limits and event logging |

Conceptual configuration example:

~~~yaml
issuer:
  issuer_id: https://identity.example
  token_profile: oauth-access-token-v1

signing:
  algorithm: PS256
  active_kid: signing-2026-02
  key_reference: kms://identity/signing/2026-02

claims:
  required:
    - iss
    - sub
    - aud
    - iat
    - exp
    - jti

policy:
  allowed_audiences:
    - https://orders.example/
    - https://payments.example/
  max_access_token_lifetime_seconds: 600
~~~

This is an example application configuration, not a standard JWT or library schema. Key reference URIs are purely symbolic identifiers; KMS/HSM access permissions and key provisioning workflows must be managed separately.

### The Issuer Must Authoritatively Determine Claims

Never copy arbitrary claims from the request into a token. The issuer must determine subject, audience, scope, and lifetime from the authenticated requester's identity and authorization policy.

For example, a client requesting `aud` as Payments API does not mean the issuer must grant a token for Payments API. The issuer must verify the client is authorized to request that resource, the subject holds corresponding permissions, and the scope stays within granted limits.

The issuer must never let the caller supply:

- Arbitrary `iss`.
- Another user's `sub`.
- `role`/`admin` claims the caller has no authority to assign.
- `exp` beyond policy limits.
- `kid` or signing algorithm to steer key selection.
- `aud`/resource outside the allowlist.

### The Issuer Never Publishes Private Keys

When using JWKS, the issuer publishes only the public JWK needed for verifiers to verify. Never include private parameters such as RSA private exponents, EC private scalars, or symmetric secrets in a public JWKS.

Private keys should reside in a KMS/HSM or access-controlled secret store. Configuration files should hold only key references, not raw private key material in regular config files.

## 5. Verifier Configuration

The verifier requires an independent configuration describing the issuers, keys, and token profiles accepted by the resource server. Never derive trust policy from token contents.

Common configuration groups:

| Group | Example Attributes | Purpose |
| --- | --- | --- |
| Trusted issuer | `trusted_issuers` | List of accepted issuers |
| Key source | `jwks_uri`, `pinned_keys`, `trust_store` | Configured trusted public key source |
| Algorithm policy | `allowed_algorithms` | Algorithm allowlist independent of the token |
| Audience | `expected_audience` | Current resource server |
| Token profile | `expected_typ`, `required_claims` | Accepted token type and schema |
| Time policy | `clock_skew`, `max_token_age` | Timestamp validation rules |
| Key policy | `accepted_kty`, `key_use`, `key_ops` | Key type and usage constraints |
| Resource policy | `accepted_scopes`, `tenant_policy` | Permissions required to perform operations |
| Cache/rotation | `jwks_cache_ttl`, `max_stale_age` | Refreshing and using authenticated public keys |
| Input limits | `max_token_bytes`, `max_header_bytes` | Input bounds before parsing |

Conceptual configuration example for Orders API:

~~~yaml
verifier:
  profile: oauth-access-token-v1
  trusted_issuers:
    - issuer: https://identity.example
      jwks_uri: https://identity.example/.well-known/jwks.json
      allowed_algorithms:
        - PS256

  expected_audience:
    - https://orders.example/

  required_claims:
    - iss
    - sub
    - aud
    - exp
    - iat

  time_policy:
    clock_skew_seconds: 60
    max_token_age_seconds: 900

  input_limits:
    max_token_bytes: 32768
    max_header_bytes: 4096
~~~

This is also an example application configuration. TTL, clock skew, and size values are illustrative only; choose them according to your token profile and operational needs.

### Verifiers Must Configure Their Own Audience

Orders API must verify tokens intended for Orders API. It must not accept any audience that the issuer is capable of minting.

If a token carries `aud` for Payments API, Orders API must reject it unless the profile explicitly supports multi-recipient tokens and the API has a valid reason to accept it. Two APIs trusting the same issuer does not make one API's token valid at the other API.

### Verifiers Must Configure Algorithms Independently

The `alg` header is token-borne data and must be treated as untrusted until verified. The verifier selects its allowlist from its own configuration, then checks whether the token-declared algorithm is in that allowlist and compatible with the key type.

Never:

- Accept every algorithm the library supports.
- Pick an algorithm solely from the token's `alg`.
- Fall back to another algorithm when verification fails.
- Allow `none` in authenticated access token flows.
- Use a single key with multiple algorithms disallowed by policy.

## 6. Shared Configuration vs. Separate Configuration

Both sides must share certain protocol parameters, without sharing all deployment configuration.

| Information | Must Agree? | Decision Owner |
| --- | --- | --- |
| Token profile and claim schema | Yes | Protocol/issuer owner and resource owner |
| Issuer identifier | Yes | Issuer publishes; verifier configures trusted value |
| Audience/resource identifier | Yes | Resource owner defines; issuer mints; verifier validates |
| Signing algorithm | Yes | Issuer chooses per profile; verifier sets independent allowlist |
| Signing key and corresponding public key | Cryptographically paired | Issuer holds private key; verifier receives public key |
| Access token lifetime | Issuer decides within profile bounds | Verifier may enforce a stricter maximum age |
| Clock skew | Compatible convention | Each verifier configures leeway within profile limits |
| JWKS URI | Verifier must know trusted source | Issuer publishes; verifier pins/configures per issuer |
| Cache TTL | Does not need to match identically | Each verifier operates per freshness policy |
| Log format and telemetry | Not necessarily | Each component follows internal operational standards |
| KMS/HSM key reference | No | Owned by issuer or signing service |
| API authorization policy | No | Resource server owns its endpoint policies |

The key point is **sharing the token contract, not sharing secrets and unnecessary privileges**. The token profile can be stored as versioned shared documentation or contract schema, while key material, trust anchors, audiences, and operational policies are managed independently.

## 7. Never Let the Token Dictate the Trust Source

Certain JOSE Header Parameters can reference keys or resources:

- `kid` selects a key within a known key set.
- `jku` references a JWKS URI.
- `x5u` references a certificate or certificate chain.
- `jwk` or `x5c` embeds key/certificate data inside the header.

A verifier must not take an arbitrary URL from a token and fetch keys to verify that same token. Doing so can cause SSRF, trusting the wrong issuer, or letting an attacker supply their own key to sign forged tokens.

Safe workflow:

1. Select the issuer from the application's or tenant's trust configuration.
2. Map the issuer to a configured JWKS URI/trust store or metadata verified per discovery policy.
3. Fetch the key set over a TLS-verified connection with response and redirect limits.
4. Accept only public keys matching the allowed algorithm, key type, and purpose.
5. Use `kid` to look up inside the trusted issuer's key set.
6. Verify the signature.
7. After verification, compare the `iss` claim against the expected issuer.

Never construct a JWKS URL by concatenating strings from an unverified `iss` or following arbitrary `jku`/`x5u` values in the header. For multiple issuers, use a governed registry/allowlist mapping issuers to key sources.

## 8. Separating Configuration by Issuer, Audience, and Environment

A verifier may need to accept tokens from multiple issuers. In that case, each issuer needs its own trust configuration:

~~~yaml
trusted_issuers:
  - issuer: https://identity-a.example
    jwks_uri: https://identity-a.example/keys
    allowed_algorithms: [PS256]
    audiences: [https://orders.example/]

  - issuer: https://identity-b.example
    jwks_uri: https://identity-b.example/.well-known/jwks.json
    allowed_algorithms: [ES256]
    audiences: [https://partner-orders.example/]
~~~

This is an illustrative example. Never merge keys from all issuers into one un-namespaced pool. A `kid` may collide across two issuers; a key has meaning only within the trust context of its corresponding issuer.

### Environment Separation

Development, staging, and production should maintain separate:

- Issuer identifiers or clearly isolated trust boundaries.
- Signing keys.
- JWKS/trust sources.
- Audience/resource identifiers.
- Client registrations and credentials.
- Lifetime, scope, and logging policies appropriate to each environment.

Never use production private keys to sign test tokens. Never allow a production verifier to trust a development JWKS simply because `kid` or algorithm names match.

### Token Profile Separation

Access tokens, ID Tokens, refresh tokens, password-reset tokens, and service assertions serve different purposes. The verifier must enforce the appropriate profile for each endpoint:

- Check `typ`/token type if required by the profile.
- Check issuer and audience.
- Check mandatory claim sets and data types.
- Check permitted algorithms and keys.
- Never accept one token type on an endpoint expecting another.

A library may support multiple JWT types, yet endpoints should not apply one broad verification configuration to all of them.

## 9. Key Rotation Between Issuer and Verifier

Separating configurations allows key rotation to proceed without distributing private keys to verifiers.

Typical workflow:

1. Issuer generates a new key pair in KMS/HSM or a secure key store.
2. Issuer publishes the new public key in JWKS under a new `kid`.
3. Verifier refreshes JWKS, validates the response, and loads the new public key.
4. Issuer begins signing new tokens with the new private key.
5. Verifier retains the old public key during an overlap window to verify still-valid old tokens.
6. After old tokens expire plus clock skew and operational buffer, the issuer removes the old public key.
7. Verifier updates its cache and retires the old key per freshness/revocation policy.

~~~mermaid
sequenceDiagram
    participant I as Issuer
    participant J as JWKS
    participant V as Verifier
    I->>J: Publish public key K2 (kid-2)
    V->>J: Refresh trusted JWKS
    J-->>V: K1 and K2
    V->>V: Validate and cache both public keys
    I->>I: Switch signer from K1 to K2
    I->>V: Issue tokens with kid-2
    V->>V: Verify new tokens with K2
    Note over I,V: Keep K1 during token overlap
    I->>J: Remove K1 after retirement window
    V->>J: Refresh and retire K1
~~~

### Rotation Principles

- Use unique `kid` values within an issuer and its key set.
- Publish the new public key before signing with the new key.
- Do not delete the old public key immediately when the issuer switches keys if old tokens remain valid.
- Do not keep old keys indefinitely; set a retirement deadline.
- Never allow the verifier to accept a new key source or algorithm merely because a JWKS response includes it.
- When a key is compromised, use the emergency revocation procedure; do not mechanically apply normal overlap windows.
- If the JWKS cache is stale, bound maximum stale age and handle unknown `kid` values per policy.

## 10. Managing Configuration and Secrets

### Classifying Configuration Data

| Data Category | Examples | Management Approach |
| --- | --- | --- |
| Public metadata | `issuer`, `audience`, `typ`, JWKS URI | Versioned and reviewed configuration store |
| Signing secret/private key | HMAC secret, RSA/EC private key | KMS/HSM or secret manager; never commit to source |
| Verification key | RSA/EC public key, public JWKS | Authenticated trust store/cache |
| Policy | Allowed algorithms, required claims, scopes | Versioned, reviewed, and tested |
| Runtime state | JWKS cache, active `kid`, refresh status | Bounded and observable cache/state store |
| Environment binding | Production issuer, staging audience | Environment-isolated configurations |

Never place private keys in:

- Repositories or committed configuration files.
- Shared container images or packages.
- Logs, traces, crash dumps, or telemetry.
- Widely readable environment variables when a proper secret-management system is available.
- Public JWKS or metadata endpoints.

Prefer references to KMS/HSM to perform signing without exporting private key material. If loading key material into process memory is unavoidable, restrict read permissions, protect memory, and establish rotate/revoke procedures.

### Configuration Access Permissions

- Only the issuer/signer may read or use the private signing key.
- Verifiers only read public keys and verifier policies.
- Changing allowed algorithms, trusted issuers, or audiences requires separate administrative privileges.
- Never let the application dynamically modify trust policies based on request-supplied data.
- Audit changes to issuers, key sources, key references, algorithm allowlists, and audiences.

## 11. Integrating with a JWT Library

JWT libraries typically expose distinct APIs for token creation and token verification. Class and function names vary by library, but responsibility separation should follow the same structure:

### Issuer Side

- Build a signer from signing configuration.
- Load or reference the private key from KMS/HSM.
- Pin the algorithm and `kid` to the active signing key.
- Construct claims from an evaluated authorization decision.
- Set issuer, audience, timestamps, and token type per profile.
- Sign the token and return it only to an authorized client.

### Verifier Side

- Build a verifier/decoder from verifier configuration.
- Load trusted public keys from JWKS or trust store.
- Pin allowed algorithms independently of the token header.
- Validate issuer, audience, token type, timestamps, and required claims.
- Enforce data types and token size limits.
- Expose authenticated claims to the authorization layer only after all verification steps pass.

### Avoid a Single Overly Broad Configuration Factory

A factory may instantiate both signers and verifiers, yet it should accept two distinct configuration types and return two distinct capabilities:

~~~text
signer = createSigner(issuerSigningConfig)
verifier = createVerifier(resourceVerifierConfig)

token = signer.issue(claims)
verifiedClaims = verifier.verify(token)
~~~

This is library-independent pseudocode. The essential point is that the resource verifier never receives the private signing key simply because both capabilities live in the same package or process.

Never rely on global defaults or implicit auto-configuration to govern:

- Signing/verification algorithms.
- Issuer or audience.
- Key source.
- Clock skew.
- Required claims.
- Token type.

Security-critical values must be explicitly configured, inspectable, and verified by tests.

## 12. Configuration Changes Requiring Controlled Rollout

Changes to issuer configuration and verifier configuration have different impacts:

| Change | Issuer Impact | Verifier Impact |
| --- | --- | --- |
| Change signing algorithm | New tokens signed with new algorithm | Must allow new algorithm before receiving tokens |
| Change signing key/`kid` | New tokens use new key | Must have new public key in trust set |
| Change issuer | `iss` claim in new tokens changes | Verifier must formally trust the new issuer |
| Change audience | New tokens target a different resource | Verifier must validate its own expected audience |
| Shorten token lifetime | New tokens expire sooner | Verifier still enforces `exp` and max age limits |
| Add required claim | Issuer must emit the claim | Verifier enables requirement only after compatible issuer rollout |
| Narrow scope policy | New tokens carry fewer permissions | Verifier continues enforcing scope per operation |
| Remove an issuer | Stops issuing or migrates issuer | Verifier rejects tokens from that issuer after cutover |

### Rollout Order

When a change requires coordination between both sides:

1. Publish a versioned token profile/configuration change.
2. Deploy compatible verifiers first for controlled additive changes (e.g., adding a public key or approving a new algorithm).
3. Verify verifiers have loaded the new trust data and policy.
4. Switch the issuer to mint tokens under the new profile.
5. Monitor verification errors, old tokens, and new tokens.
6. After the overlap window, decommission old configuration as planned.

For trust-reducing changes, such as revoking an issuer or handling a compromised key, apply an emergency procedure capable of immediate rejection rather than waiting for a standard compatibility rollout.

## 13. Common Implementation Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing one configuration for signer and verifier | Verifier may receive private keys or issuance policies | Separate issuer signing config and resource verifier config |
| Distributing private keys to every API | A compromised API can forge tokens | Only issuer/signer holds private keys; verifiers receive public keys |
| Using HMAC secrets and assuming verifiers are verify-only | Every verifier holding the secret can mint valid MACs | Use asymmetric signatures when issuance authority must be separated |
| Letting verifier accept all library-supported algorithms | Tokens can select out-of-policy algorithms | Configure an independent allowlist |
| Using token `alg` to choose policy | Attacker controls algorithm selection | Match `alg` against verifier allowlist and key policy |
| Letting token `jku`/`x5u` decide key source | SSRF or trusting attacker-supplied keys | Pin JWKS URI/trust source per issuer |
| Treating `kid` as a URL or file path | Injection, SSRF, or arbitrary resource access | Use `kid` only to look up inside a trusted key set |
| Accepting any issuer declared by the token | Tokens from untrusted issuers accepted | Use a trusted issuer registry |
| Accepting all issuer audiences | Tokens meant for another API misused | Each verifier configures its own expected audience |
| Sharing keys between dev and production | Test tokens accepted in production | Isolate keys, issuers, JWKS, and audiences by environment |
| Switching signing key before new public key is distributed | Verifier fails to verify new tokens | Publish public key first, then switch signer |
| Removing old public key too early | Still-valid old tokens unexpectedly rejected | Maintain overlap based on lifetime and skew |
| Keeping old public key indefinitely | Tokens signed with retired keys remain accepted | Enforce retirement deadlines and emergency revocation |
| Using one verifier profile for ID Tokens and access tokens | Wrong-purpose tokens accepted | Separate profiles and endpoint validation |
| Changing required claims without rollout ordering | Issuer and verifier become incompatible | Version profiles and deploy in proper order |
| Relying on unreviewed global defaults | Security behavior depends on library/environment | Declare policies explicitly and test configuration |

## 14. Test Suite

Assume Identity Service issues PS256-signed JWT access tokens; Orders API verifies tokens using public keys from JWKS.

| Case | Expected Result |
| --- | --- |
| Issuer uses right private key, verifier has matching public key, claims match profile | **Accept** |
| Verifier has only the public key and no private signing key | Still verifies signature |
| Verifier has no private signing key in config/secret store | Proper design condition; not an error |
| Token signed by private key outside trusted JWKS | **Reject** |
| Token uses `alg` outside allowlist even if supported by library | **Reject** |
| Token has `kid` missing from issuer JWKS | **Reject** after policy-governed refresh |
| Token has `jku` pointing to attacker-controlled host | Do not fetch arbitrary source; **reject** if disallowed by profile |
| Token has `iss` not in trusted issuer registry | **Reject** |
| Token has valid `iss` but `aud` targeting Payments API only | Orders API **rejects** |
| Token has valid signature but lacks profile-required `exp` or `typ` | **Reject** |
| Token lifetime exceeds verifier limit | **Reject** per max-token-age/lifetime policy |
| JWKS response contains private key material | Reject loading; report key-source error |
| JWKS response fails TLS validation or wrong host | Do not update trust cache |
| New public key published before issuer uses new `kid` | Verifier refreshes new key prior to cutover |
| Old token signed with old key within valid overlap | May **accept** if key and token remain within policy |
| Old key has passed retirement deadline | **Reject** tokens requiring that key |
| Development token sent to production verifier | **Reject** due to issuer/audience/key mismatch |
| Issuer config changes audience before verifier allows new audience | Do not issue/accept out-of-profile tokens during rollout |
| Verifier config alters allowed algorithms outside review process | Pipeline/configuration tests detect it |
| HMAC secret provisioned to a verifier | Treat verifier as MAC-capable; do not treat as a verify-only boundary |

In addition to these cases, test actual configuration after every library upgrade. An upgrade may alter default algorithms, claim handling, or key resolver behavior; critical policies must be locked down by explicit configuration and regression tests.

## 15. Takeaways

- Issuer and verifier have distinct responsibilities: the issuer decides issuance/signing; the verifier decides trust/acceptance.
- Separate signing configuration from verification configuration to reduce privileges and keep private signing keys away from verifiers.
- With asymmetric signatures, the issuer holds the private key and verifiers need only the public key. With HMAC, every party holding the secret can produce valid MACs.
- The issuer authoritatively sets `iss`, `sub`, `aud`, `scope`, `exp`, and claims per authorization policy; never let requests dictate security claims.
- The verifier independently configures trusted issuers, key sources, allowed algorithms, expected audience, token profile, required claims, and time policies.
- `kid` only selects a key from a trusted key set; never use arbitrary `jku`/`x5u` headers from tokens to establish trust sources.
- Isolate configurations by issuer, audience, token type, and environment; never mix key sets across trust boundaries.
- Key rotation requires publishing the new public key before signing with the new key and keeping the old key for a bounded overlap window.
- Private keys and HMAC secrets must be managed as secrets; public verification keys can be distributed yet still require a trusted origin.
- Version token profiles, coordinate verifier/issuer rollouts, and test all configuration changes.

### Standard References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure, signing input, and signature verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, public key distribution, and key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JWS/JWE algorithms and algorithm identifiers.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): registered claims and JWT Claims Set.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm verification, issuer/audience validation, and token confusion prevention.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and claims.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): Authorization Server metadata and discovery.
