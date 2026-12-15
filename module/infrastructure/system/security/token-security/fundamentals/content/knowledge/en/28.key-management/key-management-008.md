# Key revocation

## Learning Objectives

After this lesson, you will be able to:

- Explain **key revocation** in token management: revoking the ability to **use a key for signing/encryption/authentication** and/or withdrawing **verifier trust** in the revoked key.
- Distinguish **planned key rotation**, **disabling a signing key**, **revoking verification trust**, **token revocation**, and **certificate revocation**; never use these terms interchangeably.
- Analyze the impact when an **HS256 HMAC secret**, **RSA/ECDSA/EdDSA private signing key**, **client authentication key**, **mTLS certificate key**, **DPoP key**, or encryption key is compromised.
- Describe how **JWKS**, issuer metadata, **`kid`**, JWK thumbprints, key statuses, and Resource Server (RS) caches affect the ability to reject JWTs.
- Design emergency workflows: detection → containment → stop signing → withdraw trust → replace key → block forged tokens → verify at every RS → investigate and recover.
- Understand the limits of **RFC 7009 token revocation**, **RFC 7662 introspection**, **CRL/OCSP**, and HSM/KMS **DisableKey/DeleteKey** APIs with respect to key revocation.
- Establish controls for **admin authentication, dual control, key registries, event propagation, fail-closed behavior, safe rollbacks, auditing, and SLOs**.
- Build negative tests, Java/Spring pseudocode, Mermaid diagrams, and checklists for real-world OAuth 2.0/OIDC systems.

## 1. What is key revocation?

In OAuth 2.0/OIDC, an Authorization Server (AS) may sign **JWT access tokens**, **OIDC ID tokens**, or JWT assertions with a **signing key**. A Resource Server or Relying Party (RP) verifies the signature using the corresponding key.

**Key revocation** is the administrative decision and action to **terminate usage rights or trust in a key** when it is no longer policy-compliant, suspected exposed, misused, or must be withdrawn from the system.

For asymmetric signing keys, separate two actions:

1. **Stop signing:** the AS/HSM/KMS no longer uses private key K-old to create JWT signatures.
2. **Remove verification trust:** RSs/RPs no longer accept signatures tied to K-old, even for unexpired tokens, if incident policy requires it.

Example:

~~~text
10:00  AS signs JWT T using private key K-old.
10:05  Security admin disables K-old in KMS.
10:06  Attacker still holds a leaked copy of private K-old.
10:07  Orders RS still caches public K-old from JWKS.
10:08  Attacker self-signs a forged JWT with K-old.
10:09  Orders RS may accept the forged JWT while still trusting K-old.
~~~

**`DisableKey` in KMS does not revoke the public verification key cached by RSs.** An implementation that only stops signing at the AS does not guarantee blocking forged tokens.

### Key revocation is not necessarily about a single specific token

If one JWT T leaks while the private signing key stays safe, you typically need **token revocation/denylisting**, not revoking the entire issuer's signing key.

Conversely, if the **private signing key** leaks, attackers can mint arbitrary forged JWTs with self-chosen **`jti`, `sub`, `scope`, `exp`** within parser limits. Blocking T's `jti` alone is insufficient; you must revoke the **trust anchor** — the key itself.

## 2. Trust boundaries of a signing key

~~~mermaid
flowchart LR
    AS["Authorization Server"] -->|"Request Sign after grant/scope checks"| HSM["HSM/KMS: private signing key"]
    HSM -->|"Signature"| AS
    AS -->|"Signed JWT"| C["OAuth Client"]
    C -->|"Bearer JWT"| RS["Orders Resource Server"]
    JWKS["Trusted JWKS: public verification key"] -->|"Public key, kid"| RS
    RS --> AUTH["Verify signature and check iss/aud/exp/scope"]
    ADM["Security Admin"] -->|"Disable signing"| HSM
    ADM -->|"Revoke verification trust"| REG["Key trust registry / policy"]
    REG -->|"Trusted revocation state"| RS
~~~

Division of responsibilities:

| Component | What It Controls | What Must NOT Be Assumed |
|---|---|---|
| **AS Token Service** | Token issuance decisions, selecting active signing key and claims. | One key can sign any token type/issuer unrestrictedly. |
| **HSM/KMS** | Stores keys, enforces Sign/Disable per IAM and key policy. | `Disable Sign` automatically fixes all JWKS/verifier caches. |
| **JWKS Publisher** | Distributes **public verification keys** by issuer. | Dropping key from JWKS instantly makes offline RSs forget it. |
| **RS/RP** | Trusts only keys of valid issuers/profiles; checks signature and claims. | A validly signed token is always authorized for access. |
| **Key/Incident Administrator** | Approves, executes key revocation, and tracks propagation. | Can assume all RSs adopted the new state without proof. |
| **OAuth Client** | Presents tokens to intended resources. | Knowing `kid` or public key grants token-minting rights. |

**Critical boundary:** a signed self-contained JWT is verified **offline** by the RS. The AS does not participate in every request. Thus, the AS has no automatic “remote kill switch” revoking all JWTs at RSs unless RSs implement a trust/state-update mechanism.

## 3. How do rotation, revocation, and destruction differ?

| Operation | Behavior | When Used | Impact on Old JWTs |
|---|---|---|---|
| **Normal rotation** | Generate K-new, stop signing K-old, retain public K-old until old tokens expire. | Key schedules, algorithm upgrades, key age limits. | Old JWTs stay valid per `exp`/policy. |
| **Disable Sign** | Stops AS/KMS from signing new tokens with private K-old. | Decommissioning or initial containment step. | Old JWTs can still verify at RS via public K-old. |
| **Revoke verification trust** | RSs/RPs reject K-old signatures per trusted state/registry. | Key compromise, misuse, mandatory policy change. | Can invalidate tokens en masse **before `exp`**. |
| **Revoke token/grant** | Blocks specific tokens or tokens/issuance under a grant. | Token theft, RT reuse, account compromise. | Depends on denylist/introspection and RS cache. |
| **Destroy private key** | Deletes key material/capability per procedure. | End of lifecycle/retention or appropriate incidents. | Does not erase copies stolen by attackers or public keys at RSs. |
| **Revoke certificate** | CA/organization marks cert untrusted via CRL/OCSP/policy. | mTLS/TLS/PKI based on X.509. | Effective only if verifiers check chain/revocation per profile. |

### Routine rotation vs. emergency revocation

In **planned rotation**, keeping K-old verify-only lets legitimate tokens keep working. When K-old's **private component leaked**, keeping trust to avoid downtime lets attackers forge JWTs.

~~~text
Routine:
    K-new = ACTIVE_SIGNING
    K-old = VERIFY_ONLY -> RETIRED after token TTL

Compromise:
    K-old = SIGN_DISABLED + TRUST_REVOKED
    K-new = ACTIVE_SIGNING once clean and RSs ready
    RS must stop verifying with K-old
~~~

Do not assume key revocation must always invalidate every session, grant, or refresh token. Conversely, **blocking old signatures does not stop attackers from requesting new tokens** if underlying credentials/grants also leaked. Incident scope must be analyzed separately.

## 4. When does a key need to be revoked?

Common triggers:

- **Private signing key** exposed in repositories, backups, container images, logs, tickets, or partner channels.
- **HS256 HMAC secret** leaked from the AS or a verifying RS.
- HSM/KMS **Sign permission** hijacked or signer abused to sign out-of-policy claims.
- Changes in **trusted issuer/key ownership**, key issued for the wrong purpose, or deprecated algorithms.
- Discovery that a key used a **weak RNG/fixed seed**, undersized modulus, or ECDSA nonce flaw risking private key recovery.
- **OAuth client** `private_key_jwt` key loses control; client auth key revocation may be needed.
- Workload **mTLS certificate/key** leaked; requires handling both certificate trust and certificate-bound tokens.
- Client **DPoP key** stolen; access tokens bound to that key may need revocation.
- Unauthorized key usage **even before raw private key exfiltration is confirmed**.

### Classifying evidence and scope

