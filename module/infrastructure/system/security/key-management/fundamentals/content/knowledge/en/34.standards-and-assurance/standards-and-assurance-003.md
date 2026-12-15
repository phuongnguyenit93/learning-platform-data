# Key Management Policy According to NIST

A **key management policy** is an organization-level set of rules defining which keys are permitted, who is accountable, how keys must be protected, and which controls must govern activities across the key lifecycle. Policy establishes a common baseline so development, operations, security, audit teams, and service providers manage keys consistently.

NIST provides guidance and control frameworks for building such policies. Key publications include NIST SP 800-57 Part 1 on key management, SP 800-130 on designing Cryptographic Key Management Systems (CKMS), SP 800-152 on CKMS requirements for U.S. federal systems, SP 800-53 on security controls, and SP 800-131A on transitioning algorithms and key lengths. Organizations must determine which documents apply to their environment; not all NIST recommendations automatically become legal mandates for every organization.

Policy must connect data protection requirements with technical decisions: key generation, distribution, storage, usage authorization, cryptoperiods, rotation, backup, recovery, compromise handling, revocation, and destruction. A sound policy states mandatory outcomes and responsibilities; technical standards and operational procedures specify how to implement them in KMS, HSM, Java KeyStores, and applications.

## 1. Role of a Key Management Policy

Cryptographic keys are assets that can protect numerous data sets and services. If every team chooses its own algorithms, stores keys ad hoc, or sets arbitrary lifetimes, the organization risks duplicate-purpose keys, ownerless keys, overly broad access, uncontrolled backups, and data that cannot be decrypted after system changes.

A key management policy addresses these issues by:

- Defining the scope of systems, data, environments, and key types governed by the policy.
- Specifying roles, authorities, and responsibilities across every lifecycle phase.
- Setting minimum requirements for algorithms, key lengths, generation, storage, and usage.
- Controlling access, separation of duties, and approvals for privileged operations.
- Governing cryptoperiods, rotation, backup, recovery, compromise, revocation, and destruction.
- Ensuring key activities have auditing, monitoring, and audit-ready evidence.
- Managing exceptions, residual risks, and algorithm upgrade plans.

Policy should not merely say "all keys must be securely protected." Each requirement needs an applicability scope, accountable owner, verification method, and collectable evidence.

## 2. What Guidance Does NIST Provide for Key Management?

NIST publications serve distinct purposes and should be used appropriately:

| Publication | Role in Building Policy |
|---|---|
| **SP 800-57 Part 1 Rev. 5** | General guidance on key management: key types, intended uses, protection, cryptoperiods, backup, recovery, compromise, and destruction |
| **SP 800-130** | Framework for designing a Cryptographic Key Management System (CKMS), helping identify topics and requirements to consider during design |
| **SP 800-152** | Requirements for CKMS in U.S. federal systems; useful as an assurance reference when scope is appropriate |
| **SP 800-53 Rev. 5** | Catalog of security and privacy controls, including controls related to key management and cryptographic protection such as SC-12 and SC-13 |
| **SP 800-131A Rev. 2** | Guidance on transitioning cryptographic algorithms and key lengths as security strength or recommendations change |
| **FIPS 140-3** | Security requirements for cryptographic modules; may be mandated in environments or contracts requiring suitably validated modules |

SP 800-57 is the foundational source for crafting key management rules. SP 800-130 aids CKMS design; SP 800-152 targets federal contexts; SP 800-53 supports control mapping; SP 800-131A supports managing algorithm transitions. FIPS 140-3 evaluates cryptographic modules and does not replace an organization's overall key management policy.

## 3. Distinguishing Policy, Standard, Procedure, and Key Management Practices

Organizations should separate policy-level requirements from technical specifications and operational instructions to simplify change governance.

