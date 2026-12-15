# Post-Compromise Forensics — Forensic Investigation When Cryptographic Keys Are Compromised

## 1. What Is Post-Compromise Forensics?

**Post-compromise forensics** is the process of **collecting, preserving, correlating, and analyzing evidence** to determine how a cryptographic key incident occurred, how long it lasted, which assets may have been affected, and whether remediation measures truly took effect. The goal goes beyond finding the technical root cause; findings must also be clear enough for **data owners, Incident Response (IR) teams, KMS/HSM administrators, auditors, and authorized decision-makers** to act on containment, rotation, revocation, re-encryption, restoration, and recordkeeping.

For example: a billing system uses an **AES-GCM DEK** wrapped by a **KMS KEK**. A security alert shows the Billing Service's IAM principal calling Unwrap anomalously. Investigative questions must separate:

- Was the principal compromised, and over what timeframe?
- Which Unwrap operations **succeeded**, for which key references and contexts?
- Did KMS return a **plaintext DEK** to the workload or perform operations entirely inside its boundary?
- Which **tenants' ciphertexts** could the workload access? Is there evidence of reads/downloads?
- Was the raw KEK inside KMS exported, or was it strictly **API permission misuse**?
- Have permissions genuinely been revoked? Which DEKs/key versions remain in use, and what data needs handling?

Simply writing in a report that "KMS key compromised, rotated" tells readers nothing about **which material leaked, actual impact, and unverified assumptions**.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this topic sits in the **Revocation and Compromise** chapter. This lesson links the key lifecycle — generation, provisioning, storage, usage, rotation, and revocation/destruction — to **symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing**.

> **Principle:** Preserving evidence **must never create new key leakage paths**. Collect controlled metadata and artifacts while minimizing copies of plaintext keys. Meanwhile, forensic preservation **is never an excuse to indefinitely delay stopping ongoing abuse**.

### 1.1. What Should Forensic Findings Answer?

| Question | Expected Output |
| --- | --- |
| **What?** | Incident category: raw key exposure, unauthorized key use, public-trust tampering, nonce/RNG failure... |
| **Which key?** | Key ID, version/material, algorithm, purpose, owner, environment |
| **Who?** | Principal, workload, actor/role, and identity evidence with stated confidence |
| **When?** | Timeline spanning occurrence, detection, containment, cutover, and recovery |
| **Where?** | Host/process, KMS/HSM resource, region, account, secret store, backup, or partner |
| **How?** | Evidenced attack vector: IAM grant, CI artifact, heap dump, secret log, JWKS tampering... |
| **Impact?** | Affected data, wrapped DEKs, tokens, signatures, sessions, tenants, and relying parties |
| **Evidence?** | Source artifacts, integrity hashes, provenance, verifiability, and gaps |
| **Remediation?** | Blocked permissions, new keys, migration, trust propagation, DR validation |
| **Residual risk?** | Copies or read/forgery capabilities whose elimination cannot be proven |

### 1.2. Difference Between Incident Response and Forensics

**Incident response** prioritizes **halting ongoing damage and safely restoring service**. **Forensics** prioritizes **establishing what may have occurred based on what evidence**. They complement each other yet can conflict on timing: stopping a workload immediately may destroy volatile evidence; keeping a compromised workload running risks additional forged signatures or data leaks.

In practice, **the IR commander decides based on risk**: capture volatile evidence quickly if safe and authorized, while locking down credentials, grants, or network paths when needed. Never turn "dump all RAM before revoking keys" into an absolute rule.

## 2. Classifying Targets and Evidence Levels

**Key compromise** is a broad incident label. Forensics must determine whether **key material was extracted**, **operation capability was abused**, or **public trust sources were falsified**.

| Conclusion / Hypothesis | Typical Evidence | Must Not Be Inferred |
| --- | --- | --- |
| **Raw secret key exposure** | Plaintext DEK, KEK, HMAC, or private key present in an unauthorized location/party | Not certain the attacker obtained all related ciphertexts |
| **KMS/HSM key-use abuse** | Sign, Decrypt, Unwrap, GenerateDataKey called outside authorization | Do not assume raw KEK/private signing key left the HSM |
| **Credential/IAM compromise** | Token/session/principal compromised, grants altered | Not certain key material for every resource in the account leaked |
| **Public key/trust compromise** | JWKS, CA certificate, truststore, fingerprint, or registry swapped | Do not infer the original private key was extracted |
| **Weak generation** | Broken DRBG/seed, failed provenance, predictable keys | Not every key was necessarily predicted by attackers; scope the batch |
| **Cryptographic misuse** | AES-GCM nonce reuse, weak ECDSA nonces, algorithm downgrade | Secrecy/integrity may fail without any raw key leak |
| **Suspected compromise** | Anomalous telemetry and access, output unconfirmed | Never report confirmed without sufficient evidence |
| **Availability/destructive abuse** | Unauthorized Disable/DeleteKey, deleted grants, lost material | Does not mean data confidentiality was broken |

### 2.1. Distinguishing "Confirmed," "Probable," "Possible," and "Unknown"

A case file should record **certainty level alongside rationale**, rather than a bare `compromised=true` flag:

- **Confirmed:** Reliable direct evidence supports the specific proposition, e.g., a plaintext key appeared in an out-of-boundary artifact or KMS logs recorded successful Sign calls.
- **Probable:** Multiple independent signals align with one hypothesis; alternative explanations still warrant review.
- **Possible:** Attack path or data access boundary exists, but no operational evidence of occurrence has been observed.
- **Unknown/Not established:** Insufficient trustworthy data to conclude; **never write "did not occur."**

For example, finding a **plaintext DEK in a logfile** confirms the DEK was written to the log. It **does not necessarily confirm an external actor read the log**; further evidence on accesses/exports, retention, and copies is required. Conversely, absent access logs **do not prove nobody read it** if logging was disabled or lost.

### 2.2. Capability and Action Are Separate Layers

Forensics must distinguish:

1. **Capability:** Attacker could Decrypt/Sign/Unwrap via raw key or API permissions.
2. **Observed action:** Logs/events show an operation succeeded.
3. **Observed outcome:** Where ciphertext/DEK/plaintext/tokens were returned or used.
4. **Downstream impact:** Data was actually read, forged messages accepted, transactions executed.

Each layer requires **explicit evidence and bounded claims**. A successful KMS Decrypt proves the service performed the operation, not by itself that the attacker read the returned output if the caller endpoint and output path remain unknown.

### 2.3. A Public Key Is Not a Secret

Reading a public verification key from JWKS is not a key leak. However, **replacing the JWKS source trusted by verifiers** can cause tokens signed by an attacker's key to be accepted. Forensics must examine **trust-store/issuer configuration, change history, fetch/caching behavior, and tokens**, not solely look for private key files.

## 3. Digital Forensics Principles Applied to Key Material

### 3.1. Integrity and Provenance

Reliable evidence requires:

- **Provenance:** Which host, account, service, logging system, or person produced the artifact; when and how was it acquired?
- **Integrity:** Strong hash of the **collected artifact** (e.g., SHA-256), stored with metadata and edit controls.
- **Chain of custody:** Who held/viewed/transferred the artifact, when, and where original versus working copies reside?
- **Repeatability:** Can authorized reviewers re-run the exact queries, parsers, tool versions, and outputs?
- **Confidentiality:** Artifacts may hold raw secrets, tokens, PII, or sensitive context; classify and restrict access strictly.

**A SHA-256 hash does not prove provenance or creation time on its own.** It detects tampering when compared against a trusted hash record, whereas a hash supplied by the attacker alongside an artifact **is not independent proof**.

### 3.2. Originals, Working Copies, and Retention Policy

Within authorized IR/legal bounds:

