# Documenting Configurations, Operational Responsibilities, and Periodic Audits

A digital certificate authentication system can operate safely only when the organization knows precisely which CAs it trusts, where configurations are deployed, who is accountable for each activity, and which evidence proves controls remain effective. This information must be documented with owners, versions, review schedules, and update procedures.

Documentation is not a one-time recording of static technical values. PKI configurations evolve alongside certificate lifecycles, algorithms, devices, services, personnel, and security requirements. Documentation must therefore reflect actual state, cite data sources, distinguish approved baselines from live running state, and preserve change histories. Periodic audits detect configuration drift, expiring credentials, unsuitable trust anchors, overly broad operational privileges, and broken recovery procedures.

This lesson explains how to document configurations, assign operational responsibilities, and build a periodic audit program for certificate authentication systems. The content falls within general PKI and security, independent of programming language and deployment platform.

## 1. Objectives of PKI Operational Documentation

Operational documentation must enable accountable staff to answer:

- Which CAs, trust anchors, and certificate profiles are currently in use?
- For which subject types and purposes are certificates issued?
- How are private keys generated, stored, used, backed up, and destroyed?
- Which components verify certificates and which render authorization decisions?
- Who holds authority to approve, execute, audit, and respond to incidents?
- What must be done when a certificate nears expiration, is revoked, or a key is suspected exposed?
- Which checks must run periodically, what determines cadence, and where is evidence stored?
- How do we verify live configuration matches the approved baseline?
- Which exceptions remain active, who accepted the risk, and when are they re-evaluated?

Good documentation ensures repeatable operations by authorized personnel even when primary operators are absent. It also supports audits, incident investigations, handovers, vendor transitions, and service recovery.

## 2. Core Documentation Set

Not every organization needs a separate document for every topic. Materials can be structured as an interconnected documentation suite provided scope, owners, and versions remain clear.

| Document | Core Content | Primary Audience |
|---|---|---|
| Certificate Policy (CP) | Purposes, subject types, assurance levels, and certificate usage rules | Policy owners, RAs, CAs, relying parties |
| Certification Practice Statement (CPS) | How the CA implements issuance, management, revocation, and key protection | PKI team, auditors, partners |
| PKI Architecture | CA hierarchy, trust anchors, request flows, verification points, and trust domains | Architects, operations, security |
| Configuration Baseline | Approved configuration values and states per component | Operations, configuration management |
| Asset and Certificate Inventory | CAs, devices, services, owners, certificates, and validity dates | PKI team, service owners |
| Standard Operating Procedures (SOPs) | Routine tasks, checks, approvals, and evidence retention | Operations staff |
| Incident Runbooks | Step-by-step diagnosis, containment, recovery, and escalation | Operations, SOC, support |
| Responsibility Matrix | Roles, permissions, backups, and separation of duties | Service management, audit |
| Continuity and Recovery Plan | Backups, restoration, operating when CAs or status services fail | Service owners, recovery teams |
| Periodic Audit Reports | Check outcomes, findings, exceptions, remediation actions, and deadlines | Risk owners, management |

CP and CPS may be combined or separated depending on governance models and applicable standards. What matters is distinguishing organizational policy commitments from actual technical implementation.

## 3. Distinguishing Intended Design, Approved Baseline, and Actual State

A common documentation mistake is blending three distinct states:

1. **Intended design:** architecture and behavior the organization plans to deploy.
2. **Approved baseline:** specific configuration formally approved, versioned, and assigned an approver.
3. **Actual configuration (as-built/as-operated):** state currently live on systems at inspection time.

These three states can diverge. For instance, intended design mandates certificate auth for all management links; the baseline allows trusting only one management CA; yet a live component still retains an old root in its trust store.

Documentation must record:
- Which state is being described.
- Collection date and timestamp.
- Data source or inspection tool.
- Executor and verifier.
- Scope of devices/services inspected.
- Deviations from baseline and remediation plans.

Never document planned configuration as if it were already deployed. Whenever a component cannot yet be verified, mark it unconfirmed and open a tracking action.

## 4. Architecture Diagrams and Trust Flows

