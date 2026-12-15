# Impact Scoping — Isolating Key Compromise Incidents and Cryptographic Privilege Misuse

In the **Revocation and Compromise** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **impact scoping** (*blast-radius analysis*) is the process of clarifying **which keys or key-usage permissions may have been compromised, which assets depend on them, over what timeframe, and what security consequences can actually occur**.

When receiving an alert such as "a KMS key was leaked" or "a JWT signing key shows signs of unauthorized use," the first action is not simply swapping an alias or generating a new key. The incident response team needs to answer concrete questions:

- **What was compromised?** Raw DEK/KEK/private key, a service account with API permissions, an encrypted key backup, a public key/trust store, or only metadata?
- **What can the attacker do?** Read ciphertext, request KMS `Decrypt`, forge signatures, wrap a new DEK, modify IAM, or download key copies?
- **Which assets are in the dependency chain?** DEKs wrapped under a KEK, data encrypted with a DEK, signatures created with a private key, tokens trusted by verifiers, backups/regions still holding material?
- **How long is the risk window?** From the earliest plausible exposure time until the relevant permissions, key usage, caches, and trust are genuinely contained.
- **How strong is the evidence?** Are there logs of successful operations, or do we only know the attacker had access capability? Are logs complete?
- **Which actions fix each category of damage?** Revoking IAM, rotating KEK, **re-encrypting with a new DEK**, revoking trust, invalidating tokens, handling backups, or recovering data?

**Core principle:** **"A key being related to data" does not mean "the data has been read"; "seeing no access logs" also does not mean "the data is safe."** You must distinguish **potential impact scope**, **confirmed impact**, and **evidence gaps**. Every conclusion must be grounded in **key type, actual attacker capability, dependency graph, timeline, and log quality**.

This lesson connects incident scoping to symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, auditing, and **the key lifecycle from generation, provisioning, storage, and usage to rotation, revocation, and destruction**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **key material compromise**, **key-operation credential compromise**, **policy compromise**, **metadata/trust compromise**, and **public-key exposure**.
2. Determine scope across four axes: **confidentiality, integrity, authenticity/authorization, and availability**.
3. Build a **dependency graph** connecting principal → KMS/HSM capability → KEK → wrapped DEK → ciphertext → object/backup/tenant/region.
4. Investigate by **actual key material/version**, not only dynamic aliases or application logical names.
5. Construct an **exposure window** with earliest plausible time, detection time, and effective containment time, including cache and replication lag.
6. Scope separately for **DEK, KEK, private signing key, HMAC secret, CA/root key, KEM/agreement key**, and RNG/nonce failures.
7. Know when **rewrap** is necessary yet **insufficient**, and when you must **re-encrypt data, replace signing trust, invalidate tokens, or fix permissions**.
8. Build a classification table of **confirmed / likely / possible / unknown / excluded with evidence** without making definitive claims when telemetry is missing.
9. Read a **Java 17** example traversing a dependency graph to generate potentially affected candidates, and understand that a graph **does not confirm the attacker decrypted the data**.
10. Write an evidence-backed incident scope report to support containment, recovery, auditing, notification decisions, and risk governance.

## 2. What Does "Impact Scope" Include?

A conclusion like "2 keys are affected" is usually too narrow. You need to describe **assets, permissions, users, time, impact types, and uncertainty**.

| Analysis Dimension | Question | Example |
| --- | --- | --- |
| **Key material** | Which secret/private material may have been read or used? | DEK-v7, KEK-v3, signing-key-v4. |
| **Capability** | Which operations does the attacker have? | `Decrypt`, `Sign`, `ReEncrypt`, `CreateGrant`, backup file download. |
| **Data/dependencies** | Which objects are protected or authenticated by that key? | 1,200 invoices, 30 backup snapshots, JWT issuer. |
| **Identity and permissions** | Which principal, tenant, region, or workload could be abused? | Batch worker role scoped only to tenant A. |
| **Time** | In what window did the attack capability exist? | From the first moment the credential could have been stolen until all grants were revoked. |
| **Consequence** | Is there risk of reading, tampering, forgery, or disruption? | Invoice confidentiality, webhook integrity, encrypted backup availability. |
| **Evidence** | What has been observed versus what is assumed? | KMS `Decrypt` success logs versus a key inventory edge. |

### 2.1. Four Impact Axes Should Not Be Collapsed into One Label

- **Confidentiality:** plaintext or secrets may be disclosed.
- **Integrity:** ciphertext, data, or state may be modified while still being accepted by the system if the attacker holds the appropriate key or operation.
- **Authenticity/authorization:** the attacker can forge tokens, signatures, MACs, or request decryption under a legitimate identity.
- **Availability:** disabling/deleting keys, breaking grants, or corrupting key mappings can render data inaccessible.

For example, an attacker with only **KMS DisableKey** permission can cause severe **availability impact** without **automatically being able to read plaintext**. Conversely, someone holding a raw DEK can decrypt ciphertext without leaving API logs in KMS, provided they hold the corresponding ciphertext.

### 2.2. Potential Impact Differs from Confirmed Impact

```text
Key A can unwrap DEK B
  -> Data under DEK B is a candidate requiring investigation.

Attacker actually possesses Key A and DEK B's ciphertext
  -> Technically capable of recovering DEK B.

Evidence exists that attacker recovered DEK B and read object C
  -> Confirmed exposure for data C per evidence level.

No operations found in logs
  -> Not sufficient to exclude if attacker has offline material,
     logs are lost/incomplete, or retention does not cover the window.
```

Do not use the record count in inventory as a substitute for the count of records **actually read**, and do not restrict investigation solely to records with API logs when offline access paths exist.

## 3. Classifying the Incident Starting Point

To scope accurately, first define the **root exposure hypothesis** — the hypothesis of the compromised source. If defined incorrectly from the start, dependency traversal can either overstate or miss impact.

| Suspected Source | What the Attacker Can Achieve | What Must Not Be Inferred Yet |
| --- | --- | --- |
| **Raw DEK leaked** | Decrypt matching ciphertexts the attacker obtains; can create valid ciphertexts/tags under that DEK. | Does not automatically yield the KEK or data under other DEKs. |
| **Raw KEK leaked** | Can unwrap compatible wrapped DEKs the attacker collects. | Does not automatically prove all wrapped DEKs/ciphertexts were obtained. |
| **Private signing key leaked** | Forge valid signatures per the key and scheme; spoof messages while verifiers still trust the key. | Does not automatically decrypt data using a signing key. |
| **HMAC secret leaked** | Create/verify MACs for the corresponding message domain. | Does not identify which party created a MAC if multiple parties hold the secret. |
| **KMS principal/credential compromised** | Call the APIs/keys/contexts permitted by IAM/grants during the compromise window. | Does not automatically imply a non-exportable raw KEK was exported. |
| **KMS/HSM admin credential compromised** | Can modify grants, key policies, or disable/delete/schedule rotation depending on permissions. | Does not automatically grant `Decrypt` or material export capability. |
| **Encrypted DEK/key backup read** | Possess wrapped key blobs. | Cannot automatically unwrap them if key management/rights remain secure. |
| **Public key exposed** | Know the public key — allowed by design in public-key cryptography. | Not evidence of private key compromise. |
| **Public trust store/JWKS swapped** | Can make verifiers accept an attacker's public key/issuer if controls are weak. | Does not require the original private key to be leaked to cause trust substitution. |
| **Faulty RNG/nonce allocator** | Multiple encryption/signing operations may lose security guarantees, depending on the scheme. | Does not limit the incident to one key if the RNG/allocator is shared. |

**Do not equate "key-usage permission was abused" with "key material was exported."** The two cases require different tracing and remediation steps.

## 4. A Hypothesis-and-Evidence Investigation Model

Start with small, testable hypotheses:

- **H1:** a raw DEK file was copied from a memory dump.
- **H2:** the token of a workload with `KMS.Decrypt` permission in tenant A was stolen.
- **H3:** the JWT issuer's private signing key was leaked via the secret store.
- **H4:** the old KEK was not leaked, but the attacker had permission to modify alias/policy to redirect decryption.
- **H5:** a nonce-reuse bug broke AES-GCM security assumptions without anyone stealing the raw key.

Each hypothesis has three parts:

```text
Statement:
  What condition has the attacker achieved?

Supporting evidence:
  Which artifacts/logs/configs/forensic observations support it?

Disconfirming evidence or gaps:
  Is there evidence limiting the scope?
  Which telemetry/assets have not yet been observed?
```

**Do not jump from "H2 is plausible" to "every DEK under the KEK was exposed" without analyzing KMS permissions and wrapped-DEK acquisition paths.** However, if H2 cannot yet be disproven, keep the corresponding risk area in **potential impact**.

## 5. Building the Exposure Window: From Earliest Plausible to Effective Containment

### 5.1. Do Not Use Detection Time as the Start Time

Three milestones are easily confused:

1. **Earliest plausible exposure** — the earliest time with factual basis that the attacker could have read or controlled the secret or principal.
2. **Detection time** — when the system or staff first detected the suspicion.
3. **Effective containment time** — when unauthorized usage paths were **truly** blocked across all relevant regions, caches, and credentials.

```mermaid
timeline
    title Example Investigation Window
    2026-11-21 : Credential deployed with misconfigured permissions
    2026-11-24 : First suspicious request in logs
    2026-11-26 : Incident detected
    2026-11-26 : Principal revoked in primary
    2026-11-27 : Secondary grants removed, caches invalidated
    2026-11-28 : Multi-region containment confirmed
```

