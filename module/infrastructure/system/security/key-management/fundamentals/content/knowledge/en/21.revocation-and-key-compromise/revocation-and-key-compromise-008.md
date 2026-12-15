# Impact on Historical Signatures — Evaluating Digital Signatures When a Signing Key Is Revoked or Compromised

## 1. What is the problem of “impact on historical signatures”?

**Impact on historical signatures** asks: **when a private signing key, certificate, certificate authority, or signing infrastructure is suspected compromised, revoked, expired, or rotated, to what extent can previously created digital signatures still be verified and trusted?**

The answer cannot simply be **“if the key is revoked, all old signatures are invalid”** or **“if verify returns true, all old signatures remain safe.”**

A historical signature involves at least three distinct evaluation layers:

1. **Cryptographic correctness:** does the signature match the document bytes and the public verification key?
2. **Trustworthiness of identity and timing:** was that public key bound to the signer at the relevant time, was the certificate in an appropriate status, and is there reliable evidence of signing time?
3. **Business/policy validity:** did the signer have authority, was the content approved, and has the transaction not been revoked or voided under domain rules?

A private key **compromised after the signing date** does not automatically cause verification of earlier signatures to fail. However, if the **exposure time cannot be determined**, or an adversary could forge signatures and attach a self-declared signing date, the system cannot confidently treat an old signature as valid based on verification math alone.

This lesson belongs to the **Revocation and compromise** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module. The topic connects the **key lifecycle**—from generation, distribution, storage, usage, rotation, and revocation to destruction—with **asymmetric cryptography, digital signatures, PKI, KMS/HSM, access control, auditing, and long-term evidence preservation**.

> **Core principle:** Separate **cryptographic verification**, **certificate/path validation**, **temporal evidence**, and **business authorization**. Key revocation can change trust decisions on old signatures, yet never magically alters signature mathematics.

### Learning objectives

After this lesson, learners can:

- Explain why `Signature.verify()` can return `true` for a signature under a key that is now compromised.
- Distinguish **key rotation**, **certificate expiration**, **certificate revocation**, **raw private key exposure**, and **unauthorized signing API use**.
- Evaluate trusted timestamps, CRLs, OCSP, and **historical validation evidence**.
- Handle **e-contracts, signed PDFs, software artifacts, JWTs/JWS, and CA certificates** according to their respective goals.
- Build workflows for **triage, containment, evidence preservation, key replacement, trust transition, and testing**.
- Explore a Java 11 example demonstrating **crypto-valid differs from trusted**.

## 2. How are digital signatures created and verified?

In an asymmetric signing system, the signer holds a **private signing key**; verifiers use the corresponding **public verification key**.

~~~text
Signature creation:
    S = Sign(privateKey_v1, message_or_digest, algorithm)

Cryptographic check:
    cryptoValid = Verify(publicKey_v1, message_or_digest, S, algorithm)
~~~

Common algorithms include **RSA-PSS, ECDSA, and Ed25519** per approved profiles/protocols. For ECDSA, nonce quality during signing is critical; for RSA-PSS, salt/padding/hash must match the profile. Never treat “the algorithm verified” as proof that all key-management steps were secure.

### What do historical documents need for verification?

| Component | Role | If missing |
| --- | --- | --- |
| **Signed document bytes** | Input to verification | Unknown which data the signature covers |
| **Signature bytes** | Signature value | Cannot perform cryptographic check |
| **Algorithm and parameters** | Defines how to verify | May mismatch or suffer downgrade |
| **Public verification key** | Verifies signature | No private key is needed to verify |
| **Key/certificate identity** | Selects the right public key | Easy to pick wrong key or suffer key substitution |
| **Certificate/path/trust** | Binds key to identity | `verify=true` does not prove who signed |
| **Time/revocation evidence** | Evaluates status over time | Difficult to assess signatures pre/post-incident |
| **Business approval/context** | Was signer authorized for content | Signature may be unauthorized yet cryptographically valid |

**You do not need to retain the old private signing key to verify a historical signature.** You must retain **public verification material and appropriate trust evidence**, along with the original data and signature.

### Do not confuse with HMAC

HMAC uses a **shared secret** to create and verify MACs; anyone knowing the secret can generate new MACs. HMAC does not share the same model of publishing **public verification keys** and PKI certificates. In this lesson, “historical signatures” primarily refers to **asymmetric digital signatures**; MACs are compared separately.

## 3. Three independent questions: valid, trusted, and authorized

A complete signature validator usually answers multiple questions rather than a single boolean.

| Question | Method | Possible outcomes |
| --- | --- | --- |
| **Crypto valid?** | Verify signature against exact public key and bytes | `VALID` or `INVALID` |
| **Public key belongs to right signer?** | Certificate, trust chain, key registry/attestation | `TRUSTED`, `UNTRUSTED`, `UNKNOWN` |
| **Key/cert valid at relevant time?** | Cryptoperiod, CRL/OCSP, temporal evidence | `ACCEPT`, `REJECT`, `INDETERMINATE` |
| **Signing time trustworthy?** | Trusted timestamp and temporal evidence | `PROVEN`, `CLAIMED_ONLY`, `UNKNOWN` |
| **Content approved?** | Workflow, exact digest/manifest, role, and policy | `AUTHORIZED`, `NOT_AUTHORIZED`, `UNKNOWN` |
| **Affected by compromise?** | Incident record, earliest plausible exposure | `AFFECTED`, `UNDETERMINED`, `NOT_IN_SCOPE` |

Example: An HSM signed a document via an unauthorized API call. `Verify()` returns `true`, yet **the document may never have been approved by an authorized person**. That is a **signing oracle/authorization** failure, not necessarily a raw private key leak.

Conversely, a certificate that expired today **does not alter the bytes/signature** created legitimately earlier. Accepting historical signatures depends on **verification policy and trustworthy evidence at the relevant time**.

## 4. Timeline of a historical signature

To assess impact, separate multiple milestones **that may differ**.

~~~mermaid
flowchart LR
    A[Signature created per claimed time] --> B[Timestamp token issued by TSA]
    B --> C[Earliest suspected private key exposure]
    C --> D[Incident detected]
    D --> E[CA records revocation / trust policy changes]
    E --> F[Time verifier checks signature]
~~~

The diagram depicts **one example sequence**. In real incidents, exposure time may be **earlier than the timestamp**, unknown, or revocation may be recorded after abuse occurred.

### Milestones not to conflate

- `claimedSigningTime`: time recorded in metadata sent by the signer/software. **Not inherently trustworthy.**
- `trustedTimestampTime`: time attested by a **trusted TSA** over a matching message imprint, with corresponding token and trust validation.
- `earliestPlausibleExposure`: earliest time the secret could have leaked; may be `UNKNOWN`.
- `confirmedMisuseAt`: timestamp when an unauthorized signing operation is proven.
- `revocationTime`: timestamp when certificate status was recorded revoked per PKI data.
- `invalidityDate`: when present, can indicate when the key/certificate is considered no longer trustworthy per that field's semantics; **not always present**.
- `validationTime`: current check time or the **historical time required by policy**.
- `evidenceCaptureTime`: when CRL/OCSP, timestamps, and evidence were archived.

**Never use `document.createdAt` or an app-recorded timestamp as anti-backdating proof.**

### Illustrative example

~~~text
Mar 01  Contract A is signed; software records "signedAt=Mar 01"
Mar 02  Trusted TSA issues timestamp for signature A
Mar 08  Earliest plausible private-key exposure (per investigation)
Mar 10  Potential key exposure detected
Mar 11  CA publishes certificate revoked
Mar 15  A verifier re-opens contract A
~~~

