# Key Lifecycle: From Generation and Distribution to Decommissioning

In systems using **JSON Web Tokens (JWT)**, a token with a valid signature is trustworthy only when the verification key belongs to the right issuer, is permitted for the right algorithm, and remains within the trust policy at the time of verification. Therefore, securing JWTs is not merely about choosing a signing algorithm: the system must manage the **entire key lifecycle**—from generation, storage, distribution, usage, rotation, and revocation to destruction.

This lesson belongs to the **Security - JSON Web Token (JWT)** topic, **Keys and JWKS** chapter, and applies to authentication/authorization systems in general, independent of programming language and framework.

## 1. Why the Key Lifecycle Determines JWT Trustworthiness

A JWT is typically represented in the form `header.payload.signature`. For a signed JWT (JWS), the signature allows the recipient to detect tampering and verify that the token was signed by the party holding the corresponding key. A signature **does not encrypt** the payload: anyone holding the token can usually Base64url-decode it to read the claims. Protecting payload confidentiality requires another appropriate mechanism (for example, JWE), and cannot rely on signatures alone.

The following scenarios illustrate why keys must be governed across a lifecycle:

- **Secret key compromise:** an attacker can forge signed tokens as long as any system still trusts that key, even if the signature verification source code is correct.
- **Improperly distributed public key:** a verifier may accept a key injected by an attacker, leading it to trust forged tokens.
- **Uncoordinated key change:** unexpired tokens signed with the old key are suddenly rejected; or tokens signed with the new key are not yet recognized by verifiers.
- **Failure to revoke a compromised key:** tokens signed by the compromised key continue to be accepted until the system updates its policy or cache.
- **Retaining old keys for too long:** the attack surface and residual access scope grow unnecessarily.

Core takeaway: the **key lifecycle** and the **token lifecycle** are related, but not identical. A key may sign many tokens; a token may expire before or after the key stops signing. Signature verification is only one step in accepting a JWT—the recipient must still validate claims such as `iss`, `aud`, `exp`, `nbf`, and contextual permissions.

## 2. Keys, JWK, JWKS, and Roles

| Concept | Meaning | Security Notes |
| --- | --- | --- |
| **Symmetric key** | A shared secret used for both signing and verification, typically with the HMAC family (`HS256`, `HS384`, `HS512`). | Every party permitted to verify is simultaneously capable of creating signatures; never publish this secret via a public JWKS. |
| **Asymmetric key** | A private/public key pair; the issuer signs with the private key, and the recipient verifies with the public key. | The private key stays strictly within the signer's trust boundary; the public key may be distributed widely. |
| **JWK (JSON Web Key)** | A representation of a key as a JSON object, containing properties such as `kty`, `kid`, and key parameters. | A JWK can contain secret material; **not every JWK may be published**. |
| **JWKS (JSON Web Key Set)** | A JSON object containing a `keys` array of multiple JWKs; typically used to publish **public keys** for verifiers. | The JWKS URI must come from the issuer's trusted configuration; a JWKS does not self-prove its own origin. |
| **`kid` (Key ID)** | An identifier used to select the key corresponding to a JWT signature. | Only a lookup hint within a trusted key set; not proof of authenticity. |
| **Issuer** | Creates tokens, manages signing keys, and announces verification keys. | Decides when to start and stop signing with each key. |
| **Verifier** | Receives tokens, locates the appropriate key, and validates both the signature and claims. | Must independently control key sources, allowed algorithms, and token policy. |

In multi-service architectures, signing and verification are typically separated by role: an identity service signs with the private key, while multiple APIs verify with public keys fetched via JWKS. This is a practical benefit of asymmetric signatures: APIs do not need to hold a secret capable of minting tokens.

> **Trust boundary:** Key sources must be configured or discovered from a trusted issuer's metadata over a secure channel. Never fetch an arbitrary URL self-declared by a JWT and treat keys at that URL as trustworthy.

## 3. Key Lifecycle State Model

~~~mermaid
flowchart LR
    A["Key Generation"] --> B["Storage and Registration"]
    B --> C["Distribution / Publishing for Verification"]
    C --> D["Active Signing"]
    D --> E["Signing Stopped, Verify-Only"]
    E --> F["Untrusted / Removed from Distribution"]
    F --> G["Secret Material Destruction"]
    D -. "Compromised or suspected" .-> X["Emergency Revocation"]
    E -. "Compromised or suspected" .-> X
    X --> F