In this example, **you must not assume** the window started only on the 24th or ended immediately upon revoking primary. If the credential could have been compromised starting on the 21st, expand the investigation accordingly. These dates are **illustrative data**, not real events.

### 5.2. The Window May Not End Just Because the API Is Blocked

- **Raw symmetric key copied:** the attacker can continue operating offline on ciphertexts they hold; disabling KMS does not make copies of the raw key disappear.
- **Signing key leaked:** forgery risk persists until verifiers no longer trust the private key's counterpart per policy; cache/JWKS/certificate/trust timelines matter.
- **HMAC secret leaked:** if receivers continue accepting the old secret during an overlap window, the attacker can still forge valid MACs.
- **KMS credential compromised without raw material capture:** effective containment may be achieved once related permissions, sessions, grants, refresh tokens, and DEK caches are revoked, depending on capabilities.

**Distinguish the window for creating new unauthorized actions from the risk window for already-captured data.** An exfiltrated plaintext file does not become secret again after rotation.

### 5.3. Handling Telemetry Blind Spots

If audit logs are retained for only 7 days while a credential could have been exposed for 30 days, mark it explicitly:

```text
Evidence coverage:
  day -30 .. day -8 = UNKNOWN / no reliable telemetry
  day -7  .. now    = logs available

Impact window:
  must not be shortened to 7 days due to retention.
```

Some data persists longer than the log window. Inventory/backups, configuration history, build artifacts, memory/log leakage, and business events can serve as supplementary evidence sources.

## 6. Key Inventory Is a Prerequisite for Computing Blast Radius

**You cannot determine reliable scope without knowing what a key protects.** A sufficiently strong key inventory lists more than key names and creation dates.

### 6.1. Minimum Inventory Fields

| Metadata Group | Suggested Fields |
| --- | --- |
| **Identity** | Actual key ID, material lineage, key version, alias histories, provider/region. |
| **Type & purpose** | AES DEK, KEK, HMAC, private signing, public verification, KEM key, algorithm/profile. |
| **State & timing** | Created/activated/deactivated, protection cryptoperiod, retention, rotation/compromise events. |
| **Permissions** | Principals, IAM roles/grants, allowed operations, encryption context, key policy version. |
| **Dependencies** | Wrapped DEKs, object IDs, content versions, signing issuers, trust stores, backup references. |
| **Distribution** | Regions, key replicas, cache paths, import/export/backup procedures. |
| **Audit trail** | Provider operation IDs, usage ledger, audit log refs, last known key use. |
| **Ownership** | Key owner, data owner, service owner, incident contact, compliance scope. |

**Actual key ID and version differ from alias**: `billing/current` may have pointed to v1 last week and v2 today. Querying only the new alias can miss historical ciphertexts.

### 6.2. Easily Forgotten Copies

- Wrapped DEKs stored in older file/object versions.
- Database snapshots and point-in-time recovery logs.
- Archived events, message queues, CSV exports, or data lakes.
- Multi-region replicas and offline DR.
- DEK caches in worker memory, container snapshots, crash dumps.
- KMS/HSM backups per provider procedures, key escrow/import artifacts.
- Certificates/private keys in keystores, CI/CD secret stores, or secondary signers.
- JWKS/trust caches in reverse proxies and mobile/offline clients.
- Improper cross-environment reuse of test/staging keys.
- Service account tokens, emergency/break-glass roles, and migration credentials.

Do not assume "the key is no longer in the primary DB" means no copies remain or no party still holds usage rights.

### 6.3. Bounding Data Scope from Effective Permissions

If the compromised account only has **KMS Decrypt** but lacks permission to read the object store, the attacker may need another source of **ciphertext/wrapped DEKs** to exploit it. Conversely, if the object store is public/readable or backups were downloaded, exploitability is broader.

Evaluate the **intersection of capabilities**, not KMS IAM alone:

```text
Potential plaintext exposure depends on:
  usable key/decrypt capability
  AND relevant ciphertext/wrapped DEK availability
  AND any required context/authentication inputs
  AND cryptographic/protocol conditions.
```

This is a **conditional analysis rule**, not proof the attacker actually read the data. A system may have side channels/bypasses unrecorded in inventory; retain UNKNOWN where needed.

## 7. Dependency Graph: Modeling Key → Data → Trust

A **dependency graph** helps traverse from a suspected compromised asset to the dependencies requiring investigation.

```mermaid
flowchart TD
    P["Compromised service principal"] -->|"CAN_INVOKE (IAM)"| K["KMS/HSM KEK-v3"]
    K -->|"WRAPS"| D1["DEK invoice A"]
    K -->|"WRAPS"| D2["DEK invoice B"]
    D1 -->|"ENCRYPTS"| O1["Object + versions A"]
    D2 -->|"ENCRYPTS"| O2["Object + versions B"]
    O1 -->|"REPLICATED_TO"| BA["Backups / region B"]
    O2 -->|"REPLICATED_TO"| BB["Archives"]
    S["Private signing key"] -->|"SIGNS_AS"| I["JWT issuer"]
    I -->|"TRUSTED_BY"| V["Verifier fleet"]
    H["Shared HMAC secret"] -->|"AUTHENTICATES"| W["Webhook partner"]
```

**Crucial:** the arrows represent **distinct dependency relationships**, **not an automatic "secret taint" propagation rule**.

- `WRAPS`: the KEK can protect/unwrap the DEK per the scheme, but you must evaluate whether the attacker has the material/API, wrapped ciphertext, and required permissions.
- `ENCRYPTS`: the DEK is bound to the ciphertext; plaintext exposure still depends on ciphertext availability and whether the attacker recovered the DEK.
- `REPLICATED_TO`: a copy exists to investigate; does not assert it was accessed.
- `CAN_INVOKE`: the principal was permitted to call the API at a given time; does not imply the raw key is exportable.
- `TRUSTED_BY`: scope where forged signatures/tokens could be accepted, not data-decryption scope.
- `AUTHENTICATES`: the HMAC key enables creating authenticated messages per the protocol; does not automatically grant permission to modify arbitrary receiver-side data.

### 7.1. Look Beyond Direct Links

One KEK may wrap 100 DEKs; each DEK encrypts thousands of object versions; objects are backed up across regions. **Blast radius can grow with graph depth**, not just direct key counts.

A private signing key might encrypt no data at all yet issue tokens trusted by many APIs. In that case, the graph must follow **issuer → audience/verifier → grantable capabilities** rather than `WRAPS`.

### 7.2. Graphs Must Carry Temporal Information

An edge should record:

```text
relationship: WRAPS
source: kek/billing/v3
target: dek/invoice-42/v1
validFrom: 2026-10-01
validTo: 2026-11-20 or UNKNOWN
evidence: inventory-record-8841
confidence: observed
```

If the KEK rotated from v3 to v4, current objects use v4, yet **backups created during v3 may still hold wrapped DEKs under v3**. Do not use "current relationships" to exclude historical relationships within the exposure window.

### 7.3. A Path Is a Hypothesis; Evidence Determines the Conclusion Level

A traversal result like:

```text
KEK-v3 -> WRAPS -> DEK-A -> ENCRYPTS -> invoice-42
```

is an **impact candidate**, not proof that `invoice-42` was read. Raising the conclusion level requires evidence on:

- Was the raw KEK or KMS operation capability compromised?
- Could wrapped DEK-A be obtained by the attacker or was it sent to `Decrypt`?
- Could the invoice ciphertext be read from object storage/backups?
- Were encryption context/AAD, tenant conditions, and IAM grants satisfied?
- Are operation logs complete, and do offline paths exist?
- If key material was leaked, could it be used offline outside telemetry?

## 8. Scoping When a DEK Is Compromised

A **DEK (Data Encryption Key)** encrypts specific data, such as AES-GCM for invoices or documents.

### 8.1. Items to Enumerate

1. Every object/version encrypted with the **same actual DEK material**, not just alias name.
2. Copies: primary, replicated regions, snapshots, backups, exports, archives, and cached ciphertexts.
3. Records unexpectedly sharing the same DEK (cross-tenant, batch, multi-region).
4. Nonce, AAD, and algorithm/profile of each ciphertext.
5. Ciphertext read permissions and attacker data-acquisition paths.
6. Duration over which the DEK may have been read and number of data versions created in that window.
7. Logs/caches/memory dumps containing the raw DEK or plaintext.
8. Ability of the attacker to **forge new ciphertexts/tags** if they have object-store write access or can submit payloads to an API.

### 8.2. Both Confidentiality and Integrity Are Involved

If an attacker holds a raw AES-GCM DEK and matching ciphertext, they can decrypt the data (given required parameters). If they can also **replace ciphertext/metadata where a reader trusts it**, they can produce valid ciphertexts/tags under that DEK. Therefore:

- **Confidentiality:** data encrypted with that DEK may be read.
- **Integrity:** ciphertext/tag is no longer independent proof against attacker tampering if the attacker holds the DEK and can replace records.
- **Authorization:** possessing a DEK does not make the attacker an authorized data owner, but can bypass policy if ciphertexts are available outside the system.
- **Availability:** hastily disabling or destroying the DEK may render dependent records undecryptable.

