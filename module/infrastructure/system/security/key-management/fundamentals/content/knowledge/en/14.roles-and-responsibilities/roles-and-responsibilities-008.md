# Auditor responsibility

## 1. What is auditor responsibility?

**Auditor responsibility** in cryptographic key management is the duty to perform an **independent evaluation**, grounded in criteria and verifiable evidence, confirming that the organization has designed and operates key-protection controls aligned with security goals, policies, and applicable obligations.

An auditor does not merely ask "does the system use AES-256?" but must simultaneously examine:

- **Who creates keys**, using which randomness/algorithm mechanism, and under whose approval?
- **Who holds or can use private keys/DEKs/KEKs**, under which IAM permissions and purposes?
- **How keys are used**: Encrypt/Decrypt, Wrap/Unwrap, Sign/Verify, GenerateMac/VerifyMac, Encapsulate/Decapsulate?
- **Is the lifecycle properly executed**: activation, cryptoperiod, rotation, stopping new issuance, revocation, destruction?
- **Can historical data still be decrypted/verified** when key versions change or are destroyed?
- **Which records prove events occurred**: KMS/HSM operation logs, key registries, approvals, policies, alerts, restore test results, incident events?
- **What are the conclusion's limitations**: were operations fully logged, do copies exist outside KMS, are there out-of-band access paths?

The auditor must assess both **control design** (*design effectiveness*) and **whether controls actually operated throughout the review period** (*operating effectiveness*), rather than relying solely on a point-in-time configuration snapshot.

This lesson belongs to the **Roles and responsibilities** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. Scope spans the full key lifecycle from **generation, provisioning, storage, usage, and rotation through revocation and destruction**, alongside symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish **auditor**, **security owner**, **key custodian**, **key user**, **system owner**, and **incident responder**.
2. Design **scope, criteria, and an evidence matrix** for a key management audit.
3. Read and reconcile **key inventories, key policies, IAM grants, key usage/audit logs, and ciphertext dependencies**.
4. Identify required evidence for **key generation, distribution, storage, use, rotation, revocation, and destruction**.
5. Detect **separation-of-duties violations**, unowned keys, overly broad Decrypt/Sign permissions, unmanaged secret copies, and missing logs.
6. Evaluate the difference between **non-exportable keys** and **API permissions to use keys**.
7. Verify **integrity, completeness, provenance, timing, and reproducibility** of audit evidence.
8. Author findings containing condition, impact, evidence, owner, remediation, and closure verification steps.
9. Practice with a Java 17 example, illustrative SQL queries, case studies, and checklists.

## 2. What are an auditor's responsibilities—and what are they not?

A critical boundary: **auditing is an assurance/evaluation activity; operating keys is the responsibility of owners and authorized personnel.**

| Area | Auditor is responsible for | Should not take on |
| --- | --- | --- |
| **Defining assessment scope** | Identifying systems, keys, review periods, criteria, and required evidence | Unilaterally changing business requirements or key policies without approval |
| **Testing controls** | Reconciling policies, configs, logs, approvals, dependencies, and actual operations | Modifying IAM grants or disabling KMS just to "test" |
| **Verifying evidence** | Checking completeness, provenance, consistency, and timestamps | Demanding export of private keys or plaintext DEKs to inspect visually |
| **Evaluating independence** | Verifying key creators/approvers/users/destroyers have proper duty separation | Serving as approver and executor of the operations being audited |
| **Reporting** | Documenting findings, root causes, risks, confidence levels, and scope limits | Declaring absolute safety when evidence is incomplete |
| **Tracking remediation** | Verifying remediation evidence and retesting operations | Implementing patches directly and self-signing off without independent checks |
| **Incident support** | Reconciling logs, approvals, and investigative evidence when assigned | Unilaterally executing emergency key destruction without separate role/authorization |

**Reading audit events does not imply Decrypt permission; reading public keys does not imply Sign permission.** Auditors should normally hold **read-only access to metadata, configurations, policies, and protected logs**, without touching secret key material.

### 2.1. Three lines of responsibility

Governance models typically distinguish:

- **Operational line:** service owners, key administrators, key custodians, KMS/HSM operators, and application teams directly executing controls.
- **Risk/policy oversight line:** security governance, compliance, or risk functions setting requirements, reviewing exceptions, and overseeing operations.
- **Independent assurance line:** internal/external auditors testing with evidence, raising findings, and tracking responses.

This is a **conceptual governance model**, not a rigid org chart imposed on every company. What matters is that **auditors do not independently certify work they personally built and approved** without independent assurance.

### 2.2. Independent yet technically fluent

An auditor need not write cryptographic implementations, yet must understand enough to spot technical discrepancies:

- `AES/GCM/NoPadding` does not automatically guarantee nonce uniqueness.
- HMAC is a shared-secret MAC, **not an asymmetric signature with a public verification key**.
- Deleting an alias does not equal deleting key material.
- Seeing `KMS Encrypt success` does not prove the caller holds business authorization for the underlying data.
- A non-exportable signing private key inside an HSM can still be abused via `Sign` permissions.
- Rotating to v4 does not automatically rewrap older wrapped DEKs to v4.
- `Decrypt` denied may stem from IAM, Disabled state, or missing keys; it does not prove Destroyed.

## 3. Roles and responsibilities matrix (RACI)

**RACI** describes who is **Responsible** (executes), **Accountable** (owns ultimate decision), **Consulted** (provides input), and **Informed** (is notified).

An organization may adapt the following illustrative table to its scale and policies:

| Activity | Key custodian / admin | Service/data owner | Security governance | Auditor |
| --- | --- | --- | --- | --- |
| Propose algorithm and key purpose | R | A/C | C | I |
| Approve key creation and usage rights | R | A | C | I |
| Generate and safeguard material in KMS/HSM | R | A | C | I |
| Grant or modify IAM grants | R | A | C | I / post-review |
| Use Encrypt/Decrypt/Sign via workloads | R (infra) | A/R (business) | I | I / inspect |
| Rotation and key version migration | R | A | C | I / inspect |
| Assess retention/backups before destroy | R (technical) | A | C | I / inspect |
| Approve and execute destroy | R | A/C | C/A per policy | I / independent check |
| Collect audit evidence | R (provide source) | C | C | R (evaluate) |
| Audit conclusions/findings | C | C | C | **A/R** |
| Remediate findings | R | A | C | I / re-verify |

**Note:** This table is an organizational example only; real policies must designate **one clear Accountable owner** per activity and approval workflow. Never assume an auditor has authority to generate, provision, or destroy keys simply because they are "accountable for the audit."

### 3.1. Separation of duties to inspect

Typical permission conflicts:

1. The person requesting key destruction also self-approves and invokes the destructive API.
2. A service account holds both `Sign` permission and authority to alter signing key/JWKS trust policies.
3. An IAM admin grants `Decrypt` to themselves and accesses all ciphertexts.
4. An audit logging operator can disable logging, alter logs, and close their own findings.
5. Break-glass privileges lack approvers, deadlines, and post-incident review.

Auditors inspect **actual effective permissions** rather than just role descriptions. If two differently named accounts are controlled by one person, having "two approval IDs" fails dual control.