| Event | Attacker Capability | Primary Action |
|---|---|---|
| Single **Bearer AT** copied | Replay unexpired token; cannot mint new JWTs. | Scoped AT/grant revocation; do not revoke signing key by default. |
| **AS private key** copied | Forges arbitrary JWTs within RS-accepted algorithms/trust. | Emergency revoke signing/verification trust, rotate key, investigate. |
| **RS public key** published | Public keys are meant to be public; zero signing power. | Do not revoke solely for being read; check for key spoofing if suspicious. |
| **HS256 secret** leaked at RS | Forges HMAC JWTs anywhere sharing the secret. | Revoke/rotate shared secret at all affected verifiers. |
| Only **KMS Sign IAM role** abused | Can request signatures without necessarily extracting private bytes. | Block caller, audit signed requests, consider replacing key if risk uncontained. |
| **Client `private_key_jwt` key** leaked | Impersonates OAuth client to the AS. | Revoke client key/trust, recover credentials, assess related ATs/grants. |
| **CA/mTLS client key** leaked | Impersonates certificate holder per trust/profile. | PKI/certificate revocation and token-binding controls. |
| **JWE decryption key** leaked | Decrypts captured/copied ciphertexts. | Rotate/revoke decryption capability, assess confidentiality breach. |

**Not every “key” is an AS signing key.** Determine key purpose, storage location, issuer/client, and which systems trust or use it.

## 5. How key revocation affects different token types

| Credential Type | Which Keys Does It Involve? | What to Check on Revocation? |
|---|---|---|
| **JWT access token** | AS signing key, possibly sender-binding key. | Do RSs still trust signing key? AT unexpired? State/denylist/DPoP? |
| **Opaque access token** | Usually a reference token; RS does not verify JWT signature. | AS introspection/lookup and issuance stay up; key revocation may hit AS/client auth without making opaque ATs inactive. |
| **Refresh token** | Usually AS-managed, opaque or protected internally. | Signing-key revocation does not revoke RT families; close issuance path if risky. |
| **OIDC ID token** | OP signing key; RP holds public verifier keys. | Do RPs still accept old ID tokens? Have apps created local sessions already? |
| **Client assertion `private_key_jwt`** | Client private key; AS holds public key or JWKS. | AS stops accepting client key; handle replay/credential rotation. |
| **mTLS-bound AT** | Token bound to client certificate thumbprint. | Verify mTLS cert/trust and binding; revoke AT if key leaked. |
| **DPoP-bound AT** | Token bound to DPoP public key thumbprint. | If DPoP private key leaks, revoke bound ATs and switch to a new key. |
| **JWE token** | Key agreement/encryption/decryption key. | Exposed key hits confidentiality; signing trust is a separate decision. |

### An easily missed principle

If the **AS signing private key** leaks, revoking trust in it stops RSs from accepting forged JWTs. Yet if **refresh tokens** or **client secrets** also leaked, attackers can still ask the AS to issue new JWTs under K-new unless the issuance path is shut off.

**Key revocation and token/grant revocation are complementary controls, not subsets of each other.**

## 6. Why merely removing a key from JWKS is insufficient

**JSON Web Key Set (JWKS)** (RFC 7517) is a key representation/distribution format. It is **not an instant revocation sync protocol** across all RSs.

An issuer has:

~~~text
issuer = https://identity.example.test
jwks_uri = https://identity.example.test/.well-known/jwks.json
kid = as-ps256-2026-10
~~~

After the AS removes public key K-old from JWKS, RSs may still:

- Hold a **JWKS cache TTL** with time remaining.
- Refresh only on unknown `kid`s; K-old JWTs carry a **known `kid`**, so no refresh triggers.
- Experience an outage unable to reach the JWKS endpoint.
- Use local public keys provisioned at deployment rather than fetching JWKS dynamically.
- Have newly started instances/gateways loading an old key-set snapshot.
- Have hardcoded key trust directly in code/environment instead of JWKS.

~~~mermaid
sequenceDiagram
    participant IR as Incident Admin
    participant AS as AS/JWKS
    participant RS1 as Orders RS - stale cache
    participant RS2 as Payments RS - fresh cache
    participant X as Attacker holding K-old

    RS1->>AS: Fetch JWKS containing public K-old
    AS-->>RS1: Cache K-old
    IR->>AS: Disable private K-old, remove from JWKS
    AS->>AS: JWKS has only K-new
    RS2->>AS: Refresh JWKS
    AS-->>RS2: K-old gone
    X->>RS1: Forged JWT signed K-old
    Note over RS1: Still caches K-old if revoke state not applied
    RS1-->>X: Risk of accepting if checking only signature/claims
    X->>RS2: Forged JWT signed K-old
    RS2-->>X: Rejects: K-old untrusted
~~~

For **emergency revocation**, you need a trusted state mechanism such as **key identifier/fingerprint denylists, trust epochs, policy/config deployments, push events, JWKS cache invalidation**, or a combination, tailored to topology and SLOs.

### Public keys remain public after revocation

Revocation does not “erase the public key from the Internet”. Public keys once published in JWKS may sit in logs/caches. What must be guaranteed is that **verifiers stop treating it as a trusted verification key** for current token purposes.

## 7. Key identity: `kid` alone is insufficient for revocation status

**`kid`** is a JOSE key identifier typically carried in the JWS protected header. It aids key selection, yet:

- Arrives inside the token, so **never self-proves trust**.
- Can collide across issuers.
- May be accidentally reused when key material changes.
- Is not required by JWK specs to be globally unique.
- Can contain malicious payloads if fed unsafely into filesystem paths, SQL, or URLs.

A revocation record should bind:

~~~text
issuer_id
key_fingerprint / trusted public JWK thumbprint
kid within issuer scope
key_type, algorithm, key_use / purpose
environment or trust domain
revocation_generation
effective_at, reason, incident_id
~~~

### Fingerprint/JWK thumbprint

**RFC 7638** defines computing a **JWK Thumbprint** from canonicalized specified JWK members. Thumbprints identify public key material far more stably than `kid` alone when applied properly.

If one key was registered under multiple `kid`s, incident responders must block **every alias and every issuance/verification path** tied to that exact key material.

**Never take a client-supplied thumbprint as proof of issuer.** Compute/look it up from a **trusted key registry or trusted JWKS**, bound to issuer and key purpose.

### Avoid revoking the wrong key

If Issuer A and Issuer B both use `kid=key-1`, revoking Issuer A's key must never disable Issuer B's key just by matching `kid`.

Conversely, if an attacker re-registers the **exact same private/public key material** under a new `kid`, the system must never treat it as a clean key. Distinguish **key-material identity** from **`kid` labels**.

## 8. Key state model: signing and verification are two axes

A single **ACTIVE/REVOKED** enum usually fails to express signing key states cleanly. For JWT/JWS, separate:

- **Signing capability:** may the AS/KMS create new signatures with K-old?
- **Verification trust:** may RSs/RPs accept signatures tied to K-old?

| Signing Capability | Verification Trust | Scenario |
|---|---|---|
| **DISABLED** | **NOT_YET_TRUSTED** | Newly generated key, not yet put into service. |
| **ENABLED** | **TRUSTED** | Key signs new JWTs and RSs may verify them. |
| **DISABLED** | **TRUSTED** | Normal rotation: stop signing old key, old tokens still verify. |
| **DISABLED** | **REVOKED** | Key compromise: block signing and revoke trust urgently. |
| **ENABLED** | **REVOKED** | Conflicting state: signer emits tokens RSs must reject. |

~~~mermaid
flowchart TD
    A["PREPARED / not signing"] --> B["ACTIVE_SIGNING + TRUSTED_VERIFY"]
    B --> C["SIGN_DISABLED + TRUSTED_VERIFY"]
    C --> D["RETIRED / trust removed after normal TTL"]
    B --> E["EMERGENCY: SIGN_DISABLED + TRUST_REVOKED"]
    C --> E
    E --> F["REPLACED BY CLEAN KEY"]
    E --> G["DESTROY / FORENSIC RETENTION per policy"]
~~~

**Never flip compromised key material back to ACTIVE to fix an outage.** Restore service with a fresh key, fresh credentials/grants where needed, and a controlled trust workflow.

### Versioning revocations

An internal record may contain:

~~~json
{
  "issuer": "https://identity.example.test",
  "key_id": "as-ps256-2026-10",
  "public_key_thumbprint": "EXAMPLE_TRUSTED_FINGERPRINT",
  "purpose": "oauth-access-token-signing",
  "signing_state": "DISABLED",
  "verification_state": "REVOKED",
  "generation": 19,
  "incident_id": "INC-EXAMPLE-874"
}
~~~

This is **not a standard JWK schema**, merely a governance registry example. Fingerprints must be computed from trusted public keys, never copied verbatim from unverified input.

Generation/version must be **monotonic**: a late `generation=18` event must never overwrite a `generation=19` revoked state. Refreshing JWKS from a stale cache must never resurrect the key either.

## 9. Key compromise response playbook