If strong independent evidence shows signature A existed **no later than Mar 02** and earliest exposure genuinely occurred **afterward**, A has stronger grounds for historical review. However, **a TSA token does not automatically prove signer authority**, and exposure dates sometimes cannot be pinned down reliably.

## 5. Different key events affect historical signatures differently

| Event | Old signature bytes | Impact on trust |
| --- | --- | --- |
| **Scheduled signing key rotation** | Unchanged | Verifier must retain old public key/cert per retention |
| **Certificate expiration** | Unchanged | Evaluate at trusted signing time, policy, and chain |
| **Certificate revoked for keyCompromise** | Unchanged | Severe: examine compromise time and evidence |
| **Certificate revoked for cessationOfOperation** | Unchanged | Impact policy-dependent; differs from key material leak |
| **Raw private key copied** | Unchanged | Forged signatures possible; hard to separate genuine vs forged |
| **HSM Sign API abused** | Unchanged | Forged signatures possible even without raw private key leak |
| **CA issuing key compromised** | Unchanged | Related chains/certificates/revocation evidence affected |
| **Public key published** | Unchanged | Normal; concerning only if trust/key binding was altered |
| **JWT signing key replaced** | JWT bytes unchanged | Verifier policy/JWKS updated; old tokens may be rejected |
| **IAM Sign permission revoked** | Unchanged | Stops new signing; does not revoke already-issued signatures |
| **Private key deleted from HSM** | Unchanged | Cannot sign anew; public verification can still run |
| **Hash/signature algorithm weakens** | Unchanged | Long-term confidence drops; archival evidence/migration needed |

**No single default policy fits every row.** Always establish *why* the key/cert lost acceptance, *when*, and your system's *verification criteria*.

## 6. Losing a private key differs from losing signing control

### 6.1. Raw private key exposure

When an attacker obtains a raw private key, they can **create new signatures off-system**, using permitted algorithms and formats unless additional controls intervene. The key may have been copied to many locations.

Key consequences:

- Can **impersonate the signer** across domains trusting the same public key.
- Can **backdate a self-declared `signingTime` field**.
- Can mint new tokens/artifacts even after source IAM/HSM revocation.
- Raw private key copies outside the boundary cannot be “revoked” via `DisableKey` alone.
- Requires **rotating the key pair, updating verifier trust, assessing issued signatures, and managing key history**.

### 6.2. Signing API misuse / signing oracle

The private key **stays inside a non-exportable HSM**, yet an attacker hijacks a workload credential permitted to call `Sign` on arbitrary digests.

Consequences:

- The HSM can generate **real signatures** over unapproved content.
- The attacker cannot necessarily keep signing **after the credential/grant is blocked**.
- List every `Sign SUCCESS`, exact digest, caller, timestamp, and approval.
- Rotation can establish fresh trust, **yet does not fix a Sign workflow lacking authorization**.

### 6.3. Why must investigation classify accurately?

For **signing-oracle misuse**, claiming “the raw key definitely leaked” lacks evidential support. For a copied raw key, claiming “IAM revoked so we are fine” underestimates the danger.

**Both can affect historical signatures, yet remediation and confidence in timestamps/identities differ.**

## 7. Cryptographic checking is necessary but insufficient

To verify a digital signature, the system needs the exact:

- **Original document/manifest/payload**, including canonicalization when formats allow transformations.
- **Approved algorithm and parameters**.
- **Complete signature bytes**.
- **Public verification key** matching the private signing key used.
- For signed envelopes, checking **which fields are actually inside the signed portion**.

### Unsigned metadata fields can be modified

~~~text
Signed payload:
    invoiceId=42
    amount=500

Unsigned UI metadata:
    signerName="Finance Director"
    signingTime="2026-03-01"
~~~

If an attacker alters `signerName` or `signingTime` **outside the protected data**, verification may still return true for the payload. Verifiers must understand **signed structure vs unsigned fields**.

### PDF documents and multiple signatures

PDFs support **incremental updates**, multiple revisions, and multiple signatures. Never check only one signature's byte range and infer **the entire current file has no content-altering changes**. Use a validator understanding signed revisions, transforms, DocMDP/FieldMDP where applicable, and post-signing modification policies.

### Never try all public keys to “find one that verifies”

Select keys via **trusted key IDs, certificates, signer identities, and context**. Letting a token/file dictate an arbitrary `kid` or public key and accepting on verify=true invites **key substitution or signature confusion**.

## 8. Digital certificates, chains, and evaluation time

When signatures use PKI/X.509, the public key typically lives in a **certificate**. A trustworthy result evaluates:

1. **Signer certificate** matches identity/purpose and policy.
2. **Certificate chain** reaches an approved trust anchor.
3. **Validity periods** (`notBefore`, `notAfter`) of each certificate at the evaluated time.
4. **Key usage / Extended Key Usage / certificate policies** per application and signature type.
5. **Revocation status** of involved certificates when policy requires.
6. **Algorithms and strengths** at the relevant time, plus future weakening.
7. **Trusted time evidence** establishing when the signature already existed.
8. **CA compromise/trust-store change events** impacting the chain.

### Does a certificate expiring today invalidate yesterday's signature?

It does not make the verification math fail. Historical signature acceptance depends on **profile, temporal evidence, path validation policy, and revocation status**.

A verifier merely calling `certificate.checkValidity()` at **current time** may reject a signature under an expired certificate, yet that **is not the only rule** for long-term validation. Historical workflows may evaluate at a **proven signing time**.

### Trust anchors are not immutable

A root CA may be removed from trust stores, investigated for compromise, or face policy changes. Historical validation may record **trust list/trust anchor state and applicable policy at the relevant time**, while distinguishing **archived historical state** from the organization's current active trust.

## 9. CRL: properly reading certificate revocation dates and reasons

A **Certificate Revocation List (CRL)** is a list of revoked certificates signed by a CA per PKI mechanisms. When evaluating old signatures, knowing only “certificate revoked=true” is insufficient.

### Fields to understand

| Field/concept | Meaning |
| --- | --- |
| **Serial number + issuer** | Identifies the referenced certificate |
| **Revocation date/time** | When the certificate was listed revoked per CA records |
| **Reason code** | Reason such as `keyCompromise`, `cACompromise`, `cessationOfOperation`, `superseded` |
| **Invalidity date** | When present, may indicate when compromise/invalidity is believed to have occurred |
| **CRL thisUpdate/nextUpdate** | Publication time and expected next update |
| **CRL signature** | Authenticates the list and CA/CRL signer |
| **Delta CRL** | Incremental update dependent on a base CRL when deployed |
| **Issuing distribution point/scope** | CRL scope relative to the certificate |

### `revocationDate` does not equal “exact moment the key leaked”

A CA may detect an incident on Mar 10 and publish revocation on Mar 11, while leakage signs existed since Mar 03. **Revocation date records the revocation action**, not always the exact instant the private key lost secrecy.

If a reliable **invalidityDate** exists and fits policy, it adds useful context. Yet **not every CRL includes it**, and how validators use it depends on profile/policy.

### `keyCompromise` differs from `superseded`

- `keyCompromise` indicates the private key is no longer trustworthy.
- `superseded` or `cessationOfOperation` can reflect operational changes.
- `cACompromise` requires handling a wider issuing-authority scope.
- A `reason` may be absent or incomplete: never assume an omitted reason means the key definitely did not leak.

**Never design a rule “all signatures before revocation date are good”** while ignoring earlier exposure hypotheses.

## 10. OCSP: certificate status is not a signing timestamp

