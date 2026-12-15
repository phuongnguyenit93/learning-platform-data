# Writing a Key Management Policy

In this hands-on exercise, you will build a **Key Management Policy** for a multi-tenant SaaS platform. The goal is to translate key management principles into enforceable rules with clear accountability and verification methods. The policy must cover the key lifecycle from creation, provisioning, storage, usage, rotation, backup, recovery, compromise, and revocation to destruction.

A good policy helps Java development teams, platform operations, security, auditing, and data governance make consistent decisions. The document should not merely list algorithms or demand "protect keys securely"; it must specify scope, authorities, permitted conditions, exception workflows, and evidence proving controls are operating.

## 1. Learning Objectives

Upon completion, you will be able to:

- Classify keys and define the applicability scope of the policy.
- Define roles, owners, custodians, approvers, and auditors.
- Write requirements for algorithms, key generation, key storage, and cryptographic modules.
- Specify access control by principal, action, key ID/version, and context.
- Define cryptoperiods, rotation, retirement, and destruction conditions.
- Design backup, recovery, and key compromise handling.
- Incorporate auditing, monitoring, exceptions, and third-party responsibilities into policy.
- Map policy clauses to controls, test cases, pass criteria, and evidence.

## 2. Business Context

You are the security architect of **Mây Việt**, a hypothetical company providing a SaaS platform managing customer records, orders, and payments for multiple enterprises. The platform is implemented using Java services on the cloud. Each tenant's data must be isolated; a workload belonging to tenant A must never use tenant B's keys.

The current architecture has these characteristics:

- API services, background workers, and batch jobs run across development, staging, and production environments.
- Sensitive data is encrypted with envelope encryption. DEKs encrypt payloads; KEKs in cloud KMS/HSM protect DEKs.
- Applications store ciphertexts, wrapped DEKs, and metadata including key ID/version, algorithm, nonce, and format version.
- A signing service uses asymmetric keys to sign artifacts and certain internal messages. Signing keys are managed separately from data encryption keys.
- TLS certificates/private keys are used for service connections.
- Some legacy Java applications still read configurations from files and use PKCS12 KeyStores; newer services call KMS via workload identity.
- Data backups and metadata are replicated to a standby region. Audit logs are shipped to a separate storage account.
- Operations teams can create key versions and update policies; application teams request key-usage permissions through an approval workflow.

An internal assessment revealed several issues:

1. No complete inventory exists for all key IDs/versions and owners.
2. Some applications share credentials to invoke multiple keys.
3. Decrypt permissions and export permissions are not clearly separated.
4. Cryptoperiods and rotation criteria are not standardized.
5. Backup/recovery procedures are not regularly drilled.
6. No clear criteria exist for handling compromised keys or keys scheduled for deletion.
7. Some teams do not know what evidence to preserve to prove policy compliance.

Executive leadership requires establishing a unified policy before onboarding more tenants and workloads.

## 3. Exercise Scope and Assumptions

The policy you write must apply to:

- Production and non-production keys owned or managed by Mây Việt.
- Keys created in cloud KMS/HSM, organization-operated HSMs, and application Java KeyStores.
- DEKs, KEKs, master/root keys, signing keys, certificate private keys, and HMAC keys.
- Copies in backups, replicas, disaster recovery, migrations, and test environments.
- Employees, workload identities, service accounts, vendors, and third parties authorized to manage or use keys.

Provided assumptions:

| Topic | Assumption |
|---|---|
| Data | Customer data and transaction data require protection throughout retention |
| Data encryption | Envelope encryption; DEKs use AEAD; KEKs are managed by KMS/HSM |
| Tenant isolation | Each tenant has a dedicated key policy scope or key hierarchy aligned with risk level |
| Signing keys | Separated from data encryption keys with dedicated usage permissions |
| Environments | Development, staging, and production must isolate key material and permissions |
| Recovery | A standby region exists; replica/restore capabilities depend on the selected KMS/HSM service |
| Audit | Audit logs can be exported to an independent storage zone |
| Java | New services prefer workload identity and KMS APIs; legacy apps may use PKCS12 during transition |

You may add necessary assumptions, provided you clearly distinguish which assumptions were given by the prompt, which you chose, and why. Do not assume a KMS/HSM feature is available without checking the provider's semantics.

## 4. Requirements for Deliverables

Write a `key-management-policy.md` document suitable for executive approval. The document should be roughly 5–10 pages equivalent depending on detail, and must at minimum include:

1. Purpose, scope, definitions, and references.
2. Governance, roles, owners, and separation of duties.
3. Key classification and cryptographic requirements.
4. Rules for key generation, distribution, storage, and usage.
5. Access control and privilege management.
6. Cryptoperiod, rotation, retirement, and destruction.
7. Backup, recovery, and disaster recovery.
8. Compromise handling, revocation, and incident response.
9. Auditing, monitoring, and evidence.
10. Vendor management, exceptions, and policy review.

The policy must use clear mandatory language. Distinguish:

- **MUST / SHALL:** mandatory requirement.
- **SHOULD:** recommended requirement; if not applied, rationale must be stated.
- **MAY:** permitted option within policy scope.

Avoid vague phrases such as "keys should be protected appropriately," "regular rotation," or "only authorized personnel may access" without specifying criteria, actors, and verification methods.

## 5. Task 1 – Establish Inventory and Key Classification

Before drafting clauses, create an initial inventory table for Mây Việt. Include at least these key classes:

| Key class | Purpose | Suggested owner | Where managed | Primary risk |
|---|---|---|---|---|
| Tenant DEK | Encrypt tenant data | Data/application owner | KMS data-key workflow + wrapped DEK | Plaintext DEK leak or DEK loss |
| Tenant KEK | Wrap/unwrap DEK | Key platform owner | Cloud KMS/HSM | Compromise can affect many DEKs |
| Signing key | Sign artifacts/messages | Signing service owner | HSM/KMS signing boundary | Signature forgery |
| TLS private key | Authenticate endpoints | Platform/network owner | Certificate manager/KMS/HSM | Impersonation or loss of trusted connections |
| HMAC key | Authenticate messages/integrity | Service owner | Appropriate KMS/secret manager | Message forgery |
| Recovery/backup key | Recover key objects or backups | Key custodian | HSM backup domain or approved mechanism | Loss of recovery capability or break-glass abuse |

For each class, add fields:

- Key ID or naming convention.
- Owner and custodian.
- Purpose and allowed usage.
- Algorithm/profile and key size/parameters.
- Environment, tenant scope, and classification.
- Origin: internally generated, KMS/HSM generated, or imported.
- Exportability and storage boundary.
- State, version, creation date, cryptoperiod, and planned rotation.
- Backup/recovery dependencies.
- Audit source and destruction conditions.

**Questions to answer:** Which keys may be shared? Which keys must be separated by tenant or environment? When an owner leaves the organization, who takes over accountability? How are keys with unidentified owners handled?

## 6. Task 2 – Define Governance and Responsibilities

Design an accountability model so no single individual can perform the entirety of a high-risk operation.

| Role | Responsibilities to document in policy |
|---|---|
| Executive policy owner | Approves policy; accepts organizational-level risk |
| Security architect | Defines crypto profiles; reviews designs and exceptions |
| Business/data owner | Defines data, retention, and availability requirements |
| Key owner | Manages lifecycle, inventory, and dependencies of key ID/version |
| Key custodian | Operates KMS/HSM, backups, and recovery per approval |
| Application owner | Integrates applications, enforces proper key purpose, and protects metadata |
| IAM administrator | Manages principals, roles, grants, and access reviews |
| Incident responder | Coordinates compromise response, containment, and evidence |
| Auditor | Independently evaluates policy, controls, and audit trails |

Create a RACI matrix covering at least: key creation, permission granting, export, rotation, backup, recovery, disable, revoke, destruction, and exception approval.

Clearly specify which operations require:

- One requester and one independent approver.
- Dual control or M-of-N quorum.
- Ticket/change record and approval expiration.
- Break-glass with temporary permissions and post-action review.

**Questions to answer:** Who may create KEKs? Who may grant decrypt permissions? Can an approver invoke export themselves? Is an auditor allowed to use key material? If KMS administrators and application owners sit in the same group, what compensating controls are needed?

## 7. Task 3 – Write the Crypto Baseline

Create a standard/profile referenced by the policy. You do not need to put every parameter in the main policy; what matters is a clear process for approving and updating the profile.

Decisions needed:

1. Which algorithms and parameters are approved per purpose?
2. Which key sizes/curves fit current requirements and guidance?
3. Which CSPRNGs or providers are permitted to generate key material?
4. Which AEAD modes are used for payloads and how must nonces be managed?
5. Which RSA schemes are used for key transport and signatures, if any?
6. When is a KMS/HSM or cryptographic module with appropriate validation required?
7. How are providers/algorithms swapped while retaining readability of old data?