Diagrams must show trust boundaries, not just list hosts. A PKI diagram can include:

~~~text
                  Governance / Approval
                          |
                          v
                   Root CA (offline)
                          |
                    signs intermediate CA
                          |
                          v
                     Issuing CA
                     /        \
                    /          \
             RA / Enrollment  CRL / OCSP
                  |                |
                  v                v
           Users / Devices     Verifiers
                  |                ^
                  | certificate    |
                  v                |
             Client / Workload ----+
                  |
                  | TLS / signature / proof of possession
                  v
              Target Service
                  |
                  v
              Authorization
~~~

Diagrams should clarify:
- Which Root CAs and intermediate CAs are active.
- Which components hold or use CA keys.
- Where issuance requests arrive and where approvals happen.
- Where CRLs, OCSP, or status info are published.
- Which trust stores each verifier group uses.
- Authentication flows and authorization flows.
- Management channels and network boundaries.
- Third-party components or dependent services.
- Fallback and recovery paths.

Every diagram needs a title, version, update date, owner, and links to detailed docs. If the architecture spans multiple trust domains, show which domain accepts which CAs and for what purpose.

## 5. Configuration Baselines to Record

Baselines document approved states. Typical items include:

| Category | Information to Record |
|---|---|
| CAs | Name, internal ID, role, issuer, serial, fingerprint, and status |
| CA Keys | Key type, algorithm, parameters, storage protection, usage rights, and custodians |
| Certificates | Profile, EKU, Key Usage, validity, algorithms, and naming rules |
| Trust stores | Owner, scope, trust anchors, trust purposes, and version |
| Enrollment | Registration criteria, identity vetting, approvals, and issuance channels |
| Revocation | CRL/OCSP, publication schedules, validity, caches, and emergency procedures |
| Protocols | Permitted versions and cipher suites, client auth policy |
| Administration | Roles, permissions, multi-party approvals, and emergency accounts |
| Monitoring | Metrics, alerts, log sources, and alert recipients |
| Backups | Scope, frequency, encryption, custodians, and restore test results |

Never embed private keys, PINs, passwords, seeds, unlocking codes, recovery secrets, or directly usable credentials in documentation. Document only storage locations, access procedures, and accountable custodians. Secrets must reside in protected vaults with appropriate access controls and auditing.

## 6. CA and Trust Anchor Records

Maintain a stable identity record for every CA, including:
- Name and internal identifier.
- Role: root, policy CA, issuing CA, or specialized CA.
- Subject and Issuer.
- Serial number and certificate fingerprint.
- SPKI fingerprint if managed.
- Validity period and operational status.
- Basic Constraints, Key Usage, and related policies.
- Trust anchors and dependent trust stores.
- Superior CA and subordinate CAs.
- Business owner and operational owner.
- Creation date, activation date, issuance stop date, and planned retirement date.

A single CA may have multiple certificates or cross-certificates. Identify each certificate individually rather than merging them by matching Subject alone. During rollovers, documentation must show relationships among old root, new root, old key, new key, and certification paths.

## 7. Certificate Inventory and Ownership

A certificate inventory must tell the organization which certificates are active, who owns them, and what breaks when they expire or are revoked.

Typical fields include:

| Field | Meaning |
|---|---|
| Credential ID | Internal certificate identifier |
| Subject / SAN | Identity or identifiers attested by the certificate |
| Issuer / Serial | Issuing CA and serial number |
| Fingerprint | Specific certificate instance identifier |
| Subject type | Server, user, device, workload, or other purpose |
| EKU / Key Usage | Permitted usage purposes |
| Not Before / Not After | Validity interval |
| Status | Active, expiring soon, revoked, replaced, or retired |
| Dependent services | Applications, endpoints, or transactions using the cert |
| Business owner | Person/team holding business accountability |
| Technical operator | Team executing renewal, replacement, and incident handling |
| Renewal plan | Start timing, lead time, and replacement method |
| Data source | CA, discovery, service config, or other inventory |

Not all certificates can be discovered automatically. Combine CA data, asset management systems, network discovery, service configs, and owner confirmations. Ownerless certificates must be treated as governance findings.