~~~mermaid
flowchart TD
    D["Detect suspected private signing key exposure"] --> I["Create incident ID, preserve evidence safely"]
    I --> S["Identify issuer, purpose, fingerprint, and RS coverage"]
    S --> P{"Admin has permission and approval?"}
    P -->|No| E["Escalate and contain within available permissions"]
    P -->|Yes| X["Disable Sign, isolate signer/callers"]
    X --> R["Commit TRUST_REVOKED in authoritative registry"]
    R --> K["Generate/activate clean key after checking issuance policy"]
    K --> V["Push revoke config, update trusted JWKS and caches"]
    V --> T["Verify each RS rejects K-old"]
    T --> Q{"All targets meet SLO?"}
    Q -->|No| C["Emergency block, escalate, retry propagation"]
    C --> T
    Q -->|Yes| Z["Clean recovery, audit, postmortem"]
~~~

### Triage

Document:

1. **Issuer/trust domain:** AS/OP key, OAuth client key, CA key, or DPoP device key?
2. **Key identity:** `kid`, JWK thumbprint, alg/kty, key handle, and version.
3. **Evidence:** key copied, IAM Sign abused, or just a single AT stolen?
4. **Scope:** JWT token types, RS/RPs, tenants, clients, and token TTLs.
5. **Timeline:** suspected compromise time, last-good-signing, JWKS cache TTLs.
6. **Controls:** who holds rights to disable Sign, revoke Verify, and approve escalation.
7. **SLO:** how fast AS must stop signing and RSs must reject old signatures.
8. **Forensics:** signing logs, client grants, API actions, and related key copies/backups.

Never paste private keys into tickets/chats. Reference evidence safely via **key handles, fingerprints, file provenance, and audit records**.

### Containment

- Disable KMS Sign or revoke compromised IAM roles/callers.
- If key bytes may have leaked, withdraw **verification trust**, not merely disable the signer.
- Block re-registering the same key material under a different `kid`.
- Isolate any system issuing tokens with wrong scope/audience.
- If RTs/client credentials were also stolen, handle the grant/issuance path separately.
- Inspect used tokens and assess unauthorized data access.

### Recovery

Generate a clean key in a clean environment; register issuer, purpose, alg, `kid`; publish the public key via trusted JWKS; verify RS readiness, negative tests, and Sign rights; issue new tokens under clean grants/policy; never reactivate compromised K-old.

## 10. Races between revocation and token issuance

In distributed systems, this race can happen:

~~~text
A: signer checks K-old is ACTIVE.
B: admin commits SIGN_DISABLED + TRUST_REVOKED.
A: uses stale check and completes a K-old signature.
C: RS has not received the event yet and verifies K-old.
~~~

Use **generation fencing** or equivalent consistency guarantees:

~~~text
TOKEN ISSUANCE:
    check grant/client/resource policy
    select allowed signing key for issuer/purpose
    check current key generation/active state
    sign only with authorized KMS Sign capability
    confirm issuance state according to concurrency contract

KEY REVOKE:
    disable signing capability
    commit trusted revocation state + generation
    write audit + durable propagation event
    trigger verifier trust removal

RESOURCE SERVER:
    verify signature under issuer-specific key trust
    reject keys locally marked REVOKED
    validate aud/type/exp/scope/permission
~~~

A single ACTIVE check before enqueueing a signing job **is insufficient** if the queue executes post-revocation. KMS disable and signer state gating must coordinate.

### Race with JWKS fetch

~~~text
T1: RS is mid-fetch of an older JWKS containing K-old.
T2: RS receives TRUST_REVOKED(K-old, generation=42).
T3: Old JWKS response arrives afterward containing K-old.
~~~

**The RS must not reinstall K-old as TRUSTED** when its local revocation generation is newer. Revoked state must persist across restarts or sync from the authoritative source before accepting tokens in sensitive trust domains.

## 11. Propagating revocation to multiple Resource Servers

When the AS revokes a signing key, enforcement points may include:

- Resource Servers verifying JWTs offline.
- API Gateways, BFFs, authentication sidecars, or service mesh policies.
- Relying Parties verifying OIDC ID tokens when keys are shared.
- Offline jobs, edge nodes, or batch consumers holding JWKS snapshots.
- Client `private_key_jwt` trust registries when a client key is revoked.
- mTLS/certificate verification infrastructure if the incident involves PKI.

### Pull via JWKS

RSs fetch JWKS using HTTP caching. This works well for planned rotation, yet **does not guarantee immediate revocation enforcement** when a key leaks.

### Push via a trusted control channel

~~~text
Authoritative Key Revocation Registry
    |
    | authenticated event / durable outbox
    v
Message Broker / Policy Distribution
    |
    +--> Orders RS / auth library
    +--> Payments RS
    +--> API Gateway / edge
    +--> OIDC RP (if affected)
    +--> Offline workers (snapshot/reconciliation)
~~~

If using a local key denylist, key by **issuer + trusted public key fingerprint + purpose**, never solely by the JWT's self-declared `kid`.

~~~text
if keyTrustRegistry.isRevoked(
    trustedIssuer,
    verifiedKeyFingerprint,
    expectedTokenPurpose
):
    REJECT_TOKEN
~~~

Resolving **`verifiedKeyFingerprint`** must use key material from the trusted issuer registry, never a header sent by an attacker.

### When an RS is offline

An RS that missed events while offline needs **replay, snapshot sync, or reconciliation** before relying on stale state. If an instance risks still accepting compromised K-old, temporarily halt sensitive traffic per containment policy. Never run on stale trust indefinitely just for availability.

## 12. Event ordering, idempotency, and cache consistency

Brokers can deliver messages multiple times or out of order. Revocation consumers must be **monotonic and idempotent**.

Illustrative internal event:

~~~json
{
  "event_id": "evt-example-432",
  "incident_id": "INC-EXAMPLE-874",
  "issuer": "https://identity.example.test",
  "key_id": "as-ps256-2026-10",
  "public_key_thumbprint": "EXAMPLE_KEY_THUMBPRINT",
  "purpose": "oauth-access-token-signing",
  "verification_state": "REVOKED",
  "generation": 42,
  "effective_at": "2026-11-23T00:00:00Z"
}
~~~

**Not an RFC 7517/7009 schema.** Events must never carry private keys or HMAC secrets.

Consumer pseudocode:

~~~text
function applyRevocationEvent(event):
    authenticateEventSource(event)
    verifyIssuerPurposeAndSchema(event)

    key = trustedRegistry.resolveFingerprint(
        issuer=event.issuer,
        keyId=event.key_id
    )

    if key.fingerprint != event.public_key_thumbprint:
        REJECT_AND_ALERT()

    local = localRevocationState(key)

    if local.generation >= event.generation:
        ACK_DUPLICATE_OR_STALE()
        return

    atomically:
        persistRevokedState(key, event.generation)
        invalidateAffectedJwksAndJwtCaches(key)
        blockAliasesWithSameKeyMaterial(key)

    ACK_APPLIED_GENERATION(event.generation)
~~~

**Broker delivery ACK differs from applied-generation ACK**: delivering a message does not prove the RS updated its validator.

### Never restore revoked keys from cache

- Stale JWKS caches must never overwrite newer deny state.
- Persist revoked fingerprints/generations across restarts.
- Older policy bundle versions must never downgrade REVOKED back to TRUSTED.
- If a registry/trust entry ever had to be reverted in extraordinary cases, require a fresh change-approval workflow; for key compromise, issue **new** key material rather than reopening K-old.
- Run periodic reconciliation and alert on queue lag, missed events, and stale instances.

## 13. Key revocation admin APIs are a separate interface

**OAuth RFC 7009** defines client requests to revoke tokens, **not** a standard admin endpoint to revoke an AS signing key. Below is a hypothetical internal API:

~~~http
POST /admin/security/key-revocations HTTP/1.1
Host: admin.identity.example.test
Authorization: Bearer EXAMPLE_ADMIN_ACCESS_TOKEN
Content-Type: application/json
Idempotency-Key: inc-example-874-kold

{
  "incident_id": "INC-EXAMPLE-874",
  "issuer": "https://identity.example.test",
  "purpose": "oauth-access-token-signing",
  "key_id": "as-ps256-2026-10",
  "public_key_thumbprint": "EXAMPLE_KEY_THUMBPRINT",
  "requested_actions": [
    "DISABLE_SIGN",
    "REVOKE_VERIFICATION_TRUST"
  ],
  "reason_code": "SUSPECTED_PRIVATE_KEY_EXPOSURE"
}
~~~

Requests must traverse HTTPS with strong admin authentication and server-side issuer/target/approval checks. An idempotency key is not proof of authorization.

### Operation accepted is not enforced

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /admin/security/key-revocations/op-example-25