1. Collect from authoritative sources via approved methods.
2. Record **case ID, collector, UTC timestamp, system/region, query/range, and collection method**.
3. Compute hashes and log into a tightly permissioned **evidence register**.
4. Protect originals against modification; analyze on **working copies**.
5. Log every transfer, access, filter, normalization, or redaction.
6. Enforce retention, legal hold, and deletion approvals per organizational workflow.

**Never grant broad raw-secret read access to the entire investigative team.** A log extract holding a DEK can itself become a second key-leak surface.

### 3.3. Volatile Evidence Requires Risk-Based Decisions

Memory, process state, network buffers, ephemeral tokens, and in-memory caches can vanish on restart. However, a **full memory dump** may contain raw DEKs/private keys, credentials, and PII, sharply elevating exposure risk.

Prioritize **data-minimized collection** using approved forensic tools and personnel; if full dumps are unavoidable, encrypt, isolate, restrict copying, and audit every access. Never tell ordinary developers to attach secret-laden heap dumps into tickets or chat.

### 3.4. Clocks Can Drift

Timelines must record:

- **Event time:** when the source system believes the event occurred.
- **Ingestion time:** when the collector/SIEM received the log.
- **Collection time:** when evidence was acquired.
- **Effective time:** when revocation/cutover truly took effect.

Normalize to **UTC/offset** and track clock skew, timezone/DST, precision, and source clock. Late log arrival does not mean late event occurrence. A timestamp inside an attacker-signed payload **is not an independent trusted timestamp**.

## 4. Forensic Preflight: Scoping and Collection Authority

Before touching evidence, open an **incident case** with clear accountability:

| Field | Example | Purpose |
| --- | --- | --- |
| **Case/incident ID** | INC-KEY-2026-042 | Group artifacts and decisions |
| **Incident commander** | Authorized IR role | Decide containment and escalation |
| **Key inventory reference** | billing-kek-v3 | Avoid ambiguous aliases or names |
| **Allegation/hypothesis** | Unwrap API abused | Separate hypotheses from findings |
| **Legal/compliance flags** | Retention, policy legal hold | Prevent evidence destruction/non-compliance |
| **Data owner & KMS owner** | Owners of data and keys | Approve queries/migrations |
| **Collection scope** | Account/region/host, time range | Minimize data sprawl and cost |
| **Access roles** | Forensic collector, reviewer, approver | Separation of duties |
| **Containment decision** | Suspend principal; preserve logs | Avoid delaying risk mitigation |

### 4.1. Questions Before Inspecting Any Secret

- Are **raw key bytes** truly needed to conclude? Most investigations start with **metadata/log references**, not secret bytes.
- Does evidence sit in KMS/HSM, IAM, secret stores, process logs, or backups?
- Who holds valid authority to collect, and does acquisition alter state or expose plaintext?
- Can we pull **provider audit events / opaque key IDs / artifact hashes** instead of `ExportKey`?
- Would collection pull in another tenant's data?

Never decrypt production customer data wholesale just to "see if the compromised key opens it." Every test requires **authorization, scope, and audit logging**.

### 4.2. Preservation Versus Containment

An abused KMS role can produce newly decrypted data every second. **Temporarily locking down grants/credentials** usually takes priority, while capturing **before-and-after policy/grant states** from audit sources where feasible. If snapshots are needed, do not let capture procedures prolong active dangerous abuse.

**Key destruction is not the first forensic step.** Premature destruction can prevent data recovery or lose useful metadata, while **failing to recall raw keys the attacker already took**. Distinguish disable/revoke, rotate, and destroy.

## 5. Evidence Sources: What to Collect and What to Avoid

| Source | Useful Signals | Limitations / Warnings |
| --- | --- | --- |
| **KMS/HSM audit logs** | Key ID, version/resource, operation, principal, time, outcome, context metadata | Providers may not log outputs/raw keys; logs may lag or miss regions |
| **IAM/STS/identity logs** | AssumeRole, session issuance, grants, policy changes, sign-ins | Token identity does not automatically identify the human actor |
| **Secret manager** | Secret version reads, rotations, policy updates | `ReadSecret` may return plaintext to callers; avoid test reads that expose secrets |
| **Application logs/traces** | Request/tenant/record IDs, permission decisions, correlation IDs | Logs may leak PII or secrets; do not blindly trust timestamps |
| **CI/CD & code history** | Secret injection/exports, build artifacts, pipeline runs, provenance | Git/artifact history retains copies even after deleting lines |
| **Endpoint/host** | Process/user/session activity, file access, dump metadata | Memory/file acquisition requires authorization and material protection |
| **Database/object store** | Key references, encrypted data keys, ciphertext inventory, object versions | Do not pull bulk plaintext data by default |
| **PKI/JWKS/truststores** | Issuer, key fingerprints, certificate chains, CRL/OCSP/trust updates | Caches and relying parties may lag behind |
| **Network/proxy/egress** | Destinations, volume, mTLS identities, anomalous data flows | Cannot infer content directly if encrypted |
| **Backup/DR** | Old key versions, grants, wrapped DEKs, snapshots, restore tests | Old backups can resurrect revoked material/trust |
| **Third parties** | Partner receipts, API logs, acknowledgments, certificate states | Subject to lag and incomplete visibility |

### 5.1. Avoid Generating Extra Secrets During Collection

Never call **Decrypt, Unwrap, Sign, or ExportKey** simply to generate a "test event" without real need and approval. A forensic-triggered Unwrap pollutes the timeline and spawns a new DEK copy in memory.

To test that **the old principal is blocked**, prefer **approved negative tests**, test data, or metadata/permission evaluation supported by the provider. Never dump a real raw key to a terminal just to verify it still exists.

### 5.2. Evidence Sources Are Not Absolute

KMS logging usually records operation metadata, **not guaranteeing whether returned plaintext was downloaded or saved by an attacker**. Network egress logs show transfer flows, not necessarily plaintext inside TLS. Conversely, zero anomalous egress **does not rule out** internal reads within the same tenant/account.

Conclusions require **cross-source corroboration**, explicitly stating coverage and visibility gaps.

## 6. Building Timelines: Events, States, and Certainty

### 6.1. A Structured Forensic Timeline

~~~text
2026-11-20T01:05:00Z  [CONFIRMED] Role analytics-prod granted new Unwrap permission
2026-11-20T01:12:00Z  [CONFIRMED] KMS Unwrap succeeded on key billing-kek-v3
2026-11-20T01:15:00Z  [OBSERVED] App queried 12 record references
2026-11-20T01:20:00Z  [UNKNOWN]  No reliable evidence of exfiltration yet
2026-11-20T01:30:00Z  [CONFIRMED] IR disabled grants and credentials
2026-11-20T01:34:00Z  [VERIFIED] Negative test confirms Unwrap denied
2026-11-20T02:10:00Z  [OBSERVED] Writers switched new Encrypt to DEK v2
~~~

**The timeline above is fictional for study, not logs from a real system.** Distinguish **observed events, confirmed facts, hypotheses, and unknowns**; "no exfiltration seen yet" does not equal "no exfiltration."

### 6.2. Attach Evidence IDs to Every Assertion

Each timeline line should reference:

- **evidenceId:** which extract or artifact supports it?
- **sourceEventId:** original provider event, not merely self-logged app text.
- **eventTimeUTC, ingestedAtUTC, collectionTimeUTC**, plus clock uncertainty.
- **source system / account / region / log retention window**.
- **parser/query version** and filter conditions.
- **confidence & alternative explanations** if applicable.

One conclusion may be backed by multiple artifacts; record explicit links. When a source is added or found unreliable, update the conclusion without deleting approved reasoning history.

### 6.3. Investigating Clock Skew and Log Gaps

Suppose KMS audit logs an event at 01:12 UTC, app trace shows 08:13 local time, and proxy logs ingest at 01:20 UTC. Do not jump to "the proxy lagged eight minutes"; normalize timezones first, then inspect **clock offsets, ingestion delays, buffering, logging failures, and sampling**.