**AEAD is not an independent digital signature**: anyone knowing the DEK can compute a valid authentication tag.

### 8.3. Choosing the Right Remediation

- Prevent **new Encrypt** operations under the suspected DEK.
- Generate a **new DEK** for new data.
- Consider **re-encrypting** objects that still require confidentiality/integrity per risk assessment.
- Verify AAD, object identity, and trusted versions to prevent ciphertext swap/rollback.
- Review ciphertext read permissions, audits, and backups.
- Identify where the raw DEK may reside in memory/caches, logs, crash dumps, or artifacts.
- Preserve properly authorized historical decryption for migration unless incident policy mandates stricter isolation.
- Do not destroy keys before completing recovery paths and retention checks; do not treat re-encryption as "deleting" data already taken by an attacker.

**Merely rewrapping the same DEK under a new KEK does not remediate the risk from an exposed raw DEK.**

## 9. Scoping When a KEK Is Compromised

A **KEK (Key Encryption Key)** typically protects many DEKs. A KEK incident can **expand in a tree structure**, especially with envelope encryption.

### 9.1. Investigation Steps

1. Verify the **actual KEK material/version** and whether it is **raw material exposure** or only KMS `Decrypt/Unwrap` permission misuse.
2. List every wrapped DEK protected under that KEK, including historical versions.
3. Identify wrapping algorithm, encryption context, AAD, and key version metadata.
4. Inventory where wrapped DEKs are stored and who can download them.
5. For each DEK, trace protected objects/backups/regions.
6. Record **key material lineage** if KMS replicas share the same material.
7. Reconcile grants, cross-account/cross-region permissions, and service roles.
8. Distinguish **confirmed unwrapped** from **capable of unwrapping offline/via API**.

### 9.2. Do Not Assume Every Dependent Item Had Plaintext Exposed

Distinction table:

| Scenario | Appropriate Inference |
| --- | --- |
| Only `wrappedDek` leaked; neither KEK nor unwrap API leaked. | Do not assume plaintext is exposed; investigate scheme/permissions. |
| **Raw KEK** leaked and attacker holds encrypted DEKs. | Capable of unwrapping corresponding DEKs if scheme and context allow. |
| Raw KEK leaked, unknown which blobs attacker holds. | Keep wrapped DEKs under that key in **potential scope**; verify storage access and exfil. |
| Role has narrow KMS `Decrypt`, KEK non-exportable. | Scope by API grants, policy, context, time, and request evidence; do not assume raw KEK leaked. |
| Provider rotated KEK backing material. | Historical wrapped DEKs still require checking key-material versions and backup semantics. |
| KEK destroyed, yet raw copy previously leaked. | Server-side key destruction does not erase copies the attacker may hold. |

### 9.3. Rewrap and Re-encrypt Differ in Impact

If a **KEK is compromised**, **rewrapping DEKs under a new KEK** limits use of **the old key for new wraps** and enables controlled retirement of the old key, but:

- Does not make the attacker forget DEKs they already unwrapped earlier.
- Does not restore secrecy to ciphertexts/backups the attacker already holds.
- Does not guarantee all old wrapped DEKs in archives/backups are gone.
- Does not automatically verify payload integrity merely by calling a rewrap API.

If evidence indicates the attacker obtained DEKs or had significant capability to collect DEKs/ciphertexts, evaluate **DEK replacement and data re-encryption**. Decisions must rest on capabilities, data sensitivity, retention, ciphertext collection feasibility, and risk policy; there is no universal rule that "rotating the KEK suffices" for every incident.

## 10. When a KMS Credential Is Compromised Without Raw KEK Exposure

This scenario is frequently misreported as "all keys were leaked."

Suppose an attacker compromises service role `invoice-reader`, which is allowed:

```text
kms:Decrypt
  on KEK billing-v3
  only with approved encryption context
  only through workload identity
  while credentials valid
```

If the KEK is non-exportable, the attacker **cannot automatically read the raw KEK**. However, they can abuse the **Decrypt API** to unwrap encrypted DEKs they obtain that satisfy KMS conditions.

### 10.1. Scope Must Be Computed from Effective Permissions

| Question | Evidence |
| --- | --- |
| Which operations does the credential have? | IAM/key policy/grants and change history. |
| Which key resources can it operate on? | Key IDs/versions, aliases at each point in time, regions/accounts. |
| Are there encryption context constraints? | Actual policy, request logs, deny tests. |
| Where can the credential read encrypted DEKs/ciphertexts? | Storage ACLs, object access logs, service APIs. |
| Can it create grants or escalate privileges? | Permission graph, admin logs, role assumption paths. |
| Was any DEK cache/raw material read from the workload? | Host/container forensic evidence within approved scope. |
| When did successful calls occur? | KMS audit correlation, request IDs, principal/session IDs. |
| Are there call paths bypassing the gateway? | Direct API access, egress, bypass/sidecar logs. |

### 10.2. Do Not Treat Absent Logs as Absolute Proof of Safety

Provider logs may miss regions, accounts, time ranges, operations, offline copies, or be tampered with via admin rights. **KMS Decrypt success** confirms an operation occurred per log evidence, but does not by itself prove the attacker read every plaintext payload: you also need wrapped DEK, application context, and object availability.

Conversely, a raw DEK cache exposed inside a process can let an attacker decrypt offline without generating additional KMS `Decrypt` requests.

### 10.3. Appropriate Containment Measures

- Disable/rotate **credentials and tokens**; revoke sessions/grants per actual capabilities.
- Restrict IAM/key policy to prevent continued out-of-scope unwrapping.
- Inspect cached DEKs and permissions of the compromised workload.
- Restore clean policies from a trusted source; audit unfamiliar new grants.
- Correlate KMS operations with storage/object accesses.
- Determine whether rewrap/re-encrypt/key rotation is needed based on assessment, not mechanically.
- Preserve recovery paths and audits before performing irreversible destroy operations.

**Revoking a session does not automatically revoke raw DEKs that may have been copied into memory or logs.** Both investigation tracks must run in parallel when indicators exist.

## 11. Private Signing Key Compromise: Trust and Protocol Scope

For **RSA-PSS, ECDSA, Ed25519**, or other private signing keys, the primary risk is **signature forgery**; plaintext exposure is not implied by default.

### 11.1. Assets to Identify

- Actual private key ID/material and its counterpart certificate/public key.
- Issuer, key usage/purpose, algorithm allowlist, `kid`, certificate chain.
- Services/tenants/regions using the private key for `Sign`.
- Verifiers trusting the corresponding public key; trust caches and refresh intervals.
- Artifact types: JWTs, payment authorizations, software releases, documents, audit manifests.
- Messages and signatures issued during the exposure window.
- Signing logs/counters, approvals, timestamp evidence, artifact transparency if present.
- Whether offline verifiers continue trusting the old key after primary revocation.

### 11.2. For a JWT Signing Key

```mermaid
flowchart LR
    S["Suspected leaked private signer v4"] --> I["JWT issuer"]
    I --> T1["API audience payments"]
    I --> T2["API audience accounts"]
    I --> T3["Mobile/offline verifier"]
    P["JWKS public key v4"] --> T1
    P --> T2
    P --> T3
    R["Revocation & new key v5"] --> C["Cache invalidation / trust rollout"]
    C --> T1
    C --> T2
    C --> T3
```

An attacker holding the private signing key can mint validly signed tokens. **Signature verification alone cannot distinguish legitimate tokens from forged ones**. Systems must also check issuer, audience, claims, token issuance/ID, session state, revocation/allowlist, replay, and trusted issuance logs.

During investigation, list:

- `iss`, `aud`, and scopes/permissions the issuer can grant.
- Verifiers currently trusting key version v4.
- Token TTL, clock skew, refresh token/session behavior.
- JWKS cache/CDN TTLs and offline clients.
- Token ID/jti/session registry if available; actual revocation logic.
- Resource access logs, not just tokens logged by the issuer as issued.

**Forgery capability scope** may be broader than the set of tokens actually issued by the issuer. If the attacker holds the private key, they can sign tokens outside the official pipeline without leaving signing API logs.

### 11.3. Actions That Differ from Symmetric Keys

- Block new `Sign` capability using the suspected key.
- Generate a new signing key pair; configure appropriate trust metadata/`kid`/certificates.
- Execute **trust revocation or restrict acceptance of the old key** per incident policy.
- Review tokens/artifacts from the suspect window and remaining validity.
- If historical document verification is required, use dedicated trust/timestamp/revocation mechanisms; do not simply delete all public keys without assessing consequences.
- Do not use a private key rotation operation as proof that verifiers stopped trusting the old public key.

**Signing new tokens with key v5 does not invalidate forged tokens already signed with v4** if verifiers still accept v4.

## 12. HMAC Secret Compromise: Both Sender and Receiver Can Compute MACs

Unlike asymmetric signatures, **HMAC uses a shared secret**. All parties holding the secret can produce valid MACs.

### 12.1. Scope to Examine

- Secret version and list of partners/tenants/regions sharing the secret.
- Message domain: webhooks, API auth, internal events, file manifests, request signing.
- Receivers still accepting vOld during an overlap window.
- Which fields the message format MACs: method/path/body/timestamp/nonce/request ID?
- Replay cache/window; rate limits and tag length policy.
- Where the secret may exist: partner configs, secrets managers, logs, CI, backups.
- Potential misdesign sharing one secret across multiple partners.