~~~

These state names represent a recommended governance model, not mandatory fields in the JWT specification:

| State | Allowed to Create New JWTs? | Can Verifiers Trust Existing JWTs? | Transition Conditions |
| --- | --- | --- | --- |
| **Generated / Registered** | No | No, if verification key has not been distributed | Key is properly generated, protected, and its metadata is registered. |
| **Published / Staged** | No | Can verify signatures with the public key, though token policy still governs acceptance | Recipients are able to fetch/receive the new key. |
| **Active signing** | Yes | Yes, if token and key are valid | Only one or an explicitly controlled set of signing keys per issuer/purpose. |
| **Verify-only** | No | Yes, during the defined transition window | Signing has shifted to a new key, while old tokens remain unexpired. |
| **Revoked / Untrusted** | No | No | Key is compromised, misused, or trust is terminated. |
| **Destroyed** | No | No, except harmless audit records | Secret material has been destroyed per retention and backup policies. |

**Emergency revocation differs from scheduled retirement.** When a key is rotated normally, a verify-only period is usually required so unexpired old tokens continue working. When a private key is compromised, extending the verification period can allow forged tokens to be accepted; therefore, priority must go to untrusting the compromised key, accepting that some valid sessions will require re-authentication.

## 4. Phase 1 — Secure Key Generation

### 4.1. Choosing Key Type and Algorithm

Decisions depend on the trust model, interoperability between issuer and verifier, organizational cryptographic policy, and actual system support.

| JWS Algorithm Family | Key Type | Configuration Example | Considerations |
| --- | --- | --- | --- |
| HMAC | Symmetric secret (`oct`) | `HS256` with a randomly generated secret of sufficient length | Suitable when a single trust domain controls all signers and verifiers; leakage at a verifier compromises the signing secret. |
| RSA PKCS#1 v1.5 | RSA key pair | `RS256`, typically at least 2048-bit RSA per current policy | Broad compatibility; larger key/signature size compared to some alternatives. |
| RSA-PSS | RSA key pair | `PS256` | Ensure all parties support it before switching algorithms. |
| ECDSA | EC key pair | `ES256` with curve P-256 | Compact keys/signatures; requires compliant cryptographic library implementation and nonce handling. |
| EdDSA | OKP key pair | Ed25519, when supported by all parties | Modern design; verify algorithm support and applicable profiles. |

Do not choose an algorithm merely because its name sounds strong. **The issuer and verifier must agree on the allowed algorithm list from trusted configuration**; never switch key types dynamically based on the `alg` header sent in an untrusted token. Never accept `alg: "none"` in flows requiring signed tokens.

### 4.2. Key Generation Principles

1. Use a cryptographically secure pseudorandom number generator (CSPRNG), a vetted cryptographic library, or the key generation capability of an HSM/KMS. Avoid deriving keys from passwords, timestamps, machine IDs, predictable UUIDs, or hand-crafted values.
2. For `HS256`, the secret requires sufficient entropy (typically at least 256 random bits for the corresponding security level); do not use guessable configuration strings as secrets.
3. Generate asymmetric key pairs directly inside an HSM/KMS when policy forbids exporting the private key; grant signing permissions under least privilege.
4. Assign a new key identifier that is **unique within the issuer's scope**, such as a random version ID or an identifier generated through a governance workflow. Avoid reusing a `kid` for different key material.
5. Record metadata **separately from secret material**: owning issuer, signing purpose, permitted algorithm, `kid`, creation time, activation/signing-stop/verification-stop timestamps, version, and approver or approval workflow.
6. Separate keys by purpose and trust boundary where appropriate: test vs. production environments, per issuer, per tenant, or per sensitive token class. Sharing a single key broadly increases the blast radius upon compromise.

**Example:** An organization issues both access tokens and tokens for privileged operations. If security requirements and verifiers differ, two separate key groups can be used. When one group suffers an incident, the other does not automatically lose trust.

## 5. Phase 2 — Key Protection and Usage Access Control

A private key or HMAC secret is a sensitive asset. The goal is to reduce both theft and unauthorized use.