If the SIEM holds only 7 days of logs while an incident surfaces 30 days later, state explicitly that the **earliest observable event** is not the **actual first malicious event**.

## 7. Forensics for DEKs, KEKs, and Envelope Encryption

### 7.1. Data Relationships to Trace

~~~mermaid
flowchart TB
    E["Evidence: KMS event / secret exposure / IAM change"] --> K["Key ID, material version,<br/>operation, principal, interval"]
    K --> W["KEK reference + wrapped DEK blobs"]
    W --> D["DEK scope: per record, batch, or tenant"]
    D --> C["Ciphertext & AAD/context dependencies"]
    C --> B["Backup, object versions, DR replicas"]
    B --> IMP["Data exposure assessment & remediation"]
    K --> IR["Contain IAM/KMS key-use paths"]
    IR --> IMP
~~~

If an incident hits a **raw DEK**, direct scope is ciphertexts encrypted under that DEK. If it hits a **raw KEK**, follow **wrapped DEKs** accessible to the attacker. If only KMS Decrypt/Unwrap was abused, inspect **the exact ciphertext blobs submitted**, grants, and which workloads received outputs.

### 7.2. Never Infer from Alias Names

An alias `billing-current-kek` may have moved from `material-v2` to `v3`. Never query solely by current alias and conclude past records used `v3`. Instead:

1. Trace historical **alias → key resource/material version** mappings over time.
2. Inspect **encrypted data key blob metadata** per provider.
3. Cross-check **key ID/version** recorded by applications during Encrypt/Wrap.
4. Inventory **rewrap migrations**, retries, and partially migrated datasets.
5. Run **authorized readbacks** on permitted sample data without dumping keys.

### 7.3. How Rewrap vs Re-encrypt Affects Forensics

~~~text
Before rotation:
  C_old = AEAD_Encrypt(DEK_A, P, nonce_A, AAD)
  W_old = Wrap(KEK_v1, DEK_A)

After rewrap:
  C_old unchanged
  W_new = Wrap(KEK_v2, DEK_A)

After re-encrypt:
  C_new = AEAD_Encrypt(DEK_B, P, nonce_B, AAD_new)
  W_B = Wrap(KEK_active, DEK_B)
~~~

If **DEK_A leaked**, rewrapping `W_old` to `W_new` **does not revoke decryption capability over `C_old`** for an attacker holding `DEK_A`. If **KEK_v1 leaked**, rewrapping current blobs still cannot recall any `W_old` copies the attacker already extracted.

Reports must therefore separate **new-write cutover**, **wrapped DEK migration**, **payload re-encryption**, **historical snapshot remediation**, and what cannot be recalled.

### 7.4. What Evidence Is Needed to Claim Raw Key Exposure?

| Scenario | What Can Be Confirmed | Needs Further Investigation |
| --- | --- | --- |
| Plaintext DEK in application log | A DEK copy existed in logs | Who had read access, who read it, where logs exported |
| KMS Decrypt response returns plaintext DEK | API design lets the workload receive DEKs | Did logs show successful ops, and where did outputs go |
| Wrapped DEK taken from database | Encrypted key blobs accessed | Does attacker have KEK/Unwrap access or another crypto flaw |
| KEK in non-exportable HSM | Provider restricts raw export by design | Admin/API abuse, import/backup provenance, side channels per threat model |
| DEK in memory dump | Secret present in memory artifact | Who could download the dump, where backups/forensic copies sit |

**Never replicate raw keys across environments to compare them** without approval. Many questions resolve via key references, version metadata, controlled equality checks, or provenance documentation.

### 7.5. AEAD Nonce Reuse Differs from Raw-Key Theft

If AES-GCM reuses a nonce under the same DEK, confidentiality/integrity can fail severely under operational conditions even though **the raw DEK never left the system**. Forensics must inspect **key identity, nonce allocation, ciphertext metadata, concurrency, and usage counts**, not just IAM logs.

Nonce collision statistics only mean something within the **exact DEK boundary**. Two records sharing a nonce under **different DEKs** do not prove same-key nonce reuse.

## 8. Forensics for Signing Keys, Tokens, and Historical Signatures

### 8.1. Private Material Exposure Versus Signing Oracle

| Evidence | Valid Conclusion |
| --- | --- |
| Private signing key appears outside boundary | Risk attacker can sign **outside** KMS/HSM |
| Unauthorized KMS Sign call, private key non-exportable | **Unauthorized signing activity**; insufficient to infer raw private material extraction |
| JWT Verify=true yet signer lacks approval | Mathematically valid signature; potential forgery via key/API/trust path |
| JWKS public key swapped | Verifier may accept attacker key even if original private key never leaked |
| Certificate revoked | Trust policy changed; caches/offline clients may remain |

### 8.2. Investigating Signatures and Key Trust

For a suspicious token or signed document:

1. Preserve **original signed bytes**, signature bytes, and protected headers/manifests within authorized scope.
2. Identify **issuer, key ID/version, algorithm, public key fingerprint** from authoritative sources at that point in time.
3. Inspect **Sign events or signing service audits**: principal, timestamp, key, request/document ID, and policy decision.
4. Correlate **business authorization**: was the payment order, invoice, or release actually approved?
5. Check **JWT issuer/audience/exp/nbf**, document domain, certificate KeyUsage/EKU, revocation, and token/session state.
6. Verify whether **relying parties accepted** the token/signature or merely that a signature was generated.
7. Cross-check **trusted timestamps** when determining whether a signature could predate compromise.

**`Verify=true` does not prove a business event was legitimate.** It is solely a cryptographic check over chosen message bytes against a chosen public key.

### 8.3. A Timestamp Inside a Signed Payload Is Not a Trusted Timestamp

If an attacker holds the raw private key, they can sign a message claiming **`signedAt` was a date in the past**. That does not prove the signature was actually produced on that date. Long-lived evidentiary signatures may require **timestamp authorities, revocation evidence, immutable audit logs, and legal processes**.

Neither assume all v1 signatures prior to compromise date are forged, nor trust every v1 signature merely because public verification passes.

### 8.4. Consumer Scope and Caches

Key rotation can publish `public-v2` in JWKS, yet a verifier still **caching `public-v1`** or skipping revocation checks will still accept `v1` tokens. Investigate:

- Which **issuers/clients/regions/partners** trusted `key-v1`?
- **Last fetch, cache expiry, JWKS/CRL/OCSP update** times and client settings?
- Any **key ID collision/algorithm confusion** across issuers?
- Is there **negative-test evidence** verifying trust revocation across live paths?

### 8.5. HMAC Forensics Differs from Digital Signatures

If a webhook HMAC key is shared between two organizations, **either party holding the secret can produce valid tags**. A valid HMAC **cannot attribute origin from the tag alone**. Correlate ingress logs, mTLS identities, business state, secret distribution history, timestamps, and replay protections.

## 9. Forensics for KMS/HSM, IAM, and Secret Managers

### 9.1. Four Tables to Correlate

| Group | Critical Fields |
| --- | --- |
| **Identity** | Principal/session, account/region, source identity, authentication method |
| **Permission** | Pre/post-incident roles/grants/policies, key resources, allowed operations |
| **Operation** | Timestamp, event ID, key ID, Wrap/Unwrap/Decrypt/Sign/Export, result |
| **Asset** | Ciphertext/data reference, signed object, tenant, key material version |

Join via **verified correlation/request IDs or validated linking keys**. If applications do not record event → record mappings, never backfill `"tenant A"` from a client-manipulable context string.

### 9.2. Things KMS Audits Usually Do Not Answer Directly

- Did the attacker **save the plaintext DEK**?
- Was a Sign call **accepted by a relying party**?
- Were all secret copies across **memory, disk, backups, and partners** found?
- Were there exploits **outside the KMS path**?
- Did all clients immediately apply public trust updates?