**Online Certificate Status Protocol (OCSP)** returns certificate status per protocol semantics and applicable profiles.

### Three common statuses

- **`good`:** the responder does not assert the certificate is revoked under OCSP semantics in that response; does not mean the certificate was legitimately issued or the signer had authority.
- **`revoked`:** responder reports the certificate revoked (with relevant details).
- **`unknown`:** responder does not know the status of the requested certificate.

### Timestamps in OCSP

| Field | Meaning |
| --- | --- |
| `thisUpdate` | Time at which status is known to be valid per response |
| `nextUpdate` | Expected time for newer info, if present |
| `producedAt` | When the responder generated the response |
| `revocationTime` | Published revocation timestamp |
| `revocationReason` | Reason, if present |
| responder signature/cert | Authenticity of response and responder authorization |

**OCSP `good` at a point in time is not proof that a signature was created at that time**, nor can it prove the private signing key was never copied.

### When checking historical signatures

- Verify the OCSP signature and **responder authorization**.
- Evaluate response timing, freshness, and profile.
- Match exact `CertID`, issuer, and serial.
- Consider **archived OCSP/CRL evidence** for historical checks.
- Handle `unknown`, timeouts, or expired evidence per **verification policy**, never casually defaulting to `good`.

**“Fail open” on OCSP/CRL** creates ungrounded trust decisions for high-risk signatures. Conversely, offline systems need pre-preserved evidence or explicit `INDETERMINATE` status handling.

## 11. Trusted timestamps — value and limitations

A **trusted timestamp** is temporal evidence created and signed by a **Time-Stamping Authority (TSA)** or suitable trusted time mechanism, typically following **RFC 3161** or an equivalent profile.

In the common model:

1. The system computes the **hash/message imprint** of the signature or target object.
2. The TSA attests to an imprint and the **time the TSA issued the token**.
3. The verifier validates the token, TSA certificate, policy, hash, chain, and time constraints.
4. When the object matches the imprint, the token supports concluding **the object existed no later than the TSA-certified time**, within the TSA's assurances and assumptions.

~~~mermaid
sequenceDiagram
    participant S as Signer service
    participant TSA as Trusted TSA
    participant ARC as Evidence archive
    participant V as Historical verifier
    S->>S: Sign document with private signing key
    S->>TSA: Send message imprint per timestamp profile
    TSA-->>S: Signed timestamp token + genTime
    S->>ARC: Store signature, token, and trust evidence
    V->>ARC: Load signed artifact + evidence
    V->>V: Verify signature and timestamp token/imprint
    V->>V: Evaluate time, revocation, compromise, and policy
~~~

### How do timestamps help when a key is compromised?

Suppose a signature carries a trustworthy timestamp token proving **signature bytes** existed no later than Mar 01, while investigation solidly establishes the private key leaked only after Mar 10. This evidence **strengthens the basis** for considering the signature pre-compromise.

### What do timestamps not prove?

- Does not prove an **authorized person** approved the document.
- Does not prove the private key **was uncompromised prior to `genTime`**.
- Does not prove **content outside the imprint** existed on that date.
- Does not guarantee the TSA or timestamp signing key **was uncompromised**.
- Does not prove a self-declared signer time is genuine.
- Does not override other legal/business events.

### Timestamps must cover the right object

**Document timestamps**, **signature timestamps**, and `signingTime` metadata have different scopes. A token over a **document hash** does not necessarily prove **specific signature bytes** existed then. LTV designs must ensure the **message imprint binds signature, document, signer, and needed evidence**.

## 12. LTV — Long-Term Validation of old signatures

**Long-Term Validation (LTV)** is the ability to verify signatures over long periods, even after certificates expire, OCSP URLs go offline, or PKI algorithms/systems change.

Common standards and profiles include **CMS/CAdES**, **XMLDSig/XAdES**, and **PDF/PAdES** with timestamps and validation evidence. Each format has distinct packaging/evidence rules; never use one parser for every signature format.

### An evidence package may need

| Evidence | Purpose |
| --- | --- |
| Signed document / original bytes | Pinpoints exact signed payload |
| Signature bytes and algorithm parameters | Cryptographic verification |
| Signer certificate and certificate chain | Binds identity and trust |
| Valid CRL/OCSP responses per policy | Reconstructs revocation status |
| Trusted signature timestamp | Proves signature existed no later than a milestone |
| Archive timestamp | Protects integrity of the evidence bundle over time |
| Trust-list/policy version | Explains decision at evaluation time |
| Key compromise incident record | Captures earliest exposure and scope |
| Business approval/provenance | Establishes authorized signing content |
| Evidence integrity metadata | Prevents swapping/removing evidence |

### Evidence renewal mechanisms

Over long retention, hash/signature algorithms and TSA keys can weaken or expire. An **archive timestamp renewal / evidence renewal** strategy may need to:

1. Validate the current evidence bundle **before** old algorithms stop being accepted.
2. Create a new timestamp/evidence block covering the **appropriate bytes and prior evidence**.
3. Store the evidence chain, provenance, and verification policy.
4. Test verification with an independent verifier and handle algorithm deprecation.

**You cannot cure a past forged signature merely by stamping a new timestamp on it today.** A new timestamp gives assurances only relative to when it was created and the data it covers.

## 13. Historical validation is not “turning the system clock back”

A classic mistake is setting the `system clock` back to the signing date and calling `verify()`/`checkValidity()` to declare an old signature valid.

Historical evaluation requires:

- **A relevant time backed by trustworthy evidence**, not just `signedAt` in the file.
- **Certificate path** and trust policy applicable to the case.
- **Revocation evidence** with proper provenance/validity.
- **Compromise timeline** and key/CA state.
- **Algorithm strength and security policy**.
- **Integrity of the document and all signed attributes**.
- **Business authorization** at signing time.

### States you should represent

Instead of merely:

~~~text
valid = true | false
~~~

use outcomes such as:

~~~text
CRYPTO_INVALID
CRYPTO_VALID_TRUST_ACCEPTED
CRYPTO_VALID_HISTORICAL_REVIEW_REQUIRED
CRYPTO_VALID_REVOKED_OR_UNTRUSTED
INDETERMINATE_MISSING_EVIDENCE
POLICY_REJECTED
~~~

This is a **logical classification sample**, not a universal enum across every system. Some protocols define their own result codes; preserve the semantics of applicable profiles/standards.

### “Revoked” is an input, not the entire verdict

The same revoked certificate can produce different outcomes for:

- A **signed contract with a trusted timestamp proven before compromise**.
- A **short-lived JWT presented after the signing key leaked**.
- A **release binary signed without authorization on the day of key misuse**.
- A **document with a claimed signingTime before the incident lacking any trusted timestamp**.

Policies must reflect **application type, timing, and protected assets**.

## 14. Scenario A: personal/enterprise private signing key leaks

When a raw private key is copied, an attacker can forge signatures that verifiers using the old public key validate as **cryptographically valid**.

### Key questions

1. **What is the earliest time** the key could have leaked?
2. Which signatures were created **before/during/after** the suspected exposure window?
3. Are there trusted timestamps **covering the signature bytes**?
4. Do TSA/CA evidence remain trustworthy and outside the compromise?
5. Are there workflow/recipient/transaction records proving signing intent and authority?
6. Were forged signatures sent or stored externally?
7. For what reason was the certificate revoked; is there an `invalidityDate` or additional incident data?
8. Do any verifiers continue accepting the old key without checking revocation?

### When exposure time is unknown