Guiding examples to evaluate:

| Purpose | Illustrative profile | Items to specify |
|---|---|---|
| Payload encryption | AES-GCM | Nonce must not be reused with same key; tag must be verified |
| Key wrapping | Approved key wrap mechanism or KMS wrap API | Do not export KEK in plaintext |
| Signing | RSA-PSS or ECDSA per approved profile | Separate signing keys from encryption keys; manage verify keys/certificates |
| Password-derived keys | Dedicated KDF per internal standard | Do not use passwords directly as keys; salt and cost parameters governed |

These are examples for analysis, not a mandatory algorithm list for every environment. Cross-check NIST SP 800-57 and SP 800-131A as well as actual legal/contractual obligations binding the organization.

## 8. Task 4 – Write Key Lifecycle Rules

For each stage, write at least one mandatory clause, one enforcement control, and one verification evidence item.

| Stage | Items policy must specify | Suggested evidence |
|---|---|---|
| Create | Who may create, randomness source, crypto profile, naming, and owner | KMS create event, key inventory |
| Distribute | Distribution channel, recipient auth, key wrapping, and metadata | Provisioning record, access grant |
| Store | KMS/HSM, non-exportable by default, backup boundary | Key attributes, configuration snapshot |
| Use | Principal/action/resource/context, purpose, and usage limits | KMS audit, allow/deny tests |
| Rotate | Triggers, cryptoperiod profile, canary, cutover, and migration | Rotation plan, key versions, checkpoints |
| Retire | Stop new encrypt/sign, retain decrypt/verify if needed | State transition, dependency report |
| Revoke/disable | Triggers, approver, propagation, and session handling | Revoke event, propagation report |
| Backup | Backup scope, wrapping, retention, and access permissions | Backup record, integrity result |
| Recover | Quorum, recovery identity, canary, and RTO/RPO | Recovery drill, approval, decrypt test |
| Destroy | Dependency check, approval, backup copies, and evidence | Destruction record, inventory closure |

Distinguish `ACTIVE`, `WRITE_DISABLED`, `DECRYPT_ONLY`, `DISABLED`, `COMPROMISED`, `PENDING_DELETION`, and `DESTROYED` in a state machine suited to the KMS/HSM. Do not use a single generic `INACTIVE` state when states carry distinct security behaviors.

## 9. Task 5 – Write Access Control

Define policy by principal, action, resource, and context. Apply least privilege and default deny.

Starter matrix:

| Principal | Encrypt | Decrypt | Sign | Export plaintext | Rotate |
|---|---:|---:|---:|---:|---:|
| `tenant-a-writer` | Allow tenant A | Deny | Deny | Deny | Deny |
| `tenant-a-reader` | Deny | Allow tenant A | Deny | Deny | Deny |
| `signing-service` | Deny | Deny | Allow designated signing key | Deny | Deny |
| `key-custodian` | Per duty | Per approval | Deny by default | Deny by default | Controlled allow |
| `unknown-workload` | Deny | Deny | Deny | Deny | Deny |

Expand the matrix with `WrapKey`, `UnwrapKey`, `ImportKey`, `Disable`, `ScheduleDeletion`, and `Destroy`. Specify conditions such as tenant, environment, region, workload identity, purpose, approval, and time bounds.

Write at least five negative tests:

1. Tenant A attempts to decrypt tenant B's key.
2. Encrypt-only workload attempts Decrypt.
3. Decrypt-authorized workload attempts to export plaintext key.
4. Production principal uses a staging credential.
5. Revoked principal continues calling KMS via stale cache/session.

Expected results must confirm the request is denied, no plaintext/key material is returned, and an audit event is generated.

## 10. Task 6 – Define Cryptoperiod and Rotation

Do not pick a single rotation number for all keys. Build a profile table by key class and specify factors governing duration:

- Data sensitivity and duration data must remain protected.
- Algorithm, key size, data volume, or invocation count.
- Likelihood of compromise and blast radius if exposed.
- Ability to rotate without service disruption.
- Applicable legal, contractual, or standards requirements.

Template to complete:

| Key class | Cryptoperiod/profile | Rotation trigger | Read old version | Owner |
|---|---|---|---|---|
| DEK | `[fill profile]` | `[scheduled / usage / incident]` | `[yes/no and conditions]` | `[role]` |
| KEK | `[fill profile]` | `[scheduled / provider / compromise]` | `[yes/no and conditions]` | `[role]` |
| Signing key | `[fill profile]` | `[scheduled / certificate / compromise]` | `[historical verify?]` | `[role]` |
| TLS key | `[fill profile]` | `[certificate lifecycle]` | `[per trust policy]` | `[role]` |

Policy must state dual-read/single-write or an equivalent method during version transitions; store key ID/version in metadata; verify migrated data; and retire/destroy only when dependencies are cleared. State conditions for forward recovery if an old key is compromised.

## 11. Task 7 – Backup and Recovery

Write clauses enabling the organization to recover data when the KMS/HSM, region, or key service fails.

Answer:

- Which keys are backed up/replicated and which must not be exported?
- Do backups contain key material, key objects, or only wrapped DEKs/metadata?
- Who has restore authority? Is dual control/quorum needed?
- Does the recovery identity depend on the primary identity provider?
- How are backup integrity and exact key ID/version verified?
- What RTO/RPO has the business owner approved for the key service, metadata, and ciphertext?
- How to handle keys already scheduled for deletion or destroyed?
- Which conditions force forward recovery rather than re-enabling an old key?

Design a short runbook covering: declare incident, freeze key changes, verify key/backup, approve recovery, restore/replica, canary unwrap/decrypt, update workloads, reconcile data, audit, and post-incident review.

**Note:** Ciphertext backups without the right KEK do not yield decryption capability. Creating a new key with the same alias also does not recreate old key material. With managed KMS, rely on actual provider-supported replica/backup features; never attempt to export plaintext keys to bypass non-exportable constraints.

## 12. Task 8 – Compromise, Revocation, and Destruction

Write response procedures for three scenarios:

**A. Credential or Access Privilege Exposed**

- Revoke associated tokens/sessions and credentials.
- Block the principal or workload identity.
- Verify propagation across all nodes/regions/caches.
- Inspect audits and key operations already performed.

**B. KEK or Signing Key Compromised**

- Identify key ID/version and scope of affected data/signatures.
- Disable/revoke per incident authority.
- Create clean keys, update policies and workloads.
- Rewrap or re-encrypt data depending on whether DEKs/plaintext may have been exposed.
- For signing keys, handle certificates/relying parties and verify historical signatures per trust policy.

**C. Key Reaches End of Need**

- Check ciphertexts, archives, backups, replicas, and dependencies.
- Revoke permissions and disable/retire per state machine.
- Approve destruction and process all copies per platform capabilities.
- Preserve destruction evidence; do not treat deleting an alias as proof that key material was destroyed.

## 13. Task 9 – Audit, Monitoring, and Evidence

Specify events that must be recorded:

- Create/import/export.
- Encrypt/decrypt/sign/verify/wrap/unwrap.
- Policy/grant/role changes.
- Rotate/disable/revoke/recovery/destroy.
- Access denied, approvals, and break-glass.

Define a minimal audit schema: timestamp, actor/principal, key ID/version, action, decision, outcome, request/correlation ID, and reason code. Never log key material, private keys, passwords, tokens, or plaintext.

Build an evidence table:

| Policy area | Evidence | Owner | Review cycle/trigger |
|---|---|---|---|
| Inventory | Key inventory and orphan-key report | `[role]` | `[fill]` |
| Access | IAM/key policies and access reviews | `[role]` | `[fill]` |
| Rotation | Rotation reports, migration checkpoints | `[role]` | `[fill]` |
| Recovery | Restore drills and canary decrypts | `[role]` | `[fill]` |
| Audit | Event samples, integrity verification, retention | `[role]` | `[fill]` |
| Destruction | Approvals and destruction records | `[role]` | `[fill]` |

## 14. Task 10 – Exceptions and Vendor Management

Write an exception process covering:

- Which clause cannot be met and why.
- Affected systems, key IDs/versions, data, and environments.
- Risks, compensating controls, and additional monitoring.
- Accountable owner, approvers, and expiration date.
- Remediation plan and early revocation conditions for the exception.

For cloud KMS/HSM or third-party services, define shared responsibility: which modules/infrastructure the provider secures; which IAM, key policies, workloads, data, audit exports, regions, backups, and incident responses Mây Việt owns. Require assurance evidence matching the exact product, version, module, and configuration in use.

## 15. Policy Template to Complete