Hence "saw no `ExportKey` event" does not prove **the private key never left any boundary**, especially if generated/imported or backed up via another mechanism.

### 9.3. Admin/Policy Tampering

When a key-admin principal is compromised, inspect histories of **CreateKey, ImportKey, Grant, RevokeGrant, DisableKey, ScheduleDeletion, UpdatePolicy, and alias changes** per provider API. A policy/grant edit can enable later Sign/Decrypt calls by previously unauthorized principals.

Preserve **before/after policy snapshots** without logging raw key material or credentials. Never rely on a **live current-policy snapshot** as sole proof of historical policy state.

### 9.4. Secret Manager Access

`ReadSecret` typically differs from KMS Sign: it can **return the entire plaintext secret** to the client. Forensics must examine **secret version, consumer identity, retrieval timestamp, replication/caching, secret rotation, and audit logging**.

If a secret was read without authorization, revoking `ReadSecret` blocks future reads without **erasing already-retrieved plaintext**. Evaluate rotation and every application consuming that secret.

## 10. Exfiltration Analysis and Observability Limits

### 10.1. Looking for Consistent Indicators

For endpoints able to receive DEKs/plaintext:

- Correlate **successful Unwrap/Decrypt** with application data reads/exports.
- Check audits of **object stores, databases, file shares, and backup exports**.
- Cross-check network egress destinations, DNS/proxy logs, and transfer volumes where available and permitted.
- Inspect **process crash dumps, debug logs, tracing collectors, and CI artifacts** receiving copies.
- Check **internal lateral paths** across accounts/regions/containers, not only public internet egress.
- Identify **logging/telemetry gaps, retention, and network visibility**.

### 10.2. From Volume to Conclusions

A 10 GiB egress burst does not prove 10 GiB of plaintext left; it could be a legitimate ciphertext backup or unrelated traffic. A successful Decrypt does not prove an unauthorized user read data. Conversely, an attacker can exfiltrate a tiny secret like a **32-byte DEK** and collect ciphertexts elsewhere, so watching bandwidth alone misses risk.

Report separately:

- **Observed:** directly measured/logged facts with source.
- **Inferred:** reasoned inference backed by multiple observations.
- **Unverified:** needs additional evidence not yet obtained.
- **Residual:** impact that can persist even after remediation.

### 10.3. Do Not Cause New Exfiltration During Investigation

Do not download entire production databases, decrypted records, or raw keys onto laptops to "test impact" when **metadata, controlled queries, or isolated forensic environments** suffice. When sample data is necessary, enforce approval, classification, and protective controls.

## 11. Phased Forensic Execution Workflow

### Phase A — Intake and Stabilization

1. Create **incident ID**; designate IR commander, key/data owners, and secure communications channel.
2. State **initial hypothesis** with confidence level; do not assume key bytes leaked by default.
3. Identify active ongoing risks: compromised tokens/grants, active unauthorized signer, logs still printing secrets?
4. Decide **containment vs evidence preservation** with authorized leads.
5. Capture before/after key/IAM/trust states using protected audit sources.

### Phase B — Scoped Acquisition

1. Lock down exact key ID/material version, algorithm, key usage, accounts/regions, and timeframe.
2. Acquire **KMS/HSM events** alongside IAM grant/session/policy history.
3. Acquire **application and storage access metadata**, correlation IDs, and deployment versions.
4. Acquire **PKI/JWKS/secret manager history** if applicable to the key type.
5. Build an evidence register with hashes, provenance, collector, and access limits.
6. Document **uncollectible sources** caused by retention, permissions, or platform limits.

### Phase C — Reconstruction

1. Normalize timestamps/UTC, clock skew, and event ingestion delays.
2. Build timelines for **who could**, **who called**, **what succeeded**, and **what was accessed**.
3. Join KMS operations to data/ciphertext records via **verified references**, not alias guesses.
4. Check benign explanations: scheduled migration jobs, routine rotation, backup/DR runs, log retries.
5. Compute **plausible upper-bound blast radius** and **observed impact**, reporting both separately.
6. Peer-review key findings with IR, key owners, and data owners.

### Phase D — Remediation and Verification

1. Revoke abused credentials/grants/roles or trust anchors.
2. Generate new key material where needed with correct **purpose and boundaries**.
3. Perform **targeted** rewrapping or re-encryption, migrating with readbacks and policy checks.
4. Distribute trusted public keys/revocations to relying parties; monitor caches and offline clients.
5. Execute **negative tests, affected-data readbacks, and DR restore drills**.
6. Reconcile **actual key state** at KMS/HSM rather than dashboards/app config alone.

### Phase E — Reporting and Closure

1. Record **confirmed, probable, possible, and unknown** findings.
2. Document timeline, evidence IDs, confidence, alternative hypotheses, and root causes.
3. Separate **containment completed**, **key replacement completed**, and **data/trust remediation completed**.
4. List **gaps, residual risks, owners, and monitoring deadlines**.
5. Review, approve, and archive per policy; close only when defined closure criteria are met.

~~~mermaid
flowchart TD
    A["Alert/incident intake"] --> B{"Ongoing active<br/>risk?"}
    B -->|"Yes"| C["IR containment<br/>revoke grants / block Sign/Unwrap"]
    B -->|"Unclear"| D["Preserve available evidence<br/>record uncertainty"]
    C --> D
    D --> E["Acquire KMS/IAM/app/PKI/storage<br/>metadata & protected artifacts"]
    E --> F["Chain of custody, hashes,<br/>UTC timeline, source coverage"]
    F --> G["Join key versions + operations<br/>to ciphertext/signatures/tenants"]
    G --> H{"Raw-key exposure,<br/>API abuse, or trust tampering?"}
    H -->|"Raw material"| I["Replacement + data/key material review"]
    H -->|"API abuse"| J["Permission remediation + output review"]
    H -->|"Trust substitution"| K["Restore trust + verifier updates"]
    I --> L["Negative tests, DR/readback,<br/>residual-risk review"]
    J --> L
    K --> L
    L --> M["Evidence-backed report<br/>owner approval / follow-up"]
~~~

**Never treat this diagram as automatic permission to destroy keys or shut down services.** Real actions require corresponding policies, accountability, and approvals.

## 12. Evidence Ledger and Chain-of-Custody Templates

### 12.1. Illustrative Record Schema

~~~yaml
# Metadata example; MUST NOT contain raw keys or investigative secrets.
caseId: INC-KEY-2026-042
evidenceId: EV-018
evidenceType: KMS_AUDIT_EXPORT
source:
  system: managed-kms-audit
  accountRef: prod-billing
  region: region-a
  queryReference: Q-KMS-2026-04
  eventTimeWindowUTC:
    start: "2026-11-20T00:00:00Z"
    end: "2026-11-21T00:00:00Z"
collection:
  collectedAtUTC: "2026-11-21T02:00:00Z"
  collectorRole: approved-ir-collector
  method: provider-supported-export
  bytes: 1048576
integrity:
  algorithm: SHA-256
  digestHex: "<actual-hash-computed-from-evidence>"
protection:
  dataClass: restricted
  accessGroup: forensic-case-team
  originalImmutable: true
  retentionPolicyRef: security-evidence-retention
analysis:
  workingCopyReference: EV-018-W1
  parserVersion: audit-parser-v2
  notes: "Coverage and gaps recorded separately"
~~~

This is an **internal organizational template**, not a universal legal/certification standard. Enforce real integrity controls inside the approved evidence vault; merely writing `originalImmutable=true` in YAML **does not make data immutable**.

### 12.2. An Evidence Access Entry

~~~text
case=INC-KEY-2026-042
evidence=EV-018
at=2026-11-21T03:15:00Z
actor=authorized-forensic-reviewer
action=READ_WORKING_COPY
purpose=KMS_UNWRAP_TIMELINE
approval=CASE-APPROVAL-017
result=ALLOW
~~~