If **earliest plausible exposure = UNKNOWN**, an old timestamp only proves the signature existed by a date, **without ruling out that the adversary held the key prior to that date**. The outcome may need to be **review required**, rather than forcing `VALID` or `INVALID`.

### Do not delete keys to “fix old signatures”

Deleting the private key at the source does not erase issued signatures. If the attacker holds a raw copy, they can keep signing offline. Address **trust policies, certificate revocation, verifier updates, partner notifications, and forged outputs**.

## 15. Scenario B: non-exportable HSM used for unauthorized signing

This situation differs from raw key exposure.

### Context

Private key `invoice-signing-v4` was generated and kept inside an HSM as `non-exportable`. A workload holds `Sign` permissions on any digest without requiring `documentApprovalId`. The workload credential is stolen.

### What can be concluded

- The HSM may have produced **cryptographically valid signatures** on attacker commands.
- If key attributes and audits are reliable, **there is no basis yet to claim the raw key was exported**.
- Signatures created during the hijack window may **lack owner approval**.
- Valid signatures prior to misuse may have **independent business evidence** supporting continued consideration.

### What needs to be done

1. Block credentials, grants, and direct `Sign` paths.
2. Preserve HSM operation logs and application workflow logs.
3. Correlate **exact signed digests** against approved manifests/documents.
4. Identify outputs already distributed to recipients.
5. Generate a fresh signing key and constrain the API with **approved digest/transaction binding**.
6. Update public verification trust and handle v4 signatures per incident policy.
7. Run negative tests proving the new signer refuses unapproved documents.

**Rotating the key without fixing authorization leaves the new key open to the same abuse.**

## 16. Scenario C: CA private key compromised

If an **issuing CA or root CA** private key is compromised, scope can be vastly wider than a single end-entity signer.

### Risks

- Attackers can mint **fraudulent certificates** under that chain.
- Unofficial certificates absent from formal issuance systems may exist.
- Trust in many **leaf signing certificates** and PKI evidence is affected.
- CRL/OCSP checking must evaluate **trustworthiness of the CA/CRL signer and timing**.
- Revocation/trust remediation may require **CA rollover, subordinate reissuance, root program updates, and partner coordination**.

### Avoid simplistic reasoning

**“The leaf private key didn't leak so all signatures are fine”** can be false if the certificate chain was forged or verifiers trust a compromised trust anchor.

Conversely, never claim **every signature across the entire system is absolutely invalid** without evaluating scope, certificate issuance, timestamps/evidence, and policy.

### CA incident runbook

- Isolate CA signing operations, access, and backups/escrow.
- Investigate key material, issuance logs, and Certificate Transparency/audits where applicable.
- Identify affected chains, trust anchors, and relying parties.
- Issue alerts/revocations/reissuance per authorized PKI procedures.
- Update verifiers and trust stores with monitored rollback readiness.
- Preserve historical evidence, including **public cert chains, trusted timestamps, and audits**.
- Document the rationale for every trust decision on historical signatures.

## 17. Normal key rotation: must old signatures be discarded?

**Scheduled rotation** does not mean the old key was compromised.

~~~text
Day 01: Signing key v1 active.
Day 20: Create signing key v2 and distribute public key v2.
Day 25: Stop using v1 for new signatures.
Day 30: Verifiers still need public key v1 to verify v1 signatures.
~~~

### Reader/verifier-first cutover

For systems with multiple recipients:

1. Prepare **public verification key/cert v2** from a trusted source.
2. Teach verifiers `keyId/version` and **algorithm** v2.
3. Switch the **signing service to new-sign with v2 only**.
4. Block old workloads/regions from continuing to sign with v1.
5. Define a **legacy verification policy** for v1 signatures.
6. Retain public keys/evidence needed for retention.
7. If a compromise is discovered later, **re-evaluate** v1 signatures against the new timeline.

### Why not delete public key v1 immediately?

Without the public verification key, recipients cannot verify v1-signed documents, even completely valid ones. Public keys are not secrets; they can be archived per policy for historical verification.

**Retaining a public key for verification does not mean unconditionally trusting newly appearing signatures bearing `kid=v1`.**

## 18. Revoking a certificate differs from revoking key usage

A system has multiple “revocation” layers:

| Action | Impact on new-use | Impact on historical signatures |
| --- | --- | --- |
| Revoke IAM `Sign` permission | Blocks one HSM/KMS call path | Old signature bytes unchanged |
| Disable signing key resource | Provider may block all Sign calls | Public-key verification can still run |
| Destroy private key in HSM | Blocks signing from that copy; may lose recovery | Does not erase public signatures or guarantee erasing raw copies |
| Revoke X.509 certificate | Changes PKI trust state | Needs policy/time/evidence to evaluate |
| Remove key from JWKS | Verifiers generally stop accepting that key | May reject old JWTs even if mathematically valid |
| Invalidate JWT sessions/denylist | Blocks tokens past policy timestamp | Does not alter token signatures |
| Withdraw software release trust | Blocks artifact distribution/acceptance | Old artifacts need inventory/evidence |
| Supersede public key/certificate | Uses new signer for new signing | Old signatures may still verify historically |

### When saying “revoke an old signature,” define it precisely

Already-created asymmetric signatures are **immutable bytes**. Organizations do not “erase” the cryptographic property of a signature; instead they **withdraw trust, revoke certificates, stop accepting tokens/artifacts, or record transaction cancellation**.

For example, a contract may be **voided by a legal/business instrument**, not because the original signature's ECDSA math suddenly turned false.

## 19. JWT/JWS: historical signatures in tokens differ from long-term contracts

**JSON Web Signature (JWS)** protects integrity/authenticity under approved keys and algorithms. JWTs can be JWS-signed and are typically **short-lived**.

### When a JWT signing key is suspected exposed

An attacker holding the private key or shared HMAC secret can mint forged tokens with arbitrary `sub`, `aud`, `exp`, or other claims. Therefore:

- Do not just wait for existing tokens to expire if the attacker **can keep minting new tokens**.
- Block old signing key/new-use and update **verifier trust/JWKS**.
- Where appropriate, revoke sessions/refresh tokens, denylist `jti`, or advance issuer epochs.
- Validate `iss`, `aud`, `exp`, `nbf`, token type, allowed `alg`, key source, and policy.
- Never trust `kid`, `jku`, `x5u`, or JWKs self-specified by untrusted tokens without trust restrictions.
- Account for JWKS cache durations and **rollover across multiple services/regions**.

### Should the old `kid` remain in JWKS?

In normal rotation, verifiers may temporarily need the old public key to validate unexpired tokens.

When a key is compromised, **continuing to trust the old key** can let an attacker keep minting forged tokens until trust is cut. Decide based on risk tier and authentication architecture—possibly accepting **invalidating legitimate tokens too** to eliminate risk.

### `iat` inside a JWT is not a trusted timestamp

The `iat` claim sits in the token payload signed by **the very key that may have leaked**. An attacker holding the private key can sign a token with any `iat` they choose. **Never use `iat` as independent proof a token was issued before compromise.**

### JWTs also need business provenance

Even when a JWT verifies true, it could have been minted improperly via a signing oracle. Investigations must link **issuer logs, authorized sessions, event IDs, and credential chains**, not merely check the signature.

## 20. Software releases, container images, and artifact signing

Historical signatures on software serve different goals than document signatures:

- Users need to know an artifact comes from the **right source and was not modified**.
- Systems may enforce **release approvals, build provenance, digests, and transparency logs**.
- When a signing key leaks, an attacker can create **malicious artifacts with cryptographically valid signatures**.

### Questions to verify