| Document | Question Answered | Example |
|---|---|---|
| **Policy** | What is mandatory and who is accountable? | Production keys must have an owner, centralized management, and auditing |
| **Standard** | What is the minimum technical baseline? | Approved algorithms, key lengths, modules, KDFs, nonces, and cryptoperiods |
| **Procedure / runbook** | Which steps execute the task? | Create key version, apply policy, canary, cutover, verify, and retire old key |
| **Key management practices** | How does the organization actually operate, protect, and control keys? | Description of KMS/HSM, authorization, backup, recovery, auditing, and incident handling |
| **Evidence / records** | How is compliance demonstrated? | Key inventory, approvals, audit events, rotation reports, and recovery tests |

Changing PBKDF2 iteration counts or provider configurations may require updating standards and procedures without rewriting policy. Conversely, allowing a new team to export private keys changes risk and authority, requiring review and approval at the policy level.

## 4. Scope and Key Classification

Policy must specify which keys fall under management, including keys generated and operated by applications, vendors, cloud KMS, or HSMs. Scope should encompass production, non-production, backup, disaster recovery, CI/CD, endpoints, devices, and third parties handling key material.

Keys should be classified across multiple dimensions:

- **By algorithm:** symmetric, asymmetric, key agreement, key wrapping, MAC, and signing keys.
- **By function:** DEK, KEK, master/root key, TLS key, code-signing key, certificate private key, HMAC key.
- **By sensitivity:** public keys, standard secret keys, high-impact keys, root keys, or system control keys.
- **By environment:** development, test, staging, production, and disaster recovery.
- **By owner:** application, service, tenant, business unit, or organization.

Not every secret is an encryption key. API tokens, database passwords, and OAuth client secrets also require management, though their storage policies may differ. Public keys and certificates may be distributed openly, yet their origin, integrity, and trust state must still be verified.

## 5. Roles and Separation of Duties

Policy must assign clear responsibilities. No single individual or workload should create, approve, export, use, and destroy high-impact keys without independent oversight.

| Role | Primary Responsibilities |
|---|---|
| Business/data owner | Define data, protection purpose, criticality, and availability requirements |
| Key owner | Accountable for the lifecycle of a key ID/version and confirming dependencies |
| Key custodian / KMS administrator | Operate key stores; create/provision/rotate/disable per policy |
| Security architect | Approve cryptographic design, classification, key hierarchy, and risk |
| Application/workload owner | Integrate APIs, manage metadata, and use keys strictly for intended purpose |
| Auditor | Inspect evidence, access permissions, audit trails, and exceptions |
| Incident responder | Coordinate compromise response, revocation, recovery, and investigation |

For sensitive operations such as exports, root key recovery, KEK policy changes, or irreversible destruction, policy may require dual control, quorum, or independent approval. Separation of duties must be enforced through IAM/policies, approval workflows, and auditing; merely listing role titles in a document is insufficient.

## 6. Rules for Key Generation and Algorithm Selection

Policy should mandate generating key material using cryptographic random sources and appropriate cryptographic modules/providers. Never use passwords, timestamps, unsuitable UUIDs, ordinary PRNGs, or business data as key material.

Requirements to standardize:

- Use only algorithms, modes, curves, key sizes, and parameters approved by the organization.
- Select security strength based on data type, required protection lifetime, and current guidance.
- Use CSPRNGs or key generation mechanisms supported by the provider/KMS/HSM.
- Separate keys by purpose; do not reuse a single key for encryption, MAC, wrapping, and signing unless explicitly allowed by the design.
- Use AEAD for data encryption where appropriate; manage nonces/IVs and authentication tags per algorithm requirements.
- Store sufficient metadata to identify algorithms, key versions, and data formats in the future.
- Maintain a crypto agility plan to swap algorithms or providers without losing data readability.

SP 800-131A supports evaluating whether to continue, restrict, or deprecate algorithms and key lengths. Policy should not hardcode a permanent algorithm list; maintain standards reviewed periodically alongside a transition process when recommendations evolve.

## 7. Key Distribution, Provisioning, and Storage