{
  "operation_id": "op-example-25",
  "status": "PROPAGATING",
  "signing_disabled": true,
  "trust_revocation_committed": true,
  "required_verifiers": 5,
  "confirmed_verifiers": 2
}
~~~

**Set `signing_disabled=true` only after KMS/signing policy has actually blocked Sign.** HTTP 202 does not prove all RSs have applied the trusted revocation state.

### Failures to distinguish

| Condition | Proper Behavior |
|---|---|
| Unauthenticated admin | 401, disclose zero sensitive info. |
| Admin lacks issuer/tenant/action permission | 403, do not revoke. |
| Missing dual approval when required by policy | Refuse bulk key revocation. |
| Same idempotency key with different payload | 409/conflict. |
| Key already revoked | Idempotent response; never auto-re-enable. |
| KMS `DisableKey` fails | Do not report signing disabled. |
| Authoritative registry commit fails | Do not report trust revocation committed. |
| Propagated to only some RSs | `PROPAGATING`/`PARTIALLY_ENFORCED`. |
| RS still accepts K-old signatures | Alert and contain; do not report `ENFORCED`. |

An admin operation may need to execute **two distinct administrative steps**: disabling the signing key and revoking verifier trust. Each step requires its own evidence.

## 14. Admin permissions and preserving evidence

Key revocation can strip access from masses of legitimate users before token expiry. The management plane requires commensurate protection:

- RBAC/ABAC scoped by issuer, environment, tenant, key purpose, and operation type.
- **MFA/step-up**, JIT elevation, or monitored break-glass per risk policy.
- **Dual control** for wide-blast key rotation/revocation and high-impact production actions.
- Separate **Generate, Activate, Sign, Disable, Revoke Trust, Destroy**.
- Never rely on the UI hiding other issuers; enforce on the backend.
- Protect against CSRF if admin consoles use cookies, and forbid side effects on GET endpoints.
- Bind idempotency keys to actor/target/payload using transactions/unique constraints.
- Restrict metadata readable by admins to prevent key/tenant enumeration.
- Maintain audit logs with retention and tamper protection.

Suggested audit record:

~~~text
incident_id / operation_id
actor_id / approver_id
issuer / environment / purpose
key_handle / kid / trusted fingerprint
previous_signing_state / previous_verification_state
new_signing_state / new_verification_state
generation / effective_at / committed_at
affected_verifier_set / applied_generation_ack
reason_code / change_reference / result / exceptions
~~~

**Never write private keys, HMAC secrets, full raw tokens, or admin credentials into audits/logs.** Fingerprints remain operationally sensitive identifiers, so restrict read access.

### Idempotent does not mean undoing an incident record

Repeating the same request with a valid idempotency key must return the same operation/state without creating duplicate decisions. If a caller alters target or `requested_actions` while reusing an old key, return a conflict. Revoking a compromised key must be **monotonic**; retries must never reopen it.

## 15. Revoking an HS256 shared secret

With **HS256**, the AS and Resource Servers share the same secret K to create and verify HMACs. Hence **any RS knowing K can forge valid tags**, not just verify them.

~~~mermaid
flowchart LR
    AS["AS holds secret K"] -->|"HS256 JWT"| C["OAuth Client"]
    C --> O["Orders holds K"]
    C --> P["Payments holds K"]
    X["Attacker steals K from Orders"] -.->|"Forge HS256 JWT"| P
~~~

When the secret leaks:

1. Disable signing new tokens with K-old at the AS.
2. Stop trusting K-old at **every RS** holding that secret, including gateways/replicas.
3. Generate K-new via CSPRNG/KMS with sufficient entropy per JWA and security policy.
4. Distribute K-new via secret manager, never Git/logs/URLs.
5. Check caches/process memory/config snapshots and all aliases of K-old.
6. Investigate possible forged tokens, abused permissions, and accessed data.
7. Reissue tokens, fix the leak vector, and measure enforcement SLO.

**An `oct` JWK with a `k` field is a symmetric secret; never publish it in a public JWKS.** If multiple verifiers span separate trust domains, consider asymmetric signing.

One secret might be registered under multiple `kid`s; key revocation must cover the **exact key material**, not merely one `kid` label.

## 16. Revoking RSA/ECDSA/EdDSA private signing keys

In asymmetric signing, the AS holds the private key while RSs need only the public key. **A public key appearing in JWKS is normal**, not proof of a signing key compromise.

If private K-old is stolen:

- Attackers can sign forged JWTs accepted by RSs still trusting public K-old.
- Attackers can invent fresh **`jti`**s: denylisting previously seen token IDs is insufficient.
- Attackers can backdate **`iat`** prior to compromise detection, so real tokens cannot be identified by `iat` alone.
- Attackers can fabricate scopes/subjects/audiences accepted by parser/verifier limits.

You must **stop Sign and withdraw trust**, while blocking re-registration of the same key material under another `kid`.

An independent **authoritative issuance ledger** can help identify AS-issued tokens, provided it has proper integrity, lifecycle, and online checks. Never treat claims signed by a compromised key as sole proof of legitimacy.

### Common mistake

~~~text
if jwt.iat < incidentDetectedAt:
    accept token signed with compromised K-old
~~~

Wrong because an attacker holding K-old can also sign tokens with a backdated `iat`. Key trust policies must check fingerprint/status **independently of JWT content**.

## 17. Revoking OAuth client authentication keys: `private_key_jwt`

In **`private_key_jwt`**:

- The OAuth client holds a private key to sign **client assertions**.
- The AS holds the client's public verification key/JWKS to verify client authentication.
- When the client's private key leaks, attackers can impersonate the client at the token endpoint.

**This does not necessarily require revoking the AS's own signing key.** Handle the client-authentication key/registration:

1. Identify `client_id`, trusted public key fingerprint, key registration, and issuer.
2. Block the AS from accepting assertions signed with K-old.
3. Client generates K-new and updates registration/JWKS via an authenticated channel.
4. Confirm old client assertions fail; new assertions validate `iss`/`sub`/`aud`/`exp`/`jti` per profile.
5. Review ATs/grants issued during the compromise window; revoke/deny as needed.
6. Check client scopes/resources, key custody, token endpoint logs, and replay defenses.
7. Never retain public K-old in trusted client keys indefinitely.

**Client assertions are for the AS token endpoint, not access tokens for RSs.** Revoking a client's key does not automatically make issued ATs inactive; that is a separate token/grant revocation decision.

## 18. mTLS certificates, DPoP keys, and X.509 revocation

### mTLS client certificate key

An OAuth client may use mTLS to authenticate to the AS. Access tokens can also be bound to the client certificate thumbprint per RFC 8705.

If the certificate's private key leaks:

1. Revoke/remove the certificate from trusted client-authentication policy.
2. Issue a new certificate and private key in a clean environment.
3. Verify the AS stops authenticating the client with the old certificate.
4. Verify RSs enforce mTLS sender-binding on issued ATs.
5. Revoke related ATs/grants per threat model; tokens bound to the old thumbprint do not automatically transfer to the new certificate.
6. Audit PKI, CA policies, certificate stores, and caches.

**Certificate revocation and JWT signing-key revocation are not a single operation.** Both certificate-status validation and resource-token lifecycle may be needed.

### CRL/OCSP work only within PKI validation

**CRL (Certificate Revocation List)** and **OCSP (Online Certificate Status Protocol)** belong to **X.509 PKI**. They reject revoked certificates only when the verifier actually performs chain/status validation per policy.

An RSA public key published as a **raw JWK** has no CRL/OCSP by itself. If RSs rely solely on trusted JWKS, you need a dedicated key-trust/JWKS revocation mechanism; never assume OCSP revokes every signing JWK.

### DPoP client key

DPoP proofs are signed by the client for the **current request**; access tokens can carry the confirmation key thumbprint.

If a DPoP private key leaks, an attacker holding both token and key can produce valid proofs. You must:

- Revoke access tokens bound to the leaked key per AS/registry capability.
- Generate a new DPoP key; issue new tokens with the new thumbprint.
- RS continues enforcing proof signatures, **`htm`, `htu`, `iat`, `jti`, replay/nonce, and key binding** per RFC 9449.
- Protect client runtime/storage, limit scopes, and monitor replay.

**A client's DPoP key is not the AS signing key.** Never revoke all AS JWT signing keys just because one device lost its DPoP key.

## 19. Opaque tokens, refresh tokens, and OIDC sessions

### Opaque access tokens

With opaque ATs introspected by RSs at the AS, active status is governed per token/grant. The AS revoking a **JWT signing private key** does not automatically turn opaque ATs `active=false` absent a policy link.

