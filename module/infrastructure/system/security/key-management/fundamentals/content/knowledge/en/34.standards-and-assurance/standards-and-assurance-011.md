# Security Review of a Key System

A **security review of a key system** is a systematic evaluation determining whether the architecture, configuration, processes, and operational evidence of a cryptographic key management system protect keys across their entire lifecycle. The review must inspect how keys are generated, provisioned, stored, used, backed up, recovered, rotated, revoked, and destroyed—while verifying identities, access permissions, algorithms, KMS/HSM, consuming applications, auditing, and recoverability.

A key system can employ strong algorithms yet remain insecure if private keys are exported arbitrarily, service accounts hold overly broad privileges, backups fail to restore, audit logs can be deleted, or applications silently fall back to software providers when HSMs fail. Consequently, security reviews must evaluate both design and actual system operation. Outputs consist of evidence-backed findings, risk ratings, accountable owners, remediation deadlines, and retest verification criteria.

This lesson sits within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Standards and Assurance**. It links security reviews across symmetric/asymmetric cryptography, digital signatures, certificates/PKI, KMS/HSM, envelope encryption, access control, auditing, and key management standards.

## 1. Objectives of a Security Review

A thorough review must answer:

- Does the organization know every key, secret, and system within scope?
- Does each key have a clear owner, purpose, classification, consumer list, and cryptoperiod?
- Do algorithms, key sizes, curves, modes, and parameters comply with policy?
- How strongly is key material protected, and can it be exported?
- Who can create, use, administer, back up, restore, rotate, or destroy keys?
- Do the KMS/HSM and applications enforce policy accurately?
- Can anomalous key usage be detected and investigated?
- Can data be recovered if a KMS/HSM, region, or operator is unavailable?
- Can compromised keys be revoked/rotated while bounding impact?
- Does evidence prove controls operate effectively in practice?

The goal is not merely confirming policy documents exist. Reviews verify whether policies are configured, enforced, monitored, and tested.

## 2. Distinguishing Security Review, Audit, and Certification

These activities are related yet serve distinct objectives:

| Activity | Primary Focus | Typical Deliverables |
|---|---|---|
| Security review | Evaluate design, configuration, threats, and control effectiveness | Findings, risks, remediation plan |
| Internal audit | Independently evaluate compliance with policies/procedures and evidence | Audit observations, nonconformities, action tracking |
| Compliance assessment | Compare controls against standards or applicable mandates | Control status, evidence, gaps |
| Penetration test | Attempt to exploit attack paths within authorized scope | Exploit paths, impact, and recommendations |
| Cryptographic module validation | Evaluate a module under a specific validation program | Validation status of module/configuration |
| Certification/attestation | Formal confirmation under a specific scheme, scope, and assessor | Certificate or attestation with defined scope |

An HSM using a FIPS 140-3 validated cryptographic module does not automatically make the entire key system compliant or secure. Applications, IAM, key policies, backups, operator workflows, and deployment configs still require review.

## 3. Defining System Scope and Boundaries

Before assessing, precisely define:

- Protected business services, data, and environments.
- KMS, HSMs, cloud accounts/projects, regions, and security domains.
- Software keystores, PKCS#11 providers, Java KeyStores, and trust stores.
- Certificate authorities, PKI, TLS termination, and code-signing systems.
- Secret managers, identity providers, and workload identities.
- Backups, archives, recovery vaults, replication, and offline media.
- Applications, batch jobs, pipelines, and services consuming keys.
- Vendors, operators, and external trust boundaries.
- Tenants, data residency, and relevant legal/contractual mandates.

Boundaries must depict both key material flows and permission flows. For instance, an application may never receive a private key yet hold permission to ask the HSM to sign—that remains a key-usage path requiring review.

## 4. Building an Inventory Before Review

You cannot thoroughly assess a system without knowing where keys and consumers reside. Inventory should capture:

| Field | Required Details |
|---|---|
| Key ID/version | Stable identifier and version |
| Key type | Symmetric, private, public, DEK, KEK, signing, or MAC |
| Algorithm/profile | Algorithm, key size/curve, and relevant parameters |
| Purpose | Encryption, signing, TLS, backup, wrapping, etc. |
| Owner | Accountable team |
| Consumer | Applications, workloads, tenants, or data sets using the key |
| Backend | KMS, HSM, software keystore, or OS store |
| Exportability | Non-exportable, wrapped-only, or policy-controlled exportable |
| Lifecycle | Created, active, decrypt-only, disabled, revoked, pending destruction |
| Cryptoperiod | Usage duration and rotation/review milestones |
| Backup/recovery | Backup domain, key version dependencies, and restore procedures |
| Classification | Sensitivity level and business criticality |

Reconcile inventory against API/resource inventories, live applications, backup catalogs, and certificate inventories. Ownerless keys, versions with unknown consumers, or consumers lacking valid key references require investigation.

## 5. Building a Threat Model

Threat modeling focuses reviews on how keys could be exposed, misused, or lose recoverability. Identify:

- Protected assets: key material, wrapped keys, key metadata, policies, audit evidence, and dependent data.
- Threat actors: external attackers, insiders, compromised workloads, operators, vendors, or malware.
- Trust boundaries: application-to-KMS, admin-to-HSM, cloud accounts, regions, CI/CD, and backup storage.
- Entry points: APIs, management consoles, SDKs, PKCS#11, keystore files, pipelines, and recovery workflows.
- Abuse cases: exporting keys, granting decrypt access, altering policies, forging certificates, deleting backups, or disabling audits.
- Impact: confidentiality, integrity, authenticity, availability, and recoverability.

~~~mermaid
flowchart TD
    A["Threat actor / compromised workload"] --> B["Identity and network boundary"]
    B --> C["KMS / HSM / keystore"]
    C --> D["Key operations"]
    D --> E["Application data / signatures"]
    F["Admin and policy plane"] --> C
    G["Backup and recovery"] --> C
    H["Audit and monitoring"] --> I["Detection / response"]
    C --> H
    D --> H
    F --> H
    G --> H
~~~

Threat models must include availability scenarios: KMS outages, region loss, operator departures, lost recovery shares, or premature key-version deletion. A system may prevent key leakage yet still fail if legitimate data becomes undecryptable.

## 6. Reviewing Architecture and Cryptographic Boundaries

Evaluate where keys are generated, processed, and stored:

- Are keys generated inside the KMS/HSM or generated in applications and imported?
- Does plaintext key material ever traverse processes, networks, disks, or logs?
- Does the HSM keep keys non-exportable per use case?
- Does the KMS execute operations directly or only manage wrapping keys?
- How long do DEKs remain in memory, and are they cached?
- Could software providers become unintended fallbacks?
- Do trust boundaries mutually authenticate and encrypt channels?
- Are key handles/references mistaken for actual key material?

Draw data-flow diagrams for key material and control-flow diagrams for requests/authorization. Distinguish plaintext keys, wrapped keys, public keys, certificates, key handles, and metadata—each carries different protection rules.

## 7. Reviewing Cryptographic Algorithms and Parameters

Compare live configurations against security standards and use cases:

- Symmetric encryption: algorithm, key size, mode, nonce/IV, and authentication tag.
- Asymmetric encryption: key type, size/curve, padding, and parameter profiles.
- Digital signatures: signature algorithm, digest, PSS/ECDSA parameters, and verification policy.
- MAC: algorithm, key size, and tag comparison method.
- Key derivation: KDF, salt, context, and work factor.
- Randomness: entropy source and `SecureRandom`/provider used.
- Key wrapping: algorithm, integrity/authentication, and context binding.
- Certificates: key usage, extended key usage, subject/SAN, issuer, and validity.

