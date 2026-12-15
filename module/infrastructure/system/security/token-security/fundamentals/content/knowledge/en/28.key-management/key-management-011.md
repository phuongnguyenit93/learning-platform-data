# Authorizing private key usage

Suppose an e-commerce system uses JWT access tokens signed by an **authorization server (AS)** with an RSA private key. **Orders API** and **Billing API** only need to verify tokens with the public key. Yet the deployment team puts the private key into a shared environment variable across all microservices "to deploy quickly." A remote code execution vulnerability in Orders API can escalate into a **forged token issuance incident**: an attacker steals the private key and mints JWTs with `sub=admin`, `scope=payments.refund`, or arbitrary `aud`. Every resource server still trusting the matching public key may accept those signatures unless appropriate restrictions prevent it.

After the incident, the team migrates the key to **KMS/HSM**, stopping plaintext private key exports to applications. That is a major step forward, yet if every service still has permission to call `Sign` on **the AS's key**, one compromised service can still ask KMS to sign unauthorized messages or JWTs. **Non-exportable keys** and **non-abusable signing privileges** are two distinct protection goals.

**Authorizing private key usage** means designing controls that restrict **who can use which key, for what operation, under which identity and context, under which policy, and at what time**, while separating key usage permissions from viewing, exporting, policy administration, and lifecycle management. This topic is critical for JWT/JWS signing keys, OAuth client authentication keys, mTLS private keys, DPoP keys, and encryption/wrapping keys in token-processing systems.

This lesson belongs to the **Key management** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The module covers trust models and lifecycles of JWTs, opaque access tokens, refresh tokens, OAuth 2.0/OIDC, claims, scopes, audiences, storage, issuance, verification, revocation, and defense against token theft or replay. The scope here is **authorizing access to and use of private keys**, spanning cryptography, identity systems, APIs, and operations. No additional special notes apply.

**Learning objectives**

- Distinguish **private keys, public keys, key references, key versions, KMS caller credentials**, and the permissions applicable to each.
- Explain why **use/sign/decrypt/unwrap**, **read/export**, **create/rotate/disable/delete**, **policy administration**, and **audit access** are distinct permissions.
- Design **least privilege, separation of duties, workload identity, and tenant/environment isolation** for private keys.
- Understand the role of **KMS/HSM/non-exportable keys** and their limits when an application holds arbitrary signing rights.
- Prevent **confused deputy / signing oracle** attacks in JWT signing services by enforcing issuer, audience, scope, subject, token type, algorithm, and purpose controls.
- Distinguish **AS access-token signing private keys** from **OAuth client**, **DPoP**, and **mTLS** private keys.
- Organize key lifecycles, `kid`/JWKS, cryptoperiods, rotation, and key-compromise response.
- Implement Java-style pseudocode, auditing, monitoring, policy-as-code, and negative tests for private-key permissions.

## 1. Core problem: protecting the "key" vs protecting "permission to use the key"

A private key inside KMS/HSM is typically designed never to leave the protected boundary as plaintext. Even so, every application allowed to request operations with that key must be treated as an **entity capable of exercising cryptographic authority**, even without seeing private key bytes.

| State | What can an attacker do? | What remains unprotected |
| --- | --- | --- |
| Holds plaintext private key | Sign/decrypt per algorithm, copy, and use outside the system | Security depends almost entirely on keeping key bytes secret |
| Cannot export key, holds unbounded `Sign` permission | Ask the service/KMS to sign arbitrary messages using the key | **What content may be signed** is unconstrained |
| Holds `Sign` on right key, app enforces strict policy | Can only sign through permitted flows unless policy/identity/integration is bypassed | Must still protect identity, policy engine, logging, and key lifecycle |
| Holds only public key | Can verify signatures, generally cannot sign as key owner | Must still validate issuer, audience, type, time, and API permissions |
| Lacks `Sign` but can modify key policy | Can grant themselves permission unless governance blocks it | Must separate policy administration and enforce change approvals |

**Core principle:** *non-exportable keys* reduce **key exfiltration** risk, but do not stop **authorized-operation abuse** when a permitted principal or service is compromised.

### 1.1. Two control layers required

- **Key access control:** KMS/HSM/IAM verifies service identity, key reference, operation, policy/conditions, and key state.
- **Application authorization:** the signing service/AS verifies **why** signing is requested, **which token type**, which subject/client/grant/scope/audience is authorized, and what claims are emitted.

KMS typically sees only a signing request for an algorithm and key; it **does not know** that a JWT carrying `payments.refund` may only be issued to an admin who completed step-up MFA, unless the product and application explicitly build a policy enforcement layer for that check.

### 1.2. Ability to verify does not mean ability to sign

With **asymmetric JWS**, the AS holds the private signing key while RSs hold the public verification key. A resource server only needs:

1. A trusted issuer/JWKS and matching public key.
2. The proper signature algorithm/profile.
3. Verification of signature, `iss`, `aud`, `typ`, `exp`, and required claims.
4. Scope and object-level authorization checks.

There is no normal justification for giving the AS's private signing key to an RS merely so the RS can verify JWTs.

## 2. A private key is a cryptographic asset; key permission is an operational engineering entitlement

An asymmetric keypair involves:

- **Private key:** kept secret; used for signing or decryption/key establishment **depending on algorithm and key usage**.
- **Public key:** verifies signatures or performs public-key operations; distributable via JWKS/certificates.
- **Key reference / key ID:** an internal pointer for calling KMS/HSM, never private key bytes.
- **Key version:** distinguishes key material across rotations; semantics vary by provider.
- **Key policy / IAM:** specifies principals, actions, conditions, and governance rules.
- **Workload credential:** how a service authenticates to KMS; it is **not** the AS private key and must be protected separately.

### 2.1. Not every private key serves the same purpose

| Private key type | Holder | Task | Must NOT be confused with |
| --- | --- | --- | --- |
| AS JWT signing key | Authorization server / signing boundary | Sign access tokens / ID tokens per profile | RS verification authority |
| OAuth client `private_key_jwt` key | Confidential client | Sign client assertions sent to AS | AS key that mints access tokens |
| mTLS client private key | OAuth client / workload | Prove certificate possession during TLS handshake | AS JWT signing key |
| DPoP private key | OAuth client / key holder | Sign per-HTTP-request DPoP proofs | Bearer tokens or access token `jti` |
| HSM admin / authentication key | Key infrastructure admins | HSM authentication/administration per design | Production token signing key |
| Asymmetric decryption key | Backend or KMS service | Decrypt / unwrap per key usage | JWT signing key lacking decrypt permission |

Separate **purpose**, **owner**, **principal**, and **cryptographic usage** per key. That a key supports multiple primitives in an implementation **does not mean you should reuse it across purposes**.

## 3. Threat model: who tries to abuse a private key?

Attackers who "read PEM files" are not the only concern. Adversaries and failure modes include:

1. **External attackers** exploiting RCE/SSRF in a microservice granted KMS access.
2. **Insiders** holding IAM/KMS admin rights without token-issuance authority.
3. **Build/CI compromises** injecting signing code or harvesting deployment credentials.
4. **Compromised workload identities** abused to invoke `Sign` directly.
5. **Cross-tenant abuse:** a Tenant A service signing data or tokens for Tenant B.
6. **Confused deputy:** a legitimate signing service tricked by an API caller into signing over-privileged JWT claims.
7. **Key lifecycle misuse:** disabling/deleting active keys or swapping JWKS to break availability or trust.
8. **Audit tampering:** an actor with signing rights erasing records of signing requests.

### 3.1. Assets to protect

| Asset | If compromised | Protection priority |
| --- | --- | --- |
| Private signing key | Forged access/ID tokens | Non-exportability, least privilege, secure signing workflow |
| KMS `Sign` authorization | Forged signatures without key exfiltration | Narrow workload identities, purpose-bound signing service |
| Key policy administration | Self-granting `Sign`, disabling/deleting keys, altering access | Separation of duties, approvals, auditing |
| JWKS / issuer metadata | Trust/key injection or availability attack | Trusted publishing pipeline, TLS, change review |
| Audit / signing event trail | Investigators lose visibility into who signed what | Durable protected logs, integrity/access controls |
| OAuth token issuance policy | Tokens issued with wrong scope/audience/subject | Validated grant/actor checks, explicit claims policy |

### 3.2. Security boundaries to state clearly

Even if a service holds strictly `Sign`, an attacker compromising that service **can still sign within its permitted boundary**. Containing blast radius requires **purpose-specific keys**, issuer/resource isolation, quotas, anomaly detection, rate limits, policy checks, and credential revocation during incidents.

## 4. Permission matrix: use, export, manage, and audit

A sound permission model never bundles every operation into "key admin."

| Permission | Illustrative activity | Typical principal | Risk if over-granted |
| --- | --- | --- | --- |
| `Sign` | Sign JWS or client assertion | Dedicated AS signer / client workload | Signing oracle, token forgery |
| `Verify` or read public key | Verify signatures | Resource server, verifier | Trust confusion if public key source is wrong |
| `Decrypt` / `UnwrapKey` | Decrypt / unwrap keys | Authorized decrypting workload | Plaintext/DEK disclosure from ciphertext |
| `Encrypt` / `WrapKey` | Encrypt / wrap keys | Authorized producer | Keys misused across wrong contexts/audiences |
| `GetPublicKey` / `DescribeKey` | Fetch metadata / public key | Verifiers, operators | Metadata leakage; aids enumeration if unbounded |
| `ExportPrivateKey` | Export raw key material if key type permits | Usually **no one** for prod signing keys | Key leaves boundary; uncontrolled copies |
| `CreateKey` / `ImportKeyMaterial` | Provision / import keys | Key provisioning pipeline | Untrusted key origins or key injection |
| `RotateKey` / `UpdateAlias` | Switch active key version | Approved key operator | JWT verification outages, key substitution |
| `DisableKey` / `ScheduleDeletion` | Suspend usage or schedule deletion | SecOps / key custodian | Token issuance or verification disruption |
| `UpdateKeyPolicy` / `GrantAccess` | Alter KMS/IAM permissions | Security governance | Privilege escalation, self-granting `Sign` |
| `ReadAudit` / `ExportAudit` | Investigate key usage | Auditors / SecOps | User metadata exposure, tampering |

Exact action names depend on provider; this is a **permission taxonomy**, not a copy-paste IAM policy across all KMS products.

### 4.1. Permission to use does not imply permission to read the key

A service can call `Sign(key_ref, digest/message)` **without ever receiving private key bytes**. For asymmetric JWT signing, this design is far safer than placing private keys in configs or environment variables.

### 4.2. "Read access" must separate metadata/public keys from private keys

Fetching a `publicKey` from JWKS is not reading a private key. **`DescribeKey`** reveals metadata and key usage, and should never automatically grant `Sign`, `Decrypt`, or export rights.

### 4.3. "Manage policy" can be stronger than `Sign`

An account barred from signing directly yet allowed to `GrantSign` to itself actually holds **an escalation path to signing**. Reviews must inspect **effective privileges**, including policy edits, role assumption, service impersonation, code deployments, and KMS alias changes.

## 5. Least privilege: identity x key x action x context x time

A solid authorization rule answers:

> Which authenticated principal may perform which action on which specific key, from which trusted workload/context, at what time, and under what business conditions?

Conceptual model:

```text
KMS_authorize =
    verified_principal
    AND permission(action = Sign)
    AND matching_key_resource
    AND allowed_key_state_and_usage
    AND trusted_context_conditions

AS_issue_token =
    verified_issuance_actor_or_grant
    AND permitted_client_and_subject
    AND allowed_issuer_and_audience
    AND granted_scope_and_token_type
    AND signing_key_selection_policy
```

**Both predicates must hold** to issue an authorized token. If only KMS checks pass, the AS could still sign tokens with caller-chosen `scope` or `sub`.

### 5.1. Granularity when granting permissions