- **Storage:** prefer an HSM, KMS, secrets management system, or encrypted keystore; restrict exporting raw private keys. If an application must hold keys in memory, minimize process privileges and copy lifetime.
- **Authorization:** signers should only have signing access to the specific keys they need. Asymmetric verifiers receive only the public key; never grant private key access merely to simplify integration.
- **Operations:** never place secrets or private keys in repositories, build artifacts, container images, logs, error messages, tickets, or telemetry. Scan for secret leaks and control backups.
- **Access and auditing:** monitor key creation, state transitions, anomalous signing calls, policy changes, and key export/restore/backup operations; protect logs from tampering.
- **Backup and recovery:** decide upfront whether a key may be backed up and who can restore it. Backups holding secret material remain part of the lifecycle: destroying a key only in the primary system is insufficient if restorable copies still exist.
- **Algorithm boundaries:** do not reuse the same key material across multiple independent algorithms, protocols, or purposes without a clearly proven security design.

Using an HSM/KMS reduces private key extraction risk but **does not eliminate** all risk: an account or service authorized to invoke signing operations can still be abused. Therefore, restrict permissions, monitor usage, and maintain key revocation capability.

## 6. Phase 3 — Key Distribution and JWKS

### 6.1. Two Distribution Models

**Symmetric signing:** the issuer and verifier must receive the same secret over a dedicated secure channel, such as a secrets management system and access-control mechanism. **Never expose `oct` keys in a public JWKS.** If the secret must be provisioned to multiple parties outside a shared trust domain, consider switching to asymmetric signatures.

**Asymmetric signing:** the issuer retains the private key and publishes the public key via controlled configuration or a JWKS endpoint over HTTPS. Issuer metadata may advertise a `jwks_uri`; the verifier must authenticate the issuer and metadata source before trusting that address.

### 6.2. Example of a Public JWKS

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-2026-a",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_RSA_MODULUS>",
      "e": "AQAB"
    },
    {
      "kty": "RSA",
      "kid": "signing-2026-b",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_NEW_RSA_MODULUS>",
      "e": "AQAB"
    }
  ]
}
~~~

This is **structural illustration data**, not real public keys usable for verification. In a JWK:

- `kty` describes the key type (`RSA`, `EC`, `OKP`, `oct`); parameters such as `n`/`e` for RSA or `crv`/`x`/`y` for EC depend on `kty`.
- `kid` helps identify the key used in a signing batch. A JWKS can contain both an older public key in its verify-only phase and a newly pre-published public key.
- `use: "sig"` indicates signature purpose; `key_ops`, if present, must also match allowed operations. `alg` can help describe the intended algorithm, but **does not replace** the verifier's allowlist configuration.
- For RSA JWKs, private parameters such as `d`, `p`, `q`; for EC/OKP, `d`; and for symmetric keys, `k` must never appear in a public JWKS.

A JWKS **does not contain a list of currently active JWTs**, does not revoke tokens by itself, and is not inherently a certificate guaranteeing key trustworthiness. Trust comes from issuer configuration, transport security, and verification policy.

### 6.3. Controls on JWKS Publishers and Consumers

**The issuer / JWKS provider** must:

- Serve JWKS over HTTPS with valid certificates; enforce change control over content and endpoints.
- Support multiple concurrent public keys for zero-downtime key rotation.
- Publish the new key before starting to sign with it; retain the old key long enough for existing valid tokens, except during emergency revocation.
- Configure appropriate caching (`Cache-Control`, `ETag` where possible), monitor availability, and alert on JWKS errors or unexpected changes.
- Ensure no secret key material, administrative metadata, or keys belonging to other environments or issuers are accidentally published.

**The verifier / JWKS consumer** must:

1. Bind a trusted issuer configuration to the exact metadata/JWKS URI; never trust an arbitrary `jku` or `x5u` address embedded in a JWT header, as this enables key-source substitution or SSRF.
2. Parse the header to extract `alg` and `kid` **only for selecting the candidate key**, without treating the header or payload as authenticated data yet.
3. Look up `kid` strictly within the corresponding issuer's key set, verifying `kty`, key usage, algorithm, and configured constraints; reject ambiguous/duplicate `kid` values or mismatches.
4. Verify the signature with a trusted library, then validate `iss`, `aud`, `exp`, `nbf`, business conditions, and token type. The `alg` header cannot force the verifier to accept an algorithm outside its allowlist.
5. Use a cache with a bounded TTL/size limit and refresh mechanism. When encountering an unknown `kid`, refresh the JWKS under a **rate-limited** policy so every unknown token does not trigger a network request. Failures to fetch JWKS must follow an appropriate fail-closed policy; never fall back to skipping signature verification.