Use the structure below as a draft. Replace every `[fill ...]` section with your team's decisions and document rationales for high-impact choices.

```markdown
# Mây Việt – Key Management Policy

## 1. Purpose
[State goals of protecting confidentiality, integrity, authenticity, and availability of keys.]

## 2. Scope
[State systems, environments, key types, data, personnel, and vendors in scope.]

## 3. References and definitions
[List applicable NIST/standards; define DEK, KEK, cryptoperiod, compromise, revoke, retire, destroy.]

## 4. Governance and responsibilities
[Assign policy owner, key owner, custodian, approver, application owner, auditor, incident responder.]
[State RACI and separation of duties/dual control requirements.]

## 5. Key classification and inventory
[Key classification; mandatory inventory fields; owner and orphan-key review.]

## 6. Cryptographic requirements
[Algorithms/profiles, key sizes/parameters, CSPRNG/providers, purpose separation, crypto agility.]

## 7. Key generation, distribution and storage
[Key generation sources, distribution channels, KMS/HSM, KeyStore, exportability, backup boundaries.]

## 8. Access control and use
[Principal/action/resource/context; least privilege; default deny; access review; break-glass.]

## 9. Cryptoperiod and rotation
[Profiles per key class; triggers; dual-read/single-write; migration; retirement.]

## 10. Backup and recovery
[Backup scope, wrapping, quorum, recovery identity, RTO/RPO, restore tests.]

## 11. Compromise, revocation and destruction
[Incident authority, containment, replacement, rewrap/re-encrypt, dependency checks, destruction evidence.]

## 12. Audit and monitoring
[Event taxonomy, schema, log integrity, retention, alerts, evidence owners.]

## 13. Third-party and cloud services
[Shared responsibility, assurance evidence, incident notification, exit/migration plan.]

## 14. Exceptions and risk acceptance
[Approvals, compensating controls, expiry, remediation plan.]

## 15. Compliance and review
[Metrics, test frequency, audits, policy owner, effective date, review date, change history.]
```

## 16. Examples of Testable Policy Clauses

The clauses below are templates to adapt according to organizational decisions:

**KMP-INV-01 – Inventory**

> Every key version within production scope MUST have an owner, purpose, classification, algorithm, usage, state, and dependencies recorded in the key inventory. Keys without an owner MUST enter the orphan-key handling process and MUST NOT be granted new usage permissions until an owner is assigned.

**KMP-ACC-01 – Least privilege**

> Every key usage request MUST be evaluated by principal, action, key ID/version, and context. Systems MUST enforce default deny. `Decrypt` permission MUST NOT implicitly grant `ExportKey` or `Destroy` permissions.

**KMP-STO-01 – Key storage**

> Production key material MUST be stored in a KMS/HSM or a protection boundary approved by the security architect. Key material MUST NOT be written to source code, logs, tickets, emails, or unprotected configuration files. Plaintext export MUST be denied by default.

**KMP-ROT-01 – Rotation**

> Each key class MUST have an owner-approved cryptoperiod profile and rotation trigger. Rotation MUST store key ID/version in metadata, verify migrated data, and retain readability of historical data until dependencies are resolved.

**KMP-REC-01 – Recovery**

> Recovery of high-impact keys MUST require dual control or quorum per profile. Backups MUST undergo integrity checks and scheduled restore tests. Recovery MUST generate audit events containing actor, key ID/version, approval, and outcome.

**KMP-DEST-01 – Destruction**

> Keys MUST NOT be destroyed while ciphertexts, archives, backups, or dependencies still require that key version, unless an approved data disposition decision exists. Destruction MUST have dependency checks, approval, and evidence matching the KMS/HSM's semantics.

## 17. Mapping Policy to Tests and Evidence

After completing the policy, create a traceability matrix. Each critical clause must have a control objective, test, and evidence.