If internal opaque tokens use MAC/encryption under another key, revoking that key can stop the AS from decrypting/looking them up; understand the real implementation format rather than guessing from the word “opaque”.

### Refresh tokens

Refresh tokens are normally used at the AS token endpoint, not as ATs at RSs. **Key revocation does not automatically lock RT families.** If attackers hold an RT, client secret, or session, they can keep requesting new ATs signed with K-new while the grant/issuance path stays open.

Address **RT families, grants, account sessions, and client credentials** per incident scope.

### OIDC ID tokens

If K-old also signed ID tokens, RPs need to know the key is revoked. Yet an RP that already created its own session cookie/server-side session does not log users out automatically just because JWKS changed.

OIDC logout/session termination per contract and reauthentication may be needed. **Key revocation does not automatically log out all applications.**

### RFC 7009 and RFC 7662 do not replace key trust controls

- **RFC 7009:** token revocation endpoint, does not standardize an admin API to revoke AS signing keys.
- **RFC 7662:** introspection endpoint returns `active`, does not imply offline JWT-verifying RSs updated key status.
- **RFC 7517:** represents JWK/JWKS, does not define revocation propagation SLOs.
- **RFC 8414:** AS metadata pointing to trusted `jwks_uri`; metadata does not force instant RS refreshes.

Combine controls per token type/trust boundary rather than expecting one endpoint to handle everything.

## 20. Signatures can be mathematically valid while the key is untrusted

When private K-old leaks, verifying signatures against public K-old still returns `true`. Yet RS policy has withdrawn trust:

~~~text
VerifySignature(K-old.public, jwt) == true
TrustedKey(K-old, issuer, purpose) == false

Result = REJECT
~~~

Conditions to accept a JWT:

~~~text
ALLOW only if:
    expected issuer/trust domain is configured
    AND selected key belongs to trusted issuer/purpose
    AND selected key material is not revoked
    AND alg and key type are permitted
    AND JWS signature valid
    AND token type/profile is supported
    AND audience, exp, nbf, scope are valid
    AND principal/tenant/resource authorization allows
    AND applicable sender proof and token state checks pass
~~~

**Never read `scope` from an unverified JWT to grant access.** Nor fall back to `alg=none`, unexpected HS256, or untrusted `jku` just to keep accepting tokens after blocking K-old.

## 21. Cache TTL, issuer trust, and revocation SLOs

A key revocation may propagate through:

~~~text
Incident decision
  -> KMS/HSM Disable Sign
  -> authoritative key trust registry
  -> JWKS publisher
  -> API Gateway key cache
  -> Resource Server JWT decoder cache
  -> OIDC RP / offline workers
  -> verification probes and applied-version evidence
~~~

Actual revocation latency depends on **control planes, message delivery, local caches, and each RS's policy**.

### Observable milestones

~~~text
T_detect: security team detects.
T_sign_disabled: signer stops using K-old.
T_trust_committed: authoritative registry writes REVOKED.
T_rs_applied: verifier applies new generation.
T_verified: RS rejects K-old signatures in authorized probe.
~~~

Explicit definitions:

- **Signing cutoff SLO:** decision commit until `Sign` with K-old is blocked.
- **Verification trust SLO:** trust revoke commit until all RSs strictly reject K-old.
- **Coverage SLO:** percentage/latency of update across all required gateways, RS replicas, and RPs.
- **Containment SLO:** detection until forgery/replay within scope is contained.

These are **operational SLOs**, not default numbers in JOSE/RFC 7517.

### Never equate partial with complete

~~~text
KMS: K-old disabled
Orders RS: applied generation 42
Payments RS: applied generation 42
Analytics RS: offline, not yet applied
OIDC RP: still caching K-old
~~~

If Analytics/RP belong to mandatory targets, you cannot declare system-wide `ENFORCED`. You may need emergency ingress blocks, pausing sensitive endpoints, or approved containment measures.

**Never let stale JWKS responses resurrect a revoked key inside the local trust set.**

## 22. Java: storing generation-tracked key revocation state

The Java example below illustrates an **in-memory index** for revoked keys. It **does not** replace an authoritative registry, signature verifier, durable store, or production event authentication.

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

public final class KeyRevocationIndex {

    public record KeyIdentity(
            String issuer,
            String publicKeyThumbprint,
            String purpose) {

        public KeyIdentity {
            Objects.requireNonNull(issuer);
            Objects.requireNonNull(publicKeyThumbprint);
            Objects.requireNonNull(purpose);
        }
    }

    // Accepts only keys resolved from a trusted registry.
    private final Map<KeyIdentity, Long> revokedGenerations =
            new ConcurrentHashMap<>();

    public void applyVerifiedRevocation(
            KeyIdentity identity,
            long generation) {

        if (generation <= 0) {
            throw new IllegalArgumentException("Invalid generation");
        }

        revokedGenerations.merge(
                Objects.requireNonNull(identity),
                generation,
                Math::max
        );
    }

    public boolean isRevoked(KeyIdentity identity) {
        return revokedGenerations.containsKey(identity);
    }

    public long lastRevocationGeneration(KeyIdentity identity) {
        return revokedGenerations.getOrDefault(identity, 0L);
    }
}
~~~

### Takeaways from the example

- **`KeyIdentity`** includes issuer, public-key fingerprint, and purpose, not just `kid`.
- **`merge(..., Math.max)`** prevents downgrading generation if an older event arrives late.
- There is no **unrevoke** branch: compromised key material should never be re-trusted automatically.
- An in-process hash map is lost on restart, so it is **insufficient for production**.
- The method name `applyVerifiedRevocation` assumes the **caller already authenticated the event and verified the fingerprint against the trusted registry**; the method does not authenticate events itself.
- In distributed registries, require durable state, authenticated transport, exact issuer scoping, startup reconciliation, and monitoring.
- Library-internal JWT/JWK caches must actually **consult this index on the validation path** or be invalidated properly; instantiating this index without wiring it into the decoder has no effect.

### Never use an unverified `kid` as key identity

Wrong:

~~~text
identity = KeyIdentity(
    issuer = token.payload.iss,
    thumbprint = token.header.kid,
    purpose = "access-token"
)
~~~

Both `iss` and `kid` from the token are **untrusted before verification**, and `kid` is not a thumbprint. Instead, select the **trusted issuer/key material** from policy, compute/query the thumbprint from the trusted key registry, check key revocation, and then verify JWS and semantic claims per profile.

## 23. Integrating key revocation into the JWT verification path

A conceptual validation algorithm:

~~~text
function verifyJwtAccessToken(rawJwt, request):
    expectedIssuer = routeConfiguredTrustedIssuer(request)
    profile = configuredAccessTokenProfile(request)
    allowedAlgs = profile.allowedSignatureAlgorithms

    header = strictParseProtectedHeader(rawJwt)
    requireAllowedAlg(header.alg, allowedAlgs)
    requireKnownSafeHeaderParameters(header)

    trustedKey = trustedJwkRegistry.resolve(
        issuer = expectedIssuer,
        purpose = "oauth-access-token-signing",
        kid = header.kid,
        algorithm = header.alg
    )
    if trustedKey absent:
        DENY_401()

    keyIdentity = trustedKey.issuerAndPublicFingerprint()
    if revocationRegistry.isRevoked(keyIdentity):
        DENY_401()

    verifiedJwt = joseLibrary.verifySignature(
        rawJwt, trustedKey, profile
    )
    if invalid:
        DENY_401()

    requireIssuer(verifiedJwt.iss, expectedIssuer)
    requireAudience(verifiedJwt.aud, expectedResourceAudience)
    requireTokenType(verifiedJwt, profile)
    requireValidExpirationAndNotBefore(verifiedJwt)
    requireSupportedPrincipalAndGrantedScopes(verifiedJwt)

    if accessTokenRevocationIsRequired:
        requireTokenNotRevoked(verifiedJwt)

    if senderConstrained:
        requireValidProofForThisRequest(request, verifiedJwt)

    requireBusinessPermission(verifiedJwt, request.resource)
    return AUTHENTICATED_CONTEXT
~~~

**This is pseudocode**, not a new JWT library to implement yourself. JOSE parsing, signature verification, certificate validation, and canonicalization should be handled by a reputable library.

### Trusted key selection

- **Never fetch `jku`/`x5u`** from JWT-declared URLs unless permitted by trust profile.
- **Never turn `kid` into an unsafe path/SQL query.**
- **Never let the token choose its own issuer** and send key lookups to arbitrary hosts.
- **Never accept `alg=none`** or HS256 instead of RS256 when key/profile forbids it.
- **Never use Issuer B's public key** merely because `kid` collides with Issuer A.
- **Never mix ID tokens and access tokens** even if sharing a signing key.
- **Never skip audience, scope, and resource policy** just because the signature passed.