1. Which **exact digest** of which artifact was signed?
2. Does the signature bind an **image digest, manifest, package, or mutable tag**?
3. Do build/release pipelines show an approved change and source commit provenance?
4. Are there trustworthy **transparency logs, independent attestations, or timestamps**?
5. Where and since when was the release key exposed?
6. Which published artifacts must be **withdrawn/quarantined/re-signed**?
7. Which **key IDs and policies** do verifiers/download clients trust?
8. Do offline clients or old caches still accept v1 artifacts?

### A valid signature does not guarantee a safe artifact

If an attacker can invoke HSM Sign, malicious artifacts can be signed **with the genuine private key**. Bind signing to **approved digests and build provenance**, rather than granting blanket `Sign` to CI runners.

### Handling historical release signatures

A release with trusted timestamps/transparency/provenance **prior to compromise** has a different assessment basis than an artifact appearing after key exposure. Yet if **earliest exposure** is unknown, rely on independent evidence and distribution trust decisions rather than assuming safety.

## 21. PDFs, invoices, and contracts: historical signatures may be judged differently

An e-contract or digitally signed invoice is typically retained far longer than a JWT. Factors to evaluate:

- Original signed bytes, PDF signed revision/byte range, and post-signing modifications.
- Signer certificate, key usage, and certificate chain.
- **Trusted signature timestamp**, if present, and token coverage.
- CRL/OCSP, TSA evidence, trust lists, or industry policies.
- Suspected compromise time, investigating whether created before or inside the window.
- Signer role/delegation/approval and organizational authority.
- Business state of the transaction (cancelled, amended, or completed).
- Retention duties and verifiability with independent software.

### Three outcomes to separate

**“Cryptographically valid signature”** does not equal **“signer approved the transaction”**, and neither unilaterally determines **“the contract remains legally enforceable.”**

Legal conclusions depend on **applicable law, signature profiles, trust policies, evidence, contracts, and dispute-resolution procedures**. Technical documentation must never promise that every TSA-stamped signature is legally accepted or every revoked certificate is retroactively void.

### If old signatures already carry validation evidence

Preserve the **entire evidence bundle** and verify its integrity controls. Never save just a screenshot of a PDF reader's “green valid checkmark”; UI rendering can shift with trust stores, time, or policy.

## 22. Workflow for evaluating historical signatures after compromise

An evaluation workflow can begin by asking **“which type of signature is being checked?”**.

~~~mermaid
flowchart TD
    A[Historical signature] --> B{Cryptographic Verify passes?}
    B -->|No| X[CRYPTO_INVALID or wrong data]
    B -->|Yes| C[Right key ID, signer, algorithm, and scope?]
    C -->|No| U[UNTRUSTED / KEY_MISMATCH]
    C -->|Yes| D[Check certificate/path or key registry]
    D --> E[Check revocation, compromise timeline]
    E --> F{Valid trusted time evidence present?}
    F -->|Yes| G[Compare token/imprint against suspected leak time]
    F -->|No| H[Distrust self-declared time; review or indeterminate]
    G --> I[Check business approval and signed content]
    H --> I
    I --> J[Policy decision: accept/reject/review]
~~~

**This diagram is a logical sequence**, not a replacement for a standards-compliant PDF/CMS/XMLDSig/PKIX validator, nor does it assert a timestamp is always conclusive.

### Separate fact-finding from policy decisions

Store **factual findings**:

~~~text
cryptoSignatureValid       = true
signerIdentityValidated    = true
certificateRevoked         = true
revocationReason           = keyCompromise
trustedTimeEvidence        = missing
earliestExposureTime       = unknown
businessApprovalEvidence   = present
~~~

and only then apply **policy** to return a status.

### When evidence is missing

Statuses like **`INDETERMINATE` or `REVIEW_REQUIRED`** are more honest than forcing `VALID`. A mathematically verified signature lacking trust/time data may still require specialist review.

## 23. Java 11+: old signatures still verify after rotation

The Java example below illustrates the **independence between crypto verification and trust decisions**.

- Generates **two separate EC P-256 key pairs** for v1 and v2.
- Signs data with v1, then signs anew with v2.
- Verifies v1's signature with **public key v1** after the registry marks v1 `COMPROMISED`.
- Demonstrates that altering content or using public key v2 **fails to verify v1's signature**.
- Policy logic places v1 signatures into `HISTORICAL_REVIEW_REQUIRED` even though verification returns true.

**The code does not implement PKI certificates, CRL/OCSP, TSA, or trusted signing times.** It must never be used directly to declare historical signatures accepted in production.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;

public final class HistoricalSignatureAfterCompromiseDemo {

    enum KeyState {
        ACTIVE,
        RETIRED,
        SUSPECTED_COMPROMISE,
        COMPROMISED
    }

    enum Decision {
        CRYPTO_INVALID,
        ACCEPT_CURRENT_KEY_IN_DEMO,
        HISTORICAL_REVIEW_REQUIRED
    }

    static final class PublicKeyRecord {
        final String keyId;
        final PublicKey publicKey;
        final KeyState state;

        PublicKeyRecord(String keyId, PublicKey publicKey,
                        KeyState state) {
            this.keyId = keyId;
            this.publicKey = publicKey;
            this.state = state;
        }
    }

    static KeyPair generateP256() throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"),
                new SecureRandom());
        return generator.generateKeyPair();
    }

    static byte[] sign(KeyPair signer, byte[] payload)
            throws GeneralSecurityException {
        Signature signature = Signature.getInstance("SHA256withECDSA");
        signature.initSign(signer.getPrivate(), new SecureRandom());
        signature.update(payload);
        return signature.sign();
    }

    static boolean verify(PublicKey key, byte[] payload,
                          byte[] sigBytes)
            throws GeneralSecurityException {
        Signature verifier = Signature.getInstance("SHA256withECDSA");
        verifier.initVerify(key);
        verifier.update(payload);
        return verifier.verify(sigBytes);
    }

    static Decision decideDemo(boolean cryptoValid,
                               PublicKeyRecord key) {
        if (!cryptoValid) {
            return Decision.CRYPTO_INVALID;
        }
        if (key.state != KeyState.ACTIVE) {
            // Never auto-accept based on claimed signingTime.
            // Must inspect PKI, timestamps, compromise, and approvals.
            return Decision.HISTORICAL_REVIEW_REQUIRED;
        }
        return Decision.ACCEPT_CURRENT_KEY_IN_DEMO;
    }

    public static void main(String[] args) throws Exception {
        KeyPair oldKey = generateP256();
        KeyPair newKey = generateP256();

        byte[] document = "approved-invoice-demo"
                .getBytes(StandardCharsets.UTF_8);
        byte[] changedDocument = "altered-invoice-demo"
                .getBytes(StandardCharsets.UTF_8);

        byte[] oldSignature = sign(oldKey, document);

        // Key v1 may be compromised: public v1 still verifies.
        PublicKeyRecord oldRecord = new PublicKeyRecord(
                "invoice-signing-v1", oldKey.getPublic(),
                KeyState.COMPROMISED);

        PublicKeyRecord newRecord = new PublicKeyRecord(
                "invoice-signing-v2", newKey.getPublic(),
                KeyState.ACTIVE);

        boolean oldCryptoValid = verify(
                oldRecord.publicKey, document, oldSignature);
        boolean changedValid = verify(
                oldRecord.publicKey, changedDocument, oldSignature);
        boolean wrongKeyValid = verify(
                newRecord.publicKey, document, oldSignature);

        byte[] newSignature = sign(newKey, document);
        boolean newCryptoValid = verify(
                newRecord.publicKey, document, newSignature);

        System.out.println("Old signature crypto-valid: "
                + oldCryptoValid);
        System.out.println("Old signature policy: "
                + decideDemo(oldCryptoValid, oldRecord));
        System.out.println("Changed content accepted: "
                + changedValid);
        System.out.println("Old signature with new public key: "
                + wrongKeyValid);
        System.out.println("New signature crypto-valid: "
                + newCryptoValid);
        System.out.println("New signature demo-policy: "
                + decideDemo(newCryptoValid, newRecord));

        // Production must validate key registry and signer identity,
        // revocation evidence, TSA, approval, and incident timeline.
        // Never log private keys or sensitive documents.
    }
}
~~~