Note: Never take an RSA public key and use it as an HMAC secret simply because an attacker sets `HS256` in the header. This is a form of **algorithm/key confusion** that verification design must prevent.

## 7. Phase 4 — Signing and Verifying with the Active Key

When issuing a JWT, the issuer selects the **active signing key** and algorithm from trusted configuration, constructs a header with the matching `alg`/`kid`, populates the required payload claims, and signs. Signing must enforce token expiration and issuance timestamps; overly long-lived tokens make key rotation harder.

A conceptual verification flow on the verifier side:

~~~text
receive jwt
  -> read header as UNTRUSTED
  -> select trusted issuer/JWKS from configuration and token context
  -> reject disallowed alg; look up kid within issuer scope
  -> check key type, purpose, and algorithm constraints
  -> verify signature with permitted public key / secret
  -> validate iss, aud, exp, nbf, token type, and authorization policy
  -> accept only if ALL checks PASS
~~~

Specifically, in multi-issuer or multi-tenant systems, reading `iss` from the payload prior to verification may only serve to **look up an entry in a preconfigured issuer list**—it must never dynamically grant trust to a new issuer or an unlisted JWKS.

A cryptographically valid JWT is no guarantee of authorization for an action. The system must still validate the expected audience, token type, scopes/roles, account status, and policy-defined time limits.

## 8. Phase 5 — Planned Key Rotation

**Rotation** introduces a new key and retires the old one with a transition period so the system can continue verifying valid tokens. Do not wait for a key compromise to build this process.

### 8.1. Asymmetric Key Rotation Sequence

1. **Generate key B** through a secure process; register metadata and assign `kid=B` along with its activation time.
2. **Publish public key B in the JWKS** alongside active public key A; private key B remains protected.
3. **Wait for verifiers to refresh their caches.** Base the wait on actual cache TTL, deployment propagation delay, and consumer readiness; verify they can resolve B properly.
4. **Switch the issuer to sign with B** and stop signing with A. New tokens carry `kid=B`; A transitions to verify-only.
5. **Keep public key A in the JWKS** until all valid tokens signed with A have passed their acceptance window (plus allowed clock skew and required operational buffer).
6. **Remove A from the JWKS / trusted key set**, handle caches, revoke signing permissions for A, and destroy private key A along with all applicable copies/backups per policy.

~~~mermaid
sequenceDiagram
    participant I as Issuer
    participant J as JWKS
    participant V as Verifier
    I->>J: Publish public key B (A + B)
    V->>J: Refresh cache, receive A + B
    I->>I: Switch signing from A to B
    I->>V: New JWT with kid B
    V->>V: Verify valid tokens signed by A or B
    I->>J: After transition window, remove A
    V->>J: Refresh cache, only B remains
~~~

### 8.2. Calculating the Old-Key Retention Window

Suppose:

- `T_stop`: the time when the issuer **actually stops signing** with key A;
- `L_max`: the maximum lifetime of a token signed with A from issuance;
- `S`: the allowed clock skew during verification;
- `B`: a justified operational buffer (for example, synchronization or distribution delay per policy).

A reference point for **ceasing acceptance of key A during normal rotation** is:

~~~text
T_retire >= T_stop + L_max + S + B
~~~

This formula holds only when the system strictly enforces `L_max`, no hidden issuer continues signing with A, and there are no exceptions such as long-lived tokens, offline jobs, or differing token acceptance policies. If verifiers hold long JWKS caches, cache refresh and untrust timing must be designed consistently. Never use this formula to delay revoking a compromised key.

**Concrete example:** the issuer stops signing with A at 10:00, access tokens have a maximum lifetime of 15 minutes, allowed clock skew is 1 minute, and an operational buffer of 4 minutes is added. Absent special exceptions, the planned removal time for A is from 10:20 onward. Prior to 10:00, public key B must be published early enough for verifiers to fetch it.

### 8.3. Rotation with HMAC

There is no public key to publish. The issuer and **every authorized verifier** must receive secret B over a secure channel before use; during the transition period, verifiers may retain both secrets A and B mapped securely by `kid`. Once tokens signed with A expire, delete secret A from active use, backups, and provisioning stores per policy.

This is why symmetric key rotation is more complex across multiple services or organizations: every verifier holds a secret capable of signing. If you cannot thoroughly control all secret holders, re-evaluate the architecture.