### When a library offers only post-verification callbacks

You can use a post-signature validator to check revoked keys **if the library already picked the key from a trusted issuer registry and exposes the exact identity of the verification key used**.

Reading **`jwt.header.kid`** alone post-verification is insufficient when aliases/duplicate key material exist. To defend against key compromise, integrate at the **trusted JWK selector/decoder** or pass metadata carrying the **actual verification key's** fingerprint rather than deriving thumbprints from headers.

## 24. Spring Security: crypto configuration does not solve key revocation by itself

A Resource Server using Spring Security can configure a JWT decoder with a trusted JWKS:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class OrdersJwtDecoderConfig {

    @Bean
    JwtDecoder jwtDecoder() {
        return NimbusJwtDecoder
                .withJwkSetUri(
                    "https://identity.example.test/.well-known/jwks.json"
                )
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();
    }
}
~~~

**This only illustrates algorithm/JWKS configuration**, not a complete production setup. In real systems, also:

- Attach **issuer, audience, exp/nbf, token type** validators per profile.
- Attach scope, principal, business permission, and revocation policies.
- **Enforce key revocation at the trusted key selection/verification boundary** or in a validator knowing the exact verification key used.
- Configure HTTP timeouts, TLS, JWKS caching/refresh, and fail-closed behavior.
- Ensure revoked public keys **cannot be re-accepted** during stale JWKS refreshes.
- Maintain distributed key trust state or separate policy deployment when revocation must be faster than JWKS TTL.
- Separate HTTP Bearer token validation from mTLS/DPoP sender proofs.
- Test on your actual Spring/Nimbus version since decoder builders, key selection, and caching APIs vary.

### What happens if you only update JWKS?

If the JWKS endpoint drops K-old while local Nimbus/`JWKSource` caches retain the old key per cache policy, an old validly signed JWT continues verifying. Therefore, **never rely solely on an HTTP publish action** to conclude key revocation took effect across all instances.

### When the state registry fails

Never add a fallback branch such as:

~~~text
if revocationRegistryUnavailable:
    acceptAnyJwtWithValidSignature()
~~~

in trust domains requiring urgent key revocation. Per risk policy, fail closed, pause sensitive endpoints, or rely on a **trusted snapshot** within freshness SLO. Never assume stale trust may last indefinitely.

## 25. API Gateway and service mesh: header spoofing after key revocation

Some architectures validate JWTs at a gateway and forward principal metadata to backends.

~~~mermaid
flowchart LR
    C["Client Bearer JWT"] --> G["API Gateway JWT verification"]
    POL["Trusted key revocation policy"] --> G
    G -->|"Authenticated internal context"| O["Orders Service"]
    G -->|"Authenticated internal context"| P["Payments Service"]
~~~

Valid when:

1. The gateway is configured with **trusted issuer JWKS and key revocation state**.
2. Internet clients cannot bypass the gateway straight to backends.
3. The gateway strips/overwrites client-supplied headers like `X-Authenticated-Subject` or `X-Token-Valid`.
4. Gateway→backend channels are authenticated and protected; backends verify context comes from the real gateway.
5. Backends still enforce **tenant/resource permissions** against trusted data.
6. The gateway has evidence it applied **revocation generation** for K-old.

Flawed:

~~~http
GET /api/orders HTTP/1.1
Host: orders.example.test
X-Token-Valid: true
X-Token-Key-Revoked: false
X-Authenticated-Subject: admin
~~~

Clients can inject these headers themselves; **they do not replace JWT verification**. If a gateway verifies tokens yet backends can be bypassed, backends need independent verification or blocked untrusted ingress paths.

### Logical Resource Server

If a gateway acts as a logical RS for multiple backends, audience and authorization rules need explicit contracts. A token validly signed for Orders must not automatically gain acceptance at Payments just because a shared gateway trusts the signing key.

## 26. Real-world operational scenarios

### Case A — Normal rotation

AS switches from K-old to K-new on schedule. K-old remains safe and unexpired valid JWTs exist.

**Right:** pre-publish public K-new, verify RS readiness, switch new signing to K-new, keep K-old in **SIGN_DISABLED + VERIFY_TRUSTED** until the last token expires per policy; then retire.

**Wrong:** treating rotation as compromise and deleting K-old's public key immediately without planning user impact.

### Case B — Private RSA key appears in CI artifact

A pipeline publishes private K-old into a publicly downloadable artifact. Orders/Payments verify JWTs offline.

**Right:** preserve evidence safely, disable Sign, withdraw public K-old from the **entire trusted verifier set**, generate clean K-new, check every RS/replica, and investigate forged JWTs. **Do not** stop at KMS `DisableKey` success because the attacker may already hold a copy of the private key.

### Case C — HS256 secret extracted from Reports

AS, Reports, and Orders share K. Reports is breached and K leaks.

**Right:** revoke/rotate **the same secret across all verifiers** in the trust domain, reissue tokens, check scopes/audiences, investigate credential leakage, and consider migrating to asymmetric signing. Swapping the secret only at the AS while Orders still trusts K-old is wrong.

### Case D — `private_key_jwt` client key leaked

Client `nightly-worker` loses its private key, while the AS signing key stays safe.

**Right:** AS revokes the **client verification key**, the client registers a new key, confirm the token endpoint rejects K-old assertions, and assess issued ATs. No need to revoke the AS signing key without evidence of AS compromise.

### Case E — Replica retains stale JWKS

Orders replica A applied `TRUST_REVOKED(K-old)`, while replica B still caches public K-old. The load balancer can route forged JWTs to B.

**Right:** measure required coverage per replica, quarantine B if past SLO, invalidate JWKS caches, prioritize revoked state over stale fetches, and run controlled probes. One test hitting A and getting 401 **does not prove** the whole service is safe.

### Case F — KMS Sign permission abused

An attacker compromises permission to call `Sign` without clear evidence private bytes were exported. Keys can be non-exportable and still used to sign high-privilege tokens.

**Right:** lock down caller/IAM, investigate signing audits, evaluate issuance ledgers and risk; you may still need to withdraw K-old trust if legitimate vs. forged tokens cannot be separated. Non-exportable is not immune to signing-oracle abuse.

### Case G — DPoP device key leaked

Access token is bound to a DPoP thumbprint; attacker steals the device's DPoP private key without having the AS signing key.

**Right:** revoke ATs/grants bound to the old key, issue a new DPoP key and new tokens, enforce sender proofs and replay protection. Never revoke all AS signing keys over a single compromised device key.

### Case H — Assigning a new `kid` to the exact same old key material

K-old was revoked under `kid=key-1`; a job re-registers the exact same public/private K-old under `kid=key-2`.

**Right:** the trust registry rejects re-registering **revoked fingerprints/key material**. Blocking solely by a `kid` label is insufficient.

### Case I — AS signs wrong claims while key remains safe

An AS bug grants `payments:approve` to a client allowed only `payments:read`.

**Right:** fix issuance policy, prevent new bad tokens, revoke over-granted tokens/grants, and enforce permissions at RSs. **Do not automatically declare the signing key compromised** merely because a signed JWT carries wrong claims.

## 27. Distinguishing revocation results from operational errors

| Observation | Valid Conclusion | Next Action |
|---|---|---|
| **KMS DisableKey returns success** | Key stopped per KMS policy. | Check whether RSs still trust the public key. |
| **JWKS no longer contains K-old** | Publisher updated the key set. | Check caches, replicas, offline consumers. |
| **One RS returns 401** | That single RS rejected one request. | Verify all mandatory verifiers. |
| **K-old JWT still verifies mathematically** | Signature matches public key. | Trust policy must still reject the revoked key. |
| **K-old is VERIFY_ONLY** | Normal rotation if key is safe. | Retire after TTL. |
| **Private key leaked while RSs still trust it** | Risk of forged JWTs. | Emergency trust removal. |
| **HMAC secret leaked at RS** | All parties sharing secret are at risk. | Rotate/revoke across entire trust domain. |
| **Client auth key leaked** | Risk of AS accepting forged client assertions. | Revoke client key and address related ATs/grants. |
| **mTLS cert revoked, AT unexpired** | Certificate and AT lifecycles are distinct. | Check mTLS proof and token binding; revoke AT if needed. |
| **DPoP key rotated** | Client holds a new key. | ATs bound to old key still require separate handling. |
| **JWKS timeout** | Unable to refresh trust metadata. | Fail closed or use fresh trusted snapshot per policy. |
| **Broker delivery ACK** | Message was delivered. | Wait for applied-generation/enforcement evidence. |
| **Stale generation event arrives late** | Out-of-order delivery occurred. | Ignore stale event, keep revoked state. |
| **Stale JWKS fetch arrives post-revocation** | Cache race occurred. | Never re-trust K-old. |
| **RT can still refresh after key revocation** | Key revocation did not close the grant. | Handle RT/client credentials if compromised. |
| **OIDC RP session remains alive** | Local session not yet terminated. | Trigger logout/session controls when incident scope demands. |
| **Admin revokes wrong issuer** | Key identity/authorization policy flaw. | Halt side effects, audit, and fix per approval. |