Do not inspect algorithm names alone. For example, AES-GCM requires per-key unique nonces and verified tags; RSA-PSS requires consistent parameters between signing and verification; OAEP requires appropriate digest/MGF parameters. A generic transformation string can mask differences across providers.

Reviews must also catch legacy algorithms, unpinned defaults, unstable provider ordering, or unapproved fallbacks.

## 8. Reviewing Key Generation and Provisioning

Check:

- Key generation uses approved CSPRNGs/entropy sources.
- Keys are generated on the right backend, key type, size/curve, and purpose.
- Imported keys have verified provenance, integrity, and appropriate dual control.
- Key ID, alias, owner, and consumers are registered.
- Key attributes—such as sensitive, extractable, and allowed mechanisms—match policy.
- Provisioning workflows never put key material in tickets, chat, or repositories.
- Environments have separate keys or policy-mandated isolation boundaries.
- Keys are provisioned to workloads using tightly scoped identities.

Never share a single key across incompatible purposes purely for convenience. Any exception requires explicit threat analysis, owner, and approval.

## 9. Reviewing Key Material Storage and Protection

Evaluate protection layers:

- HSM/KMS protection levels and validation status where applicable.
- Software keystore encryption, passwords/KDFs, and filesystem permissions.
- Key non-exportability and export/unwrap permissions.
- Separation of key material from ciphertext backups and protecting passwords.
- Memory, heap dumps, crash dumps, swap, and temporary files.
- Key replication, caching, and session lifetimes.
- Administrative permissions over storage, HSM partitions, and security domains.
- Physical media and recovery share protection.

Reject claims that "a key is safe because the file is encrypted" if the password sits next to the file, read permissions are broad, or temp files are left behind. For HSMs, review device configuration, firmware, partitions, operator roles, and backup domains.

## 10. Reviewing IAM and Separation of Duties

Key systems must separate permissions:

| Role | Potentially Needed Permissions | Restricted Permissions |
|---|---|---|
| Runtime workload | Purpose-aligned operations like encrypt/decrypt/sign | Key admin, export, policy updates, destroy |
| Key administrator | Create keys, metadata, and policies per workflow | Using business keys unless explicitly needed |
| Security approver | Approve sensitive actions | Self-executing and self-approving the same change |
| Backup operator | Scoped backup/restore | Exporting plaintext or reading unneeded data |
| Auditor | Read evidence and policies | Modifying keys, policies, or audit logs |
| Emergency operator | Temporary incident permissions | Permanent, overly broad permissions |

Review least privilege, MFA, workload identity, session durations, role assumption, break-glass, dual control, and access reviews. Verify effective permissions via policy/IAM APIs rather than trusting role descriptions alone.

## 11. Reviewing KMS/HSM and Providers

For KMS, verify:

- Key policies, IAM policies, and grants.
- Regions, replication, key versions, and aliases.
- Key states, rotation, deletion windows, and protection levels.
- Encryption context/conditions and operation permissions.
- Audit events, quotas, throttling, and service dependencies.

For HSMs, verify:

- Module/model, firmware, and security configurations.
- Partitions, roles, authentication, quorums, and operator ceremonies.
- Key attributes, object access, and allowed mechanisms.
- Backup/restore domains, replication, and tamper responses.
- Vendor support, lifecycle, and hardware replacement procedures.

For Java/JCA providers, verify:

- Provider name/version and provider precedence order.
- KeyStore type and actual backend.
- Transformations, algorithm parameters, and default behaviors.
- Whether `Key` objects are opaque handles or exportable objects.
- Exception/fallback behavior when providers are unavailable.
- Compatibility matrices across JDK/provider upgrades.

## 12. Reviewing Envelope Encryption

For envelope encryption, evaluate the entire DEK/KEK relationship:

1. DEKs are generated by KMS or CSPRNG per approved architecture.
2. Plaintext DEKs exist in memory strictly for needed scope.
3. KEKs inside KMS/HSM wrap DEKs.
4. Ciphertext, wrapped DEKs, and metadata are stored consistently.
5. Encryption context/AAD binds the right tenant, object, or purpose.
6. Unwrap rights are granted strictly to necessary workloads.
7. DEK caches enforce clear TTLs, scope, and revocation handling.
8. KEK rotation has rewrap workflows; DEK rotation has re-encryption workflows.

~~~mermaid
flowchart TD
    A["Application identity"] --> B["KMS/HSM: GenerateDataKey"]
    B --> C["Plaintext DEK in memory"]
    B --> D["Wrapped DEK"]
    C --> E["AEAD encrypt data"]
    E --> F["Ciphertext + authenticated metadata"]
    D --> G["Key reference and version"]
    F --> H["Data store"]
    G --> H
    B --> I["KMS audit"]
    E --> J["Application audit"]
~~~

Reviews must confirm applications never write plaintext DEKs to disk/logs, never bypass AEAD tags, and cannot let one tenant use another tenant's wrapped DEK.

## 13. Reviewing Key Lifecycle and Cryptoperiods

Inspect procedures and evidence for every state:

- Creation and activation.
- Distribution/provisioning.
- Active usage and usage monitoring.
- Rotation and version migration.
- Deactivation or decrypt-only states.
- Revocation and consumer updates.
- Backup, recovery, and retention.
- Destruction/zeroization.

Cryptoperiods depend on key type, purpose, algorithm, data volume, exposure, and applicable standards. Never apply one fixed interval to all keys. Reviews must compare internal policy against standard guidance and verify rotation jobs actually complete.

Older key versions may still be needed for historical data or backup decryption. Never destroy before inventory confirms dependencies are cleared and recovery tests pass.

## 14. Reviewing Backup, Restore, and Disaster Recovery

A secure key system must recover under defined conditions. Verify:

- Key backups follow policy and backend/vendor procedures.
- Wrapped backup packages and wrapping keys are separated.
- Backup storage enforces encryption, access controls, immutable retention, and account isolation.
- Older key versions remain retained while ciphertexts/backups depend on them.
- Recovery shares/quorums are controlled and custodians are inventoried.
- Restore runbooks include approvals, temporary identities, and auditing.
- Restore tests include outcomes, durations, and evidence.
- KMS/HSM outages or regional failures have rehearsed playbooks.
- Temporary plaintext and sessions are cleaned up after restores.

Having backups does not prove recoverability. Reviews must inspect an actual restore performed in a controlled environment.

## 15. Reviewing Certificates, PKI, and Trust

Evaluate:

- CA hierarchy, trust anchors, and issuance permissions.
- CSR approvals, certificate profiles, and identity bindings.
- Key usage/EKU, SAN, issuer, and validity.
- Certificate renewal, revocation, and CRL/OCSP distribution.
- Private key protection and non-exportability.
- TLS hostname verification and algorithm constraints.
- Certificate inventory, expiry monitoring, and consumer migration.
- Code-signing key custody and release approvals.

Public certificates do not require secrecy like private keys, yet integrity, issuer trust, and identity binding are critical. Revoking a certificate does not automatically destroy the private key; review both processes.

## 16. Reviewing Applications and Cryptographic Integration

Examine how applications invoke keys:

- Call only permitted operations for the assigned purpose.
- Never hardcode passwords, tokens, or key material.
- Never log secrets, plaintext DEKs, or private keys.
- Verify ciphertext/tags before using plaintext.
- Pin algorithms/parameters where needed; avoid unintended defaults.
- Manage nonces/IVs per mode requirements.
- Never fall back to out-of-policy providers or keys.
- Handle exceptions, timeouts, throttling, and KMS outages properly.
- Avoid holding key objects or credentials longer than necessary.
- Maintain tests for rotation, revocation, provider upgrades, and restores.