Never store **access tokens, HSM PINs, decrypted DEKs, session cookies, or raw credentials** inside the ledger. References linking to sensitive payloads also require role-based read controls.

### 12.3. An Integrity Hash Is Not Authentication

An artifact's SHA-256 detects tampering when checked against a hash stored in a **trusted system**. Hashing alone **does not prove who collected it, whether the log is truthful, whether clocks were accurate, or legal admissibility**. When origin authenticity is needed, use **digitally signed evidence manifests**, attestations, or log platforms offering integrity guarantees paired with verification policies.

Never self-sign a file with an arbitrary private key and treat it as trustworthy proof: public verification keys, signer identity, signing scope, and timestamps must validate against an **independent trust source**.

## 13. Java 17: Ordering Timelines and Classifying Audit Events Without Leaking Keys

This snippet uses sanitized **synthetic data**. It:

- Validates each event carries **event ID, key ID, principal, operation, outcome, and UTC Instant**.
- Sorts the timeline by timestamp and event ID for deterministic ordering on equal timestamps.
- Flags **risky successful operations** for IR review.
- Avoids inferring **raw KEK/private key export** merely from Decrypt/Sign.
- Never prints raw keys, DEKs, plaintext, tokens, or key bytes.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class KeyForensicTimelineDemo {
    private KeyForensicTimelineDemo() {}

    enum Operation {
        SIGN, DECRYPT, UNWRAP, EXPORT,
        UPDATE_KEY_POLICY, REVOKE_GRANT, OTHER
    }

    enum Outcome {
        SUCCESS, DENIED, ERROR
    }

    record AuditEvent(
            String eventId,
            Instant eventTimeUtc,
            String keyId,
            String principal,
            Operation operation,
            Outcome outcome,
            String sourceEvidenceId
    ) {
        AuditEvent {
            Objects.requireNonNull(eventTimeUtc);
            Objects.requireNonNull(operation);
            Objects.requireNonNull(outcome);
            if (eventId == null || eventId.isBlank()
                    || keyId == null || keyId.isBlank()
                    || principal == null || principal.isBlank()
                    || sourceEvidenceId == null
                    || sourceEvidenceId.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing forensic event metadata");
            }
        }
    }

    static List<AuditEvent> timeline(
            List<AuditEvent> events
    ) {
        // Copy before sorting; original evidence remains untouched.
        List<AuditEvent> ordered = new ArrayList<>(events);
        ordered.sort(Comparator
                .comparing(AuditEvent::eventTimeUtc)
                .thenComparing(AuditEvent::eventId));
        return List.copyOf(ordered);
    }

    static boolean needsSecurityReview(AuditEvent event) {
        if (event.outcome() != Outcome.SUCCESS) {
            return false;
        }
        return Set.of(
                Operation.SIGN, Operation.DECRYPT,
                Operation.UNWRAP, Operation.EXPORT,
                Operation.UPDATE_KEY_POLICY
        ).contains(event.operation());
    }

    public static void main(String[] args) {
        List<AuditEvent> sample = List.of(
                new AuditEvent(
                        "ev-03",
                        Instant.parse("2026-11-20T01:30:00Z"),
                        "billing-kek-v3", "ir-operator",
                        Operation.REVOKE_GRANT,
                        Outcome.SUCCESS, "EV-002"),
                new AuditEvent(
                        "ev-01",
                        Instant.parse("2026-11-20T01:12:00Z"),
                        "billing-kek-v3", "analytics-prod",
                        Operation.UNWRAP,
                        Outcome.SUCCESS, "EV-001"),
                new AuditEvent(
                        "ev-02",
                        Instant.parse("2026-11-20T01:13:00Z"),
                        "billing-kek-v3", "analytics-prod",
                        Operation.UNWRAP,
                        Outcome.DENIED, "EV-001")
        );

        for (AuditEvent event : timeline(sample)) {
            String flag = needsSecurityReview(event)
                    ? "REVIEW_OUTPUT_AND_AUTHORIZATION"
                    : "NO_SUCCESSFUL_CRYPTO_ACTION_IN_THIS_EVENT";
            System.out.printf(
                    "%s | %s | %s | %s | %s%n",
                    event.eventTimeUtc(),
                    event.eventId(),
                    event.operation(),
                    event.outcome(),
                    flag);
        }
    }
}
~~~

Abbreviated sample output:

~~~text
2026-11-20T01:12:00Z | ev-01 | UNWRAP | SUCCESS | REVIEW_OUTPUT_AND_AUTHORIZATION
2026-11-20T01:13:00Z | ev-02 | UNWRAP | DENIED | NO_SUCCESSFUL_CRYPTO_ACTION_IN_THIS_EVENT
2026-11-20T01:30:00Z | ev-03 | REVOKE_GRANT | SUCCESS | NO_SUCCESSFUL_CRYPTO_ACTION_IN_THIS_EVENT
~~~

### 13.1. Trust Limitations of the Example

1. **The code accesses no real KMS, IAM, or incident files.** `AuditEvent` records must originate from **verified exports**, never unverified client-supplied JSON.
2. **Unwrap success** only prioritizes inspecting outputs/authorization; **it does not confirm raw KEK leakage**.
3. **A KMS Denied event** does not prove no successful operations happened at other sources or times.
4. Event ordering relies on **reported timestamps**, without compensating for clock drift or event-time ambiguity.
5. **Key IDs, principals, and event IDs** can still carry sensitive metadata needing access control in reports.
6. **Log sources can duplicate or drop events**; deduplicate by event ID only when actual uniqueness scope is known.
7. **`Outcome.ERROR`** may still trigger backend side effects depending on the API; check provider semantics rather than assuming ERROR means no state change.
8. **Chain-of-custody storage, hashing, access reviews, peer approvals, and signature verification** are omitted here.

### 13.2. Reproducibility

In practice, preserve the original evidence, record **parser version, query filters, and event coverage**, and work on metadata-reduced **working copies**. When reviewers re-run the same parser over preserved inputs, outputs should match; any divergence must be explained rather than editing originals to match a hypothesis.

## 14. Java 17: Creating a SHA-256 Integrity Record for Authorized Artifacts

This example computes an **artifact fingerprint**, not hashing a private key for probing or extraction. It assumes **the collector already holds an authorized artifact** with controlled storage.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ForensicArtifactDigest {
    private ForensicArtifactDigest() {}

    public static String sha256OfAuthorizedArtifact(
            InputStream approvedEvidenceStream
    ) throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];
        int n;
        while ((n = approvedEvidenceStream.read(buffer)) != -1) {
            if (n > 0) {
                digest.update(buffer, 0, n);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }
}
~~~

Notes:

- The function **opens no arbitrary files, exports no keys, and uploads no data**. Callers must obtain artifacts from approved sources.
- The hash must accompany **artifact identity, size, collector, collection time, access logs, and storage integrity**.
- Matching digests indicate **two byte streams match under SHA-256**, not that the source artifact itself is truthful.
- If an artifact holds raw secrets, **holding and accessing it remains highly sensitive**, even though the digest itself is not a plaintext key.
- Never print artifact payloads in logs, and never reuse hashes alone as independent origin proof without trust.

## 15. Correlation and Causal Inference: Subtle Pitfalls

Forensics goes beyond sorting log lines. **KMS audits, application traces, network telemetry, and storage events** have distinct semantics, lags, and duplicates. Bad joins lead to blaming the wrong tenant, wrong data, or wrong actor.

### 15.1. Establishing Evidenced Links

Suppose an application logs:

~~~text
traceId=trace-1001
principal=analytics-prod
recordId=invoice-42
tenantId=tenant-a
kekReference=billing-kek-v3
kmsRequestId=kms-2026-0123
result=UNWRAP_SUCCEEDED
~~~