## 4. Risk-based audit scoping

An audit engagement must clearly define **targets, review period, criteria, evidence sources, and limitations** upfront.

### 4.1. Objects potentially in scope

- **Cloud KMS / HSM:** key resources, key versions, policies, IAM, event logs, backups, replicas.
- **Applications and microservices:** workload identities, crypto SDKs, local key caches, service-to-key bindings.
- **Secret managers / Java KeyStores:** password peppers, MAC secrets, exported private keys if any.
- **PKI / certificate stores:** key usage, certificate lifecycles, roots/intermediates, revoked trust.
- **Encryption envelopes:** key ID/version metadata, wrapped DEKs, AES-GCM nonces/tags/AAD.
- **Key establishment:** ECDH/KEM keypairs, decapsulation access, long-term key dependencies.
- **CI/CD and build/deployment:** key provisioning mechanisms, service accounts, emergency rights, logging.
- **Backup/DR and archival:** recoverability of data within retention, key replicas/copies.
- **Partner integrations:** public key distribution, webhook HMACs, API secrets, rotation.
- **Organizational processes:** approvals, exceptions, incident response, destruction policies, periodic reviews.

### 4.2. Grounding criteria in authoritative sources

Criteria should derive from **approved internal policies**, contractual/legal obligations, applicable standards or control frameworks, and **actual provider contracts/APIs**.

Technical references may include **NIST SP 800-57** for key management, **NIST SP 800-53** for security controls, **NIST SP 800-88** for media sanitization, or applicable industry standards. However, auditors must specify **the exact versions and clauses** in force during the period rather than assuming every organization must follow the exact same standard.

Example internal criterion:

```yaml
controlId: KM-ACCESS-04
policyVersion: key-governance-2026-v3
objective: "Only approved services hold Decrypt/Unwrap permissions"
scope: "production invoice KEKs"
requiredEvidence:
  - trusted-key-inventory-snapshot
  - IAM-actual-grants
  - approved-service-bindings
  - KMS-usage-audit
testingPeriod: "2026-10-01/2026-10-31"
```

This is an **illustrative schema**, not a formal control standard code.

### 4.3. Prioritization

A risk-based triage model:

| Factor | Question | Prioritize when |
| --- | --- | --- |
| **Key type** | Is it a root/CA key, signing key, KEK, DEK, or MAC secret? | Wide blast radius or high-tier trust |
| **Data** | How sensitive is the encrypted data and how long is it retained? | PII, financial transactions, long-retention records |
| **Exportability** | Can the private key/secret be extracted from KMS/HSM? | Exportable or copies ever existed outside protection boundaries |
| **Permissions** | Who can `Decrypt`/`Sign`/`Destroy`? | Shared identities, broad admin grants, unapproved access |
| **Incident history** | Are there signs of compromise, audit gaps, or open exceptions? | Incidents with unresolved scope |
| **Changes** | Were there recent rotations, migrations, or KMS replacements? | Multiple versions, legacy consumers, untested backups |
| **Integrations** | Are there external signers/verifiers or crypto brokers? | Missing attribution and unclear trust boundaries |

Document **sampling rationale** and conclusion limits. A small convenience sample cannot represent the highest-risk keys without justification.

## 5. Auditing the key lifecycle: what evidence is required at each phase?

A strong audit examines **actual lifecycle behavior**, not just a checklist of "does a document exist."

| Phase | Audit question | Appropriate evidence |
| --- | --- | --- |
| **Generate / Create** | Was the key generated via approved CSPRNG/KMS/HSM? Do algorithm, key size, and purpose match policy? | Provider key spec/origin, provisioning record, approval, build/config |
| **Register / Inventory** | Are key ID/version, owner, environment, consumers, and classification complete? | Key registry snapshot, CMDB, provider Describe, tagging |
| **Provision / Distribute** | Were public keys/secrets/key refs delivered properly; are exports controlled? | IAM grants, certificate/JWKS registry, distribution tickets, custody evidence |
| **Store / Protect** | Are private keys/KEKs protected by HSM/KMS, export policies, and proper backups? | HSM/KMS configs, key attributes, secret-store metadata, access reviews |
| **Use** | Are operations, key purposes, tenants, nonces/KDF/AAD, and data rights enforced? | Crypto usage logs, app design/config, integration tests, code review evidence |
| **Rotate** | Did keys rotate within cryptoperiod, new v for new use, old v retained for read/verify? | Rotation tickets, key versions, usage trends, cutover/restore tests |
| **Retire / Revoke** | Was new use blocked and verifiers/trust/consumers updated on time? | IAM changes, key states, JWKS/certificate status, client rollouts |
| **Destroy / Zeroize** | Were dependencies, retention, backups, exports, approvals, and final state verified? | Inventory, restore evidence, dual approvals, provider operations & attestation |
| **Incident / Recovery** | On compromise, how were detection, containment, data scope, and key copies handled? | Incident timeline, revoked grants, key actions, audit correlation, postmortem |

### 5.1. Control design vs. operating effectiveness

- **Design effectiveness:** policy mandates two independent approvers for KEK destruction; IAM prevents one person from bypassing it.
- **Operating effectiveness:** inspect a **sample of actual destruction requests** in the period: did two distinct identities approve, matching the exact resource/version, recorded prior to execution, and confirmed by provider state?

A neat workflow diagram in documentation **does not prove real executions complied**. Conversely, missing log events do not prove nothing happened if logging coverage wasn't verified.

### 5.2. Never "test" destruction on a production key

Auditors must never invoke destructive APIs on live keys to see what happens. API behavior can be evidenced via:

- Provider contracts/describe outputs and historical event logs.
- **Test keys** in an authorized environment, executed by ops while the auditor observes.
- Change tickets, before/after key states, and audit operation IDs.
- Restore test evidence using test data or approved datasets.

For irreversible actions, **auditors prioritize observation and evidence reconciliation**, never destroying assets protecting live data.

## 6. Inspecting key inventory and key-consuming services

Key inventory underpins establishing **complete population** and **dependency paths**.

A minimum record should show:

| Metadata | Why does the auditor need it? |
| --- | --- |
| `keyId` and `version` | Avoid confusing a current alias with historical ciphertexts/DEKs |
| `keyType`, `algorithm`, `parameters` | Assess suitability of algorithms and purposes |
| `origin`, `exportability`, `provider` | Evaluate custody, external copies, and KMS/HSM boundaries |
| `purpose`, `allowedOperations` | Detect key misuse and broad `Sign`/`Decrypt` rights |
| `owner`, `serviceConsumers`, `principalIds` | Assign accountability and audit effective IAM |
| `environment`, `tenantScope`, `region` | Spot staging/prod mixing or cross-tenant access |
| `state`, `rotationAt`, `cryptoperiod` | Review new-use vs. legacy-read states |
| `lastObservedAt`, `auditRefs` | Reconcile declarations against KMS events |
| `dataDependencies`, `backupRefs` | Govern retirement, revocation, destruction, and DR |

**Never place raw key material into inventory just so auditors can reconcile.** When keys are non-exportable, inability to read the private key is a security feature, not an audit gap.