Keys must be distributed over authenticated, protected channels. For symmetric keys, ensure only authorized parties receive key material or invoke operations via KMS. For asymmetric keys, public keys may be distributed widely provided origin is authenticated; private keys require strict protection.

Policy should stipulate:

- Prefer KMS/HSM or centralized key management systems for production keys.
- High-value keys should be generated and kept inside suitable protection boundaries; consider non-exportable settings.
- Use envelope encryption for large-scale data encryption: DEKs encrypt payloads, KEKs protect DEKs.
- Never store plaintext key material in source code, repositories, images, logs, tickets, emails, or ordinary configuration files.
- Separate key material from ciphertext and metadata; protect KEKs independently from data storage locations.
- Do not share the same master secret across environments or tenants.
- Govern backups, replicas, and disaster recovery copies as sensitive key replicas.

A Java KeyStore may suit certain application-level storage scenarios, but its protecting password does not turn it into an HSM. When extraction resistance or centralized control is required, consider a KMS/HSM and corresponding provider.

## 8. Access Control and Key Usage

Policy must specify who may invoke which operations on which key ID/version. Grant permissions using least privilege and default deny; separate key administration permissions from key usage permissions.

Example action separation:

| Action | Permission Managed Separately |
|---|---|
| `Encrypt` / `Decrypt` | Workloads needing to encrypt or decrypt specific data types |
| `Sign` / `Verify` | Signing services and verifiers; private signing keys must be tightly controlled |
| `WrapKey` / `UnwrapKey` | DEK/KEK management services and approved migration workflows |
| `ExportKey` / `ImportKey` | Special migration or recovery workflows; prefer wrapped export and dual control |
| `Disable` / `Rotate` | Key custodians or authorized automation |
| `ScheduleDeletion` / `Destroy` | Privileged permission requiring dependency checks and independent approval |

Policies should constrain principal, resource, action, environment, tenant, region, purpose, and time window. A workload with `Decrypt` permission does not automatically gain `ExportKey`; reading metadata does not imply extracting key material. All allow/deny decisions must be audited.

## 9. Cryptoperiod and Rotation

A **cryptoperiod** is the time span during which a key may be used for a cryptographic purpose. Policy must define how to select cryptoperiods based on key type, algorithm, data volume, usage frequency, sensitivity, compromise likelihood, and retention requirements.

Do not apply a single duration to every key type. Keys encrypting bulk data, signing keys, KEKs, TLS keys, and authentication keys have distinct roles and risks. SP 800-57 provides guidance on key usage periods; organizations should establish concrete standards based on risk assessments and deployment environments.

Policy should specify:

- When to create a new version: periodic schedule, usage quota reached, algorithm change, owner change, or signs of compromise.
- When to stop using the old key for generating new data or signatures.
- Whether decrypting/verifying old data is permitted during the transition window.
- How dual-read/single-write, DEK rewrapping, or payload re-encryption works.
- Verification criteria before retiring and destroying the old key.
- How to roll back rotation upon failure, and conditions requiring forward recovery when the old key is no longer trusted.

For signing keys, consider both signature creation time and historical verification duration. For encryption keys, data may need decryption long after the key stops encrypting new records. Thus, end-of-use does not automatically mean immediate destruction.

## 10. Backup, Escrow, and Recovery

Losing a key can render data undecryptable or prevent services from signing/authenticating. However, key backups create extra sensitive copies that can expand compromise scope. Policy must define which keys are backed up, who can recover them, and how copies are protected.

Required provisions:

- Back up only keys with approved recovery requirements; do not export all keys by default.
- Protect backups with independent wrapping/encryption and store them in an appropriate control domain.
- Separate backup creation, backup access, and recovery execution permissions.
- Require dual control/quorum for root keys or wide-impact keys.
- Record key ID/version, timestamp, origin, checksum/fingerprint, and operator.
- Periodically test recovery in a controlled environment.
- Ensure backups, metadata, and wrapping keys coexist throughout the data protection lifetime.
- Destroy expired backups per retention and destruction policy.