And KMS audit records:

~~~text
eventId=kms-2026-0123
principal=analytics-prod
keyId=billing-kek-v3
operation=Unwrap
result=SUCCESS
~~~

When **`kmsRequestId`** is a genuine, verified provider/trace ID, correlation is far more reliable than nearest-timestamp joins. Still, a **client-supplied `tenantId`** does not prove record ownership; verify **data ownership from an independent source**.

### 15.2. Sources May Not Be Independent

Two logs emitted by the same compromised application **are not independent corroboration**. If an attacker can alter app logs, multiple matching lines can reflect one forged source. Prefer **provider-side audits, externally protected collectors, immutable event storage, or cross-system traces** per threat model.

### 15.3. Correlation Does Not Prove Intent

A KMS Decrypt and a database read occurring within the same minute **do not automatically prove data exfiltration**. It could be a legitimate backup job. Forensics should:

1. Verify identity, job schedule, change tickets, and expected service behavior.
2. Cross-check source event IDs and routing.
3. Distinguish policy-permitted accesses from **unauthorized business behavior even under IAM Allow**.
4. Record confidence rather than forcing every event into one attack narrative.

### 15.4. Missing Logs Do Not Mean No Event Occurred

Missing logs can stem from **sampling, outages, retention limits, unlogged APIs, deliberately disabled policies, or attacker tampering**. Reports should state the **coverage window** and **known gaps** ahead of every negative statement.

Appropriate phrasing: "No successful Unwrap events were found in the collected KMS audit records for account A, region B, from T1–T2; endpoint C lacks coverage before T1." Never write "nobody ever unwrapped the key" when evidence covers only part of the environment.

## 16. Containment and Remediation Must Leave Their Own Evidence

A major part of post-compromise forensics is proving defensive actions **actually took effect**.

### 16.1. Separate Completion Milestones

| Milestone | What Must Be Proven |
| --- | --- |
| **Containment complete** | Compromised principals/API paths blocked within scope |
| **Key replacement complete** | Fresh material generated in proper boundary and used for new operations |
| **Trust update complete** | Relying parties apply new keys/trust/revocation policies |
| **Data migration complete** | Required records rewrapped or re-encrypted per target plan |
| **Recovery validated** | Backups/DR restore valid data without resurrecting revoked grants |
| **Forensic review complete** | Timeline, scope, gaps, and confidence reviewed and approved |
| **Incident closure** | Residual risk, monitoring/notification duties, and owners accepted |

Never merge all of these into one `ROTATED` status. For example, `key-v2` may exist while another region's signer still uses `v1`, or production re-encrypted while backups still hold old ciphertexts/DEKs.

### 16.2. Priority Verifications

- **KMS/IAM negative test:** can the old principal still Sign/Unwrap/Decrypt?
- **Actual key usage:** are any new Sign/Wrap/Encrypt events firing under `key-v1` post-cutover?
- **Ciphertext readback:** does migrated data decrypt under the new key version and AAD?
- **Integrity:** did AEAD auth failures rise, or are metadata/ciphertexts mismatched?
- **JWKS/PKI trust:** do verifiers across regions/partners still accept keys revoked against policy?
- **DR:** does restoring an older snapshot resurrect revoked grants or trust?
- **Root-cause regression:** was the secret logger, CI export, or authz flaw fixed and tested?

**Negative tests must never pull raw private keys or production DEKs outside boundaries.** Use test keys with matching policies or approved denied API calls depending on boundaries and risk.

### 16.3. KMS/HSM Deletion Evidence

A key in **pending deletion** is not **destroyed**. An app record saying `status=DELETED` also fails to prove material was destroyed across replicas, backups, or partners.

Forensic reports should state **backend state, effective timestamp, provider operation reference, protected backup/DR scope, and residual copies**. If every copy cannot be verified, document the limit instead of claiming "the key no longer exists anywhere."

## 17. Backup/DR, Key Destruction, and Long-Term Forensics

### 17.1. Pre-Incident Backup Problem

Consider:

~~~text
T0  Backup holds wrappedDEK under KEK_v1 and old IAM grants
T1  Compromise involving KEK_v1 detected
T2  Production switches writers to KEK_v2
T3  Primary data rewrapped/re-encrypted
T4  Backup from T0 restored
~~~

If the system at T4 restores legacy grants, aliases, or truststores verbatim, revoked keys can become trusted again. Conversely, if **KEK_v1 was destroyed** while the backup still needs it for valid data, restoration can fail.

Therefore enforce **post-restore reconciliation**:

1. Reconcile **revocation epoch, key state, and IAM grants** against current authoritative policy.
2. Check which key versions are needed to read **encrypted data keys** inside snapshots.
3. Isolate a **read-only recovery environment** from production traffic per policy when needed.
4. If accessing an old key is unavoidable to migrate data, enforce narrow rights, approval, and auditing.
5. Never open service traffic before proving **revoked signers, old MAC keys, and stale trust anchors** are blocked per policy.

### 17.2. Retention and Legal Hold

When an incident triggers investigation, evidentiary data may require preservation under **legal hold/retention**. That differs from holding **raw private keys or MAC secrets** indefinitely in unprotected storage.

If required evidence contains key material, enforce **secure forensic storage, access control, logging, encryption, and disposal workflows once obligations end**. Never interpret legal hold to mean all IR staff can inspect every secret.

### 17.3. Historical Signatures and Crypto Agility

Destroying a private signing key does not stop **mathematical verification of older signatures** with the public key while message, signature, and algorithm remain available. Evaluating **historical trustworthiness** still depends on issuer, certificate chain, revocation status, trusted timestamps, and policy.

Long-term records may need format migration, verification-algorithm upkeep, and proper evidence preservation. **Never quietly re-sign an old document with a new key** and pass it off as the same original legal event.

### 17.4. Crypto-Erasure Has Boundaries

Destroying DEKs/KEKs can render data undecryptable within **organizationally controlled material and copies**, assuming no recovery path remains. Yet it cannot recall **raw keys, ciphertexts, or plaintext** an attacker already copied earlier.

Forensic closing statements must therefore record: **which backends stopped serving `key-v1`, which copies were demonstrably handled, and which copies outside control may still persist**.

## 18. Case Study: Investigating Suspected Key Compromise in a Multi-Tenant Payment Platform

Suppose a Java platform operates:

- **Billing API** encrypting tenant A/B invoices with AES-GCM DEKs.
- **KMS KEK-prod-v3** protecting wrapped DEKs, with workload-scoped IAM.
- **Analytics Service** allowed aggregate data only, prohibited from reading raw PII.
- **Receipt Signing Service** signing receipts with a non-exportable Ed25519 private key in an HSM.
- **JWKS/PKI** distributing public signing keys to verifiers.
- **SRE/Security/Data owners** managing incidents, backups, migration, and DR.

### 18.1. Detection

During off-hours, KMS logs **Unwrap success** from Analytics' principal with context linked to tenant A. Simultaneously, a SIEM alert flags the Analytics container calling an unexpected object store.

**Known:** Both KMS success operations and anomalous egress occurred across two sources. **Unknown:** Did the raw KEK leak? Were plaintext DEKs saved/exfiltrated? Did the data flow involve those exact records?

### 18.2. Containment

The IR commander revokes the Analytics principal, blocks abused data paths, and preserves KMS/IAM and object-store event references. The team neither requests KEK export to "test opening invoices" nor destroys `KEK-prod-v3` immediately.

### 18.3. Evidence Collection