### 6.1. States to distinguish

```mermaid
flowchart LR
    D["Declared: stated by service owner"] --> C["Configured: current IAM/key policy"]
    C --> O["Observed: usage seen in audits/logs"]
    O --> P["Protected data: ciphertext/backup dependencies"]
    D -.-> R["Reconciliation/findings"]
    C -.-> R
    O -.-> R
    P -.-> R
```

Example:

- Owner declares `invoice-writer only Wraps DEKs`.
- Actual IAM grants `Encrypt + Decrypt`.
- KMS audit logs show `Decrypt` from the writer's principal.
- Ciphertext inventory shows DEK v3 in backups.

This is a **mismatch requiring investigation**, not an excuse to edit the declaration table to say "writer has Decrypt" and mark it compliant.

### 6.2. A service may access KMS indirectly

Suppose `payment-api` calls `crypto-broker`, which calls KMS. KMS audits may show only the broker's principal.

```mermaid
sequenceDiagram
    participant A as payment-api
    participant B as crypto-broker
    participant K as KMS
    participant L as Audit store
    A->>B: Authenticated Decrypt request
    B->>B: Check service, tenant, object, and purpose
    B->>K: Decrypt using broker principal
    K-->>B: Result or error
    B-->>A: Return only authorized data
    B->>L: Authenticated caller + key/version + operation
    K->>L: Broker principal + KMS operation ID
```

The auditor must be able to link **caller → broker → KMS → resource**, without viewing raw DEKs or plaintext. If the broker only logs a service name from an unauthenticated header, attribution **is untrustworthy**.

## 7. Audit evidence: sufficient, authentic, and intact?

Not all log entries carry equal evidentiary value. Every evaluation must weigh:

1. **Relevance:** does the evidence address the exact control objective?
2. **Authenticity/provenance:** does it come from authoritative APIs and trusted audit systems, or unverified screenshots?
3. **Completeness:** does it cover all accounts, regions, clusters, key versions, service identities, and the full audit window?
4. **Integrity:** could records be altered/deleted undetected, or can KMS admins modify the audit store?
5. **Timeliness:** was data extracted with accurate timestamps, clocks, and policy versions?
6. **Reproducibility:** can another auditor repeat the reconciliation without knowing secrets?
7. **Confidentiality:** do records accidentally include raw tokens, keys, DEKs, plaintext, or PII?
8. **Limitations:** if log gaps, unsupported provider events, or unseen external keys exist, are conclusions bounded accordingly?

### 7.1. Evidence sources and limitations

| Source | Helps prove | Does not prove by itself |
| --- | --- | --- |
| **KMS/HSM Describe/List** | Key state, spec, origin, some policies/metadata | Absence of external exports or that all local decrypts were logged |
| **IAM/key policies** | Permissions available at the provider | That a service actually used the key or holds business data authorization |
| **KMS operation logs** | Which actor called which API, key ref, outcome | All secret uses if secrets were exported/cached inside applications |
| **Application traces** | Business caller, object context, correlation ID | Accuracy if caller ID came from unauthenticated headers |
| **Key inventory** | Declared owner, version, purpose, dependencies | Absence of orphan keys or complete metadata accuracy |
| **Backup/restore evidence** | Tested snapshot recovered cleanly | That every snapshot/region is guaranteed recoverable |
| **Code/config review** | Algorithm and key-handling logic in reviewed code | That running production binaries match repository code |
| **Approvals/tickets** | A decision/approval was recorded | That approvers were truly independent or inputs accurate unless verified |
| **Provider attestation/report** | Provider-declared scope and contractual controls | That exports/copies/consumers outside provider boundaries are controlled |

### 7.2. Verify completeness, not just immutability

Even when logs are stored immutably (*immutable/append-only*), the auditor must verify whether **every required event actually reached storage**.

Example of a flawed chain:

```text
KMS executes 10,000 Decrypts
  -> only 8,000 events pass through collector
  -> 8,000 events are stored immutably
Wrong conclusion: "logs cannot be altered so coverage is 100%"
```

A reconciliation should compare:

- KMS or API gateway metrics/counters against verifiable operation events.
- IAM grants against principals actually observed in audits.
- Crypto-broker records against KMS operation IDs.
- Key/region/account lists against configured log collectors.
- **Gap windows**, ingestion lag, dropped events, retries, or expired retention.

**Incomplete** evidence must generate a finding or **scope limitation**, never be elevated into proof of zero risk.

### 7.3. Log integrity and chain of custody

A sound collection pipeline may use:

- **Write-only or append-only log storage** administered separately from key admins.
- **Digests and signatures/attestation** over log batches or checkpoints to detect post-seal tampering.
- **Object versioning, retention locks**, or policy-mandated immutable retention.
- **Synchronized time sources** and explicit timezone timestamps (e.g., UTC), checking clock skew.
- **Chain of custody:** who exported the record, when, by which command/API, hash, storage location, and access controls.
- **Environment segregation:** production/staging, regions, accounts, and tenants.
- **Restricted delete/edit rights**, with alerts if audit configurations change.

Hashing a log file **after it has been altered** does not restore authenticity. Hashes/digital signatures must tie to trusted sources, timestamps, protective workflows, and verifiable reconciliation.

### 7.4. Timing and asynchronous events

A KMS request may succeed at time T while the audit event is ingested minutes later, or events from multiple sources may arrive out of order. Auditors should:

- Distinguish **event time** from **ingestion time**.
- Use **correlation IDs / operation IDs** to stitch chains together.
- Account for eventual consistency and retention windows.
- Never infer absence from querying too narrow a window.
- Preserve timestamps alongside the policy/approval version active at execution time.

When auditing destructive actions, **`ScheduleDelete` at time T is not proof of `Destroyed` at time T.** Verify the final state per provider contract.

## 8. Protecting confidentiality during the audit process

An audit can accidentally create a **second secret store** if private keys, tokens, or plaintext are pasted into reports.

### 8.1. Data minimization principle

Auditors normally need only:

- Key ID/version, key class, algorithm, origin, state, provider reference.
- Service/principal, operation, policy decision, approval references.
- Timestamp, correlation ID, event outcome, environment metadata.
- Fingerprints/public key references when verifying trust.
- Aggregated test/recovery evidence, never plaintext DEKs.

**Never collect** raw private keys, KEKs/DEKs, shared secrets, passwords/peppers, OAuth bearer tokens, session cookies, ciphertexts carrying unnecessary PII, or full decrypted payloads simply because "audit wants to see it."

### 8.2. When decryption capability must be proven

An auditor may request:

1. Authorized operations staff select a **test object** or approved dataset.
2. The system uses the right key reference/version via KMS/HSM.
3. Operators execute decrypt/restore; **never send secrets to the auditor**.
4. The auditor inspects integrity verification results, authorized business hashes/aggregates, and event logs.
5. Evidence is stored confirming the restore drill succeeded.

**Never demand private key export or printing DEKs to stdout** to prove a key exists. If limited sensitive data inspection is strictly unavoidable, use a separate protected procedure with justification and tight time bounds.

### 8.3. Access to audit data is itself privileged