## 8. Documenting Certificate Profiles

Each profile should describe:
- Name and purpose.
- Eligible subject types.
- Identification and approval criteria.
- Permitted Subject/SAN values and normalization rules.
- Basic Constraints.
- Key Usage and Extended Key Usage.
- Algorithms, key sizes, and parameters.
- Certificate validity period.
- Renewal and reissuance rules.
- Revocation mechanisms and processing SLAs.
- Mandatory Policy OIDs or extensions.
- Intended verifiers and trust scope.
- Profile version and effective date.

Profiles should include valid and invalid examples so requesters, RAs, CAs, and verifiers enforce identical rules. Never write merely "server certificate" while omitting SAN, EKU, algorithms, and name-checking rules.

When modifying a profile, assess whether active certificates remain compliant, require reissuance, and whether verifiers support the change.

## 9. Documenting Enrollment and Issuance Workflows

Issuance procedures must describe the path from request to ready credential:

1. Who is authorized to request and for which subject types?
2. Which authoritative sources verify identity or ownership?
3. Where are keys generated and who controls them?
4. How are CSRs or requests validated?
5. Who approves?
6. Which profile does the CA apply?
7. Over which channels are certificates distributed?
8. How do recipients verify the certificate and matching key?
9. When is the inventory updated?
10. Where is issuance evidence stored?

Explicitly document exception branches: emergency requests, offline device issuance, reissuance after suspected key compromise, automated workload certificates, and failed identity verification.

Avoid storing CSRs containing personal data or sensitive metadata in general documentation unless necessary. Keep transaction records in managed systems with restricted access.

## 10. Documenting Renewal, Replacement, and Revocation Workflows

Certificate lifecycles need documented steps for every state:

- Approaching expiration.
- Expired.
- Renewal keeping key versus generating a new key.
- Subject/SAN or purpose modification.
- Suspected private key exposure.
- Lost or decommissioned device.
- User departure or role change.
- CA or profile changes.
- Misissued certificate.
- Service decommissioning a certificate.

Documentation must define when renewal begins, who gets alerted, who executes replacement, post-deployment verification, and failure handling. Never wait until near expiration to contact owners.

For revocation, specify reasons, authorized requesters, approvers, processing SLAs, CRL/OCSP updates, and notifications to dependent parties. When keys are compromised, provide an emergency fast path outside routine workflows.

## 11. Documenting Verification and Trust Stores

Every verifier requires documentation covering:
- Which trust store is used.
- Who can modify trust anchors.
- For which purposes Root CAs are trusted.
- Whether name, policy, or namespace constraints exist.
- How certification paths are validated.
- How validity periods and revocation status are checked.
- How SANs or reference identities are verified.
- Algorithm and key-size policies.
- Handling for invalid certificates or missing status.
- How trust stores are updated and confirmed.

If an application holds a private trust store, document its owner and update workflow separately. Never assume updating the OS trust store updates every application, appliance, or library.

Documentation must state explicitly whether behavior is fail-closed or bounded exception when CRL/OCSP queries fail. Behavior must match risk levels and be approved; never let individual applications decide ad hoc.

## 12. Documenting Key Protection and Access Controls

CA keys and subject keys carry differing sensitivity. Documentation should describe:
- Where keys are generated and protection hardware type.
- Whether keys are exportable.
- Who can request signing operations.
- Who administers key-protection devices.
- Multi-party controls (dual control or quorum) where applicable.
- Backup and recovery procedures.
- Key rotation, replacement, and destruction procedures.
- Key-usage ceremony logging.
- Suspected key compromise response procedures.

Never put seeds, PINs, passwords, recovery codes, or secret vault paths into general documentation. Docs can name the secret vault, owner, and access request process without exposing secret values.

Access rights must follow role and duty assignments, be time-bound when appropriate, and be reviewed and revoked upon personnel changes. OS system administration rights do not automatically grant CA key usage rights.

## 13. Assigning Operational Responsibilities

A PKI encompasses multiple roles. One person may fill multiple roles in small organizations, yet conflicting duties require separation based on risk.