### Avoid false confidence

Never conclude the whole system blocked K-old based on any single signal below:

- Admin console displays “Success”.
- Database has `verification_state=REVOKED`.
- KMS returns HTTP 200.
- Public K-old vanished from JWKS.
- One RS returned 401.
- Broker reported publish success.
- Token disappeared from dashboard metrics.

You must prove **signing cutoff**, **trusted key removal across all mandatory verifiers**, and that JWT type/audience/permission checks continue working.

## 28. Negative tests and fault-injection for key revocation

Run tests using **authorized test keys and test JWTs** — never copy production private keys into unfamiliar environments.

| Case | Setup | Expected Outcome |
|---|---|---|
| **Routine rotation** | K-old stops signing, uncompromised, old AT unexpired. | RS verifies old tokens per verify-only policy. |
| **Old key Signing disabled** | AS calls Sign with K-old. | Sign rejected, no new JWT minted. |
| **Private K-old compromised** | AS revoked K-old trust. | RS rejects all K-old JWTs in scope. |
| **Unexpired old JWT** | K-old JWT has future `exp`. | Still rejected when key trust revoked. |
| **Tampered JWT** | Alter one payload byte, keep signature. | Verification fails. |
| **Forged JWT with new `jti`** | Compromised K-old signs random-`jti` token. | RS rejects due to revoked key without needing prior `jti` knowledge. |
| **Forged JWT with backdated `iat`** | K-old signs claims with `iat` before incident detection. | Cannot bypass key revocation. |
| **K-old under new `kid`** | Register same key material with new `kid`. | Registry blocks by trusted fingerprint. |
| **Duplicate `kid` in issuer** | Two keys share `kid` ambiguously. | Key registry/decoder rejects or resolves safely per policy. |
| **Same `kid` across issuers** | Issuer A/B share `kid`. | Never picks wrong issuer's public key. |
| **Wrong issuer** | Valid signature under Issuer B key. | RS trusting Issuer A rejects. |
| **Wrong audience** | Orders AT sent to Payments. | Payments rejects despite trusted key. |
| **Wrong token type** | Validly signed ID token sent to API. | RS rejects type/profile. |
| **Expired token** | `exp` in the past. | Rejected even if key unrevoked. |
| **Missing scope** | Read-only token calls approve. | Authorization denies. |
| **Cross-tenant access** | Valid token, wrong resource tenant. | Denied per resource policy. |
| **Untrusted `jku`** | Header points to attacker JWKS. | RS never fetches/trusts that URL. |
| **Unknown `kid`** | Header `kid` missing from trusted issuer keys. | Reject or bounded trusted JWKS refresh, never fail-open. |
| **`kid` path traversal** | Header carries path manipulation string. | Never reads local files/configs outside trust registry. |
| **`alg=none`** | Unsigned JWT. | API requiring signed AT rejects. |
| **HS/RS confusion** | Uses RSA public bytes to make HS256 tag. | RS256 verifier rejects. |
| **Wrong key type** | `oct` JWK used for PS256. | Rejects algorithm/key-type mismatch. |
| **Expired X.509 certificate** | mTLS cert expired. | Client auth/RS proof rejects per PKI policy. |
| **Revoked X.509 certificate** | Cert on CRL/OCSP per profile. | Revocation-checking verifier rejects. |
| **Raw JWK lacks CRL** | JWT verified with raw public JWK. | System does not assume OCSP handles key revocation. |
| **HS256 secret compromised** | One RS leaks K-old. | All related RSs stop verifying K-old. |
| **Client `private_key_jwt` key revoked** | Attacker uses assertion signed by K-old. | AS rejects client authentication. |
| **New client key** | Client sends assertion with registered K-new. | AS authenticates per profile and grant policy. |
| **Client key revoked, AT unexpired** | AT issued beforehand. | Check token/grant revocation separately; do not assume auto-inactive. |
| **DPoP key compromised** | Request uses old AT with policy-revoked key. | RS/AS blocks bound token per designed mechanism. |
| **DPoP proof wrong key** | Proof mismatches `cnf`. | Rejects sender binding. |
| **RT still usable after key revocation** | Same user has active RT/grant. | Test exposes separate scope; key revocation does not lock RT by default. |
| **Opaque AT `active=true`** | AS JWT signing key revoked. | Never assume opaque AT inactive; follow token/grant contract. |
| **KMS Sign unauthorized** | RS or attacker calls Sign. | Denied by IAM/policy, audited. |
| **KMS disabled yet signing cache stale** | Worker tries `Sign` with K-old. | Sign fails or issuance blocked by generation fencing. |
| **KMS Sign API abuse** | Authorized caller sends out-of-scope payload. | Issuance/signing policy rejects. |
| **JWKS cache stale** | RS caches public K-old after emergency revoke. | Key revocation state overrides cache; K-old JWT rejected. |
| **Stale fetch post-revocation** | Old JWKS arrives after REVOKED event. | Never flips key back to TRUSTED. |
| **Out-of-order events** | Generation 41 arrives after 42. | RS retains generation 42 and REVOKED. |
| **Duplicate revocation event** | Broker redelivers event. | Consumer is idempotent, zero new side effects. |
| **Missing event** | An RS was offline during publish. | Replay/snapshot/reconciliation; do not report ENFORCED early. |
| **New replica bootstrap** | New instance loads stale JWKS snapshot. | Reads trusted revocation state before sensitive traffic. |
| **Partial propagation** | 3/4 RSs applied. | Operation reports `PARTIALLY_ENFORCED`. |
| **Fake applied ACK** | Broker delivered, validator unchanged. | Never treated as enforcement ACK. |
| **Revocation registry timeout** | RS cannot fetch latest state. | Fail closed or fresh trusted snapshot per risk policy. |
| **JWKS outage** | Remote trusted JWKS unresponsive. | Never fetch key from token-suggested URL; follow safe policy. |
| **Rollback to compromised K-old** | K-new rollout fails, operator picks K-old. | Workflow blocks reactivating compromised key. |
| **Backup restores K-old** | DR restores previously revoked key. | Detected/blocked, never re-grants Sign/trust. |
| **Secret/private key in logs** | Audit/CI outputs key material. | DLP/secret scanning catches; incident triggered. |
| **Cross-environment trust** | Staging JWT presented in production. | Production RS rejects wrong issuer/key/trust domain. |
| **Key revoke wrong tenant** | Admin scoped to tenant-blue targets tenant-green. | Backend denies, mutates zero state. |
| **Admin lacks approval** | High-blast-radius bulk key revocation. | Blocked when mandatory control missing. |
| **Same idempotency key, new payload** | Retry old key with different target. | 409 conflict, never revokes wrong key. |
| **Repeated identical request** | Valid operation retry. | Idempotent outcome, never undoes state. |
| **Admin op committed yet KMS failed** | Registry revoked while Sign still enabled. | Reports partial/error state, escalates. |
| **Shared key across JWT profiles** | K-old signs both AT/ID tokens. | RS and RP within affected coverage both handled. |
| **Gateway bypass** | Caller hits backend directly. | Required authentication/trust controls cannot be bypassed. |
| **Header spoofing** | Client injects `X-Token-Valid=true`. | Backend ignores untrusted headers. |

### Minimal test suite for emergency revocation

~~~text
A. AS/KMS: Sign with K-old -> DENY.
B. Orders RS: signed JWT K-old, exp future -> DENY.
C. Payments RS: signed JWT K-old, exp future -> DENY.
D. Unknown/new kid pointing at same K-old material -> DENY.
E. Stale JWKS response / out-of-order event -> keep REVOKED.
F. K-new trusted JWT correct aud/scope -> normal authz checks.
G. K-new trusted JWT wrong aud/scope -> DENY.
H. All mandatory verifier targets reported applied generation.
~~~