### 12.2. Why Attribution Cannot Rely on MAC Alone

If both partner A and server B know the HMAC key, a valid MAC only proves the message was produced by **someone capable of using the secret**. It does not independently prove which party created it, especially when the secret has been leaked.

Therefore, conclusions like "the message has a valid HMAC so it definitely came from the partner" **do not hold** during the exposure window. Cross-check network logs, request IDs, business transactions, audits, and independent evidence.

### 12.3. Scoping Remediation

- Rotate the secret across **all endpoints holding the same material**, with coordination.
- Reject the old secret at receivers after cutoff; do not keep dual-verification indefinitely.
- Invalidate/replay-filter suspicious requests.
- Re-examine MAC input canonicalization, timestamps, nonces, and tag truncation.
- If multiple partners shared one secret, assess the whole group's scope; consider **splitting secrets per partner/per direction**.

**API rate limits do not cap MACs an attacker can compute offline** once they hold the raw HMAC secret.

## 13. Root CA, Certificate, and Trust-Anchor Compromise

A **CA private key** or **root trust anchor** has a vastly different blast radius than a single DEK.

### 13.1. Critical Graph Branches

```text
Compromised CA private key
  -> Ability to issue forged certificates/chains
  -> Subordinate CAs or end-entity certs may be accepted
  -> Clients, browsers, internal services, mTLS verifiers
  -> Authn/Authz relying on certificate identity

Compromised trust store
  -> Clients may trust an attacker-injected CA/public key
  -> No original private key compromise needed
```

Evaluate:

- Issuing hierarchy, path validation, constraints, key usage, and certificate policy.
- Which relying parties trust that CA/root.
- Certificate issuance logs, CT/transparency if applicable, CA audits.
- CRL/OCSP/revocation semantics, distribution lag, offline trust.
- Lifetimes, certificate pinning, or embedded trust anchors.
- Devices hard to update, external customers, multi-region fleets.

**Do not assume revoking one end-entity certificate resolves a private CA compromise.** Scope may require replacing intermediate/root/trust anchors depending on architecture and breach extent. Real-world execution requires PKI/Legal/Operations approval due to cascading impact.

### 13.2. Server Certificate Private Key Exposed

An exposed private TLS key can enable impersonation under certain conditions if the attacker controls the network/endpoint and verifiers still trust the certificate. **Past traffic decryption cannot be concluded solely from certificate private key exposure**; it also depends on TLS version, key exchange, forward secrecy, and whether traffic was captured beforehand.

## 14. Key Agreement, KEM, and Forward Secrecy: Avoiding Overbroad Conclusions

With **ECDH/X25519, RSA key transport, HPKE, ML-KEM**, and handshake protocols, which key is compromised determines impact.

### 14.1. Cases to Distinguish

| Scenario | What to Verify |
| --- | --- |
| Static key-agreement private key leaked. | Does the protocol authenticate peers and enforce forward secrecy? What is the session/key-schedule config? |
| Ephemeral session secret leaked. | Which sessions used that secret; capability to derive traffic keys and corresponding records? |
| KEM decapsulation private key leaked. | Which ciphertexts were encapsulated to that public key; does the attacker have recorded encapsulations? |
| RSA key-transport private key leaked. | Which scheme did ciphertexts/handshakes use; are recorded secrets affected? |
| Certificate signing key leaked. | Trust/impersonation impact; does not automatically expose session keys in PFS protocols. |

**Forward secrecy** is a property of **the protocol and ephemeral secret management**, not a label you can infer merely from "using ECDH" in general.

### 14.2. Three Conditions Before Concluding Historical Traffic Was Read

1. The attacker has the **right type** and version of private key/secret capable of deriving traffic keys under the protocol.
2. The attacker has the necessary **ciphertexts/handshake transcripts**.
3. The actual protocol/configuration **did not protect** that traffic with forward secrecy or additional secrets the attacker lacks.

If any condition is missing or configuration is unknown, mark **UNKNOWN/POTENTIAL** rather than asserting all historical TLS traffic was decrypted or completely safe.

## 15. RNG, Nonce, or Key Derivation Bugs Can Expand Scope Beyond One Key

Not every incident starts with a stolen raw key. A **weak CSPRNG**, **broken nonce issuer**, **key derivation using wrong salt/info**, or **ECDSA nonce reuse** can create a different blast radius.

### 15.1. AES-GCM Nonce Reuse

Using the same **(key, nonce)** pair across multiple encryptions can severely impact confidentiality and integrity. Scope must trace:

- Actual DEK material and all encryptors using it.
- Nonce allocation history, counter leases, region/writer IDs.
- Ciphertext pairs created with duplicate nonces; data lengths/AAD if analysis is needed.
- Snapshots/clones/restarts/failovers that could reset counters.
- Whether the same DEK is still performing new Encrypt calls.
- Related objects needing re-encryption or integrity investigation.

**KEK rotation does not fix nonce reuse under the same DEK.**

### 15.2. Faulty ECDSA Nonces

ECDSA requires proper per-scheme nonce handling; repeated or predictable nonces can expose the private signing key. When detected, scope is not limited to two signatures sharing a nonce — it can **extend to every verifier trusting the signing key** within the relevant window.

Do not assume Ed25519, RSA-PSS, and AES-GCM share the same nonce structure or consequences; analyze per specific primitive/profile.

### 15.3. Shared RNG Across Multiple Services

If the same faulty entropy source generated **DEKs, HMAC secrets, ECDSA nonces, token signing keys, and session secrets**, scope can span many key versions even when they have **no `WRAPS` relationship**. Inventory needs an additional axis: **key provenance/creator RNG instance/build version**.

### 15.4. Key Derivation

If multiple derived keys are generated from a master secret via a KDF:

```text
master secret
  -> HKDF(info="billing:tenant-A") -> key A
  -> HKDF(info="billing:tenant-B") -> key B
```

Impact from a **master secret compromise** is usually broader than a derived-key compromise. Conversely, do not conclude that leaking one derived key automatically derives the master key or sibling derived keys: evaluate KDF properties, domain separation, and implementation details. Reuse bugs or `info` collisions can widen scope unexpectedly.

## 16. Multi-Region, Backups, Caches, and Historical Key Lifecycle

### 16.1. Scope by Region

A key may have:

- Managed replicas sharing the **same material** (provider-dependent).
- Independent per-region KEKs while the same DEK is rewrapped across regions.
- An HSM in region A serving remote requests from B.
- Data replicated to C where C holds only ciphertext without unwrap permissions.
- Different IAM/grants in each region.

**Do not count replicas as independent keys if they share material**, and do not lump together keys with distinct material just because they share a logical alias.

### 16.2. Backups, Snapshots, and Deleted Data

An object deleted in primary can still exist in:

- Point-in-time snapshots.
- Immutable backups/cold archives.
- Retained logs/events.
- Legal hold/long-term storage.
- DR regions or offline replicas.

This matters in two ways:

1. **Confidentiality scope:** an attacker who captured the key can read ciphertexts still present in copies.
2. **Availability/recovery:** destroying the old key can render backups unrestorable.

**Retiring/deleting at primary does not erase raw key or ciphertext copies the attacker already holds.** During investigation, separate "no longer served" from "no longer exists anywhere."

### 16.3. DEK Caches and Stale Permissions

Even after a KMS principal is revoked, a workload may still hold raw DEKs in RAM. Check:

- TTL/cache scope by tenant/object.
- Thread/worker pools, batch jobs, warm containers.
- Key material copies/heaps/crash dumps.
- In-flight requests resolved before revocation.
- When cache entries are actually invalidated.
- Offline Encrypt/Decrypt paths bypassing usage gates/KMS.

**Disabling a KMS key does not force a DEK already loaded in RAM to vanish.** Scope assessment must cover live processes and sessions.

### 16.4. Cryptoperiod and Current State Do Not Erase History

A key currently `DEACTIVATED` or already rotated may still have produced ciphertexts/signatures during the exposure window. Conversely, if an old key was properly `DESTROYED` with no remaining copies/credentials, new provider-side operations may be blocked, yet **prior exposure is not negated**.

## 17. Evidence Collection: Verify Capabilities Instead of Guessing

### 17.1. Primary Evidence Sources

| Source | Questions It Answers | Limitations |
| --- | --- | --- |
| **KMS/HSM audit** | Who called `Decrypt/Sign/Wrap`, key ref, result, region/context? | May not see offline key usage or missing logs. |
| **IAM/grant history** | What was the principal allowed to do, could it escalate? | Current policy does not always reflect historical policy. |
| **Object storage access** | Which ciphertexts/wrapped DEKs were read, exported, or modified? | Does not tell whether the attacker decrypted offline. |
| **Key inventory** | Which key wraps which DEK, which data/dependencies? | May miss shadow copies, backups, and historical aliases. |
| **App/business logs** | Which objects, tenants, requests, authorizations, transactions are involved? | Easily lacks crypto details or correlation IDs. |
| **Host/container forensics** | Did secrets/caches appear in memory/artifacts? | Collection must protect sensitive data and chain of custody. |
| **CI/CD/config history** | Was key material/credential placed into images, artifacts, repos/logs? | Does not prove which actors downloaded copies. |
| **JWKS/PKI trust history** | Which key versions did verifiers trust and for how long? | Caches/offline clients may update slowly. |
| **Backup catalog** | Which snapshots/DR hold dependent data/keys? | Catalog does not always prove successful restore. |
| **Network/egress telemetry** | Were there anomalous exports, KMS calls, or object downloads? | Does not prove plaintext reads; may have coverage gaps. |