| Role | Primary Responsibilities |
|---|---|
| PKI service owner | Accountable for outcomes, budget, service levels, and risk |
| Policy owner | Approves CP, CPS, profiles, and trust rules |
| Root CA custodian | Protects root control and organizes key-usage ceremonies |
| CA operator | Executes CA operations per procedures and approvals |
| Registration Authority (RA) | Verifies identity, request authority, and registration data |
| Infrastructure operations | Maintains components, networks, storage, monitoring, and backups |
| Security/SOC team | Monitors events, assesses risks, and coordinates incident response |
| Application owner | Confirms certificate needs, deploys replacements, and tests services |
| Service desk | Supports users, triages incidents, and escalates |
| Audit/compliance | Independently evaluates compliance and evidence |
| Vendors | Executes contracted scope under delegated authority |

Role titles vary, yet accountability must map to a specific individual or team. Never assign a critical operation merely to a generic department name without an accountable contact.

## 14. Using a RACI Matrix to Clarify Accountability

RACI clarifies who executes and who holds ultimate accountability:

- **R (Responsible):** directly executes the task.
- **A (Accountable):** holds ultimate accountability and approves outcomes.
- **C (Consulted):** consulted prior to or during execution.
- **I (Informed):** notified of outcomes.

Illustrative example:

| Activity | PKI Owner | CA Operator | RA | Security | App Owner | Audit |
|---|---|---|---|---|---|---|
| Approve CP/CPS | A | C | C | C | C | I |
| Verify certificate request | I | C | R/A* | C | C | I |
| Issue certificate | A | R | C | I | I | I |
| Modify trust store | A | R | I | C | C | I |
| Emergency revocation | A | R | C | R/C | I | I |
| Review CA permissions | A | C | I | R | I | C |
| Test service post-renewal | I | C | I | C | R/A* | I |
| Independent audit | I | C | C | C | C | R/A |

Markers like `A*` must be tailored to real governance models; each activity should have one ultimately accountable party. Illustrative matrices do not replace organizational authorization decisions.

Review RACI whenever staff, vendors, CA models, or service boundaries change. Roles may have backups, yet approval and execution privileges must not collapse onto one person where policy mandates separation.

## 15. Separation of Duties and Multi-Party Controls

High-impact activities require multiple independent participants:
- Creating or changing a root CA.
- Unlocking root key usage.
- Restoring CA keys or databases.
- Broad trust anchor modifications.
- Approving high-assurance profiles.
- Bulk certificate revocations.
- Rotating trust-store-update signing keys.

Documentation must specify:
- Minimum participant count.
- Eligible participant roles.
- Who initiates, who verifies, and who approves.
- How each step is logged.
- Handling when a participant is unavailable.
- Verification that no single individual completes the entire cycle alone.
- Storing evidence without exposing secrets.

Multi-party control means more than two people standing in the same room. Each participant needs distinct identities, distinct permissions, and auditable accountability.

## 16. Emergency Privileges and Privileged Accounts

Certain scenarios demand emergency access, such as credential revocation, service recovery, or handling suspected key exposure. Emergency access must be pre-defined, never improvised mid-incident.

Documentation should cover:
- Activation criteria for emergency privileges.
- Who holds authority to authorize activation.
- Requester verification procedures.
- Privilege scope and expiration window.
- Monitoring during active usage.
- Logging of rationale and actions.
- Post-event review.
- Revoking temporary privileges and rotating credentials if required.

Emergency accounts must never become unmonitored shared accounts. Any break-glass credentials must sit in separately protected vaults with alerts, auditing, and post-event reviews on every use.

## 17. Runbooks for Routine Operations

Runbooks document repeatable procedures and confirmation criteria. Each runbook should contain:
- Purpose and scope.
- Prerequisites.
- Authorized roles.
- Required approvals.
- Sequential execution steps.
- Expected outcome per step.
- Stop points and rollback criteria.
- Post-action verification methods.
- Logging and evidence retention steps.
- Stakeholders to notify on success or failure.