Escrow or recovery keys can aid recovery but must be carefully designed. If one individual or system can recover every key, escrow becomes a single point of risk concentration. Policy must restrict purpose, number of approvers, scope, and auditing.

## 11. Handling Compromised Keys and Revocation

When key material exposure is suspected, the organization must scope affected data, workloads, copies, and operations. Policy must designate who activates incident response, emergency disable/revoke permissions, and how key replacement is coordinated.

Minimum workflow should include:

1. Identify key ID/version, key type, owner, detection time, and evidence.
2. Assess whether key material, wrapped keys, administrative credentials, or workload identities were exposed.
3. Block new operations with the compromised key per policy; revoke related permissions/sessions.
4. Generate a clean key and grant permissions to workloads needing continuity.
5. Evaluate data/ciphertexts protected by the old key; rewrap or re-encrypt as needed.
6. For signing keys/certificates, evaluate signatures, certificate revocation, and relying parties.
7. Preserve audits, logs, and forensic evidence.
8. Address copies in backups, replicas, temporary files, and third-party systems.
9. Destroy the key and copies per procedure after dependencies are resolved.
10. Document root cause, impact scope, and preventive actions.

Revoking permissions in KMS does not recall exported and copied key material. Rewrapping DEKs does not erase old wrapped DEKs obtained by an attacker. Policy must distinguish revoking system usage rights from handling copies that have left the trust boundary.

## 12. Destruction and Crypto-Erasure

Key destruction concludes the key lifecycle. Deleting an alias or metadata record does not prove key material was destroyed. Policy must specify destruction methods based on storage location and backup mechanisms.

Requirements to consider:

- Verify no data, archives, replicas, or backups still need the key for decryption.
- Identify all key material copies, wrapped keys, and copies in HSM/KMS backups.
- Revoke permissions, disable, or schedule deletion per provider state-machine semantics.
- Apply dual control for high-value keys or irreversible actions.
- Record destruction evidence: key ID/version, actor, approver, timestamp, method, and outcome.
- Check retention/legal holds and archival obligations before destruction.

**Crypto-erasure** can render data undecryptable by destroying the sole required encryption key. This is effective only if all key copies and recoverable backups are addressed; if even one copy of key material remains, data may still be decrypted. Evaluate crypto-erasure against the threat model and KMS/HSM evidence.

## 13. Auditing, Monitoring, and Assurance Evidence

Policy must mandate logging key lifecycle events: create, import, export, encrypt, decrypt, sign, unwrap, policy change, rotate, disable, revoke, recovery, and destroy.

Minimum audit event fields should include:

- Principal/workload and authenticated identity.
- Key ID, version, key type, and owner.
- Action, decision, outcome, timestamp, and request/correlation ID.
- Policy or approval applied to privileged operations.
- Denial reasons, errors, and completion status.

Never log key material, private keys, passwords, PINs, tokens, or plaintext. Audit logs must be integrity-protected, administered separately, retained per policy, and monitored for dropped or delayed pipeline events.

Assurance evidence may include key inventory, policy versions, approval records, access reviews, audit events, rotation reports, recovery tests, destruction certificates/records, incident reports, and KMS/HSM configuration checks. Every policy requirement should have at least one verification method and one accountable owner.

## 14. Vendor Management, Cloud KMS, and Shared Responsibility

When using cloud KMS/HSM or external key management services, policy must define responsibility boundaries between the organization and the provider.

Questions to answer:

- Who controls root keys, wrapping keys, and key metadata?
- Which KMS/HSM generates the keys, and does the module hold required certification/validation?
- What key material or administrative actions can the provider access?
- Can audit logs be exported to an independent storage account?
- Are non-exportable keys, dual control, backup, replication, and recovery supported?
- How are keys migrated when switching providers or ending a contract?
- Who is responsible for notifying of compromises, outages, or service changes?
- In which regions/jurisdictions are data and keys stored per contract?