### 17.2. Protecting Evidence and Privacy

- Record timestamp, source, collector, method, and access controls.
- Where feasible, use **hashes/signatures of investigation artifacts** and tamper-evident audit systems to preserve integrity.
- Collect **key IDs, operation IDs, request IDs**; do not record raw DEKs/KEKs/private keys inside investigation documents.
- Minimize tenant/customer information in reports to what is necessary.
- If forensic memory contains secrets, store it in restricted zones with retention/disposal controls.
- Do not delete logs or alter source state before preserving required evidence unless urgent approved containment demands it; record event ordering clearly.
- Synchronize timestamps and understand clock skew/lag per source.

### 17.3. Why Negative Evidence Must Be Explained

The statement "there are no `KMS.Decrypt` successes in logs" holds **only within the coverage boundary**:

```text
Covered:
  account A / region X
  Decrypt API
  audit enabled from T0 to T1
  log integrity checked

Not covered:
  region Y, prior time, cached DEKs, offline raw keys,
  old credentials, indirect service APIs
```

Only with **appropriate independent verification** can an area be excluded from scope. An empty log does not make the entire dependency graph "safe."

## 18. Certainty and Impact Matrix

Do not use a single `affected = true` label for every record. A usable model applies:

| Label | Criteria | Phrasing |
| --- | --- | --- |
| **CONFIRMED** | Direct, reliable evidence of an event/capability or operation leading to a specific impact. | "Confirmed X based on log/forensic evidence Y." |
| **LIKELY** | Multiple strong corroborating pieces of evidence, missing partial direct confirmation. | "Likely based on A+B; C still under verification." |
| **POSSIBLE** | Feasible technical path and dependencies exist, but exploitation conditions remain unclear. | "Within potential scope; exposure not yet confirmed." |
| **UNKNOWN** | Missing inventory/log/time coverage or unclear capability. | "Insufficient evidence to exclude or confirm." |
| **EXCLUDED_WITH_EVIDENCE** | Independent evidence rules out the specific hypothesis within a defined time/access boundary. | "Excluded per control X, coverage Y; does not apply to other paths." |

**Do not assign CONFIRMED merely because graph traversal found a dependency path.** Conversely, lack of direct evidence is insufficient to downgrade POSSIBLE to EXCLUDED.

### 18.1. Impact Severity and Certainty Are Two Separate Axes

A dataset may be:

- **High impact, low confidence:** a raw KEK may be leaked, but ciphertext access is unclear.
- **Moderate impact, high confidence:** a principal is confirmed to have read one unauthorized object.
- **Low impact, high confidence:** only a public verification key was downloaded as designed.
- **High impact, high confidence:** the attacker holds a raw DEK and plaintext of multiple objects in forensic artifacts.

Use both **risk severity** and **evidence confidence**; do not merge them into an unexplained ad-hoc score.

### 18.2. An Asset Dossier

```text
Asset: invoice-42/v6
ProtectedBy: dek/invoice-42/v1
WrappedUnder: kek/billing/v3
Storage: primary-A, backup-B
ExposureHypothesis: raw KEK-v3 available to attacker
KeyBlobAccess: UNKNOWN
CiphertextAccess: POSSIBLE
ImpactConfidentiality: POTENTIAL HIGH
ImpactIntegrity: POSSIBLE (depends on write access)
EvidenceConfidence: POSSIBLE
NextAction: verify object access logs + snapshot inventory
Owner: billing-data-owner
```

This is an **open investigation record**, not proof that the invoice was read.

## 19. Iterative Investigation Workflow for Impact Scoping

### Pass A — Initial Triage and Containment

1. Receive signal: secret leak, unauthorized KMS use, suspicious signature, or policy change.
2. Identify the **actual key/principal/material** and responsible owners.
3. Preserve essential evidence; record timestamps and current state.
4. Block new abuse paths **within approved authority**: revoke credentials/grants, block new Sign/Encrypt, isolate workloads/hosts.
5. Do not destroy keys protecting historical data without a recovery plan, unless incident policy mandates it and consequences are understood.
6. Create an incident record and initial hypotheses without declaring scope closed.

### Pass B — Reconstructing Context and Permissions

1. Gather key inventory and key usage/policy histories.
2. Analyze effective IAM/grants and account/region access.
3. Determine whether raw material was copied or only API rights were misused.
4. Establish the exposure window and log coverage.
5. Build the principal/key/material lineage graph.
6. Classify capabilities: `Decrypt`, `Sign`, `Wrap`, `Export`, `Disable`, IAM mutations, object reads.

### Pass C — Asset Tracing

1. For **DEK/KEK**, trace encrypted DEKs, objects, versions, backups, and region replicas.
2. For **signing keys**, trace issuers, audiences/verifiers, trust/JWKS caches, issued artifacts.
3. For **HMAC**, trace partners, secret copies, verification windows, and replay state.
4. For **CA**, trace chains, relying parties, certificates, and revocation distribution.
5. For **KEM/agreement keys**, trace sessions, transcripts, protocols/forward secrecy.
6. For **RNG/nonces**, trace build/service/key provenance rather than only key-to-key edges.
7. Mark each asset confirmed/likely/possible/unknown along with branch evidence.

### Pass D — Verifying Scope Boundaries

- Verify **actual permissions at the time of the incident**, not just current configuration.
- Correlate data/object read logs, forensic artifacts, and KMS API calls.
- Perform **negative access tests** using a test-only principal to check policy, never actively using attacker credentials.
- Reconcile backups/regions and caches against runtime inventory.
- Check independent sources of truth; document data gaps clearly.
- Leave items UNKNOWN when safety cannot be proven.

### Pass E — Feeding Scope into Remediation

- Choose which keys/credentials/trust anchors to revoke first.
- List DEKs/objects requiring re-encryption or review.
- Plan KEK rewrapping and test historical decryption.
- Select token/session revocation, JWKS/certificate updates, and partner HMAC rotation.
- Design restoration, evidence retention, and dependency-aware destruction.
- Update the report periodically as new evidence arrives; scope **can expand or narrow with justification**.

```mermaid
flowchart TD
    A["Alert / suspicion"] --> B["Define material vs principal vs trust compromise"]
    B --> C["Contain new malicious capability + preserve evidence"]
    C --> D["Determine timeline + effective permissions"]
    D --> E["Traverse dependency graph"]
    E --> F["Correlate key operations, storage reads, trust clients"]
    F --> G{"Enough evidence to classify?"}
    G -->|"Yes"| H["CONFIRMED / LIKELY / POSSIBLE / EXCLUDED"]
    G -->|"No"| I["UNKNOWN + follow-up investigation"]
    I --> E
    H --> J["Prioritize remediation per impact & confidence"]
    J --> K["Verify recovery, audit, monitoring"]
    K --> L["Update scope report + close with approvals"]
```

## 20. Java 17: Traversing a Dependency Graph to Find Impacted Candidates

This example **performs no cryptography and does not call KMS**. It illustrates a triage utility using a key-inventory graph to **list candidates** potentially impacted when key material is suspected compromised.

### 20.1. Data Model

Each node is an asset:

- `KEK`, `DEK`.
- `DATA_OBJECT`, `BACKUP_COPY`.
- `SIGNING_KEY`, `JWT_ISSUER`, `VERIFIER`.
- `HMAC_SECRET`, `WEBHOOK_ENDPOINT`.

Each edge describes a relationship:

- `WRAPS`, `ENCRYPTS`, `COPIED_TO`.
- `SIGNS_AS`, `TRUSTED_BY`, `AUTHENTICATES`.

**An edge is only relationship metadata**; it does not prove the attacker obtained ciphertext, decrypted data, forged tokens, or passed authentication. Thus output is labeled **POTENTIAL_CANDIDATE**. Actual compromise conclusions require independent **evidence correlation**.