### Typical output

~~~text
Old signature crypto-valid: true
Old signature policy: HISTORICAL_REVIEW_REQUIRED
Changed content accepted: false
Old signature with new public key: false
New signature crypto-valid: true
New signature demo-policy: ACCEPT_CURRENT_KEY_IN_DEMO
~~~

### Security limitations

1. **No certificate chain or trust store**; public keys are generated and inserted directly into a demo registry. Production must verify **who owns the key**.
2. `COMPROMISED` is merely a test state; **exposure timing data is absent**.
3. No trusted timestamps. Code **must never auto-accept old signatures based on claimed time**.
4. Decision `ACCEPT_CURRENT_KEY_IN_DEMO` **is not production trust validation**; it illustrates policy only.
5. No IAM/HSM signing boundary; private keys reside in the same JVM.
6. ECDSA signatures vary across runs on the same payload; what matters is **proper verification**, not comparing signature bytes.
7. Lacks auditing, signed document formats, chain revocation, algorithm deprecation, or retention.
8. Existing signatures do not lose verify-ability when key v1 is marked compromised.
9. If an attacker holds private key v1, they can produce **another signature that also returns verify=true**; the example cannot prevent that.
10. Demo runs no provider integration tests; use **test vectors and a PKI/TSA test environment** for real deployment.

## 24. Policy model for checking historical signatures

A signature governance system can store a separate **policy version** without altering signature bytes.

~~~yaml
schemaVersion: "1"
policyId: "historical-invoice-signature-validation"
revision: "v4"
signaturePurpose: "INVOICE_APPROVAL"
algorithmPolicy:
  allowedCurrentAlgorithms: ["ECDSA_P256_SHA256", "RSA_PSS_SHA256"]
  verifyAlgorithmParameters: true
identity:
  requireTrustedSignerIdentity: true
  requireApprovedRoleAtSigning: true
  checkCertificateKeyUsage: true
temporalEvidence:
  requireTrustedTimeForCompromisedKeyHistoricalAcceptance: true
  rejectSelfDeclaredSigningTimeAsSoleEvidence: true
  validateTimestampImprintAndTsaTrust: true
revocation:
  checkSignerAndRelevantIssuerStatus: true
  useVerifiedHistoricalRevocationEvidence: true
  treatUnknownAs: "INDETERMINATE"
incident:
  considerEarliestPlausibleExposureTime: true
  requireManualReviewWhenExposureTimeUnknown: true
business:
  requireApprovedDocumentDigest: true
  ensureDocumentRevisionMatchesSignedBytes: true
resultModel:
  - "CRYPTO_INVALID"
  - "TRUST_ACCEPTED"
  - "TRUST_REJECTED"
  - "HISTORICAL_REVIEW_REQUIRED"
  - "INDETERMINATE_MISSING_EVIDENCE"
audit:
  logKeyIdAndPolicyRevision: true
  prohibitRawPrivateKeyAndSensitivePayload: true
~~~

**This is a conceptual requirements spec**, not configuration directly usable by any specific PKIX/PAdES/JWS library.

### Should `trusted timestamp = accepted` be the default?

No. A valid timestamp **does not replace**:

- Certificate/identity trust.
- Key purpose scope and business approval.
- Evaluating whether the key leaked prior to the timestamp.
- Revocation/CA/TSA compromise checks.
- Signed content and algorithm security checks.

**Policies must combine multiple evidence items**, rather than relying on a `hasTimestamp` boolean.

## 25. Key inventory and retention for old signatures

When rotating/revoking signing keys, retain **traceability linking keys–artifacts–certificates–incidents**.

### Minimum key inventory

| Field | Purpose |
| --- | --- |
| `keyId/materialVersion` | Identifies exact private/public key pair |
| `keyPurpose` | `INVOICE_SIGNATURE`, `RELEASE_SIGNING`, `JWT_SIGNING`... |
| `keyOrigin` | HSM-generated, imported, restored |
| `publicVerificationMaterial` | Public key/certificate archive |
| `certificateSerial/issuer` | Look up right object in CRL/OCSP |
| `cryptoperiod` | When the key is permitted to sign anew |
| `keyState` | Active, retired, suspected, compromised, destroyed |
| `incidentRef` | Links earliest exposure and evidence |
| `trustDistribution` | JWKS, certificate chains, verifier configs |
| `artifactsSigned` | Mapping to document digests or release manifests |
| `timestampEvidenceRefs` | TSA tokens and archives |
| `validationPolicyVersion` | Explains why signatures were accepted/rejected |
| `retention/hold` | Retention obligations and re-verification capability |

### Avoid keeping raw private keys “to verify old signatures”

Raw private keys are never needed to verify. Keeping suspected compromised private keys in multiple places only increases risk and custody burden. Review **forensic procedures, retention duties, and recovery** before destroying key material.

### Backup data may still hold old signatures

PDFs, emails, object versions, signed releases, database snapshots, and ledgers may still be accessed years later. If key v1 is purged from every registry, historical verification breaks. The solution is **archival public keys + evidence + policy**, never re-enabling Sign with key v1.

## 26. Audits and evidence when deciding whether historical signatures remain trustworthy

Every significant validation should retain enough metadata to **reconstruct the conclusion**.

~~~yaml
schemaVersion: "1"
eventType: "HISTORICAL_SIGNATURE_VALIDATION"
eventId: "val-2030-0099"
documentReference: "invoice-archive-0042"
signedDigestReference: "digest-ref-0042"
signatureReference: "signature-id-22"
key:
  keyId: "invoice-signing-v3"
  certificateIssuerRef: "approved-issuer"
  certificateSerialRef: "serial-ref"
cryptography:
  algorithm: "ECDSA_P256_SHA256"
  verificationResult: "VALID"
trust:
  chainResult: "VALIDATED_FOR_SELECTED_POLICY"
  revocationResult: "REVOKED_KEY_COMPROMISE"
  trustedTimeEvidence: "PRESENT_AND_VALIDATED"
  historicalAssessment: "REVIEW_REQUIRED"
incident:
  incidentRef: "INC-2030-042"
  earliestPlausibleExposureUtc: "UNKNOWN"
business:
  approvalReference: "invoice-approval-22"
decision:
  finalResult: "HISTORICAL_REVIEW_REQUIRED"
  policyRevision: "historical-validation-v4"
observedAtUtc: "2030-05-20T08:00:00Z"
~~~

Never put **private keys, raw DEKs/KEKs, confidential document plaintexts, HSM PINs, or bearer tokens** into audits. Apply appropriate access controls to `documentReference` and `signedDigestReference` to prevent PII leaks.

### Audit “valid” must state which layer passed

Events should avoid logging only `signatureValid=true`. Distinguish:

- `cryptographicVerification`.
- `certificateChainValidation`.
- `revocationEvidence`.
- `trustedTimestampValidation`.
- `businessAuthorization`.
- `finalPolicyDecision`.