Do not assume the provider bears full responsibility merely because they operate the HSM. The organization remains responsible for principals, policies, workloads, data, access permissions, and service configuration under the shared responsibility model.

## 15. Exceptions and Risk Acceptance

A legacy system may lack KMS support, a partner may require a specialized key format, or a legacy algorithm may be temporarily needed to read archived data. Policy needs an explicit exception workflow rather than silently bypassing controls.

An exception request should record:

- Policy rule that cannot be met and rationale.
- Affected systems, data, key IDs/versions, and scope.
- Risks, likelihood, and impact.
- Compensating controls, access restrictions, and enhanced monitoring.
- Accountable owner and authorized risk-accepting authority.
- Start date, expiration date, and remediation plan.
- Early revocation triggers if an incident occurs.

Exceptions must not be indefinite. Each renewal requires re-evaluating risk and evidence. Never use exceptions to legitimize key exports or unapproved algorithms indefinitely without a transition plan.

## 16. Translating Policy into Configuration and Automation

Policy takes effect only when translated into enforceable controls. Portions of requirements can be expressed via policy-as-code, CI/CD guardrails, KMS configurations, and approval workflows.

The following example is a provider-agnostic illustration:

```yaml
keyPolicy:
  scope: production
  defaultDecision: DENY
  key:
    classification: HIGH
    ownerRequired: true
    allowedAlgorithms:
      - AES-256-GCM
      - RSA-OAEP-SHA-256-3072
      - RSASSA-PSS-SHA-256-3072
  storage:
    managedKmsRequired: true
    nonExportableByDefault: true
  permissions:
    separateCryptoAndExport: true
    exportRequiresApproval: true
    wrappedExportPreferred: true
  lifecycle:
    cryptoperiodProfileRequired: true
    rotationPlanRequired: true
    recoveryTestRequired: true
    destructionApprovalRequired: true
  audit:
    logKeyOperations: true
    logSecretMaterial: false
    immutableArchiveRequired: true
```

This illustrates how to express requirements; it is not an official NIST YAML schema or specific KMS policy syntax. The RSA names in the example already bind scheme and purpose: OAEP for appropriate key-wrapping/data encryption, PSS for signatures; never use RSA to directly encrypt large payloads. Organizations must translate these fields into concrete controls, validate them with automated tests, and verify them on the KMS/HSM. If policy-as-code specifies `nonExportableByDefault` yet keys are created as exportable, the guardrail is not enforced.

Automation should include approval gates for export, recovery, and destruction; idempotency for rotation; checkpoints for migrations; alerts when keys lack owners or near cryptoperiod expiration; and evidence for every policy change. Sensitive operations require independent auditing and fail-closed mechanisms.

## 17. Measuring Policy Compliance

Organizations need metrics to verify whether policy is applied in practice. Useful metrics include:

- Percentage of keys with complete owner, classification, purpose, and key version metadata.
- Percentage of production keys stored inside approved KMS/HSM.
- Number of exportable keys and export counts by key type.
- Percentage of key versions past cryptoperiod or lacking a rotation plan.
- Number of principals with wildcard or broad export permissions.
- Percentage of privileged actions with approvals and audit events.
- Success rate of recovery tests and rotation tests.
- Number of compromised keys, incidents, and time to revoke access.
- Number of retired keys with unresolved dependencies.
- Number of open, expiring, or overdue exceptions.

Metrics require definitions, data sources, owners, reporting cadences, and action thresholds. Do not let an aggregate percentage mask high-risk key groups; break metrics down by key classification, environment, owner, and key type.

## 18. Policy Review and Updates

Key management policy must be reviewed periodically and upon major changes. Triggers may include:

- Changes in NIST or adopted standards recommendations.
- Algorithms, key sizes, or cryptographic modules losing approval.
- Cloud/KMS/HSM migrations or multi-tenant architecture changes.
- Incidents, audit findings, or vulnerabilities affecting key management.
- Regulatory, contractual, data, or retention requirement changes.
- New key types, workloads, or use cases.

Each policy version needs an owner, approver, effective date, changelog, scope, and next review date. When updating policy, assess impacts on key inventory, applications, older ciphertexts, backups, certificates, workloads, and recovery procedures.

## 19. Sample Key Management Policy Structure

A formal policy document may be structured as follows:

1. **Purpose:** protection objectives and outcomes to achieve.
2. **Scope:** covered systems, data, environments, personnel, and providers.
3. **References:** applicable NIST publications, internal standards, contracts, and laws.
4. **Definitions:** key, key material, DEK, KEK, cryptoperiod, compromise, revoke, and destroy.
5. **Governance:** owner, custodian, approver, auditor, and incident responder.
6. **Key classification:** key types, sensitivity levels, purpose, and owner.
7. **Cryptographic requirements:** algorithms, key lengths, generation, providers, and crypto agility.
8. **Lifecycle controls:** create, distribute, activate, use, rotate, retire, revoke, and destroy.
9. **Storage and access:** KMS/HSM, KeyStore, exportability, IAM, least privilege, and dual control.
10. **Backup and recovery:** backup scope, escrow, quorum, recovery testing, and retention.
11. **Compromise response:** detection, containment, key replacement, data handling, and investigation.
12. **Audit and monitoring:** events, log integrity, alerts, retention, and evidence.
13. **Third-party management:** shared responsibility, assurance, and exit plans.
14. **Exceptions:** approvals, compensating controls, expiration, and risk acceptance.
15. **Compliance and review:** metrics, audits, owners, and update schedules.

## 20. NIST-Based Key Management Policy Evaluation Checklist

- Policy has a clear owner, scope, version, and approval.
- Applicable NIST publications/standards and applicability boundaries are specified.
- Key inventory records owner, purpose, classification, algorithm, and version.
- Key owner, custodian, approver, and auditor roles are properly separated.
- Rules exist for generation, distribution, storage, and cryptographic modules.
- Algorithms, key sizes, and parameters are reviewed against current guidance.
- Permissions for encrypt/decrypt/sign/wrap/export/disable/destroy are separated.
- Cryptoperiod, rotation, retirement, and rollback/forward recovery rules exist.
- Backup, escrow, recovery, and destruction are controlled and rehearsed.
- Compromise response and revocation procedures exist.
- Audits log key operations, protect integrity, and exclude key material.
- KMS/HSM and providers have defined responsibilities, assurance evidence, and exit plans.
- Exceptions have risk-accepting authority, compensating controls, and expiration dates.
- Policy is enforced through configurations, automation, and periodic testing.
- Metrics, review cycles, and compliance evidence are defined.

A NIST-aligned key management policy provides the governance foundation to convert cryptographic guidance into accountability, rules, and verifiable evidence. SP 800-57 guides protecting keys across the lifecycle; SP 800-130 and SP 800-152 support CKMS design for appropriate scopes; SP 800-53 aids control mapping; SP 800-131A supports algorithm transitions. Policy takes real effect only when translated into standards, procedures, IAM/KMS/HSM policies, automation, auditing, and testing with accountable owners.

## References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-130: A Framework for Designing Cryptographic Key Management Systems](https://csrc.nist.gov/pubs/sp/800/130/final)
- [NIST SP 800-152: A Profile for U.S. Federal Cryptographic Key Management Systems](https://csrc.nist.gov/pubs/sp/800/152/final)
- [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final)
- [NIST SP 800-131A Rev. 2: Transitioning the Use of Cryptographic Algorithms and Key Lengths](https://csrc.nist.gov/pubs/sp/800/131/a/r2/final)
- [FIPS 140-3: Security Requirements for Cryptographic Modules](https://csrc.nist.gov/pubs/fips/140-3/final)