Key IDs, service-to-key mappings, and operation patterns can reveal critical systems or customer details. Auditors should hold **read-only, time-bound, scoped** access, with logging on audit-store reads themselves.

Never grant `KMS Decrypt`/`Sign`/`Destroy` to an auditor account because "it makes testing easier." That **violates separation of duties** and widens the attack surface.

## 9. Auditing KMS/HSM and IAM

KMS/HSM reduces private-key export risk, yet does not solve governance automatically.

### 9.1. IAM controls to evaluate

| Control | Question | Anomaly indicators |
| --- | --- | --- |
| **Least privilege** | Which principals hold `Decrypt`, `Sign`, `Unwrap`, `Destroy`? | Shared wildcard grants across all production keys |
| **Purpose binding** | Is a signing key allowed for decrypt/unwrap? | Unapproved mixed operations |
| **Environment isolation** | Can staging access production keys? | Unexplained cross-account grants |
| **Tenant isolation** | Can keys/contexts be used across tenants? | Clients freely choosing key IDs |
| **Separation of duties** | Can grant admins self-approve and use keys? | Self-approval, admin bypasses |
| **Privileged access** | Does break-glass enforce expiry, post-review, MFA? | Standing permanent emergency access |
| **Revocation** | When services retire or staff leave, are grants revoked? | Orphaned principals |
| **Audit disable** | Who can turn off/alter logging or delete evidence? | Key admins administering logs unmonitored |
| **Exportability** | Are non-exportable/private-key export policies enforced? | Unexplained private key exports |

### 9.2. "Non-exportable" does not mean "unabusable"

If a signing private key sits non-exportably inside an HSM, an account holding `Sign` permission can still ask the HSM to sign a malicious message. Likewise, KMS `Decrypt` permission may return plaintext DEKs to a service if the API/protocol permits.

Auditors must examine all four boundaries:

- **Material boundary:** can key material be exported/imported?
- **Operation boundary:** who can invoke cryptographic APIs?
- **Data boundary:** which objects/tenants may the service process?
- **Operational boundary:** who can change IAM, states, rotation, logs, or backups?

An HSM message saying "private key is non-exportable" **is insufficient** to conclude all signing/decryption flows are authorized.

### 9.3. Broker access and confused deputy

If multiple services share a `crypto-broker`, IAM may let the broker `Decrypt` many keys. Auditors must verify the broker:

1. Authenticates callers via trusted identities.
2. Binds callers to **key/resource/tenant/purpose**.
3. Blocks one service from decrypting another tenant's ciphertexts.
4. Audits both **upstream principal** and **KMS principal**.
5. Never returns raw keys or out-of-scope plaintext.
6. Never trusts unauthenticated caller headers like `X-Service-Name`.

## 10. Cryptographic scenarios auditors must understand

### 10.1. AES-GCM and nonce management

Checking key algorithms and configs alone is insufficient. Under AES-GCM, **nonces must never repeat under the same key**; reuse can destroy both confidentiality and integrity.

Auditors usually need not analyze secret ciphertexts themselves, but should inspect:

- Nonce/IV generation design, usage bounds, and monitoring.
- Key rotation policies for high-volume and long-lived keys.
- Test coverage for nonce-reuse prevention and AAD binding.
- Explicit use of `AES/GCM/NoPadding` or approved suites rather than provider defaults.

### 10.2. Envelope encryption: DEK, KEK, and backups

In envelope encryption:

```mermaid
flowchart LR
    A["Plaintext"] --> E["AEAD encrypt with DEK"]
    D["Random DEK"] --> E
    E --> C["Ciphertext + nonce/tag"]
    K["KEK v3 in KMS"] --> W["Wrap DEK"]
    D --> W
    W --> WD["Wrapped DEK + KEK version"]
    WD --> B["Backup/restore dependency"]
    C --> B
```

Auditors must verify:

- DEKs are CSPRNG-generated and never persisted/logged in plaintext indefinitely.
- KEK access is limited to principals requiring `Wrap` or `Unwrap`.
- Ciphertexts store **accurate version, nonce, tag, and AAD schema** per format.
- Before destroying KEK v3, all retained wrapped DEKs and backups are addressed.
- Restore drills do not depend on a destroyed key version.
- Updating a key alias target does not automatically rewrap historical encrypted DEKs.

### 10.3. Digital signatures, JWTs, and trust

When auditing private signing keys and JWT systems:

- Issuers hold `Sign`; verifiers normally need only **public verification keys/JWKS**.
- Verifiers validate `signature, alg, kid, issuer, audience, expiry, nbf`, and required claims.
- Public keys originate from a **trusted registry/PKI** with accurate key ID bindings.
- If a private key leaks, rotating material is insufficient while verifiers still trust the old key.
- **Destroying a private key does not mathematically invalidate old valid signatures**; acceptance is a separate trust/retention decision.
- Long-term signatures may require retaining public keys, certificates, status/revocation evidence, and trusted timestamps.

### 10.4. HMAC differs from digital signatures

HMAC uses a **shared secret**. Any service holding raw HMAC key bytes can **generate MACs**, not just verify them, unless KMS/HSM enforces separated APIs with non-exportable keys.

Never write a finding claiming "HMAC proves non-repudiation like a digital signature" merely because a tag validates. Audits must distinguish **shared-secret message integrity/authenticity** from asymmetric signatures with distinct verification keys.

### 10.5. KEM, key agreement, and private decapsulation keys

KEM decapsulation yields a **shared secret**, rather than directly decrypting user data. Auditors inspect:

- Who holds **Decapsulate** rights; are distributed public keys trustworthy?
- Are KDF/key schedules, AEAD, and version metadata controlled?
- Are implicit rejection/invalid ciphertexts handled to prevent error oracles?
- Do historical records/backups still require legacy private decapsulation keys?
- Are claims of post-quantum/hybrid algorithms backed by provider and protocol evidence rather than just design docs?

## 11. Auditing rotation, revocation, and destruction

### 11.1. Rotation

A rotation may require separating:

- **Producers:** switching new Encrypt/Wrap/Sign calls to the new version.
- **Consumers:** retaining old Decrypt/Unwrap/Verify during retention.
- **Backup/DR:** older snapshots needing prior key versions.
- **External partners:** potentially still relying on older public keys/verifiers.
- **KMS/IAM:** policies aligned for old and new versions.

Auditors inspect **cutover evidence**, not just an alias `current` moving from v3 to v4. Inspect old-version new-use logs, data dependencies, restore drills, and retirement plans.

### 11.2. Revocation vs. destruction

- **Revocation** may revoke trust/certificates or IAM permissions.
- **Disable** blocks provider operations while material usually persists.
- **Destroyed** means material has been destroyed within confirmed boundaries.
- **Crypto-erasure** is the outcome of unrecoverable decryption loss when no key path remains and cryptographic assumptions hold.

A `Decrypt` returning `PermissionDenied` does not prove a key is Destroyed; it could merely be blocked by IAM. Auditors must cite exact evidence sources and types.

### 11.3. Destruction policy and precondition checks