- **Key:** target exact key ARN/resource ID/identifier rather than project-wide wildcards whenever possible.
- **Operation:** grant `Sign` on signing keys; omit `Decrypt`, `Export`, and `Delete`.
- **Principal:** one distinct workload identity per service and environment; never share credentials across apps.
- **Context:** issuer, environment, zone, service account, trusted network/origin, and tags as supported by the provider.
- **Time:** short-lived workload credentials, temporary grants, and periodic recertification.
- **Business context:** claims, subjects, and audiences validated by the AS signing service, without expecting KMS to parse OAuth policies.

### 5.2. Deny by default and forbid self-granting

Missing permission must result in **denial**. Avoid wildcard policies or letting owners edit their own grants without approval. Any KMS deny must also resist bypass routes: assuming privileged roles, deploying arbitrary code into the signer, editing policy-as-code repos, swapping aliases, or altering issuer config.

## 6. Role separation: signer, key custodian, security reviewer, auditor

| Role | Permitted | Must NOT hold simultaneously |
| --- | --- | --- |
| **Token signing workload** | Request `Sign` on specific key for exact use case | Read/export private key, alter key policy |
| **Key provisioning operator** | Create keys/aliases under change approval | Mint production JWTs unilaterally |
| **Security policy administrator** | Review/enforce IAM conditions and policies | Directly use private keys to mint tokens |
| **Release/deployment operator** | Deploy approved signer builds | Bypass review to alter token claims policies |
| **Auditor** | Read scoped audit events | Sign tokens, modify or delete audit logs |
| **Incident responder** | Revoke principals / disable keys per runbook | Permanent unlogged break-glass rights |

### 6.1. Separation of duties goes beyond the UI console

If one person can merge signer code, deploy unreviewed, administer IAM, and purge audits, labeling them "role: observer" in a console creates no real boundary. Inspect **CI/CD permissions, IAM role assumption, KMS key policies, service account impersonation, and audit permissions**.

### 6.2. Dual control / four-eyes principle

High-impact changes—granting `Sign` to a new principal, switching production issuer keys, disabling signers, or exceptional key exports—warrant **two-person approval**, MFA/step-up auth, ticket/change IDs, time bounds, and a rollback plan per risk policy.

Not every individual JWT HTTP signing request requires two humans to approve; dual control guards **sensitive permission changes and key lifecycle operations**, while automated token issuance runs inside strict policy guardrails.

## 7. Reference architecture: only a dedicated signer may use the AS private key

```mermaid
flowchart LR
    USER[User / OAuth client] --> AS[Authorization server]
    AS --> POL[Grant + issuer/aud/scope policy]
    POL --> SIGN[Dedicated token signing service]
    SIGN --> IAM[Workload identity + IAM allow Sign]
    IAM --> KMS[KMS/HSM non-exportable private key]
    KMS --> SIG[JWS signature]
    SIG --> AS
    AS --> TOKEN[Signed JWT access token]
    TOKEN --> RS[Resource server]
    PUB[Trusted JWKS publishing] --> RS
    KMS --> PUB
    SIGN --> AUD[Protected audit/metrics]
    KMS --> AUD
```

This diagram shows a **responsibility model**, not a specific KMS API protocol. Some AS implementations call KMS directly rather than routing through a separate signing service. What stays constant:

1. **Only the signer workload** holds rights to invoke the private signing key.
2. **KMS/HSM** guards the private key and enforces operation-level permissions.
3. **AS/signing policy** validates token claims and issuance authorization.
4. **RSs** hold only trusted public keys/JWKS to verify, never `Sign`.
5. **Auditing** tracks key usage, policy edits, and suspicious signing without recording raw private keys or raw bearer tokens.

### 7.1. Why give the signing service its own boundary?

If every backend service holds signing permissions, a bug in a low-sensitivity service becomes an issuer-wide compromise. Centralizing signing shrinks the count of principals holding `Sign` and establishes one chokepoint for policy, rate limits, auditing, algorithms, and token types.

**Centralizing does not mean trusting every caller:** the signing service must authenticate and authorize requests, never blindly signing arbitrary JSON payloads.

### 7.2. Never give the AS signing key to an API Gateway "for faster verification"

Gateways only need verification keys or introspection. If a gateway holds `Sign`, an RCE at the gateway undermines every resource server trusting the issuer. Rely on **public-key verification** wherever the profile allows.

## 8. Workload identity: who is calling KMS?

Every KMS call runs under a **principal**: service account, federated workload identity, VM identity, or environment IAM role. **Avoid long-lived shared API keys/KMS credentials** across services whenever possible.

### 8.1. Workload identities require sharp boundaries

```text
prod-token-signer  -> Sign on prod-AS-access-token-key
staging-signer     -> Sign on staging-only-key
orders-resource    -> Verify/public-key only
billing-resource   -> Verify/public-key only
key-rotation-job   -> Create/Rotate/Alias subject to approval
audit-reader       -> Read scoped key-use/audit logs only
```

This is an **illustrative role layout**, not cloud provider IAM syntax. Exact principal names and permissions vary by cloud/KMS/HSM.

### 8.2. Workload federation and short-lived credentials

Whenever available, prefer **short-lived service credentials** issued via workload identity federation over embedding static cloud secrets in ConfigMaps or long-lived environment variables. Enforce tight trust bindings (workload token subject, issuer, audience, cluster/service identity, repository/build constraints).

**An OIDC token used to authenticate a workload to the cloud is NOT an OAuth access token for Orders API**; keep their audiences and token types strictly separate.

### 8.3. Defend against impersonation and deployment escalation

Even without direct `kms.sign`, an attacker able to **deploy code into the signer pod** or **assume the signer's service identity** can indirectly call `Sign`. Permission reviews must therefore inspect:

- Who can modify deployments, CI variables, or container images?
- Who can exec commands inside signer pods or VMs?
- Who can schedule jobs under the signer's service account?
- Who can mint or federate credentials for the signer identity?
- Who can update key policies, aliases, or key grants?

**Effective access != only entries directly attached to a principal in one IAM policy.**

## 9. KMS/HSM: what non-exportability prevents and what it leaves open

A key marked **non-exportable** and generated inside KMS/HSM blocks normal API extraction of private key bytes. That lowers key exfiltration risk and provides key-operation audit trails. Still:

- Any principal holding `Sign` can exercise the private key via API.
- Anyone able to edit policies can grant `Sign` to another principal.
- Applications can sign wrong messages if key-use authorization ignores claims.
- KMS APIs sign **digests** or **raw messages** per algorithm/provider without understanding JWS profiles natively.
- It does not prove tokens satisfy `aud`, `scope`, `exp`, or `typ`.
- It does not replace key rotation, monitoring, compromise response, or business authorization.

### 9.1. Key material custody and key-use authority are two axes

| Key storage approach | Key material access | Key usage authority | Assessment |
| --- | --- | --- | --- |
| PEM in env across many services | Private key readable and copyable | Every service can sign locally | Massive blast radius |
| PEM in secret manager for single signer | Signer loads key material into RAM | Limited to signer by secret ACL | Better, still carries exfiltration risk |
| Non-exportable KMS; signer has `Sign` | Service never reads private bytes | Bounded by IAM/KMS policy | Cuts key theft; must still block signing oracles |
| HSM with app policy + strict role separation | Restricted key custody | Signs strictly along approved workflows | Reduces both exfiltration and misuse; app hardening still vital |

### 9.2. An HSM is not a business authorization engine

An HSM validates user/partition/key permissions and executes cryptographic primitives, yet **typically knows nothing** about whether customer ABC consented to `payments.refund`. The AS must make business decisions before—or inside—a trusted signing policy boundary.

## 10. Signing oracle / confused deputy: the risk even when keys cannot be exported

Suppose an automated signer exposes:

```http
POST /internal/sign-jwt HTTP/1.1
Authorization: Bearer <service-credential>
Content-Type: application/json

{"iss":"https://login.example.com",
 "sub":"admin",
 "aud":"https://api.example.com/refunds",
 "scope":"refunds.approve",
 "exp":1795000999}
```

If requests from **any authenticated internal service** get signed blindly, callers can specify over-privileged claims. KMS dutifully signs with the real key, turning the application into a **JWT minting oracle**.

### 10.1. Enforce policy prior to signing

The signer should not accept "arbitrary claims to sign" from arbitrary callers. Instead it accepts structured intent:

```text
issue_access_token(
    verified_grant_reference,
    client_identity,
    target_resource,
    requested_scope_subset
)
```

Then **the AS** verifies grant/token issuance state, constructs claims from authoritative sources, and sends the protected JWS signing input to KMS.

### 10.2. Bind callers to allowed token purposes

| Caller | Permitted action | Forbidden action |
| --- | --- | --- |
| AS authorization-code handler | Sign AT once code/PKCE/client/grant verified | Mint AT for arbitrary subject/audience |
| AS client-credentials handler | Sign service AT per registered client/scope/resource | Mint arbitrary user-impersonation tokens |
| OIDC ID-token handler | Sign ID token for RP/audience after auth event | Mint OAuth AT with client audience instead of RS |
| Orders API | **Never signs** AS ATs | Convert caller-supplied payloads into JWTs |
| Admin console | Submit revoke/grant requests per role; never call `Sign` directly | Mint `admin` tokens via a "debug" button |

### 10.3. Block bypasses via raw KMS credentials

If a signing service enforces strict claims validation while another caller also holds direct `kms.sign` on the same key, that caller can **bypass the service**. Grant key-use rights exclusively to the signer; all callers go through the **business/authorization API boundary**. Verify **every direct and indirect path** to key usage.

## 11. Separating keys by issuer, environment, tenant, and token purpose

When multiple systems share a single private key, a breach in one undermines every verifier trusting the matching public key. **Key separation** contains **blast radius**.

| Dimension | Recommended risk-based separation | Verification condition |
| --- | --- | --- |
| **Production vs staging/dev** | Separate keys, IAM principals, issuers/JWKS, and trust configs | Prod RS rejects staging keys and issuers |
| **AS access token vs OIDC ID token** | Separate signing keys by purpose when supported/needed by risk | Even if shared, enforce `typ`/audience/token checks |
| **Issuer A vs Issuer B** | Separate key owners and trust namespaces | RS never trusts another issuer solely due to matching key IDs |
| **Tenant A vs Tenant B** | Separate signing keys/permissions or strict tenant-bound issuance/trust rules | Tenant A cannot mint claims for Tenant B |
| **Client assertions vs AS ATs** | Separate custody between client and AS | Client keys hold zero authority to mint ATs |
| **DPoP/mTLS vs server token signing** | Separate key purposes and principals | Proof-of-possession never grants issuance rights |
| **Online signers vs offline root/CA keys** | Separate operational controls and custody | Online apps cannot invoke offline root keys |

It is **not always mandatory** to give every tenant a dedicated asymmetric signing key; that depends on cost, tenant count, JWKS complexity, trust boundaries, and threat models. **Tenant isolation must still be enforced** regardless of key sharing.

### 11.1. Key namespace partitioning

```text
prod/as-a/at-signing/key-v4       -> prod-as-a-signer only
prod/as-a/id-signing/key-v2       -> prod-id-token-signer only (if separated)
prod/client-17/private-key-jwt    -> client-17 workload only
staging/as-a/at-signing/key-v5    -> staging signer only
dev/as-a/at-signing/test-key     -> local/test environment only
```

This naming layout is **illustrative**. Providers may use key IDs, ARNs, or versions with different syntax. Never assume a key's **name prefix** grants or enforces permissions without verified resource IAM policies.

### 11.2. `kid` never replaces key access control

JOSE `kid` is a **key identifier hint** helping verifiers pick the matching public key from a **trusted key set**. It is not a principal ID, not a KMS authentication secret, and never proof of signing authority.