### 8.4. Rotation Cadence Is a Policy Decision

There is no fixed number of days suitable for every system. Determine the schedule based on sensitivity, compromise risk, regulatory or internal requirements, automation maturity, number of verifiers, and token lifetimes. Perform rotations periodically and **rehearse emergency revocation**; shortening token lifetimes reduces the transition window, but does not replace rotation.

## 9. Phase 6 — Emergency Revocation on Compromised or Suspected Keys

A dedicated procedure is required when a private key or secret is leaked, signing access is hijacked, a JWKS is tampered with, or forged tokens are evidenced. This is a security incident, not a routine rotation.

**Recommended response sequence:**

1. **Contain:** identify the affected `kid`, issuer, environment, token types, and systems; preserve evidence and audit logs.
2. **Stop further signing:** revoke access to the suspected key, disable signing operations, and isolate compromised accounts or services; generate a replacement key in a trusted environment.
3. **Untrust the compromised key at verifiers:** remove the public key/secret from the trusted set, push updates to consumers, and actively refresh or invalidate caches via operational controls. Where necessary, reject all tokens signed with that `kid`, including tokens with unexpired `exp`.
4. **Recover safely:** distribute the new key, resume token issuance, trigger session invalidation/re-authentication or necessary remediation; monitor verification errors and signs of re-exploitation.
5. **Investigate and prevent:** determine the leak vector, rotate related credentials, handle replicas and backups, and harden access controls, monitoring, and deployment processes.

**Removing a key from a JWKS does not guarantee immediate revocation.** A verifier may still hold the old key in cache, rely on local configuration, or operate without network connectivity. The response plan must account for emergency signaling, forced cache refreshes, key denylists, or temporarily rejecting traffic until all critical consumers have updated.

Invalidating signatures by `kid` generally affects **all** tokens using that key. To revoke an individual token or session, other mechanisms are required—such as short-lived tokens, a `jti`/session denylist, or server-side state checks. A JWKS alone cannot revoke individual JWTs.

## 10. Phase 7 — Key Retirement and Destruction

**Retire** means ending a key's operational role according to policy, whereas **destroy** means disposing of secret material so it can no longer be used. These steps should be recorded independently:

- Confirm all issuers have stopped signing with the old key, all required verifiers no longer trust it, and associated tokens are no longer permitted for use.
- Delete signing permissions, secrets, or private keys from KMS/HSM and deployment stores; handle secret versions, cross-region replicas, standby devices, and backups per approved policy.
- Update JWKS, configuration files, key registries, caches, and operational documentation; ensure the same `kid` never inadvertently points to a different key.
- Retain non-secret audit records: `kid`, purpose, algorithm, creation/activation/signing-stop/untrust/destruction timestamps, reason, and approving authority.
- Verify nothing continues issuing or accepting tokens with the retired key. For systems supporting long-term archival verification, design a **separate** evidence-retention and historical-verification policy rather than keeping keys active indefinitely.

Once a key is untrusted, **do not conflate retaining a public key for archival records with continuing to accept its signatures in live authentication flows**. Those two purposes have distinct boundaries and policies.

## 11. End-to-End Example: Zero-Downtime Key Rotation

A system has a token issuer `auth.example.test` and two verifying APIs using JWKS. Initially, the issuer signs with key `K1`; each JWT carries `kid=K1` and `exp` up to 10 minutes.

| Time | Issuer | JWKS | Verifying APIs |
| --- | --- | --- | --- |
| Before T0 | Signs with `K1` | Publishes public `K1` | Trust `K1`. |
| T0 | Generates `K2`, not yet used for signing | Publishes public `K1` + `K2` | Refresh cache to learn `K2`. |
| T1 | Begins signing with `K2`; stops `K1` | Retains `K1` + `K2` | Verify valid tokens from both keys. |
| T2, after validity window | Signs only with `K2` | Removes public `K1` | No longer accept tokens signed with `K1`. |
| T3 | Revokes signing access and destroys private `K1` | Only `K2` remains | Record verification checks complete. |

If the second API still caches a JWKS containing only `K1` at T1, new tokens with `kid=K2` will be rejected. The solution is to **pre-publish** `K2` and confirm distribution before activation—never tell the API to skip signature checks when a key is missing.

Conversely, if `K1` is compromised at T1, the system must switch to the **emergency revocation** procedure rather than continuing to accept `K1` merely to avoid invalidating user sessions.