| Condition | Evidence required by auditor |
| --- | --- |
| Exact target | Key resource + version + environment + region, never just alias |
| Retained data | Dependency inventory across live/backups/archives/queues/consumers |
| Retention/legal hold | Formal clearance from authorized owners |
| Migration/rewrap | Record count reconciliation, new versions, AEAD/format checks |
| DR/restore | Restore test from retained backups using post-destruction key ring |
| Imported/exports | Custody assessment of copies outside KMS/HSM |
| Dual control | Independent approvers, exact target, valid window, and roles |
| Waiting period | Schedule operation, alerts/cancellations per provider contract |
| Authoritative final state | Provider confirms material destruction, not merely disabled |
| Scope statement | Never claim copies outside managed boundaries vanished |

When **backups still require KEK v3 for restoration**, a request to destroy v3 must be **blocked or deferred**, even if live data moved to v4. This is a key example where auditors confirm **controls stopped a dangerous action**.

## 12. Checking logging evidence safety

### 12.1. What to log and what never to log

An illustrative metadata event:

```yaml
event_id: "evt-7e20"
event_time: "2026-11-28T02:00:00Z"
ingested_at: "2026-11-28T02:00:08Z"
environment: "production"
actor_principal: "principal://prod/billing/invoice-reader"
service_id: "invoice-reader"
key_id: "billing/prod/invoice-kek"
key_version: "v4"
operation: "Unwrap"
result: "success"
policy_ref: "key-access-policy-v5"
request_id: "req-4ba8"
provider_operation_id: "provider-9c2d"
source: "kms-audit"
```

These fields represent an **educational schema**, not every KMS's default event format. Never log raw `DEK`, `KEK`, private keys, shared secrets, plaintext, bearer tokens, passwords, or full authorization headers.

**Note:** `result: success` in KMS only confirms the KMS API step per contract; **it does not mean** the caller was authorized to view the business data or that downstream AEAD ciphertext validation passed.

### 12.2. Auditing log retention

Auditors must verify:

1. Log retention covers audit, incident response, and applicable obligations.
2. Who can delete, alter, change retention, or disable logging.
3. Whether alerts fire if logging is disabled or export fails.
4. Whether audit archives are accessible and integrity-verifiable.
5. Access policies protecting sensitive information inside audit trails.
6. Whether timestamps and event IDs correlate consistently across sources.

A record existing does not mean all events were captured. Separate checks for **coverage and continuity** from checks for **log immutability**.

## 13. Workflow for conducting a key audit

```mermaid
flowchart TD
    A["Scope + criteria + risk ranking"] --> B["Collect population/key inventory"]
    B --> C["Verify source and completeness"]
    C --> D["Risk-based sampling"]
    D --> E["Test design & operating effectiveness"]
    E --> F{"Mismatch/gap?"}
    F -- Yes --> G["Gather extra evidence, confirm with owner"]
    G --> H["Finding + severity + remediation"]
    F -- No --> I["Document scoped conclusion"]
    H --> J["Retest and close finding on evidence"]
    I --> K["Report and archive working papers"]
    J --> K
```

### 13.1. Step 1 — Define objectives and criteria

Example objective: "All production private signing keys must be non-exportable, only the identity issuer may Sign, rotations follow policy, and all monthly IAM changes are approved."

Auditors document **exact policies**, versions, target systems, review window, and key types. Avoid sweeping goals like "certify encryption is 100% secure" without matching methodology.

### 13.2. Step 2 — Obtain complete population

Start from all key objects/versions in providers and reconcile against inventories and service registries. Cover:

- Keys managed across all accounts/projects/regions/clusters.
- Key versions in active, disabled, retired, or pending-destroy states.
- Imported/external keys or application-managed keys.
- Public keys/JWKS/certificates linked to private keys.
- Keys destroyed during the period: verify audit events/retention even though they left active lists.

Never sample solely from an internal inventory table before verifying the inventory hasn't omitted major key groups.

### 13.3. Step 3 — Risk-based sampling

Prioritize:

- Broad-impact root/KEK/signing keys.
- Keys with export rights or broad `Decrypt/Sign/Destroy`.
- Keys rotated or destroyed during the period.
- Production keys with external consumers or long backup retention.
- Days showing audit gaps or IAM changes.
- Unclosed exceptions or unowned services.

Document sampling rationale and **never generalize to the whole population beyond what evidence supports**.

### 13.4. Step 4 — Walkthrough and reperformance

**Walkthrough:** trace a selected real request/scenario from approval → key creation → IAM grant → usage → audit to understand control points.

**Reperformance:** the auditor or independent tooling **re-verifies** conditions from evidence, e.g.:

- Do IAM grants match approved scope?
- Was the rotation ticket executed and new `Encrypt` on the old key blocked?
- Did restore tests use backups from the audit period?
- Were change approvers distinct from executors?
- Does the final `Destroy` event match the exact key version?

None of these steps require calling destructive APIs or exposing raw keys.

### 13.5. Step 5 — Conclusions and working papers

Strong working papers contain:

- Control ID/objective/criteria and period.
- Population, methodology, sampling rationale.
- Evidence references, extraction time, source, integrity checks.
- Test procedure and observed outcomes.
- Exceptions, owner responses, limitations.
- Conclusions and independent reviewer sign-off.

Conclusions must distinguish **missing control design** from **controls present on paper but not operated during the period**.

## 14. Illustrative SQL queries to reconcile evidence

The queries below are **PostgreSQL-like SQL pseudocode** assuming custom inventory/audit tables; they do not reflect any default KMS schema.

### 14.1. Find key versions missing owner or purpose

```sql
SELECT key_id, key_version, environment, key_type, state
FROM key_versions
WHERE owner_id IS NULL
   OR purpose IS NULL
   OR algorithm_suite IS NULL;
```

Never infer `owner` or `purpose` from key names; log a finding for responsible stakeholders to confirm.

### 14.2. Find principals with broad Decrypt/Sign permissions

```sql
SELECT
    principal_id,
    COUNT(DISTINCT key_id) AS key_count,
    COUNT(DISTINCT tenant_scope) AS tenant_count
FROM service_key_bindings
WHERE operation IN ('Decrypt', 'Unwrap', 'Sign')
  AND binding_status = 'APPROVED'
GROUP BY principal_id
HAVING COUNT(DISTINCT key_id) > :approved_key_limit
    OR COUNT(DISTINCT tenant_scope) > :approved_tenant_limit;
```

This is an **investigation indicator**, not an automatic violation. A DR principal may hold broad scope, provided exceptions, MFA, time-bound grants, and audits are in place.

### 14.3. Find retired keys still receiving new-use operations

```sql
SELECT
    e.key_id, e.key_version, e.principal_id,
    e.operation, e.event_time, e.event_id
FROM crypto_events e
JOIN key_versions k
  ON k.key_id = e.key_id
 AND k.key_version = e.key_version
WHERE k.state = 'RETIRED_FOR_NEW_USE'
  AND e.operation IN ('Encrypt', 'Wrap', 'Sign')
  AND e.result = 'success'
  AND e.event_time >= :period_start
  AND e.event_time < :period_end;
```