For example, if two issuers both use `kid=key-1`, the RS must scope trust strictly by issuer rather than picking keys from a shared global JWKS by `kid` alone.

### 11.3. Signer vs issuer mismatches

A signing service must never sign a JWT claiming `iss=https://issuer-b.example` using Issuer A's key merely because a caller passed that `iss` string. Store issuer-to-key mappings in trusted configuration:

```text
trusted_mapping:
  issuer_A:
    key_ref: protected-key-A
    jwks_uri: trusted-JWKS-A
    token_profiles: [oauth_access_token]
  issuer_B:
    key_ref: protected-key-B
    jwks_uri: trusted-JWKS-B
    token_profiles: [oauth_access_token]
```

Protect and review this policy source; never derive it from untrusted tokens or requests.

## 12. JWT/JWS: what exactly is the private key signing?

A compact JWS JWT access token has the form:

```text
BASE64URL(UTF8(protected_header))
  + "."
  + BASE64URL(UTF8(claims_payload))
  + "."
  + BASE64URL(signature)
```

The compact JWS **signing input** is:

```text
BASE64URL(protected_header) + "." + BASE64URL(payload)
```

Encoding details, key types, and signature representations should be handled by a **maintained JOSE library**. Callers should never hand-roll JWT signing by concatenating Base64 strings and guessing `Signature.sign()` formats.

### 12.1. Signing keys are authorized for specific profiles

Illustrative access-token profile:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "iat": 1795000000,
  "exp": 1795000300,
  "jti": "safe-internal-token-id"
}
```

These claims and timestamps are **illustrative only**. To sign legitimately, the AS must verify grant/actor, client, audience/resource, scope, and lifetime. A KMS checking `Sign` enforces key-use IAM; it **never verifies whether `user-42` is authorized for Orders**.

### 12.2. Forbid arbitrary claims

An endpoint accepting arbitrary JSON objects and signing them for any caller is an **unconstrained token-minting service**. Construct claims exclusively from:

- Authenticated OAuth grant, client, and session records.
- Registered scopes, resources, and authorization decisions.
- Fixed AS issuer configuration.
- Signing policy version, token type, and intended recipient.
- Server-side clocks and bounded `exp` limits.

Never let callers submit `sub=admin`, `scope=*`, `iss=trusted-issuer`, or `exp=10 years` and sign verbatim.

### 12.3. `alg`/key-type binding

In JWS, `alg` must belong to an **allowlist agreed upon by the issuer/AS and verifiers**, aligned with the private key type and provider. Algorithms like `RS256`, `PS256`, `ES256`, and `EdDSA` have distinct signature formats and parameters; never let an incoming JWT header pick arbitrary algorithms.

Crucially, never accept `alg=none` when a signed JWT is required. **Strict key-use permissions cannot save a verifier that accepts unsigned tokens.**

### 12.4. JWS vs plain JSON payload signing

Depending on algorithm and KMS API (`message` bytes vs `digest`), adapters must strictly follow both KMS and JOSE contracts:

- Verify whether KMS hashes internally or requires a pre-hashed digest.
- Pick exact signature algorithm and parameter specifications.
- For ECDSA, convert provider DER signatures to JOSE `R || S` raw framing where required by the library.
- For RSA-PSS, enforce exact hash, MGF1, and salt-length parameters.
- Never double-hash, and never sign raw JSON instead of the JWS signing input.

**Never copy AES/RSA signing code from an unrelated tutorial** and reuse it to issue OAuth access tokens.

## 13. Public JWKS publishing differs from private key usage

RSs validate asymmetric JWTs using **public keys** published in the issuer's JWKS. Public keys can be shared broadly, yet **the JWKS publishing source and issuer mapping must remain trustworthy**.

```mermaid
sequenceDiagram
    participant AS as Authorization server
    participant KMS as KMS/HSM private signing key
    participant JWKS as Trusted JWKS endpoint
    participant RS as Resource server
    AS->>KMS: Sign JWS input (authorized key+principal)
    KMS-->>AS: JWS signature
    AS-->>RS: OAuth JWT access token via client
    RS->>JWKS: Fetch trusted issuer's public keys
    JWKS-->>RS: JWK with kid, kty, alg/use per profile
    RS->>RS: Select trusted key + verify signature
    RS->>RS: Check iss, aud, typ, exp, scope, object
```

This diagram omits the client HTTP hop between AS and RS to highlight the key custody boundary. The RS **never calls KMS `Sign`** to verify JWS tokens.

### 13.1. Publish strictly public JWKs

When publishing JWKS for RSs:

- Include **public fields only** for asymmetric keys (e.g., RSA `n`/`e`, EC `crv`/`x`/`y`, depending on `kty`).
- **Never include private JWK fields** like RSA private parameters or EC `d`.
- Keep `kid` stable across publication and validation policies.
- Ensure `use`, `key_ops`, and `alg` align with the token profile.
- Enforce trusted sources, TLS, and cache/key-rotation policies.

### 13.2. Never trust self-asserted `jku` or `x5u` headers

JWT headers may contain `jku`, `x5u`, or `kid`. If an RS blindly fetches JWKS from a URL injected by an attacker, the attacker can sign tokens using **their own private key** and trick the RS into trusting their matching public key. Always resolve keys from **preconfigured trusted issuer JWKS**, never from unverified token headers.

### 13.3. JWKS admin is also a critical privilege

Anyone able to alter public keys inside JWKS can inject their own key into the trust set, allowing attacker signatures to pass unless blocked by additional verifier controls. Consequently, **editing JWKS/trust config** carries impact comparable to forging signatures; require approvals, audits, and separation from lower-privilege developers.

## 14. Key lifecycle and permission changes across phases

Key management spans **generate -> activate -> use -> rotate -> retire/disable -> destroy per policy**. Each phase demands distinct roles and safeguards.

| Phase | Operator | Minimum permission | Checks / audits required |
| --- | --- | --- | --- |
| Generate/import | Provisioning service / key custodian | Approved create/import | Entropy, key origin, algorithm, purpose |
| Activate/enable | Authorized key operator | Approved enable / alias update | Key state, release ID, issuer mapping |
| Sign tokens | Dedicated signing workload | `Sign` on approved key | Principal, key, algorithm, token purpose, policy version |
| Publish public key | Trusted JWKS publisher | Read/export **public** metadata | JWKS key set integrity, `kid` |
| Rotate | Key rotation operator | Create/activate/retire/alias | Overlap window and RS readiness |
| Disable in incident | Security response role | Disable/revoke grants per runbook | Blast radius, rollback rules |
| Delete/destroy | Approved key custodian | Scheduled destruction only | Retention, cryptoperiod/legal hold, backups |

### 14.1. Key states and behavior

KMS/HSM providers typically expose states like **enabled, disabled, pending deletion**, or equivalents. Check key state prior to use, block signing with retired/disabled keys, and alert on signing failures. Never assume "disabling the key" makes already-issued JWTs **instantly unverifiable**: RSs may hold cached public keys and accept valid tokens per policy.

### 14.2. Key cryptoperiod vs token lifetime

A **cryptoperiod** is the policy-approved window during which a key may be used cryptographically; **token lifetime** is the validity window of an issued JWT or opaque token. They are related but distinct:

- After a key stops **signing new tokens**, its public key often remains **trusted for verification** until unexpired tokens reach `exp`.
- Key **compromise** can force stripping public-key trust and denying tokens early, accepting planned availability trade-offs per incident runbooks.
- New keys can be published prior to signing switchover so RSs warm their JWKS caches.

### 14.3. Key rotation is more than swapping a `kid` string

`kid` is merely an identifier. Changing `kid` while keeping the identical underlying key material is **not** a cryptographic key rotation. Conversely, changing the private key material without updating published JWKS breaks RS verification.

## 15. Safe rotation plan for JWT signing keys

```mermaid
sequenceDiagram
    participant OPS as Key operator
    participant KMS as KMS/HSM
    participant JWKS as Trusted JWKS
    participant AS as Token issuer
    participant RS as Resource server
    OPS->>KMS: Generate new private key (approved process)
    OPS->>JWKS: Publish new PUBLIC JWK + kid
    RS->>JWKS: Refresh trusted JWKS
    JWKS-->>RS: Old + new public keys
    OPS->>AS: Approve switch signing key reference
    AS->>KMS: Sign new tokens with new key
    AS-->>RS: New token kid
    RS->>RS: Verify via new public key + token policy
    OPS->>AS: Stop signing with old key
    OPS->>JWKS: Retire old public key after safe window
```

### 15.1. Practical rotation runbook

1. Generate the new key with exact algorithm, size, and purpose; never export private material.
2. Verify policy grants `Sign` **exclusively** to the production signer.
3. Publish the new public JWK on the **trusted issuer JWKS**.
4. Confirm resource servers fetch and cache the new key and pass negative tests.
5. Roll over the AS signing pointer/alias via canary deployment.
6. Monitor ratios of tokens signed by old vs new `kid`, unknown-kid errors, and signature failures.
7. Stop issuing new tokens with the old key.
8. Keep the old **public verification key** live long enough for valid unexpired tokens, unless compromise forces early cutoff.
9. Disable/retire the old private key per cryptoperiod policy.
10. Audit key grants, alias transitions, rollout approvals, and removal of stale permissions.

### 15.2. Pitfalls when switching aliases

Granting `Sign on alias=prod/current` can unintentionally grant access to **any future key** targeted by that alias, depending on provider semantics. Verify whether permissions bind to the **alias or underlying key resource**, and ensure roles cannot repoint aliases unilaterally.

### 15.3. Key rotation rollback

Rollback is permissible only if the old key remains uncompromised and compliant with policy. If a key leaked, "rolling back to restore uptime" reopens forged token signing. Coordinate AS, RS, JWKS, client tokens, caches, and incident posture by risk.

## 16. OAuth client private keys: `private_key_jwt` is not the AS key

In OAuth 2.0, confidential clients can authenticate to the token endpoint using a **JWT client assertion signed with the client's private key**, such as **`private_key_jwt`** under RFC 7523 / OIDC client auth profiles.

Trust layers:

- The **client** holds its private key and is authorized solely to sign **client assertions** for its own identity.
- The **AS** holds the client's registered public key/certificate/JWKS to verify assertions.
- The **AS** uses a **separate private signing key** to mint access tokens and ID tokens.

```mermaid
sequenceDiagram
    participant C as Confidential OAuth client
    participant KC as Client key / KMS
    participant AS as Authorization server
    participant KS as AS private signing key
    C->>KC: Sign client assertion for client_id C
    KC-->>C: Signed assertion
    C->>AS: Token request + client_assertion
    AS->>AS: Verify client assertion, registered key, aud, time, replay
    AS->>AS: Validate grant, scope and client policy
    AS->>KS: Sign access token under AS issuer policy
    KS-->>AS: Token signature
    AS-->>C: Access token (+ refresh token if issued)