Review code, configurations, runtime telemetry, and test outcomes. Clean source code does not suffice if production configs differ or runtime loads a different provider.

## 17. Reviewing Auditing, Logging, and Monitoring

Auditing must cover:

- Key generation/import, policy updates, and permission grants.
- Encrypt/decrypt/sign/verify/wrap/unwrap.
- Exports, backups, restores, rotations, revocations, and destructions.
- Denied requests and technical errors.
- Break-glass access, key ceremonies, and audit config changes.

Each event needs principal, key ID/version, operation, timestamp, outcome, policy decision, and request/correlation ID where possible. Never log key material, passwords, PINs, tokens, or sensitive plaintext.

Review log shipping to isolated storage domains, immutability/WORM where appropriate, separation of emit/read/configure/delete rights, and alerts if audit pipelines halt or drop events. Verify detections for anomalous exports, spikes in decrypt/sign volume, and newly expanded privileges.

## 18. Reviewing Threat Response and Compromise Handling

A key system needs clear workflows when keys or principals are compromised:

1. Identify key ID/version, key type, and consumers.
2. Determine invoked operations and suspected exposure timeframe.
3. Isolate principals/sessions and block unneeded operations.
4. Disable/revoke keys per policy with impact assessment.
5. Issue new keys and update consumers.
6. Rewrap DEKs or re-encrypt data if needed.
7. Revoke and reissue certificates if private keys are involved.
8. Inspect backups, artifacts, caches, and exported copies.
9. Preserve audit evidence and chain of custody.
10. Verify old keys are no longer used outside permitted bounds.

Review tabletop exercises or incident drills to validate owners, decision authorities, action ordering, and recovery times.

## 19. Reviewing Availability and Failure Handling

Evaluate KMS/HSM as critical dependencies:

- Timeouts, bounded retries, exponential backoff, and jitter.
- Circuit breakers, bulkheads, and bounded queues.
- Distinct handling for unavailable, throttled, denied, invalid requests, and key states.
- Fail-closed behavior for operations failing policy verification or execution.
- Graceful degradation for key-independent functionality.
- DEK caching only if policy permits, with clear TTL/scope/revocation rules.
- Multi-region failover preserving exact key identities and policies.
- Recovery traffic protection to prevent thundering herds upon restoration.

Reject automatic fallback to software keys, weak algorithms, or skipped data verification. Reviews must inspect test evidence, not just paper runbooks.

## 20. Evidence to Collect

Evidence must enable another reviewer to reproduce conclusions. Examples:

| Topic | Suitable Evidence |
|---|---|
| Inventory | Sanitized metadata exports, owner and consumer mappings |
| Architecture | Data-flow diagrams, trust boundaries, key hierarchies |
| Crypto policy | Standards, algorithm profiles, key attribute reports |
| KMS/HSM | Key policies, IAM policies, module/config evidence |
| Access | Role/grant listings, access reviews, and approvals |
| Lifecycle | Rotation job history, key states, and destruction records |
| Backup/DR | Backup catalogs, restore test reports, and recovery runbooks |
| PKI | CA policies, certificate inventories, revocation evidence |
| Application | Code/config reviews, provider lists, and integration tests |
| Audit | Redacted sample events, retention configs, and SIEM alerts |
| Operations | Incident exercises, outage tests, and remediation records |

Prefer direct, timestamped system exports. Single screenshots often lack context; accompany them with resource IDs, environments, queries/filters, and collection timestamps. Never collect raw key bytes or secrets as evidence.

## 21. Review Execution Methodology

Reviews can proceed through these steps:

1. **Scope:** define services, data, environments, providers, and applicable standards.
2. **Inventory:** gather keys, consumers, owners, and dependencies.
3. **Architecture:** inspect data flows, trust boundaries, and threat models.
4. **Control mapping:** link requirements to controls, owners, and evidence.
5. **Configuration review:** check KMS/HSM, IAM, algorithms, lifecycle, and auditing.
6. **Operational review:** interview owners; inspect runbooks, rotation, backups, and incidents.
7. **Technical validation:** run safe tests, read-only checks, and approved fault injections.
8. **Evidence analysis:** verify currency, integrity, and evidence scope.
9. **Findings:** document gaps, impact, likelihood, root causes, and risks.
10. **Remediation:** align on owners, deadlines, plans, and verification criteria.
11. **Retest:** verify observed post-remediation state and evidence.

~~~mermaid
flowchart TD
    A["Scope and criteria"] --> B["Inventory and architecture"]
    B --> C["Threat model and control mapping"]
    C --> D["Configuration and operation review"]
    D --> E["Technical validation"]
    E --> F["Evidence and findings"]
    F --> G["Risk treatment plan"]
    G --> H["Remediation"]
    H --> I["Retest and close"]
~~~

## 22. Control and Evidence Matrix

A matrix prevents fragmented reviews:

| Control Objective | Assessment Question | Evidence |
|---|---|---|
| Key ownership | Does every key have an owner and purpose? | Inventory, owner attestations |
| Strong cryptography | Are algorithms/profiles approved? | Crypto standards, config reports |
| Key protection | Is key material protected and export restricted? | HSM/KMS attributes, policies |
| Least privilege | Do principals hold strictly needed operations/scope? | IAM/KMS policies, access reviews |
| Lifecycle | Are rotation/revocation/destruction executed? | Job history, key states, records |
| Recovery | Do backups restore cleanly? | Restore tests, DR evidence |
| Auditability | Are operations and permission changes logged? | Sample events, pipeline health |
| Incident response | Can key compromises be contained? | Runbooks, exercises, incident records |
| Change control | Do changes have approvals and rollbacks? | Change tickets, IaC reviews |
| Provider assurance | Do modules/backends meet requirements? | Validation certificates, configurations |

Each control should receive a status—effective, partially effective, ineffective, not applicable, or not verified—with rationale and evidence references. Never mark effective merely because a policy exists.

## 23. Standards and Framework References

The publications below help build review criteria:

| Document | Relevant Scope | Role in Reviews |
|---|---|---|
| NIST SP 800-57 Part 1 Rev. 5 | General key management guidance | Key classification, lifecycle, protection, cryptoperiods, and usage |
| NIST SP 800-152 | Framework for Cryptographic Key Management Systems | Evaluating CKMS requirements and components |
| NIST SP 800-53 Rev. 5 | Security/privacy controls | Referencing AC, AU, CM, CP, SC, and CA controls |
| FIPS 140-3 | Security requirements for cryptographic modules | Verifying module validation and evaluated configurations |
| ISO/IEC 27001:2022 Annex A | Information security controls | Checking cryptography use, logging, monitoring, access, and backup |
| ISO/IEC 27002:2022 | Control implementation guidance | Designing procedures and operational measures |
| PCI DSS v4.0.1 | Protecting account data in PCI-scoped environments | Checking key management rules when systems lie in PCI scope |
| SOC 2 Trust Services Criteria | Assurance over security, availability, confidentiality, and related criteria | Structuring evidence and evaluating controls per engagement scope |

Examples of NIST SP 800-53 Rev. 5 mappings include SC-12 (Cryptographic Key Establishment and Management), SC-13 (Cryptographic Protection), AC-2 (Account Management), AC-3 (Access Enforcement), AC-6 (Least Privilege), AU-2 (Event Logging), AU-9 (Protection of Audit Information), CP-9 (System Backup), CP-10 (System Recovery), CM-6 (Configuration Settings), RA-3 (Risk Assessment), and CA-2 (Control Assessments). Mappings must be verified against the control catalog and system tailoring applied. NIST SP 800-152 is a profile for Cryptographic Key Management Systems in U.S. federal contexts; outside that context, select appropriate profiles/controls rather than treating every mandate as universally binding.