Verify **state at the exact event timestamp**, not merely current state when querying. Production queries should join state-transition history with effective timestamps to avoid false positives for events occurring pre-retirement.

### 14.4. Detect unapproved destructive operations

```sql
SELECT e.event_id, e.key_id, e.key_version,
       e.principal_id, e.event_time, e.request_id
FROM crypto_events e
LEFT JOIN approved_changes c
  ON c.request_id = e.request_id
 AND c.key_id = e.key_id
 AND c.key_version = e.key_version
WHERE e.operation IN ('ScheduleDestroy', 'Destroy')
  AND e.event_time >= :period_start
  AND e.event_time < :period_end
  AND (
      c.request_id IS NULL
      OR c.approval_state <> 'APPROVED'
      OR c.approved_at > e.event_time
  );
```

This query catches only specific patterns; it **does not replace** verifying two independent approvers, retention clearance, inventory snapshots, and provider outcomes. Depending on the system, schedule events and final destruction events may carry different actor/operation IDs.

### 14.5. Reconcile audit coverage

```sql
SELECT
    date_trunc('hour', event_time) AS hour_bucket,
    source,
    COUNT(*) AS observed_events
FROM crypto_events
WHERE event_time >= :period_start
  AND event_time < :period_end
GROUP BY date_trunc('hour', event_time), source
ORDER BY hour_bucket, source;
```

An empty bucket must be cross-checked against **KMS/API metrics**, collector configs, and whether traffic actually occurred; never assume lost logs if the workload was idle.

## 15. Java 17: checking audit evidence without touching key material

The Java example below illustrates checking **metadata** of a key destruction event:

- Target `resourceId` and `keyVersion` match the ticket.
- Executor differs from requester, and two approvers hold distinct roles/identities.
- Dependency inventory, restore evidence, and retention clearance are present.
- Operation/timestamps are valid and an authoritative source confirms final state.
- When evidence is missing, return `NEEDS_REVIEW` rather than `DESTROYED_CONFIRMED`.

**This example does not connect to KMS, verify real log signatures, or call Destroy.** It models *fail-closed* reasoning when an auditor evaluates records.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class KeyAuditorEvidenceDemo {

    enum Result {
        VERIFIED_FOR_REVIEW, NEEDS_REVIEW
    }

    record Approval(
        String actorId,
        String role,
        Instant approvedAt
    ) {}

    record DestructionTicket(
        String requestId,
        String resourceId,
        String keyVersion,
        String requesterId,
        Instant requestedAt,
        boolean retentionCleared,
        String dependencyInventoryRef,
        String restoreEvidenceRef,
        List<Approval> approvals
    ) {}

    record ProviderEvent(
        String requestId,
        String resourceId,
        String keyVersion,
        String actorId,
        String operationId,
        Instant completedAt,
        String finalMaterialState,
        String source
    ) {}

    record Assessment(Result result, List<String> findings) {}

    static Assessment review(
        DestructionTicket ticket,
        ProviderEvent event
    ) {
        List<String> findings = new ArrayList<>();

        if (ticket == null || event == null) {
            return new Assessment(
                Result.NEEDS_REVIEW,
                List.of("TICKET_OR_EVENT_MISSING")
            );
        }

        if (ticket.requestId() == null
                || !Objects.equals(
                    ticket.requestId(), event.requestId())
                || ticket.resourceId() == null
                || !Objects.equals(
                    ticket.resourceId(), event.resourceId())
                || ticket.keyVersion() == null
                || !Objects.equals(
                    ticket.keyVersion(), event.keyVersion())) {
            findings.add("TARGET_OR_REQUEST_MISMATCH");
        }

        if (ticket.requestedAt() == null
                || event.completedAt() == null
                || (ticket.requestedAt() != null
                    && event.completedAt() != null
                    && event.completedAt().isBefore(
                        ticket.requestedAt()))) {
            findings.add("INVALID_TIMELINE");
        }

        if (!ticket.retentionCleared()) {
            findings.add("RETENTION_CLEARANCE_MISSING");
        }

        if (isBlank(ticket.dependencyInventoryRef())) {
            findings.add("DEPENDENCY_EVIDENCE_MISSING");
        }

        if (isBlank(ticket.restoreEvidenceRef())) {
            findings.add("RESTORE_EVIDENCE_MISSING");
        }

        if (isBlank(event.operationId())
                || !"provider-management-audit".equals(
                    event.source())
                || !"DESTROYED".equals(
                    event.finalMaterialState())) {
            findings.add("AUTHORITATIVE_STATE_NOT_CONFIRMED");
        }

        if (isBlank(ticket.requesterId())
                || isBlank(event.actorId())
                || Objects.equals(
                    ticket.requesterId(), event.actorId())) {
            findings.add("EXECUTOR_NOT_INDEPENDENT_OF_REQUESTER");
        }

        String dataOwner = null;
        String securityOwner = null;
        if (ticket.approvals() != null) {
            for (Approval a : ticket.approvals()) {
                if (a == null || isBlank(a.actorId())
                        || a.approvedAt() == null
                        || ticket.requestedAt() == null
                        || event.completedAt() == null
                        || a.approvedAt().isAfter(
                            event.completedAt())
                        || a.actorId().equals(
                            ticket.requesterId())
                        || a.actorId().equals(
                            event.actorId())) {
                    continue;
                }
                if ("data-owner".equals(a.role())) {
                    dataOwner = a.actorId();
                } else if ("security-owner".equals(a.role())) {
                    securityOwner = a.actorId();
                }
            }
        }
        if (dataOwner == null || securityOwner == null
                || dataOwner.equals(securityOwner)) {
            findings.add("INDEPENDENT_DUAL_APPROVAL_NOT_VERIFIED");
        }

        return new Assessment(
            findings.isEmpty()
                ? Result.VERIFIED_FOR_REVIEW
                : Result.NEEDS_REVIEW,
            List.copyOf(findings)
        );
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse(
            "2026-11-28T08:00:00Z"
        );
        Instant t1 = Instant.parse(
            "2026-11-28T09:00:00Z"
        );

        DestructionTicket ticket = new DestructionTicket(
            "CHG-2026-451",
            "billing/prod/invoice-kek",
            "v3",
            "requester-1",
            t0,
            true,
            "inventory-snapshot-v3",
            null, // Restore evidence not yet provided.
            List.of(
                new Approval(
                    "data-owner-1", "data-owner", t0),
                new Approval(
                    "security-owner-1", "security-owner", t0)
            )
        );

        ProviderEvent event = new ProviderEvent(
            "CHG-2026-451",
            "billing/prod/invoice-kek",
            "v3",
            "key-admin-1",
            "kms-operation-451",
            t1,
            "DESTROYED",
            "provider-management-audit"
        );

        Assessment assessment = review(ticket, event);
        System.out.println(assessment.result());
        assessment.findings().forEach(System.out::println);

        // NEEDS_REVIEW
        // RESTORE_EVIDENCE_MISSING
    }
}
```

### 15.1. What the example deliberately avoids

- Never grants `KMS Decrypt/Sign/Destroy` to the auditor.
- Never touches raw keys/DEKs/secrets; inspects metadata only.
- Never trusts a `retentionCleared=true` boolean from an unauthenticated client.
- Never concludes data safety merely because the provider reports `DESTROYED`.
- Never tests destruction on a production key.

### 15.2. For use in a real audit system

Add:

1. Pull tickets/approvals **from an authenticated workflow**, checking roles, identities, signatures, and versions.
2. Verify event sources **from trusted providers/collectors** with integrity proof and exact account/region.
3. Bind approvals to **inventory snapshots**, targets, policies, and effective windows.
4. Confirm evidence references point to **real, trustworthy records**, not merely non-null strings.
5. Distinguish `ScheduleDeletion`, `PendingDeletion`, and `Destroyed` against provider contracts.
6. Verify **needed backups/DR** via attested restore drills.
7. Assess **imported/exported key copies**; final state applies only within the provider boundary.
8. Distinguish requester, operator, approver, and final reviewer; policies may mandate organization-specific roles.
9. Handle clock skew, late events, duplicates, timezones, and log gaps.
10. Evaluate root causes and finding severity; tooling must not auto-close cases merely for zero warnings.

**`VERIFIED_FOR_REVIEW` only means minimum metadata passed the demo filter**, not full certification that the key was safely destroyed or crypto-erasure took effect.

## 16. Writing actionable findings

A strong finding typically includes:

- **Condition:** observed factual reality.
- **Criteria:** specific policy/control requirement.
- **Cause:** reason, if sufficient evidence exists.
- **Effect/Risk:** potential consequence and impact scope.
- **Evidence:** sources, timestamps, key IDs/versions, event references.
- **Severity/Priority:** calibrated to threat model and business impact.
- **Owner:** party responsible for remediation.
- **Corrective action:** measurable/testable steps.
- **Due date:** accepted remediation deadline.
- **Retest/closure evidence:** criteria proving remediation succeeded.

### 16.1. Sample finding: overly broad Unwrap permission

```yaml
findingId: KM-AUDIT-014
control: KM-ACCESS-04
condition: "Principal invoice-writer holds Unwrap permission on production KEK."
criteria: "Writer must only Wrap; Unwrap must belong exclusively to a separate reader role."
evidence:
  - "IAM policy snapshot 2026-11-28"
  - "KMS usage query reference audit-014"