**Test tokens signed by K-old must be created in a controlled test environment or from authorized fixtures.** Never distribute raw compromised private keys to run probes in production.

## 29. Key revocation implementation and operations checklist

1. **Purpose:** Have AS signing, client signing, HMAC, mTLS, DPoP, and JWE keys been distinguished?
2. **Issuer:** Which issuer, environment, tenant, or trust domain owns the key?
3. **Identity:** Are trusted public-key fingerprints, `kid` aliases, alg/kty/use, and key handles recorded?
4. **Incident:** Are evidence, incident ID, severity, and time window captured?
5. **Scope:** Have all RSs/RPs/gateways/replicas trusting the key been identified?
6. **Signing capability:** Has KMS/AS stopped signing with K-old?
7. **Verification trust:** Have all required verifiers withdrawn trust from K-old?
8. **Routine rotation:** Is valid `VERIFY_ONLY` clearly separated from compromised keys?
9. **Offline JWTs:** Is there a state/denylist/trust-refresh mechanism beyond `exp` when needed?
10. **JWKS:** Has the public key set been updated through trusted issuer metadata?
11. **Caching:** Can JWKS/JWT decoder caches be invalidated without resurrecting keys?
12. **Fingerprint:** Does revocation avoid relying solely on the token-declared `kid` string?
13. **Multi-issuer:** Are key sets isolated so colliding `kid`s never revoke the wrong issuer?
14. **Alg policy:** Are `alg=none` and HS256/RS256 confusion blocked?
15. **Token validation:** Are `iss`, `aud`, `typ`, `exp`, `scope`, principal, and permissions still checked?
16. **HMAC:** When a secret leaks, are all RSs holding that secret handled?
17. **Client auth:** Does a compromised `private_key_jwt`/mTLS key get blocked at the token endpoint?
18. **DPoP:** Are ATs bound to compromised keys handled alongside proof verification?
19. **Opaque/RT:** Are token/grant revocations assessed separately rather than assumed inactive?
20. **OIDC:** Are ID token trust and RP/OP sessions addressed per scope?
21. **Trust state:** Are the Sign and Verify axes versioned/tracked consistently?
22. **Events:** Are outboxes, event auth, idempotency, ordering, and reconciliation implemented?
23. **Offline RS:** Do instances bootstrap from trusted snapshots before serving sensitive traffic?
24. **SLO:** Are signing cutoff, verification enforcement, and coverage lag measured?
25. **Fail-closed:** Do RSs avoid bypassing verification when the registry/JWKS is unavailable?
26. **KMS permissions:** Do Admin/Signer/Verifier/Incident responder roles follow least privilege?
27. **Approvals:** Do broad key revocations enforce MFA/JIT/dual control per policy?
28. **Audit:** Are immutable incident, actor, target, key fingerprint, and applied evidence recorded?
29. **Key material:** Are private keys/HMAC secrets and raw JWTs/RTs kept out of logs?
30. **Recovery:** Is K-new generated in a clean environment with public JWKS and RS readiness?
31. **No resurrection:** Are rollbacks/restores/re-registrations of compromised K-old blocked?
32. **Negative tests:** Have forged `jti`/`iat`, stale caches, alias `kid`s, AS/RS races, and offline replicas been tested?
33. **Partial failure:** Do we refuse to report `ENFORCED` if any required verifier is missing?
34. **Postmortem:** Have runbooks, trust policies, token TTLs, KMS IAM, and test coverage been updated?

## 30. Applied exercises: revoking the right target

### Exercise 1 — JWT exposed, signing key unexposed

An Orders JWT access token appears in logs. KMS audits show zero key exports and the issuer shows no signs of signer compromise. The token has 20 minutes remaining.

**Question:** Is emergency key revocation needed?

**Analysis:** The immediate priority is **revoking the affected token or grant**, securing logs/credentials, and ensuring Orders RS enforces deny/introspection within SLO. Revoking the entire issuer's signing key can cause unnecessary widespread downtime when no evidence shows key exposure. If investigation later finds the private key also leaked, escalate to key revocation.

### Exercise 2 — KMS Sign disabled yet forged JWT still accepted

The AS disabled K-old in KMS and published public K-new. A forged JWT signed with K-old still gets HTTP 200 from an RS.

**Question:** Which control is missing?

**Analysis:** The RS has not **withdrawn verification trust from K-old**. Enforce trusted revocation policy/cache invalidation across all verifiers, inspect local key aliases/replicas, and confirm K-old cannot re-enter trust on refresh.

### Exercise 3 — Revoking an OAuth client's key

The AS uses PS256 to sign ATs. Client `cron-worker` authenticates via `private_key_jwt`. `cron-worker`'s private key leaks, while the AS private key stays safe in the HSM.

**Question:** Which key and which tokens should be revoked?

**Analysis:** The AS must stop trusting **`cron-worker`'s public verification key** for client authentication, rotate client credentials, and block new issuance with the old key. Review and revoke ATs/grants issued during the incident window per risk; do not revoke the AS's PS256 signing key.

### Exercise 4 — Same `kid`, different issuers

Issuer A and Issuer B both have `kid=key-1`. An admin wants to revoke Issuer A's key due to a private key leak.

**Question:** Is blocking `kid=key-1` system-wide the right fix?

**Analysis:** No. Key trust identity must include **issuer and trusted public-key fingerprint** (plus purpose/environment where appropriate). Blocking all `key-1` across Issuer B can cause an unrelated outage, while blocking only `A/key-1` might miss another alias for the same compromised key material.

### Exercise 5 — JWKS caching and outages

Orders RS was offline during the revocation event and then restarted with a public JWKS snapshot containing K-old.

**Question:** Is serving traffic immediately safe?

**Analysis:** Not by default. If key-revocation SLOs demand current state, the RS must load a **trusted revocation snapshot/replay** or fail closed within the affected scope before accepting JWTs. Using stale JWKS indefinitely can resurrect a compromised key.

### Summary decision diagram

~~~mermaid
flowchart TD
    A["Credential/token/key shows compromise indicators"] --> B{"Signing/MAC key material leaked or Sign authority abused?"}
    B -->|Unclear/No| T["Assess token/grant/session revocation and keep investigating"]
    B -->|Yes| K{"Which trust domain owns the key?"}
    K -->|AS private signing key| AS["Disable AS Sign + revoke verifier trust"]
    K -->|HS256 shared secret| HS["Rotate secret at AS and every verifier"]
    K -->|OAuth client auth key| CL["AS stops trusting client key + blocks issuance"]
    K -->|DPoP or mTLS key| CN["Revoke bound AT / client certificate trust per profile"]
    AS --> V["Propagate policy, verify each RS/RP"]
    HS --> V
    CL --> V
    CN --> V
    T --> V
    V --> R["Audit, enforce SLO, recover with clean credentials"]
~~~

## Conclusion

**Key revocation in token security is more than deleting a public key from JWKS or disabling a private key in KMS.** It is an end-to-end governance workflow over **signing permissions and verification trust** across every component in an OAuth 2.0/OIDC system.

- **Routine rotation** can leave an old key verify-only until valid JWTs expire.
- **Key compromise** typically demands **stopping Sign and urgently revoking verification trust**; once a private key leaks, attackers can mint forged JWTs with arbitrary `jti`/`iat`.
- **HS256 secrets** must be revoked at every verifier knowing the secret, whereas **asymmetric public keys** may be public yet must stop serving as trust anchors once the private component leaks.
- **OAuth client `private_key_jwt`, mTLS, and DPoP keys** have different trust boundaries than the AS signing key; revoke the right target and address associated ATs/grants as needed.
- **JWKS caching, static keys, offline replicas, event ordering, and issuer/`kid` aliases** determine real-world trust-withdrawal latency.
- **RFC 7009 token revocation, RFC 7662 introspection, and X.509 CRL/OCSP** do not replace a purpose-built key revocation mechanism.
- Key revocation requires **MFA/approvals, monotonic state generations, idempotent operations, fail-closed defaults, auditing, negative tests, and coverage SLOs**.

The rule for closing an incident is: **declare key revocation successful only when signing sources are contained and all mandatory verifiers actually reject the revoked key**, while any other credentials/grants capable of minting new tokens have been addressed per incident scope.

### References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638)
- [RFC 8037 — CFRG Elliptic Curve EdDSA for JOSE](https://www.rfc-editor.org/rfc/rfc8037)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280)
- [RFC 6960 — X.509 Internet Public Key Infrastructure Online Certificate Status Protocol (OCSP)](https://www.rfc-editor.org/rfc/rfc6960)
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html)
- [OWASP JSON Web Token Cheat Sheet for Java](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