```

### 16.1. Which claims go into a client assertion?

An RFC 7523 client authentication JWT typically includes:

```json
{
  "iss": "my-confidential-client",
  "sub": "my-confidential-client",
  "aud": "https://login.example.com/oauth2/token",
  "iat": 1795000000,
  "exp": 1795000060,
  "jti": "unique-assertion-ref"
}
```

This is a **deployment example**, not a mandate that every AS accept that exact audience URL or extension claim. The AS verifies client ID in issuer/subject, intended token endpoint audience per registration/policy, signature against the **registered client key**, validity window, and `jti` replay protection per AS policy.

### 16.2. Bounding client key authority

A service authenticating via `private_key_jwt` must never access the **AS JWT signing key**. If a client's assertion private key leaks, revoke/rotate **that client's registered key/credential**; do not assume the AS issuer signing key itself was compromised when key custody is genuinely separate.

### 16.3. Client keys in KMS/HSM

When a confidential client uses KMS to sign assertions, grant IAM `Sign` solely to **that client's workload identity** on **that client's key**, never KMS admin or export rights. Outside KMS, the AS must still validate the assertion and OAuth grant. Private-key JWT never replaces authorization-code, PKCE, or redirect URI protections.

## 17. mTLS and DPoP: client private keys with distinct lifecycles and permissions

### 17.1. mTLS client private keys

With **mutual TLS (mTLS)**, the client holds a private key matching its TLS handshake certificate. In OAuth mTLS (RFC 8705), the AS can authenticate clients by certificate and bind access tokens (**certificate-bound**) where supported.

Authorization goals:

- Only the intended workload/host may invoke the private key to complete TLS handshakes.
- Avoid key export whenever a trusted key store or HSM can be used.
- Certificates are issued and rotated by a trusted CA/PKI.
- Client authorization at the AS verifies exact certificate/key binding.
- RSs or trusted TLS terminators verify sender binding on **every request** for certificate-bound tokens.

**Possessing a valid certificate never grants blanket access to every OAuth API**: AS and RS still enforce client registrations, audiences, scopes, and token checks.

### 17.2. DPoP private keys

In **DPoP (RFC 9449)**, OAuth clients sign per-request DPoP proof JWTs binding HTTP method/URI and the access token per protocol. Access tokens can bind to the public key thumbprint (`cnf.jkt`). RS validates proofs on every request:

- Signature and public-key binding.
- `htm`, `htu`, and `ath` where applicable.
- `iat`/nonce, `jti`, and replay cache per profile.
- Access token `cnf` binding and authorization policies.

**Never grant DPoP clients access to the AS token-signing key.** DPoP keys belong to clients; compromising a DPoP key impacts tokens bound to it, unlike issuer-wide signing compromise.

### 17.3. Non-exportable on a device does not prove the device is fully secure

Mobile secure enclaves and hardware keystores deter raw key extraction, yet malware able to call device signing APIs can still request valid signatures or tamper with API requests. Apps still require **user presence/biometrics where appropriate, device attestation per threat model, short TTLs, anti-replay, revocation, and fraud controls**.

## 18. Decryption and signing private keys are not one shared permission

A single RSA key might be technically supported across multiple provider APIs, yet **you should never share one key for both JWT signing and data decryption**. Separate **key purpose, algorithm policy, and key usage**.

| Use case | Technical permission | Purpose | Additional controls |
| --- | --- | --- | --- |
| JWT/JWS signature | `Sign` | Attest token from issuer | Strict token claims, `alg`, `aud`, `typ` |
| JWE recipient decrypt | `Decrypt` / `Unwrap` | Open ciphertext encrypted for recipient | Envelope checks, authenticated encryption, token type |
| mTLS handshake | Private-key op inside TLS stack | Prove certificate possession | PKI, cert auth, channel binding |
| OAuth client assertion | `Sign` on client key | Authenticate OAuth client | Client ID, audience, time, replay |
| AEAD data at rest | Symmetric `Encrypt`/`Decrypt` or KMS envelope | Protect token-store data | Nonce uniqueness, AAD, tag check, ACLs |

**Never grant `Decrypt` just because a signer needs to sign JWTs**, and never grant key export just because a backup operator wants to test restores. For asymmetric keys, distinguish **key agreement, decapsulation, and decryption** accurately per primitive and provider.

### 18.1. Envelope encryption

KMS can protect a key-encryption key (KEK) that wraps/unwraps data-encryption keys (DEKs). Workloads need `GenerateDataKey`/`Decrypt` permissions per policy, **never the AS's private signing key**.

### 18.2. AAD / encryption context

Where providers and schemas support encryption contexts or AAD, bind ciphertexts to tenant or resource purposes. Ensure **context values come strictly from trusted configs and authorization state**, never trusting a caller's self-asserted `tenant=other`. AAD guarantees integrity binding, **never replacing RBAC or tenant policies**.

## 19. Governing permission changes on key policies

Restricting `Sign` tightly while letting many actors call **UpdateKeyPolicy** leaves a major gap. Ask:

1. Who can create new grants for a signer?
2. Who can repoint key aliases or issuer mappings?
3. Who can add IAM principals to a key policy?
4. Who can modify principal conditions or service identity trust?
5. Who can disable or delete keys?
6. Who can purge audit logs?
7. Who can deploy code into services holding `Sign`?

### 19.1. Policy-as-code

Manage IAM/KMS permissions via IaC with mandatory owner-reviewed pull requests:

```yaml
# PSEUDOPOLICY: illustrates intent, not exact cloud IAM syntax.
key: prod/as-a/access-token-signing
key_purpose: SIGN_VERIFY
algorithm: reviewed-asymmetric-jws-algorithm
grants:
  - principal: workload/prod-as-a-token-signer
    actions: [Sign]
    resources: [prod/as-a/access-token-signing]
    conditions:
      environment: production
      trusted_workload: prod-as-a-token-signer
  - principal: workload/key-publisher
    actions: [GetPublicKey, DescribeKey]
    resources: [prod/as-a/access-token-signing]
denies:
  - principal: workload/orders-api
    actions: [Sign, Decrypt, ExportPrivateKey, UpdateKeyPolicy]
  - principal: workload/billing-api
    actions: [Sign, Decrypt, ExportPrivateKey, UpdateKeyPolicy]
```

**This YAML is purely illustrative.** Cloud providers differ on explicit deny syntax and supported condition keys; real IAM policies must use provider-native semantics and be tested live.

### 19.2. Drift detection

Manual console edits can create permissions diverging from IaC. Implement:

- Continuous tracking of **effective policies**, active grants, and runtime aliases.
- Alerts on unapproved out-of-band modifications.
- Periodic access reviews pruning retired principals.
- Live assertions verifying "service X genuinely fails `Sign`" instead of trusting policy files on paper.

### 19.3. "Just-in-time" administrative access

High-privilege key management admin roles can be granted temporarily per approved ticket/case ID with MFA and automatic expiry. Avoid permanent standing emergency admin rights over production signing keys. **Break-glass** usage requires mandatory post-incident audit and review.

## 20. Token issuance policy and key-use policy must protect together

The signing service is typically the final gate before a JWT gets signed. Verify before calling `Sign`:

| Pre-signing condition | Authoritative source | Failure mode if skipped |
| --- | --- | --- |
| Authentic, registered client | AS client registry / auth handler | Service impersonates another client |
| Valid grant / auth event | AS transaction / grant store | Tokens minted without a valid grant |
| Validated subject | Verified grant, session, or client credential policy | User impersonation |
| Exact issuer/key mapping | Trusted AS configuration | Tokens signed as another issuer |
| Allowed audience/resource | Registered resources and request policy | Cross-API token substitution |
| Scopes within granted subset | Grant/client/user policy | Privilege escalation |
| Exact token type / `typ` | AS profile | ID token accepted as access token |
| Bounded expiry | AS server clock / lifetime policy | Long-lived forged tokens |
| Exact signing algorithm / key ID | Trusted signing policy | Algorithm confusion / downgrade |
| Principal authorized for `Sign` | IAM/KMS/HSM policy | Unauthorized key usage |

### 20.1. Never trust caller-supplied `key_ref`

If an `issueToken` API lets callers pass `key_ref=prod-admin-signing`, a lower-privilege client can request signatures under a broader trust anchor. **Key selection belongs strictly to trusted issuer/token-profile policy**, never arbitrary request fields.

### 20.2. Sign-only KMS roles still need scoped application APIs

A service holding `Sign` must not behave like a generic "sign arbitrary bytes" utility. Safer architectures expose high-level **business commands** such as `issue access token for validated grant ID`, letting server-side policy derive every claim.

## 21. Java-style pseudocode: token issuance service with minimal signing privilege

The following shows how to enforce **business authorization before KMS `Sign`**. This is **Java-style pseudocode**; types like `KmsSigner`, `TrustedGrantStore`, `JoseCodec`, and `IssuancePolicy` are **conceptual interfaces**, not JDK/Spring APIs. Production code should use a **maintained JOSE/OAuth library** to construct JWS payloads and handle exact signature encodings and algorithms.

```java
final class AccessTokenIssuer {
    private final TrustedGrantStore grants;
    private final IssuancePolicy policy;
    private final ClaimsFactory claimsFactory;
    private final JoseCodec jose;
    private final KmsSigner kms;
    private final ProtectedIssuanceAudit audit;
    private final TrustedSignerConfiguration config;

    IssuedAccessToken issue(
            VerifiedIssuanceActor actor,
            ValidatedGrantReference grantRef,
            RequestedResource requestedResource,
            RequestedScopes requestedScopes,
            CorrelationId correlation
    ) {
        // Lookup and authorization performed by the AS.
        Grant grant = grants.requireActiveGrant(grantRef);
        IssuanceDecision decision = policy.requireAuthorized(
            actor, grant, requestedResource, requestedScopes
        );

        // Never pull issuer, key_ref, alg, or typ from raw caller payloads.
        TrustedSigningProfile profile =
            config.accessTokenProfileFor(decision.issuer());

        TokenClaims claims = claimsFactory.fromApprovedDecision(
            decision,
            profile.issuer(),
            profile.allowedAudience(),
            profile.maxTokenLifetime()
        );

        JoseProtectedHeader header = jose.protectedHeader(
            profile.algorithm(),
            profile.keyId(),
            profile.tokenType()
        );

        // JOSE library builds RFC 7515 signing input accurately.
        byte[] signingInput = jose.encodeSigningInput(header, claims);

        // Service workload identity holds Sign on one specific key only.
        // KMS signer binds key_ref, algorithm, and IAM policy.
        byte[] signature = kms.sign(
            profile.protectedKeyReference(),
            profile.algorithm(),
            signingInput
        );

        String jwt = jose.buildCompactJws(
            header, claims, signature
        );

        // Safe audit metadata only; omit raw jwt and signingInput.
        audit.recordSuccessfulIssuance(
            correlation,
            actor.safeReference(),
            profile.keyId(),
            profile.issuer(),
            decision.clientId(),
            decision.resourceClass(),
            decision.scopeNames(),
            claims.expiresAt()
        );
        return IssuedAccessToken.of(jwt, claims.expiresAt());
    }
}
```

**Note:** this snippet omits full transaction persistence and idempotency handling. When issuance involves refresh-token rotation or single-use authorization codes, ensure state transitions and responses honor contract invariants. Audits must distinguish **successful KMS signing** from **tokens committed and returned to clients**; generating a signature does not guarantee a credential was successfully issued.

### 21.1. JOSE–KMS adapter accuracy

Some KMS `Sign` APIs accept **raw messages**, while others accept **precomputed digests**. For ES256, provider DER outputs may need JOSE conversion to `R || S` format. For RSA-PSS, hash, MGF, and salt-length parameters must match `PS256`. Accordingly, **`JoseCodec` and `KmsSigner` require security-reviewed implementations**; pseudocode does not specify wire contracts.

### 21.2. Failure paths must fail closed

```java
// PSEUDOCODE: never fall back to ad-hoc local signing.
try {
    return issuer.issue(actor, grantRef, resource, scopes, corr);
} catch (KmsPermissionDenied exception) {
    audit.recordSigningDenied(corr, "KMS_PERMISSION_DENIED");
    throw new ServiceUnavailableOrSecurityIncident();
} catch (KmsUnavailable exception) {
    audit.recordSigningFailure(corr, "KMS_UNAVAILABLE");
    throw new ServiceUnavailableOrSecurityIncident();
}

// WRONG:
// catch (Exception x) { return locallySignWithSharedDevPem(...); }
```

Never return "unsigned" access tokens, downgrade algorithms to `none`, fail over to staging keys, or sign with hardcoded dev keys.

### 21.3. Client/workload identity vs end-user identity

KMS sees `workload/prod-token-signer`. The AS business layer tracks the OAuth **user, client, and grant**. Audits should correlate both layers rather than falsely logging `user-42 invoked KMS directly` when the user simply authenticated through the AS.

## 22. API control example: Sign-only role and policy enforcement

Illustrative permission layout:

```yaml
# CONCEPTUAL POLICY ONLY — DO NOT COPY verbatim into AWS/Azure/GCP KMS IAM.
principal: workload/prod-token-signer
resource: kms-key/prod/as/access-token/current
allow:
  - Sign
  - DescribeKey