Commonly needed runbooks:
- Handling certificate issuance requests.
- Renewing and replacing service certificates.
- Revoking certificates.
- Updating trust stores.
- Checking CRL/OCSP health.
- Rotating intermediate CA certificates.
- Reviewing administrative permissions.
- Backing up and testing restores.
- Recovering CA services.
- Responding to suspected key exposure.
- Troubleshooting chain-building and verification errors.
- Adding or removing applications from trust domains.

Test runbooks after major changes and rehearse them periodically. Procedures never executed by anyone besides their author often miss critical permissions, steps, or details.

## 18. Risk-Based Periodic Audit Program

No single cadence fits every organization. Cadence depends on CA criticality, data sensitivity, change velocity, detection capability, and blast radius if controls fail.

A reference schedule can be built as:

| Reference Cadence | Items | Objective |
|---|---|---|
| Continuous or event-driven | CA alerts, verification failures, trust store changes, revocation status | Early anomaly detection |
| Daily or per shift | Dashboards, CRL/OCSP publishing jobs, issuance queues, service errors | Confirm operational stability |
| Weekly | Expiring certificates, sync errors, revocation backlogs, unhandled alerts | Remediate issues prior to impact |
| Monthly | Inventory, privileged accounts, config drift vs. baseline, backup status | Control changes and permissions |
| Quarterly or risk-based | RACI review, trust stores, profiles, exceptions, CA permissions, and runbooks | Confirm governance stays current |
| Annually or on demand | Recovery drills, architecture reviews, independent audits, CP/CPS reviews | Validate resilience and compliance |

This is a reference schedule, not a rigid mandate. Offline Root CAs, broad-issuing CAs, or critical transaction systems may require tighter oversight. Events such as key exposure, vendor shifts, algorithm transitions, or vulnerability disclosures must trigger immediate reviews without waiting for scheduled cycles.

## 19. Auditing CA and PKI Service Health

Health checks should verify:
- Is the CA available and meeting request SLAs?
- Are issuance or approval queues backlogged?
- Are system clocks synchronized and trustworthy?
- Are CRL/OCSP publication services operational?
- Are CRLs published on schedule and within validity?
- Do OCSP responders return accurate statuses with fresh timestamps?
- Are intermediate CA or service certificates nearing expiration?
- Are logs shipping to storage with alerts on delivery gaps?
- Do backups succeed and pass restore verification?
- Are verification failures spiking or unplanned config changes occurring?

Checks require thresholds and actions. For example, an expiring-CRL alert must specify recipients, turnaround time, and actions if fresh CRLs cannot be published.

## 20. Auditing Certificate Lifecycles

Periodic audits must detect:
- Expiring or already expired certificates.
- Ownerless certificates.
- Unused certificates that remain valid.
- Certificates with mismatched SANs or EKUs.
- Certificates issued by unapproved CAs.
- Certificates with algorithms or key sizes below policy.
- Revoked certificates still served by applications.
- Newly issued certificates not yet deployed by services.
- Duplicate certificates or mis-mapped accounts.

Pre-expiration alert windows must reflect time needed for verification, approval, issuance, deployment, and testing. Services with complex rollout procedures require longer lead times.

Check both expiration dates and real operational state. An unexpired certificate that is revoked or bound to a disabled account must still be rejected.

## 21. Auditing Trust Stores and Verification Configs

Periodically reconcile live trust stores against baselines:
- Are Root CAs approved?
- Are any test roots or unknown-origin roots present?
- Have previously distrusted roots reappeared?
- Are trust purposes broader than required?
- Have applications with private trust stores been inventoried?
- Are any configs bypassing name, validity, or revocation checks?
- Are any modes accepting invalid certificates active in production?
- Do algorithm configs still meet policy?
- Do any direct paths bypass proxies or mandatory auth gates?

Record fingerprints, discovery sources, devices or services, baseline status, risk ratings, and remediation actions. Never log merely "checked, no issues" without traceable evidence.

## 22. Auditing Permissions and Administrative Activity