| Evidence ID | Source | Finding | Gap |
| --- | --- | --- | --- |
| EV-001 | KMS audit | Unwrap success by keyId and principal | Unclear whether attacker saved plaintext DEKs |
| EV-002 | IAM policy history | New Unwrap grant issued prior to alert | Actual human actor behind role needs verification |
| EV-003 | Billing data access metadata | Several record references queried | Lacks plaintext; log sampling active |
| EV-004 | Network egress | Anomalous volume to unexpected endpoint | Payload contents unverified |
| EV-005 | Secret/log scanner | No raw KEK seen in checked logs | Not all dumps/backups covered yet |
| EV-006 | Post-containment KMS policy | Legacy grant revoked | Needs negative test and multi-region readback |

These records are **synthetic examples**, not real forensic results. Store them alongside integrity and collection metadata per workflow.

### 18.4. Reconstructing Potential Impact

1. From EV-001, list **successful KMS operations and request IDs**.
2. Cross-reference EV-003 to identify **records/tenants Analytics may have read**.
3. Cross-check EV-004 to evaluate egress paths without equating traffic volume with plaintext.
4. Query KEK → wrapped DEK → ciphertext inventory for the **potentially impacted set**.
5. Separate **observed records** in EV-003 from **additional accessible records** allowed by IAM/data rights.
6. Avoid concluding raw KEK exposure from KMS Unwrap success alone; verify provider capabilities/export history.
7. Build the timeline from before the unfamiliar grant until verified revocation, marking log gaps explicitly.

### 18.5. Remediation

- Fix **least-privilege grants** and business-level tenant/record authorization.
- Inspect DEKs possibly returned; evaluate **DEK replacement / payload re-encryption** per data risk.
- Without raw KEK leak evidence, KEK rotation may still proceed per risk policy, without calling it "confirmed raw KEK exposure."
- Verify Analytics no longer uses stale secrets/caches while legitimate services read authorized data normally.
- Reconcile backups/DR and all regions prior to retiring/destroying key material.

### 18.6. Responsible Conclusion Statement

One well-bounded phrasing:

> Confirmed successful KMS Unwrap operations by the Analytics principal outside approved workflows, and revoked its API access. A specific set of queried record references was observed alongside a broader potentially accessible dataset under existing grants. Insufficient evidence exists to confirm raw KEK export or wholesale plaintext exfiltration. Affected data remains under evaluation for re-encryption, with residual risk tracked in the incident record.

This is an **evidence-bound conclusion**, refusing to equate **not seeing a raw KEK copy** with **proof zero compromise occurred**.

## 19. Verification Matrix for Investigation and Remediation Completeness

Successful forensics checks **evidence quality** and **remediation effectiveness**. A successful Rotate or `decrypt(encrypt(x)) = x` check **is insufficient**.

### 19.1. Evidence and Timeline Checks

| Test Case | Expected Result |
| --- | --- |
| Evidence artifact modified by one byte | SHA-256 differs from original and integrity alert fires |
| Hash present without collector/source | Not accepted as proof of provenance |
| Two logs share an event ID across two accounts | Avoid erroneous dedupe if IDs are only account-unique |
| KMS log arrives later than application trace | Timeline uses event time + ingestion metadata |
| Host clock skews by 5 minutes | Report clock uncertainty; avoid over-asserting strict ordering |
| Retention missing first 48 hours | Report coverage gap instead of "zero activity" |
| Sign success with no raw-key export event | Report API Sign abuse, not automatic raw key leak |
| Plaintext DEK found in protected dump | Assess dump boundary and access; do not auto-confirm attacker read |
| Public JWKS swapped | Investigate trust source, issuer, clients, and caches |
| Single app log emitted by compromised workload | Require corroboration from independent sources |
| Secret attached inside evidence ticket | Security controls detect, restrict access, and remediate |
| Redacted working copy | Linked to original, method, and access log |

### 19.2. Post-Incident Key State and Data Checks

| Test Case | Expected Result |
| --- | --- |
| Revoked principal requests Unwrap | KMS/IAM denies; zero plaintext DEK returned |
| Unauthorized principal requests Sign | HSM/KMS denies; audit records event |
| Compromised key v1 still called by writer for Encrypt | Blocked by policy gate and alerted |
| Rewrap KEK-v1 to KEK-v2 | Wrapped DEK metadata accurate; does not claim DEK changed |
| Raw DEK-v1 leaked on data needing ongoing protection | Evaluate re-encrypt with DEK-v2, fresh nonces, valid AEAD |
| Migrate ciphertext with wrong AAD | Decryption fails without plaintext fallback |
| Migration races with writer | CAS/transaction prevents inconsistent writes |
| JWT signed with revoked signer | Verifier enforces issuer/trust revocation policy beyond signature math |
| Offline relying party un-updated | Tracked as unacknowledged and residual risk |
| HMAC key v1 leaked during planned overlap | Emergency cutover rejects v1 per policy |
| Pre-revocation backup restored | Reconciles IAM/grants/trust without reviving old signer |
| KEK still needed by backup before destroy | Pre-destruction gate blocks deletion |
| KMS outage mid-migration | Fails closed; never falls back to raw KEK/hardcoded key |
| Old key disabled in one region | Inspect other regions; do not report global containment |

### 19.3. Checking the Gap Between Operation and Consequence

A **KMS Unwrap success** test confirms the backend returned a plaintext DEK per API contract. It **does not prove** the caller wrote the DEK to disk or an outsider read it.

A **signature `Verify=true`** test does not prove business-owner approval. A **successful JWKS v2 fetch** does not prove every client forgot v1. Test **authorization, acceptance, data access, and cache/revocation propagation** at their true layers.

## 20. Anti-Patterns: Forensic Mistakes That Worsen Incidents

| Mistake | Why Wrong | Replace With |
| --- | --- | --- |
| **Putting raw DEKs/private keys in incident tickets** | Duplicates secrets outside boundary, widening access | Key references, artifact IDs, protected forensic vault |
| **Dumping full RAM onto shared storage** | Exposes tokens, secrets, PII | Approved collection methods, minimal scope, encrypted custody |
| **Calling `ExportKey` to test if key leaked** | Creates a new key-exposure path | Metadata/provenance/policy evidence and controlled negative tests |
| **Bulk KMS Decrypt on prod data to "test"** | Generates plaintext and noisy audit logs | Authorized readback samples and evidence review |
| **Deleting logs immediately because they hold secrets** | Destroys evidence and timeline | Restrict access, preserve per policy, then remediate |
| **Leaving malicious workloads live indefinitely to gather logs** | Continues leakage or forged signing | IR balances preservation with time-boxed containment |
| **Hashing an artifact and calling it authentic** | Hashing lacks independent source authentication | Provenance, custody, trusted collection/signatures |
| **Reporting "no exfiltration" due to low egress volume** | A raw DEK is only tens of bytes | Analyze capabilities, data paths, and log gaps |
| **Reporting raw KEK leak from Unwrap success** | API misuse does not prove material export | Separate DEK outputs, raw KEK, and grant abuse |
| **Inferring historical keys from current alias** | Aliases mutate; key versions differ | Historical key mappings / material versions |
| **Trusting client `tenantId` in audit logs** | Callers can spoof tenant fields | Ownership/authorization from independent sources |
| **Treating all `Verify=true` signatures as legitimate** | Signature ignores business semantics/trust state | Issuer/purpose/claims/revocation and authorization |
| **Extrapolating one region's conclusion globally** | Replication, logging, and grants differ | Scope coverage per account/region/provider |
| **Mixing event time and ingestion time** | Corrupted timeline order | UTC normalization, clock skew, lag, source timestamp metadata |
| **Deduplicating by key name instead of ID/version** | Merges distinct materials or tenants | Stable identifiers + key inventory |
| **Claiming rewrap replaced a raw DEK** | DEK bytes remain identical | Re-encrypt data when raw DEK leaked |
| **Destroying KEK before checking backups** | Unrecoverable historical ciphertexts | Dependency/retention/DR checks |
| **Revoking KMS grants and ignoring exported secrets** | Raw keys persist outside control plane | Rotation, data/trust impact, residual risk |
| **Trusting only a "resolved" dashboard** | Fails to prove key use/trust actually shifted | Readbacks, negative tests, consumer acks, telemetry |
| **Omitting uncertainty and alternative hypotheses** | Report looks certain without backing | Confidence levels, gaps, peer-reviewed conclusions |
| **Copying sensitive logs into external tools** | Spreads sensitive data outside policy | Approved forensic workbench with access auditing |