ISO/IEC 27001:2022 includes controls such as 8.24 (Use of cryptography), 8.15 (Logging), 8.16 (Monitoring activities), 5.17 (Authentication information), 5.18 (Access rights), 8.9 (Configuration management), 8.13 (Information backup), and 8.25 (Secure development life cycle). In PCI DSS v4.0.1, Requirement 3.6 focuses on protecting cryptographic keys used to protect stored account data; Requirement 3.7 requires defining and implementing key management policies and procedures covering the key lifecycle. Apply PCI mappings only when systems fall within respective PCI scope.

Standard versions, control wording, applicability, and assessment mandates may change. Before using them as audit/compliance criteria, confirm active official editions, contracts, regulatory scope, and organizational tailoring.

## 24. FIPS Validation Does Not Prove the Entire Key System is Secure

FIPS 140-3 sets requirements for cryptographic modules, and CMVP evaluates modules under defined configurations and scopes. During reviews:

- Verify exact module, version, firmware/software, and operational environment.
- Confirm validation status and certificate details from authoritative sources.
- Verify deployments use the exact validated configuration.
- Inspect the module's Security Policy, approved modes, and usage limits.
- Inspect how applications connect to and invoke the module.
- Evaluate key policies, IAM, backups, audits, and operational procedures outside the module.

Never claim an entire application or key management process is FIPS certified merely for using a validated module. Module validation is one component piece of evidence; system-level assurance requires broader review.

## 25. Classifying Findings and Assessing Risk

Each finding should record:

- ID, title, and control objective.
- Asset/key ID, environment, and owner.
- Expected state and observed state.
- Evidence references and observation timestamp.
- Threat scenario and root cause.
- Impact on confidentiality, integrity, availability, authenticity, or recoverability.
- Likelihood, exposure, and blast radius.
- Existing compensating controls.
- Risk rating and remediation deadline.

Example severity tiers:

| Tier | Example | Response |
|---|---|---|
| Critical | Production private key exported in plaintext out of policy; KEK compromise; zero recovery path for critical data | Immediate incident/containment, escalation, and risk owner |
| High | Overly broad decrypt/export rights; auditing disabled; overdue key version still signing | Prioritize remediation, tight deadline, close tracking |
| Medium | Delayed rotation within compensating bounds; overdue restore test; expiring certificate | Remediation plan with owner and deadline |
| Low | Missing inventory metadata fields without direct operational impact | Planned updates and governance improvement |

Risk ratings must reflect impact, likelihood, exposure, key criticality, and evidence reliability. Never downgrade severity merely because exploitation has not been seen; missing logs can blind visibility.

## 26. Example Finding

**Finding:** Production workload holds KEK export permissions incompatible with its purpose.

| Field | Illustrative Content |
|---|---|
| Asset | `production/customer-data-kek` |
| Expected | Only encrypt/decrypt via KMS; export denied |
| Observed | Role `customer-api-runtime` holds export operation permission |
| Evidence | KMS policy snapshot, IAM grants, and policy-change events |
| Threat | Compromised workload could create key copies or wrapped exports outside workflow |
| Impact | Could affect data protected by the KEK and dependent backups |
| Rating | High or Critical depending on practical exportability and exposure |
| Root cause | Policy reuses shared role for runtime and administration |
| Remediation | Separate roles, revoke export grant, audit export history, rotate/rewrap if needed |
| Retest | Verify runtime export is denied and legitimate encrypt/decrypt still succeeds |

Findings must preserve sufficient evidence for another reviewer to reproduce conclusions. Never attach key material or wrapped packages to tickets.

## 27. Exceptions and Risk Acceptance

Not every gap can be fixed immediately. Exceptions require:

- Related finding/control ID.
- Technical or business justification.
- Authorized risk owner.
- Explicit scope: keys, principals, operations, environments, and data.
- Compensating controls.
- Start date and expiration date.
- Approvals and evidence.
- Remediation plan or formal risk acceptance decision.