Audit permissions under least privilege:
- Do active staff hold only required privileges?
- Have departed or role-changed accounts been revoked?
- Do shared or ownerless accounts exist?
- Are CA admin permissions broader than duties?
- Can approvers execute actions barred by separation of duties?
- Is key access controlled separately from OS system administration?
- Do vendor permissions remain within contracted scope?
- Are emergency privileges inventoried and post-use audited?
- Were any logins or actions out of hours, from anomalous origins, or lacking tickets?

Reviews must inspect both configured roles and effective usable permissions. Group membership lists alone miss inherited permissions, nested roles, or cross-system admin paths.

## 23. Auditing Backups and Restoration Capability

Successful backups do not prove restorable systems. Audit programs must:
- Identify which data and configs must be backed up.
- Distinguish backups for CA keys, databases, logs, configs, and trust stores.
- Verify backup encryption and access controls.
- Verify integrity and readability.
- Verify multi-party workflows for restoring sensitive keys.
- Run restore tests in controlled environments.
- Measure restore times against service recovery objectives.
- Verify restored builds do not reintroduce distrusted roots or obsolete configs.
- Record outcomes, bugs, and corrective actions.

Never include recovery secrets in documentation or audit reports. Documentation points to procedures, roles, and protected storage locations. For root keys, restores must follow approved ceremonies and multi-party controls.

## 24. Auditing Logging, Monitoring, and Alerting

Log sources span CAs, RAs, verification services, CRL/OCSP responders, device management platforms, proxies, backends, and key management systems.

Events to monitor:
- Certificate creation, approval, issuance, and revocation.
- Profile or CA configuration changes.
- Trust anchor additions/removals.
- Admin privilege or role changes.
- Sensitive key-usage operations.
- Abnormal spikes in certificate verification errors.
- Failing or stale CRL/OCSP statuses.
- Emergency access and privileged account usage.
- Config changes lacking tickets or approvals.
- Failed backups or unscheduled restores.
- Continued usage of revoked certificates.

Logs need synchronized timestamps, actor IDs, actions, targets, outcomes, and sources. Never log private keys, PINs, passwords, or secret auth credentials. Define storage locations, access rights, retention windows, and integrity protections.

## 25. Change Management and Configuration Drift Control

Every change impacting trust or authentication requires governance:
1. Document rationale and scope.
2. Assess impact on certificates, trust stores, and dependent services.
3. Define risks and test plans.
4. Obtain appropriate approvals.
5. Record before and after config versions.
6. Deploy in phases where suitable.
7. Verify outcomes and update inventories.
8. Close the change with evidence.
9. On failure, execute the approved recovery plan.

Configuration drift is divergence between actual configuration and baseline. Drift arises from emergency edits, manual tweaks, auto-updates, sync faults, or unauthorized actions.

Not every drift is a security incident, yet every drift must be triaged. Approved deviations need expiration dates and owners; unexplained drift requires investigation.

## 26. Managing Exceptions and Risk Acceptance

Some systems cannot support new profiles, devices cannot update, or services cannot replace certs in time. Exceptions must be governed rather than allowed to linger informally.

Every exception needs:
- Description of the system and baseline deviation.
- Technical/business rationale and constraints.
- Specific risks.
- Compensating controls.
- Risk-accepting owner.
- Approver.
- Start and expiration dates.
- Exit criteria to retire the exception.
- Next review date.
- Monitoring evidence.

Exceptions must never auto-renew. Upon expiration, bring into compliance, re-approve with fresh justification, or decommission. For compromised Root CAs or exposed private keys, exceptions preserving old trust must be escalated as critical incident response items.

## 27. Managing Vendors and External Services

When CAs, HSMs, OCSP, certificate management, or monitoring run via external vendors, the organization retains accountability and oversight.

Documentation must define:
- Service scope and responsibility boundaries.
- Key ownership, usage authority, and hardware administration.
- Approval workflows for issuance/revocation requests.
- Incident notification procedures and response SLAs.
- Audit rights and evidence delivery.
- Change, maintenance, and upgrade workflows.
- Vendor personnel vetting and access controls.
- Data residency, retention periods, and deletion workflows.
- Data portability and vendor migration capability.
- Contract termination and credential revocation plans.

Never assume a vendor owns all accountability simply because they run technical components. Service owners still decide who approves trust, who governs identities, and which risk levels are acceptable.