### 20.2. Complete Java 17 Code

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class KeyCompromiseScopeDemo {

    enum AssetType {
        KEK, DEK, DATA_OBJECT, BACKUP_COPY,
        SIGNING_KEY, JWT_ISSUER, VERIFIER,
        HMAC_SECRET, WEBHOOK_ENDPOINT
    }

    enum Relation {
        WRAPS, ENCRYPTS, COPIED_TO,
        SIGNS_AS, TRUSTED_BY, AUTHENTICATES
    }

    record Asset(String id, AssetType type) {
        Asset {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Blank asset ID");
            }
            Objects.requireNonNull(type);
        }
    }

    record Edge(
            String from, String to,
            Relation relation, String evidenceRef) {
        Edge {
            Objects.requireNonNull(from);
            Objects.requireNonNull(to);
            Objects.requireNonNull(relation);
            if (evidenceRef == null || evidenceRef.isBlank()) {
                throw new IllegalArgumentException("Missing evidence ref");
            }
        }
    }

    record Candidate(
            String assetId,
            List<String> dependencyPath,
            List<String> evidenceRefs,
            String classification) {
        Candidate {
            dependencyPath = List.copyOf(dependencyPath);
            evidenceRefs = List.copyOf(evidenceRefs);
        }
    }

    static Map<String, Candidate> findCandidates(
            String suspectedRoot,
            Map<String, Asset> assets,
            List<Edge> edges) {

        if (!assets.containsKey(suspectedRoot)) {
            throw new IllegalArgumentException("Unknown root");
        }

        Map<String, List<Edge>> outgoing = new HashMap<>();
        for (Edge edge : edges) {
            if (!assets.containsKey(edge.from())
                    || !assets.containsKey(edge.to())) {
                throw new IllegalArgumentException(
                        "Edge points to unknown asset");
            }
            outgoing.computeIfAbsent(
                    edge.from(), unused -> new ArrayList<>()).add(edge);
        }

        Map<String, Candidate> result = new LinkedHashMap<>();
        ArrayDeque<String> queue = new ArrayDeque<>();

        result.put(suspectedRoot, new Candidate(
                suspectedRoot,
                List.of(suspectedRoot),
                List.of("ROOT_EXPOSURE_HYPOTHESIS"),
                "POTENTIAL_CANDIDATE"));
        queue.add(suspectedRoot);

        while (!queue.isEmpty()) {
            String current = queue.removeFirst();
            Candidate parent = result.get(current);

            for (Edge edge : outgoing.getOrDefault(
                    current, List.of())) {
                if (result.containsKey(edge.to())) {
                    continue; // Prevent cycles; keep first discovered path.
                }

                List<String> path =
                        new ArrayList<>(parent.dependencyPath());
                path.add(edge.relation() + " -> " + edge.to());

                List<String> evidence =
                        new ArrayList<>(parent.evidenceRefs());
                evidence.add(edge.evidenceRef());

                Candidate next = new Candidate(
                        edge.to(), path, evidence,
                        "POTENTIAL_CANDIDATE");

                result.put(edge.to(), next);
                queue.addLast(edge.to());
            }
        }

        return result;
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Map<String, Asset> assets = new LinkedHashMap<>();
        List<Asset> input = List.of(
                new Asset("kek/billing/v3", AssetType.KEK),
                new Asset("dek/invoice-42/v1", AssetType.DEK),
                new Asset("dek/invoice-43/v1", AssetType.DEK),
                new Asset("object/invoice-42/v6", AssetType.DATA_OBJECT),
                new Asset("object/invoice-43/v2", AssetType.DATA_OBJECT),
                new Asset("backup/region-b/invoice-42", AssetType.BACKUP_COPY),
                new Asset("kek/payroll/v2", AssetType.KEK),
                new Asset("dek/payroll-9/v1", AssetType.DEK),
                new Asset("object/payroll-9", AssetType.DATA_OBJECT)
        );

        for (Asset asset : input) {
            assets.put(asset.id(), asset);
        }

        List<Edge> dependencies = List.of(
                new Edge("kek/billing/v3", "dek/invoice-42/v1",
                        Relation.WRAPS, "inventory-101"),
                new Edge("kek/billing/v3", "dek/invoice-43/v1",
                        Relation.WRAPS, "inventory-102"),
                new Edge("dek/invoice-42/v1", "object/invoice-42/v6",
                        Relation.ENCRYPTS, "record-index-201"),
                new Edge("dek/invoice-43/v1", "object/invoice-43/v2",
                        Relation.ENCRYPTS, "record-index-202"),
                new Edge("object/invoice-42/v6",
                        "backup/region-b/invoice-42",
                        Relation.COPIED_TO, "backup-catalog-301"),
                new Edge("kek/payroll/v2", "dek/payroll-9/v1",
                        Relation.WRAPS, "inventory-103"),
                new Edge("dek/payroll-9/v1", "object/payroll-9",
                        Relation.ENCRYPTS, "record-index-203")
        );

        Map<String, Candidate> scope = findCandidates(
                "kek/billing/v3", assets, dependencies);

        require(scope.containsKey("object/invoice-42/v6"),
                "Expected invoice-42 candidate");
        require(scope.containsKey("object/invoice-43/v2"),
                "Expected invoice-43 candidate");
        require(scope.containsKey("backup/region-b/invoice-42"),
                "Expected historical backup candidate");
        require(!scope.containsKey("object/payroll-9"),
                "Unrelated payroll unexpectedly included");

        for (Candidate finding : scope.values()) {
            System.out.println(
                    finding.classification() + " "
                    + finding.assetId()
                    + " path=" + String.join(" | ",
                            finding.dependencyPath()));
        }

        System.out.println("Candidates including root: "
                + scope.size());
        System.out.println("Unrelated payroll excluded by graph: true");
    }
}
```

Expected partial output (traversal order follows edge list):

```text
POTENTIAL_CANDIDATE kek/billing/v3 path=kek/billing/v3
POTENTIAL_CANDIDATE dek/invoice-42/v1 path=kek/billing/v3 | WRAPS -> dek/invoice-42/v1
POTENTIAL_CANDIDATE dek/invoice-43/v1 path=kek/billing/v3 | WRAPS -> dek/invoice-43/v1
POTENTIAL_CANDIDATE object/invoice-42/v6 path=kek/billing/v3 | WRAPS -> dek/invoice-42/v1 | ENCRYPTS -> object/invoice-42/v6
POTENTIAL_CANDIDATE object/invoice-43/v2 path=kek/billing/v3 | WRAPS -> dek/invoice-43/v1 | ENCRYPTS -> object/invoice-43/v2
POTENTIAL_CANDIDATE backup/region-b/invoice-42 path=kek/billing/v3 | WRAPS -> dek/invoice-42/v1 | ENCRYPTS -> object/invoice-42/v6 | COPIED_TO -> backup/region-b/invoice-42
Candidates including root: 6
Unrelated payroll excluded by graph: true
```

### 20.3. What the Demo Proves and Does Not Prove

**Proves at the graph-logic level:**

- One KEK can lead to multiple DEKs and dependent data objects.
- A backup copy may reside outside primary yet remain within potential scope.
- Payroll assets with no dependency path from the billing KEK **are not added to the single-billing-KEK hypothesis scope**.
- Each candidate carries a path trace and evidence reference for analyst verification.

**Does not prove:**

1. The actual raw KEK was taken by the attacker.
2. The attacker possesses the wrapped DEKs and corresponding ciphertexts.
3. KMS encryption context/permissions allowed unwrapping.
4. Any object was actually read or modified.
5. Exposure start/end dates.
6. Complete key propagation paths, replicas, KMS grants, or historical aliases.
7. All paths were found; illustrative BFS keeps **the first path**, not all possibilities.
8. An `ENCRYPTS` edge means the same thing as `SIGNS_AS` or `TRUSTED_BY`.
9. The scope of **principal compromise** matches raw material compromise.
10. Algorithms and key schemas actually comply with security policy.

**Production must add** edge validity periods, permission conditions, key material lineage, multiple paths, evidence coverage/confidence, classification per impact axis, pagination/indexing, data access controls, auditing, and anomaly checks. Do not run graph queries against unauthorized secret stores or export customer lists beyond authorized scope.

## 21. Incident Scope Report Model

A useful report must state **what is known, what is unknown, and which decisions it affects**.

```json
{
  "incidentId": "sec-inc-2026-017",
  "status": "INVESTIGATING",
  "hypothesis": {
    "type": "RAW_KEK_POSSIBLE_EXPOSURE",
    "actualKeyId": "kek/billing/v3",
    "materialLineage": "billing-root-lineage-7"
  },
  "timeline": {
    "earliestPlausibleExposure": "2026-11-21T00:00:00Z",
    "detectedAt": "2026-11-26T09:00:00Z",
    "effectiveContainmentAt": null
  },
  "affectedCandidates": [
    {
      "assetRef": "invoice-batch/november",
      "reason": "DEKs wrapped under KEK-v3",
      "confidence": "POSSIBLE",
      "impact": ["CONFIDENTIALITY", "INTEGRITY"],
      "evidenceRefs": ["inventory-101", "backup-catalog-301"]
    }
  ],
  "confirmedEvents": [],
  "unknowns": [
    "Attacker access to encrypted DEK blobs not yet established",
    "Backup-region storage access logs incomplete"
  ],
  "outOfScopeWithEvidence": [],
  "nextActions": [
    "Reconcile KMS and object access events",
    "Verify cached DEKs and old KEK backup dependencies",
    "Prepare replacement KEK and potential DEK migration"
  ]
}
```

This is an **illustrative schema**. Dates, IDs, and tenants are synthetic data. Never include raw keys/plaintext, signed bearer tokens, or private forensic evidence in broadly shared JSON.

### 21.1. A Quality Conclusion Has Five Parts

1. **Label:** confirmed/likely/possible/unknown/excluded.
2. **Subject:** actual key/material, asset/tenant/region, timeframe.
3. **Mechanism:** what capabilities the attacker needs and has obtained.
4. **Evidence:** logs/graph/forensics/trust records, coverage, limitations.
5. **Action:** containment, recovery, owner, deadline/priority.

Example:

> "At the time of reporting, invoices wrapped under KEK-v3 fall within **potential confidentiality scope** due to suspected raw KEK exposure; attacker downloads of wrapped DEKs or ciphertexts are **not yet confirmed**. KMS logs cover only region A from timestamp X; backup region B has data gaps. Object access verification and KEK replacement / risk-based re-encryption evaluation are underway."

This phrasing **neither artificially narrows the incident** nor **asserts unsubstantiated damage**.

## 22. Remediation Decision Table by Incident Type

| Finding | Urgent Containment | Recovery/Rotation to Evaluate | What Must Not Be Claimed |
| --- | --- | --- | --- |
| **Raw DEK leaked** | Block new use, isolate copies/caches. | New DEK + re-encrypt affected data per risk, verify integrity. | Rewrapping the KEK made the old DEK safe. |
| **Raw KEK leaked** | Ban new wraps, restrict access to wrapped DEKs. | New KEK + rewrap; consider DEK replacement/re-encryption if exposed. | All plaintext was definitely read. |
| **KMS Decrypt principal compromised** | Revoke credentials/sessions/grants, restrict API. | Verify unwrapped/cached DEKs; rotate keys per scope. | Non-exportable raw KEK was definitely taken. |
| **Private signing key leaked** | Block new Sign, revoke/limit trust acceptance per plan. | New key pair, JWKS/cert/trust update, token/session/artifact investigation. | Rotating the private key stops verifiers from trusting the old key. |
| **HMAC secret leaked** | Disable old secret with coordination, prevent replay. | Shared-secret rotation across all peers, bounded overlap. | Valid MAC still proves the expected original sender. |
| **CA/trust compromised** | Isolate issuance/trust changes, coordinate PKI incident. | Reissue/revoke/update anchors/clients per CA plan. | Revoking one cert resolved the whole chain. |
| **GCM nonce reuse** | Stop new encryption under that DEK. | New DEK, analyze affected ciphertexts, fix nonce issuer. | KEK rotation fixes nonce reuse. |
| **RNG/derivation failure** | Stop issuing keys/nonces from faulty source. | Inventory keys created in window, regenerate/re-encrypt/revoke per scope. | Only a single key was affected. |
| **KMS admin disable/delete abuse** | Restore control plane/secure permissions, preserve evidence. | Restore permissions/keys/backups per provider, DR drill. | Confidentiality automatically broke just because the key is unavailable. |

### 22.1. Technical Controls Must Match Impact Type

- **Confidentiality at risk:** change secrets, re-encrypt, reduce ciphertext exposure, address exfiltrated data handling.
- **Integrity at risk:** verify against trusted versions/logs/manifests, restore content from independent sources; tags created with a leaked key may not suffice.
- **Authenticity at risk:** revoke trust, revoke tokens/sessions, update certificates/HMAC/keys, add independent attestation sources.
- **Availability at risk:** backups/DR, restore key dependencies, avoid semantically incorrect destroy/disable actions.

**One incident may require all four groups**, yet fixing one group does not automatically fix the others.

## 23. Composite Scenario: Suspected Billing Service KEK Compromise

A Java system serves two regions:

```text
Region A (primary)
  KMS-A KEK/billing/v3
  Wrapped DEKs for tenant-A invoices
  Object storage and audit