| Policy ID | Control objective | Test case | Pass criteria | Evidence |
|---|---|---|---|---|
| `KMP-INV-01` | Production keys have owners and metadata | Create a key fixture missing an owner | Guardrail blocks creation/granting or detects orphan per policy | CI report, inventory report |
| `KMP-ACC-01` | Only granted principals/actions can use keys | Call decrypt/export using different principals | Allows authorized actions; denies out-of-scope; no plaintext on deny | Test report, KMS audit |
| `KMP-STO-01` | Key material never appears in forbidden places | Scan repos/configs/logs and attempt export | No secrets in artifacts; unauthorized export denied | Secret scan, KMS response |
| `KMP-ROT-01` | Rotation preserves readability | Rotate test key and read old/new data | Version metadata right; decrypt succeeds; old key retires per conditions | Rotation report, test output |
| `KMP-REC-01` | Recovery can be executed safely | Restore test key from backup/replica | Quorum/approval valid; canary decrypt succeeds | Drill report, approval, audit |
| `KMP-DEST-01` | No destruction while dependencies remain | Try destroying key fixture with dependent data | Request blocked; approved only after dependency clearance | Dependency report, KMS audit |

Tests need positive, negative, and boundary cases. Unit tests do not replace integration tests against KMS/HSM; policy documents do not replace runtime evidence. Record environment, policy version, key ID/version, principal, timestamp, and test run ID.

## 18. Self-Assessment Rubric

Total points: 100. Use this rubric to review before submitting the policy.

| Criterion | Points | Indicators of mastery |
|---|---:|---|
| Purpose, scope, definitions, and references | 10 | Clear scope; omits no environments, backups, or third parties |
| Key inventory and classification | 10 | Includes owner, purpose, usage, state, version, and dependencies |
| Governance and separation of duties | 10 | Roles, RACI, dual control, and approvals defined |
| Crypto baseline and generation/storage | 15 | Purpose-specific profiles; key generation, KMS/HSM, and export controlled |
| Access control | 10 | Least privilege, default deny, tenant/environment boundaries, and negative tests |
| Lifecycle, cryptoperiod, and rotation | 15 | Triggers, migration, retirement, revocation, and destruction criteria present |
| Backup, recovery, and compromise response | 15 | Recovery identity, quorum, runbook, testing, and forward recovery defined |
| Audit, monitoring, and evidence | 5 | Event schema, integrity, retention, and clear owners |
| Exceptions, vendors, and policy review | 5 | Expiry, risk acceptance, shared responsibility, and review cycle |
| Traceability and testability | 5 | Key clauses have tests, pass criteria, and evidence |

Interpretation guide:

- **90–100:** structurally ready for review; still requires legal, technical, and provider-specific validation.
- **75–89:** suitable for internal review but important gaps must be closed before approval.
- **60–74:** missing controls or evidence; revise before adoption.
- **Below 60:** policy is not yet operational; redesign foundational sections.

## 19. Exercise Completion Criteria

The exercise is considered complete when:

- A cohesive policy exists, not merely a scattered list of recommendations.
- Every key class has an owner, purpose, usage, and lifecycle management rules.
- Usage, administration, export, recovery, and destruction privileges are separated.
- Managed cryptoperiod/rotation profiles exist with selection criteria explained.
- Backup, recovery, compromise response, and destruction procedures are defined.
- Audit/evidence, exceptions, and vendor responsibilities are included.
- A traceability matrix exists with positive, negative, and boundary tests.
- Major decisions include rationales and clearly stated assumptions.
- No clauses require arbitrary plaintext key export or repurposing keys across purposes.

## 20. Challenge Questions

Before submitting, ask yourself:

1. If a key owner leaves the company, who takes over and what evidence proves the handoff?
2. If a workload is compromised, can an attacker use that identity to decrypt another tenant?
3. During a KMS outage, does recovery depend on the same identity provider or same failed region?
4. If a KEK is compromised, why can failing over to a replica holding the same key material be dangerous?
5. If DEKs were partially rewrapped, how do you determine which object uses which wrapping key version?
6. If the audit sink is unavailable, do decrypt/export/recovery operations continue and why?
7. If historical signatures must remain verifiable after a signing key is revoked, how do verifiers establish trust at signing time?
8. If an exception expires before the system is remediated, what control prevents it from persisting indefinitely?
9. If policy states non-exportable yet KMS config allows export, where are the blocking controls in CI/CD and runtime?
10. What evidence shows that key destruction handled both backups and replicas?

## 21. References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-130: A Framework for Designing Cryptographic Key Management Systems](https://csrc.nist.gov/pubs/sp/800/130/final)
- [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [NIST SP 800-131A Rev. 2: Transitioning the Use of Cryptographic Algorithms and Key Lengths](https://csrc.nist.gov/pubs/sp/800/131/a/r2/final)
- [FIPS 140-3: Security Requirements for Cryptographic Modules](https://csrc.nist.gov/pubs/fips/140-3/final)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