Never approve indefinite exceptions for broad export permissions, disabled auditing, or unrecoverable keys. Upon expiration, re-verify state and reopen findings if gaps remain.

## 28. Remediation and Retesting

Remediation must address root causes:

1. Identify the policy/config/code/process creating the gap.
2. Assess dependencies and blast radius.
3. Prepare change plan, approvals, rollback, and recovery.
4. Apply changes under least privilege.
5. Verify legitimate operations continue working.
6. Verify prohibited operations are genuinely denied.
7. Collect fresh observed state and audit events.
8. Run backup/restore or rotation tests if affected.
9. Update inventory, runbooks, and control evidence.
10. Independently retest and close findings once evidence suffices.

Never close a finding simply because a ticket was marked resolved. Verify actual state and inspect side effects such as broken historical decryption.

## 29. Security Review Frequency and Triggers

Reviews may occur:

- Before launching a new key system or key purpose into production.
- When changing KMS/HSMs, providers, algorithms, or cryptographic modules.
- When migrating regions, cloud accounts, tenants, or data centers.
- When modifying key policies, exportability, or administrator rights.
- Before and after migrations, backup architecture changes, or DR redesigns.
- Following incidents, unexpected exports, or discovered key compromises.
- Periodically based on criticality, regulatory mandates, and risk appetite.

Avoid a single fixed cadence for every system. Keys protecting payment data or root signing typically demand deeper, more frequent reviews than isolated test keys.

## 30. Key Management System Security Review Checklist

Before concluding a review, confirm:

- [ ] Scope, trust boundaries, data flows, and owners are defined.
- [ ] Inventory covers keys, versions, consumers, backends, and dependencies.
- [ ] Threat model covers external attackers, insiders, workload compromise, and outages.
- [ ] Algorithms, key sizes/curves, modes, and parameters follow policy.
- [ ] Keys are generated/imported and provisioned per approved workflows.
- [ ] Key material is protected; exportability matches requirements.
- [ ] KMS/HSM/providers and configurations are verified.
- [ ] IAM, workload identity, MFA, least privilege, and separation of duties are sound.
- [ ] Envelope encryption, DEKs/KEKs, context binding, and caches are reviewed.
- [ ] Rotation, revocation, cryptoperiods, and destruction have evidence.
- [ ] Backups, restores, recovery quorums, and DR are tested.
- [ ] Certificates/PKI, trust anchors, and revocation are controlled.
- [ ] Applications do not log secrets and never fall back out of policy.
- [ ] Audits cover lifecycle, key operations, policies, and admin events.
- [ ] Audit logs are protected, retained, and pipeline-health alerted.
- [ ] Incident response and KMS/HSM outage runbooks are rehearsed.
- [ ] Standards mappings specify versions, scope, and suitable evidence.
- [ ] Findings have risks, owners, deadlines, exceptions, and retest plans.

## 31. Evidence and Assurance Reporting Checklist

Every conclusion requires evidence:

- [ ] Evidence sources and collection timestamps are documented.
- [ ] Resource IDs, key IDs/versions, and environments can be reconciled.
- [ ] Evidence is sufficiently current and representative of review scope.
- [ ] Screenshots/logs are redacted and exclude key material.
- [ ] Policy snapshots are reconciled against live state.
- [ ] Test results include expected/actual outcomes, setup, results, and request IDs.
- [ ] Exceptions have approvers, owners, scope, and expirations.
- [ ] Remediations are verified via retesting.
- [ ] Observation limits and unverified items are explicitly stated.
- [ ] Reports distinguish compliance status from security risk.

A key system security review combines architecture, cryptography, access control, operations, and evidence. Standards provide reference criteria, yet assurance is credible only when controls are observed and tested in live configurations. A strong report pinpoints exactly which keys, principals, operations, and evidence create risk—then defines owners, remediation, and retests proving the system returned to an approved state.