Region B (DR)
  Ciphertext copies and some older wrapped DEKs
  KMS/rights per DR policy

Incident
  CI artifact shows signs of containing material or credentials related to KEK-v3
```

### 23.1. Triage Phase

Do not immediately report "all invoices were leaked." Distinguish:

- Does the file contain **raw KEK bytes** or only a **KMS key ID/ARN**?
- Does the file contain a **workload credential** or an expired token?
- Which attackers/third parties could download the artifact?
- Is there evidence of actual downloads, timestamps, and source addresses?
- Is key v3 a logical key with managed backing material, or a file-sourced software KEK?
- Does the KMS/HSM permit material export?

If only a public key ID is present, that is insufficient to prove secret compromise. If the file holds a raw KEK, treat it more severely because KMS API permissions do not constrain an offline attacker.

### 23.2. Scoping via Inventory

```mermaid
flowchart TD
    I["Suspected raw KEK-v3 leak"] --> D1["Wrapped DEK for invoice A1"]
    I --> D2["Wrapped DEK for invoice A2"]
    I --> D3["Historical DEK batch October"]
    D1 --> O1["Object invoice A1"]
    D2 --> O2["Object invoice A2"]
    D3 --> O3["Old archive objects"]
    O1 --> B1["Region B backup"]
    O3 --> B2["Cold storage"]
    U["Payroll KEK distinct material — no dependency path from KEK-v3"]