deny_by_default:
  - ExportPrivateKey
  - Decrypt
  - UpdateKeyPolicy
  - GrantKeyUsageToOtherPrincipal
  - ScheduleKeyDeletion
conditions:
  trusted_service_identity: prod-token-signer
  deployment_environment: production
  approved_signature_algorithm: as-access-token-profile
key_ownership:
  iam_policy_owner: security-platform
  signing_code_owner: identity-platform
  audit_reader: security-audit
```

Across providers, **explicit deny**, algorithm conditions, and exact key-resource matching vary in semantics or lack certain fields. The goal is demonstrating **action-level least privilege and governance**. Never assume YAML like this enforces policy until translated into exact provider syntax and tested for **effective permissions**.

### 22.1. Two independent validation paths

**KMS route:** matching principal, matching key, `Sign` action permitted, key enabled, approved algorithm.

**Token issuance route:** valid grant, verified subject/actor, verified client, requested scopes within granted subset, valid audience/resource, bounded TTL, exact token type.

If a service lets callers submit raw bytes to sign, **any trusted caller can exploit that service's KMS privileges**. Never expose `SignRawJwsForArbitraryPayload` as a business endpoint.

### 22.2. Hygiene of principal allowlists

When workloads are renamed, split, or decommissioned, revoke stale roles and grants promptly. Never leave signing rights active on defunct service identities, ephemeral test jobs, or developer user accounts.

### 22.3. Permission simulation and integration tests

Security reviews should demonstrate:

```text
prod-token-signer  Sign(production-key)    -> ALLOW
prod-token-signer  ExportPrivateKey        -> DENY
prod-token-signer  UpdateKeyPolicy         -> DENY
orders-api         Sign(production-key)    -> DENY
staging-signer     Sign(production-key)    -> DENY
dev-user           Sign(production-key)    -> DENY
key-rotation-job   CreateApprovedNewKey    -> ALLOW with review
auditor            ReadSafeAuditOnly       -> ALLOW
auditor            Sign(production-key)    -> DENY
```

These are sample expectations. Validate against real IAM simulators and provider sandbox APIs under test credentials—never assume production behavior solely from reading policy files.

## 23. Auditing private key usage: "attempted", "signed", and "issued"

A KMS `Sign` event typically records:

- Requesting **principal / workload identity**.
- **Key reference / version** invoked.
- **`Sign` operation**, algorithm/provider, and request/result category.
- **Request / correlation ID** tying back to AS token issuance.
- **Timestamp, environment, and trusted resource context** per policy.

Application audits add **token purpose, client ID, audience/resource class, granted scope class, token lifetime/policy version**, minimized to operational need.

### 23.1. Three distinct success milestones

| Event | When recorded | What it does NOT prove |
| --- | --- | --- |
| `KEY_SIGN_REQUESTED` | Signer accepted a signing task | That KMS allowed it |
| `KEY_SIGN_SUCCEEDED` | KMS/HSM completed the signing primitive | That claims matched policy or client received a JWT |
| `TOKEN_ISSUANCE_COMMITTED` | AS committed issuance/state per contract | That RS permits every API call or token wasn't later revoked |

**Never log "token issued successfully" simply because KMS returned signature bytes**; failures post-signing can abort issuance. Equally, delayed audit delivery to external sinks must not overwrite the true timestamp of KMS/AS operations.

### 23.2. Example safe audit event

```json
{
  "schema_version": "1",
  "event_id": "evt-sign-214",
  "event_type": "KEY_SIGN_SUCCEEDED",
  "occurred_at": "2026-11-23T03:04:18.120Z",
  "correlation_id": "corr-214",
  "verified_workload": "prod-as-a-token-signer",
  "key_ref": "safe-key-ref-v4",
  "algorithm": "PS256",
  "key_usage": "JWT_ACCESS_TOKEN_SIGNING",
  "issuer_ref": "prod-as-a",
  "client_ref": "orders-web",
  "resource_class": "orders-api",
  "issuance_policy_version": "at-policy-v8",
  "decision": "ALLOW",
  "result": "SIGNATURE_CREATED"
}
```

This is an internal sample; it omits private keys, raw access tokens, raw signed JWTs, refresh tokens, sensitive user claims, and secrets. Protect event references with ACLs and retention policies.

### 23.3. Other sensitive actions to audit

- Adding or removing `Sign` permissions.
- Switching key aliases/versions; enabling or disabling keys.
- Creating, importing, or requesting exports where permitted.
- Modifying public JWKS, trusted issuers, or token-profile configs.
- Assuming privileged IAM roles or deploying signer workloads.
- Break-glass invocations, policy overrides, and audit retention edits/deletions.

**Permission to read audits must never implicitly permit altering or deleting audit trails.**

### 23.4. Storing and protecting audits

Rely on verified durable/append-only storage or equivalent, tight access controls, trustworthy timestamps/correlation, explicit retention, and gap alerts. Exclude raw JWS signing inputs containing PII, secret claims, or unneeded payload data; use keyed hashes or correlation IDs only with clear purpose and leak protection.

## 24. Detecting signing privilege abuse: metrics and alerts

| Metric / alert | Indicates | Investigation focus |
| --- | --- | --- |
| `kms_sign_requests_total` by key/principal | Key usage volume | Signing spikes beyond expected issuance rates |
| `kms_sign_denied_total` | IAM/action/key policy rejections | Unauthorized signers, drift, or intrusion attempts |
| `kms_sign_errors_total` | HSM/KMS outages, mismatched algorithms | Dependency failure or misconfiguration |
| `token_issuance_total` by profile/issuer | Actual tokens committed | Mismatches against KMS `Sign` counts |
| `unexpected_key_principal_attempts` | Unexpected principal calling key | Impersonation or privilege escalation |
| `key_policy_change_total` | Volume of IAM/grant/alias edits | Unapproved policy changes |
| `jwks_unknown_kid_total` | RS encounters unknown `kid` | Botched rotations or forged tokens |
| `signing_key_version_usage` | Active signing key version | Retired keys still signing |
| `token_claims_policy_rejections` | Rejected `iss`/`aud`/scope/`exp` | Callers probing over-privileged claims |
| `audit_pipeline_backlog_seconds` | Audit delivery latency | Risk of lost forensic evidence |
| `break_glass_usage_total` | Emergency access events | Post-incident ticket/review validation |

**Never place raw JWTs, private key bytes, refresh tokens, user emails, or full token claims inside metric labels.** Use normalized principals, safe key aliases, token profiles, and error categories.

### 24.1. KMS signing volume rarely equals access token count 1:1

Signers may also sign ID tokens, client assertions, synthetic canaries, or retries, so **never demand a strict 1:1 ratio** between `Sign` calls and accepted access tokens. Still, large unexplained gaps between signing operations and committed issuances signal potential **signing oracle abuse** or broken idempotency.

### 24.2. Monitor dynamic policy changes

Trigger immediate alerts and approval checks whenever a new principal receives `Sign`, especially from outside the core trust boundary. Combining KMS audits, IAM change logs, and signer deployment logs closes blind spots.

## 25. KMS/HSM errors and fail-closed principles

| Failure | Safe handling | Never do this |
| --- | --- | --- |
| Principal lacks `Sign` | Deny issuance; raise config/security alert | Auto-escalate permissions |
| Key disabled / pending deletion | Stop signing; follow incident routing | Fall back to dev/local keys |
| KMS timeout / 5xx | Bounded retries/backoff/circuit breaker; emit zero unsigned tokens | Return `alg=none` tokens |
| Unknown key alias | Deny; validate trusted config | Guess similar-looking keys |
| Algorithm / key-type mismatch | Deny; fix profile config | Disable algorithm allowlists |
| Audit sink outage | Durable outbox/events or approved failure rule | Forge audit success or block indefinitely unguarded |
| JWKS missing new public key | Halt rollout/canary of new key | Disable RS signature verification |
| Expired workload identity | Refresh identity via standard flow | Embed static admin credentials in images |

### 25.1. Retries can create multiple signatures

A timed-out KMS `Sign` **does not prove KMS never signed**. Retries may emit distinct signatures depending on algorithm/implementation, so token issuance, single-use grants, and refresh rotation must maintain **proper idempotency and state machines**. Never issue duplicate access/refresh tokens outside policy due to signing retries.

### 25.2. Never fall back to shared local keys

Logic such as `if KMS down, sign locally with PEM` scatters copyable private keys across services without KMS auditing. Where high availability is required, build **multi-zone KMS/HSM, pre-approved failover keys, trusted JWKS, and IAM policies** aligned with your threat model—never downgrade cryptography.

### 25.3. Availability is distinct from authorization

KMS downtime may pause **new token issuance**, yet RSs can continue verifying previously issued tokens using trusted cached public JWKS as long as policy and key secrecy hold. Never respond to a signer outage by instructing APIs to accept unverified tokens.

## 26. Compromised key vs compromised signer identity: two distinct runbooks

Determine whether **key material itself leaked** or **only key-usage rights were abused**:

| Scenario | What the attacker holds | Primary response |
| --- | --- | --- |
| Plaintext private key leaked | Can sign outside system and KMS audits | Distrust key, replace signing key, audit token scope |
| Workload identity holding `Sign` stolen | Can sign via KMS while rights persist | Revoke IAM/grants, rotate workload credentials, audit KMS logs |
| Confused-deputy signing endpoint | Can coerce signer to mint policy-violating claims | Close endpoint, fix authz, audit minted tokens |
| JWKS publisher compromised | Can trick RSs into trusting attacker public keys | Restore trusted JWKS/anchors, analyze token impact |
| Key policy admin compromised | Can self-grant or alter key permissions | Emergency-revoke privileged roles, audit policy diffs |
| KMS signing occurred while logs missing | Forensic blind spot | Restore audit pipeline and evaluate state; never assume clean |

### 26.1. High-level runbook

1. **Triage:** identify issuer/key ID, algorithm, and affected principals, tenants, and RS audiences.
2. **Containment:** lock down stolen workload identities, revoke grants, disable compromised signing endpoints or keys per impact.
3. **Key material:** if private bytes may have leaked, provision a trusted replacement and update public JWKS propagation.
4. **Token populations:** bound tokens minted during the compromise window by lifetime, audience, scope, and client type.
5. **RS enforcement:** block forged/compromised tokens via trust-set updates, denylists, or state checks per capability.
6. **Refresh tokens / sessions:** audit related grants and RT families; a signing-key leak does not automatically revoke every RT depending on architecture, though risk may mandate action.
7. **Evidence:** collect KMS operation events, AS issuance ledgers, and RS decisions; keep raw credentials out of incident chat.
8. **Recovery:** rotate/provision keys, review policies, run negative tests, and execute staged rollouts.
9. **Lessons:** seal privilege boundaries, signing oracles, IAM drift, logging gaps, and incident detection.

### 26.2. Why key compromise is worse than stealing one bearer AT

A stolen bearer AT limits exposure to **that specific token** (even when high-impact). A compromised **issuer private signing key** lets attackers mint **unlimited new tokens** across all profiles and issuers still trusting that key until trust is purged or stateful defenses intervene.

### 26.3. Disabling a key does not immediately revoke signed tokens

RSs cache JWKS/public keys and remain unaware when KMS disables a key. Disabling stops **new KMS signatures**, not cached verification of existing tokens before `exp`. Key compromise demands a coordinated **RS trust/revocation rollout**, not merely clicking "Disable" in KMS.

## 27. Emergency admin rights, break-glass, and recoverability assurance

Strict key-use IAM can lock out legitimate services if misapplied. Plan an emergency process, yet **never let "break-glass" become permanent unmonitored admin**.

### 27.1. Minimum requirements for break-glass access

- Named operator identity plus justification and incident ticket ID.
- MFA/step-up auth and two-person approval commensurate with risk.
- Scoped strictly to specific keys/actions, short-lived, and auto-revoking.
- Centralized auditing, independent alerts, and mandatory post-incident review.
- Never grant private-key export just to work around a signing bug; fix IAM or rollout instead.
- Plan KMS/IAM provider outage recovery without introducing weak local signing paths.

### 27.2. Key creation and recovery policy

If a strictly non-exportable key is deleted without a valid backup/restore path, encrypted datasets may be permanently lost; losing signing keys disrupts new issuance and potentially live-token verification. Design **backup, escrow, and recovery** appropriate to each key class under HSM/KMS policy, without enabling ad-hoc plaintext exports.

### 27.3. Periodic access recertification

Regularly reconcile:

1. Inventory of key references and key owners.
2. Principals holding `Sign`, `Decrypt`, `Manage`, or `Export` (if permitted).
3. Indirect permissions: role assumption, admin/deploy rights, policy edits, alias switches.
4. Whether each workload remains active or retired.
5. Expired approvals or tickets.
6. Audit trails and open policy exceptions.

**Recertification must evaluate effective access**, not just static declarations inside IaC files.

## 28. Case study 1 — Granting `Sign` to every microservice

**Context:** A system runs 30 microservices. To reduce setup effort, the platform team creates one shared IAM role with `Sign` access on the AS's production JWT signing key, attaching it to Orders, Billing, and Notification services.

**Flaw:** An RCE in Notification service turns into permission to ask KMS to sign data with the AS key. Without ever exporting private bytes, an attacker crafting a JWS signing adapter can mint issuer-signed JWTs accepted anywhere the public key is trusted if profile/policy defenses miss them.

**Right design:**

1. Revoke `Sign` from all resource and business services.
2. Grant `Sign` **exclusively** to the dedicated AS signing workload.
3. Have AS verify grants, issuers, token types, scopes, audiences, and lifetimes before signing.
4. Restrict RSs to trusted public JWKS reads or token introspection.
5. Audit key uses, tighten IAM roles, and investigate tokens signed during the exposure window.

**Takeaway:** **Non-exportable private keys do not stop forged tokens** if too many services hold key-usage privileges.

## 29. Case study 2 — Non-exportable KMS behind a signing API accepting arbitrary claims

**Context:** The AS uses a non-exportable KMS key. An internal `POST /sign-jwt` endpoint accepts arbitrary JSON claims from callers gated only by service bearer authentication. App A submits `scope=admin:all`, `sub=ceo`, and a far-future `exp`.

**Flaw:** KMS merely enforces that `Sign` is allowed; it cannot check whether the caller holds `admin:all`. A low-privilege app becomes a **confused deputy** minting unauthorized JWTs.

**Right design:**

- Never expose an arbitrary-JWT signing API to downstream services.
- Accept high-level commands like `issueToken(validatedGrantReference)`.
- Derive claims exclusively from validated AS state, never raw request payloads.
- Pin audience, token type, issuer, key mapping, and TTL per profile.
- Write negative tests for arbitrary `sub`/`scope`/`aud`/`key_ref`.
- Correlate KMS sign events with AS issuance decisions in audits.

**Takeaway:** **KMS authorizes key usage; the AS authorizes token issuance.**

## 30. Case study 3 — Staging signer can mint production tokens

**Context:** Staging and production share a KMS signing key or IAM principal. A developer deploys a staging app containing a debug JWT-signing endpoint, while production RSs trust the shared issuer/JWKS/key.

**Flaw:** A lightly guarded test environment can mint credentials honored by production APIs.

**Right design:**

1. Isolate keys and workload identities strictly by environment.
2. Production issuers, JWKS, and trust profiles must reject staging keys and issuers.
3. Enforce effective KMS policies blocking staging signers from production private keys.
4. Test that staging tokens fail against production APIs even with "valid-looking" claims/scopes.
5. Prevent CI/CD roles from assuming production signers from staging jobs.

**Takeaway:** **Environment isolation must hold across both key-use permissions and resource-server trust configs.**

## 31. Case study 4 — Staff cannot `Sign` yet can edit JWKS

**Context:** A developer holds deploy rights over static web hosting for `/.well-known/jwks.json`. While KMS bars the developer from `Sign`, they can edit the public JWKS trusted by all RSs.

**Flaw:** An attacker controlling JWKS publication can append their own public key, sign tokens with their own private key, and pass RS signature checks unless additional trust controls intervene.

**Right design:**

- Guard JWKS publication and issuer metadata inside a trusted release pipeline.
- Enforce approvals, infrastructure signatures/checksums/provenance, and content-change audits.
- Reject untrusted `jku`/`x5u` headers in JWTs.
- Have RS validate `iss`, `aud`, `typ`, algorithms, and trusted JWKS origins.
- Treat permissions to update JWKS on par with **trust administrators**.

**Takeaway:** **Administering public trust anchors can be just as dangerous as unauthorized signing paths.**

## 32. Case study 5 — OAuth client sharing a private key with the AS

**Context:** A confidential OAuth client authenticates to the AS using `private_key_jwt`. For convenience, engineers reuse the same private key the AS uses to sign JWT access tokens.

**Flaw:** The client (especially any component outside strict server boundaries) can mint tokens under the AS issuer if that key is shared. **Client authentication** and **AS token issuance** were conflated.

**Right design:**

- Give each client or trust group its own **client signing key** per registration/policy.
- The AS stores only the client's public verification key unless an explicit approved custody model dictates otherwise.
- Reserve the AS signing private key strictly for the AS signing service; never allow clients to `Sign` with it.
- Validate `iss`/`sub`, intended `aud`, expiry, `jti` replay rules, and registered keys on client assertions.
- Audit and revoke compromised client keys independently without treating clean AS keys as leaked.

**Takeaway:** **Two parties signing JWTs does not mean they should share a private key.**

## 33. Case study 6 — Mistaking a DPoP private key for an issuer key

**Context:** A CLI application uses DPoP. Because both DPoP proofs and access tokens are JWTs, a developer reuses an access-token-signing service key to generate DPoP proofs.

**Flaw:** A client's DPoP key proves **client key possession**; an AS signing key represents issuer token-minting authority. Sharing them breaks key-purpose separation and widens blast radius. Even for validly signed proofs, RS must validate `ath`, `htm`, `htu`, `jti`, `cnf.jkt`, and replay defenses.

**Right design:**

- Keep client DPoP keys separate inside client device/workload security boundaries.
- Never grant DPoP clients access to AS keys.
- Bind AS-issued tokens to the client public key thumbprint per profile.
- Enforce DPoP proof checks on **every RS request**; cached AT checks never replace proof validation.
- Scope compromise analysis strictly to the token-bound key.

**Takeaway:** **Private keys must stay separated by holder role and protocol purpose.**

## 34. Case study 7 — Key rotation succeeds in KMS while RS rejects the new key

**Context:** A key operator provisions a new key version and switches the AS signer alias immediately. The JWKS endpoint still serves only the old public key, and RSs cache the old `kid`.

**Flaw:** AS signs new tokens with the new key, RS lacks the matching public key and rejects all traffic, and an operator suggests "disabling signature verification for 10 minutes" to restore uptime.

**Right design:**

1. Publish the new public key before switching signing.
2. Verify RSs can fetch and verify a canary token signed under the new key.
3. Roll out the AS signing pointer/alias along approved stages.
4. Keep the old public key live long enough for valid existing tokens when uncompromised.
5. Monitor unknown `kid`, signature errors, and token cohorts.
6. **Never fail open** on verifiers during rotation.

**Takeaway:** **Key rotation is a coordinated change across AS, KMS, JWKS, and RS**, not a standalone alias toggle.

## 35. Case study 8 — Operator self-grants `Sign` via `UpdateKeyPolicy`

**Context:** Security policy bars operators from calling `Sign` directly, yet allows operators to update KMS key policies unapproved. An operator grants `Sign` to a personal service account and tests signing a JWT.

**Flaw:** Access reviews checked only direct `Sign` bindings while overlooking **indirect privilege escalation** via `GrantAccess` / `UpdateKeyPolicy`.

**Right design:**

- Separate policy administrators, signing workloads, and auditors.
- Enforce IaC, approvals, audits, and tight break-glass over policy changes.
- Add guardrails against self-grants, service impersonation, and alias repointing.
- Run automated effective-privilege tests after every policy edit.
- Alert immediately whenever any new principal gains `Sign` on a production signing key.

**Takeaway:** **Administering key permissions is an indirect route to key usage.**

## 36. Case study 9 — KMS outage triggers a local PEM fallback

**Context:** An AS migrated to non-exportable KMS keys, yet to protect uptime the team left `fallback-private-key.pem` inside the Docker image. On KMS 503 errors, the service signs tokens locally with the backup PEM.

**Flaw:** The fallback introduces a copyable private key outside KMS IAM and audits, potentially diverging from trusted issuer/JWKS anchors. Attackers can induce KMS failures or hit exception paths to force signing with weak fallback keys.

**Right design:**

- Purge fallback private keys from images, repos, and broad secrets stores.
- Achieve resilience using **approved multi-zone KMS/HSM**, explicit key-use permissions, and staged rollouts.
- Fail closed on issuance when no trusted signer is reachable, returning appropriate service errors.
- Let RSs keep verifying valid existing tokens with cached public keys per policy.
- Test KMS timeouts, 403s, and 5xx errors while ensuring zero unsigned or dev-signed tokens ever leave AS.

**Takeaway:** **Availability must never be bought with an unguarded weak signing path.**

## 37. Case study 10 — Multi-tenant signer trusts `tenant_id` from requests

**Context:** A multi-tenant signing service reads `tenant_id` from incoming JSON to pick the issuer, key alias, and scopes. Tenant A submits `tenant_id=B` requesting `scope=orders.read.all`.

**Flaw:** Trusting client-supplied tenant/issuer/key selection lets KMS sign under Tenant B's identity even though the caller only holds Tenant A privileges.

**Right design:**

1. Derive tenant context solely from **verified grants, authenticated clients/services, and trusted routing context**.
2. Resolve key references and issuer mappings from **server-side policy**, never raw requests.
3. Enforce ABAC/tenant ownership and scope/resource allowlists before signing.
4. Whether sharing keys (enforce tenant claims barriers) or isolating keys (enforce IAM per principal/tenant), prevent cross-tenant escalation.
5. Test Tenant A requesting Tenant B across both AS business logic and KMS key access; audit safe identities and correlation IDs.

**Takeaway:** **Key separation and tenant authorization reinforce each other; neither replaces the other.**

## 38. Anti-patterns to eliminate

| Anti-pattern | Risk | Control |
| --- | --- | --- |
| Private signing key in env across microservices | Key theft, issuer-wide forgery | KMS/HSM dedicated signer only |
| All services hold `Sign` on AS key | Signing oracle via service RCE | Dedicated signer principal |
| Treating "non-exportable" as unabusable | Authorized-operation abuse | Application-level issuance checks |
| KMS `Sign` endpoint accepts arbitrary claims | Privilege escalation | Validated grants, strict token profiles |
| Caller selects `key_ref`/`iss` arbitrarily | Cross-issuer/tenant signing | Trusted server-side mapping |
| Signer pulls scopes straight from HTTP input | Over-privileged tokens | Granted-scope subset via AS policy |
| Staging IAM role can invoke prod key | Test app minting prod tokens | Env/key/principal isolation |
| Putting AS private key in RS just to verify | Diffused signing authority | Public JWKS only |
| Sharing key between client assertion and AS signing | Client breach becomes issuer breach | Separate key purposes and owners |
| Reusing AS signer key as DPoP private key | Trust boundary collapse | Client-specific sender keys |
| Holding a cert private key => allowed all APIs | Missing client/resource authorization | Verify cert + registration + token policy |
| IAM grants only `Sign` while role holds `UpdateKeyPolicy` | Indirect privilege escalation | Effective privilege / SoD reviews |
| Owner swaps alias without approval | Key substitution | Change control, auditing, approvals |
| Treating `kid` as proof of key ownership | Key spoofing | Trusted issuer JWKS/key sets |
| RS fetches attacker-supplied `jku` | SSRF / key injection | Trusted issuer discovery/config |
| Disabling KMS key => assumes all old JWTs revoked | RS still trusts cached public key | Trust cutoff/denylist/expiry rollout |
| Rotating `kid` while reusing private key bytes | Secret never rotated | Fresh key material + lifecycle management |
| Deleting old JWKS key immediately after routine rotation | Valid tokens rejected | Overlap for token TTL + clock skew |
| Keeping compromised old key for rollback | Forged tokens still accepted | Incident distrust / revoke policy |
| KMS outage => local PEM/dev-key fallback | Fail-open signing, key sprawl | Approved resilient KMS / fail closed |
| Logging KMS `Sign` as token issuance commit | Inaccurate state audit | Separate key-use vs issuance events |
| Logging raw JWTs/claims/private keys | PII / credential exposure | Protected metadata references |
| Letting caller header dictate signature algorithm | Signature confusion | Explicit allowlists & key-type binding |
| Signing arbitrary messages with prod issuer key | Cross-protocol misuse | Purpose-specific signing interfaces |
| Skipping step-up/approval for prod IAM policy edits | Insider privilege escalation | Dual control / JIT admin |
| Sharing workload credentials across services | Blurred accountability & blast radius | Dedicated workload identity per signer |
| Allowing devs arbitrary `exec` inside signer pods | Bypassing signing service IAM | Tight runtime/deploy limits |
| Skipping sign-volume and policy-change monitoring | Undetected abuse | Key-use metrics, audits, alerts |
| Skipping negative denial path tests | Undetected permission drift | Negative IAM/provider tests |
| Non-exportable KMS key => assumes key can never be compromised | Attacker still abuses `Sign` | Incident runbooks for both bytes & identity |

## 39. Matrix of 60 private-key authorization test scenarios

These tests cover **IAM/KMS key-use boundaries**, **AS signing policy**, **resource-server token verification**, and **operations/auditing**. Never test forged tokens against third parties or unauthorized production systems; run tests using isolated test keys/clients/issuers and provider IAM simulators/integration environments.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Production AS signer calls `Sign` on approved prod key | IAM/KMS allows per key/action policy |
| 2 | Orders API calls `Sign` on AS key | Denied by IAM/KMS |
| 3 | Billing API calls `Sign` on AS key | Denied by IAM/KMS |
| 4 | Staging signer calls `Sign` on prod key | Denied by IAM/KMS; emits zero valid prod JWTs |
| 5 | Developer user account calls `Sign` directly | Denied unless authorized signer role |
| 6 | Signer requests `ExportPrivateKey` | Denied; non-exportable per key profile |
| 7 | Signer requests `UpdateKeyPolicy` | Denied; policy admin separated |
| 8 | Signer requests `Decrypt` on signing key | Denied per key usage/permissions |
| 9 | RS fetches public key / JWKS only | Can verify; holds zero signing rights |
| 10 | Auditor with `ReadAudit` calls `Sign` | `Sign` denied |
| 11 | Caller supplies `sub=admin` in raw issuance call | Untrusted claims ignored; AS checks grant |
| 12 | Caller requests `scope=payments.refund` beyond grant | AS signing policy rejects |
| 13 | Caller passes unauthorized service `aud` | AS rejects or constrains audience |
| 14 | Caller sends another issuer's `iss` | Never invokes that issuer's key |
| 15 | Caller passes `key_ref` pointing to another prod private key | Key selection pinned strictly to trusted profile |
| 16 | Caller submits oversized `exp` violating AS policy | Lifetime capped or rejected |
| 17 | Caller attempts signing an ID token via AT-only signer | Rejected per token type/profile |
| 18 | Caller selects `alg=none` or unlisted algorithm | Signer/validator rejects |
| 19 | Grant expired/revoked while service auth still valid | AS issues no AT and never calls `Sign` for that grant |
| 20 | Client-credentials caller requests user impersonation | AS enforces client type and rejects |
| 21 | JWT `kid` in trusted issuer JWKS with valid signature | RS verifies signature then validates claims/scope/policy |
| 22 | Unknown `kid` alongside attacker-supplied `jku` | RS refuses attacker JWKS |
| 23 | JWKS public key modified outside release pipeline | Change control / integrity alerts block or catch it |
| 24 | Valid signature, yet `aud` targets Billing | Orders RS rejects |
| 25 | OIDC ID token presented as OAuth access token | RS rejects token type/profile |
| 26 | JWT signature tampered by one byte | RS rejects |
| 27 | Routine rotation publishes new public key before signing | RS verifies new-key tokens cleanly during rollout |
| 28 | Signer switches alias to new key absent from JWKS | Canary blocks rollout or RS rejects; zero fail-open |
| 29 | Old public key remains valid for unexpired old tokens | RS verifies within overlap window policy |
| 30 | Private signing key compromised | Trust-set removal / denylist / runbook executes cleanly |
| 31 | OAuth client `private_key_jwt` signed with registered client key | AS verifies matching client, audience, and timestamps |
| 32 | OAuth client submits assertion signed with unregistered AS signing key | AS rejects client authentication |
| 33 | Client A assertion claims `sub=client-B` | AS enforces registered key/client binding and rejects |
| 34 | Client assertion past `exp` | AS rejects |
| 35 | Replayed client assertion `jti` within tracked window | AS rejects per replay policy |
| 36 | OAuth client key compromised while AS key untouched | Scoped to client key without falsely treating AS key as leaked |
| 37 | mTLS certificate-bound AT sent with wrong cert | RS rejects sender binding |
| 38 | mTLS client uses private key mismatching registered cert | AS/TLS handshake rejects |
| 39 | DPoP-bound AT request omits proof | RS rejects |
| 40 | DPoP proof signed by key mismatching `cnf.jkt` | RS rejects sender binding |
| 41 | DPoP proof carries wrong `ath`/`htu`/`htm` | RS rejects per profile |
| 42 | KMS `Sign` returns PermissionDenied | Issuance fails closed; denial audited |
| 43 | KMS `Sign` returns 503/timeout | Bounded retries; never falls back to dev PEM |
| 44 | KMS key disabled / pending deletion | Issuer halts signing with that key |
| 45 | KMS algorithm/key-type mismatch | Operation rejected; no downgrade |
| 46 | JWKS times out while RS holds valid cached trusted key | Verified per cache/trust policy; never skips signature checks |
| 47 | JWKS times out with no cached trusted key | RS rejects; never accepts unverified tokens |
| 48 | KMS `Sign` succeeds, AS DB issuance rolls back | Audit never falsely records `TOKEN_ISSUANCE_COMMITTED` |
| 49 | KMS audit sink lags and retries delivery | Durable evidence/IDs preserved and backlog alert triggers |
| 50 | Raw JWT/private key enters audit event | Redaction test catches and blocks |
| 51 | Operator holding `UpdateKeyPolicy` tries self-granting `Sign` | SoD/approval/guardrail blocks and alerts |
| 52 | Unauthorized `exec` inside signer pod harvests workload token | Caught by runtime/deployment privilege checks |
| 53 | Test workload attempts assuming prod signer role | Rejected by federation/IAM trust test |
| 54 | New principal granted `Sign` outside change window | Drift detection alerts and requires approval |
| 55 | `Sign` bound to broad alias that shifts to another key | Caught by provider-specific effective-permission tests |
| 56 | Tenant A requests JWT minted for Tenant B | Rejected by AS tenant policy; key isolation holds |
| 57 | Bulk unapproved key policy edit | Blocked by IaC/change-management gates |
| 58 | Break-glass role passes TTL | Access auto-expires with actor/case/approval trail |
| 59 | Signing key rotated; stale grants linger | Caught by recertification tests and revoked |
| 60 | Incident claim says "disabling KMS key invalidated all JWTs instantly" | Runbook/test verifies true RS trust/JWKS/`exp`/revocation behavior |

### 39.1. Multi-layer testing

- **Unit tests:** claims policy (scope/audience/subject/expiry/issuer), token type/key purpose, allowed algorithms, mappings.
- **IAM/KMS integration tests:** effective `Sign` vs `Export`/`Manage`, cross-env/tenant barriers, principal impersonation, policy drift, alias behavior.
- **JOSE/OAuth tests:** signature/key selection, JWT type/audience, client assertions, DPoP/mTLS proofs and registrations.
- **Concurrency/failure injection:** concurrent issuance vs revocation, KMS timeouts/dropped replies, rotation races, retries, partial audit outages.
- **Operational tests:** key disablement, JWKS overlap, compromise runbooks, break-glass expiry, monitoring alerts.
- **Privacy tests:** zero raw private keys, bearer/refresh tokens, client assertions, or sensitive signing inputs in logs, metrics, or traces.

### 39.2. Critical assertions

```text
assert only_trusted_signer_identity_can_use_prod_signing_key
assert resource_servers_cannot_call_KMS_Sign
assert signer_cannot_export_or_change_its_key_policy
assert tenant_or_issuer_cannot_be_chosen_from_untrusted_input
assert arbitrary_claims_are_never_signed_without_grant_authorization
assert mismatched_algorithm_or_key_purpose_is_rejected
assert KMS_error_never_triggers_weak_local_signing_fallback
assert signed_JWT_still_requires_aud_typ_iss_exp_scope_checks_at_RS
assert rotation_and_compromise_paths_have_distinct_trust_behavior
assert privileged_key_policy_changes_are_reviewed_and_audited
```

**A test proving "JWT signed and verified cleanly" does not prove the right service signed it, the grant was valid, or unauthorized callers lack signing access.**

## 40. Production checklist: private key authorization

1. **Key inventory:** Maintain an inventory of private keys, owners, purposes, environments, issuers, tenant/key versions, and cryptoperiods.
2. **Key custody:** Store keys non-exportable inside KMS/HSM where appropriate, or in secret stores covered by an explicit threat model.
3. **Key permissions:** Cleanly separate `Sign`, `Decrypt`, `Unwrap`, `Export`, `Rotate`, `Delete`, and `UpdatePolicy`.
4. **Signer-only:** Grant `Sign` on AS keys strictly to the dedicated AS signer workload.
5. **RS least privilege:** Provide APIs and gateways strictly with public verification keys, never AS `Sign`.
6. **Workload identity:** Assign dedicated signer identities with short-lived credentials and tight federation rules.
7. **Implicit privileges:** Audit who can assume roles, deploy the signer, exec into pods, or self-grant permissions.
8. **No self-grant:** Block policy administrators from granting `Sign` to themselves unapproved.
9. **Key alias governance:** Guard rotations and alias edits with approvals, auditing permissions evaluated under aliases.
10. **Issuer mapping:** Bind key references, issuers, algorithms, and token profiles in trusted configuration.
11. **Tenant isolation:** Prevent any tenant from coercing the signer into issuing claims/ATs for another tenant.
12. **Environment isolation:** Bar dev/staging workloads from accessing or being trusted as prod keys or issuers.
13. **Purpose isolation:** Separate AS signing keys from client assertion, DPoP, mTLS, and data-encryption keys.
14. **Claims policy:** Enforce grants, clients, subjects, `aud`, `scope`, `exp`, and `typ` inside AS before signing.
15. **No arbitrary sign endpoint:** Expose zero APIs accepting arbitrary caller JWT claims or signing inputs outside policy.
16. **JOSE implementation:** Rely on vetted JOSE libraries for encoding, JWS signing input framing, ES256, and RSA-PSS.
17. **Algorithms:** Enforce explicit allowlists and key-type bindings; reject `alg=none` and unknown algorithms.
18. **Public JWKS:** Publish public fields only from verified origins, namespacing `kid` by issuer.
19. **JWKS publishing control:** Protect who can update public trust sets with approvals and audits comparable to signer keys.
20. **Rotation plan:** Prepublish new public keys before signing cutover; overlap old verification keys and retire per TTL.
21. **Compromise runbooks:** Maintain distinct incident plans for raw key leaks vs `Sign` principal abuse.
22. **KMS outages:** Fail closed on issuance; never fall back to local PEMs, dev keys, or unsigned tokens.
23. **Auditing:** Record calling principal, key/version, algorithm, outcome, policy version, and correlation IDs without raw tokens.
24. **Policy changes:** Audit grants, alias changes, disable/delete actions, and signer deployments independently.
25. **Monitoring:** Alert on signing spikes, denied requests, unknown principals, unexpected key versions, and policy drift.
26. **Approval/JIT:** Require MFA, scoped access, expiry, and approvals for production policy changes, key disablement, and break-glass access.
27. **Client keys:** Enforce `private_key_jwt` public key registration plus client assertion `aud`/`exp`/replay checks.
28. **Sender proofs:** Keep mTLS/DPoP keys at the client; enforce sender binding on every RS request.
29. **Data key separation:** Never reuse AS signing keys for KMS encryption or DEK operations.
30. **Verification after signing:** Ensure RS checks `iss`, `aud`, `typ`, `exp`, `scope`, and owner/tenant/object authorization.
31. **Refresh/revocation:** Key authorization never substitutes for RT rotation, sender constraints, token lifetimes, or revocation.
32. **Negative tests:** Cover prod/staging isolation, RS signer denial, policy self-grant denial, arbitrary claims, cross-tenant misuse, and JWKS rotation.
33. **Compliance:** Where FIPS/HSM validation applies, verify exact module, version, and approved modes.
34. **Access reviews:** Recertify effective privileges after key rotations, staffing changes, and service retirements.
35. **Incident ownership:** Align responsibilities and SLAs across security, identity platform, key custodians, and app teams.

## 41. Frequently asked questions

**Q1. Does a non-exportable private key guarantee attackers cannot forge signed JWTs?**  
No. It stops **reading or copying key bytes**, yet any compromised principal holding `Sign` or an abusable signing endpoint can still produce valid signatures. You still need least-privilege key-use IAM and application-level issuance policies.

**Q2. Does a resource server verifying JWTs need private key permissions?**  
With **asymmetric JWS**, **no**. RS verifies using public keys from trusted JWKS or key stores—never distribute private keys to RSs just to verify. Under symmetric HMAC (`HS256`), verifiers hold the shared secret and can also generate valid MACs, requiring careful trust-boundary evaluation.

**Q3. Is granting `Sign` exclusively to the AS signer secure enough on its own?**  
Not yet. The AS signer must also enforce **grant/subject/client/audience/scope/type/expiry**, caller identity, key selection, and signing purpose. An endpoint blindly signing arbitrary JSON still turns KMS into a signing oracle.

**Q4. Who should hold `UpdateKeyPolicy`?**  
A small set of **security/key administrators** following approved workflows, separated from signing workloads and auditors. Anyone able to edit policies/grants or assume the signer role wields highly sensitive **indirect authority**.

**Q5. Can developers grant themselves `Sign` temporarily during debugging?**  
Never in production. Use **isolated dev/staging keys**, synthetic tokens, and least-privilege test sandboxes. Any genuine emergency requires scoped, time-bound, approved, and audited break-glass access.

**Q6. Is the private key signing OAuth client assertions the same as the access-token signing key?**  
No. In `private_key_jwt`, the **OAuth client** holds its private key to authenticate to the AS, while the **AS** uses an issuer-owned signing key to mint JWT ATs and ID tokens. Keep custody and purposes separate.

**Q7. Is a DPoP key an AS private key?**  
No. DPoP uses a **client-held proof-of-possession key**, binding access tokens to its public-key thumbprint per profile. AS signing keys hold completely different authority, and RS validates DPoP proofs per request.

**Q8. If an mTLS private key lives in an HSM, which APIs may the client invoke?**  
The HSM secures the key and runs TLS handshake private-key primitives, while OAuth API permissions depend on **client registration, access tokens, audience, scope, and RS authorization**. Holding a valid certificate never grants universal API access.

**Q9. Is `kid` a secret or a `Sign` credential?**  
No. `kid` is simply an **identifier** helping verifiers pick a key inside a trusted key set. Attackers can forge any `kid` inside unverified tokens; trust derives solely from issuer/JWKS configuration and signature verification.

**Q10. Does disabling a private key in KMS immediately invalidate all already-issued JWTs?**  
Typically **no**. Disabling in KMS stops **new signatures**, while RSs holding cached public keys keep validating existing tokens until `exp` or until a denylist/trust cutoff executes. Compromised keys require a dedicated RS enforcement rollout.

**Q11. Should you rotate to a brand-new key on every single access token issuance?**  
Generally no. Key rotation follows cryptoperiod/security policies and coordinated JWKS/RS rollouts. An AS signs many tokens per approved key lifetime, while individual `jti`, claims, and expiries vary per token.

**Q12. Can a single KMS key perform both `Sign` and `Decrypt`?**  
Depending on key type, algorithm, and provider it might technically be permitted, yet **architecturally** you should always separate signing keys from decryption keys by purpose. Never add `Decrypt` to a signer merely because both are private-key APIs.

**Q13. During key rotation, should the old public key be deleted from JWKS immediately?**  
For **routine uncompromised rotation**, retain the old public key until unexpired tokens expire per policy. For **compromised keys**, remove trust early alongside token revocation/denial while accepting documented availability impact.

**Q14. If KMS `Sign` returns 503, should we fall back to a local PEM?**  
Never introduce an uncontrolled secret fallback. Design **approved high-availability KMS/signer paths**; when no trusted signer is available, **stop issuing new tokens** while RSs continue verifying existing tokens per trust policy.

**Q15. Is using one signing key across multiple tenants always wrong?**  
Not inherently. Many multi-tenant systems use **one issuer key** paired with strict **tenant-bound issuance policies** and RS tenant/object authorization. Dedicated per-tenant keys further bound blast radius where threat models require it—the critical invariant is **preventing Tenant A from minting claims for Tenant B**.

**Q16. If KMS audits log `Sign` succeeded, does that prove the user got a valid access token?**  
No. It proves a **cryptographic operation** ran. The AS transaction may still fail, roll back, or revoke the grant afterward. Distinguish `KEY_SIGN_SUCCEEDED` from `TOKEN_ISSUANCE_COMMITTED` via correlation IDs.

**Q17. Can restricting KMS to one signature algorithm stop a compromised signer?**  
Algorithm allowlists are essential yet **insufficient**. Forged JWTs can use the exact right algorithm and approved key while carrying unauthorized `sub` or `scope`. Combine algorithm pinning with claims/grant policy and abuse detection.

**Q18. Why are JWKS edit permissions sensitive if public keys aren't secret?**  
Because RSs trust public keys published in verified JWKS. Altering JWKS lets attackers install **their own public key** matching a private key they control, effectively bypassing signature security. Guard JWKS publishing nearly as strictly as signer keys.

**Q19. Can KMS IAM natively restrict `Sign` by OAuth `aud` or `scope`?**  
Normally KMS signs raw bytes or digests based on key/principal/algorithm rules **without parsing OAuth claims like `aud` or `scope`**. Even where providers offer custom context conditions, the **application signing service** must enforce claims and grants explicitly.

**Q20. If a private signing key leaked, how can you tell real JWTs apart from attacker-signed JWTs?**  
Because both carry valid cryptographic signatures under the leaked key, **signature verification alone cannot distinguish them**. Rely on issuance ledgers, allowlists/denylists, immediate key trust removal, short TTLs, and incident-scoped revocation depending on AS/RS architecture.

## 42. Summary: control who may sign, what gets signed, and who trusts signatures

```mermaid
flowchart TD
    REQ[OAuth token issuance request] --> AUTH[Verify client/user/grant]
    AUTH --> DEC{Issuer, audience, scope, type, time policy?}
    DEC -->|Deny| REJECT[Reject + safe audit]
    DEC -->|Allow| CLAIMS[AS builds approved claims]
    CLAIMS --> SIGNER[Dedicated signing workload]
    SIGNER --> IAM{Allowed principal + key + Sign?}
    IAM -->|Deny| REJECT
    IAM -->|Allow| KMS[KMS/HSM non-exportable private key]
    KMS --> JWS[JOSE-compliant JWS signature]
    JWS --> TOKEN[Issued access token]
    TOKEN --> RS[Resource server uses trusted public JWKS]
    RS --> VERIFY{Signature + iss/aud/typ/exp valid?}
    VERIFY -->|No| REJECT
    VERIFY -->|Yes| POL[Scope + tenant + object policy]
    POL --> RESULT[Allow or deny resource operation]
    SIGNER --> AUD[Protected key-use + issuance audit]
    KMS --> AUD