If the validation service reports `TRUST_ACCEPTED`, make **policy revision and evidence IDs** traceable rather than just a green badge.

### Evidence preservation

Source logs, CA/TSA responses, and incident notes need integrity, retention, and independent edit/delete permissions. Use **append-only/WORM, log signing, hash chains, or archive timestamps** where appropriate; these controls complement rather than replace access control and source-data accuracy.

## 27. Incident response: what to do with historical signatures?

When a private signing key is suspected exposed or the signing API abused, organize response across phases.

### Phase A — Isolate and preserve evidence

1. Open an incident and identify the **key ID/material version**, issuer, and certificate.
2. Revoke credentials/grants and block invalid direct `Sign` paths.
3. Preserve **HSM/KMS Sign logs, IAM policy changes, and release/transaction approvals**.
4. Determine **raw key exposure** vs **API signing misuse**.
5. Record **earliest plausible exposure**, detection time, and confidence.
6. Do not delete keys/evidence to “clean up” before evaluating retention.
7. Notify key owners, custodians, security, PKI/release/data owners per runbook.

### Phase B — Cut over to a new key

1. Generate key pair v2 from a trusted source, proper purpose, non-exportable when required.
2. Verify trust, certificate, algorithms, IAM, and auditing.
3. Distribute **public verification key/certificate v2** over a trusted channel.
4. Switch the signing service to **new-sign v2** and block new-sign v1.
5. Update verifier policies, JWKS/PKI/trust stores, and caches.
6. Avoid failing open to v1 when provider/key v2 is unavailable.
7. Run negative tests with the compromised/retired key.

### Phase C — Review historical signatures

1. Inventory **documents, JWTs, release artifacts, and certificates** tied to key v1.
2. Separate cohorts before/during/after the suspected exposure window.
3. Gather **trusted timestamps, CRL/OCSP, certificate chains, and approvals**.
4. Evaluate each cohort per **application policy**.
5. Assign `ACCEPT`, `REJECT`, `REVIEW`, or `INDETERMINATE` with evidence.
6. Notify relying parties as needed; revoke offending tokens/artifacts.
7. Store outcomes, policy revision, residual risk, and follow-up ownership.

### Phase D — Close the incident

Close only after verifying **root cause**, audit capability, old-key state, affected data/signatures, updated recipients, and long-term re-verifiability. **Rotation completed** does not mean **historical signatures reviewed**.

## 28. Three illustrative scenarios

### 28.1. Contract signed before the private key leaked

An enterprise signs contract A, and a trusted TSA timestamps the **signature value**. Later, security discovers the private signing key may have been copied.

**If** investigation provides strong evidence that **earliest plausible exposure occurred after the trusted timestamp**, contract A has stronger grounds for historical consideration. You still need chain, revocation, business approval, and transaction validity.

**If** exposure timing cannot be determined, do not let an old timestamp automatically prove a legitimate signer. The outcome may be **historical review required**.

### 28.2. CI release signer used as a signing oracle

The private key stays in a non-exportable HSM. The workload signing API is hijacked; the attacker submits an unapproved binary's digest and the HSM signs it successfully.

Evidence shows the **signature is crypto-valid**, yet the digest is absent from release approvals. You must **withdraw the artifact, block the signing oracle, rotate the key if appropriate, update verifier trust, and audit the output list**.

**Lesson:** Unauthorized signatures can still occur with zero raw key leakage.

### 28.3. JWT signing key exposed on the same day a token was issued

A JWT is presented today with `iat` claiming yesterday, verifying under public key v1. Raw private key v1 is confirmed leaked.

`iat` is self-asserted by the token creator; an attacker with the private key can sign any `iat` they want. **Never use `iat` to prove a token was issued prior to the incident.**

In an authentication system, the fix may be **ending trust in v1, moving issuer to v2, and invalidating affected tokens/sessions**. That may reject some valid old tokens, yet is necessary to block forged tokens. This decision differs from historical validation of contracts bearing TSAs and independent evidence.

## 29. Testing and negative tests

A historical policy is trustworthy only after testing **cryptography, trust, timing, and business rules**.

### Cryptographic tests

1. Valid signature with right payload and right public key returns `true`.
2. Flipping one byte in signed payload fails verification.
3. Public key from a different key version cannot verify old signatures.
4. Wrong algorithm/parameters rejected without automatic downgrade.
5. Signed attributes/canonicalization conform to profile.
6. PDF signatures with incremental updates verify the exact **signed revision**.

### Trust and timing tests

1. Certificate expired today yet backed by valid historical evidence: returns policy-defined result rather than defaulting one way.
2. Certificate revoked `keyCompromise`: validator evaluates both plausible exposure time and timestamp evidence.
3. Self-declared `claimedSigningTime` is **insufficient** to prove pre-compromise.
4. Modified timestamp token or imprint mismatching signature: rejected.
5. Untrusted TSA certificate/path: token not accepted as trusted time.
6. OCSP/CRL `unknown` or missing evidence: handled as `INDETERMINATE` per policy.
7. Different `revocationDate` and `invalidityDate` values: handled per semantics, not equated.
8. Certificate chain with compromised intermediate or altered trust anchor: do not validate leaf alone.
9. Expired archive timestamp/weak algorithm: checked and covered by evidence renewal.
10. Modifying system clock **does not make verifiers trust claimed time**.

### Application tests

1. JWT with valid signature yet wrong `aud`: rejected.
2. Valid v1 JWT after compromise trust cutover: rejected per incident policy.
3. Token supplying `kid`/URL pointing to attacker key: arbitrary trust selection rejected.
4. HSM `Sign` on unapproved digest: business gateway blocks.
5. Validly signed release manifest with modified artifact digest: rejected.
6. Current PDF modified outside signed revision against policy: detected.
7. Old signature lacking evidence: review/indeterminate status, never auto-pass.
8. Verifier missing old public key after rotation: clear trust/config error, never tries private keys.
9. Key v1 compromised: system never **new-signs with v1** even while archiving public verification material.
10. Audits log crypto result/trust/policy/incident reference without secrets.

### Operational tests

- JWKS cache lag/multi-region rollouts.
- PKI CRL/OCSP unavailable and offline archival evidence.
- Trust store versions and timestamps/timezones.
- Application rollback does not re-enable old signing keys.
- Backup/restore of documents/evidence preserves chains.
- Rebuilding signature inventory from key IDs/certificate serials.
- Revocation notices to relying parties and response tracking.
- Incident tabletops for **key leak**, **signing-oracle misuse**, and **CA compromise**.