## 21. Post-Compromise Forensic Report Template

A concise report can follow this structure, attaching **evidence IDs** and appropriate certainty levels to every claim:

~~~text
CASE ID:
KEYS / KEY VERSIONS / PURPOSES:
OWNER / ENVIRONMENT / TENANT SCOPE:

1. Executive finding
   - Confirmed facts:
   - Probable / possible impacts:
   - Unknown and evidence gaps:

2. Incident timeline
   - Earliest observed suspicious event:
   - First known unauthorized operation:
   - Detection time:
   - Containment effective time:
   - Rotation / re-encryption / trust update times:

3. Evidence register
   - Evidence IDs, sources, collector, UTC collection time:
   - Integrity hashes and custody:
   - Known gaps / retention / sampling / clock skew:

4. Key and asset dependency map
   - Key/KEK/DEK versions and provider behavior:
   - Ciphertexts, signatures, public verifiers, partners:
   - Backups/DR and old versions:

5. Technical analysis
   - Raw material exposure vs key API abuse vs trust tampering:
   - Observed activity vs theoretical capability:
   - Alternative explanations and confidence:

6. Containment and remediation evidence
   - Revocation/IAM/KMS state:
   - Key replacement and migration:
   - Consumer trust updates:
   - Negative tests, readback, restore tests:

7. Residual risk
   - Data/key copies outside control:
   - Partners/regions without acknowledgements:
   - Evidence limitations and follow-up:

8. Decisions and approvals
   - Incident commander / key owner / data owner / approvers:
   - Closure criteria, policy versions, audit references:
~~~

### 21.1. Distinguishing Observed vs Potential Scope

Example phrasing:

> **Observed:** 12 record references had successful KMS Unwrap operations correlated via provider event IDs. **Potential:** The principal could access additional tenant A records under its grants and application roles during T1–T2. **Not established:** Insufficient evidence confirms raw KEK export or full plaintext exfiltration.

Such phrasing is far more accurate than "lost 12 records" when actual evidence only proves 12 **Unwrap operations**. Separate key operations, business data reads, and final recipients.

### 21.2. Conclusions Must State Scope and Timeframe

Never write "no malicious signing activity" after inspecting one HSM region for one hour. Write **"none detected across inspected audit sources from T1 to T2 in region X,"** followed by missing coverage.

Never equate **root cause corrected** with **historical exposure remediated**. Key replacement limits future harm; already-exposed data/signatures may still demand business remediation or notifications per policy and law.

## 22. Post-Compromise Forensic Checklist

Before closing an investigation, verify:

1. **Case ownership:** Incident commander, key owner, data owner, IR, and approvers assigned?
2. **Key identity:** Exact key ID, material version, alias history, algorithm, and purpose confirmed?
3. **Classification:** Separated raw key exposure, API misuse, IAM abuse, trust substitution, and crypto misuse?
4. **Confidence:** Each conclusion tagged confirmed/probable/possible/unknown with evidence references?
5. **Timeline:** UTC times, ingestion times, collection times, clock skew, and gaps documented?
6. **Chain of custody:** Collector, acquisition method, artifact hashes, transfer/access logs recorded?
7. **Original preservation:** Originals protected; analysis done on managed working copies?
8. **Secret minimization:** Zero raw keys/tokens/PII placed into tickets, reports, or new logs?
9. **KMS coverage:** Checked all operation types, key versions, accounts/regions, and audit retention?
10. **IAM history:** Pre-, during-, and post-incident grant/policy/session states collected?
11. **Application correlation:** Where do KMS events join to verified records/tenants/principals?
12. **DEK/KEK graph:** Wrapped DEKs, ciphertexts, and key dependencies mapped?
13. **Signing scope:** Public key consumers, signed objects, token sessions, and trusted timestamps checked where needed?
14. **HMAC scope:** All shared-secret holders and anti-replay states identified?
15. **Trust sources:** Checked JWKS/PKI/truststore edits, certificate statuses, and caches?
16. **RNG/nonces:** Checked entropy/nonce reuse if indicators point to primitive failure?
17. **Observed vs potential:** Separated observed activity from theoretical access reach?
18. **Exfiltration uncertainty:** Network/storage coverage and conclusion limits stated?
19. **Alternative explanations:** Checked rotation jobs, backups, migrations, or benign tasks?
20. **Containment:** Evidence confirms compromised principals/grants/operations blocked?
21. **Key replacement:** Fresh material generated inside trusted boundary with right purpose/algorithm?
22. **Data remediation:** When raw DEK leaked, evaluated re-encryption rather than rewrap alone?
23. **Record integrity:** Migration verified AEAD tags/AAD, revisions, and concurrency?
24. **Public trust propagation:** Clients/verifiers/partners updated or tracked as residual risk?
25. **Old-key usage:** Checked for post-cutover old Sign/Encrypt/Wrap?
26. **Backup/DR:** Restore neither resurrects revoked grants/trust nor breaks valid data recovery?
27. **Legal hold/retention:** Evidence handling and key-destruction approvals completed?
28. **Negative tests:** Tested KMS AccessDenied, wrong tenant, wrong AAD, revoked key, and stale cache?
29. **Root cause:** Fixed underlying IAM, logging, CI, trust distribution, or nonce-allocator flaws?
30. **Final report:** Contains evidence register, timeline, scope, confidence, and root-cause analysis?
31. **Residual risk:** Out-of-control key/data copies and unknowns documented?
32. **Review/closure:** Owners signed off with follow-ups and explicit claim boundaries?

## 23. Remember

- **Post-compromise forensics is evidence investigation**, not merely rotating or revoking a key.
- You must **distinguish raw key material leakage, KMS/HSM API misuse, credential compromise, and public-trust substitution**; each has different attack paths, evidentiary bars, and remediations.
- **Evidence needs provenance, integrity, chain of custody, UTC timelines, and access limits.** Hashes detect edits without proving origin or log truthfulness.
- **Never collect raw secrets if metadata suffices**; a heap dump, audit extract, or ticket holding plaintext DEKs can become a fresh data breach.
- **KMS Unwrap/Sign success only proves the operation within log coverage**, not that a raw KEK/private key left the HSM or plaintext was exfiltrated.
- **DEK/KEK compromise must follow the dependency graph:** KEK → wrapped DEKs → ciphertexts → tenants/backups. Rewrap does not fix raw DEK leakage.
- **A mathematically valid signature does not justify trusting a transaction**, especially when the private signer or JWKS trust was compromised. Verify issuer/purpose/authorization and appropriate time evidence.
- **Timelines separate event, ingestion, collection, and effective times.** Absent logs are not proof against attack activity.
- **Containment, key replacement, data remediation, trust propagation, and recovery validation are distinct milestones**; never collapse them into `"ROTATED"`.
- **Backups/DR may retain legacy ciphertexts or IAM/trust.** Restores must reconcile against current revocation policy, while destruction must not erase needed data.
- **Reports must separate confirmed, probable, possible, unknown, and residual risk**, backing every claim with evidence references.

When conducting **Post-Compromise Forensics**, ask three core questions: **"What did we actually observe, and how trustworthy is the evidence?", "Which keys, usage rights, and datasets could be impacted beyond what is visible?", and "Which tests and records prove containment, recovery, and residual risk boundaries?"** Only by answering them via **key inventory, KMS/HSM audits, IAM, chain of custody, timelines, dependency maps, and independent verification** can an organization resolve key incidents credibly without creating additional risk.