impact: "Could unwrap DEKs outside writer duties if the principal is compromised."
severity: HIGH
owner: billing-platform
remediation:
  - "Narrow IAM grant to approved operations only."
  - "Review past Unwrap events from this principal."
  - "Verify data-level authorization at the crypto broker."
closureCriteria:
  - "Updated IAM policy no longer grants Unwrap."
  - "Negative test denies Unwrap while valid Wrap still succeeds."
  - "Audit review confirms no unexplained unauthorized access."
status: OPEN
```

This sample is meaningful only when criteria and evidence sources are verified in a specific environment. **Auditors never modify IAM themselves**; the owner executes remediation and the auditor re-verifies.

### 16.2. Severity is not a checkbox outcome

Broad `Decrypt` access may be **CRITICAL** if it exposes bulk customer data, or **MEDIUM** if tightly conditioned, closely monitored, and missing only a review signature. Auditors weigh **exploitability, data sensitivity, scope, compensating controls, exposure duration, and consequences**.

Never assume a `DEPRECATED` key is compromised, nor assume "HSM" automatically lowers severity to low.

### 16.3. Remediation verification

After the owner reports "fixed":

1. Collect **post-change configs/role policies** from authoritative sources.
2. Run safe **negative tests** on test keys or owner-executed controlled checks.
3. Verify grants are revoked across all accounts/regions/replicas/broker paths.
4. Inspect post-fix events, accounting for log latency.
5. Preserve evidence and confirm closure against exact criteria.

Never mark `CLOSED` simply because a ticket transitioned to `DONE`.

## 17. Case study: KEK rotation and premature destruction request

### 17.1. Context

System `invoice-archive-prod` has:

- `invoice-writer` encrypting invoices with random DEKs wrapped under KEK v3.
- `invoice-reader` unwrapping DEKs to read invoices.
- `monthly-exporter` processing month-end data.
- `backup-restore` restoring DR snapshots.

Post-rotation, KEK v4 wraps new DEKs. The key administrator submits a ticket to destroy v3 claiming "live DB is 100% rewrapped."

### 17.2. Audit uncovers discrepancies

| Evidence | Observation | Analysis |
| --- | --- | --- |
| **Key inventory** | `v3=RETIRED`, `v4=ACTIVE` | Consistent with new-use cutover. |
| **Live DB report** | Active wrapped DEKs use v4 | Good, but omits backups. |
| **Backup catalog** | Older snapshots retain wrapped DEK v3 | Dependency remains. |
| **DR restore test** | No proof old snapshots restore using remaining key ring | Missing recovery evidence. |
| **KMS logs** | `Unwrap v3` events still seen from DR drills | Legacy key remains legitimately used. |
| **Destroy approval** | Admin and data owner signed, missing DR review | Approval incomplete under assumed policy. |

**Proper conclusion:** the v3 destroy request must be **DEFERRED/DENIED per policy** and not scheduled; this is a finding on **dependencies and approval completeness**. Never unilaterally destroy or test-destroy v3.

### 17.3. Remediation path

1. Backup owner identifies which snapshots remain under retention.
2. Rewrap/migrate backups if architecture permits, or retain v3 decrypt-only through retention.
3. Run restore drills on retained backups, verifying AES-GCM tags/AAD and business data.
4. Block new Wrap/Encrypt with v3 and update service bindings.
5. Update dependency inventory and obtain approvals from data/security/DR owners.
6. Only once criteria are met, schedule provider destruction with auditing.
7. Post-verify authoritative state and assess external copies.

### 17.4. What if the auditor finds "Destroyed" while backups still depend on it?

This may represent a **recoverability incident**, not just paperwork error. The auditor must escalate promptly through proper channels, capturing state evidence, timestamps, accountability, and impacted backup scope. Recovery may be **impossible** if material was destroyed and no authorized copy exists.

Auditors **must never create an unauthorized key copy to preserve restore capability**; doing so violates key custody and destruction policies.

## 18. Case study: signing key abused while remaining non-exportable

### 18.1. Indicators

KMS/HSM stores a non-exportable Ed25519 private key signing JWTs. SIEM detects an abnormal surge in `Sign` calls from `auth-issuer`'s principal.

### 18.2. Auditor responsibilities

- Inspect `Sign` logs, IAM policies, token issuance/caller telemetry, and incident timeline.
- Reconcile which principals could sign, alter policies, rotate keys, and update JWKS.
- Determine whether any evidence shows private material export (even if non-exportable, assess API capability scope).
- Verify revocation/locking of the principal and updates to **verifier trust policies** as needed.
- Verify the incident owner assessed forged tokens, resource server impact, and trust overlap duration.
- Raise findings if key admins or issuers could bypass approvals, logs were missing, or trust caches went unmanaged.

**Bottom line:** a non-exportable private key does not make a Sign account immune to abuse. Destroying the key inside the HSM also does not automatically invalidate already-signed tokens at verifiers.

## 19. Common misconceptions about auditor responsibility

| Misconception | Reality |
| --- | --- |
| "Auditors must view private keys to confirm keys exist." | Inspect KMS/HSM metadata, attributes, operations/evidence—never export secrets. |
| "Using AWS/cloud/HSM means all criteria are met." | Check exact configs, provider scope, IAM, and real operations. |
| "Non-exportable keys cannot be abused." | `Decrypt`/`Sign` APIs can still be abused if a principal is compromised. |
| "Immutable log storage means logs are complete." | Verify coverage, dropped events, and emitting sources. |
| "No `Decrypt` in 30 days of logs means the key is unused." | Backups, batch jobs, locally cached keys, and offline consumers may be missed. |
| "Auditors can modify IAM to test policies." | Preserve independence; have owners execute approved permission tests. |
| "Auditors hold destroy rights to prove destruction." | Never destroy production keys; rely on evidence or test keys. |
| "Rotating an alias completes data migration." | Legacy ciphertexts/DEKs often still depend on older key versions. |
| "`PermissionDenied` proves a key is Destroyed." | May just be IAM deny, Disabled state, or wrong resource. |
| "Destroying a private signing key invalidates old JWT signatures." | Old public keys still verify them; trust/revocation policies are needed. |
| "HMAC has a public key so verifiers cannot forge tags." | HMAC uses a shared secret; anyone holding key bytes can create MACs. |
| "Strong CSPRNG means key custody doesn't matter." | Strong keys can still leak, export, get logged, or be misused out of scope. |
| "KMS success confirms business data read permission." | KMS only confirms API contract; object authorization must be checked separately. |
| "Finding an issue means the auditor fixes the system." | Owners remediate; auditors independently verify. |
| "UI screenshots are complete evidence." | Requires provenance, timestamps, scope, and authoritative source reconciliation. |
| "Destroying a key post-compromise makes leaked data safe again." | Copied keys/plaintext already exfiltrated do not vanish. |
| "Audit reports should include raw tokens for traceability." | Logging raw tokens turns audit files into credential leaks. |
| "Zero findings means all keys are secure." | Conclusions are always bounded by scope, period, and evidence completeness. |

## 20. Auditor testing matrix

| Area | Test scenario | Expected evidence/outcome |
| --- | --- | --- |
| **Population** | KMS holds a key version absent from registry | Raise finding or reconcile authoritative source. |
| **Owner** | Production key has no owner | Control coverage cannot be treated as complete. |
| **Algorithm** | AES key uses out-of-policy mode/nonce strategy | Review design, config, and test evidence. |
| **Identity** | Staging principal holds Decrypt on production | Flag IAM isolation failure. |
| **Privilege** | Verifier holds `Sign` on private key | Require revocation/justification of excess privilege. |
| **Shared principal** | Multiple services share one KMS identity | Check attribution, blast radius, and exceptions. |
| **Audit coverage** | KMS metrics show calls exceeding logged events | Investigate gaps/ingestion/dropped events. |
| **Audit integrity** | Admin can delete logs without approval | Raise finding and mandate tamper-resistance. |
| **Sensitive logs** | Events contain raw DEKs or Authorization headers | Report secret leak and restrict access immediately. |
| **Rotation** | Alias at v4 while backup holds v3 ciphertexts | Do not sign off that v3 dependencies are gone. |
| **Legacy use** | Retired key receives new Encrypt/Wrap calls | Inspect state timeline and policy breach. |
| **KEM** | Receiver key v1 slated for destruction still has encapsulations | Block destruction until retention/migration resolves. |
| **JWT** | Signing key compromised while verifiers still trust it | Require trust/revocation assessment. |
| **HMAC** | Verifier holds raw shared secret yet claims Verify-only | Adjust threat model and permissions. |
| **Destruction** | Ticket lacks approval or restore evidence | Controls must block or defer execution. |
| **Post-destroy** | `Decrypt denied` observed while KMS state is Disabled | Do not conclude key material was destroyed. |
| **Imported key** | KMS destroys import while original remains in another vault | Scope report and custody review. |
| **Crypto-erasure** | Unmanaged plaintext exports or DEK backups persist | Do not declare complete data erasure. |
| **Incident** | Service with Unwrap permission is compromised | Map key/data scope, actor, and audit timeline. |
| **Remediation** | Owner claims IAM fixed while grant persists in provider | Keep finding open. |

## 21. Production checklist for auditor responsibility

Before concluding a key audit, confirm:

1. **Scope:** Are systems, accounts, regions, key types, review period, and controls clearly defined?
2. **Criteria:** Are policies/versions, compliance obligations, and provider contracts grounded?
3. **Independence:** Did the auditor refrain from approving or executing the key operations under review?
4. **Population:** Does inventory cover key versions, owners, imported/exported keys, KMS/HSM, and offline systems?
5. **Key purpose:** Are algorithms, key sizes/curves, operations, and scopes verified?
6. **Service bindings:** Do we know which services hold rights and which used keys, including brokers?
7. **IAM:** Are `Decrypt`/`Sign`/`Unwrap`/`Destroy` least-privilege, time-bound, and approved?
8. **Duty separation:** Are conflicts checked across key admins, users, data owners, auditors, and log admins?
9. **Generation:** Is there evidence of CSPRNG, key origin, entropy/algorithm policy, and non-exportability?
10. **Storage:** Are HSM/KMS, secret managers, caches/exports/backups, and key custody evaluated?
11. **Usage:** Are AEAD nonces/AAD, wrapping, signatures, MACs, and KEMs used per purpose?
12. **Rotation:** Are producer/consumer services, data dependencies, versions, and compatibility verified?
13. **Retirement:** Is new use on old versions blocked and legacy read/verify governed by policy?
14. **Revocation:** Are certificate/JWKS/issuer trust and IAM changes propagated to verifiers?
15. **Destruction:** Is there evidence of exact targets, dependencies, retention, DR restores, dual control, and waiting/final states?
16. **Compromise:** Was API abuse assessed separately from key material export, including historical data checks?
17. **Evidence:** Do logs have trustworthy provenance, integrity, coverage, and timelines?
18. **Audit confidentiality:** Are raw keys, tokens, plaintext, peppers, and DEKs excluded from working papers?
19. **Findings:** Are condition–criteria–cause–risk–owner–due date and evidence references explicit?
20. **Remediation:** Do owners remediate and auditors retest independently rather than closing on a `DONE` ticket?
21. **Limitations:** Are systems, timeframes, or logs that could not be verified explicitly disclosed?
22. **Traceability:** Can the audit report be traced from conclusions back to policies, data, and test procedures?

**Key takeaway:** **Auditor responsibility** is **evidence-based independent evaluation of the design and operation of key management controls**, not operating keys for custodians or decrypting data. Auditors must connect **key inventories, service/IAM grants, cryptographic operations, data/backup dependencies, rotation, and destruction evidence** to uncover real risks—while **keeping key material secret, protecting logs, acknowledging evidence limits, and tracking remediation through verification**. Even a system backed by strong KMS/HSM requires methodical, independent auditors who understand the exact technical bounds of what evidence can prove.