```

In the graph, **invoice A1/A2/archives are candidate scope**, whereas payroll can be excluded from the **"only KEK-v3 leaked" hypothesis** if evidence confirms no shared material, principal/admin access, RNG source, or other lateral-movement path.

### 23.3. Combining Permissions with Data

- Check which wrapped DEKs in DB/objects the attacker could read.
- Check whether ciphertexts reside in public/object shares/CI backups.
- Inspect KMS logs for `Decrypt` and `CreateGrant` within the window.
- Inspect CI artifact permissions and download logs.
- Identify caches/replicas outside primary.
- Evaluate backups encrypted under KEK-v3 needing migration/retention per policy.

### 23.4. Containment and Recovery

1. Revoke credentials/grants or isolate the exposed material path.
2. Ban new wraps under KEK-v3; route writes to KEK-v4.
3. Rewrap DEKs per migration plan to retire the old KEK cleanly.
4. For data whose DEK the attacker may have recovered, evaluate **DEK rotation + re-encryption**.
5. Verify old/new AEAD payloads, AAD, and trusted object versions.
6. Do not destroy KEK-v3 while backups still need unmigrated historical unwrapping.
7. Audit and report scope as CONFIRMED/LIKELY/POSSIBLE/UNKNOWN.
8. If evidence of artifact/ciphertext downloads appears, update confidence and remediation priority.

### 23.5. When Can Scope Be Narrowed?

Only when evidence establishes real boundaries, such as:

- Raw material in the artifact is actually **not KEK-v3** after proper structural inspection.
- KMS key v3 is non-exportable and the artifact holds only a key reference, **while** investigation found no other compromise path.
- A subset of objects was actually encrypted with DEKs under a **different KEK and independent material lineage**, untouched by other admin principals.
- Logs/ACLs/egress/forensics validate access scope within a sufficiently covering window.

**It is insufficient** to rely solely on "saw nothing suspicious" when coverage is unknown.

## 24. Testing and Validation for Impact Scoping

These tests **validate scoping logic**, distinct from merely testing rotation mechanics.

| ID | Test Scenario | Expected Result |
| --- | --- | --- |
| S01 | One KEK wraps two DEKs; each DEK protects multiple objects. | Finds all candidates via graph traversal. |
| S02 | KEK alias moved v1→v2. | Does not miss DEKs/backups still wrapped under v1. |
| S03 | Region B has a replica with the same KEK material. | Analyzes cross-region material lineage without miscounting. |
| S04 | Region B has an independent KEK and data is rewrapped. | Distinguishes material exposure from shared DEK. |
| S05 | Principal has KMS `Decrypt` but not `ExportKey`. | Scopes by operation; does not assume raw KEK leak. |
| S06 | Principal revoked in A but grant exists in B. | Containment not concluded complete. |
| S07 | DEK cached after KMS disabled. | Continues accounting for workload cache capability. |
| S08 | Primary object deleted while backup retains ciphertext. | Backup remains in dependency scope. |
| S09 | No API logs yet raw DEK potentially exfiltrated. | Does not exclude offline decryption. |
| S10 | Logs kept 7 days, suspicion spans 30 days. | Marks time gap UNKNOWN. |
| S11 | Private signing key leaked; JWT verifier cache trusts old `kid`. | Trust exposure window not closed. |
| S12 | Forged JWT signed outside signing service. | Does not rely on signing logs as complete token list. |
| S13 | HMAC secret shared between two partners. | Both partners fall in potential authentication scope. |
| S14 | Only public key published as designed. | Does not elevate to private key compromise. |
| S15 | Trust store modified without CA private key leak. | Attributes trust substitution to the correct root cause. |
| S16 | TLS static private key leaked; sessions used PFS. | Does not claim all past traffic exposed; inspects protocol. |
| S17 | AES-GCM nonce allocator reset on failover. | Traces ciphertexts using duplicate key–nonce pairs. |
| S18 | ECDSA nonce reuse. | Expands analysis to private signing key/trust. |
| S19 | KEK rewrap succeeded, yet DEK was previously leaked raw. | Does not clear data confidentiality risk just from rewrap. |
| S20 | Key state DESTROYED while offline material copy previously leaked. | Does not treat destroy as erasing history. |
| S21 | Graph edge exists yet attacker lacks ciphertext access. | Keeps candidate and condition; does not confirm read. |
| S22 | Exfil artifact confirmed holding raw DEK and ciphertext. | Elevates classification per actual evidence. |
| S23 | Principal can modify IAM/grants. | Analyzes privilege escalation / time-varying permissions. |
| S24 | Graph lacks shadow key copy on CI. | Marks inventory gap; does not claim completeness. |
| S25 | Other tenant shares neither key nor grant. | Excludes only with adequate evidence and coverage. |
| S26 | KMS audit interrupted during suspect window. | Retains blind spot; does not use empty log for exclusion. |
| S27 | Ciphertext tampered by attacker while AEAD key leaked. | Investigates integrity via other trusted sources. |
| S28 | Offline client has not received JWT public-key revocation. | Effective containment not complete for that client. |

**Never run an experiment "decrypting customer data with a suspected leaked key" in production to prove attacker capability**, unless under an approved forensic procedure with data protections. Verify technical properties using test keys and provider/config evidence.

## 25. Anti-Patterns When Reporting Impact Scope

| Mistake | Conclusion Risk | Proper Practice |
| --- | --- | --- |
| Confusing exposed key ID with raw key material exposure. | Inflates or misclassifies the incident. | Verify material/credential/reference. |
| Seeing IAM `Decrypt` and concluding raw KEK was stolen. | Conflates API misuse with exportability. | Analyze provider capabilities and logs. |
| Seeing `DisableKey` succeed and declaring risk over. | Raw keys/cached DEKs may still work offline. | Assess copies and trust/ciphertext access. |
| Checking only the `current` alias. | Misses old key versions and backups. | Use actual material ID/version and alias history. |
| Counting all encrypted objects as confirmed breach. | Confuses dependency with observed exposure. | Use evidence levels and capability conditions. |
| Seeing no KMS logs and excluding data exposure. | Misses offline key use/log gaps. | State coverage and UNKNOWN explicitly. |
| Inspecting only the primary DB. | Misses backups, DR, archives, caches. | Multi-store/region graph and retention. |
| KEK leaked, rotating alias only. | Old wrapped DEKs can still be unwrapped. | Rewrap and assess DEK/data risk. |
| DEK leaked, rewrapping under a new KEK only. | Data can still be decrypted. | New DEK + re-encrypt per risk. |
| JWT private signer leaked, changing private key only. | Verifiers still trust old public key. | Trust revocation, JWKS/caches, token strategy. |
| Valid HMAC MAC attributed solely to expected partner. | Multiple parties hold secret; attacker can forge. | Correlate independent audit/network evidence. |
| Using TLS key leak to claim all past sessions exposed. | Ignores PFS/protocol details. | Analyze handshake and traffic capture. |
| Stopping investigation at detection date. | Misses earlier window. | Earliest plausible exposure and uncertainty. |
| Using primary revoke date as containment time. | Grants/caches/regions remain active. | Effective containment verification. |
| Treating UNKNOWN = SAFE. | Artificially shrinks scope. | Retain gaps and follow-up actions. |
| Treating graph traversal as forensic proof. | Does not prove attacker exploitation conditions. | Validate edges and capability/evidence. |
| Destroying old KEK before inventorying backups. | Causes historical data loss. | Dependency review, restore drill. |
| Logging raw DEK/KEK for easy correlation. | Creates an additional secret leak. | Record only IDs, operation refs, evidence hashes. |
| Collecting forensic artifacts without authority and chain of custody. | Legal, privacy, and evidentiary failure. | Approval workflow, protection, integrity. |
| Concluding "100% clean" despite incomplete logs. | Claims beyond evidence. | Confidence, coverage, residual risk. |
| Focusing solely on confidentiality. | Misses token forgery, MAC spoofing, key deletion. | Assess integrity/authenticity/availability. |
| Failing to update scope when new evidence arrives. | Remediation diverges from reality. | Versioned incident report/review cadence. |

## 26. Impact Scoping Checklist

1. **Root event:** material, KMS principal, key policy, trust store, or RNG/nonce failure?
2. **Key identity:** are actual ID/version/material lineage and alias history known?
3. **Key type:** DEK, KEK, HMAC, private signing, CA, KEM/agreement, or public-only?
4. **Cryptographic purpose:** which of Encrypt/Decrypt/Wrap/Unwrap/Sign/Verify/MAC/Derive?
5. **Attacker capability:** raw key, API calls, policy modifications, ciphertext access, or trust substitution?
6. **Trust boundary:** which tenants, accounts, regions, workloads, and networks are involved?
7. **Timeline:** earliest plausible exposure, detection, effective containment, log coverage?
8. **Key state:** active/deactivated/compromised/retired/historical-use per provider semantics?
9. **KMS/HSM evidence:** operations, encryption context, grants, IAM history, rate anomalies?
10. **Raw material copies:** logs, caches, CI artifacts, memory dumps, backups, exports?
11. **Inventory completeness:** are there shadow/unmanaged copies or missing metadata?
12. **Dependency graph:** KEK→DEK→objects, signing→issuer→verifiers, HMAC→partners?
13. **Edge evidence:** does each relation have a source, validity interval, and owner?
14. **Ciphertext availability:** where could the attacker obtain encrypted DEKs/data/handshakes?
15. **Data scope:** object versions, tenants, classifications, retention, backups?
16. **Integrity scope:** does the attacker hold the key and permission to write/forge ciphertexts/tags or trust artifacts?
17. **Signing scope:** issuers, audiences, `kid`, JWKS/cert caches, token TTLs, offline verifiers?
18. **HMAC scope:** partner distribution, overlap, replay state, tag length?
19. **CA scope:** cert hierarchy, relying parties, revocation/trust propagation?
20. **Agreement/KEM scope:** static/ephemeral secrets, forward secrecy, recorded traffic?
21. **Nonce/RNG scope:** usage histories, affected key provenance, and related ciphers/signatures?
22. **Multi-region:** same-material replicas, independent KEKs, remote API grants?
23. **Caching:** do raw DEKs or session keys persist after revocation?
24. **Evidence level:** confirmed/likely/possible/unknown/excluded backed for each asset?
25. **No overclaim:** have candidates not been equated with confirmed plaintext exposure?
26. **Remediation mapping:** appropriate credential revocation, KEK/DEK rotation, rewrap/re-encryption, trust revocation?
27. **Recovery:** historical decrypt/verify tested, backup/DR restore drill run before destruction?
28. **Audit:** key IDs, actor, operation IDs, timestamps, confidence, and gaps stored securely?
29. **Owners:** key owner/data owner/security/PKI/Legal/Operations assigned clear duties?
30. **Residual risk:** are exfiltrated data, offline trust, and blind spots documented?
31. **Report updates:** is there a mechanism to expand/narrow scope as new evidence emerges?
32. **Closure:** was containment actually verified rather than just "clicked Disable"?

## 27. Self-Check Questions

1. How does "a key relates to 10,000 objects" differ from "10,000 objects were read"?
2. Why distinguish a leaked raw KEK from a compromised service account holding `KMS.Decrypt` permission?
3. How do **confidentiality, integrity, authenticity, and availability** differ in a key incident?
4. Does a publicly visible KMS key ID/ARN prove raw material was exposed?
5. Why is the current alias insufficient to trace every affected ciphertext?
6. Why do **old wrapped DEKs** in backups still matter after KEK rotation?
7. When a raw DEK leaks, is KEK rewrap enough to restore confidentiality? Why or why not?
8. With a raw KEK leak but no evidence encrypted DEKs were taken, how should scope be classified?
9. What conditions are required for an attacker to use a raw KEK to decrypt an object's plaintext?
10. Why does `KMS.Decrypt` still pose data risk even when the API never exports the raw KEK?
11. Can a workload whose KMS permissions were revoked still use cached DEKs?
12. Does "no KMS Decrypt successes seen" rule out offline decryption?
13. How do earliest plausible exposure, detection, and effective containment differ?
14. If logs cover 7 days while a credential may have been exposed for 30 days, how should the timeline be presented?
15. When a private JWT signing key leaks, why doesn't rotating the private key automatically reject forged tokens signed with the old key?
16. What does JWT `kid` help with, and why does it not prove trust on its own?
17. With an HMAC shared across two partners, does a valid MAC prove who sent the message?
18. How do a publicly published public key and a tampered public trust store differ?
19. When a CA private key leaks, why can scope extend beyond a single certificate?
20. Does a leaked TLS certificate private key make all historical TLS traffic decryptable? Which conditions must be evaluated?
21. Why can AES-GCM nonce reuse affect integrity even without DEK theft?
22. If ECDSA nonces repeat and the private key can be derived, how far should scope expand?
23. Does a KDF master key compromise necessarily match a derived-key compromise in impact scope?
24. When managed KMS replicas share material, why can looking only at region-specific key IDs mislead you?
25. Why is a `WRAPS→ENCRYPTS` graph path a candidate path rather than proof plaintext was read?
26. On what hypothesis did the Java 17 demo exclude payroll? Why doesn't that exclusion prove all other attack paths are safe?
27. How should CONFIRMED, LIKELY, POSSIBLE, UNKNOWN, and EXCLUDED_WITH_EVIDENCE be distinguished?
28. When can negative evidence from logs narrow scope?
29. Which audit/forensic artifacts assist investigation without storing raw secrets?
30. Why can destroying an old KEK immediately after incident detection cause historical data loss?
31. When does remediation require **DEK replacement + re-encryption** rather than **KEK rewrap** alone?
32. Draft a scope report for three hypotheses: **raw invoice DEK leaked**, **KMS reader role compromised**, and **JWT signing private key leaked**.
33. Describe the workflow from initial alert to incident closure, including evidence confidence, containment, dependencies, and residual risk.

**Remember:** **Impact scoping** means identifying **the exact compromised capability, actual key material/version, dependency graph, exposure window, and impact categories**, not just counting keys or API calls. **DEK leaks** can affect encrypted data; **KEK leaks** require tracing wrapped DEKs and ciphertext acquisition feasibility; **compromised KMS principals** require analyzing effective operation rights; **signing/HMAC/CA key leaks** extend into **trust and forgery**; **nonce/RNG faults** can cross single-key boundaries. Always distinguish **potential scope from confirmed impact**, document **UNKNOWN** explicitly, protect evidence safely, and apply **revocation, rewrap, re-encryption, trust updates, and backup/DR** tailored to the actual risk. Never declare data safe merely because a key was rotated or disabled.