```

**Authorizing private key usage** goes far beyond asking "can someone read a PEM file?" For AS JWT signing keys, you must govern **who holds `Sign`** as well as **who can self-grant `Sign`, edit key policies, repoint aliases, alter JWKS, or deploy signer code**. Non-exportable KMS/HSM keys curb key extraction, yet **do not enforce OAuth token authorization**; the AS must validate grants, issuers, audiences, scopes, profiles, lifetimes, and callers prior to requesting signatures.

A resilient architecture pairs a **dedicated signing workload, isolated workload identities, least-privilege IAM/key policies, environment/tenant/purpose separation, coordinated key/JWKS rotation, protected auditing, and tested incident runbooks**. Resource servers retain strictly trusted public verification keys while enforcing scopes and business permissions. Client assertions, DPoP, and mTLS rely on **client-held private keys** for distinct purposes and must never collapse into the AS signing boundary.

Finally, audit **both direct and indirect permissions**: a service denied `Sign` might still edit IAM, impersonate the signer, or tamper with JWKS. True security protects not just raw private key bytes, but **constrains and proves every exercise of the cryptographic authority those keys represent**.

## References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): protected headers, JWS signing inputs, and signatures.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS, `kid`, public/private key fields, and key usage.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signing/MAC algorithms, key types, and parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `sub`, `exp`, `jti`, and JWT validation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm/key trust, cross-JWT confusion, issuer/audience/typing.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `at+jwt` and access-token issuer/resource validation.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, grants, token endpoint, scopes, and client authentication.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): client assertion JWTs, issuer/subject/audience/expiry/signatures.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer/JWKS/introspection/token-endpoint metadata.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token security, sender-constrained credentials, and client protections.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client private keys/certificates and sender binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): client-held proof keys, `cnf.jkt`, proof verification, and replay defenses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token state/RS validation and introspection caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation semantics and grant/token lifecycle.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): authorization-code binding and client verifiers.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycles, cryptoperiods, key usage, protection, and distribution.
- [NIST SP 800-130 — Framework for Designing Cryptographic Key Management Systems](https://csrc.nist.gov/pubs/sp/800/130/final): key management system design, roles, policies, and security architecture.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): AC least privilege, audit/accountability, and change controls.
- [NIST Cryptographic Module Validation Program (CMVP)](https://csrc.nist.gov/projects/cryptographic-module-validation-program): validated cryptographic modules and boundary/mode verification.
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html): key custody, storage, usage, access control, and rotation.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): workload secrets, distribution, auditing, and rotation.
- [OWASP JSON Web Token for Java Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html): JWT validation, algorithms, storage, and pitfalls.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth client/token security, PKCE, and server trust boundaries.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): security event logging, secret redaction, and audit protection.