## 30. Common mistakes evaluating historical signatures

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Revoking key makes all `Verify()` return false” | Confuses math with trust | Verify public key independently; evaluate policy separately |
| “`Verify()` true means document is definitely valid” | Skips identity/time/approval | Separate crypto, PKI, temporal, and business layers |
| Treating `signedAt` inside file as trusted time | Attacker can backdate | Independent trusted timestamp/evidence |
| Treating JWT `iat` as proof pre-leak | Attacker can self-sign time | Session/issuer logs, trust cutover |
| Assuming timestamp always proves signer authority | TSA does not check authorization | Business approvals and identity checks |
| Assuming post-leak timestamp “saves” every signature | Forged signatures can be timestamped | Compare against earliest exposure |
| Treating `revocationDate` as exact raw key leak time | Wrong timeline | Investigate `invalidityDate` and evidence |
| Treating `expired` cert as voiding all prior signatures | Breaks historical validation | Policy + trusted time + chain evidence |
| Treating CRL/OCSP `good` as no private-key leak | Misreads status semantics | Assess compromise separately |
| Treating OCSP `unknown` as `good` | Fail open | Indeterminate/review per policy |
| Not verifying OCSP/CRL signer authorization | Trusts forged status data | Verify response/CRL signatures and issuer |
| Not archiving validation evidence | Future PKI URLs unreachable | LTV/archival and renewal |
| Saving only screenshot of “valid” badge | Cannot reconstruct evidence | Archive signed bytes, chain, TSA, policy |
| Deleting public key v1 after rotation | Cannot verify historical signatures | Archive public verification material |
| Keeping v1 in JWKS forever after compromise | Attacker can keep forging JWTs | Incident trust cutoff |
| Treating token-supplied `kid` as trust anchor | Key substitution | Allowed issuer/key registry |
| Not distinguishing private key leak from Sign API misuse | Wrong remediation | Investigate boundaries, outputs, and credentials |
| Rotating HSM key while still allowing arbitrary digest signing | Signing oracle repeats | Exact digest approval and SoD |
| Assuming non-exportable HSM prevents forged signatures | Underestimates API misuse | Business-level signing gate |
| Checking leaf cert only, ignoring issuing CA | Misses CA compromise | Path/trust chain incident handling |
| Treating all historical signatures as legally void | Unsupported legal conclusion | Policy and evidence under applicable law |
| Treating contract signatures like JWTs | Wrong retention/threat model | Use-case-specific validation |
| Verifying only mutable artifact tags | Artifact substitution | Sign/verify immutable digests/manifests |
| Checking one PDF byte range and trusting whole file | Misses incremental edits | Profile-aware PDF validator |
| Using claimed timestamp as CA validity time | Backdating | Trusted temporal evidence |
| Changing algorithms while leaving weak hash evidence unrenewed | LTV weakens | Evidence renewal before degradation |
| Deleting private key to “erase” issued signatures | Signatures still exist | Revocation/trust/business actions |
| Logging full sensitive signed documents to SIEM | Data leak | Metadata references, least privilege |
| Logging only `signatureValid=true` | Unknown which layer passed | Structured validation decisions |
| Closing incident as soon as writers move to v2 | Misses v1 signatures | Separate historical signature review |

## 31. Production checklist: handling impacts on historical signatures

### A. Scope identification

1. **Key identity:** Are key ID/material version, signer/certificate serial, issuer, and purpose known?
2. **Event:** Scheduled rotation, certificate expiry, revocation, suspected raw leak, or API misuse?
3. **Asset type:** PDF/contract, JWT, software artifact, CA certificate, or HMAC message?
4. **Inventory:** Is there a list of related signatures/artifact digests/public keys?
5. **Incident timeline:** Are earliest plausible exposure, detection, revocation, cutover, and verification times clear?
6. **Confidence:** Are confirmed facts separated from hypotheses?
7. **Raw key vs oracle:** Clarified whether bytes leaked or only Sign permissions were abused?
8. **CA scope:** Is there intermediate/root or TSA compromise?

### B. Cryptographic and trust checks

9. **Signed bytes:** Do you have the original data with right revision/canonicalization?
10. **Algorithm:** Did the signature use an approved profile and parameters?
11. **Public key:** Does the verifier pull from a trusted source rather than self-declared `kid`?
12. **Crypto:** Is verification outcome recorded independently of trust outcome?
13. **Certificate chain:** Were path, validity, key usage, and policies checked?
14. **CRL/OCSP:** Were source, signature, freshness, and revocation status verified?
15. **Revocation reason:** Are `keyCompromise`, `cACompromise`, `superseded` distinguished?
16. **Time distinction:** Are `revocationTime`, `invalidityDate`, `thisUpdate`, `producedAt` kept distinct?
17. **Trusted timestamp:** Are TSA trust, signature, imprint, and token scope verified?
18. **No self-declared time trust:** Are `signedAt`, JWT `iat`, PDF metadata rejected as sole proof?
19. **LTV evidence:** Are CRL/OCSP, cert chains, timestamps archived with a renewal plan?
20. **Policy version:** Can decisions be reconstructed both today and historically?

### C. Business and incident handling

21. **Authorization:** Is there evidence the digest/transaction was approved by an authorized person?
22. **Signer isolation:** Were compromised credentials/grants and unauthorized direct Sign paths blocked?
23. **Fresh key:** Was signing key v2 generated from a trusted source with proper permissions?
24. **Verifier readiness:** Were public key/cert v2 distributed prior to new-sign cutover?
25. **No old new-sign:** Do workloads and regions no longer sign with v1?
26. **Old public verification:** Is historical checking preserved without trusting forged signatures?
27. **JWT incident:** Are cutoffs/denylists/session revokes and JWKS caches handled?
28. **Release incident:** Are artifact provenance, withdrawal/quarantine, and immutable digests covered?
29. **Document incident:** Are crypto validity, temporal evidence, and business/legal validity separated?
30. **CA incident:** Are chains, relying parties, and trust anchors handled per runbook?
31. **Unknown exposure time:** Are signatures lacking evidence sent to review rather than auto-passed?
32. **Partner notice:** Have recipients received scoped trust-change notifications?

### D. Archiving, testing, and auditing

33. **Evidence retention:** Are signed bytes, public certs, TSAs, CRL/OCSP, approvals, and incident notes stored?
34. **Archive renewal:** Is there a plan for when hashes/TSA certs/algorithms approach deprecation?
35. **Privacy:** Are private keys, sensitive documents, and bearer tokens kept out of SIEM?
36. **Audit separation:** Are crypto, trust, business, and final policy decisions logged separately?
37. **Negative tests:** Were wrong keys, modified payloads, bad TSAs, unknown OCSP, and key leaks tested?
38. **PDF revisions:** Are post-signing edits checked against policy?
39. **JWT claims:** Are `iss/aud/exp/nbf/alg/kid` and issuer trust verified?
40. **Cross-region:** Are verifier/JWKS/PKI/trust-store caches synchronized per plan?
41. **Rollback:** Does rollback avoid re-enabling v1 for signing if v2 errors?
42. **Restore drill:** Can historical signatures be verified from independent backups/evidence?
43. **Residual risk:** Is it documented that attackers may still hold raw keys/copies and old outputs cannot be erased?
44. **Closure:** Are owners, policy revisions, evidence, and decisions recorded for each old-signature cohort?

## 32. Summary

**Impact on historical signatures** when a signing key is revoked or compromised is a problem of **trust over time**, not merely cryptographic arithmetic. **Old signatures can still `Verify() == true` under the old public key** even after the private key leaks or the certificate is revoked. Yet that **does not prove** an authorized person signed, a self-declared time is true, or the signature remains acceptable under policy.

Drawing sound conclusions requires checking **signed bytes, public-key identity, certificate paths, CRL/OCSP, trusted timestamps, compromise timelines, business approvals, and algorithm security**. A trusted timestamp can prove a signature existed no later than a milestone, yet **cannot cure a key exposed prior to that milestone** and never replaces authorization. For **JWTs**, continuing to trust an old signing key post-compromise enables forged tokens; for **contracts/PDFs** under long-term retention, use historical validation; for **software releases**, match exact artifact digests and provenance; for **CA compromise**, evaluate the entire trust chain.

**Rotating to a new signing key and blocking new-sign v1 is necessary but insufficient.** Organizations must also **archive public verification material, preserve evidence, classify historical signatures, update relying parties, and produce `ACCEPT/REJECT/REVIEW/INDETERMINATE` decisions grounded in transparent policies**. Never erase the entire past based solely on a `REVOKED` label, and never trust all old signatures solely because an API returns `true`.