## 28. Periodic Audit Record Template

An audit report should capture at minimum:

| Field | Content |
|---|---|
| Review ID | Audit cycle identifier |
| Scope | CAs, trust stores, services, or certificate groups |
| Audit period | Start and end dates |
| Executor | Identity and role |
| Verifier | Independent reviewer if required |
| Baseline version | Reference baseline version compared against |
| Evidence sources | Logs, inventories, configs, check outputs |
| Control item | Specific verification item |
| Result | Pass, Fail, Not Applicable, or Unknown |
| Finding | Deviation description and evidence |
| Severity | Risk classification |
| Action | Remediation tasks and interim measures |
| Owner | Accountable individual/team |
| Due date | Target completion date |
| Status | Open, In Progress, Resolved, Accepted |
| Sign-off | Approver accepting results or exceptions |

Never mark "Pass" without evidence. "Unknown" is a meaningful status: it flags insufficient telemetry and triggers a verification action.

## 29. Operational Metrics and Completion Criteria

Metrics should reflect risk and control health, not raw activity volume.

Examples:
- Percentage of certificates with clear owners.
- Percentage of certificates renewed prior to alert thresholds.
- Count of expired certificates actively used by services.
- Count of revoked certificates still accepted.
- Percentage of trust stores reconciled against baseline.
- Count of unapproved roots discovered.
- Percentage of CA permissions reviewed on schedule.
- Count of ownerless privileged accounts.
- Percentage of backups with passing restore tests.
- Age of open configuration drift findings.
- Count of overdue exceptions.
- Mean time to detect and resolve CRL/OCSP failures.
- Percentage of critical runbooks rehearsed.

Each metric needs a clear definition, data source, owner, reporting cadence, and action threshold. Never inflate metrics by silently dropping offline devices or un-inventoried certificates from denominators without disclosing scope.

## 30. Quarterly Audit Plan Example

A quarterly audit plan can organize activities as follows:

| Phase | Activities | Outputs |
|---|---|---|
| Start of quarter | Confirm scope, owners, and baselines | Asset list and schedule |
| First week | Check expiring certs, CRL/OCSP health, and service errors | Operational report |
| Following week | Audit trust stores, root CAs, and verification configs | Drift list and roots to remediate |
| Mid-quarter | Audit CA, RA, and emergency account privileges | Privilege review record and actions |
| Late quarter | Test backup/restore and critical runbooks | Drill outcomes |
| Quarter close | Close findings, evaluate exceptions, and sign off residual risks | Period report and next plan |

Adjust schedules for risk level and compliance requirements. Offline Root CAs or authentication systems for critical services may require dedicated audit ceremonies and independent witnesses.

## 31. Practice Scenarios

**Scenario 1: Documentation lists one CA while production uses another**

The architecture diagram shows Issuing CA A, yet service config inspection shows new certificates issued by Issuing CA B. Can you simply update the name in the diagram?

Insufficient. Verify whether CA B was approved, whether profiles and trust paths fit, who enacted the change, and which services depend on it. Once triaged, update the baseline/as-built docs, inventory, approvals, and audit trail.

**Scenario 2: Ownerless certificates**

Inventory discovers numerous active certificates without an identifiable team. How should this be handled?

Attach findings to each certificate, trace consuming services and issuance sources, require confirmation from app/infra owners, and set deadlines. If no valid owner or purpose is found, plan replacement or revocation per workflow rather than deleting immediately and causing outages.

**Scenario 3: Same person approves and executes CA operations**

An administrator holds permission to approve requests and directly issue certificates. Is this always prohibited?

Not every operation requires identical controls, yet for sensitive operations, letting one individual self-request, approve, and execute destroys independence. Enforce separation of duties or approved, audited compensating controls.

**Scenario 4: Periodic audit reports Pass with no evidence**

A report states "trust stores checked, no issues" without device lists, fingerprints, or data sources. Is this acceptable?

Do not mark Pass. Switch the outcome to Unknown or insufficient evidence, then scope properly, collect verifiable data, and re-run traceable checks.