## 12. Common Implementation Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Embedding private keys/HMAC secrets in source code or deployment images | Keys can leak via repositories, build artifacts, or copies. | Use KMS/HSM/secrets managers, access control, and secret scanning. |
| Exposing a JWK with secret fields or `kty=oct` | Anyone reading the JWKS can forge signatures. | Export strictly public-key material; validate schema before publishing. |
| Trusting `jku`/`x5u` in a JWT without restriction | Attackers point to their own key servers; SSRF risk. | Pin trusted issuers/JWKS, allowlist sources, never fetch arbitrary URLs from tokens. |
| Accepting `alg` from header without an allowlist | Algorithm confusion; potential verification bypass. | Bind algorithm + key type + issuer at the verifier. |
| Switching signing key before the new public key is received | New tokens fail verification on verifiers with stale caches. | Pre-publish, measure cache propagation, and test before activation. |
| Removing the old key too early | Valid tokens are rejected en masse. | Compute the window from signing stop time and max TTL. |
| Keeping old keys in JWKS forever | Increases trusted key count and operational risk. | Enforce explicit untrust dates and audited cleanup. |
| Reloading JWKS on every unknown `kid` | Creates load or DoS against the JWKS endpoint. | Rate-limit refreshes, cache, apply backoff, and monitor. |
| Only deleting the public key from JWKS on compromise | Caches may keep accepting forged tokens. | Maintain playbooks for forced refresh and emergency `kid` blocking. |
| Checking signature only while ignoring `iss`/`aud`/`exp` | Tokens from wrong audiences or contexts are still accepted. | Validate all required claims and application policy. |

## 13. Operational Checklist

**Before putting a key into service**

- [ ] Key is generated from a cryptographic random source with policy-compliant size and algorithm.
- [ ] Private key or HMAC secret is protected; signing permissions are scoped and audited.
- [ ] `kid` is unique within the issuer's scope; purpose and validity timestamps are recorded.
- [ ] Public JWKS contains only public keys; verifiers have trusted issuer, algorithm, and key source configured.
- [ ] Tests cover valid tokens, invalid signatures, wrong `kid`, wrong issuer, wrong audience, and expired tokens.

**During rotation**

- [ ] New public key is published and verifiers are confirmed able to update before switching the signing key.
- [ ] Old key stops signing on schedule and remains verify-only strictly within the allowed window.
- [ ] Token counts per `kid`, verification errors, JWKS errors, cache freshness, and signing anomalies are monitored.
- [ ] Old key is untrusted and destroyed on schedule; completion evidence is archived.

**During an incident**

- [ ] Means exist to disable signing access, block keys, and force verifier cache refreshes urgently.
- [ ] Handling is defined for tokens signed by the suspected compromised key, including unexpired tokens.
- [ ] Plans exist for session recovery, stakeholder notification, and forensic investigation.

## 14. Clarifying Commonly Confused Decisions

**Is changing `kid` the same as rotating a key?** No. `kid` is merely an identifier. True rotation requires **new key material** along with distribution, cutover, and untrusting transitions. Renaming the key ID in the header does not reduce risk when the underlying secret is leaked.

**If JWTs have a short `exp`, can we skip rotation?** No. Short TTLs limit valid token age; a stolen private key or secret can still mint fresh tokens until blocked. The two controls address different risks.

**If an old public key remains in the JWKS, is the issuer still signing with the old private key?** No. During the verify-only phase, only the old public key remains distributed to verify previously signed tokens; the issuer has already stopped signing new tokens with the corresponding private key.

**Is the JWKS what decides whether a token grants access?** No. The JWKS supports signature verification. Issuer, audience, time bounds, token type, permission scopes, and session or subject state must still be validated separately.

**Can JWKS fetch errors be bypassed for high availability?** Never skip signature verification. You may continue using a previously cached key set **that remains within trust policy and has not been revoked** under a strict staleness limit; when no trusted key is available, the corresponding token must be rejected.

## 15. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK and JWKS formats.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): representation and verification of JWT signatures.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): algorithm identifiers and key parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): risks such as algorithm confusion, algorithm governance, and secure verification rules.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): using OKP/EdDSA keys in the JOSE ecosystem.

**Guiding principle:** sign only with permitted and secure keys; verify only with keys from trusted sources; execute rotations with a calculated transition window; and upon loss of trust, revoke keys via emergency policy rather than waiting for JWTs to expire.