**Scenario 5: Backups succeed yet never restore-tested**

Dashboards report all PKI backups succeeded for months. Is that enough to conclude recovery capability is sound?

No. Successful backups prove only that backup jobs wrote data. Run restore tests in a controlled environment, verifying integrity, access controls, usability, and recovery time.

**Scenario 6: Expired exception**

A legacy system received an exemption from new algorithm requirements. The exception expiration passed while the system stays active. What should be done?

Log the overdue exception, assess current risk, notify the owner and risk acceptor, and require upgrading, decommissioning, or formal re-approval with a new expiration date. Never treat expired exceptions as active.

**Scenario 7: Vendor operates CA while contract omits audit rights**

A vendor handles issuance and revocation, yet the organization cannot obtain logs or evidence. What is the gap?

Accountability and oversight are underspecified. Clarify audit rights, log delivery SLAs, incident notifications, approval authority, and outcome verification in contracts or operational addenda.

**Scenario 8: Baseline drift after emergency change**

Operations altered a trust store to fix an outage without updating documentation or setting an exception deadline. What is required after services stabilize?

Create a retroactive emergency change record noting rationale and approver, compare live state against baseline, assess risk, update docs, and set a deadline to formalize or revert the change.

## 32. Documentation and Periodic Audit Checklist

Before certifying a complete PKI operational program, verify:

- Are CP/CPS or equivalent policy and practice documents in place?
- Are architecture diagrams, trust domains, and authentication flows current?
- Is the baseline distinguished from actual state and versioned?
- Are CA, root, key, profile, and trust store records maintained?
- Does the certificate inventory track owners, purposes, and expiration dates?
- Are enrollment, renewal, replacement, and revocation workflows clear?
- Are key protection and secret storage locations documented without exposing secret values?
- Does the RACI define single accountable owners and separation of duties?
- Are emergency privilege workflows and post-use reviews in place?
- Do runbooks define prerequisites, verification steps, and stop points?
- Is the audit schedule risk-based and supplemented by event-driven reviews?
- Are trust stores reconciled against baselines to catch configuration drift?
- Are CRL/OCSP health, certificate validity, and revocation status checked?
- Are permissions, logs, backups, and restore capabilities tested?
- Do findings carry owners, due dates, and closure evidence?
- Do exceptions carry risk acceptors and expiration dates?
- Are vendor responsibilities and audit rights explicitly documented?
- Do metrics have clear definitions, data sources, and action thresholds?
- Have runbooks and recovery plans been rehearsed?
- Is documentation reviewed after major changes with a scheduled next review?

## 33. Decision Workflow

When building or reviewing PKI operational documentation, follow this sequence:

1. **Define scope:** list involved CAs, trust stores, certificates, services, users, and vendors.
2. **Capture actual state:** pull configurations and inventories from authoritative sources; record dates and sources.
3. **Reconcile against baseline:** distinguish intended design, approved baseline, and live running state.
4. **Document lifecycles:** describe enrollment, issuance, renewal, revocation, replacement, and compromised credential handling.
5. **Assign accountability:** establish RACI matrices, assign owners and backups, and enforce separation of duties.
6. **Standardize runbooks:** document prerequisites, steps, approvals, stop points, and verification evidence.
7. **Design audit cadence:** set frequencies by risk, criticality, and change velocity.
8. **Collect evidence:** retain check outputs, logs, inventories, fingerprints, and traceable confirmations.
9. **Remediate findings:** classify risk, assign owners, set due dates, and track to closure.
10. **Manage exceptions:** document rationale, compensating controls, risk acceptor, and expiration date.
11. **Review and update:** refresh documentation after changes, incidents, drills, or ownership shifts.
12. **Audit:** verify documentation reflects reality and controls carry operational evidence.

Documenting configurations, accountability, and periodic audits establishes verifiable operability for PKI systems. Baselines state what the organization approved; inventories and as-built checks show what actually runs; RACI and runbooks clarify who executes and who is accountable; audit evidence demonstrates whether controls work. When updated alongside certificate lifecycles and architectural changes, organizations catch drift early, handle incidents consistently, and sustain proper levels of trust.
